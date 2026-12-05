# Reading by DN with `findById` and Checking Existence

> **Chapter:** LDAP Repository  
> **Module:** SPRING_DATA_LDAP — working with an LDAP directory service using Spring Data LDAP repositories, mapping hierarchical entries via Spring LDAP ODM, querying, CRUD, safe filters, and directory testing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **the ID of a Spring Data LDAP entity is its DN (`javax.naming.Name`)** rather than an integer or simply a `uid` value.
2. Use `LdapRepository<T>.findById(Name)` to read an entry at a specific DN and handle `Optional<T>` properly.
3. Use `existsById(Name)` to check whether an entry exists via the repository and distinguish `false` from **access/connection errors**.
4. Construct DNs using `LdapNameBuilder`, understand the interplay between `spring.ldap.base` and `@Entry.base`, and avoid double-appending DNs or breaking escaping.
5. Distinguish reading by DN from searching by attribute (`findByUid`, `findOne(LdapQuery)`), and choose the optimal approach for each use case.
6. Avoid inferring write permissions or eliminating race conditions from an existence check; handle conflicts, ACLs, slow replicas, and entry rename/move scenarios.
7. Build unit/integration tests verifying lookup of existing DNs, missing entries, DNs with special characters, and test directory behavior.

## 1. Problem Statement: When You Know the DN, Read the Entry Directly

Suppose an employee management system already knows an account's DN:

```text
uid=linh,ou=people,dc=example,dc=org
```

In LDAP, this is not merely a string describing a user. A **Distinguished Name (DN)** uniquely identifies an entry within the **Directory Information Tree (DIT)**. When the exact DN is known, the application can request the entry at that location without scanning the entire branch to filter by attributes.

```mermaid
flowchart TD
    A["dc=example,dc=org"] --> B["ou=people"]
    A --> C["ou=groups"]
    B --> D["uid=linh"]
    B --> E["uid=mai"]
    C --> F["cn=developers"]
```

Test entry:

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
```

A standard `inetOrgPerson` inherits from `person` and `organizationalPerson`; `cn` and `sn` are two **schema-required** attributes. `uid` and `mail` are allowed attributes, with `uid` serving as the Relative Distinguished Name (**RDN**) of this entry.

**Business questions:**

- "Retrieve the account at the exact DN `uid=linh,ou=people,...`" → use **`findById(Name)`**.
- "Does this DN currently have an entry managed by the repository?" → use **`existsById(Name)`**.
- "Find an account with `uid=linh` in any permitted branch" → use **an attribute-based query**; do not substitute `uid` for a DN.
- "Can I create a user at this DN?" → you cannot rely solely on `existsById`, because another client might write between the check and the Add.

## 2. DN Is the Identifier of a Spring Data LDAP Repository

Spring Data LDAP implements repositories on top of Spring LDAP Object-Directory Mapping (**ODM**). Unlike Spring Data JPA, the ID of an LDAP entry has type **`javax.naming.Name`**.

The Javadoc defines:

```java
public interface LdapRepository<T>
        extends ListCrudRepository<T, Name> {
    // Additional methods accepting LdapQuery ...
}
```

`LdapRepository<T>` has only **one type parameter**, because the ID type is fixed to `Name`. The `findById` and `existsById` methods are inherited from Spring Data Commons repository interfaces.

| API | Parameter | Return Type | Meaning |
| --- | --- | --- | --- |
| `findById(Name dn)` | Entry DN | `Optional<T>` | Returns the entity if found and mapped properly; empty if not found per repository semantics |
| `existsById(Name dn)` | Entry DN | `boolean` | Asks whether an entry is present according to the repository's check |
| `findAllById(Iterable<Name>)` | Collection of DNs | `List<T>` | Reads multiple entries by DN; does not imply a single protocol search |
| `findOne(LdapQuery query)` | Filter/base/scope | `Optional<T>` | Searches **by condition** rather than by ID |
| `findAll(LdapQuery query)` | Filter/base/scope | `List<T>` | Retrieves entries matching the query |

**Do not write** `LdapRepository<DirectoryPerson, String>` or `LdapRepository<DirectoryPerson, Long>` like a JPA repository. Nor should you call `repo.findById("linh")`: `String` is not `Name` and `linh` is not a DN.

Sources: [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html), [`LdapRepository` Javadoc](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html), [`SimpleLdapRepository` Javadoc](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html).

### DNs Are Not Necessarily Immutable

A DN encodes the entry's position in the tree. If account `uid=linh` is moved from `ou=people` to `ou=alumni` or its RDN is renamed, **the old DN no longer identifies the new location**.

Therefore, a DN acts like an "identifying key" for LDAP lookup, but **it is not a time-immutable primary key**. If an order/HR system needs long-term linkage, choose a stable identifier genuinely supported by the directory and organization (such as an internal code with an immutability policy or a dedicated identifier). Do not assume `uid`/email or DN is always immutable.

## 3. Properly Typed `@Entry` and `@Id` Entity

For the repository to map the entry above into a Java object, Spring LDAP ODM metadata is required. Example:

```java
package com.example.directory.ldap;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {

    // The LDAP ID is the Distinguished Name.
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

    @Transient
    private String displayText;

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

    public String getDisplayText() { return displayText; }
    public void setDisplayText(String displayText) {
        this.displayText = displayText;
    }
}
```

Key points to remember:

- `@Entry`, `@Id`, `@Attribute`, and `@Transient` come from package **`org.springframework.ldap.odm.annotations`**.
- `@Id` uses **`javax.naming.Name`**, not `jakarta.persistence.Id` or `org.springframework.data.annotation.Id`.
- `@Attribute(name="cn")` maps the Java field `commonName` to LDAP attribute `cn`. Likewise, `surname` must be mapped to `sn`.
- `@Entry.objectClasses` defines the entry type managed by ODM. The directory's schema still enforces `MUST/MAY` attributes, and the bind user must have permission to read the entry.
- `@Transient` prevents a UI-only field like `displayText` from being treated as an LDAP attribute disallowed by the schema.
- **`@DnAttribute` is not required for read operations when the DN is already known**. It is useful when extracting/constructing DNs from field values, especially when creating new entities. Do not add `@DnAttribute` solely because you use `findById`.

## 4. Minimal Repository Interface

Within the same Spring application:

```java
package com.example.directory.ldap;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    // findById(Name), existsById(Name) are already inherited.
}
```

You do not need to declare `findById(Name)` or `existsById(Name)` in the interface; they are already provided. Spring Data LDAP generates the implementation when repository scanning/configuration is valid.

A Spring Boot application can use the starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

Example `application.yml` for a test directory:

```yaml
spring:
  ldap:
    urls: "ldap://localhost:389"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

