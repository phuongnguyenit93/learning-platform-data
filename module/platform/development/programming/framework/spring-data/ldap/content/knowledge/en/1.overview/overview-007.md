# When to Use LDAP and When to Choose Another Storage System

> **Chapter:** Overview  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP repositories and `LdapTemplate`, mapping hierarchical entries to Java; understanding DNs, `objectClass`, schemas, safe filters, CRUD, connection security, and testing with a directory.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **LDAP as a directory access protocol** from the **directory server** storing entries and from storage systems such as an RDBMS, document database, or search engine.
2. Recognize the characteristics that make LDAP suitable for **identity, account, group, device, and directory configuration data** that multiple systems need to read.
3. Recognize when **SQL**, a **document database**, a **key-value store/cache**, a **search engine**, **object storage**, or a **graph database** solves the problem better.
4. Distinguish the need to **store identity information** from **SSO login via OpenID Connect** and **account provisioning via SCIM**; avoid treating these protocols as the same kind of data store.
5. Evaluate an application by query patterns, schema, update frequency, transactions, consistency, latency, authorization model, replication, operability, and integration cost.
6. Design a Spring Boot application using **Spring Data LDAP for the directory** and an **RDBMS for business data**, define the authoritative source of truth, and handle linked updates between both systems.
7. Establish evaluation criteria and practical tests before deciding to use LDAP as a primary system.

## 1. The Right Question Is Not "Is LDAP or SQL Better?"

A company may simultaneously need to:

- Look up employees by `uid`, `mail`, full name, and organizational unit.
- Provide single sign-on across multiple applications with MFA.
- Check which groups an employee belongs to.
- Store orders, invoices, and payment histories.
- Search product content by ranked keywords.
- Store profile photos, contract files, and large binary files.
- Aggregate monthly revenue per store.

There is no good reason to force **all** of these needs into a single storage model. A directory system has its strengths; relational databases, identity services, and search engines each have theirs.

**Architectural principle:** choose a storage system based on **data semantics and the most critical operations**, not merely because a Java library is available. Spring Data LDAP makes working with LDAP convenient in Java; **it does not turn LDAP into a general-purpose relational database**.

```mermaid
flowchart TD
  A["Application need"] --> B{"Primary data / business logic?"}
  B -->|"Identity, groups, directory lookup"| C["LDAP directory if existing / fits schema"]
  B -->|"Orders, multi-table transactions"| D["RDBMS / SQL"]
  B -->|"Flexible documents, aggregates"| E["Document database"]
  B -->|"Sessions, locks, ephemeral cache"| F["Key-value store / cache"]
  B -->|"Full-text, relevance, faceting"| G["Search engine"]
  B -->|"SSO, tokens, MFA"| H["Identity Provider / OIDC"]
  B -->|"Large files and binaries"| I["Object storage"]
  C --> J["Spring Data LDAP / LdapTemplate"]
  D --> K["Spring Data JDBC / JPA"]
```

The diagram above is an **initial orientation**, not an absolute rule of mutual exclusion. A directory can hold various data types, and a relational database can store accounts as well. The question to answer is **which system is authorized to own the data**, who updates it, how users query it, and which guarantees are mandatory.

## 2. LDAP Is the Protocol; the Directory Server Is the Storage System

**LDAP (Lightweight Directory Access Protocol)** is the protocol clients use to access a directory service. The protocol defines operations such as `Bind`, `Search`, `Compare`, `Add`, `Modify`, `Delete`, and `ModifyDN`. LDAP **does not** require every server to use the same internal database, replication engine, or administrative policy.

**Directory servers** such as OpenLDAP, 389 Directory Server, or Active Directory Domain Services implement the storage/lookup service for entries and typically add schemas, ACLs, replication, monitoring, and product-specific features.

In Spring:

- `LdapContextSource` creates connection contexts and binds to the directory.
- `LdapTemplate` executes LDAP operations over JNDI, managing contexts and mappers.
- Spring Data LDAP `LdapRepository<T>` provides CRUD/query operations on entities mapped by Spring LDAP ODM.
- The **directory server** decides which entries exist, which attributes are valid, read/write permissions, and how data is stored/replicated.

Example flow:

```mermaid
sequenceDiagram
  participant App as Spring Boot service
  participant Repo as LdapRepository
  participant T as LdapTemplate / ContextSource
  participant S as Directory server
  App->>Repo: Find employee by uid
  Repo->>T: Search by LDAP filter
  T->>S: SearchRequest(base, scope, filter)
  S-->>T: SearchResultEntry + LDAPResult
  T-->>Repo: ODM entity
  Repo-->>App: DirectoryPerson
```

Two evaluation levels should be distinguished:

1. **Is the directory/LDAP model appropriate?** This is a data and business decision.
2. **If so, which server, topology, and client library should be chosen?** This is an implementation decision: LDAP endpoint, TLS, schema, replication, Java library, and tests.

Do not choose LDAP merely because an LDAP connector is handy; nor should you rule out LDAP when the organization already operates a centrally managed directory that many systems depend on.

Sources: [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511.html), [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html).

## 3. Directory Data Model: Entries, DNs, Attributes, and Schema

A directory stores a **Directory Information Tree (DIT)** in which each entry has a **Distinguished Name (DN)** and a set of attributes.

```text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   ├── uid=mai
│   └── uid=nam
├── ou=groups
│   ├── cn=developers
│   └── cn=operators
└── ou=devices
    └── cn=printer-01
```

