# Designing APIs to Read, Create, Update, and Delete Entries

> **Chapter:** Application Integration  
> **Module:** SPRING_DATA_LDAP — using Spring Data LDAP to map LDAP entries to Java objects, query via repositories/`LdapTemplate`, and perform CRUD on the directory tree.

An employee management service often exposes HTTP APIs for admin UIs, batch jobs, or other systems. While clients interact via JSON and HTTP status codes, the actual data lives in an **LDAP directory** governed by **Distinguished Names (DNs)**, `objectClass`, schemas, and access permissions. Placing `LdapRepository` or `LdapTemplate` straight inside a controller is not enough to build a safe, stable API.

A sound design separates: **HTTP contract → authentication and authorization → input validation → DN resolution → LDAP operation → error handling → response**. At the same time, the API must distinguish among creating an entry, modifying attributes, changing a DN, deleting an entry, and deleting an entire subtree.

This lesson builds an example API for `inetOrgPerson` users under `ou=people` using Spring Boot, Spring LDAP, and Spring Data LDAP. Examples use Java 17+, HTTP REST, and a test directory with matching schema. When applying this to Active Directory or other servers, verify the actual server's schema, naming rules, ACLs, and password handling.

## 1. API Objectives and Boundaries

Suppose the directory has the structure:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=binh
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-reader
~~~

The application exposes an API for a user entry **directly under `ou=people`**, using `uid` as the RDN. Clients cannot pass arbitrary DNs or choose another OU.

| Operation | HTTP Endpoint | Meaning |
|---|---|---|
| Read entry | `GET /api/people/{uid}` | Return displayable fields of an entry |
| Create entry | `POST /api/people` | Create a new entry under the configured OU |
| Replace API-managed fields | `PUT /api/people/{uid}` | Reassign `cn`, `sn`, and `mail` per the API contract |
| Delete entry | `DELETE /api/people/{uid}` | Delete an entry after checking permissions and business policy |
| List search | `GET /api/people?uid=...` | Optional extension; uses explicit filter and base |

This lesson chooses `PUT` to illustrate **replacing the entire set of fields managed by this endpoint**, not replacing the entire LDAP entry. `objectClass`, DN, UID, group memberships, and other attributes are **not deleted** simply because the JSON omits them.

In a real system, deleting a user or provisioning a login identity is usually sensitive. A profile CRUD API must not by default set `userPassword` or bypass organizational provisioning, auditing, and approval workflows.

## 2. Layered Design: Keep LDAP Out of the Controller

~~~mermaid
flowchart TD
    CLIENT["Client: JSON / HTTPS"] --> SECURITY["Spring Security<br/>authentication + authorization"]
    SECURITY --> CONTROLLER["REST Controller<br/>route, validation, HTTP"]
    CONTROLLER --> SERVICE["Directory Service<br/>business policy + DN"]
    SERVICE --> LDAP["LdapTemplate / LdapRepository<br/>search, bind, modify, unbind"]
    LDAP --> SERVER["LDAP directory<br/>schema, ACL, DIT"]
    SERVER --> LDAP
    LDAP --> SERVICE
    SERVICE --> CONTROLLER
    CONTROLLER --> CLIENT
~~~

Division of responsibilities:

| Layer | Should Do | Should Not Do |
|---|---|---|
| Controller | Receive DTOs, `@Valid`, routing, return HTTP responses | Concatenate DNs/filters or drive JNDI directly |
| Service | Select valid LDAP branch, enforce CRUD policies, translate business errors | Trust client-supplied DNs or OUs |
| Mapper | Convert `Attributes`/entities to DTOs and vice versa | Silently wipe fields missing from a projection |
| Repository/`LdapTemplate` | Perform LDAP operations within configured scope | Substitute for API user authorization |
| LDAP server | Enforce schema, ACLs, entry naming, LDAP operations | Understand HTTP rules or web client roles |

**Spring Data LDAP repositories and `LdapTemplate` can coexist.** Repositories fit routine entity operations; `LdapTemplate` is helpful when you need control over DNs, projections, and attribute modifications via `ModificationItem`.

## 3. An HTTP Resource Is Not a 1:1 Copy of an LDAP Entry

Example JSON sent by a client when creating an employee:

~~~json
{
  "uid": "lan",
  "cn": "Tran Thi Lan",
  "sn": "Tran",
  "mail": "lan@example.org"
}
~~~

Never let clients freely send:

~~~json
{
  "dn": "uid=lan,ou=admins,dc=example,dc=org",
  "objectClass": ["top", "person", "inetOrgPerson"],
  "userPassword": "example"
}
~~~

Reasons:

