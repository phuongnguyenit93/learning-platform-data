# Directory Service Design and Repository Boundaries

In the **Application Integration** chapter of **SPRING_DATA_LDAP**, a Java application often needs to retrieve employee information, check active accounts, look up groups, or update certain attributes in an LDAP directory service. Spring Data LDAP helps map **hierarchical entries** to Java objects and provides a **repository** model; Spring LDAP provides `LdapTemplate` for finer-grained operations. However, how you organize the code determines whether the application becomes coupled to DNs, `objectClass`, schemas, and LDAP provider APIs.

This lesson addresses the question: **how do you design a directory service so that the business layer only knows the capabilities it needs, while Repository and LdapTemplate remain at the integration boundary?** We will design the contract, map entries to application data, define read/write responsibilities, protect queries, and test against a real directory or equivalent test environment.

## 1. Why Not Call the Repository Directly from Everywhere?

Suppose an HR system exposes `GET /api/employees/{uid}/directory`. If the controller directly calls `LdapRepository<PersonEntry>` and returns the raw entry object, the HTTP layer learns too many LDAP details:

- **DN** (Distinguished Name) such as `uid=mai,ou=people,dc=example,dc=org` represents both the entry's position in the directory tree and something that can change when an OU or RDN changes.
- **`objectClass` and schema** dictate which entries are valid and which attributes are required, optional, or multi-valued. For example, `inetOrgPerson` typically has `cn`, `sn`, `uid`, and may have `mail`.
- Attributes like `member`, `uniqueMember`, or `memberOf` carry different semantics depending on the schema and LDAP server; not every system supports `memberOf`.
- A directory data API may return multiple results for a search, or no entry at all; `uid` is not guaranteed to be unique across the entire LDAP tree.
- LDAP errors such as timeouts, connection drops, insufficient permissions, schema violations, or duplicate DNs should not surface verbatim in an HTTP response.

If the entire application depends on those details, changing the OU structure, switching LDAP servers, changing the Bind account, or moving from a repository to `LdapTemplate` will force changes across controllers, business services, and numerous tests.

**Design principle:** the application layer invokes capabilities named after business needs — for instance, *find directory profile by UID*, *verify a member belongs to a group*, *change an editable email* — through a **port/interface**. Only the adapter layer at the edge of the system uses Spring Data LDAP, `LdapTemplate`, DNs, and schemas.

## 2. Boundaries of the Directory Service

### 2.1. Recommended Architecture

```mermaid
flowchart TD
    H["HTTP API / Job / Message Consumer"] --> S["DirectoryApplicationService\nBusiness rules and orchestration"]
    S --> P["DirectoryLookupPort\nDirectoryCommandPort"]
    P --> A["SpringDataLdapDirectoryAdapter"]
    A --> R["LdapRepository\nEntry-based queries and CRUD"]
    A --> T["LdapTemplate\nFilter, DN, modify, rename"]
    R --> C["ContextSource\nTLS, Bind, base DN, timeout"]
    T --> C
    C --> L[("LDAP Directory")]
    S --> B["Other ports if needed\nSQL / Event / Cache"]
```

The diagram shows the **source-code dependency direction**: the service depends on the application's interface; the adapter implements that interface and depends on Spring LDAP. At runtime, Spring manages beans and injects the adapter into the service. It is not necessary to create both a repository and `LdapTemplate`: the adapter only uses the tool it actually needs.

| Component | Recommended Responsibilities | Should Not Handle |
| --- | --- | --- |
| Controller / API adapter | Receive HTTP, authenticate/authorize at the edge, validate request format, map errors to HTTP status | Writing LDAP filters manually, building DNs, calling `LdapTemplate` |
| Application service | Enforce business rules, orchestrate use cases, restrict allowed operations, handle not-found outcomes | Holding `@Entry`, `Name`, `Attributes`, or LDAP result codes |
| Read / write port | Declare capabilities needed by the domain using application data types | Referencing `LdapRepository` or JNDI data types |
| LDAP adapter | Map LDAP model ↔ application model, locate entries, choose DN/base, handle LDAP errors | Deciding HTTP policy or non-directory business logic |
| `LdapRepository` | CRUD and derived queries with `@Entry` entities per the Spring Data LDAP model | Serving as the API for the entire application |
| `LdapTemplate` | Flexible queries, filter-based searches, attribute modifications, rename/bind/unbind when appropriate | Being passed across all application layers |
| `ContextSource` | Endpoints, base DN, credentials, TLS, connection configuration | Containing rules for returning DTOs to users |

