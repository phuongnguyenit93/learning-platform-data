# LdapOperations and LdapTemplate

> **Chapter:** Spring Architecture  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directories with Spring Data LDAP repositories and Spring LDAP, mapping hierarchical LDAP entries to Java objects, searching/CRUD by DN, objectClass, and schema, secure connections, and directory testing.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`LdapOperations` as an interface** from **`LdapTemplate` as an implementation**, and explain why the service layer should generally depend on the abstraction.
2. Describe the chain **Spring service → `LdapOperations`/`LdapTemplate` → `ContextSource` → JNDI `DirContext` → LDAP server**.
3. Distinguish `search`, `lookup`, `find`, and how to choose `AttributesMapper`, `ContextMapper`, or Object-Directory Mapping (ODM).
4. Write code to look up, create, and update entries with `LdapOperations`, construct safe DNs/filters, and understand the atomicity boundaries of operations.
5. Configure Spring Boot to obtain `LdapTemplate`, recognize bean errors and directory errors, and know when not to manipulate `DirContext` manually.
6. Design unit tests mocking `LdapOperations` and integration tests against an actual test directory.

## 1. Position of the Two APIs in the Spring LDAP Architecture

In a plain Java application using JNDI, a developer must manually acquire a `DirContext`, call `search`/`lookup`/`modifyAttributes`, iterate over `NamingEnumeration`, close contexts, and handle `NamingException`. That easily leads to boilerplate, forgotten resource cleanup, and hard-to-test code.

Spring LDAP introduces two concepts:

- **`LdapOperations`** — the `org.springframework.ldap.core.LdapOperations` interface defining the set of common LDAP operations. It describes **what can be done** without forcing services to know how contexts are opened or closed.
- **`LdapTemplate`** — the `org.springframework.ldap.core.LdapTemplate` class that **implements `LdapOperations`**. It executes operations using `ContextSource` and callbacks/mappers, managing context and enumeration lifecycles when using template APIs.
- **`ContextSource`** — the Spring LDAP abstraction providing JNDI contexts with configured URLs, base DN, bind method, TLS, and related strategies. `LdapContextSource` is the standard implementation.

```mermaid
flowchart TD
    A["REST / Scheduler / Service"] --> B["LdapOperations (interface)"]
    B -. "implemented by" .-> C["LdapTemplate (Spring LDAP)"]
    C --> D["ContextSource / LdapContextSource"]
    D --> E["JNDI DirContext / LdapContext"]
    E --> F["LDAP server: DN, schema, objectClass, ACL"]
    G["Spring Data LDAP repository"] --> H["ODM mapping / Spring LDAP"]
    H --> C
```

**Spring LDAP and Spring Data LDAP do not play the same role.** `LdapOperations`/`LdapTemplate` are APIs of **Spring LDAP**, whereas `LdapRepository` and the repository proxy mechanism belong to **Spring Data LDAP**. Repositories simplify CRUD/queries based on ODM; templates give finer control over base DNs, scopes, filters, attributes, and LDAP controls.

**You do not install an LDAP server inside the application:** `LdapTemplate` is a **client** sending LDAP requests to a directory service such as OpenLDAP or Active Directory Domain Services. The LDAP server is where schemas/ACLs are enforced and entries are stored.

## 2. Interface and Implementation: Direct Comparison

| Aspect | `LdapOperations` | `LdapTemplate` |
| --- | --- | --- |
| Java kind | Interface | Class implementing the interface |
| Package | `org.springframework.ldap.core` | `org.springframework.ldap.core` |
| Role | Defines the contract for LDAP operations | Implements the contract, encapsulating JNDI resource management |
| Can be instantiated directly with `new`? | No | Can be created via `new LdapTemplate(contextSource)` |
| Can be injected via constructor? | Yes, if Spring has an implementation bean | Yes |
| Use in unit tests | Easy to mock/replace the abstraction | Can be mocked, though the service depends on a concrete implementation |
| Executes `search`, `lookup`, `bind`, `modifyAttributes`? | Yes, via the implementation | Yes |
| Maps results to ODM entities | Has `find`/`create`/`update` APIs in the interface | Implements those APIs |
| Creates LDAP connections? | No, only a contract | Relies on `ContextSource` to supply contexts when operations are called |