A test employee entry:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
givenName: Linh
mail: linh@example.org
telephoneNumber: +84 28 5555 0101
```

In this data:

- **DN** `uid=linh,ou=people,dc=example,dc=org` names the entry. It consists of the **RDN** `uid=linh` and its parent components.
- **Attributes** such as `uid`, `cn`, `sn`, and `mail` can have different types, syntaxes, matching rules, and cardinalities.
- **`objectClass`** specifies the entry type and ties into the schema. `inetOrgPerson` inherits `person`, where `cn` and `sn` are required attributes.
- **Schema** validates `MUST`/`MAY`, attribute syntaxes, entry structure, and other constraints.
- **Group entries** can hold multiple `member` values containing user DNs, such as `groupOfNames`; this is not a relational table with SQL-style automatic foreign keys.

This model makes strong sense when primary questions are:

- "Does an account have this DN?"
- "Which employees under `ou=people` have a `mail` in the company domain?"
- "Which `member` entries belong to group `cn=developers`?"
- "Look up a device or directory object by an indexed attribute?"

### A DN Is Not an Immutable Business Key

If an entry has its **RDN renamed** or is moved to another OU via `ModifyDN`, its DN can change. Therefore:

- Never use a DN as a permanent foreign key in an orders table.
- Email is also often **unstable** because it can change with names or domains.
- `uid` may be kept stable by corporate policy, yet there is no protocol guarantee that every organization keeps it immutable.
- When long-term linkage is required, use a **stable identifier** with clear governance: a non-reused internal code, an Identity Provider subject ID, or a dedicated directory identifier (depending on the product).

This is a major distinction between **directory entry location** and **business subject identity**.

Sources: [RFC 4512](https://www.rfc-editor.org/rfc/rfc4512.html), [RFC 4519 — Schema](https://www.rfc-editor.org/rfc/rfc4519.html), [RFC 2798 — inetOrgPerson](https://www.rfc-editor.org/rfc/rfc2798.html).

## 4. Cases Where LDAP Is Often a Sound Choice

### 4.1. Employee, Organization, and Device Directories

Applications need to query centrally managed profiles by attributes:

- `uid`/employee ID;
- Name, email, department, title;
- OU or organizational branch;
- Devices, internal services, or configuration objects under a dedicated schema.

A directory already operated by the organization with partitioned ACLs is a reasonable data source. Spring LDAP can search by base DN and filter, returning a concise DTO or ODM entity.

**Condition:** this data must have an **authoritative update source**. If an HR system is the primary source, LDAP may act as an **integration replica**—do not let multiple applications independently modify `sn`, `mail`, manager, or groups under conflicting rules.

### 4.2. Integrating with an Ecosystem Already Using LDAP

Workstation management tools, legacy applications, internal services, enterprise directories, and some access management solutions already speak LDAP. When an organization already has schemas, operations, backups, compliance, and governance in place, having Java apps read the directory reduces the cost of syncing separate employee tables.

**Appropriate:** a Spring Data LDAP service reading employee information from an existing directory.  
**Worth reconsidering:** standing up a brand-new LDAP server solely to store preferences for a small web app.

### 4.3. Accounts, Groups, and Access-Control Metadata

A directory fits well for representing shared accounts and group memberships. Example:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=mai,ou=people,dc=example,dc=org
```

However, **group membership does not automatically translate into correct application authorization**:

- LDAP groups represent directory relationships; permissions like "may issue refunds" or "view customer A's invoices" also depend on **business rules**.
- Nested groups, group/role attributes, and ACLs can differ between OpenLDAP and Active Directory.
- If an app reads a replica or cached membership, **permission revocation** may lag due to replication delay/caching.
- An identity-aware application must separate **who the user is**, **how the user authenticated**, **what they are permitted to do**, and **when that permission takes effect**.

### 4.4. Read-Heavy Workloads with Relatively Stable Structure

A workload with a high read-to-write ratio, well-defined attributes, indexable filter queries, and fast lookup needs typically fits a directory well. This is a **common usage pattern**, not a claim that "LDAP cannot write" or that every LDAP server is always faster than SQL.

Evaluate empirically: `Search`/`Modify` rates, entry count, indexing, ACLs, network latency, concurrency, caching, and replicas. An unindexed LDAP query with a broad base can be slower than a well-designed SQL query.

## 5. Cases Where Another Storage Type Is Usually Better

| Need | Typically Better Choice | Why LDAP Is Poorly Suited as Primary Store |
| --- | --- | --- |
| **Orders, invoices, payments, inventory** | **RDBMS** such as PostgreSQL/MySQL | Multi-table relationships, foreign keys, unique constraints, consistent multi-record transactions |
| **Workflows with multiple related write steps** | RDBMS + workflow/outbox depending on system | Standard LDAP lacks universal multi-entry transactions |
| **Business records with varying per-type schemas** | Document database or RDBMS JSON | Document/aggregate models evolve frequently, poorly suited to fixed directory schemas |
| **Short-lived sessions, rate limits, caches** | Redis or key-value store | TTL/eviction and atomic operations tailored to caching/sessions; never cram into LDAP |
| **Full-text search, relevance ranking, complex autocomplete** | Search engine | LDAP filters cannot replace ranking, analyzers, language tokenization, and search facets |
| **Images, videos, PDFs, large files** | Object storage | Entry attributes are not optimal for large binaries and file distribution |
| **Analytical reporting, large-scale event aggregation** | Data warehouse/OLAP | LDAP is not designed for SQL/OLAP multi-dimensional JOINs and aggregations |
| **Deep multi-hop relationships, path analysis** | Graph database or suitable RDBMS | LDAP DIT is a naming tree; group membership is not a general graph query engine |
| **Web/mobile SSO login, MFA, tokens** | Identity Provider supporting **OpenID Connect** | LDAP Bind does not replace OIDC, session federation, or tokens for modern apps |
| **Provisioning users/groups across SaaS apps** | **SCIM** or supported provisioning APIs | LDAP is a directory protocol model, not a default cross-domain HTTP provisioning API |

