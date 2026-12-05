# Component Map: ContextSource, LdapTemplate, ODM, and Repository

When getting started with **Spring Data LDAP**, a Java developer commonly encounters four names side by side: `ContextSource`, `LdapTemplate`, **ODM (Object-Directory Mapping)**, and `LdapRepository`. They are not four independent ways to connect to LDAP. They are **components with distinct responsibilities** that collaborate over the same connection so an application can search, read, map, and update entries in a directory service.

For example, an internal system needs to find an employee by `uid`, display their full name and email, and provide an admin feature to update phone numbers. The design question is not merely "which library should I use?"—it is: **what creates the LDAP context, what executes the search, what turns attributes into Java objects, and what provides data access methods to the service?**

This **Overview** lesson maps out those components within the **SPRING_DATA_LDAP** module. The module's scope covers repositories, hierarchical entry mapping, DNs, `objectClass`, schemas, `LdapTemplate` queries, CRUD, safe filters, connection security, and testing with a directory. The goal is to help you pick the right API for each role, avoid confusing Spring Data LDAP with an authentication system, and avoid mechanically applying JPA thinking to a directory.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the roles of `ContextSource`/`LdapContextSource`, `LdapTemplate`, LDAP ODM, and `LdapRepository`.
2. Read the flow diagram from controller/service to the LDAP server, including where JNDI, DNs, schemas, and bind accounts fit.
3. Configure Spring Boot to share an LDAP connection between templates and repositories.
4. Write an `@Entry` entity, a repository, and an example querying directly via `LdapTemplate`.
5. Distinguish manual `AttributesMapper`/`ContextMapper` mapping from automatic ODM entity mapping.
6. Choose a repository, a template, or both depending on search, CRUD, filter, and data projection needs.
7. Identify control points: base DN, schema/`objectClass`, ACLs, TLS, query injection, and integration testing.

## 2. Overall Component Map

~~~mermaid
flowchart TD
    Client["HTTP client / batch job"] --> Service["Business Service<br/>validation + authorization"]
    Service --> Repo["Spring Data LDAP<br/>LdapRepository"]
    Service --> Template["Spring LDAP<br/>LdapTemplate"]
    Repo --> ODM["LDAP ODM<br/>@Entry, @Id, @Attribute"]
    ODM --> Operations["Spring LDAP operations<br/>mapping + query execution"]
    Operations --> Source["ContextSource<br/>LdapContextSource"]
    Template --> Source
    Source --> JNDI["JNDI / LDAP context"]
    JNDI --> Server["LDAP directory server<br/>DN + attributes + schema + ACL"]
~~~

The diagram illustrates **responsibility relationships**, not a strict contract that a repository always executes one fixed sequence of calls in the exact order shown. Under the hood, Spring Data LDAP leverages Spring LDAP components to build queries, perform ODM mapping, and interact with the directory. `LdapTemplate` is the convenient LDAP operations API, while `ContextSource` supplies connection contexts for those operations.

An easy way to remember them:

| Component | Question It Answers | Example APIs |
| --- | --- | --- |
| **`ContextSource`** | "How do I obtain a connection context to the directory?" | `LdapContextSource`, URL, base DN, bind DN/credentials, JNDI environment. |
| **`LdapTemplate`** | "Which search, lookup, or entry modification should be sent?" | `search`, `lookup`, `bind`, `modifyAttributes`, `unbind`. |
| **LDAP ODM** | "Which Java object does an LDAP entry map to?" | `@Entry`, `@Id`, `@Attribute`, `@DnAttribute` when needed. |
| **`LdapRepository`** | "Which data access interface does the service need?" | `findById`, `findAll`, `save`, `delete`, `findByUid`. |

**Naming note:** `ContextSource` and `LdapTemplate` belong to **Spring LDAP**; repositories and Spring Data integration for LDAP belong to **Spring Data LDAP**; ODM annotations come from the `org.springframework.ldap.odm.annotations` package. Using Spring Data LDAP does not make `LdapTemplate` redundant.