- **The DN must be constructed by the application server** from a validated UID and an allowed branch.
- **`objectClass` is decided by the application's schema design**, not an arbitrary class list provided by clients.
- **Credentials/passwords do not belong in an ordinary profile API**; password creation or reset mechanisms belong in dedicated flows with appropriate verification and security policies.
- **Unreturned LDAP attributes** must not be treated as nulls to delete.
- **LDAP has multi-valued attributes**; the JSON representation must pick clear data types and rules.

A simple, well-bounded HTTP DTO is easier to test than exposing raw `@Entry` entities or `Attributes` to clients.

## 4. Connection Configuration and Dependencies

Example Maven dependencies for Spring Boot with appropriate dependency management:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
</dependencies>
~~~

`application.yml` configuration:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL}
    base: ${LDAP_BASE_DN}
    username: ${LDAP_SERVICE_DN}
    password: ${LDAP_SERVICE_PASSWORD}
~~~

Suppose in the test environment:

~~~text
LDAP_URL=ldaps://ldap-test.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_SERVICE_DN=cn=app-reader,ou=services,dc=example,dc=org
LDAP_SERVICE_PASSWORD=<secret-provisioned-securely>
~~~

The name `app-reader` is only illustrative; for a write-capable API, the service account must be granted the required ACLs under `ou=people`. **Never use a directory-wide admin account** just to demo CRUD operations.

`spring.ldap.base` is the root of `ContextSource`. DNs passed to `LdapTemplate` in the examples below are expressed **relative to this root**. If you call:

~~~java
LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();
~~~

The effective DN in the directory is:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

Do not manually append `dc=example,dc=org` to relative DNs when `ContextSource` already configures that base.

## 5. DTO Contracts and Validation Rules

Examples using Java records and Jakarta Bean Validation (suitable for Spring Boot 3+):

~~~java
package org.example.directory.api;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreatePersonRequest(
        @NotBlank
        @Pattern(regexp = "[A-Za-z0-9._-]{1,64}")
        String uid,

        @NotBlank
        @Size(max = 128)
        String cn,

        @NotBlank
        @Size(max = 128)
        String sn,

        @Email
        @Size(min = 3, max = 254)
        String mail) {
}
~~~

`uid` is constrained by this example's own policy, not a universal rule across all LDAP servers. In an international application, identity policy may allow Unicode or other character sets; in that case, validate and DN-encode properly instead of blindly loosening the regex without testing.

For `PUT`, the UID comes from the path and **does not change**. Only API-permitted attributes are updated:

~~~java
package org.example.directory.api;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ReplacePersonRequest(
        @NotBlank @Size(max = 128) String cn,
        @NotBlank @Size(max = 128) String sn,
        @Email @Size(min = 3, max = 254) String mail) {
}
~~~

Response DTO:

~~~java
package org.example.directory.api;

public record PersonResponse(
        String uid,
        String cn,
        String sn,
        String mail) {
}
~~~

**`PUT` API convention:** `cn` and `sn` must have valid values; `mail` may be `null` or omitted from JSON, which means **remove the `mail` attribute**. An empty email string is rejected by `@Size(min = 3)`, rather than implicitly meaning deletion.

Because `PUT` uses full-representation replacement for the managed fields, if a client wants to change only `cn` while preserving `mail`, the client must supply the current `mail` or use a dedicated `PATCH` endpoint. Document this clearly in the API contract to avoid accidental data loss.

**Validation distinction:** `@NotBlank`, `@Size`, and `@Email` validate the HTTP contract; the directory server still independently validates attribute syntax, `objectClass`, naming rules, and ACLs. Java validation does not replace schema checking.

## 6. Building DNs from Controlled RDNs

An API that accepts `uid` instead of a full DN prevents clients from navigating into other branches. With Spring LDAP, use `LdapNameBuilder` to properly escape RDN components:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDns {

    private PersonDns() {
    }

    public static Name byUid(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }
}
~~~

Comparison:

~~~java
// Avoid concatenating DNs directly with user input:
String unsafeDn = "uid=" + userInput + ",ou=people";

// Prefer the DN builder API:
Name safeDn = PersonDns.byUid(validatedUid);
~~~

With `LdapNameBuilder`, special characters in RDNs are handled per DN syntax. **Escaping does not replace authorization**: if an application lets requests pick `ou=admins` or `dc=another-company`, out-of-scope access remains possible.

Before write operations, decide additional rules: is UID case-sensitive, can UID be renamed, is uniqueness scoped to one OU or across branches, and can an entry holding group memberships be deleted? These rules are **business policies** and cannot be inferred purely from a DN.

## 7. Mapper Reading LDAP Entries into DTOs

