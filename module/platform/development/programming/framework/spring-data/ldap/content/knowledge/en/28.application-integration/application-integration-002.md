# Separating Input DTOs from LDAP Entities

In an application using **Spring Data LDAP**, HTTP clients typically send JSON to create or update user profiles. That JSON data sits outside the server's trust boundary, whereas an **LDAP entity** contains both business data and directory technical details such as the DN, `objectClass`, and schema-controlled attributes. Therefore, the application should **separate input DTOs from LDAP entities** and convert between them using intentional mapping code.

This lesson belongs to the **Application Integration** chapter of the `SPRING_DATA_LDAP` module. It connects hierarchical entry models, DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, and connection security to practical Java API design.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **request DTOs**, **LDAP entities**, and **response DTOs**, and know what data should cross each boundary.
- Explain the risks of deserializing JSON directly into an LDAP entity, especially regarding DNs, `objectClass`, permission attributes, and credentials.
- Design create/update user DTOs that only allow modifying selected business attributes.
- Map DTOs to `inetOrgPerson` entries with Spring Data LDAP, build DNs using dedicated APIs, and persist via a repository.
- Distinguish input validation, schema constraints, directory ACLs, and filter/DN escaping.
- Build a REST API, handle errors, and test both happy paths and attempts by clients to modify disallowed fields.

## 2. Why Not Accept LDAP Entities Directly from HTTP?

Suppose we have an endpoint:

~~~http
POST /api/v1/people
Content-Type: application/json
~~~

An error-prone way to write it is:

~~~java
// Example NOT recommended:
@PostMapping
public DirectoryPerson create(@RequestBody DirectoryPerson person) {
    return repository.save(person);
}
~~~

If the entity has fields such as `dn`, `objectClasses`, `userPassword`, `employeeNumber`, or administrative attributes, a client can try sending those fields. When fields are bound automatically and the application saves the entity as-is, the client risks modifying data outside business authorization. This is a form of **mass assignment / over-posting** vulnerability.

Even when Spring/Jackson cannot bind every attribute type, using the entity directly still creates unnecessary coupling between external JSON and the LDAP storage model. Adding a field to the entity in the future can accidentally widen the API surface.

With LDAP, this risk is especially notable because:

| Component | Why the Server Must Control It |
| --- | --- |
| `dn` | Determines which branch the entry is created/edited in; may contain an RDN built from input. |
| `objectClass` | Governs entry structure and permitted attributes according to the schema. |
| `uid` | May serve as the RDN and business identifier; typically must not be arbitrarily changed after creation. |
| `userPassword` | Authentication-related attribute; must not be attached to an ordinary profile management API. |
| `memberOf`, groups, and permissions | Usually derived from group entries or dedicated directory mechanisms; clients must not set them via profile JSON. |
| Internal attributes | For example, employee ID, account status, or organization code may be managed by another system. |

**Design principle:** the client only states **which business fields it wants to change**; the service decides **which entry may be modified**, how to construct the DN, which LDAP attributes are written, and which directory account executes the operation.

## 3. Three Data Models and Conversion Flow

~~~mermaid
flowchart LR
    A["HTTP JSON<br/>Untrusted"] --> B["CreatePersonRequest<br/>or UpdatePersonRequest"]
    B --> C["Bean Validation<br/>+ business checks"]
    C --> D["PersonDirectoryService<br/>intentional mapping"]
    D --> E["DirectoryPerson<br/>@Entry, @Id, @Attribute"]
    E --> F["LdapRepository / LdapTemplate"]
    F --> G["LDAP server<br/>schema + ACL"]
    G --> F
    F --> H["PersonResponse<br/>public fields"]
    H --> I["HTTP JSON response"]
~~~

| Layer | Source and Purpose | Should It Contain DN / `objectClass`? |
| --- | --- | --- |
| **Create request DTO** | Data the client is allowed to supply when creating a profile. | No. |
| **Update request DTO** | Attributes the client is allowed to change on an existing profile. | No. |
| **LDAP entity** | Maps a directory entry for repository/`LdapTemplate` and schema integration. | May hold DN; `objectClass` is usually declared via mapping metadata. |
| **Response DTO** | Selected subset of data exposed to the API. | Normally no; only include if the API contract explicitly requires it. |