The **Repository boundary** is a specific part of the infrastructure layer boundary: `PersonLdapRepository` should only be called inside the LDAP adapter or related LDAP infrastructure components. For smaller projects, you can combine the service and adapter into fewer classes, while still keeping data contracts clear and avoiding leaking LDAP types into public APIs.

### 2.2. Who Is the Authoritative Data Source?

Before designing write methods, identify the **system of record** for each attribute:

| Data | Example Owner | Integration Decision |
| --- | --- | --- |
| Username, DN, account status | Directory or IAM | Read from LDAP; create/lock accounts via an approved provisioning workflow |
| Email and display name | LDAP, HR, or a synchronization system | Only write to the authoritative owner; avoid bidirectional sync loops |
| Application roles | Application database | Do not bind internal roles to LDAP groups by default |
| Centralized groups | LDAP/IdP | Properly understand server membership rules and schema |
| Employee ID | HR database | Can serve as a correlation key, but verify uniqueness |

LDAP is **not** a general-purpose relational data store. A DN identifies an entry in the directory tree, not necessarily a stable cross-system identifier. If you need a long-lived identifier, consider an organizationally guaranteed identifier or an attribute such as `entryUUID`/`objectGUID` **if supported by the server**, rather than assuming a DN never changes.

## 3. Designing the Business Contract Before Implementing LDAP

A profile lookup contract can be expressed with Java types decoupled from LDAP:

```java
// DirectoryProfile.java
public record DirectoryProfile(
        String uid,
        String displayName,
        String email
) {}

// DirectoryLookupPort.java
import java.util.Optional;

public interface DirectoryLookupPort {
    Optional<DirectoryProfile> findByUid(String uid);
}
```

This example uses `uid` because the use case requires lookup by UID. The port returns `Optional` when nothing is found and only exposes attributes the application needs. It does not return `PersonEntry`, `javax.naming.Name`, LDAP `Attributes`, or authentication credentials. For search lists, define a separate contract with explicit result limits and search criteria.

For write operations, a separate port can be created to simplify authorization and implementation:

```java
// DirectoryCommandPort.java
public interface DirectoryCommandPort {
    void updateEmail(String uid, String verifiedEmail);
    void disableAccount(String uid);
}
```

These two methods are only **example business contracts**. Whether they can be implemented depends on the schema, ACLs, synchronization policies, and whether the directory truly owns that data. If LDAP only allows reads, do not create a meaningless `DirectoryCommandPort` or expose a write endpoint merely because the repository has `save()`.

Rules that should be made explicit right at the contract level:

1. **Not found:** return `Optional.empty()` from the lookup port; the API can translate this into HTTP 404.
2. **Multiple entries matching UID:** treat as inconsistent data if the use case requires uniqueness; do not arbitrarily pick the first result.
3. **Missing data:** define which attributes are mandatory for the API and which may be `null`; an LDAP schema does not guarantee that every optional attribute is present.
4. **Insufficient permissions or LDAP unavailable:** return an appropriate error; do not turn every connection error into a "user not found" result.
5. **Writing data:** specify exactly which attributes may be modified, authorization conditions, conflict handling, and auditing.

## 4. Implementing a Read Flow with Spring Data LDAP

The example assumes the directory has base DN `dc=example,dc=org`, accounts live under `ou=people`, users have `objectClass=inetOrgPerson`, and they can be looked up by the `uid` attribute. The following Java examples are standalone files in a Spring project; package names and library setup are omitted for readability.

### 4.1. Centralized Connection Configuration