`LdapTemplate.lookup(...)` can use an `AttributesMapper<T>` to consume attributes returned by the LDAP server. The mapper should verify required attributes, Java types, and value counts rather than blindly casting to `String`.

~~~java
package org.example.directory.api;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class PersonAttributesMapper {

    private PersonAttributesMapper() {
    }

    public static PersonResponse map(Attributes attrs)
            throws NamingException {
        return new PersonResponse(
                requiredText(attrs, "uid"),
                requiredText(attrs, "cn"),
                requiredText(attrs, "sn"),
                optionalText(attrs, "mail"));
    }

    private static String requiredText(
            Attributes attrs, String name) throws NamingException {
        String value = optionalText(attrs, name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required LDAP attribute: " + name);
        }
        return value;
    }

    private static String optionalText(
            Attributes attrs, String name) throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        if (attribute.size() != 1) {
            throw new IllegalStateException(
                    "Expected one LDAP value for attribute: " + name);
        }

        Object value = attribute.get();
        if (!(value instanceof String text)) {
            throw new IllegalStateException(
                    "Expected String LDAP attribute: " + name);
        }
        return text;
    }
}
~~~

In LDAP, `cn` can be a multi-valued attribute; the mapper above establishes an **API convention** that the DTO accepts only a single value for `cn` and the mapped fields. If real data has multiple `cn` or `mail` values, update the contract to use collections or a predefined selection rule. Do not treat calling `Attribute.get()` as selecting a "primary value" from a multi-valued set.

Do not serialize raw `Attributes` straight to JSON: they may contain sensitive data, JNDI types that do not serialize reliably, and attributes clients have no reason to see.

## 8. CRUD Service with LdapTemplate

To clearly demonstrate DN construction and per-attribute updates, this example uses `LdapTemplate`. An `LdapRepository` version can replace some operations, provided you understand entity update semantics and unloaded attributes.

Minimal domain exceptions:

~~~java
package org.example.directory.api;

public final class PersonNotFoundException
        extends RuntimeException {
    public PersonNotFoundException(String uid) {
        super("Person not found for uid: " + uid);
    }
}

public final class PersonAlreadyExistsException
        extends RuntimeException {
    public PersonAlreadyExistsException(String uid) {
        super("Person already exists for uid: " + uid);
    }
}
~~~

*These two classes are separate Java files in a real project; placed together in one code block for brevity.*

### 8.1. Reading with lookup

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public PersonResponse get(String uid) {
    Name dn = PersonDns.byUid(uid);
    try {
        return ldapTemplate.lookup(
                dn,
                (AttributesMapper<PersonResponse>)
                        PersonAttributesMapper::map);
    } catch (org.springframework.ldap.NameNotFoundException ex) {
        throw new PersonNotFoundException(uid);
    }
}
~~~

When searching by UID without knowing the DN, use `ldapTemplate.search(...)` with base `ou=people`, an appropriate scope, and an `(uid=...)` filter escaped by the builder. Do not widen the search base to the entire directory merely because the UID wasn't found in the designated branch.

In this example **UID is the RDN**, so `lookup` by DN expresses intent more accurately than `search`.

### 8.2. Creating with bind

`LdapTemplate.bind(...)` adds a new entry, with DN and attributes built from validated data:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

public void create(CreatePersonRequest request) {
    Name dn = PersonDns.byUid(request.uid());

    Attributes attrs = new BasicAttributes(true);
    Attribute objectClasses = new BasicAttribute("objectClass");
    objectClasses.add("top");
    objectClasses.add("person");
    objectClasses.add("organizationalPerson");
    objectClasses.add("inetOrgPerson");

    attrs.put(objectClasses);
    attrs.put("uid", request.uid());
    attrs.put("cn", request.cn());
    attrs.put("sn", request.sn());

    if (request.mail() != null) {
        attrs.put("mail", request.mail());
    }

    try {
        ldapTemplate.bind(dn, null, attrs);
    } catch (org.springframework.ldap.NameAlreadyBoundException ex) {
        throw new PersonAlreadyExistsException(request.uid());
    }
}
~~~

Here, `objectClass` values are chosen by the application per the `inetOrgPerson` schema. The entry requires `cn` and `sn` because it inherits from `person`. The parent `ou=people` **must already exist**, and the bind account must have permission to add entries in that branch.

**Avoid relying solely on check-then-bind to enforce uniqueness.** Two concurrent requests can both observe "does not exist", then both attempt Add. The directory server must enforce duplicate DN detection, causing one request to receive an error. The API maps duplicate DN errors to `409 Conflict` instead of creating two entries with the same DN.