Separating DTOs is an **architectural boundary**, not a replacement for validation or authorization. You still must verify the HTTP caller's identity, the service account's permissions, and LDAP schema rules.

## 4. Designing the Directory and the Entry to Store

Suppose the LDAP directory has the following tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=service
    └── cn=svc-directory-api
~~~

The entry `uid=lan,ou=people,dc=example,dc=org` has the following LDIF structure:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
title: Backend Developer
employeeNumber: E1042
~~~

Where:

- `uid=lan` is the **RDN**; the full path is the **DN**.
- `inetOrgPerson` inherits from `organizationalPerson` and `person`; the schema requires `cn` and `sn`.
- `uid`, `mail`, `title`, and `employeeNumber` may appear under the appropriate schema, but each attribute has a different business policy.
- `employeeNumber` is assigned by the HR system and is **not included in the request DTO** in this lesson.
- The fact that an attribute is allowed by the schema (**MAY**) does not mean an HTTP caller is permitted to write that attribute.

The account `cn=svc-directory-api,ou=service,dc=example,dc=org` is assumed to have permission to **read and create/update allowed attributes under `ou=people`**. In a real deployment, ACLs should tightly restrict scope and operations; the service account does not need administrative privileges over the entire directory.

## 5. Designing an HTTP Contract Independent of LDAP Schema

An employee profile management API might allow:

- **Create:** the client sends `uid`, full name, family name, email, and job title.
- **View profile:** the client receives public fields.
- **Edit profile:** the client only modifies full name, family name, email, and job title; it cannot change `uid`/DN.
- **Group/permission administration or identifier changes:** use separate workflows with explicit authorization and rules.

Example JSON to create a user:

~~~json
{
  "uid": "lan",
  "fullName": "Nguyen Thi Lan",
  "familyName": "Nguyen",
  "email": "lan@example.org",
  "jobTitle": "Backend Developer"
}
~~~

The client **must not** decide:

~~~json
{
  "dn": "uid=lan,ou=admins,dc=example,dc=org",
  "objectClass": ["inetOrgPerson", "somePrivilegedClass"],
  "userPassword": "guess",
  "employeeNumber": "CEO-0001",
  "memberOf": ["cn=admins,ou=groups,dc=example,dc=org"]
}
~~~

The second block illustrates **fields not present in the request contract**, not a valid profile creation command. Good practice is to reject fields outside the DTO using strict JSON settings and continue enforcing authorization checks in the service/directory.

### 5.1. Create DTO

Using a Java record and Jakarta Bean Validation (Spring Boot 3+):

`api/CreatePersonRequest.java`:

~~~java
package com.example.directory.api;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreatePersonRequest(
        @NotBlank
        @Pattern(regexp = "[a-z][a-z0-9._-]{2,31}")
        String uid,

        @NotBlank
        @Size(max = 150)
        String fullName,

        @NotBlank
        @Size(max = 100)
        String familyName,

        @Email
        @Size(max = 254)
        String email,

        @Size(max = 120)
        String jobTitle
) {}
~~~

In this lab, `uid` must start with a lowercase ASCII letter and be 3–32 characters long; remaining characters may be lowercase letters, digits, dots, underscores, and hyphens. This is an **application identifier convention**, not a universal default rule for all LDAP servers.

`@NotBlank` and `@Size` validate basic data constraints; `@Email` checks syntax at the library level and **does not guarantee the email address exists**. Data rules and schema still must be verified in subsequent steps.

### 5.2. Update DTO Differs from Create DTO

An existing user should not be able to change their own `uid` or DN through the profile edit API. Use a separate request for `PATCH`:

`api/UpdatePersonRequest.java`:

~~~java
package com.example.directory.api;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Size;

public record UpdatePersonRequest(
        @Size(max = 150) String fullName,
        @Size(max = 100) String familyName,
        @Email @Size(max = 254) String email,
        @Size(max = 120) String jobTitle
) {}
~~~