**Note on solution categories:** OIDC and SCIM **are not databases** competing directly with LDAP. OIDC is an authentication/federation protocol; SCIM is an HTTP identity lifecycle management protocol. An Identity Provider may **read LDAP on the backend** while exposing OIDC or SCIM on the front end.

A search service can **index from LDAP** without replacing LDAP as the primary data source; a cache can **offload LDAP** without replacing authoritative update policies.

Sources: [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644.html).

## 6. Comparing LDAP, SQL, and Document Databases by Criteria

| Criterion | LDAP Directory | RDBMS | Document Database |
| --- | --- | --- | --- |
| Data unit | Entry with DN, attributes, `objectClass` | Rows/tables with schema/constraints | Document/aggregate, typically JSON/BSON |
| Data organization | DIT tree by naming context | Table relations, keys, indexes | Collections and documents |
| Query strengths | Base DN, scope, attribute filters, search/lookup | JOIN, GROUP BY, diverse predicates/aggregations | Document and field queries, product-specific pipelines |
| Schema evolution | Governed by directory schema/`MUST/MAY` | Controlled migrations/constraints | Usually more flexible; still needs validation/conventions |
| ID | Positional DN, changeable on rename/move | Designed primary key | Designed document ID |
| Transactions | Single `ModifyRequest` atomic on one entry; extensions server-specific | Multi-row/multi-table transactions common | Transactions and atomicity depend on product/scope |
| Connectivity/SDK | LDAPv3, JNDI, Spring LDAP | JDBC/JPA, Spring Data JDBC/JPA | Document store SDK/driver |
| Security | Bind, entry/attribute ACLs, LDAPS/StartTLS, directory policies | RBAC, row/column policies depending on DB | Product-specific roles/policies |
| Standout use cases | Identity directories, groups, devices, LDAP integration | Transactional/business systems | Flexible aggregates, application documents |

**No comparison table guarantees performance.** A well-indexed PostgreSQL instance can handle employee lookups efficiently; a dedicated LDAP server can provide suitable directory searches and centralized governance. Benchmarks must reflect **actual volume, data, network, and correctness requirements**.

### Atomicity Does Not Mean Multi-Entry Transactions

Per RFC 4511, if a single `ModifyRequest` contains two changes to **the same entry**, the entire list is applied atomically:

```text
Modify uid=linh,ou=people,...
  REPLACE telephoneNumber = "+84 28 5555 0101"
  REPLACE description     = "Engineering"
```

However, if you continue with:

```text
Modify uid=linh,...
Modify cn=developers,ou=groups,...
INSERT INTO app_audit(...)
```

these are **multiple operations across multiple data sources**. There is no shared rollback guarantee merely because they reside in one Java method or carry a JDBC/JPA `@Transactional` annotation.