Many applications simply autowire `LdapOperations` at the service layer and let Spring Boot provide `LdapTemplate`. This follows the "program to an interface" principle, though **not every service is required** to switch from `LdapTemplate` to the interface if the application needs methods only present on the implementation.

Example of constructor injection against the interface:

```java
package com.example.directory.service;

import org.springframework.ldap.core.LdapOperations;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPeopleService {

    private final LdapOperations ldap;

    public DirectoryPeopleService(LdapOperations ldap) {
        this.ldap = ldap;
    }

    // Service methods will use ldap.search/lookup/modifyAttributes...
}
```

If an application has **multiple `LdapOperations`/`LdapTemplate` beans** because it connects to multiple directories, Spring will not know which bean to inject without `@Qualifier` or `@Primary`. That is a **Spring wiring** issue, separate from LDAP server connection/bind errors.

## 3. How Does Spring Boot Auto-Configure `LdapTemplate`?

For a Spring Boot project using a parent/BOM for dependency management, add the starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

Or Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
}
```

Spring Boot can create an `LdapContextSource` from `spring.ldap.*` and provide `LdapTemplate` when the classpath, auto-configuration, and bean conditions match.

Example `application.yml` for a **test LDAP server**:

```yaml
spring:
  ldap:
    urls: "ldap://localhost:389"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

Explanation:

- `urls` is the LDAP endpoint. `localhost` is only valid if the LDAP server runs on the same network host as the application process.
- `base` is the **base DN** of the `ContextSource`. DNs passed to the template are generally interpreted **relative to this base**.
- `username` is the bind identity (which can be a full DN, depending on the server); `password` comes from an environment variable or secret manager.
- In production, use **LDAPS or StartTLS** per directory policy, verify certificates/trust chains, and restrict service account privileges. Never send simple bind passwords over unencrypted connections on untrusted networks.

**In standard Boot apps, do not manually declare `@Bean LdapTemplate`.** Check auto-configuration before adding beans to avoid creating duplicate templates or pointing a template to the wrong `ContextSource`.

### When not using auto-configuration

Example if a Spring system does not use Boot or has multiple sources requiring explicit control:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.LdapTemplate;

@Configuration(proxyBeanMethods = false)
public class LdapTemplateConfiguration {

    @Bean(name = "peopleLdapTemplate")
    LdapOperations peopleLdapOperations(ContextSource peopleContextSource) {
        return new LdapTemplate(peopleContextSource);
    }
}
```

This snippet **assumes** the `peopleContextSource` bean already exists and is uniquely resolved. If multiple sources exist, add `@Qualifier("peopleContextSource")` on the parameter or configure naming/`@Primary` appropriately. In a simple example with only one `ContextSource`, direct injection works.

When declaring a bean with return type `LdapOperations`, code injecting `LdapOperations` will work. If other components require the concrete `LdapTemplate` type, declare the bean with the appropriate type to avoid type-based bean discovery issues. When using Spring Data LDAP repositories with multiple templates, explicitly specify `ldapTemplateRef` in `@EnableLdapRepositories` matching the actual bean name.

## 4. `ContextSource` and the `DirContext` Lifecycle

Simplified flow of `ldap.search(...)`:

```mermaid
sequenceDiagram
    participant S as Service
    participant T as LdapTemplate
    participant CS as ContextSource
    participant LDAP as Directory server
    S->>T: search(query, mapper)
    T->>CS: getReadOnlyContext()
    CS->>LDAP: Connect/bind as configured
    LDAP-->>CS: LDAP context
    T->>LDAP: SearchRequest(base, scope, filter)
    LDAP-->>T: SearchResult entries
    T->>T: Mapper converts attributes/context into DTO
    T->>CS: close / release context
    T-->>S: List<DTO>