Fields that are `null` mean **do not update** in this example. Non-null fields must pass service validation before being written. This simple API **does not yet support deleting an attribute using JSON null**; to remove `mail` or `title`, define a separate explicit operation and use the appropriate LDAP modify/remove mechanism.

Avoid reusing one overly broad DTO for create, update, admin, and authentication: each operation has a different set of allowed attributes.

### 5.3. Response DTO

`api/PersonResponse.java`:

~~~java
package com.example.directory.api;

public record PersonResponse(
        String uid,
        String fullName,
        String familyName,
        String email,
        String jobTitle
) {}
~~~

Returning `PersonResponse` prevents Jackson from accidentally serializing the DN, password, LDAP metadata, or internal attributes if the entity is expanded in the future.

## 6. Mapping LDAP Entries with Spring Data LDAP ODM

Spring Data LDAP uses annotations from Spring LDAP to map LDAP entries to Java objects.

`model/DirectoryPerson.java`:

~~~java
package com.example.directory.model;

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

    @Attribute(name = "title")
    private String jobTitle;

    @Attribute(name = "employeeNumber")
    private String employeeNumber;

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

    public String getJobTitle() { return jobTitle; }
    public void setJobTitle(String jobTitle) {
        this.jobTitle = jobTitle;
    }

    public String getEmployeeNumber() { return employeeNumber; }
    public void setEmployeeNumber(String employeeNumber) {
        this.employeeNumber = employeeNumber;
    }
}
~~~

Unlike the input DTOs, this entity keeps `dn` and `employeeNumber` because the application may need to **read** those fields from the directory; the profile service does not let clients modify `employeeNumber`.

Having a Java setter does not mean an attribute is allowed from the API. Safety lies in **manual mapping from an allowlist of fields**, business checks, and ACLs. If the system has write operations that must not affect `employeeNumber`, verify that the ODM update strategy preserves this attribute and test it against the server; do not assume every `save` method automatically understands your intent to preserve other fields.

At the storage level:

- `@Id` binds to the entry's DN, not an auto-increment numeric key.
- `@Entry(base="ou=people")` scopes mapping to a branch of the directory, combined with the `ContextSource` base.
- `@Attribute` specifies the LDAP attribute name; for example, `fullName` in the API maps to `cn`.
- Many LDAP attributes can hold multiple values. A `String` type in this example fits when data conventions only use a single value; if multiple values are needed, design and test the corresponding collection type.

## 7. Repository and Connection Configuration

`repository/DirectoryPersonRepository.java`:

~~~java
package com.example.directory.repository;

import org.springframework.data.ldap.repository.LdapRepository;
import com.example.directory.model.DirectoryPerson;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
~~~

`LdapRepository` provides convenient CRUD operations to read/write entries via mapped objects. `LdapTemplate` is the right choice when you need finer-grained control over Search, Modify, Rename, or low-level LDAP operations.

With Spring Boot, example configuration:

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-directory-api,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}

  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

Supply the service account password via the `LDAP_BIND_PASSWORD` environment variable and configure the JVM truststore to verify certificates and hostnames. If using `ldap://`, you must enforce **StartTLS before Bind**; never send a Simple Bind with a password over an unencrypted channel.

Setting `fail-on-unknown-properties` causes JSON containing properties outside the request DTO to be rejected instead of silently ignored. This clarifies the API contract, **not replaces** safe mapping or authorization. Verify this configuration in your Spring Boot/Jackson version.

Minimal dependencies for this example: `spring-boot-starter-data-ldap`, `spring-boot-starter-web`, and `spring-boot-starter-validation` (plus starter test for testing). Keep Spring versions compatible via your project's dependency management.

## 8. Building the DN on the Server, Never Accepting DN from the Client

At creation time, the service only takes `uid` from the DTO and builds the DN itself:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

private Name dnFor(String uid) {
    // uid has been validated according to business rules.
    return LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();
}
~~~