## 3. The Directory Layer: The Underlying Data Accessed by All Components

Before diving into Java, you need to know what the application will read. An LDAP directory stores entries in a **Directory Information Tree (DIT)**. Each entry has a **Distinguished Name (DN)** and attributes constrained by a schema.

Example:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-reader
~~~

A user entry illustrated in LDIF:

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
telephoneNumber: +84-28-1234-5678
~~~

Details to distinguish:

- **Full DN:** `uid=lan,ou=people,dc=example,dc=org` is the entry's name in the tree.
- **RDN:** `uid=lan` is the name component relative to the parent entry `ou=people,...`.
- **Attributes:** `uid`, `cn`, `sn`, `mail`, and `telephoneNumber` are the entry's data.
- **`objectClass`:** defines the schema classes the entry conforms to; for example, `inetOrgPerson` inherits requirements from other classes.
- **Schema:** specifies allowed/required attributes, value syntaxes, and matching rules.
- **ACL:** the server decides whether the bound identity is permitted to search, read, add, modify, or delete entries/attributes.

Not all LDAP servers use `inetOrgPerson` and `uid`. Active Directory has its own schemas, group/member conventions, and login attributes; applications must adapt configuration and mappings to the actual server.

### Three Types of "Base" Often Confused

| Concept | Example Value | Meaning |
| --- | --- | --- |
| **Context base** | `dc=example,dc=org` | Root configured on `LdapContextSource`/Spring Boot. |
| **Entity base** | `ou=people` | Relative location of an `@Entry` class beneath the context base. |
| **Search base** | `ou=people` | Branch searched by a specific `LdapTemplate.search(...)` call. |

If `spring.ldap.base=dc=example,dc=org` is already set, passing `ou=people` to the entity/search is enough to target `ou=people,dc=example,dc=org`. Do not repeat the full context base inside relative DNs and accidentally create an invalid path.

## 4. `ContextSource`: Where the Connection Starts

`org.springframework.ldap.core.ContextSource` is the **contract for obtaining an LDAP context**. A common implementation is `org.springframework.ldap.core.support.LdapContextSource`.

It involves:

1. **URL:** host and protocol, e.g., `ldaps://ldap.example.org:636`.
2. **Base DN:** root used to resolve relative DNs.
3. **Bind identity:** DN/credentials of the application account used for standard operations.
4. **Connection environment:** JNDI properties, timeouts, and other appropriate settings.

`ContextSource` is **not a repository** and **does not execute business queries on behalf of services**. It creates/provides contexts so upper layers can communicate with the LDAP server via JNDI.

### 4.1. Configuration with Spring Boot

Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

A least-privilege read account might have the DN `cn=app-reader,ou=services,dc=example,dc=org`. The configuration above uses environment variables or a secret manager; never store real passwords in Git.

With the appropriate starter and auto-configuration, Spring Boot can provide `LdapContextSource` and `LdapTemplate` beans ready to inject into services. If the application defines custom beans of the same type or connects to multiple directories, check auto-configuration conditions and use `@Qualifier`/explicit wiring rather than assuming all beans automatically point to the same source.

### 4.2. What `ContextSource` Does Not Automatically Guarantee

- **TLS:** an `ldap://` URL alone does not enable encryption. `ldaps://` uses TLS from the start; StartTLS must be configured explicitly. Verify CAs/hostnames and the JVM truststore.
- **Connection availability:** the server may go down, time out, or return bind errors. `ContextSource` does not turn every error into an empty result.
- **Failover:** configuring multiple URLs does not guarantee an in-flight operation seamlessly switches servers or retries safely.
- **Access permissions:** a successful bind does not mean the account can read or modify every attribute.
- **Multi-entry transactions:** LDAP does not gain relational-database-style transactions simply because `ContextSource` is present.