### 8.3. Updating Specific Attributes with Modify

To update `cn`, `sn`, and `mail` **without changing `uid` or `objectClass`**, use `ModificationItem`:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

public void replace(String uid, ReplacePersonRequest request) {
    Name dn = PersonDns.byUid(uid);

    Attribute mail = request.mail() == null
            ? new BasicAttribute("mail")
            : new BasicAttribute("mail", request.mail());

    ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("cn", request.cn())),
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("sn", request.sn())),
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                mail)
    };

    try {
        ldapTemplate.modifyAttributes(dn, changes);
    } catch (org.springframework.ldap.NameNotFoundException ex) {
        throw new PersonNotFoundException(uid);
    }
}
~~~

Per LDAP Modify semantics, replacing an attribute with an **empty value set** removes that attribute; `new BasicAttribute("mail")` expresses removing `mail` in `PUT`. Test this behavior on the JNDI/provider version and directory your system runs.

All `ModificationItem` entries are sent in a single LDAP Modify operation. Under standard LDAP semantics, the entire modification list on **one entry** is processed atomically; if one modification is invalid, the operation fails rather than committing halfway. This does **not** give the API multi-entry or cross-service transactions.

**Do not change `uid` via attribute Modify if UID is the RDN.** Renaming an entry or moving branches is a separate `ModifyDN`/`rename` operation that must account for updating group references, permissions, and downstream apps. This lesson's API intentionally treats UID as immutable.

### 8.4. Deleting with unbind

~~~java
import javax.naming.Name;

public void delete(String uid) {
    Name dn = PersonDns.byUid(uid);
    try {
        ldapTemplate.unbind(dn);
    } catch (org.springframework.ldap.NameNotFoundException ex) {
        throw new PersonNotFoundException(uid);
    }
}
~~~

`unbind` deletes the specified entry. If the entry still has **children** in the directory, servers typically disallow standard Delete and return an error such as `notAllowedOnNonLeaf (66)`. Never turn `DELETE /api/people/{uid}` into a recursive subtree delete without an explicit contract and authorization.

Deleting an entry can affect group memberships or external system references; do not assume every directory cleans up all references automatically. In HR workflows, **disabling or archiving** is often safer and more compliant with policy than physical deletion.

### 8.5. Placing the Methods Inside a Service

The `get`, `create`, `replace`, and `delete` snippets above are **method bodies** inside a service accepting `LdapTemplate` via constructor:

~~~java
package org.example.directory.api;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Place get(...), create(...), replace(...), delete(...)
    // as illustrated in subsections 8.1–8.4.
}
~~~

When assembling this into a runnable project, add the corresponding imports and place each public class in a matching Java file. These snippets illustrate the API and LDAP flow rather than a complete Maven project to copy into a single file.

## 9. REST Controller: Translating Outcomes to HTTP

Use Spring MVC to bind JSON requests and return response status codes:

~~~java
package org.example.directory.api;

import java.net.URI;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Pattern;

import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Validated
@RequestMapping("/api/people")
public class PersonController {

    private final PersonDirectoryService service;

    public PersonController(PersonDirectoryService service) {
        this.service = service;
    }

    @GetMapping("/{uid}")
    public PersonResponse get(
            @PathVariable
            @Pattern(regexp = "[A-Za-z0-9._-]{1,64}") String uid) {
        return service.get(uid);
    }

    @PostMapping
    public ResponseEntity<Void> create(
            @Valid @RequestBody CreatePersonRequest request) {
        service.create(request);
        URI location = URI.create("/api/people/" + request.uid());
        return ResponseEntity.created(location).build();
    }

    @PutMapping("/{uid}")
    public ResponseEntity<Void> replace(
            @PathVariable
            @Pattern(regexp = "[A-Za-z0-9._-]{1,64}") String uid,
            @Valid @RequestBody ReplacePersonRequest request) {
        service.replace(uid, request);
        return ResponseEntity.noContent().build();
    }

    @DeleteMapping("/{uid}")
    public ResponseEntity<Void> delete(
            @PathVariable
            @Pattern(regexp = "[A-Za-z0-9._-]{1,64}") String uid) {
        service.delete(uid);
        return ResponseEntity.noContent().build();
    }
}
~~~

Constructing `Location` via string concatenation in this example is **only safe** because UID is restricted to ASCII characters that require no path-segment escaping. If UID rules allow spaces, `/`, or Unicode, use a URI builder with proper encoding and test the resulting paths.

`@Validated` enables constraint checking on controller parameters in an appropriately configured Spring MVC setup; exact exceptions thrown on method validation failures can vary by Spring version. Errors on `@Valid @RequestBody` typically produce HTTP `400` in standard Spring MVC configuration.