With `spring.ldap.base=dc=example,dc=org`, the name `uid=lan,ou=people` is interpreted relative to that base and points to the entry with full DN `uid=lan,ou=people,dc=example,dc=org`. Test how repository/`ContextSource` handles relative DNs in your actual project, especially when using multiple bases or upgrading framework versions.

Using `LdapNameBuilder` (or DN APIs like `LdapName` and `Rdn`) handles DN escaping. **DN escaping differs from LDAP filter escaping**; never concatenate `"uid=" + uid + ",ou=people"` from HTTP input.

### Business Rules When Creating a DN

- Only allow creating entries under the application-controlled `ou=people` branch.
- Use the validated `uid` attribute as the RDN and simultaneously set `uid` inside the entry.
- Do not let the create API pick `ou=admins` or a different `dc`.
- Do not accept `objectClass` from JSON; entity metadata and the directory schema define the classes written.
- Check DN conflicts and `uid` uniqueness policy. The directory blocks duplicate DNs, but does not necessarily block the same `uid` under different DNs.

## 9. Service with Intentional Mapping and CRUD

This is the core boundary of the lesson: every piece of data allowed to be written to LDAP is explicitly stated in code. The following example uses the repository to create, retrieve, and update profile fields; permissions, groups, and passwords must belong to separate services.

`service/PersonDirectoryService.java`:

~~~java
package com.example.directory.service;

import java.util.regex.Pattern;
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

import com.example.directory.api.CreatePersonRequest;
import com.example.directory.api.UpdatePersonRequest;
import com.example.directory.api.PersonResponse;
import com.example.directory.model.DirectoryPerson;
import com.example.directory.repository.DirectoryPersonRepository;

@Service
public class PersonDirectoryService {

    private static final Pattern UID =
            Pattern.compile("[a-z][a-z0-9._-]{2,31}");

    private final DirectoryPersonRepository repository;

    public PersonDirectoryService(DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public PersonResponse create(CreatePersonRequest request) {
        Name dn = dnFor(request.uid());

        if (repository.existsById(dn)) {
            throw new PersonAlreadyExists();
        }

        DirectoryPerson entity = new DirectoryPerson();
        entity.setDn(dn);
        entity.setUid(request.uid());

        // Only fields in the create contract are written:
        entity.setCommonName(required(request.fullName()));
        entity.setSurname(required(request.familyName()));
        entity.setEmail(optional(request.email()));
        entity.setJobTitle(optional(request.jobTitle()));

        // Do not accept objectClass, userPassword, employeeNumber,
        // DN, or membership from the HTTP payload.
        DirectoryPerson saved = repository.save(entity);
        return toResponse(saved);
    }

    public PersonResponse get(String uid) {
        return toResponse(load(uid));
    }

    public PersonResponse updateProfile(
            String uid, UpdatePersonRequest request) {

        if (request.fullName() == null
                && request.familyName() == null
                && request.email() == null
                && request.jobTitle() == null) {
            throw new IllegalArgumentException("No fields to update");
        }

        DirectoryPerson entity = load(uid);

        // PATCH: omitted/null fields remain unchanged.
        if (request.fullName() != null) {
            entity.setCommonName(required(request.fullName()));
        }
        if (request.familyName() != null) {
            entity.setSurname(required(request.familyName()));
        }
        if (request.email() != null) {
            entity.setEmail(required(request.email()));
        }
        if (request.jobTitle() != null) {
            entity.setJobTitle(required(request.jobTitle()));
        }

        // Do not update uid, dn, employeeNumber, or authentication/permission
        // attributes. LDAP schema and ACLs still determine
        // whether the change is allowed.
        DirectoryPerson saved = repository.save(entity);
        return toResponse(saved);
    }

    private DirectoryPerson load(String uid) {
        return repository.findById(dnFor(uid))
                .orElseThrow(PersonNotFound::new);
    }

    private Name dnFor(String uid) {
        if (uid == null || !UID.matcher(uid).matches()) {
            throw new IllegalArgumentException("Invalid uid");
        }
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    private static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Required profile value is blank");
        }
        return value.strip();
    }

    private static String optional(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        return value.strip();
    }