[RFC 5805](https://www.rfc-editor.org/rfc/rfc5805.html) defines **Experimental** LDAP Transactions when supported by server/client; Spring LDAP also offers client-side compensating transactions if configured. Neither should be assumed available across all directories or equivalent to ACID transactions spanning LDAP and an RDBMS.

## 7. Storage Selection Questionnaire Before Starting a Project

Use these questions to analyze the problem rather than deciding from product names alone:

| Question | When to Lean Toward LDAP? | When to Lean Toward Another System? |
| --- | --- | --- |
| **What does the data represent?** | Users, groups, devices, directory objects with naming rules | Orders, carts, transactions, documents, events |
| **Who is the source of truth?** | Existing directory/identity platform is authoritative or canonical replica | Business application defines and owns the data |
| **Common queries?** | DN lookups; filtering by `uid`/`mail`/group within a subtree | JOINs, ranking, aggregations, time-series, graph paths |
| **Do updates span multiple records?** | Mostly independent operations on individual entries | Multi-entity/multi-table transactions with strong constraints |
| **Does the schema change often?** | Schema is governed and standardized across systems | Features frequently introduce new document shapes/fields |
| **Read-after-write requirements?** | Suitable replica/authoritative-read design exists | Requires workflow-specific consistency/transactions |
| **Need SSO/MFA?** | LDAP acts as backing directory for an IdP | App should use OIDC/SAML via IdP rather than binding directly |
| **Need content search?** | Exact/presence/substring attribute filters suffice | Relevance ranking, typo tolerance, language analysis |
| **Availability needs?** | Directory already has HA, replication, ACLs, and runbooks | Standing up new LDAP adds unnecessary operational overhead |
| **Data protection?** | Existing ACL/retention/audit policies fit | Need isolation of PII, transactional data, or per-tenant read rules |
| **Total lifecycle cost?** | Reuses existing identity infrastructure | New LDAP schema/provisioning introduces hard-to-remove coupling |

### Non-Functional Metrics to Clarify

Do not stop at "it must be fast." Document:

- Entry count and annual growth rate.
- `Search`/`Bind`/`Modify` requests per second and concurrent threads.
- Target P95/P99 latency over the real application network.
- Update frequency and immediate read-after-write needs.
- RPO/RTO targets, replication lag bounds, and node-failure handling.
- Authentication/authorization behavior when the directory is slow.
- Connection limits, pooling, size/time limits, and LDAP pagination needs.
- Attribute-level read authorization, data deletion, retention, and auditing rules.
- Identifier policies and handling for renames, moves, and account merges.

These are conditions for testing, not universal optimal numbers for every system.

## 8. Distinguishing Identity Storage from Authentication and Authorization

Saying "we need a user management system" usually conflates at least three distinct needs:

1. **Identity data:** who the employee is, account DN, `uid`, `mail`, and group memberships; this can live in LDAP.
2. **Authentication:** how the user proves identity via password, passkey, MFA, or SSO. Modern web/mobile apps typically use an **Identity Provider (IdP)** with OpenID Connect.
3. **Authorization:** which resources a logged-in user can view or update. This is **business policy**, which may reference LDAP groups without necessarily being identical to them.

```mermaid
flowchart LR
  U["User"] -->|"Login / MFA"| IDP["Identity Provider"]
  IDP <-->|"Read directory / authenticate per design"| LDAP["LDAP directory"]
  IDP -->|"OIDC ID Token + Access Token"| APP["Spring Boot web/API"]
  APP -->|"Read directory when needed"| LDAP
  APP -->|"Orders / application data"| DB["SQL database"]
  APP -->|"Check business permissions"| AUTH["Authorization policy"]
```

**Important:** using LDAP as an identity store **does not mean** the application must build its own login form and call `Bind` with each user's password. When an IdP/OIDC is available, applications should use standard authentication flows to receive and validate protocol tokens while enforcing their own authorization rules.

**SCIM** serves a different task: creating, updating, and disabling users/groups across systems over HTTP. An organization might run HR → SCIM provisioning → IdP/directory → OIDC login for applications. LDAP and SCIM can coexist; neither completely replaces the other.

**Never store user passwords arbitrarily in SQL/LDAP** or read `userPassword` into the application to compare yourself. Authentication must follow directory/IdP security policies; service account secrets must be kept separate.

### Decision Examples

- **Internal app needing SSO with MFA:** integrate Spring Security OAuth2/OIDC with the IdP. Read LDAP directly only if attributes unavailable from authorized APIs/tokens are needed.
- **Legacy app needing to read LDAP groups:** use Spring LDAP with a least-privilege service account; verify that the LDAP group → application role mapping is explicitly approved.
- **Employee provisioning service:** update from the authoritative source via policy-approved APIs/directories; never let every microservice independently create and edit user entries.

Sources: [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html), [RFC 7644 — SCIM](https://www.rfc-editor.org/rfc/rfc7644.html).

## 9. Example Architecture: Directory for Employees, SQL for Orders

Suppose an enterprise builds an internal ordering system:

- Employees and department groups are already centrally managed in LDAP.
- Orders, products, shopping carts, invoices, and payment statuses are owned by the application.
- Users log in via the existing IdP.
- Product search needs full-text matching and ranking.
- Order data requires multi-table transactions.

A fitting architecture could look like:

```mermaid
flowchart TD
  HR["HR / Provisioning"] --> LDAP["LDAP directory - employee / groups"]
  HR --> IDP["Identity Provider"]
  IDP <--> LDAP
  USER["Browser / mobile"] -->|"OIDC"| IDP
  USER -->|"API requests + tokens"| APP["Spring Boot API"]
  APP -->|"Directory projection / lookup"| LDAP
  APP -->|"Orders, payments, preferences"| SQL["PostgreSQL"]
  SQL -->|"Index updates / outbox"| IDX["Search index"]
  APP -->|"Search products"| IDX
  APP -->|"Images / PDFs"| OBJ["Object storage"]
```

Here **each source has a clear responsibility**:

| Data | Recommended Authoritative Source | Notes |
| --- | --- | --- |
| Employee profile, DN, enterprise groups | HR/directory/IdP depending on organization | Must have explicit update and sync rules |
| Login claims, sessions, MFA | IdP | Never use a DN as a session token |
| Orders, line items, payments | Business RDBMS | Domain-level transactions and constraints |
| User interface preferences | Application DB | No need to add LDAP attributes just to store a theme |
| Document/product search | Search index | Query replica, not the source of truth |
| Contract files, images | Object storage | DB stores metadata, permissions, and reference paths |

**Never copy an entire LDAP entry into a SQL table and let both sides edit the same field without ownership rules.** If you must cache employee data in the app DB, store only a minimal projection, record the sync timestamp, and define refresh, conflict, and deletion policies.

### Linking Data via a Stable Identifier

A SQL table should not use email or DN as a long-lived identity if either can change:

```sql
CREATE TABLE app_user_preferences (
    subject_key VARCHAR(200) PRIMARY KEY,
    theme VARCHAR(20) NOT NULL DEFAULT 'system',
    language_tag VARCHAR(20) NOT NULL DEFAULT 'vi'
);

CREATE TABLE app_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    subject_key VARCHAR(200) NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`subject_key` requires a **stable value** per the system's identity mechanism, such as mapping from the **OIDC `issuer + subject`** pair or a non-reused internal user ID. Do not assume all IdPs share the same `sub` across issuers or that `sub` always equals LDAP `uid`.

This is only an illustrative schema. Production requires constraints, foreign keys to internal user tables if any, indexes, state transitions, currency handling, timezone/audit columns, and domain-appropriate transactions.

## 10. Spring Data LDAP: Querying the Directory Without Mixing into the SQL Domain

When the application already has an LDAP server and needs lookups, add the Spring Boot dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

Test environment configuration:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_READ_BIND_DN}"
    password: "${LDAP_READ_BIND_PASSWORD}"
```

In production, verify TLS/hostname/CA certificates, manage passwords with a secret manager, and configure appropriate timeouts and connection limits; the domain name here is purely illustrative. A bind account used to read the directory should not have permission to change passwords or modify groups if the service only performs lookups.

### 10.1. Mapping Entries with ODM

```java
package com.example.directory.ldap;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

`@Entry`, `@Id`, and `@Attribute` belong to **Spring LDAP ODM**, not JPA. `@Id` uses `javax.naming.Name` — the **entry's DN**, distinct from `Long`/`UUID` keys commonly used in an RDBMS.

A repository:

```java
package com.example.directory.ldap;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
```

This example uses `List` to avoid assuming `uid` is unique across **the entire search scope**. If the system guarantees uniqueness, the business API can require a single result and report a conflict when multiple matches occur.

### 10.2. Using `LdapTemplate` When Only a Few Attributes Are Needed

Not every screen needs to load the full entity. For directory autocomplete, only `uid`, `cn`, and `mail` are needed:

```java
package com.example.directory.service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.stereotype.Service;

@Service
public class PeopleDirectoryReader {

    public record PersonCard(
        String uid, String commonName, String email
    ) {}

    private final LdapOperations ldap;

    public PeopleDirectoryReader(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public List<PersonCard> findByUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid UID");
        }

        return ldap.search(
            query()
                .base("ou=people")
                .attributes("uid", "cn", "mail")
                .countLimit(10)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            (AttributesMapper<PersonCard>) attrs ->
                new PersonCard(
                    (String) attrs.get("uid").get(),
                    (String) attrs.get("cn").get(),
                    readOptional(attrs, "mail")
                )
        );
    }

    private static String readOptional(
            Attributes attrs, String name)
            throws javax.naming.NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : (String) attribute.get();
    }
}
```

**Why is this approach appropriate?**

- `LdapOperations` is the interface; `LdapTemplate` is typically the implementation provided by Spring Boot.
- `query().base("ou=people")` narrows the search region; Spring LDAP DNs may be resolved relative to `spring.ldap.base=dc=example,dc=org`.
- `where("uid").is(uid)` builds the filter safely from the value, avoiding manual concatenation `"(uid=" + uid + ")"` that risks **LDAP filter injection**.
- `attributes(...)` requests only needed fields, reducing the amount of PII fetched.
- `countLimit(10)` only caps the results of **a single search**, not LDAP pagination.
- `mail` is an optional attribute; the mapper checks for null.
- If an LDAP ACL forbids reading an attribute needed for mapping, handle it according to policy instead of assuming it is always present.

To read multiple pages, use the **LDAP Simple Paged Results Control** (RFC 2696) when supported by the server; do not assume Spring Data LDAP repositories support `Pageable`/`Sort` like JPA. According to Spring Data LDAP documentation, paging and sorting **are not directly supported on LDAP repositories**.

For DN input, use `LdapNameBuilder` instead of concatenating DN strings; DN escaping under RFC 4514 **differs** from LDAP filter escaping under RFC 4515.

Sources: [Spring LDAP ODM](https://docs.spring.io/spring-ldap/reference/odm.html), [Spring Data LDAP — Repositories](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html), [Spring LDAP — Advanced Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).

## 11. Why Not Use LDAP for Order Transactions?

A hypothetical purchasing workflow needs to:

1. Create an `Order`;
2. Create an `OrderLine`;
3. Decrement inventory;
4. Record a ledger entry or payment status;
5. Guarantee that if any mandatory step fails, business data is never left in a partial state.

SQL databases are designed to use transactions and constraints for this style of operation. Simulated SQL:

```sql
BEGIN;