```

`LdapTemplate` handles the routine plumbing:

1. Borrows/creates an appropriate `DirContext` from `ContextSource`.
2. Invokes the JNDI operation.
3. Iterates and closes the `NamingEnumeration` after searching.
4. Maps data using the supplied callback/mapper.
5. Releases/closes the context within the proper execution flow.
6. Translates JNDI `NamingException` errors into Spring LDAP's exception hierarchy.

**Closing a context does not necessarily close a physical TCP socket.** When using `PooledContextSource`, calling `close()` on the context wrapper typically means **returning the context to the pool**. Pooling, referrals, and TLS must be configured separately; `LdapTemplate` does not decide production connection policies on its own.

If you **acquire a context directly** from `ContextSource`, closing it is your code's responsibility:

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public void doLowLevelRead(ContextSource contextSource) throws NamingException {
    DirContext context = contextSource.getReadOnlyContext();
    try {
        // Perform actual JNDI operations when an API lower than template is needed.
    } finally {
        context.close();
    }
}
```

The snippet above only illustrates lifecycle management; you do not need to go this route for an ordinary `search`/`lookup`. Never hold a `DirContext` in a singleton field or share it across multiple threads.

## 5. `search`, `lookup`, `find`: Choosing the Right API for the Goal

| Goal | `LdapOperations` API | Input data | Result |
| --- | --- | --- | --- |
| Find multiple entries matching criteria | `search(LdapQuery, AttributesMapper<T>)` | Base, scope, filter, attribute list | `List<T>` from attributes |
| Find multiple entries and also read context/DN | `search(LdapQuery, ContextMapper<T>)` | `LdapQuery`, mapper | `List<T>` from `DirContextOperations` |
| Know the exact DN and want to read attributes | `lookup(dn, AttributesMapper<T>)` | Relative DN, mapper | Single object |
| Know the DN and need an adapter to edit | `lookupContext(dn)` | DN | `DirContextOperations` |
| Find and auto-map to ODM entities | `find(LdapQuery, Class<T>)` | Query, entity class with `@Entry`/`@Id` | `List<T>` |
| Find **exactly one** ODM entity | `findOne(LdapQuery, Class<T>)` | Query, entity class | Entity or exception if match count is wrong |
| Create a new ODM entity | `create(entity)` | Object with ODM annotations | Add-entry operation |
| Update an ODM entity | `update(entity)` | Object mapped to existing entry | Update; may involve read/write steps |
| Read/write attributes directly | `bind(ctx)`, `modifyAttributes(...)` | DN, objectClasses/attributes or change list | LDAP Add/Modify |
| Rename/delete | `rename(...)`, `unbind(...)` | DN | LDAP ModifyDN/Delete |

**`lookup` vs. `search`:** `lookup` uses a **specific DN** and needs no filter to select among multiple entries. `search` scans a set of entries from a search base using a scope and filter. If you already know the exact DN and only need to read one entry, `lookup` usually expresses the intent more clearly.

**`find` vs. `search`:** `find` requires an entity class with ODM metadata, using annotations to map LDAP entries to Java objects. `search` with a mapper is appropriate when you only need a few attributes, the returned data does not need to be a full entity, or you want control over results beyond ODM mapping.

## 6. `AttributesMapper`: Mapping Only the Needed Attributes

Suppose the directory has the tree:

```text
dc=example,dc=org
└── ou=people
    ├── uid=linh
    └── uid=mai
```

Sample entry:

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

`inetOrgPerson` inherits mandatory `cn` and `sn` from `person`; `uid` and `mail` are allowed attributes, and `uid` in the example also serves as the RDN.

The service layer only needs `uid` and `cn`, not the entire entry:

```java
package com.example.directory.service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {

    public record PersonSummary(String uid, String commonName) {}

    private final LdapOperations ldap;

    public DirectoryLookupService(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public List<PersonSummary> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        return ldap.search(
            query()
                .base("ou=people")
                .attributes("uid", "cn")
                .countLimit(25)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            (AttributesMapper<PersonSummary>) attributes ->
                new PersonSummary(
                    (String) attributes.get("uid").get(),
                    (String) attributes.get("cn").get()
                )
        );
    }
}
```

Explanation:

- `query().base("ou=people")` sets the search base **relative** to `spring.ldap.base=dc=example,dc=org`.
- `attributes("uid","cn")` instructs the server to return only the needed attributes, reducing data transfer and avoiding processing unnecessary fields.
- `where("uid").is(uid)` builds a filter with properly encoded values, safer than concatenating `"(uid=" + uid + ")"` from input.
- `countLimit(25)` limits the result count **of a single search**; it does not provide a next-page cookie for LDAP paging.
- `AttributesMapper<T>` receives `javax.naming.directory.Attributes` and returns a Java object. When a field like `mail` is optional, check whether `attributes.get("mail")` is null before calling `get()`.

The `(String)` casts assume the server returns string-typed attribute values. For binary attributes or other types, the mapper must handle the actual data types and schema.

### How is `ContextMapper` different?

`ContextMapper<T>` receives the returned entry's context object, typically `DirContextAdapter`/`DirContextOperations` under the default configuration. It is useful when you need additional context information, the DN, or convenience methods:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

List<String> names = ldap.search(
    query().base("ou=people").where("uid").is("linh"),
    (ContextMapper<String>) context -> {
        DirContextOperations entry = (DirContextOperations) context;
        return entry.getStringAttribute("cn");
    }
);
```

`AttributesMapper` suits small DTOs that only need attributes. `ContextMapper` suits cases needing the context object, DN, and `DirContextOperations` API. Avoid storing the received `DirContextOperations` into a singleton for later arbitrary processing; prefer converting it into an immutable DTO.

In projects with a custom `DirObjectFactory`, the object passed to `ContextMapper` may differ from `DirContextAdapter`; the example above relies on Spring LDAP's default factory.

## 7. Using ODM with `find` When a Complete Entity Is Needed

`Spring LDAP ODM` maps entries via annotations instead of writing a custom mapper for every query:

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

Using the `LdapOperations` interface for ODM queries:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;
import java.util.List;
import org.springframework.ldap.core.LdapOperations;

public List<DirectoryPerson> findNguyen(LdapOperations ldap) {
    return ldap.find(
        query().base("ou=people").where("sn").is("Nguyen"),
        DirectoryPerson.class
    );
}
```

The `find` method only returns entries that both match the LDAP condition and map cleanly to the entity type. **`@Entry` describes the entry's schema**; it does not fabricate `objectClass`/`cn`/`sn` when the LDAP data lacks them. When creating new entries, the directory server still enforces `MUST` attributes per schema.

If you want the repository model:

```java
package com.example.directory.ldap;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    DirectoryPerson findByUid(String uid);
}
```

Repositories are convenient for expressing fixed queries and entity-based CRUD. When you need custom search scopes, attributes, timeouts, complex filter conditions, or LDAP controls, `LdapOperations`/`LdapTemplate` gives more direct control.

**Do not assume LDAP repositories provide full `JOIN`, `Pageable`, `Sort`, or multi-table transactions like JPA.** LDAP operates on entry trees and protocol search controls.

## 8. Creating a New Entry with `bind(DirContextOperations)`

An LDAP entry requires a **DN**, `objectClass`, and valid `MUST` attributes. If you use `person`/`inetOrgPerson` and omit `sn` or `cn`, the directory may return `objectClassViolation (65)`.