```yaml
# application.yml (illustrative values)
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

The application needs Spring LDAP and Spring Data LDAP dependencies matching the Spring Boot version in use; repository scanning is enabled per the project's configuration (for example, using `@EnableLdapRepositories`). The LDAPS channel must **verify certificates and hostnames**; when using an internal CA, configure the JVM/CA truststore properly. If choosing StartTLS, configure a dedicated StartTLS strategy and enforce upgrading the connection before Bind. Business code must not decide whether to enable TLS by concatenating URL strings.

`spring.ldap.base` is the root DN for `ContextSource`. With the configuration above, `@Entry(base = "ou=people")` in the example below uses a **relative base**; do not repeat `dc=example,dc=org` in every search call.

### 4.2. Entity in the LDAP Adapter Layer

```java
// PersonEntry.java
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
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getEmail() { return email; }
}
```

`@Entry` specifies where and what type of entry is mapped; `@Id` maps the DN, and `@Attribute` maps LDAP values. `Name`, DN, and `objectClass` are **infrastructure** details, so `PersonEntry` must not be used as a JSON response or domain model. Actual schema scope and constraints must be verified before creating or modifying entries.

Note that `cn` and `mail` may have multi-valued representations depending on data/schema; this example assumes the application only needs one primary value. If the directory actually uses multi-valued attributes, declare the corresponding mapped type instead of silently dropping the remaining values.

### 4.3. Entry-Dedicated Repository

```java
// PersonLdapRepository.java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonLdapRepository
        extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

The derived query `findByUid` avoids manually concatenating filters from external input while clearly expressing a lookup by a mapped LDAP attribute. Here it intentionally returns a `List` because a `uid` is not necessarily unique in every directory; the adapter verifies the "single unique account" condition within the chosen search scope.

If the system guarantees a unique UID by policy/schema and query scope, you may choose a single-result contract. Even so, write tests covering duplicate data instead of relying solely on assumptions about attribute names.

### 4.4. Adapter Mapping Entries to the Application Model

```java
// SpringLdapDirectoryLookupAdapter.java
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
public class SpringLdapDirectoryLookupAdapter
        implements DirectoryLookupPort {

    private final PersonLdapRepository repository;

    public SpringLdapDirectoryLookupAdapter(
            PersonLdapRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<DirectoryProfile> findByUid(String uid) {
        List<PersonEntry> results = repository.findByUid(uid);

        if (results.size() > 1) {
            throw new IllegalStateException(
                "Multiple directory entries match the requested uid");
        }

        return results.stream()
            .findFirst()
            .map(entry -> new DirectoryProfile(
                entry.getUid(),
                entry.getCommonName(),
                entry.getEmail()
            ));
    }
}
```

This adapter knows `PersonEntry` and `PersonLdapRepository`, yet returns `DirectoryProfile`. The "duplicate UID" error in the example is raised explicitly to prevent picking the wrong person; a real application should use a specifically named infrastructure/domain exception and map it to a safe API error code.

If the directory has multiple OUs or uses separate tenants, the adapter needs to apply the appropriate **search scope**. Do not resolve UID collisions by searching the entire tree and taking the first record.

### 4.5. Service Coordinating Only Business Needs

```java
// DirectoryApplicationService.java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class DirectoryApplicationService {
    private final DirectoryLookupPort directory;

    public DirectoryApplicationService(DirectoryLookupPort directory) {
        this.directory = directory;
    }

    public Optional<DirectoryProfile> getProfile(String requestedUid) {
        if (requestedUid == null ||
            !requestedUid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        return directory.findByUid(requestedUid);
    }
}
```

The regex is an **example policy** for usernames in this application, not a mandatory LDAP rule: if the directory supports Unicode or another UID format, replace the rule accordingly. Input validation helps enforce business meaning; **it does not replace escaping and safely binding values** when constructing LDAP filters.

From the controller, `Optional.empty()` can be mapped to 404; `IllegalArgumentException` to 400; directory connection/timeout errors to 503 according to system policy. Never return stack traces, Bind DN strings, or raw error messages containing sensitive information to the caller. For larger projects, implement `@ControllerAdvice` to standardize these errors.

### 4.6. Request Flow