    private static PersonResponse toResponse(DirectoryPerson person) {
        return new PersonResponse(
                person.getUid(),
                person.getCommonName(),
                person.getSurname(),
                person.getEmail(),
                person.getJobTitle()
        );
    }

    public static class PersonNotFound extends RuntimeException {
    }

    public static class PersonAlreadyExists extends RuntimeException {
    }
}
~~~

### Key Points in the Service

1. **DN is built on the server:** the client only sends `uid` and cannot choose the directory branch.
2. **Create only sets permitted fields:** `employeeNumber` and permission attributes are never read from the DTO.
3. **Update loads the existing entry:** fields not in `UpdatePersonRequest` remain untouched on the entity before saving.
4. **Do not change UID/RDN via the profile endpoint:** if renaming is needed, build a separate use case using Modify DN and review group references.
5. **Do not treat `existsById` as a synchronization lock:** two concurrent create requests can both observe "does not exist"; the server will enforce DN conflicts. The application should translate entry-already-exists errors into an appropriate HTTP 409.
6. **No atomicity guarantee for multi-step flows:** a single LDAP Modify has different semantics than a read-modify-save sequence. If lost updates must be prevented when multiple callers edit the same profile, design appropriate coordination or conditional update mechanisms.

For `updateProfile`, **test in practice** that the repository `save` method and ODM configuration do not overwrite attributes outside the API's management scope, especially on servers with operational attributes or other applications writing concurrently. When updating only a fixed set of attributes, you can use `LdapTemplate.modifyAttributes(...)` with `ModificationItem` entries for the exact target attributes instead of saving the entire entity.

**PATCH limitation in this example:** `null` means "skip". To support "remove email", design a dedicated request/operation (for instance `DELETE /people/{uid}/email` or a PATCH with explicit removal semantics), verify delete permissions, and use LDAP modify remove. Do not ambiguously conflate "field omitted" with "delete field".

## 10. Creating a Controller That Only Accepts DTOs

`web/PeopleController.java`:

~~~java
package com.example.directory.web;

import java.net.URI;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import com.example.directory.api.CreatePersonRequest;
import com.example.directory.api.UpdatePersonRequest;
import com.example.directory.api.PersonResponse;
import com.example.directory.service.PersonDirectoryService;

@RestController
@RequestMapping("/api/v1/people")
public class PeopleController {

    private final PersonDirectoryService service;