The application must separate connection error handling, access permissions, and business logic; do not push those responsibilities onto a connection bean.

## 5. `LdapTemplate`: Performing LDAP Operations Without Repetitive JNDI

`LdapTemplate` implements `LdapOperations`, providing a higher-level API for working with LDAP. Instead of manually creating a `DirContext`, managing resources, and iterating `SearchResult` via raw JNDI in every service, you use the template and a mapper.

### 5.1. Operation Groups

| Group | Example Method | Purpose |
| --- | --- | --- |
| **Search** | `search(query, mapper)` | Searches entries by base, filter, scope and maps each result. |
| **Lookup** | `lookup(dn, mapper)` | Reads a single entry when its DN is already known. |
| **Create** | `bind(dn, object, mapper)` or suitable overload | Adds a new entry subject to schema/ACLs. |
| **Update** | `modifyAttributes(dn, modifications)` | Adds, replaces, or removes attributes on an existing entry. |
| **Delete** | `unbind(dn)` | Deletes an entry by DN if permitted by the server. |
| **Rename** | `rename(oldDn, newDn)` | Renames an RDN or moves an entry depending on directory capabilities. |

Exact method names and overloads depend on the Spring LDAP version; the table shows **operation groups**, not every API signature. More importantly, the template **does not bypass ACLs/schemas** and does not perform HTTP authorization checks.

### 5.2. Querying Directly via `LdapTemplate.search`

Example when you only need to return a DTO with display name and email, without a full entity:

~~~java
public record PersonSummary(String uid, String displayName, String email) {}
~~~

~~~java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonLookupService {
    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 128) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "mail")
                .countLimit(20)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                optionalString(attrs, "uid"),
                                optionalString(attrs, "cn"),
                                optionalString(attrs, "mail")));
    }

    private static String optionalString(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : (String) attribute.get();
    }
}
~~~

Reading the flow:

1. The service validates the `uid` format at the application layer.
2. `LdapQueryBuilder` constructs the filter `(&(objectClass=inetOrgPerson)(uid=<value>))`, escaping the `uid` value. Never build filters by string concatenation from untrusted input.
3. `base("ou=people")` restricts the search branch beneath the context base.
4. `attributes(...)` requests only the attributes needed by the DTO; `countLimit(...)` prevents returning too many entries.
5. `LdapTemplate` obtains an LDAP context from `ContextSource`, executes the search, and invokes `AttributesMapper` for each entry.
6. The service receives a list of `PersonSummary`, not an "authenticated" object.

`optionalString` demonstrates keeping `null` when an attribute is not returned. In production code, establish clear rules for required vs. optional fields; a missing field may result from schema rules, ACLs, or projections rather than the entry simply lacking a value.

### 5.3. When You Also Need the DN: `ContextMapper`

`AttributesMapper` receives only the attribute set. If you need the entry's DN as well, use `ContextMapper` with `DirContextOperations`:

~~~java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.query.LdapQueryBuilder;

List<String> identities = ldapTemplate.search(
        LdapQueryBuilder.query()
                .base("ou=people")
                .where("uid").is("lan"),
        (ContextMapper<String>) source -> {
            DirContextOperations entry = (DirContextOperations) source;
            return entry.getDn() + " | "
                    + entry.getStringAttribute("cn");
        });
~~~

This snippet illustrates the method body where `ldapTemplate` is already available. `entry.getDn()` is typically the DN relative to the context base; do not assume it is already the full DN including `dc=example,dc=org`. For multi-step mappers, you can extend `AbstractContextMapper<T>` and override `doMapFromContext(DirContextOperations)` to avoid repeated casting.

**In summary:** `LdapTemplate` returns Java objects via custom mappers, but a manual mapper is **not LDAP ODM**. ODM is the annotation/metadata-based entity mapping mechanism covered next.

## 6. LDAP ODM: Turning an Entry into a Java Entity