`localhost` is only an example when a test LDAP server runs on the same network/host as the application process. In production deployments, use **LDAPS or StartTLS**, verify certificates, and manage secrets properly; never send simple-bind passwords over an unprotected network.

If the repository sits outside the default scan scope, you can configure `@EnableLdapRepositories(basePackages = "...")`. When multiple `LdapTemplate` beans exist, specify the right bean via `ldapTemplateRef` so the repository connects to the directory you intend to read.

### Flow from Repository to Server

```mermaid
flowchart LR
  A["Service: findById(Name)"] --> B["DirectoryPersonRepository"]
  B --> C["Spring Data LDAP / ODM"]
  C --> D["LdapOperations / LdapTemplate"]
  D --> E["ContextSource"]
  E --> F["Directory server"]
  F -->|"Entry, schema, ACL"| E
  E --> C
  C --> G["Optional<DirectoryPerson>"]
```

The repository is neither an LDAP server nor an in-memory cache of accounts. It dispatches operations through Spring LDAP; the directory decides whether the entry is accessible and which attributes are returned.

## 5. Full DN vs. Relative DN with `ContextSource.base`

This is the most common source of errors when using `findById`.

Suppose:

```yaml
spring:
  ldap:
    base: "dc=example,dc=org"
```

The **full DN in the directory** is:

```text
uid=linh,ou=people,dc=example,dc=org
```

However, LDAP operations through a `ContextSource` configured with a base usually accept a **DN relative to that base**:

```text
uid=linh,ou=people
```

Comparison table:

| Scope | DN | When Used? |
| --- | --- | --- |
| Full DN | `uid=linh,ou=people,dc=example,dc=org` | `ldapsearch -b` from server root, group `member` attributes |
| `ContextSource.base` | `dc=example,dc=org` | Suffix supplied by source configuration |
| DN for repository | `uid=linh,ou=people` | `findById(Name)`/`existsById(Name)` when source has the base above |
| `@Entry.base` | `ou=people` | Metadata for the entity type, scoping relative entry location |
| RDN | `uid=linh` | Entry name relative to its parent |