    public PeopleController(PersonDirectoryService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<PersonResponse> create(
            @Valid @RequestBody CreatePersonRequest request) {

        PersonResponse created = service.create(request);
        URI location = URI.create("/api/v1/people/" + created.uid());
        return ResponseEntity.created(location).body(created);
    }

    @GetMapping("/{uid}")
    public PersonResponse get(@PathVariable String uid) {
        return service.get(uid);
    }

    @PatchMapping("/{uid}")
    public PersonResponse updateProfile(
            @PathVariable String uid,
            @Valid @RequestBody UpdatePersonRequest request) {

        return service.updateProfile(uid, request);
    }
}
~~~

Using `@Valid` triggers Bean Validation on request DTOs (once starter validation is added). For malformed JSON, missing required fields, or invalid values, Spring MVC raises a request error; the system should translate this into a 400 response with a clear message that leaks no sensitive details.

### Business Error Responses

| Case | Suggested HTTP Status | Meaning |
| --- | --- | --- |
| DTO missing `fullName`/`familyName` on create | 400 Bad Request | Validation failure. |
| `uid` fails format rules | 400 Bad Request | Value must not be used to construct/lookup a DN. |
| Request includes fields outside DTO | 400 Bad Request | When unknown-property rejection is enabled. |
| Person to edit not found | 404 Not Found | Corresponding entry does not exist. |
| Duplicate DN/`uid` per conventions | 409 Conflict | Request conflicts with existing data. |
| Insufficient LDAP/ACL permissions | 403 or appropriate business error | Return minimal info; log safely internally. |
| Directory failure/TLS failure/timeout | 503 Service Unavailable | Do not treat infrastructure errors as a missing profile. |

`PersonNotFound` and `PersonAlreadyExists` can be mapped via `@RestControllerAdvice`. Map **specific LDAP errors** by category: entry conflicts, insufficient permissions, schema violations, timeouts, and connection failures should not all be lumped into "bad request". API messages must never expose passwords, service account DNs, or internal stack traces.

## 11. End-to-End Request/Response Examples

### 11.1. Creating a User

~~~http
POST /api/v1/people HTTP/1.1
Content-Type: application/json

{
  "uid": "lan",
  "fullName": "Nguyen Thi Lan",
  "familyName": "Nguyen",
  "email": "lan@example.org",
  "jobTitle": "Backend Developer"
}
~~~

If valid and accepted by the directory, response:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/people/lan
Content-Type: application/json

{
  "uid": "lan",
  "fullName": "Nguyen Thi Lan",
  "familyName": "Nguyen",
  "email": "lan@example.org",
  "jobTitle": "Backend Developer"
}
~~~

The actual entry lives under `ou=people` at the DN built by the service, with the `objectClass` set declared in the entity mapping. The server validates schema, create permissions, and DN uniqueness.

### 11.2. Updating Allowed Profile Fields

~~~http
PATCH /api/v1/people/lan HTTP/1.1
Content-Type: application/json

{
  "jobTitle": "Senior Backend Developer",
  "email": "lan.nguyen@example.org"
}
~~~

The service loads the existing entry and updates the two attributes `title`/`mail`. The fields `uid`, `cn`, `sn`, and `employeeNumber` are left untouched **according to the application mapping's intent**.

### 11.3. Client Attempting to Alter DN or Permissions

~~~http
PATCH /api/v1/people/lan HTTP/1.1
Content-Type: application/json

{
  "dn": "uid=lan,ou=admins,dc=example,dc=org",
  "memberOf": ["cn=admins,ou=groups,dc=example,dc=org"]
}
~~~

These fields do not exist in `UpdatePersonRequest`. With unknown-property rejection enabled, the framework returns **400** before the service executes an update. Even if JSON settings merely ignore unknown fields, the service still does not read those attributes; maintain LDAP ACLs to limit blast radius from buggy code or operations outside the controller.

## 12. DTOs Separated from Validation, ACLs, and Authentication

Separating DTOs is necessary, yet not sufficient on its own to protect the directory.

### 12.1. Layered Checks

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Caller authenticated?"}
    B -->|"No"| Z["401 Unauthorized"]
    B -->|"Yes"| C{"Authorized to act?"}
    C -->|"No"| Y["403 Forbidden"]
    C -->|"Yes"| D{"Valid DTO?"}
    D -->|"No"| X["400 Bad Request"]
    D -->|"Yes"| E["Service enforces business rules<br/>+ allowed-field mapping"]
    E --> F["LDAP Bind service account over TLS"]
    F --> G{"Directory schema + ACL allow?"}
    G -->|"Yes"| H["Save/read entry and return response DTO"]
    G -->|"No"| I["Controlled error handling"]
~~~

- **HTTP authentication** identifies who is calling the API (e.g., via Spring Security, session, or token).
- **HTTP authorization** verifies whether that caller is allowed to create or edit the specific profile.
- **Bean Validation** checks the shape and value formats of the request.
- **Business rules** verify identifiers, organizational scope, uniqueness, and permitted fields.
- **LDAP schema and ACLs** enforce entry and attribute controls inside the directory.

A successful Bind using the LDAP service account **does not prove the REST API caller is logged in**, nor does it grant the HTTP caller all privileges of the service account.

### 12.2. Securing Connections and Secrets

Simple Bind over unencrypted LDAP can expose passwords; use **LDAPS** or **StartTLS before Bind**, verifying certificates and hostnames. Never write passwords in source code, logs, or API payloads. Restrict service account privileges to `ou=people` and separate read/write accounts if operational requirements dictate.

LDAP `userPassword` is not a public profile field and must not be added to create/update DTOs just because you want to "create an account". Setting or changing login credentials requires a separate flow with identity verification, password storage conforming to directory policy, and appropriate authorization.

### 12.3. Querying Attributes with Safe Filters

If you need to look up a person before updating, do not concatenate filters from input:

~~~java
// UNSAFE:
String rawFilter = "(uid=" + requestUid + ")";
~~~

Use the filter-building API:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(requestUid);
~~~

`LdapQueryBuilder` escapes **filter values**; validating input against business rules is still required. **DN escaping** follows different rules and must go through `LdapNameBuilder` or an equivalent API. For public search requests, also add base/scope restrictions, result limits, timeouts, and read access controls.

## 13. Common Integration Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| `@RequestBody DirectoryPerson` | Clients can affect internal fields as the entity evolves. | Use request DTOs with an allowlist of fields. |
| Returning the entity directly in HTTP responses | Can leak DNs, internal attributes, or LDAP metadata. | Create a dedicated response DTO. |
| Accepting DN or `objectClass` from requests | Lets clients choose branches or improper entry structures. | Have the service build the DN and define object classes in metadata. |
| One DTO for create/update/admin | Operation permission sets get mixed together. | Create separate DTOs per operation. |
| Relying solely on `@Valid` | Does not authenticate callers or enforce LDAP scope. | Combine authn/authz, business rules, schema, and ACLs. |
| Concatenating DN/filter strings | Malformed DNs or LDAP injection. | Use `LdapNameBuilder` and `LdapQueryBuilder`. |
| Allowing `uid` updates like editing `mail` | RDN/DN and group references can fall out of sync. | Build a dedicated Rename/Modify DN use case. |
| Treating JSON `null` as delete-attribute everywhere | Can unintentionally wipe data. | Explicitly define PATCH/PUT and absence vs. null semantics. |
| Read-modify-save without concurrency considerations | Can overwrite changes from another request. | Test concurrency; use attribute-specific updates or suitable coordination. |
| Assuming repository automatically keeps all other fields immutable | ODM configuration may handle null/multi-valued fields unexpectedly. | Run readback tests against a real server; use targeted LDAP Modify when needed. |
| Checking duplicates with Search and assuming total safety | Race condition; identical `uid` under different DNs can still collide. | Handle conflicts at the server and enforce uniqueness policy. |

## 14. Testing the DTO → Entity → Directory Flow

Use a dedicated directory for integration testing with the `inetOrgPerson` schema and simulated ACLs. Seed data via LDIF, run Spring Boot tests, and clean up fixtures afterward.

### 14.1. Test Matrix

| Case | Expected Result |
| --- | --- |
| Create valid profile | HTTP 201; entry appears under `ou=people` with matching `uid`, `cn`, `sn`, `mail`, and `title`. |
| Create missing `familyName` | HTTP 400 before reaching the repository; no schema-error entry created. |
| Create with invalid `uid` format | HTTP 400; no new DN generated. |
| Create with existing `uid` | HTTP 409; existing entry is not overwritten. |
| Concurrent create requests with same `uid` | One may succeed, the other receives a conflict; no duplicate DN entries created. |
| Extra `dn`/`objectClass` sent in create DTO | HTTP 400 when strict JSON is enabled; branch/object class not altered by client. |
| `memberOf`/`userPassword` sent in update DTO | HTTP 400 with strict JSON; unauthorized attributes in directory untouched. |
| PATCH sending only `jobTitle` | Only job title changes; `uid`, DN, `employeeNumber`, and other fields stay unchanged. |
| PATCH sending blank name | HTTP 400; mandatory `cn`/`sn` preserved. |
| PATCH sending empty JSON | HTTP 400 because there are no fields to update. |
| PATCH sending `email: null` | Per the example contract: existing email remains unchanged. |
| Fetch non-existent user | HTTP 404; no internal directory info returned. |
| LDAP account lacks edit permission | Operation fails cleanly, entry protected. |
| TLS/cert error | Connection does not downgrade to plaintext. |
| Response JSON after create/read | Contains only the five fields `uid`, `fullName`, `familyName`, `email`, `jobTitle`; no DN/`employeeNumber` leaked. |

### 14.2. Verifying Attributes Clients Must Not Modify

An important integration test is setting `employeeNumber=E1042` on `uid=lan`, issuing a PATCH to change `jobTitle`, and then reading directly from LDAP using a test account:

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-directory-api,ou=service,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=inetOrgPerson)" \
  dn objectClass uid cn sn mail title employeeNumber