### Recommended HTTP Status Table

| Operation | Success | Common Errors |
|---|---|---|
| `GET` | `200 OK` with `PersonResponse` | `404` if DN does not exist |
| `POST` | `201 Created` and `Location` | `400` invalid data; `409` DN already exists |
| `PUT` | `204 No Content` | `400` invalid data; `404` DN does not exist |
| `DELETE` | `204 No Content` | `404` DN does not exist; `409` if blocked by business constraints |
| Any operation | Per contract | `401` if unauthenticated; `403` if authenticated but unauthorized |
| Temporary infrastructure failure | Unsuccessful | `503 Service Unavailable` if directory is genuinely unavailable |

These codes reflect **API design**, not a blind 1:1 mapping of every LDAP result code. For instance, `insufficientAccessRights (50)` from LDAP when the app uses a service account may indicate a **backend permission misconfiguration**, not necessarily the HTTP caller's permissions, and should not mechanically return `403` to the client.

## 10. Normalizing Business and LDAP Errors

Example using Spring Framework 6 `ProblemDetail`:

~~~java
package org.example.directory.api;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class PersonApiErrors {

    @ExceptionHandler(PersonNotFoundException.class)
    public ProblemDetail notFound(PersonNotFoundException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Person entry does not exist");
        problem.setTitle("Person not found");
        return problem;
    }

    @ExceptionHandler(PersonAlreadyExistsException.class)
    public ProblemDetail conflict(PersonAlreadyExistsException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, "Person UID already exists");
        problem.setTitle("Person already exists");
        return problem;
    }
}
~~~

When unexpected errors originate from the LDAP server, log an operational event with an error code and correlation ID, but **never return raw diagnostic messages, bind DNs, passwords, or entire LDAP entries** to the client. Classify additional errors as needed:

| Common LDAP Result | Possible Meaning | Response Handling |
|---|---|---|
| `noSuchObject (32)` | Base/entry does not exist | For target DN lookup: 404; for misconfigured base: treat as configuration error |
| `entryAlreadyExists (68)` | Duplicate DN on Add | 409 when client creates an already existing resource |
| `invalidDNSyntax (34)` | Malformed DN syntax | 400 if caused by input; backend error if DN was built wrongly |
| `objectClassViolation (65)` | Missing MUST, invalid class/attribute | 400/422 if client data caused it; configuration error if mapping is wrong |
| `invalidAttributeSyntax (21)` | Value violates syntax | 400/422 if confirmed to be invalid input |
| `insufficientAccessRights (50)` | Bind account lacks privileges | Investigate ACLs; do not assume 403 for end user |
| `notAllowedOnNonLeaf (66)` | Deleting an entry that has children | 409 or contract-defined response; never silently cascade delete |
| `unavailable (52)` or connection failure | Server cannot serve requests | 503 when confirmed as temporary outage |
| `invalidCredentials (49)` | Backend bind credentials wrong/expired | Never return password or account details; report infrastructure error and alert |

When receiving unexpected LDAP errors, never `catch (Exception)` and return 200 with empty JSON. Schema errors, permission failures, timeouts, and missing data are distinct categories that require preserving proper server-side diagnostics.

In Spring LDAP, JNDI exceptions are normally translated into Spring LDAP exceptions; check exact class names, hierarchy, and translation behavior for your framework version.

## 11. When to Use LdapRepository?

Spring Data LDAP can map LDAP entries to Java entities:

~~~java
package org.example.directory.model;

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

    public DirectoryPerson() {
    }

    // Getters/setters for ODM.
}
~~~

Repository:

~~~java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
~~~

Choices:

| Need | Appropriate Choice |
|---|---|
| Searching/reading entities via ODM mapping | `LdapRepository` |
| Full entity CRUD by agreed DN and mapping | Repository once `save(...)` semantics are verified |
| Creating an entry with a fixed attribute set | `LdapTemplate.bind(...)` |
| Targeted updates to a few attributes | `LdapTemplate.modifyAttributes(...)` |
| Reading a subset of attributes into a DTO | `LdapTemplate.search(...)` with `AttributesMapper` |
| Changing DN/RDN or moving an entry to another OU | `LdapTemplate.rename(...)` when policy permits |

**Be careful with partial updates:** an entity loaded with only a few attributes may contain `null` for the remaining fields. Do not modify one field and call `repository.save(entity)` without verifying the framework preserves unloaded attributes. For APIs updating individual fields, using `ModificationItem` or an explicit patch state model is usually safer.

## 12. PUT and PATCH: Handling Null, Missing, and Remove

A `PATCH` API often needs to distinguish three states:

| JSON Request | Meaning Under Merge-Patch Contract |
|---|---|
| `mail` key absent | Do not change `mail` |
| `"mail": null` | Remove `mail` attribute |
| `"mail": "new@example.org"` | Replace `mail` with new value |

This **differs** from the `PUT` contract in this lesson, where a null or missing `mail` field removes it within the endpoint's managed attributes. With a record DTO field `String mail`, Jackson normally maps both "missing" and JSON `null` to Java `null`; if `PATCH` must distinguish them, use a request representation that tracks field presence.

You can use `JsonNode`, a `FieldUpdate<T>` wrapper, or a suitable nullable-tracking library. Illustrative example:

~~~java
// Pseudocode for determining changes from a JSON patch:
if (!json.has("mail")) {
    // Do not add a ModificationItem for mail.
} else if (json.get("mail").isNull()) {
    // REPLACE_ATTRIBUTE with an empty set -> removes mail.
} else {
    // Validate mail, then REPLACE_ATTRIBUTE with the new value.
}
~~~

Before supporting general patches, explicitly define which attributes are editable and avoid letting clients supply `ModificationItem` lists or arbitrary attribute names. `uid`, `objectClass`, group membership, passwords, and operational attributes usually require dedicated endpoints and policies.

Never equate **absent from read output** with **delete request on write**: an attribute might simply be absent due to a projection or ACL.

## 13. Designing Permissions and Controlling Each Operation

Spring Security can authenticate API users via LDAP bind, OIDC, sessions, or other mechanisms. However, `LdapTemplate`/repositories typically execute operations using a **configured service account**, rather than reusing the HTTP caller's DN/password.

Example authorization policy:

| Path | Application Permission | Service Account LDAP Permission |
|---|---|---|
| `GET /api/people/{uid}` | `PEOPLE_READ` or self-profile view policy | Read required DTO attributes |
| `POST /api/people` | `PEOPLE_CREATE` | Add under designated OU |
| `PUT /api/people/{uid}` | `PEOPLE_UPDATE` | Modify `cn`, `sn`, `mail` |
| `DELETE /api/people/{uid}` | `PEOPLE_DELETE` | Delete within approved scope |

Expressing permissions on a service/controller with Spring Security method security:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;

// Placed on a write method after @EnableMethodSecurity is enabled:
@PreAuthorize("hasAuthority('PEOPLE_CREATE')")
public void createPerson(CreatePersonRequest request) {
    service.create(request);
}
~~~

This illustrates a protected method; in practice, place the annotation on a **Spring-managed bean**, enable `@EnableMethodSecurity`, and clarify where `Authentication`/authorities originate. Never place this annotation on code bypassing Spring proxies and expect it to enforce automatically.

**Business authorization and directory ACLs are two separate layers.** A service account having write access does not mean every logged-in user may invoke the edit API. Conversely, a caller holding `PEOPLE_UPDATE` cannot bypass ACLs enforced by the LDAP server against the service account.

### Data and Operational Security

- Protect HTTP endpoints with HTTPS and directory connections with LDAPS/StartTLS, verifying certificates and hostnames.
- Store bind credentials in a secret manager; never hardcode them in source code, images, or logs.
- If the API uses cookies/sessions, apply CSRF protection on state-changing requests; do not disable CSRF out of habit.
- If using bearer tokens / stateless APIs, clearly configure CORS, CSRF, token scopes, and expiration.
- Use rate limiting, audit events, and strict controls on dangerous actions, especially Delete.
- Minimize returned attributes; avoid logging raw `Attributes`, passwords, or unnecessary personal data.
- Never take arbitrary DNs, search bases, `objectClass` values, or writable attribute names from requests.

## 14. Consistency, Retries, and Concurrent Operations

LDAP is not a relational database with multi-table transactions. When designing a REST API, consider:

**Concurrent creation:** two `POST` calls for the same DN race; one succeeds while the other may receive `entryAlreadyExists (68)`. Rely on the directory to enforce DN uniqueness rather than check-before-insert alone.

**Concurrent updates:** two clients reading and issuing `PUT` against the same entry can overwrite each other's fields depending on execution order. Modifying multiple attributes in one `modifyAttributes` request is atomic at the entry level, but does **not** automatically provide optimistic locking across competing requests.

**If-Match and ETag:** only support them when the application has a reliable version token and an **atomic server-side matching mechanism in LDAP**. Doing a `lookup` and comparing `modifyTimestamp` before Modify still leaves a race window. LDAP Assertion Control (RFC 4528), when supported by the directory and client, is one way to evaluate server-side preconditions; never advertise an "overwrite-safe" ETag without genuine atomic preconditions.