**Do not re-append the `dc=example,dc=org` suffix to a relative DN** if `ContextSource` already adds that suffix. Duplicating the base can cause lookups against the wrong DN:

```text
Incorrect when ContextSource already has a base:
uid=linh,ou=people,dc=example,dc=org,dc=example,dc=org
```

And **do not assume** passing only `uid=linh` to `findById` will automatically prepend `@Entry.base="ou=people"` across every code path/version. Supply the **complete relative DN to the entry** (`uid=linh,ou=people`), and verify how ODM handles the base on your actual Spring Data LDAP version.

### Building DNs with `LdapNameBuilder`

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", "linh")
        .build();

System.out.println(dn);  // uid=linh,ou=people
```

Use the builder instead of concatenating `"uid=" + uid + ",ou=people"`. When a value contains commas, plus signs, leading/trailing spaces, or characters needing escaping, the builder handles **RDN structure** properly.

**Example DN with special characters:**

```java
Name escaped = LdapNameBuilder
    .newInstance("ou=people")
    .add("uid", "linh,team+a")
    .build();

// The RDN is escaped; the comma and plus here are part of the UID value.
```

The RDN attribute name (`uid`) should be fixed in code or allowlisted. Do not allow clients to arbitrarily choose attribute names, base DNs, or entire query DNs without scoped authorization; proper escaping does not replace authorization.

Sources: [Spring LDAP — ContextSource configuration and base LDAP path](https://docs.spring.io/spring-ldap/reference/configuration.html), [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html), [RFC 4514 — DN String Representation](https://www.rfc-editor.org/rfc/rfc4514.html).

## 6. Reading by DN with `findById(Name)`

The service layer only needs the repository and logic converting business input into a DN.

```java
package com.example.directory.service;

import java.util.Optional;
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

import com.example.directory.ldap.DirectoryPerson;
import com.example.directory.ldap.DirectoryPersonRepository;

@Service
public class DirectoryPersonLookup {

    private final DirectoryPersonRepository repository;

    public DirectoryPersonLookup(DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public Optional<DirectoryPerson> findByUidRdn(String uid) {
        Name dn = dnForUid(uid);
        return repository.findById(dn);
    }

    public boolean existsByUidRdn(String uid) {
        Name dn = dnForUid(uid);
        return repository.existsById(dn);
    }

    private static Name dnForUid(String uid) {
        // UID policy is only an example for this system.
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException(
                    "UID does not satisfy identifier rules");
        }
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }
}
```

Here, the service knows the organization's **naming convention**: employee accounts reside in `ou=people` with RDN `uid=<uid>`. Only then can it convert `uid` into a **deterministic DN**.

**Do not apply this formula** if the system stores accounts across multiple OUs by department (`ou=engineering`, `ou=hr`, etc.) or if the RDN is not `uid`. In that case, `uid` is **not sufficient** to derive a DN, and you must use an attribute query or an authoritative mapping/identity service.

### Reading Results with `Optional`

```java
Optional<DirectoryPerson> person =
        lookup.findByUidRdn("linh");

person.ifPresent(p ->
        System.out.println(p.getCommonName())
);
```

In API logic, results can be mapped to a DTO:

```java
package com.example.directory.service;

public record PersonSummary(String uid, String name, String email) {

    public static PersonSummary from(DirectoryPerson p) {
        return new PersonSummary(
                p.getUid(), p.getCommonName(), p.getEmail());
    }
}
```

```java
public Optional<PersonSummary> findSummary(String uid) {
    return lookup.findByUidRdn(uid).map(PersonSummary::from);
}
```

`findById` returns `Optional.empty()` when the repository finds no matching entry per its contract. Do not call `optional.get()` without checking, as it can throw `NoSuchElementException`.

**Do not return the raw LDAP entity or internal DN directly in an HTTP API** if consumers only need name/email. Future attributes added to the entity should not inadvertently widen exposed data; select a DTO and enforce authorization before returning.

### If the API Requires the Entry to Exist

```java
public DirectoryPerson requirePerson(String uid) {
    return lookup.findByUidRdn(uid)
        .orElseThrow(() ->
            new PersonNotFoundException("Account not found"));
}