Explicit creation pattern:

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonWriter {

    private final LdapOperations ldap;

    public DirectoryPersonWriter(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public void create(String uid, String cn, String sn) {
        if (uid == null || uid.isBlank()
                || cn == null || cn.isBlank()
                || sn == null || sn.isBlank()) {
            throw new IllegalArgumentException(
                "uid, cn, and sn are required");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter context = new DirContextAdapter(dn);
        context.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        context.setAttributeValue("uid", uid);
        context.setAttributeValue("cn", cn);
        context.setAttributeValue("sn", sn);

        ldap.bind(context);
    }
}
```

The resulting DN is `uid=linh,ou=people` **relative to** `spring.ldap.base=dc=example,dc=org`. `LdapNameBuilder` escapes RDN values properly; **DN escaping is different from LDAP search filter escaping**.

**`bind` is a create operation, not an upsert.** If the DN already exists, the server usually returns LDAP result code 68 (`entryAlreadyExists`), which Spring LDAP can translate to `NameAlreadyBoundException`. Never use `rebind` to silently overwrite existing entries without verifying identity and update policy.

The OU `ou=people,dc=example,dc=org` must already exist and the account must have write permission. This snippet does not require `@Entry` because it uses `DirContextAdapter` to declare attributes directly.

## 9. Updating an Entry: `lookupContext` and `modifyAttributes`

There are two common approaches.

### Approach A — Read the adapter and modify only the changed attributes

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.support.LdapNameBuilder;

public void updatePhone(LdapOperations ldap, String uid, String phone) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    DirContextOperations context = ldap.lookupContext(dn);
    context.setAttributeValue("telephoneNumber", phone);

    ldap.modifyAttributes(context);
}
```

`lookupContext` **reads the entry first**, and `modifyAttributes` **writes the modifications afterward**. These are **two separate LDAP operations**; another client could modify the entry in between. `DirContextOperations` tracks changed attributes and sends the corresponding `ModificationItem` entries when writing.

### Approach B — Send an explicit `ModifyRequest`

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapOperations;

public void updateContact(LdapOperations ldap, Name dn,
                          String phone, String description) {

    ModificationItem[] modifications = {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", phone)),
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("description", description))
    };

    ldap.modifyAttributes(dn, modifications);
}
```

This is **a single ModifyRequest on a single entry** containing two modifications. According to LDAPv3 RFC 4511, changes within the **same ModifyRequest** are applied **atomically**. However, **two separate `modifyAttributes` calls**, or one call modifying a user followed by one modifying a group, **do not automatically form a multi-entry transaction**.

When you need to ensure data was not modified by someone else between read and write, use concurrency checks supported by the directory (such as LDAP Assertion Control, RFC 4528), rather than only comparing values in Java and sending an independent request.

**`rebind` vs. `modifyAttributes`:** `rebind` replaces the entire entry and can discard unmapped attributes; only use it when full replacement is intentionally designed. Never use it as a "quick fix" for duplicate DNs.

## 10. How `LdapTemplate` Handles Exceptions

JNDI defines checked exceptions such as `javax.naming.NamingException` and its subtypes. The template converts many of these errors into Spring LDAP **unchecked** exceptions via its exception translation mechanism.

Diagnostic table:

| LDAP Symptom | Typical Spring LDAP Exception | First Action |
| --- | --- | --- |
| DN does not exist (`noSuchObject=32`) | `NameNotFoundException` | Check base DN, OU, read permissions |
| Duplicate DN on create (`entryAlreadyExists=68`) | `NameAlreadyBoundException` | Return conflict / verified idempotency |
| `objectClass`/`MUST` violation (`65`) | `SchemaViolationException` | Review `@Entry`, `cn`/`sn`, schema |
| Insufficient permissions (`50`) | `NoPermissionException` | Check bind identity and ACLs |
| Invalid bind (`49`) | `AuthenticationException` | Check credentials/policy |
| Network outage / LDAP server unavailable | `CommunicationException` or related connection error | Check DNS, port, TLS, timeouts |

**Do not rely rigidly on a 1:1 exception class ↔ LDAP result code mapping**: JNDI and servers may interpret codes differently depending on the product; always inspect **`Caused by`**, the LDAP result code, and when the error occurred.

If a request times out or the connection resets **before receiving a response**, you cannot always know whether the server applied the write. For Add, re-read the DN and verify identity before retrying; for Modify, compare against the desired state to avoid incorrect overwrites or duplicate additions.

Example of classifying entry-creation errors:

```java
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.SchemaViolationException;

public void register(DirectoryPersonWriter writer,
                     String uid, String cn, String sn) {
    try {
        writer.create(uid, cn, sn);
    } catch (NameAlreadyBoundException ex) {
        throw new IllegalStateException(
            "User identifier already exists", ex);
    } catch (SchemaViolationException ex) {
        throw new IllegalArgumentException(
            "Entry does not satisfy objectClass/schema", ex);
    }
}
```

This illustrates service-layer code; in a REST API, translate these into appropriate business error codes instead of exposing raw exceptions or stack traces externally. Never log passwords, LDAP search filters containing PII, or sensitive bind account names.

## 11. Is `LdapTemplate` Thread-Safe? Does It Have Automatic Transactions?

`LdapTemplate` is normally used as a **Spring singleton bean** across many services and requests. Under normal usage, each template call obtains its own context from `ContextSource` or a pool and manages resources within the scope of that call. **Never store per-request state in fields of a singleton**; stateless mappers or mappers holding only immutable state are safe to reuse.

If you manually hold onto a `DirContext` obtained from a pool and pass it to multiple threads, that is a resource-management bug — not a requirement of the template. Pooling must bound connections, validate broken contexts, and avoid reusing contexts bound under another user's identity.

Regarding transactions:

- A single `ModifyRequest` with multiple attribute changes **on one entry** is processed atomically by LDAP.
- Two LDAP operations on **two separate entries** are not automatically rolled back together if the second operation fails.
- JPA/JDBC `@Transactional` does not automatically cover LDAP. Spring LDAP has **compensating transactions** depending on configuration, but they are not equivalent to server-side multi-entry ACID transactions.
- Some directories support the LDAP transaction extension (RFC 5805), but this is an **optional** feature, not enabled automatically by `LdapTemplate`.

When LDAP paging per RFC 2696 is required, do not treat `countLimit` as a "next page" and do not assume consecutive `search` calls keep the same connection across requests. You may need LDAP paged results controls and `SingleContextSource` depending on the API/version, and you must verify that the server actually supports them.

## 12. Unit Testing: Mock `LdapOperations` Instead of Calling a Real Directory

Because the service constructor accepts the interface, unit tests can substitute `LdapOperations` with a mock. This lets you verify validation logic, result mapping, and error handling **without depending on an LDAP network connection**.

JUnit 5 + Mockito example, using `DirectoryLookupService` from Section 6:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.query.LdapQuery;

class DirectoryLookupServiceTest {

    @Test
    void returnsSummaryFromLdapOperations() {
        LdapOperations ldap = mock(LdapOperations.class);

        DirectoryLookupService.PersonSummary person =
            new DirectoryLookupService.PersonSummary(
                "linh", "Linh Nguyen");

        when(ldap.search(
            any(LdapQuery.class),
            org.mockito.ArgumentMatchers
                .<AttributesMapper<DirectoryLookupService.PersonSummary>>any()
        )).thenReturn(List.of(person));

        DirectoryLookupService service = new DirectoryLookupService(ldap);
        var actual = service.findByUid("linh");

        assertEquals(List.of(person), actual);

        verify(ldap).search(
            any(LdapQuery.class),
            org.mockito.ArgumentMatchers
                .<AttributesMapper<DirectoryLookupService.PersonSummary>>any()
        );
    }

    @Test
    void rejectsEmptyUidBeforeQuery() {
        LdapOperations ldap = mock(LdapOperations.class);
        DirectoryLookupService service = new DirectoryLookupService(ldap);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.findByUid("  ")
        );

        verifyNoInteractions(ldap);
    }
}
```

Mocked unit tests **do not prove** that the filter is accepted by the LDAP server, that the DN is assembled correctly, that the `inetOrgPerson` schema exists, or that credentials have sufficient permissions. Those aspects require **integration tests** against a directory.

### Integration testing with a test LDAP server

Spring Boot supports **UnboundID embedded LDAP** when the dependency is present:

```xml
<dependency>
    <groupId>com.unboundid</groupId>
    <artifactId>unboundid-ldapsdk</artifactId>
    <scope>test</scope>
</dependency>
```

Example `application-test.yml` (verify against the exact configuration of the Spring Boot version in use):

```yaml
spring:
  ldap:
    embedded:
      base-dn: "dc=example,dc=org"
      ldif: "classpath:test-users.ldif"
    base: "dc=example,dc=org"
```

You must create a valid **`test-users.ldif` file** in test resources containing the OU, entries, and appropriate `objectClass`/`MUST` values; this is **not a standalone runnable configuration** if the LDIF file has not been provided.

Recommended test cases:

1. Inject the `LdapOperations` bean and verify it is backed by `LdapTemplate` under standard auto-configuration.
2. `search` by `uid` returns the expected DTO and only the projected attributes.
3. `find` maps entries to `@Entry`/`@Id` entities with accurate DN and fields.
4. `bind` creates entries with `cn`/`sn`; creating a duplicate DN raises the expected error without silently overwriting.
5. `modifyAttributes` updates `telephoneNumber` and `description`; verify by reading back.
6. When a `MUST` attribute is omitted, the directory rejects the operation and creates no entry.
7. Test query inputs containing `*`, parentheses, and backslashes; verify filters are not vulnerable to injection.
8. Verify the base DN is not appended twice and the LDAP server connection uses least-privilege permissions.

For LDAPS, ACLs, Active Directory referrals, or network timeouts, embedded LDAP is insufficient; run integration tests against a directory resembling production, and never run destructive tests on production data.

## 13. Diagnosing Architecture Errors and Choosing an API

| Symptom | Most Likely Cause | How to Handle |
| --- | --- | --- |
| `No qualifying bean of type 'LdapOperations'` | Missing starter/auto-config or template bean not registered | Check `spring-boot-starter-data-ldap`, profiles, Condition Evaluation Report |
| `No qualifying bean of type 'LdapTemplate'` | Custom bean only exposes the interface or auto-config did not run | Check bean return type and configuration |
| `NoUniqueBeanDefinitionException` | Multiple templates/sources exist | `@Qualifier`, `@Primary`, repo `ldapTemplateRef` |
| `CommunicationException` | URL/port/DNS/firewall/server | Check network, URL, LDAPS/TLS |
| `AuthenticationException` | Wrong bind identity/password | Check credentials and policy; never log secrets |
| `NameNotFoundException` | Base DN/OU does not exist or is inaccessible | Review `spring.ldap.base`, search base, permissions |
| `SchemaViolationException` | Missing `cn`/`sn`, wrong objectClasses, disallowed attribute | Inspect LDAP schema; fix payload/mapping |
| Search returns empty | Wrong filter, scope, ACL, or base | Cross-check with `ldapsearch` using the same base/scope/filter |
| Edited via `lookupContext` but LDAP unchanged | Forgot to call `modifyAttributes(ctx)` | Call the write operation explicitly; setters do not auto-persist |
| `find(...)` fails to map object | Missing or wrong `@Entry`, `@Id`, `@Attribute` | Check ODM class and returned attributes |
| Filter error or too many entries returned | String-concatenating filter from input, overly broad base | Use `LdapQueryBuilder`, attribute allowlists, count/time limits |
| Lost update on read-then-write | `lookupContext` and `modifyAttributes` are two requests | Use assertions/server-side concurrency control when needed |

### Layer-by-layer investigation workflow

```mermaid
flowchart TD
    A["Error calling LdapOperations"] --> B{"Does LdapTemplate bean exist?"}
    B -->|"No"| C["Starter / auto-configuration / wiring"]
    B -->|"Yes"| D{"Can acquire LDAP context?"}
    D -->|"No"| E["URL / TLS / bind / pool"]
    D -->|"Yes"| F{"Operation executes successfully?"}
    F -->|"No"| G["DN / scope / filter / schema / ACL"]
    F -->|"Yes"| H{"Read/mapping accurate?"}
    H -->|"No"| I["AttributesMapper / ContextMapper / ODM"]
    H -->|"Yes"| J["Return DTO/entity to service"]
```

With Boot apps, run with `--debug` to view the **Condition Evaluation Report** when a bean is missing. If the context starts up and errors occur later during `search` or `bind`, focus on **directory server, configuration, filter, schema, or ACLs** instead of creating extra templates.

## 14. Abstraction Selection Scenarios

**Scenario A — Fast profile lookup API:** you only return `uid` and `cn` for autocomplete. Use `LdapOperations.search(LdapQuery, AttributesMapper)` to select just those two attributes, limiting base/scope and result count.

**Scenario B — User domain model:** you have `DirectoryPerson` with `@Entry`/`@Id`/`@Attribute` and straightforward CRUD. Use a Spring Data LDAP repository; when custom ODM queries are needed, use `LdapOperations.find(...)`.

**Scenario C — Updating exactly two attributes:** you want to change `telephoneNumber` and `description` in **one ModifyRequest** to benefit from LDAP atomicity. Use `modifyAttributes(dn, ModificationItem[])` instead of making two separate requests when they can be combined.

**Scenario D — User login:** do not compare passwords by reading `userPassword`. Use an appropriate authentication mechanism such as Spring Security LDAP/bind and secure the connection. Having `LdapOperations.authenticate(...)` does not replace a complete authentication/authorization design.

**Scenario E — Testing services:** services depending on `LdapOperations` are easy to mock; integration tests still need an LDAP server to verify filters, DNs, schemas, and TLS.

## 15. Self-Assessment Questions

**1. Is `LdapOperations` a class that creates LDAP connections directly?**  
**Answer:** No. It is an interface; `LdapTemplate` is the standard implementation, and `ContextSource` supplies `DirContext`.

**2. When you know a user's exact DN, should you use `lookup` or `search`?**  
**Answer:** `lookup` expresses retrieving a single entry directly by DN. `search` is used when you need a base DN, scope, and filter to find matching entries.

**3. How does `AttributesMapper` differ from `ContextMapper`?**  
**Answer:** `AttributesMapper` receives an `Attributes` collection; `ContextMapper` receives the entry's context, typically `DirContextOperations`/`DirContextAdapter`, allowing access to the DN and related metadata.

**4. Why is `ldap.lookupContext(dn).setAttributeValue("cn", ...)` not enough to persist?**  
**Answer:** The setter only mutates the adapter in Java; you must call `ldap.modifyAttributes(context)` to send an LDAP ModifyRequest.

**5. If you want to modify two attributes of one entry in a single request, which API should you use?**  
**Answer:** `ldap.modifyAttributes(dn, ModificationItem[])` with both modifications included in the same array.

**6. Does `countLimit(50)` create a second page?**  
**Answer:** No. It limits the number of entries returned in a single search; LDAP paging requires RFC 2696 controls/cookies if supported by the server.

**7. Is mocking `LdapOperations` sufficient to prove production LDAPS connectivity works?**  
**Answer:** No. Mocks only test Java logic; connectivity, bind, schema, filters, ACLs, and TLS require integration tests.

## 16. Implementation Checklist

- [ ] Clearly understand `LdapOperations` is the interface and `LdapTemplate` is Spring LDAP's implementation.
- [ ] `ContextSource` is configured with the right URL, base DN, TLS, and least-privilege bind account.
- [ ] Do not manually declare an extra `LdapTemplate` bean when Boot auto-configures it, unless there is an explicit reason.
- [ ] Inject the interface in services where helpful for testability; use `@Qualifier`/`@Primary` with multiple directories.
- [ ] Choose `search` for filter/scope, `lookup` for exact DN, and `find` for ODM entities.
- [ ] Use `AttributesMapper` for lean DTOs; `ContextMapper` when context/DN is needed; handle nullable attributes.
- [ ] Use `LdapQueryBuilder` to encode filter inputs; `LdapNameBuilder` for DNs, never raw string concatenation from input.
- [ ] On create, supply valid `objectClass`/`cn`/`sn` and do not blindly `rebind` on duplicate DNs.
- [ ] On update, distinguish `lookupContext` and `modifyAttributes`; understand LDAP request boundaries.
- [ ] Do not assume JPA `@Transactional` spans multiple LDAP entries; design idempotency/retry strategies for timeouts.
- [ ] Never share `DirContext` across threads, and close contexts when performing low-level JNDI manually.
- [ ] Tested with both interface mocks **and** a test directory; never use real data for intentional failure tests.

## Official Documentation

- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — ContextMapper API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextMapper.html)
- [Spring LDAP — AttributesMapper API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/AttributesMapper.html)
- [Spring LDAP — LdapQueryBuilder and Advanced Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html)
- [Spring Boot — LDAP auto-configuration / LdapTemplate](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html)