**Object-Directory Mapping (ODM)** is an annotation-based mechanism for mapping between LDAP entries and Java objects. It resembles ORM in the idea of mapping data to classes, **but does not turn LDAP into a relational database**.

### 6.1. Core Annotations

| Annotation | Responsibility |
| --- | --- |
| `@Entry` | Marks a class as mapped from an entry, declaring its relative base and `objectClasses`. |
| `@Id` | Marks the entity's DN field, typically `javax.naming.Name`. |
| `@Attribute` | Maps a Java field to an LDAP attribute, e.g., `mail`. |
| `@DnAttribute` | Helps map values within DN/RDN components to fields when required by the model. |
| `@Transient` | Marks fields excluded from directory mapping when appropriate. |

In Spring LDAP, these annotations reside in `org.springframework.ldap.odm.annotations`. **`@Id` here is not JPA's `jakarta.persistence.Id`**; LDAP entities are identified by their DN.

### 6.2. Writing the `PersonEntry` Entity

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=people",
        objectClasses = {
            "top", "person", "organizationalPerson", "inetOrgPerson"
        })
public class PersonEntry {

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

    public PersonEntry() {
        // No-arg constructor for framework mapping.
    }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

In this example:

- `@Entry(base = "ou=people")` tells the framework the entry type and mapping scope.
- `@Id Name dn` represents the entry's identifying position in the directory, not an auto-incrementing ID.
- `@Attribute(name = "cn")` explains why the Java field `commonName` pulls data from the LDAP attribute `cn`.
- `objectClasses` must align with the server schema. An `inetOrgPerson` entry must satisfy `person` requirements, including mandatory attributes such as `cn` and `sn`.

**Being able to read an entity does not mean you can write any arbitrary entity.** When creating or updating entries, you must ensure a valid DN, schema-required attributes, bind account permissions, and compliance with business policies. Do not store passwords or operational attributes just so ODM has "all fields."

### 6.3. Why Is ODM Not JPA?

| Aspect | LDAP ODM | JPA/ORM |
| --- | --- | --- |
| Underlying model | Directory tree: DN, RDN, entry, attribute, `objectClass`. | Relational tables, primary/foreign keys. |
| Identifier | DN encoding hierarchical structure; may change on rename/move. | Database-managed primary key, typically location-independent. |
| Querying | LDAP search filter + base + scope. | JPQL/SQL, joins, aggregates. |
| Mapping | `@Entry`, `@Attribute`, `@Id`. | `@Entity`, `@Column`, `@Id`. |
| Transactions | Depends on LDAP operations/server; no default RDBMS-style multi-entry transactions. | Database transactions according to the underlying technology. |
| Permissions | LDAP ACLs on entries/attributes and bind identity. | Database privileges, RLS if any, plus application policies. |

Do not design LDAP entity relationships like tables with `@OneToMany` expecting Spring Data LDAP to auto-generate joins. Group–member relationships may be stored as DNs inside an attribute and must be queried and resolved explicitly.

## 7. `LdapRepository`: Data Interface on Top of ODM

Spring Data LDAP lets you define repository interfaces to reduce repetitive entry access code:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    Optional<PersonEntry> findByUid(String uid);
}
~~~

With proper repository scanning configuration, Spring Data LDAP supplies an implementation for this interface. The service calls the repository instead of manually opening LDAP contexts:

~~~java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {
    private final PersonRepository repository;

    public PersonDirectoryService(PersonRepository repository) {
        this.repository = repository;
    }

    public Optional<PersonSummary> findPerson(String uid) {
        return repository.findByUid(uid)
                .map(person -> new PersonSummary(
                        person.getUid(),
                        person.getCommonName(),
                        person.getEmail()));
    }
}
~~~

Benefits:

1. The service receives a clean data-model interface, keeping business logic focused.
2. `findByUid` expresses a query on the entity's `uid` property.
3. The framework uses ODM metadata to map LDAP entries to `PersonEntry`.
4. Repositories provide standard operations such as find-by-ID, listing, saving, and deleting depending on the API, avoiding rewriting common operations in every service.

**Limitations:** repositories do not decide HTTP user roles, do not expand LDAP ACLs, and do not guarantee `uid` is unique across every directory. If `findByUid` is designed to return `Optional<PersonEntry>`, the data must satisfy the single-result expectation; multiple entries sharing the same `uid` within the query scope represent a modeling/search-base issue to address.

### Does a Repository Replace `LdapTemplate`?

No. Both can be used in the same application:

- **Repository:** convenient for well-known entities and common CRUD/search methods.
- **Template:** useful for flexible queries, specialized search bases/scopes, selecting only a few attributes, returning DTOs directly, or precise `modifyAttributes` updates on a single entry.

Choose based on each feature's needs—neither force every query into a repository nor abandon repositories just because some cases call for a template.

## 8. How Does a Request Flow Through the Components?

Scenario: the API `GET /api/directory/people/lan` needs to return Lan's name and email.

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP Client
    participant Service as PersonDirectoryService
    participant Repo as PersonRepository
    participant ODM as LDAP ODM
    participant Ops as Spring LDAP operations
    participant CS as LdapContextSource
    participant LDAP as Directory Server
    HTTP->>Service: findPerson("lan")
    Service->>Repo: findByUid("lan")
    Repo->>ODM: Resolve entity + uid attribute
    ODM->>Ops: Build/execute LDAP query
    Ops->>CS: Obtain LDAP context
    CS->>LDAP: Bind/connect as needed
    Ops->>LDAP: Search under appropriate base
    LDAP-->>Ops: DN + Attributes
    Ops-->>ODM: Entry/results
    ODM-->>Repo: PersonEntry
    Repo-->>Service: Optional<PersonEntry>
    Service-->>HTTP: PersonSummary
~~~

The diagram is an **illustrative flow of responsibilities**, not an assertion that an internal class named "Ops" is a separate public API or that every request opens a new connection. Contexts may be created/reused depending on configuration; internal Spring Data LDAP details vary by version.

What must be enforced at the **service/API**: which profiles the caller is permitted to view. A repository finding an entry via a service account only proves that account can query under the directory's ACLs.

### Same Feature Using the Template

If `PersonLookupService.findByUid(...)` from section 5 returns a DTO via `LdapTemplate`, the shortened flow is:

~~~text
HTTP → Service (authz, validation)
     → LdapTemplate.search(query, mapper)
     → ContextSource → JNDI → LDAP server
     → AttributesMapper → PersonSummary
~~~

This case **does not need to pass through an ODM entity or repository**. It is an intentional choice for simple data projection, not "the repository failing."

## 9. CRUD Operations Map and Choosing the Right Layer

| Business Need | Suggested API | Why? |
| --- | --- | --- |
| Find an employee by `uid`, returning `PersonEntry`. | `PersonRepository.findByUid(uid)`. | Queries by entity attribute and ODM. |
| Retrieve a list of names/emails without needing the full entity. | `LdapTemplate.search(query, AttributesMapper)`. | Reads only the attributes needed by the DTO. |
| Read an entry when its DN is already known. | `LdapTemplate.lookup(dn, mapper)` or matching repository find-by-ID. | Avoids searching by username if the DN is already trusted. |
| Create an entry with a valid schema and DN. | Repository `save` for an appropriate entity or `LdapTemplate.bind`. | Requires `objectClass`, mandatory attributes, and create permissions. |
| Replace **one** attribute on an entry. | `LdapTemplate.modifyAttributes(dn, changes)`. | Expresses ADD/REPLACE/REMOVE precisely without loading/writing the whole entity. |
| Rename an RDN, move an entry. | Corresponding rename/Modify DN API. | DN is a structural name, not merely a string field. |
| Delete an authorized entry. | Repository `delete` or `LdapTemplate.unbind`. | Must account for ACLs, child entries, and business workflows. |
| Queries with AND/OR/NOT filters and custom scope. | `LdapQueryBuilder` + `LdapTemplate`. | Explicit control over base, filter, scope, and projection. |