public class PersonNotFoundException extends RuntimeException {
    public PersonNotFoundException(String message) {
        super(message);
    }
}
```

The code snippets above illustrate service logic; when exposing a REST endpoint, implement proper exception mapping/handlers. Do not expose DNs or internal paths publicly in error messages.

## 7. Checking Existence with `existsById(Name)`

When only a yes/no answer is needed, use:

```java
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();

boolean exists = repository.existsById(dn);
```

Compare with:

```java
boolean exists = repository.findById(dn).isPresent();
```

In terms of business intent, **both expressions aim to determine whether an entry at that DN can be accessed/recognized by the repository**. However, they do not necessarily take the exact same internal execution path across all versions; `existsById` lets the abstraction express an **existence check** without requiring the service to handle an entity.

**Do not assert** that `existsById` always costs exactly one LDAP Compare/Search or is always faster than `findById`: that is an implementation/directory-dependent detail. Benchmark actual performance if the endpoint handles high load.

### Distinguishing Three Important States

| Result | What Can Be Inferred | What Cannot Be Inferred |
| --- | --- | --- |
| `existsById(dn) == true` | The repository recognizes an entry at that DN at check time | That the caller has permission to modify/delete, or that the entry will still be there on the next request |
| `existsById(dn) == false` | No entry was found under the current **view/permissions/context** | That the entry definitely does not exist on all replicas or is not hidden by ACLs |
| Exception/timeout | The operation did not complete normally | That the answer is `false` or the server lacks the entry |

**Do not write:**

```java
// Wrong: when the LDAP server fails, pretend the entry does not exist.
try {
    return repository.existsById(dn);
} catch (RuntimeException ex) {
    return false;
}
```

That turns network errors, bad bind passwords, TLS failures, and ACL errors into a business answer of **does not exist**; this can trick the app into re-creating accounts or bypassing permission checks. When the directory is unavailable, classify the error and report "unable to verify" or a system error per policy.

### When You Already Need the Entity, Do Not Check Existence Twice

If business logic also needs `cn`, `mail`, or `sn`, do not write:

```java
if (repository.existsById(dn)) {
    DirectoryPerson p = repository.findById(dn).orElseThrow();
}
```

These are **two separate operations**, increasing cost and widening the race-condition window. Replace them with a **single** `findById` call and handle the `Optional`. Only use `existsById` when a boolean result is genuinely all you need.

## 8. `findById` vs. Searching by `uid` and `findOne(LdapQuery)`

Different read methods carry different semantics:

| Read Method | What Is Known Upfront? | Characteristics |
| --- | --- | --- |
| `findById(Name dn)` | **Exact DN** | Not a derived property query |
| `existsById(Name dn)` | **Exact DN** | Existence check returning boolean |
| `findByUid(String uid)` | Value of LDAP attribute `uid` | Spring Data builds a property query; location may be anywhere within the configured base/scope |
| `findOne(LdapQuery query)` | LDAP query condition | Allows detailed base/scope/filter; expects at most one entry |
| `LdapTemplate.findByDn(Name, Class)` | Exact DN | Direct Spring LDAP ODM API, bypassing repository |
| `LdapTemplate.lookup(Name, mapper)` | Exact DN | Reads attributes/DN via JNDI without necessarily requiring an ODM entity |

Example repository supporting both lookup styles:

```java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);
}
```

Comparison in a service:

```java
Name exactDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();

Optional<DirectoryPerson> fromDn =
        repository.findById(exactDn);

Optional<DirectoryPerson> fromAttribute =
        repository.findByUid("linh");
```

If `uid` is not unique within the search scope, a method returning `Optional<DirectoryPerson>` may encounter **multiple results** (an incorrect-result-size exception) or require ambiguity-handling logic. A DN, by contrast, distinguishes **a single location** in the LDAP tree.

**`findById` is not an alias for `findByUid`.** Just because an entry in the example has `uid=linh` in its DN does not mean the repository ID is the value `linh`. If the RDN uses `cn` instead of `uid`, the distinction becomes even clearer.

### When a Custom Query Is Needed

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

Optional<DirectoryPerson> found = repository.findOne(
    query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("linh")
);
```

`findOne(LdapQuery)` is a **filter-based search**, not a lookup by ID. `LdapQueryBuilder` handles filter value escaping better than concatenating `"(uid=" + uid + ")"` from input. When a filter matches multiple entries, `findOne` expects a single result and may throw a result-count error; do not treat it as `findFirst`.

## 9. Interacting with `LdapTemplate` When Lower-Level Control Is Needed