~~~

Expect `title` to receive the new value while `employeeNumber` remains `E1042`. Otherwise, adjust the update strategy (for example, using LDAP Modify solely on `title`) rather than assuming "omitting a field from the DTO" automatically guarantees every save strategy preserves state.

### 14.3. Testing Filter/DN Injection

Even though `uid` in this lab is constrained by regex, test inputs such as:

~~~text
uid=lan,ou=admins
uid=*
uid=lan)(|(uid=*))
uid=lan\2a
~~~

All fail the `uid` regex and must be blocked before constructing a DN. If username rules change later, continue using proper DN and filter encoding APIs.

### 14.4. Testing the Mapper in Isolation

In addition to integration tests, write service unit tests with a mocked repository to verify:

- Mapping `fullName → cn`, `familyName → sn`, `jobTitle → title`.
- `employeeNumber` receives no data from the request.
- `uid` is only set on creation; updates derive from the path and existing DN.
- `PersonResponse` does not serialize LDAP metadata.
- Every field modified in PATCH belongs to the allowlist.

Unit tests catch mapping mistakes; tests against a real/embedded directory catch schema, DN, ACL, and Spring LDAP update behavior issues.

## 15. Extended Exercises

**Exercise 1 — Read-only attribute:** add `employeeNumber` to `PersonResponse` for display, without adding it to Create/Update DTOs. Write a test proving clients cannot alter it via the profile endpoint.