INSERT INTO app_orders (subject_key, total_amount, status)
VALUES ('identity-provider|subject-42', 250000, 'PENDING');

-- In a real schema there are also order_lines, inventory,
-- constraints, locking/concurrency policies, and auditing.
-- Decrementing inventory must check remaining quantity.

COMMIT;
```

The snippet above **is not a complete payment workflow**—it merely illustrates an RDBMS transaction boundary. In a real system, payment gateway handling also requires idempotency, outbox/saga patterns, or other workflows because external bank transactions do not participate in the local DB transaction either.

If you tried forcing orders into LDAP:

- You would need custom `objectClass`/schemas, naming/DIT design, and mappings that offer little benefit for order data.
- You would lack JOINs, relational constraints, and standard multi-entry transactions as needed.
- Monthly reports, totals per customer, and product analytics are awkward with LDAP filters.
- High update and audit volume could create write loads misaligned with directory design.

**Principle:** never put core transactional domains into LDAP merely because LDAP has `Add`/`Modify`. Being able to write an entry does not make it the right solution for the entire business domain.

## 12. Only Using LDAP When the Organization Already Has a Directory: Yes or No?

**Not necessarily.** Evaluate specific conditions:

### Integrate an Existing Directory When

- Identities, groups, and OUs are already governed by an identity/IT team.
- An LDAP API and valid access permissions exist, and required attributes are readable.
- The schema is stable with an official extension process.
- Other systems need directory consistency; avoid creating duplicate copies with independent write permissions.
- Replication latency and availability meet requirements.
- An operations team manages TLS, backups, schemas, ACLs, incidents, and capacity.

### Consider Alternatives When

- Only a small app needs emails and UI preferences; running a dedicated LDAP server increases operational cost.
- New business fields appear every week with flexible document-like structures.
- Business workflows need multi-table JOINs/transactions or heavy analytics.
- All user logins already go through an OIDC IdP and the app needs no direct directory attributes.
- The directory is an unmaintained legacy system lacking TLS/ACLs/observability, creating risky dependencies.
- Data must span regions or tenants with permission models the current directory cannot support.

**A hybrid choice works well:** use LDAP as the **identity lookup source**, an IdP as the **authentication source**, and SQL as the **application data store**. Simplicity comes from clear ownership, not necessarily from having "only one database."

## 13. Performance and Search: LDAP Filters Are Not Every Kind of Search

LDAP supports certain strong protocol-level search conditions:

```ldap
(&(objectClass=inetOrgPerson)(sn=Nguyen)(mail=*))
```

Meaning:

- `&`: all conditions must match;
- `objectClass=inetOrgPerson`: entry of the user class;
- `sn=Nguyen`: matches according to the attribute's matching rule;
- `mail=*`: has a `mail` value;
- Base DN and scope determine **which branch of the tree** is searched.

Using Spring LDAP:

```java
var search = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("sn").is("Nguyen");
```

For exact lookups or properly indexed prefix/substring queries, a directory can perform well.

However, when requirements include:

- Relevance scoring and ranking;
- Typo tolerance;
- Vietnamese or multilingual tokenization/stemming;
- Multi-field search with boosts, weights, and facets;
- Aggregating statistics across millions of logs and time-series data;

consider a dedicated **search engine/OLAP** built for those workloads. You can periodically or event-driven index permitted fields from LDAP into a search engine, provided that:

- You never copy passwords, secrets, or sensitive attributes into the index.
- The search index is derived data and can become stale; maintain sync and deletion policies.
- Per-user view permissions must still be enforced when returning results, not solely delegated to the index.
- You handle entry renames/moves, duplicates, and deletions rather than only "append-only INSERTs."

### LDAP Pagination Is Not SQL Offset Pagination

`countLimit(100)` caps results, not `OFFSET 100`. If the directory supports **RFC 2696**, clients can use the Paged Results Control and cookie. The cookie is opaque and may depend on server/connection state; maintain the proper context across the sequence. Do not rely on repository `PageRequest` as you would with JPA.

Moreover, LDAP pagination does not guarantee an immutable snapshot if entries are added or deleted between page fetches. If you need strongly consistent reporting snapshots, an analytical store or RDBMS with proper transaction/snapshot isolation is far easier to work with.

## 14. Security: Picking the Right Source Is Not Enough

LDAP holds **identity data** and can be critical organizational security infrastructure. Any architecture using LDAP must address at least:

| Risk | Required Control |
| --- | --- |
| Bind password sent over an unprotected channel | **LDAPS/StartTLS**, verify CA certificates and hostnames |
| Overly broad service account | Least privilege, separate read/write accounts, ACLs by subtree/attributes |
| LDAP filter injection | `LdapQueryBuilder` and RFC 4515 value escaping; never concatenate raw filters |
| DN injection / out-of-OU access | `LdapNameBuilder`, OU allowlist, verify tenant and caller |
| User enumeration | Authorize before lookup, rate limit, responses that do not leak account existence outside permissions |
| Slow permission revocation | Monitor replication lag/cache, authoritative read path for sensitive checks |
| Credential/logging leaks | Never log passwords, raw tokens, or sensitive PII/attributes; use correlation IDs |
| Pool exhaustion/DoS | Max connections, timeouts, search limits, indexed bases/filters |
| Incorrect schema/custom attributes | Schema change governance, migrations/tests, and update permissions |

**Having an LDAP group does not replace application authorization.** For example, a user in `cn=finance` is not necessarily permitted to view invoices for every subsidiary. Conditions like "same tenant," "assigned task," or "object-level permissions" may need checks in app policy or the business database.

### Do Not Share User Credentials Directly Between Stores

If logging in via an IdP, the application has no need to collect LDAP passwords. If a legacy system authenticates via LDAP Bind, use Spring Security LDAP mechanisms with TLS/credential protection—never store passwords in the app DB or build homegrown `userPassword` comparisons.

A service that only reads employee information should use a **read-only service account**. Never casually enable pooling for per-user authenticated connections with varying credentials; understand the security context of pooled connections.

## 15. Availability, Replication, and Consistency Must Factor into the Decision

Many directories use replication across multiple nodes to serve searches. However:

- **Replication does not mean data on every replica is immediately up to date.**
- Providing a list in `spring.ldap.urls` may allow Java JNDI to try another URL **when creating a context**; it does not safely replay an in-flight operation.
- When an `Add`/`Modify` loses its response, the server may have already committed the write. The outcome must be treated as **unknown** until reconciled.
- Read-after-write against a lagging replica can return stale data.
- A read-only replica does not automatically become a writer if the leader goes down.
- Connection pools can hold stale connections; configure validation, timeouts, and limits.

Example: an application disables an account on writer A, then reads lagging replica B and sees the account still active. If authorization relies on B, the revoked permission may still appear valid. This is a **security + consistency** question, not just `LdapTemplate` configuration.

If the organization requires permission changes to take effect within tight bounds, examine the **directory topology, IdP/app caching mechanisms, and authorization check paths**—never assume every LDAP read has identical freshness.

## 16. Avoiding "Two Sources of Truth" in Hybrid Systems

An application combining LDAP and SQL needs an **ownership contract** for each data category.

Example:

| Field or Behavior | Owner | Where Are Replicas Used? |
| --- | --- | --- |
| Employee full name | HR/directory per organizational policy | Display cards in app, cache with TTL |
| Locked account / enterprise groups | Directory/IdP per policy | Authorization view with expiry and invalidation |
| App language, theme | Application SQL | No need to write into LDAP |
| Orders, payment status | SQL/order service | Search index / reporting read model |
| Profile search keywords | PII-controlled search index | Versioned with refresh/delete policy |

**Avoid this pattern:**

```text
App A updates mail in LDAP.
App B updates mail in SQL.
Two-way sync job runs every hour.
Neither system is designated as the data owner.
→ Conflicts, overwriting newer values, and hard-to-trace bugs.
```

Instead:

1. Designate the **source of truth** for each field.
2. Pick **one primary sync direction**; if two-way is required, define explicit conflict/version rules.
3. Use stable IDs and maintain mappings across `issuer + sub`, enterprise person IDs, and LDAP DNs accounting for DN changes.
4. Establish idempotency and checkpoints for provisioning.
5. If using events/outbox from SQL to LDAP, embrace **eventual consistency** and handle retries/compensation.
6. Update/delete PII copies per security/retention policy; never let indexes/caches retain revoked data past expiry.
7. Monitor data drift and maintain a reconciliation process.

Do not assume a `@Transactional` annotation on a Spring service rolls back both JDBC and LDAP operations together. They are separate resources; the design needs **distinct transaction boundaries** and stateful coordination where required.

## 17. Architectural Decision Scenarios

### Scenario A — Internal Directory with Existing Active Directory

**Requirement:** look up employees, emails, OUs, and groups for display in a Java application.

**Recommendation:** use an organization-approved LDAP/Directory API to **read** data; Spring Data LDAP repositories or `LdapTemplate` work well. Verify schema/LDAP group semantics and read permissions. Keep login on the organization's IdP/SSO if one already exists.

**Avoid:** building a parallel writable SQL user table for names and groups and running ad-hoc two-way sync.

### Scenario B — E-Commerce Website with Cart and Payments

**Requirement:** customers buy items, update inventory counts, generate invoices, process refunds, and audit transactions.

**Recommendation:** an RDBMS is the primary business store; an IdP can handle login. LDAP offers no specific advantage for core transactions, especially if the organization does not already run a directory.

**Avoid:** building an LDAP directory to model `Order`/`OrderLine`.

### Scenario C — SaaS Application Needing SSO, MFA, and Social Login

**Requirement:** users sign in via enterprise or social identities and receive tokens for APIs.

**Recommendation:** select an IdP supporting OIDC and configure Spring Security; if an enterprise has an internal LDAP directory, the IdP can connect to LDAP as an identity source. Do not force every microservice to perform LDAP Bind itself.

### Scenario D — Profiles Customized per Entity Type

**Requirement:** each customer has different custom fields, and schemas evolve per feature.

**Recommendation:** a document database or RDBMS with JSON/validation depending on relational and transactional strength. Only use LDAP if the objects are genuinely directory entries, schemas are governed, and LDAP interoperability is required.

### Scenario E — Fuzzy Keyword Search for Products or Employees

**Requirement:** multilingual autocomplete, typo tolerance, relevance ranking.

**Recommendation:** a search engine for the search experience, indexed from authoritative sources. If an LDAP directory is the employee source, extract only attributes authorized for processing.

### Scenario F — Provisioning Employees Across Multiple Systems

**Requirement:** when HR adds an employee, SaaS systems must create accounts or revoke permissions in sync with status.

**Recommendation:** an identity provisioning architecture using HR/IdP, SCIM, or supported connectors; LDAP may serve as a destination or source in the workflow. Ensure stable identities, idempotency, conflict policies, compensating rollbacks, and auditing. Do not treat a successful LDAP Add as completion of the entire workflow.

### Scenario G — Financial Document Access Permissions

**Requirement:** employees in `cn=finance` can view reports **only for their assigned legal entities**.

**Recommendation:** the LDAP group can provide an **input signal**, while per-document/per-entity rules require application-level authorization against business data. Revoked groups must account for cache and replication delays.

### Scenario H — Caching Common Directory Queries

**Requirement:** every API request reads `uid`/`mail` and the directory is under heavy load.

**Recommendation:** before adding a cache, inspect indexing, base/scope, connection pooling, and query counts. If caching is needed, configure TTL/invalidation, mask PII, and assess impact when permissions or identities change. Never treat the cache as the source of truth or trust locked-account data indefinitely.

## 18. Validating the Decision with a Proof of Concept

To avoid deciding solely from marketing docs, build a **small PoC** with data, queries, and connection paths matching expected production.

### Test Setup

- A test LDAP server with matching schemas, OUs, and users/groups; never use real employee data.
- A test RDBMS for orders and preferences, together with the Spring Boot application.
- Diverse requests: exact DN lookup, `uid`/`mail` search, group lookup, single-attribute modify, multi-row SQL transaction.
- Failure scenarios: dropped LDAP connections, replica lag, renamed/moved entries, schema error responses, and referrals if present in topology.
- Measure p50/p95/p99 latency, throughput, connection counts, CPU, memory, and result codes; **do not extrapolate** from a single run.

### Suggested Test Matrix

| Test | What to Verify |
| --- | --- |
| **P1 — Exact lookup** | Read entry by exact DN checking `cn`/`sn`/`mail` and ACLs |
| **P2 — Indexed search** | Query `uid`/`mail` in a narrow OU and measure latency |
| **P3 — Broad search** | Enforce size/time limits, avoiding unnecessary full-directory scans |
| **P4 — Mapping** | `@Entry`, `@Id Name`, and `@Attribute` align with schema |
| **P5 — Invalid create** | Missing `sn` is rejected; no directory clutter left behind |
| **P6 — Atomic Modify** | Multiple attributes on one entry update atomically |
| **P7 — Multi-step workflow** | LDAP + SQL do not auto-rollback together; recovery state works |
| **P8 — Network** | Timeouts/lost responses classified properly; no blind write retries |
| **P9 — Replica** | During read-after-write, replica results can be stale |
| **P10 — Security** | Bind credentials over TLS, ACLs, filter injection, PII exposure |
| **P11 — Entity rename** | DN changes while stable business identity remains linked properly |
| **P12 — SSO/Provisioning** | OIDC/SCIM paths follow their contracts without confusion with LDAP Bind |
| **P13 — Search experience** | When ranking/typos matter, a dedicated search engine fulfills requirements |
| **P14 — Operational cost** | Backup, HA, monitoring, schema migrations, and owning team readiness |

A unit test with a mocked repository cannot prove LDAP schemas, ACLs, TLS, query indexes, or replication work. You need integration tests against a test directory with server-specific configurations and final-state verification.

### Checking LDAP Queries with Command-Line Tools

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=test-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=linh))" \
  dn uid cn sn mail
```