When the DN is already known, Spring LDAP provides:

```java
import org.springframework.ldap.core.LdapTemplate;

DirectoryPerson person =
        ldapTemplate.findByDn(exactDn, DirectoryPerson.class);
```

And if only a single attribute is needed:

```java
import org.springframework.ldap.core.AttributesMapper;

String name = ldapTemplate.lookup(
    exactDn,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

Comparison:

- `repository.findById` provides the `Optional<T>` API standard in CRUD repositories.
- `ldapTemplate.findByDn` returns the ODM entity directly; if the DN does not exist, check the exception semantics of your library version rather than assuming it returns `Optional`.
- `ldapTemplate.lookup` lets you pick attributes and a custom mapper, but requires handling nulls, ACLs, and Spring LDAP's `NameNotFoundException`.

Both repositories and templates typically share the configured `ContextSource`, so **relative DNs must remain consistent**. If an app uses multiple directories, select the right `LdapTemplate`/repository bean; the same DN string could point to completely different data across two directories.

### DNs Containing Commas and RDN Order

Displayed DNs run from leaf to root:

```text
uid=linh,ou=people,dc=example,dc=org
```

However, `javax.naming.Name` is an object with parsing/comparison rules, not an arbitrary String ID. Do not split a DN with `String.split(",")`: an RDN value may contain escaped commas or be a multi-valued RDN (`+`). Use `LdapNameBuilder` or `javax.naming.ldap.LdapName` when receiving a DN from a controlled structured source.

For user-submitted data, it is best **not to accept raw DNs directly**: the API should accept only validated business IDs, while the service applies the proper OU/tenant policy to construct the DN.

## 10. `existsById` Does Not Guarantee Safe Creation

A very common mistake:

```java
if (!repository.existsById(dn)) {
    repository.save(newPerson);
}
```

**The problem:** checking existence and writing are **two separate operations**. Two concurrent requests can both observe `false` and then both attempt to Add at the same DN:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant L as LDAP server
    A->>L: existsById(uid=linh)?
    L-->>A: false
    B->>L: existsById(uid=linh)?
    L-->>B: false
    A->>L: Add uid=linh
    L-->>A: success
    B->>L: Add uid=linh
    L-->>B: entryAlreadyExists (68)
```

Therefore, **LDAP Add** at the server is the final arbiter of name conflicts. If the business requirement is "create only if the DN does not already exist", use an **explicit create API** such as `LdapTemplate.create(entity)` or `LdapTemplate.bind(...)`, catch `NameAlreadyBoundException`/LDAP code 68, and do not `rebind` to silently overwrite.

`repository.save(entity)` selects the create or update path based on entity/version state and the new/existing detection mechanism. It is **not** a create-only operation independent of `@Id`; do not use `save` as a drop-in replacement for atomic "insert if not exists" without understanding the implementation.

### If You Need to Ensure It Is the Same Person

Encountering code 68 **does not mean** the user being created is the same as the existing entry. It could be:

- A retried request after a timeout where the earlier entry creation already succeeded;
- Another person sharing the same `uid` in the OU;
- Another provisioning process that created the entry or moved a DN to that location.

Look up the existing entry and compare a **stable business identifier** and sufficient attributes to determine idempotency. Never blindly `rebind` or overwrite `objectClass`, passwords, or group memberships without proving matching identity.

### If Only Checking Before Deletion

`if (existsById(dn)) deleteById(dn)` is likewise two independent operations. The entry may be renamed or deleted between them. Usually it is better to issue the deletion according to business rules and handle the result/exception appropriately, rather than treating an existence check as a lock.

## 11. ACLs, Privacy, and What an Empty Lookup Means

The LDAP server decides which bind identity can see which entries or attributes. An application lacking appropriate search/lookup permissions may:

- Receive `insufficientAccessRights (50)` or a corresponding exception;
- Receive a "not found" result because the server hides unauthorized entries;
- Read the DN/entry while missing certain sensitive attributes;
- Be restricted by search base, referrals, or partitions.

Therefore:

**`Optional.empty()`/`existsById()==false` reflects the result under the current connection and permission context**, not proof of non-existence across the entire LDAP system.

### Do Not Expose an Account-Enumeration Endpoint

If you expose an API:

```text
GET /api/users/{uid}/exists
```