**Exercise 2 — Delete email operation:** design an explicit endpoint to remove the `mail` attribute, check permissions, invoke the appropriate LDAP Modify, and handle the case where the attribute does not exist. Do not merge "field absent" and "delete" semantics.

**Exercise 3 — Username change workflow:** explain why changing `uid` may require Modify DN while updating references from `groupOfNames` groups or external systems storing DNs. Design a separate, restricted admin API.

**Exercise 4 — Repository and LdapTemplate queries:** add a feature to search people by email using `LdapQueryBuilder`, restricting base to `ou=people` and capping result count. The search API must return only response DTOs, never raw entities.

**Exercise 5 — Concurrent data updates:** send two concurrent PATCH requests updating two different attributes. Observe repository/save behavior and test an attribute-specific LDAP Modify strategy to avoid overwriting changes outside the target scope.

## 16. Self-Review Questions

1. Why does `@RequestBody DirectoryPerson` create risk even if the entity currently has no sensitive fields?
2. Does an attribute allowed by the `inetOrgPerson` schema mean a client may edit it through the API?
3. Why does the Create DTO contain `uid` while a regular profile Update DTO does not?
4. Who decides the DN and `objectClass` of an entry when creating a user?
5. What does `@Valid` solve, and what still must be handled by authorization/ACLs?
6. Why should `PersonResponse` be separated even if the request DTO is already designed safely?
7. What is the difference between a missing JSON field and a JSON field set to `null` in a PATCH request?
8. When calling `save` on a loaded entity, what must be tested to ensure attributes managed by other systems are not lost?
9. Why must LDAP filter value escaping be distinguished from DN escaping?
10. How do you explain why a valid HTTP request can still be rejected by the LDAP server due to schema or ACLs?

**Takeaway:** **Request DTOs are the contract of allowed incoming data**, **LDAP entities are schema-aligned storage models**, and **Response DTOs are the data permitted for disclosure**. Every conversion among them must be intentional: the server determines DNs, object classes, writable fields, and operation permissions. Spring Data LDAP makes mapping and repositories convenient, while validation, ACLs, TLS, and integration testing remain the application's responsibility.

### References

- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, object mapping, and entry access.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, ODM, DN builders, and LDAP operations.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, DNs, object classes, and schemas.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): authentication and connection security.