### Example: Updating a Single Attribute with the Template

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.support.LdapNameBuilder;

public void updateDescription(
        LdapTemplate ldapTemplate,
        String uid,
        String newDescription) {

    // Valid only if the real directory uses RDN uid under the people branch.
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("description", newDescription));

    ldapTemplate.modifyAttributes(dn, new ModificationItem[] {change});
}
~~~

This snippet illustrates a service body with write permission where `ldapTemplate` is ready. Real applications must validate input, enforce authorization, and avoid guessing a DN from `uid` if a user's RDN might be `cn`. When you only have a username, search for the real DN first or use a system-managed identifier key.

**Distinguish `REPLACE_ATTRIBUTE` from `ADD_ATTRIBUTE`:** replacing a multi-valued attribute can overwrite the **entire set of values**, not just one element. The LDAP server always enforces schema and ACL checks.

## 10. Where Does Security Sit on the Map?

A secure application has at least **two permission boundaries**:

~~~text
HTTP request
    |
    v
Spring Security / service authorization:
   is the caller authorized to view or modify this profile?
    |
    v
Repository or LdapTemplate:
   builds proper DN, base, filter, and projection
    |
    v
ContextSource → LDAP server:
   does the bind account have ACLs to read/write that entry/attribute?
~~~

### 10.1. The Connection Account Is Not the HTTP User

In the Spring Boot example in section 4, `spring.ldap.username`/`password` are typically credentials of a **service account**. If an HTTP user logs in as Lan, calling `PersonRepository.findByUid("minh")` does not automatically switch the LDAP connection to Lan's DN. API authorization must be checked separately.

Spring Security LDAP can be used to **locate the user DN and bind to verify passwords** as well as fetch groups/authorities. That belongs to the authentication/authorization flow, not the default role of repositories/ODM. Some applications use OIDC or SAML for login while still using Spring Data LDAP purely to read the directory.

### 10.2. Principle of Least Privilege

- Configure **LDAPS** or **StartTLS** properly with a trusted CA and hostname verification; never disable certificate validation just to "make it work."
- Store bind credentials in a secret manager or environment variables; never log passwords.
- Use a **read-only** account if features only search; separate a write account for admin workflows when needed.
- Restrict ACLs by OU and required attributes; an overly broad service account can leak data through an API if the service lacks authorization checks.
- Request only the fields needed for DTOs; never return raw `Attributes` to clients.
- Constrain attribute names, base DNs, and search scopes using allowlists/server policies; filter builders only handle escaping **values**, not granting query permissions.
- Use `LdapNameBuilder` for dynamic RDNs; DN escaping differs from filter escaping.
- Apply time limits, count limits, paging, and rate limits as appropriate when result sets can be large.

### 10.3. Schema and Lifecycle Are Part of Data Security

Do not use `save`/`modifyAttributes` to arbitrarily overwrite server-managed operational attributes such as `entryUUID`/`objectGUID` or unauthorized security attributes. An LDAP entry can be renamed or moved; its DN changes while the business entity may still be the same person. When syncing to a separate database, do not treat email/uid/DN as an immutable internal key without explicit governance guarantees.

## 11. Testing Layer by Layer

When a query returns empty or errors out, do not blame the repository immediately. Verify from the bottom up:

1. **Directory server:** do the base DN and entry exist? Do schemas and attributes match assumptions?
2. **Connection:** are the URL, TLS/truststore, and bind DN/credentials accurate?
3. **ACLs:** does the account have permission to search/read the requested attributes?
4. **Query:** do the base, scope, filter, and projection cover the target entry?
5. **Mapping:** do `@Entry`/`@Attribute` or the mapper match field names and multi-valued attributes?
6. **Service/API:** are validation, authentication, and authorization rejecting the result intentionally?