that returns `true/false` to any caller, an unauthorized party can enumerate `uid` values or probe whether employees exist. Enforce authentication/authorization before lookup, rate limiting, auditing, and response choices that avoid leaking information when an account lacks permission.

**Important:** the LDAP read permissions of a **service bind account** do not mean an HTTP caller is authorized to view the corresponding employee. The application must perform its own authorization checks.

### Suggested HTTP Mapping After Authorization

| Case | Usually Appropriate API Semantics |
| --- | --- |
| `findById` returns entity and caller is permitted to view | `200 OK` with filtered DTO |
| `Optional.empty()` within scope caller may query | `404 Not Found` if policy allows |
| Caller is not permitted to view data | `403 Forbidden` or intentional `404` for anti-enumeration, per policy |
| LDAP bind/TLS/connection error | `503 Service Unavailable` or corresponding system error, **never** `404` |
| Input produces invalid DN | `400 Bad Request` after validation |
| DN already exists on create-only | `409 Conflict` if caller is allowed to know |

Do not expose raw `Caused by`, full DNs, bind DNs, search filters, or sensitive content in public responses.

## 12. Handling Errors at the Right Layer

Spring LDAP translates many JNDI `NamingException` exceptions into runtime exceptions, while repositories may convert "not found" into `Optional.empty()`. Do not blindly catch all exceptions and return empty.

| Symptom | Possibility | Action |
| --- | --- | --- |
| `Optional.empty()` | Entry at DN not found or outside current view | Check DN/base/OU/ACLs if expected to exist |
| `NameNotFoundException` from template API | DN not found or wrong search base | Verify parent, scope, and DN |
| `AuthenticationException` | Invalid bind principal/credentials | Check secrets/policy; never log passwords |
| `NoPermissionException` | Service account lacks permission | Check ACLs and operation type |
| `CommunicationException` | Network, DNS, port, server | Finite timeouts, health checks, bounded retries |
| `SSLHandshakeException` / wrapped TLS error | CA, hostname, truststore, or protocol | Fix trust/certs; never disable certificate validation |
| `SchemaViolationException` when reading via ODM | Data/schema/mapping mismatch on read path | Inspect root cause and objectClasses; do not assume "not found" |
| `NameAlreadyBoundException` on write | Add on already existing DN | Handle conflict/idempotency; do not rebind |

Exact exception class names depend on the API path and JNDI/LDAP provider. When diagnosing, check `Caused by`, result code, server name (masked if needed), relative DN, and timestamp. **Never leak credentials** in logs.

## 13. Replicas, Caching, and Read-After-Write

If a directory has writer A and reader B, writing on A and immediately calling `existsById(dn)` on B can hit **replication lag**:

```text
T0: Writer A and Reader B do not yet have uid=mai.
T1: App Adds uid=mai on Writer A → success.
T2: App calls existsById(uid=mai) via Reader B → false (replica has not caught up).
T3: Replication completes → Reader B sees uid=mai.
```

**Do not conclude Add failed just because a read replica returns `false` right after a write.** For sensitive provisioning/identity verification, target an authoritative endpoint and define an explicit read-after-write policy. If failover occurs mid-request, the outcome may also remain indeterminate until reconciled.

If LDAP Add succeeds on the server but the client loses the response before receiving it: you cannot know for sure whether the operation occurred. Look up the DN afterward, verify identity, replication state, and idempotency before retrying; do not assume `existsById(false)` from a lagging replica is enough to recreate it.

## 14. Hands-On Exercise: Verifying with LDIF and an LDAP Client

Use a **test directory** with base and OU:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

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

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
mail: mai@example.org
```

If the test directory already contains `dc=example,dc=org` and `ou=people`, **do not import duplicates** of those two entries. Check permissions, the `inetOrgPerson` schema, and the `ContextSource` base.

### Verifying the DN Directly via `ldapsearch`

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=test-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "uid=linh,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  dn uid cn sn mail
```

`-s base` in OpenLDAP `ldapsearch` means read **only the target entry**, without traversing children. This configuration aligns with the goal of querying by a known DN, although whether the repository uses a JNDI lookup or another request underneath is an API/version detail.

To test a missing DN, change `uid=linh` to `uid=missing-user`. To test a DN containing a comma, create a dedicated test entry with a properly escaped RDN using LDAP tools and verify that `LdapNameBuilder` produces the matching DN.

Use `-W` for interactive password input. With LDAPS, the JVM/tool must trust the endpoint's CA. Never publish real DNs/credentials in docs or logs.