**Retries on lost responses:** clients cannot tell whether an Add/Modify/Delete completed if the connection drops after the server processed it. Never retry write commands blindly, especially when side effects like auditing/provisioning exist. For POST, consider idempotency keys / outcome lookups and clear conflict policies.

**PUT:** sending the same representation multiple times generally yields the same intended state for the endpoint's managed attributes (idempotent in HTTP semantics), though it does not prevent concurrent updates from another actor.

**DELETE:** deleting once and deleting a second time both leave the entry absent, though the API may return `204` first and `404` afterward depending on the chosen contract. Idempotency refers to the **intended state effect**, not requiring identical HTTP status codes on every call.

**Multiple entries:** updating a user and adjusting `member` values across several groups do not form a single standard LDAP transaction. For workflows like renaming/moving/deleting a user and updating memberships, design a saga/compensation flow or rely on directory-native referential integrity mechanisms.

## 15. Testing from Controller to Directory

Testing is divided into layers:

| Test Type | Target | Connects to LDAP? |
|---|---|---|
| Service unit test | Verify DN construction, error mapping, operation selection | Optional; mock `LdapTemplate` |
| Controller test | JSON validation, routing, statuses, security | Usually mocks service |
| Integration test | Real Add/Lookup/Modify/Delete and schema/ACL behavior | Yes, using a dedicated test directory |
| Security test | Read/write permissions, CSRF/tokens, business authorization | May combine HTTP and dedicated LDAP tests |
| Pre-prod smoke test | Connectivity, TLS, bind, search base, safe permissions | Yes, prefer read-only probes |

### Recommended CRUD Test Matrix

| Test Case | Action | Expected Outcome |
|---|---|---|
| Successful GET | Read existing UID | `200` and expected DTO |
| Missing GET | Non-existent UID | `404` |
| Valid POST | Create entry with `cn`, `sn`, `uid` | `201`; readback shows expected DN |
| Duplicate DN POST | Create the same UID twice | `409` on second attempt |
| POST missing required field | Omit `sn` | `400` at API or cleanly mapped schema error |
| Valid PUT | Update `cn` and `mail` | `204`; readback updated; UID unchanged |
| PUT removing mail | Send `mail=null` | `mail` removed; other fields preserved |
| PUT missing UID | Replace data at absent DN | `404` |
| Valid DELETE | Delete leaf entry | `204`; subsequent lookup returns `404` |
| DELETE non-leaf entry | Delete entry with children | Server rejects; no implicit cascade delete |
| Insufficient API permissions | Client lacks write role | `403`; LDAP is not called |
| Service account lacks ACL | Valid API role, denied by LDAP | Appropriate backend error; not confused with client role |
| Special characters | Invalid UID/email input | Handled safely by validation or DN builder |
| Concurrent create race | Two simultaneous POSTs for same UID | Only one DN is created |
| Directory unavailable | Stop test LDAP | Controlled 5xx/503 error, no bind secret leaked |

### Service-Level Integration Test Example

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringBootTest
@ActiveProfiles("test")
class PersonDirectoryServiceIntegrationTest {

    @Autowired
    private PersonDirectoryService service;

    @Test
    void createsReadsUpdatesAndDeletesEntry() {
        String uid = "integration-test-user";

        service.create(new CreatePersonRequest(
                uid, "Test User", "User", null));
        try {
            PersonResponse created = service.get(uid);
            assertEquals("Test User", created.cn());

            service.replace(uid, new ReplacePersonRequest(
                    "Updated User", "User", "test@example.org"));

            PersonResponse updated = service.get(uid);
            assertEquals("Updated User", updated.cn());
            assertEquals("test@example.org", updated.mail());
        } finally {
            service.delete(uid);
        }

        assertThrows(
                PersonNotFoundException.class,
                () -> service.get(uid));
    }
}
~~~

**Preconditions:** the `test` profile connects to an isolated test LDAP server, `ou=people` exists, the service account has Add/Modify/Delete rights, and the `inetOrgPerson` schema is configured. If a fixture remains from a prior run or creation fails early, the `finally` block above could mask the original error when attempting to delete a non-existent DN; real test suites should use **unique fixtures / idempotent cleanup**, such as checking state or ignoring NotFound specifically in teardown.

This test verifies LDAP integration, not controller or security behavior. Use `MockMvc` and `spring-security-test` to verify `@Valid`, status codes, roles, and CSRF per your HTTP configuration.

**Never run write/delete integration tests against a production directory.** Isolate `@ActiveProfiles("test")`, endpoints, and test credentials; ideally spin up an ephemeral directory seeded with schema and fixtures from scratch.