```mermaid
sequenceDiagram
    autonumber
    participant U as HTTP Client
    participant C as Directory Controller
    participant S as Application Service
    participant P as DirectoryLookupPort
    participant R as LdapRepository
    participant L as LDAP Server
    U->>C: GET /api/directory/users/mai
    C->>S: getProfile("mai")
    S->>S: Validate uid and use case authorization
    S->>P: findByUid("mai")
    P->>R: findByUid("mai")
    R->>L: Search under ou=people
    L-->>R: Entry / Not found / Error
    R-->>P: PersonEntry list
    P-->>S: Optional<DirectoryProfile>
    S-->>C: Business result
    C-->>U: JSON 200 / 404 / appropriate error
```

Example success body:

```json
{
  "uid": "mai",
  "displayName": "Mai Nguyen",
  "email": "mai@example.org"
}
```

This API does not need to expose the DN, `objectClass` list, Bind account, or how attributes are stored in LDAP.

## 5. When to Use Repository vs. LdapTemplate?

`LdapRepository` is a great fit when operations resemble **storing and retrieving entities**. `LdapTemplate` fits when operations need finer-grained LDAP control, especially over base DN, filters, query scope, or modifying individual attributes. Both should be used **inside the infrastructure adapter**.

| Need | Preferred Tool | Design Notes |
| --- | --- | --- |
| Find a person by UID, mail, or mapped attribute | Repository with derived query | Distinguish 0, 1, and multiple results |
| Read/write an entry explicitly mapped with `@Entry` | Repository | Understand the exact semantics of `save` and DN before updating |
| Filter by multiple optional conditions or allowed dynamic attributes | `LdapTemplate` + `LdapQueryBuilder` | Use the builder / escape values, restrict allowed attributes |
| Change one attribute without rewriting the entire entity | `LdapTemplate.modifyAttributes` | Verify permissions, schema, and DN of the existing entry |
| Create entry, delete, rename RDN, or move OU | Repository or `LdapTemplate` depending on case | Changing a DN requires checking impacts on group references and ACLs |
| Manage group membership by DN | Adapter using explicit LDAP operations | Do not assume `memberOf` always exists or is updatable |
| Search across a large number of entries | `LdapTemplate` with limit policies and paging if server supports it | Avoid loading the entire directory into RAM |

### 5.1. Safe Query Example with LdapTemplate

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class PersonSearchGateway {
    private final LdapTemplate ldapTemplate;

    public PersonSearchGateway(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonEntry> findPeople(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);
        return ldapTemplate.find(query, PersonEntry.class);
    }
}
```

With `LdapQueryBuilder`, attribute names in the query are **application-controlled constants**, while `uid` is the value passed to the query API. This avoids dangerous string concatenation:

```java
// Wrong: user input is concatenated directly into the LDAP filter.
String unsafeFilter = "(uid=" + userInput + ")";
```

Characters in LDAP filters such as `*`, `(`, `)`, `\`, and NUL bytes must be properly escaped according to LDAP rules (RFC 4515). For more complex queries, use the builders or filter objects provided by Spring LDAP; never construct filter syntax directly from request inputs. If search intentionally supports wildcards, define that operation explicitly and control the pattern separately instead of turning every input string into a filter.

### 5.2. Selective Attribute Updates

If the requirement is only to update an email, an adapter can use `LdapTemplate.modifyAttributes` with `ModificationItem`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public class PersonUpdateGateway {
    private final LdapTemplate ldapTemplate;

    public PersonUpdateGateway(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceEmail(Name existingRelativeDn,
                             String validatedEmail) {
        ModificationItem[] changes = {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", validatedEmail)
            )
        };
        ldapTemplate.modifyAttributes(existingRelativeDn, changes);
    }
}
```

`existingRelativeDn` must be a **DN that has been looked up and verified to belong to the target entry**, in a relative format matching `ContextSource`. Never accept an arbitrary DN from a URL and pass it directly into `modifyAttributes`. Before a write operation, the service must authenticate the caller, check permission to edit the email, and validate format and data policies; the adapter handles schema, DN, and LDAP errors.