## 15. Integration Testing `findById` and `existsById`

Mocked unit tests can verify that a service calls the repository with the right DN, but **do not prove** Spring LDAP actually finds the entry or that directory schema/ACLs work. Integration tests against a test directory or embedded LDAP are required.

Assume the `test` profile creates the `DirectoryPersonRepository` bean and imports the LDIF from Section 14. JUnit 5 + Spring Test example:

```java
package com.example.directory.ldap;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Optional;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class DirectoryPersonRepositoryIT {

    @Autowired
    private DirectoryPersonRepository repository;

    private static Name dn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    @Test
    void readsExistingEntryByDn() {
        Optional<DirectoryPerson> found =
                repository.findById(dn("linh"));

        assertTrue(found.isPresent());
        DirectoryPerson person = found.orElseThrow();
        assertEquals("linh", person.getUid());
        assertEquals("Linh Nguyen", person.getCommonName());
        assertEquals("Nguyen", person.getSurname());
        assertNotNull(person.getDn());
        assertTrue(repository.existsById(dn("linh")));
    }

    @Test
    void missingDnReturnsEmptyAndFalse() {
        Name missing = dn("missing-user");
        assertTrue(repository.findById(missing).isEmpty());
        assertFalse(repository.existsById(missing));
    }

    @Test
    void doesNotConfuseAttributeAndDn() {
        // Uses the proper DN, including the OU relative to ContextSource.base.
        assertTrue(repository.findById(dn("mai")).isPresent());
    }
}
```

**Assumptions that must hold:** the test directory has loaded the LDIF, `spring.ldap.base` equals `dc=example,dc=org`, the test account has read permissions, and repository scanning is enabled. This snippet **does not start an LDAP server on its own** unless you configure embedded LDAP/Testcontainers or an external test server.

### Extended Test Cases to Cover

| Case | Input / Operation | Expectation |
| --- | --- | --- |
| **T1** | `findById(uid=linh,ou=people)` | `Optional` contains entity, DN/attributes accurate |
| **T2** | `existsById(uid=linh,ou=people)` | `true` |
| **T3** | Non-existent DN under same OU | `findById` empty, `existsById` false |
| **T4** | Passing only RDN `uid=linh` when root source has base `dc=...` | Test and detect wrong lookup path; use complete relative DN |
| **T5** | Full DN including `dc=example,dc=org` in source already configured with base | Avoid duplicating base and querying wrong DN |
| **T6** | UID containing comma/plus valid under test schema | Builder escapes properly, finds real entry |
| **T7** | Bind account lacking read permission | Distinguish ACL behavior from "entry definitely does not exist" |
| **T8** | LDAP server unavailable/timeout | Method is not silently swallowed into `false` |
| **T9** | Entry is renamed or moved | Old DN not found; new DN can be found |
| **T10** | Two clients concurrently see `existsById(false)` then create | Add succeeds for only one request; the other hits conflict |
| **T11** | Write on writer, read on lagging replica | Do not report data loss due to replication lag |
| **T12** | Same `uid` in two different OUs | `findByUid` and `findById` yield distinct semantics |

In performance tests, you can compare DN lookup against a derived `uid` search when the directory is sufficiently large, but **do not assume** every LDAP server optimizes using one fixed strategy. Indexes, ACLs, caches, network, and search scope all affect results.

## 16. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Compile: `findById(String)` invalid | Repository ID is `Name` | Use `LdapNameBuilder`/`LdapName` |
| Compile: `LdapRepository<Person, Name>` wrong generic count | LDAP repository accepts only entity type | Use `LdapRepository<DirectoryPerson>` |
| `@Id` uses `jakarta.persistence.Id` | Wrong annotation import | Use `org.springframework.ldap.odm.annotations.Id` |
| `@Id` uses `Long` | DN must be `javax.naming.Name` | Fix entity mapping |
| `findById` returns empty despite entry existing | Missing `ou=people` or duplicated base DN | Review `ContextSource.base` and relative DN |
| `findById` returns empty while `uid` search finds result | DN was renamed/moved or RDN is not `uid` | Distinguish exact DN from attribute query |
| `existsById` returns false on replica after Add | Replication has not caught up | Verify on authoritative write source |
| LDAP 50 / insufficient permissions | Bind account or ACL denies read | Check ACLs; do not treat every error as "not found" |
| `CommunicationException` | LDAP server, port, DNS, TLS, timeout | Check connection, bounded retries |
| Calling `Optional.get()` causes `NoSuchElementException` | `Optional.empty` unhandled | Use `map`, `ifPresent`, or `orElseThrow` |
| API abused for account enumeration | Public boolean existence endpoint | Require authN, authZ, rate limits, privacy |
| Check-then-Add still fails with LDAP 68 | Race condition | Catch conflict from Add; do not rebind |
| Entity lacks `cn`/`sn` on creation | Violates `objectClass` schema | Fix `MUST` mapping/data; unrelated to `findById` |