## 16. Common API Design Pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Letting clients pass full DNs | Can read/write outside permitted OUs | Accept identifiers only; build DNs server-side |
| Enforcing permissions only in UI | Clients bypass UI by calling API directly | Enforce Spring Security per endpoint/method |
| Over-privileged service account | One app bug can alter the entire directory | Scope ACLs per OU and required operations |
| Treating every `null` in PUT as delete | Wipes unloaded or omitted attributes | Define clear PUT/PATCH contracts |
| Ignoring schema rules | Unpredictable Add/Modify failures at runtime | Verify `objectClass`, MUST/MAY, naming rules |
| Calling `repository.save` on partially loaded entities | Risk of overwriting or losing attributes | Use targeted Modify; verify framework semantics |
| Concatenating DN/filter strings | Malformed DNs or injection | Use `LdapNameBuilder`, `LdapQueryBuilder` |
| Using one Delete endpoint to wipe an entire subtree | Unintended blast radius | Never cascade by default; handle non-leaf errors |
| Catching all exceptions and returning 404 | Masks network/TLS/ACL failures | Classify errors by source; return 5xx on backend failures |
| Blindly retrying POST after timeout | Duplicate side effects | Idempotency policy and outcome verification |
| Returning raw LDAP entries | Leaks directory internals and JNDI coupling | Minimal DTOs and projections |
| Assuming `uid` is globally unique | Picks wrong identity in another tenant | Scope search base/OU and enforce uniqueness policy |
| Adding ETag without atomic preconditions | Lost updates still happen | Use Assertion Control or proven synchronization |

## 17. Practice Exercises

**Scenario:** an internal admin system uses Spring Data LDAP with employee data under `ou=people,dc=example,dc=org`. Build a REST API to read, create, update name/email, and delete an entry by UID, using two roles `PEOPLE_READ` and `PEOPLE_WRITE`.

Tasks:

1. Stand up a test LDAP directory with base DN, `ou=people`, `inetOrgPerson` schema, and a scoped service account ACL.
2. Create `CreatePersonRequest`, `ReplacePersonRequest`, and `PersonResponse`; specify required/optional fields precisely.
3. Implement `PersonDns.byUid(...)` using `LdapNameBuilder`; test a normal UID and a UID containing commas/parentheses (rejected by policy or escaped by design).
4. Write a service reading entries via `ldapTemplate.lookup(...)` and a mapper returning only permitted attributes.
5. Implement `bind(...)` to create `inetOrgPerson`; verify the DN and MUST attributes.
6. Implement `modifyAttributes(...)` to update `cn`, `sn`, and `mail` without changing UID/`objectClass`.
7. Implement `unbind(...)` to delete leaf entries and handle missing entries.
8. Create a REST controller with GET/POST/PUT/DELETE returning appropriate `200/201/204/400/404/409` codes.
9. Apply Spring Security: an account with only `PEOPLE_READ` cannot invoke POST/PUT/DELETE.
10. Test duplicate UID, missing `sn`, invalid email, out-of-bounds UID, ACL errors, and LDAP server unavailability.
11. Design an additional `PATCH /api/people/{uid}` distinguishing absent/null/value; explain why a single `String mail` DTO field is insufficient.
12. Explain how to handle two concurrent PUT requests and why server-side conditional checks are needed to avoid lost updates.

**Completion criteria:** the API preserves OU boundaries, leaks no sensitive DNs/credentials, returns meaningful HTTP status codes, handles LDAP schema/ACLs properly, avoids accidental attribute deletion, and includes integration tests against an independent directory.

## 18. Summary and References

Designing CRUD APIs with Spring Data LDAP requires more than calling `save` or `delete`. **HTTP resources, DNs, schemas, ACLs, and LDAP operation types are distinct concepts that must work together consistently.**

A maintainable architecture has the controller accept/validate DTOs; the service resolve DNs and enforce business policies; repositories/`LdapTemplate` execute LDAP operations; the directory enforce schemas and permissions; and `@RestControllerAdvice` map errors intentionally to HTTP. Use `bind` for Add, `lookup`/`search` for Read, `modifyAttributes` for Update, and `unbind` for Delete. Changing a UID/RDN or moving entries is a separate ModifyDN/rename problem.

References:

- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM entities, repositories, and queries.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `ContextSource`, DNs, bind/modify/unbind operations.
- [Spring Framework — Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html): controllers, request mapping, validation, and HTTP responses.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` and exception handling.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): HTTP-layer access control.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Add, Search, Modify, Delete, ModifyDN, and result codes.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DNs, DIT, objectClass, and attributes.
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): atomic preconditions for LDAP operations when supported by the server.