In cases where a DN must be built from separate RDNs, use `LdapNameBuilder` instead of raw string concatenation:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", uid)
    .build();
// Example: uid=mai,ou=people (relative to dc=example,dc=org)
```

This example is valid **only if** the system's schema and naming convention define `uid` as the RDN and entries reside in `ou=people`. Many directories use `cn` as the RDN or partition across other OUs. When modifying an existing entry, look up and use the entry's actual DN; when creating a new entry, use a DN builder and validate the RDN to avoid escaping bugs or placing it in the wrong branch.

## 6. Separating Read, Write, and Account Management Responsibilities

Not every directory service should be allowed to perform full CRUD. An application should typically receive **read-only** permissions for directory lookups, while creating/deleting/locking accounts belongs to the IAM system.

| Use Case | Interface Suggestion | Policies to Clarify |
| --- | --- | --- |
| Find profile by UID | `DirectoryLookupPort.findByUid` | Which attributes are visible, scope within which UID is unique |
| Search people by name | `DirectorySearchPort.searchPeople` | Result limits, filter escaping, paging |
| View a user's groups | `DirectoryMembershipPort.groupsOf` | Group schema, membership query method, access limits |
| Edit email | `DirectoryCommandPort.updateEmail` | Who owns email, update permissions, reverse sync |
| Create entry | `DirectoryProvisioningPort.createPerson` | `objectClass`, required attributes, target OU, RDN, duplicate handling |
| Lock or delete account | Dedicated business port or IAM integration | Approval workflow, auditing, impact on other apps |

If write operations are implemented, distinguish among:

- **Create/Bind entry:** build a valid DN and supply all required `objectClass` values and mandatory attributes per the schema. The directory may reject if the entry already exists or permissions are insufficient.
- **Update/Modify:** choose between replacing, adding, or removing individual attribute values. For multi-valued attributes, replacing the whole attribute easily wipes out other values; understand business requirements before using `REPLACE_ATTRIBUTE`.
- **Rename/Move:** changing an RDN or OU can change the DN. Group entries holding member DNs, external references, and ACLs may require corresponding updates; do not assume the server updates all references automatically.
- **Delete/Disable:** disabling an account is usually different from deleting an entry. Account lock status depends on the schema/LDAP server; avoid inventing a generic operation across all directories.

A business command like "add new employee" may involve writing to the HR database, calling the IAM system, emitting an event, and creating attributes in LDAP. **Never assume a single ACID transaction spans LDAP and a relational database.** Design workflow state, bounded retries, idempotency keys, and compensating actions when needed. For example, if the account was created but the HR update fails, an explicit reconciliation step is required rather than assuming a database rollback will delete the LDAP entry.

## 7. Security Right at the Integration Boundary

### 7.1. TLS, Bind, and Least Privilege

`LdapRepository`/`LdapTemplate` operations run over connections managed by `ContextSource`. In production environments, use **LDAPS** or **mandatory StartTLS**, validate the certificate chain and hostname, and disallow downgrades to simple Bind over unencrypted LDAP. The application's Bind account should only have read/write permissions strictly needed for approved use cases.

Separate the read account from provisioning/administration accounts if deployment policy requires it. Bind passwords should come from a secret manager or protected environment variables; never log passwords, tokens, sensitive attributes, or full search results.

### 7.2. Filter Injection and DN Injection Are Distinct Problems

- **LDAP filter injection:** occurs when user values are concatenated directly into `(uid=...)` or a dynamic filter. Use repository derived queries, `LdapQueryBuilder`, or an appropriate filter builder.
- **DN injection / DN confusion:** occurs when taking `uid`, `cn`, or OU from a request and concatenating them into a DN string. Use `LdapNameBuilder`, validate allowed DN branches, and distinguish relative vs. absolute DNs.
- **Object-level authorization:** even with a safe filter, user A could still use an endpoint to read user B if the API does not check authorization. Application-layer enforcement and LDAP ACLs are complementary layers.

Never use input validation alone as a substitute for LDAP escaping. Likewise, do not treat proper escaping as sufficient for authorization: a syntactically valid query can still leak data if the base scope, ACLs, or API policies are too broad.

### 7.3. Hiding Infrastructure Details from the API

Only return DTOs containing approved attributes. Generally avoid returning raw DNs, the entire attribute map, `userPassword`, Bind info, or directory operational attributes. For data requiring organization-scoped authorization, the search port can accept an application-approved criteria object rather than letting clients freely choose the base DN, LDAP filter, or `objectClass`.

## 8. Performance, Limits, and Operability

A directory can hold hundreds of thousands of entries and is accessed over the network. A design that "calls the repository everywhere" easily generates many small requests or broad searches causing heavy load.

**Application-side query safeguards:**

1. Choose the **narrowest search base** that satisfies the goal, such as `ou=people`; use an appropriate scope/subtree instead of searching the entire directory by default.
2. Read only necessary attributes, cap result counts, set timeouts, and bound retries; avoid fetching full entries or huge groups.
3. For paginated searches, check whether the directory supports **server-side paged results** (RFC 2696) and how cookies/lifecycles are handled; do not assume HTTP API pagination parameters automatically translate into true LDAP paging.
4. When querying many people or groups, consider appropriate batching, directory-side attribute indexing, or an approved synchronized read model; avoid `N+1` queries when rendering list screens.
5. Configure connection and read timeouts, monitor retries, circuit breakers, and pooling according to the driver/LDAP server characteristics; be especially careful with connection pooling when using StartTLS.

**Caching at the service or adapter layer** can reduce LDAP lookups, but you must define TTLs, cached fields, cache invalidation conditions, and the impact of stale data. Group permissions or account status should not have arbitrarily long TTLs because permission changes may need to take effect quickly.

**Error observability:** track search counts, latency, timeouts, TLS errors, Bind/ACL errors, not-found rates, and returned entry counts. Logs should contain a request ID, use case name, and normalized error code; avoid logging full DNs, emails, or complete filters when not truly needed. Metrics should distinguish business "not found" outcomes from infrastructure "directory unreachable" errors.

## 9. Handling Errors with Application Semantics

LDAP exceptions should not propagate straight through the controller. Spring LDAP typically translates JNDI errors into the `org.springframework.ldap.NamingException` hierarchy and its corresponding subclasses; an adapter or centralized error handler can classify them. Verify the actual exceptions thrown by your library version and server.

| Situation | Service/Port Behavior | HTTP Example |
| --- | --- | --- |
| No matching UID | Not-found result | `404 Not Found` |
| Malformed UID per API rules | Reject input | `400 Bad Request` |
| Caller not authorized to view profile | Reject per authorization policy | `403 Forbidden` or existence-hiding policy |
| Multiple entries for a UID that must be unique | Report data/integration assumption violation, raise alert | `500` or standardized server error |
| Directory unreachable, timeout | Report dependency unavailable; controlled retry | `503 Service Unavailable` |
| Entry creation hits duplicate DN/identifier | Report conflict per creation contract | `409 Conflict` |
| Modify rejected by schema/ACL | Return appropriate business or permission error without leaking directory details | `400`/`403` or server error depending on cause |

Directories may not be uniform in error reporting or how account states are encoded. Avoid mistakenly treating every `NamingException` as "not found": doing so causes the application to return 404 even when LDAP is down.

## 10. Testing the Boundary Instead of Mocking the Entire Directory

There are three complementary testing levels:

| Test Level | Approach | What It Verifies |
| --- | --- | --- |
| Application service unit test | Fake/mock `DirectoryLookupPort` returning `Optional` or intentional errors | Verifies UID rules, permissions, and not-found handling without needing LDAP |
| Adapter integration test | Use an LDAP test directory with matching schema/base DN and sample data | Verifies `@Entry`, derived queries, DNs, filters, cardinality, and Modify/Bind when needed |
| End-to-end/smoke test | Run the API through `ContextSource` and configured endpoints in a suitable environment | Verifies TLS/StartTLS, certificates, ACLs, timeouts, and the HTTP → LDAP path |

A minimal test suite for the lookup port:

1. **One entry matches UID:** returns `DirectoryProfile` with the three agreed fields, without leaking the DN.
2. **No entry:** returns an empty result; API translates it to 404.
3. **Duplicate UID within scope:** adapter reports an inconsistent data error.
4. **UID containing special characters:** if allowed by policy, verify the value is properly escaped and does not alter filter structure; if forbidden by policy, verify validation error.
5. **Missing optional attribute:** DTO uses the defined representation; does not throw randomly when `mail` is empty.
6. **LDAP connection drop/timeout:** reports an infrastructure error; does not convert it to "not found".
7. **Read/write permissions:** a read-only account cannot modify entries; authorized operations obey ACLs.
8. **TLS or certificate errors:** connection fails properly; does not fall back to unencrypted LDAP.

Do not rely solely on mocked repositories to conclude that filters, base DNs, or `objectClass` mappings actually work: those rules require **integration tests against an LDAP server**. You can use an embedded directory or test container configured with the corresponding schema; test data should intentionally include multiple OUs, missing attributes, and group cases to catch scope bugs.

## 11. End-to-End Scenario: Integrating Directory into an HR Portal

Suppose an HR portal has its own database storing employee IDs, contract records, and per-feature access permissions. LDAP only stores login info, display name, email, and certain organizational groups.

**Profile viewing flow:**

1. The HTTP controller checks the login session and permission to view the employee.
2. `EmployeeService` fetches the HR record by employee ID and resolves the linked LDAP identifier according to organization rules.
3. `DirectoryApplicationService` calls `DirectoryLookupPort.findByUid` to retrieve name/email.
4. The LDAP adapter uses `PersonLdapRepository` and maps the entry into `DirectoryProfile`.
5. The service merges allowed fields, applies the fallback strategy if LDAP is unavailable, and returns the DTO to the API.

**Update flow:**

- If the HR database is the source of truth for email, update HR and issue a sync request via the designed workflow; the application does not write directly to LDAP using a read-only account.
- If LDAP is the source of truth for email, the use case verifies permissions and data, then calls `DirectoryCommandPort`, and the adapter invokes LDAP Modify with the entry's real DN.
- If an update spans both HR and LDAP, persist workflow progress, idempotency, and error status so it can be retried or reconciled; do not rely on a database `@Transactional` annotation assuming LDAP will also roll back.

This example shows that **the Repository's job is to talk to the directory**, while the service decides *why* a lookup is needed, *who* is allowed to act, and *what to do* with the result. This boundary clarifies the authoritative data source and reduces impact when the LDAP schema or provider changes.

## 12. Self-Check Questions

1. **Why shouldn't `PersonEntry` be returned directly from a controller?** Because it carries DN, schema, and infrastructure attributes; the API should only expose approved application data.
2. **When should a port return `Optional.empty()`, and when should it raise an error?** Only return empty when truly not found; connection failures, missing permissions, or duplicate data are distinct states.
3. **Does `LdapRepository` completely replace `LdapTemplate`?** No. Repository is convenient for entity CRUD and queries; Template fits detailed LDAP operations, search/filtering, and selective attribute modification.
4. **Why not use the DN as a long-term identifier by default?** Because renaming an RDN or moving an OU can change the DN; stability must be guaranteed by directory policy.
5. **Is a properly escaped filter enough for security?** No. You also need to restrict scope, limit searchable attributes, authorize callers, enforce LDAP ACLs, and use TLS.
6. **Can both an LDAP update and a database update be wrapped in a single standard Spring transaction?** Do not assume so. You need explicit coordination, idempotency, and compensation or reconciliation handling.
7. **How do you prove `@Entry(base=...)` is configured correctly?** Run integration tests against a directory with data across OUs, verifying actual DNs and search scope alongside service unit tests.

**Takeaway:** Designing a directory service starts with **business contracts and authoritative data sources**. Keep `LdapRepository`, `LdapTemplate`, DNs, `objectClass`, schemas, and connection settings in the adapter layer; the application layer works with clear ports and DTOs. Pair this with ACL/TLS controls, safe filters/DNs, semantic error handling, bounded queries, and directory integration tests.