## 17. Self-Assessment Questions

**Question 1.** Does `LdapRepository<DirectoryPerson>` take `String` or `Long` as the ID type when calling `findById`?  
**Answer:** Neither. The LDAP ID is `javax.naming.Name` — a relative or full Distinguished Name depending on `ContextSource` configuration.

**Question 2.** With `spring.ldap.base=dc=example,dc=org`, what DN should be passed to `findById` to read `uid=linh,ou=people,dc=example,dc=org`?  
**Answer:** `uid=linh,ou=people` constructed as a `Name`, without repeating the `dc=example,dc=org` suffix.

**Question 3.** Does `existsById(dn) == false` prove the entry does not exist on any server or was deleted from the entire directory?  
**Answer:** No. It reflects the repository's view and permissions at that time/endpoint; ACLs and replication can produce different results.

**Question 4.** When you need a user's `commonName` and `email`, should you call `existsById` before `findById`?  
**Answer:** Usually no. Use a single `findById` call and handle the `Optional` to avoid extra requests and race conditions.

**Question 5.** Two requests both see `existsById==false` and then both Add the same DN. What happens?  
**Answer:** One Add can succeed while the other fails with `entryAlreadyExists (68)`. Existence checks do not lock a DN or guarantee create-only semantics.

**Question 6.** Is `findByUid("linh")` identical to `findById(dnForUid("linh"))` in a directory with multiple OUs?  
**Answer:** No. One searches by attribute, while the other looks up one exact DN. The same `uid` can exist in two OUs or the RDN might not be `uid`.

**Question 7.** If a directory is unavailable, should you catch `RuntimeException` around `existsById` and return `false`?  
**Answer:** No. That turns a system failure into a false business conclusion. Distinguish connection/auth/ACL errors and return an error or unverified status.

## 18. Application Checklist

- [ ] LDAP entity has `@Entry` and `@Id Name` with proper Spring LDAP ODM imports.
- [ ] `LdapRepository<T>` uses **one generic type**; `findById`/`existsById` accept `javax.naming.Name`.
- [ ] The **exact DN** is determined before reading; do not mistake `uid` or email for a DN.
- [ ] `spring.ldap.base` and `@Entry.base` are properly understood; DNs passed to the repository are relative to the source base without double-appending the suffix.
- [ ] Use `LdapNameBuilder` or `LdapName`; never concatenate DNs from user input.
- [ ] Use `findById`/`Optional` when the entity is needed; use `existsById` only when a boolean is needed.
- [ ] Distinguish DN-based `findById` from filter-based `findByUid` and `findOne(LdapQuery)`.
- [ ] Never turn exceptions/timeouts into `Optional.empty()` or `false`.
- [ ] Never use `existsById` as a lock before Add, Delete, or Modify; handle races and conflicts on write operations.
- [ ] Verify ACLs, tenant/OU boundaries, and HTTP caller permissions; prevent account enumeration.
- [ ] When using replicas, define read-after-write/replication lag policies and authoritative endpoints.
- [ ] Test existing/missing DN lookups, rename/move, special UIDs, network errors, permissions, and concurrency against a test directory.

## References

- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP — `LdapRepository` Javadoc](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html)
- [Spring Data LDAP — `SimpleLdapRepository` Javadoc, `findById` and `existsById`](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html)
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — `LdapTemplate` Javadoc, `findByDn` and `lookup`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — `LdapNameBuilder` Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html)
- [Spring LDAP — Configuration and base DN](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring Data Commons — Reserved Repository Method Names](https://docs.spring.io/spring-data/ldap/reference/repositories/query-methods-details.html)
- [RFC 4511 — LDAPv3 Protocol and Result Codes](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html)
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html)
- [RFC 2798 — inetOrgPerson](https://www.rfc-editor.org/rfc/rfc2798.html)