Use `-W` to prompt interactively for the password rather than putting secrets on the command line. Configure trust chains/hostnames before accessing LDAPS. On some servers, a valid search filter lacking an index or read permissions may still return slow or empty results.

## 19. Misconceptions to Eliminate

| Misconception | Reality |
| --- | --- |
| "LDAP is SQL, just with tree-shaped data." | LDAP is a directory protocol with its own DNs, schemas, and filters; it has no SQL JOINs or transactions like an RDBMS |
| "LDAP is faster than SQL for every people-lookup query." | Depends on indexes, schemas, network, base/scope, load, and operations |
| "If you use LDAP, you don't need an Identity Provider." | IdP/OIDC handles login federation, MFA, and tokens; LDAP may simply serve as an identity source |
| "Once you have OIDC, you never need LDAP." | Apps sometimes still need attributes/groups outside tokens or legacy directory integration |
| "SCIM is a database replacing LDAP." | SCIM is an HTTP provisioning protocol that can run in front of a directory |
| "A DN is a permanent immutable key." | Renaming or moving an entry can change its DN |
| "LDAP does not support writes." | LDAP supports Add/Modify/Delete/ModifyDN; the question is whether workload and consistency fit |
| "Every LDAP write has multi-entry transactions." | `ModifyRequest` is atomic for one entry; multi-entry transactions are product extensions/special mechanisms |
| "Spring Data LDAP repositories paginate like JPA." | LDAP repositories do not directly support paging/sorting per Spring docs; separate RFC 2696 controls exist |
| "An LDAP group equals complete business authorization." | Apps need policy/tenant/object-level authorization and fresh group data |
| "Putting all user data into a SQL cache makes things simpler." | If both SQL and LDAP can update the same field, source-of-truth conflicts arise |
| "`@Transactional` JDBC rolls back LDAP too." | JDBC transactions do not cover LDAP or IdP/SCIM |
| "Email is a stable user ID." | Emails can change, be reused, or lack uniqueness across application boundaries |
| "Enabling LDAP pooling solves all load problems." | You still need query/index design, connection quotas, timeouts, and concurrency limits |