### 11.1. Reading the Same Entry with `ldapsearch`

Example using the OpenLDAP client against a test directory:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" dn uid cn sn mail
~~~

`-W` prompts for the password interactively. Compare the output with `PersonRepository.findByUid("lan")` and `LdapTemplate.search(...)`:

- If `ldapsearch` fails to find the entry, check data/schema, base/filter, and LDAP permissions first.
- If `ldapsearch` succeeds but ODM leaves `email` null, check `@Attribute(name = "mail")`, the schema, and projections.
- If a template mapper receives `null`, check whether the attribute was requested/returned and whether the bind account has read permission.
- If Java hits `SSLHandshakeException` while `ldapsearch` succeeds, remember that the JVM and LDAP CLI tools may use different truststores.
- If HTTP returns `403` even though the repository finds the entry, check authorization; that may be the intended security behavior.

Do not perform CRUD operations on an organizational directory without proper authorization, a test plan, and backup/recovery procedures.

### 11.2. Architectural Testing Matrix

| Test | Layer to Verify | Expectation |
| --- | --- | --- |
| Wrong LDAP URL/port. | `ContextSource`, connection. | Recognizable connection error; not silently converted to "user not found." |
| Wrong Bind DN/secret. | Context/bind. | Technical authentication error; never silently fall back to anonymous bind. |
| Wrong `@Entry(base)`. | ODM/repository. | Fails to find entries in the intended branch or DN error; fix mapping. |
| Typo in `@Attribute(name = "cn")`. | ODM. | Field is not mapped properly; caught by data tests. |
| `uid` contains special characters in filter. | Query builder. | Value is escaped; no extra LDAP operators injected. |
| Overly broad search base. | Service/query/ACL. | Never let clients expand it freely; restrict by use case. |
| `mail` missing or hidden by ACL. | Mapping/DTO. | Optional vs. required field rules enforced intentionally. |
| Read-only account calls `modifyAttributes`. | LDAP ACL. | Server rejects the write operation. |
| HTTP user lacks permission to view data. | Spring Security/service. | No data returned even though the LDAP bind account can read it. |
| LDAP server drops connection mid-search. | Connection/app error. | Reports appropriate error type; bounded retry if appropriate. |

### 11.3. Unit Tests and Integration Tests

- **Service unit tests:** mock repositories/templates to test validation, DTO mapping, and service permission boundaries.
- **Mapper unit tests:** use simulated attribute/context data to verify missing fields, multi-valued attributes, and DNs.
- **LDAP integration tests:** use a test directory with matching schema/ACLs/entries to verify repositories and templates query as expected.
- **Security integration tests:** exercise authentication/authorization across roles; test both read-only LDAP accounts and authorized write accounts.

A test that only mocks repositories cannot prove that TLS, bind DNs, schemas, or LDAP search filters work against a real server.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`ContextSource` is the LDAP query client." | It supplies LDAP contexts; queries are typically executed via `LdapTemplate`/repositories. |
| "Once you have a repository, you never need `LdapTemplate`." | The template is useful for flexible searches, DTO projections, modify operations, and specialized tasks. |
| "ODM is JPA and a DN is equivalent to an auto-increment ID." | LDAP ODM maps entries by DN, schema, and attributes; DNs encode hierarchical structure. |
| "`@Entry` automatically creates the LDAP schema." | Schemas are managed by the directory server; annotations must match the real schema. |
| "A successful `findByUid` means the caller is logged in." | Finding an entry is not authentication; Spring Security or an appropriate authentication mechanism is required. |
| "Because a repository has `save`, a read-only account can write." | LDAP ACLs govern actual permissions; without write privileges, the server rejects writes. |
| "Base DN is just for display." | Base DN determines the search space and how relative DNs are interpreted. |
| "Filter escaping protects both DNs and search attribute names." | Filter escaping, DN escaping, and attribute/base/scope allowlisting are separate concerns. |
| "If an LDAP write request fails, nothing changed." | If an error occurs after sending the write, the response may have been lost; reconcile before retrying. |