## 20. Self-Assessment Exercises

**Question 1.** A company already has a standard LDAP directory and needs a Java application to look up employees by `uid` and `mail`. Which approach do you choose?

**Suggested Answer:** Use a Spring Data LDAP repository or `LdapTemplate` to read the directory under the appropriate OU; project minimal attributes, use a read-only service account, LDAPS/StartTLS, and safe filters. Do not create a parallel writable identity database unnecessarily.

**Question 2.** An application must update an order and inventory in the same transaction. Why should LDAP not be the default choice?

**Suggested Answer:** It requires multi-record transactions/constraints and transactional domain relationships/reporting. An RDBMS is a much better fit; baseline LDAPv3 lacks universal multi-entry transactions.

**Question 3.** An application requires SSO login with MFA. Should all microservices call LDAP Bind directly?

**Suggested Answer:** Not as a default. Integrate an IdP/OIDC using standard tokens and authorization; the IdP can connect to LDAP on the backend.

**Question 4.** If an employee moves from `ou=sales` to `ou=engineering`, should you update thousands of orders because they used the full DN as a foreign reference?

**Suggested Answer:** That design is flawed. Link using a stable business ID or identity provider subject mapping; a DN only reflects current directory location.

**Question 5.** A profile search screen needs typo tolerance and Vietnamese relevance ranking. Are LDAP filters enough?