## 13. Comprehensive Exercise

Suppose Spring Boot is configured as follows:

~~~yaml
spring:
  ldap:
    urls: ldaps://directory.company.internal:636
    base: dc=company,dc=internal
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

The directory has these entries:

~~~text
dc=company,dc=internal
├── ou=employees
│   └── uid=mai
└── ou=groups
    └── cn=hr-viewers
~~~

Entry `uid=mai` has `objectClass=inetOrgPerson`, `uid=mai`, `cn=Mai Le`, `sn=Le`, and `mail=mai@company.internal`. The application needs three features: (A) find Mai by username to display a profile card, (B) filter an employee list by multiple criteria and retrieve only names/emails, and (C) update Mai's `description` using an authorized write account.

**Tasks:**

1. Identify the **component** responsible for URL, base DN, bind account, and connection context.
2. Write `@Entry(base = "ou=employees", objectClasses = {...})` for Mai's entity, mapping at least `@Id Name dn`, `uid`, `cn`, `mail`, and any required schema fields needed for the model.
3. Define `LdapRepository<PersonEntry>` with a `findByUid(String uid)` method.
4. Choose repository or `LdapTemplate` for features A, B, and C; explain your decisions.
5. With `spring.ldap.base=dc=company,dc=internal`, what is the relative search base for feature B?
6. If an HTTP user sends a `uid` containing parentheses or asterisks, how should the filter be built?
7. If the repository finds Mai but the HTTP caller lacks permission to view HR profiles, which layer must deny the request?
8. If `ldapsearch` returns `mail` but the Java entity lacks the email, which component should be checked first?
9. Why should you not create a brand-new entry just to update `description`, and why should you not blindly retry a write command if the network drops?

**Suggested Answers:**

- (1) `LdapContextSource`/`ContextSource`.
- (2) `@Entry`/`@Id`/`@Attribute` with attribute names matching the `inetOrgPerson` schema; DN has type `Name`.
- (3) `interface PersonRepository extends LdapRepository<PersonEntry> { Optional<PersonEntry> findByUid(String uid); }`.
- (4) A fits repository/ODM; B fits `LdapTemplate.search(query, mapper)` to fetch only DTOs; C fits `modifyAttributes` with controlled write permissions.
- (5) `ou=employees`.
- (6) Use `LdapQueryBuilder.where("uid").is(uid)`, never concatenate filter strings; avoid letting callers choose arbitrary attribute names, bases, or scopes.
- (7) Spring Security/service authorization, alongside LDAP ACLs.
- (8) Check `@Attribute(name = "mail")`, projections, schema, and ACLs on the context account.
- (9) Recreating an entry can break DNs/attributes/references; a write timeout does not prove the server failed to apply the update.

## 14. Key Takeaways

**`ContextSource` supplies connection contexts; `LdapTemplate` executes operations; LDAP ODM maps entries to objects; `LdapRepository` exposes common data operations on a Spring Data interface.** These layers work together without replacing one another.

Start from the **real directory**: URL, base DN, DN/RDN, `objectClass`, schema, and ACLs. Use repositories for standard entities and common CRUD, the template for flexible queries or targeted attribute modifications, and choose a mapper or ODM based on the output shape needed. Finally, enforce validation/authorization in services, use TLS connections and secure secrets, control filters/bases/scopes, and verify everything against a directory.

### References

- [Spring Data LDAP Reference Documentation](https://docs.spring.io/spring-data/ldap/reference/)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring Boot Reference — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