**Suggested Answer:** Not the right tool for complex ranking/analyzers. Use a search engine with an index derived from LDAP while preserving ACLs and sync/deletion policies.

**Question 6.** After adding an employee on the LDAP writer, the app reads a replica and gets `existsById=false`. Can we conclude the Add never happened?

**Suggested Answer:** No. The replica may not have synced yet. Read from an authoritative source, inspect replication, and reconcile by identity, especially if the client lost a response.

**Question 7.** Should UI preferences like `darkMode` or `languagePreference` used by a single web app be stored in LDAP or SQL?

**Suggested Answer:** Usually store them in the application's data store, such as SQL; do not extend the identity schema just for app-specific features when there is no shared/centralized need.

**Question 8.** Can SCIM and LDAP appear together in an employee onboarding workflow?

**Suggested Answer:** Yes. SCIM is a provisioning protocol, and LDAP can serve as a source or destination directory; manage stable IDs, ownership policies, updates/deletions, and security carefully.

## 21. Final Selection Checklist

- [ ] Distinguished **LDAP protocol**, directory servers, IdP/OIDC, SCIM, and database categories.
- [ ] Identified which data genuinely qualifies as **directory data**: users, groups, devices, services.
- [ ] Established the **source of truth** for each field and who is authorized to update it.
- [ ] Evaluated DN/RDN, OUs, `objectClass` schemas, `MUST/MAY`, and stable ID requirements.
- [ ] Confirmed primary queries fit LDAP base/scope/filters rather than needing JOINs, analytics, or full-text ranking.
- [ ] Defined the single-`ModifyRequest` atomicity boundary versus multi-record transaction needs.
- [ ] Considered IdP/OIDC for modern login flows instead of rolling custom LDAP Bind authentication.
- [ ] Considered SCIM/connectors and idempotency mechanisms for provisioning workflows.
- [ ] Configured Spring LDAP/repositories with proper base DNs, mappings, and filter escaping.
- [ ] Prevented SQL, caches, search indexes, and LDAP from simultaneously writing the same field without conflict policies.
- [ ] Established PII, ACL, TLS, secret management, anti-enumeration, and rate-limiting controls.
- [ ] Planned for replication/read-after-write, failover, timeouts, pooling, and stale data.
- [ ] Designed rename/move/delete workflows, identifier mappings, and cleanup of derived data copies.
- [ ] Benchmarked against realistic workloads/SLIs and ran integration tests on a test directory.
- [ ] Accounted for long-term operational costs, ownership, monitoring, backups, and migration paths.

## Official Documentation for Further Study

- [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html)
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html)
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html)
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html)
- [RFC 2798 — inetOrgPerson Object Class](https://www.rfc-editor.org/rfc/rfc2798.html)
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html)
- [RFC 5805 — LDAP Transactions (Experimental)](https://www.rfc-editor.org/rfc/rfc5805.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Boot — LDAP Auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [OpenID Connect Core 1.0 — Authentication layer](https://openid.net/specs/openid-connect-core-1_0.html)
- [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644.html)
