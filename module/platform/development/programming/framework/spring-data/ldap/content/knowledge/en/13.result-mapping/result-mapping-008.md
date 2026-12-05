# Separating the Directory Data Model from the API Model

## Lesson Objectives

In **SPRING_DATA_LDAP**, a Java application reads and writes LDAP data through **Spring Data LDAP repositories** or **LdapTemplate**. LDAP stores entries by **DN**, **objectClass**, schema, and potentially multi-valued attributes. Meanwhile, an HTTP API needs a stable, intuitive contract that exposes only the fields clients are permitted to use.

Returning an ODM object such as **PersonEntry** directly from a controller couples the API to directory internals: DNs may leak, LDAP attribute names bleed into JSON, schema changes break responses, and internal fields can be exposed. This lesson guides you through separating three layers:

1. **LDAP persistence model** — the entry mapping model serving Spring LDAP ODM/repositories.
2. **Application/domain model** — the business model used by services, independent of LDAP attribute names or JSON.
3. **API request/response DTOs** — the HTTP data contract, governed by use case and access permissions.

After this lesson, you will be able to:

- Explain why **DN, objectClass, and LDAP attributes** should not automatically become API fields.
- Map data along **LDAP entry -> domain model -> response DTO** and **request DTO -> command/domain -> LDAP modification**.
- Use **@Entry, @Id, @Attribute** for ODM, repositories for common queries, and **LdapTemplate** for projections and multi-valued attributes.
- Handle missing attributes, multi-valued attributes, operational values, and data outside the schema.
- Design **PUT/PATCH** with clear semantics so omitted fields never accidentally delete LDAP data.
- Prevent the API from saving raw LDAP objects or letting clients control DNs, objectClasses, base DNs, and raw filters.
- Test mapping, validation, authorization, LDAP errors, and schema changes independently of controllers.

## 1. Why not return an LDAP entity directly over REST?

Suppose An's LDAP entry is:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
telephoneNumber: +84-28-5550-0101
~~~

An ODM class can represent this entry:

~~~java
@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson",
                     "inetOrgPerson"}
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
    @Attribute(name = "mail")
    private String email;
}
~~~

If a controller returns this object directly:

~~~java
@GetMapping("/{uid}")
public PersonEntry get(@PathVariable String uid) {
    return repository.findByUid(uid).get(0);
}
~~~

This is an example **not to use**. Aside from returning the persistence object directly, calling get(0) silently picks one entry if usernames collide in the search scope. The HTTP contract becomes coupled to storage details; depending on the serializer and class structure, clients may see internal fields such as dn, commonName, surname, or new fields added to ODM later. Changing annotations, Name types, mappings, or schema can alter JSON unexpectedly.

Key risks:

| Risk | Consequence |
| --- | --- |
| **DN exposure** | Leaks naming context, OUs, internal usernames, or organizational structure |
| **Internal LDAP attribute exposure** | Clients receive information outside the API contract, potentially including sensitive state or data |
| **Schema coupling** | Changing objectClass/attributes forces changes on JSON and clients |
| **Over-posting** | Clients send dn, objectClass, member, userPassword, or out-of-scope fields |
| **Cardinality mismatch** | Multi-valued LDAP attributes get coerced into a single string or lose values |
| **Semantic mismatch** | cn, uid, and mail get treated as API IDs despite having different lifecycles and rules |
| **Hard to version APIs** | Directory changes break existing clients |

**Principle:** repositories/ODM handle persistence; services/domain handle business logic; DTOs handle HTTP communication. Each layer converts cleanly into the next.

## 2. Three-layer mapping architecture

HTTP examples use Spring Boot 3 and Bean Validation. Typical dependencies:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

~~~mermaid
flowchart LR
    LDAP["LDAP server<br/>DN, objectClass, attributes"] --> ODM["LDAP ODM entity<br/>PersonEntry"]
    ODM --> DOMAIN["Application model<br/>DirectoryUser"]
    DOMAIN --> DTO["API response DTO<br/>UserResponse"]
    DTO --> JSON["JSON / HTTP"]
    JSON --> REQUEST["Request DTO<br/>UpdateContactRequest"]
    REQUEST --> COMMAND["Application command<br/>UpdateContact"]
    COMMAND --> SERVICE["Application service"]
    SERVICE --> ODM
    SERVICE --> TEMPLATE["LdapTemplate<br/>targeted LDAP modifications"]
    TEMPLATE --> LDAP
~~~

| Layer | Example | Responsibility | What to avoid |
| --- | --- | --- | --- |
| **LDAP persistence model** | PersonEntry | Map DN, objectClass, directory attributes | Serving as a response DTO or holding HTTP logic |
| **Domain/application model** | DirectoryUser | Represent users per application business logic | Depending on ODM or JSON annotations |
| **API DTO** | UserResponse, UpdateContactRequest | Define fields read/written over HTTP | Accepting raw DNs, objectClasses, or arbitrary LDAP filters |
| **Mapper/assembler** | DirectoryUserMapper, UserApiMapper | Convert between models | Making network calls or embedding complex business authorization |

Not every application needs three separate classes for every endpoint. Still, **the boundary between storage schema and API contract must be deliberate**. A small endpoint may use a concise mapper; a system with many use cases should separate packages and classes cleanly.

## 3. Defining the API contract before mapping LDAP

Example API exposing a basic profile:

~~~json
{
  "username": "an",
  "displayName": "An Tran",
  "email": "an@example.org",
  "phoneNumber": "+84-28-5550-0101"
}
~~~

The response does not need to expose:

- Full DN uid=an,ou=people,dc=example,dc=org.
- objectClass, naming context, bind DN, or connection details.
- Internal attributes such as userPassword, entryUUID, modifyTimestamp, entryCSN.
- Any LDAP attributes readable by the service account that the caller is not authorized to see.

Define every API field explicitly:

| API field | Data source in lab | Rule |
| --- | --- | --- |
| username | LDAP uid | Identifier string per application policy |
| displayName | LDAP cn | Display name, not used as a key |
| email | LDAP mail | This example applies a single primary email convention |
| phoneNumber | LDAP telephoneNumber | May be absent |

In real directories, mail and telephoneNumber may contain multiple values depending on schema/server. If business logic permits multiple emails/phone numbers, the API must model List<String> and mapping must preserve all values; **do not pick the first element and discard the rest**.

### 3.1. Do not let the API dictate the DN

An API like:

~~~http
PUT /api/directory/entries/uid=an,ou=people,dc=example,dc=org
~~~

embeds LDAP structure into the URL. This leaks directory structure and creates a risk of callers targeting entries outside their permitted scope if authorization checks fall short.

Prefer routes keyed by a controlled business identifier:

~~~http
GET /api/users/an
PUT /api/users/an/contact
~~~

The service resolves the username to an entry/DN within **the allowed search base and tenant/OU**. If the username is not unique, handle ambiguity per policy rather than picking an entry at random.

If the system needs an ID stable across renames, use an **application ID** or a server-managed ID with verified semantics instead of assuming DNs are immutable.

## 4. LDAP ODM entity: the persistence model

Example directory using inetOrgPerson, where the application enforces **one primary email and one primary phone number**:

~~~java
package org.example.directory.persistence;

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
    @Attribute(name = "sn")
    private String surname;
    @Attribute(name = "mail")
    private String email;
    @Attribute(name = "telephoneNumber")
    private String phoneNumber;

    public PersonEntry() {}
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
    public String getPhoneNumber() { return phoneNumber; }
    public void setPhoneNumber(String phoneNumber) {
        this.phoneNumber = phoneNumber;
    }
}
~~~

Annotations:

- **@Entry** specifies objectClasses and base of the entry for ODM.
- **@Id Name dn** stores the DN, the entry's directory identity.
- **@Attribute(name = ...)** maps a Java property to an LDAP attribute name.

**PersonEntry is not an API DTO.** It can change whenever the directory schema changes, and it may contain fields HTTP callers are not allowed to see.

This example assumes application policy enforces at most one mail and telephoneNumber value. If the real directory permits multiple values, do not map the attribute to a single String and hope for the right value; use a collection or an LdapTemplate projection as in Section 11.

### 4.1. Repositories operate only on the persistence model

~~~java
package org.example.directory.persistence;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
~~~

findByUid searches by the mapped LDAP uid attribute rather than building a DN via string concatenation. Returning List makes handling zero or multiple matches explicit if the directory does not enforce uniqueness within scope.

If the application uses multiple repository modules (JPA, MongoDB, LDAP), keep packages and metadata well-organized so Spring Data resolves repositories properly. Never use a JPA ID type like Long for LdapRepository<PersonEntry>.

## 5. Domain model: directory-independent business representation

The domain model needs no knowledge of @Entry, @Id, @Attribute, DirContextOperations, or OU names:

~~~java
package org.example.directory.domain;

public record DirectoryUser(
        String username,
        String displayName,
        String email,
        String phoneNumber) {
}
~~~

This is a focused business model for a user profile use case. If the application involves multiple identity types, tenants, account statuses, or roles, add corresponding domain values—but only when they carry clear semantics.

Do not add dn to the domain model merely because ODM has @Id. If an internal operation genuinely needs the DN to invoke LDAP, retain the DN inside a persistence adapter/result or keep the entity within the service boundary; do not turn the DN into a public domain/API ID.

## 6. Mapping from LDAP entity to domain model

Create an explicit mapper:

~~~java
package org.example.directory.mapping;

import org.example.directory.domain.DirectoryUser;
import org.example.directory.persistence.PersonEntry;
import org.springframework.stereotype.Component;

@Component
public class DirectoryUserMapper {
    public DirectoryUser toDomain(PersonEntry entry) {
        return new DirectoryUser(
                entry.getUid(),
                entry.getCommonName(),
                entry.getEmail(),
                entry.getPhoneNumber());
    }
}
~~~

This mapper only transforms data. It should not:

- Search additional LDAP entries in a loop.
- Check the caller's authorization.
- Call external HTTP services.
- Decide whether an account is locked without explicit business rules.
- Leak the DN or all LDAP attributes into the domain object by default.

### 6.1. Missing attributes and default values

An LDAP entry might omit mail or telephoneNumber, leaving ODM fields null. The mapper should follow the contract:

| Case | Suggested representation |
| --- | --- |
| Optional email absent | null or Optional in the domain layer per convention |
| Optional phone absent | null |
| Schema-required attribute missing | Data/schema error; never silently substitute an empty string |
| Multi-valued attribute | Collection/List, never pick one arbitrary value |
| Operational attribute not read | Distinguish from empty value if needed by business logic |

**Do not replace every null with an empty string in the mapper** just to make JSON look tidier. Empty strings and absent values carry different semantics. The API contract may omit the field, return null, or return an empty array, as long as it is consistent and documented.

## 7. Mapping from domain model to response DTO

The DTO defines the HTTP contract:

~~~java
package org.example.directory.api.dto;

public record UserResponse(
        String username,
        String displayName,
        String email,
        String phoneNumber) {
}
~~~

API mapper:

~~~java
package org.example.directory.api.mapping;

import org.example.directory.api.dto.UserResponse;
import org.example.directory.domain.DirectoryUser;
import org.springframework.stereotype.Component;

@Component
public class UserApiMapper {
    public UserResponse toResponse(DirectoryUser user) {
        return new UserResponse(
                user.username(),
                user.displayName(),
                user.email(),
                user.phoneNumber());
    }
}
~~~

Separating mappers lets the API evolve without changing the LDAP schema and vice versa. For example, API v2 can rename displayName to name or introduce a nested contact object without altering the cn attribute in the directory.

### 7.1. DTOs for different use cases

| DTO | Used for | Allowed fields |
| --- | --- | --- |
| UserResponse | Reading a profile | username, displayName, email, phoneNumber |
| UpdateContactRequest | Updating contact info | email, phoneNumber |
| UserSummaryResponse | List views | username, displayName |
| AdminUserResponse | Privileged admin use cases | Approved administrative fields |

AdminUserResponse should not simply be UserResponse plus every LDAP attribute. Field-level access must be defined by business requirements.

## 8. Service coordinating repository and mapper

The service resolves username, verifies uniqueness, and maps to the domain model:

~~~java
package org.example.directory.application;

import java.util.List;
import org.example.directory.domain.DirectoryUser;
import org.example.directory.mapping.DirectoryUserMapper;
import org.example.directory.persistence.PersonEntry;
import org.example.directory.persistence.PersonRepository;
import org.springframework.stereotype.Service;

@Service
public class DirectoryUserQueryService {
    private final PersonRepository repository;
    private final DirectoryUserMapper mapper;

    public DirectoryUserQueryService(
            PersonRepository repository,
            DirectoryUserMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    public DirectoryUser findByUsername(String username) {
        if (username == null
                || !username.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid username");
        }

        List<PersonEntry> matches = repository.findByUid(username);
        if (matches.isEmpty()) {
            throw new UserNotFoundException();
        }
        if (matches.size() != 1) {
            throw new AmbiguousDirectoryIdentityException();
        }
        return mapper.toDomain(matches.get(0));
    }
}
~~~

Domain exceptions:

~~~java
package org.example.directory.application;

public class UserNotFoundException extends RuntimeException {
    public UserNotFoundException() {
        super("User not found");
    }
}
~~~

~~~java
package org.example.directory.application;

public class AmbiguousDirectoryIdentityException
        extends RuntimeException {
    public AmbiguousDirectoryIdentityException() {
        super("User identity is not unique");
    }
}
~~~

**Never return PersonEntry from the query service to the controller.** Because the service returns DirectoryUser, the HTTP layer has no knowledge of LDAP base DNs, Name, or ODM annotations.

## 9. Controller accepts and returns only DTOs

~~~java
package org.example.directory.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Pattern;
import org.example.directory.api.dto.UserResponse;
import org.example.directory.api.mapping.UserApiMapper;
import org.example.directory.application.DirectoryUserQueryService;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/users")
@Validated
public class UserController {
    private final DirectoryUserQueryService queryService;
    private final UserApiMapper apiMapper;

    public UserController(
            DirectoryUserQueryService queryService,
            UserApiMapper apiMapper) {
        this.queryService = queryService;
        this.apiMapper = apiMapper;
    }

    @GetMapping("/{username}")
    public ResponseEntity<UserResponse> getUser(
            @PathVariable
            @Pattern(regexp = "[A-Za-z0-9._-]{1,64}")
            String username) {
        var user = queryService.findByUsername(username);
        return ResponseEntity.ok(apiMapper.toResponse(user));
    }
}
~~~

In Spring Boot 3, Bean Validation uses the **jakarta.validation** namespace. On older Spring Boot/Spring Framework versions, namespaces and dependencies may differ; align with your actual version.

Sample JSON response:

~~~json
{
  "username": "an",
  "displayName": "An Tran",
  "email": "an@example.org",
  "phoneNumber": "+84-28-5550-0101"
}
~~~

No dn, objectClass, member, userPassword, or LDAP configuration appears. Clients receive strictly the fields in the API contract.

### 9.1. Mapping errors to HTTP

LDAP exceptions should never be serialized raw to HTTP. Use an exception handler:

~~~java
package org.example.directory.api;

import org.example.directory.application.UserNotFoundException;
import org.example.directory.application.AmbiguousDirectoryIdentityException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(UserNotFoundException.class)
    ProblemDetail userNotFound(UserNotFoundException ex) {
        return ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "User not found");
    }

    @ExceptionHandler(AmbiguousDirectoryIdentityException.class)
    ProblemDetail ambiguousIdentity(
            AmbiguousDirectoryIdentityException ex) {
        return ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "Identity is not unique; directory data cleanup required");
    }
}
~~~

In production, also handle validation failures, access denied, service unavailable, and LDAP write errors keyed by operation, bind identity, and status. Never return raw diagnostic messages, bind DNs, internal server hostnames, or stack traces. For public login endpoints, consider generic error messages to avoid account enumeration.

## 10. Mapping on the write path: request DTOs are not LDAP entities

Clients may only update email and phone:

~~~java
package org.example.directory.api.dto;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateContactRequest(
        @NotBlank @Email @Size(max = 254) String email,
        @NotBlank @Size(max = 64) String phoneNumber) {
}
~~~

API:

~~~java
@PutMapping("/{username}/contact")
public ResponseEntity<Void> updateContact(
        @PathVariable String username,
        @Valid @RequestBody UpdateContactRequest request) {
    contactService.updateContact(
            username, request.email(), request.phoneNumber());
    return ResponseEntity.noContent().build();
}
~~~

**The request contains no DN, objectClass, or member.** Callers cannot submit those fields to move an entry or grant themselves group memberships.

### 10.1. Service writes only allowlisted attributes

~~~java
package org.example.directory.application;

import java.util.List;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.example.directory.persistence.PersonEntry;
import org.example.directory.persistence.PersonRepository;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryContactCommandService {
    private final PersonRepository repository;
    private final LdapTemplate ldapTemplate;

    public DirectoryContactCommandService(
            PersonRepository repository,
            LdapTemplate ldapTemplate) {
        this.repository = repository;
        this.ldapTemplate = ldapTemplate;
    }

    public void updateContact(
            String username, String email, String phoneNumber) {
        List<PersonEntry> matches = repository.findByUid(username);
        if (matches.isEmpty()) {
            throw new UserNotFoundException();
        }
        if (matches.size() != 1) {
            throw new AmbiguousDirectoryIdentityException();
        }

        Name dn = matches.get(0).getDn();
        ModificationItem[] changes = {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", email)),
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", phoneNumber))
        };

        ldapTemplate.modifyAttributes(dn, changes);
    }
}
~~~

This is an **allowlisted** write: only mail and telephoneNumber are modified. Never bind an entire PersonEntry from the request; doing so can wipe out attributes the client does not know about or is not allowed to change.

**Note:** this example treats email and phone as single primary values per application policy. If the directory permits multiple mail or telephoneNumber values, decide whether the endpoint replaces the full list or adds/removes individual values, then use ADD_ATTRIBUTE, REMOVE_ATTRIBUTE, or REPLACE_ATTRIBUTE accurately. Never use REPLACE inadvertently to wipe other values.

### 10.2. PUT and PATCH must have clear semantics

| Behavior | PUT contact in example | PATCH contact |
| --- | --- | --- |
| Sent fields | All required fields of the contact resource | Only fields to change |
| Omitted fields | Invalid per request contract | Existing value remains unchanged |
| Null fields | Rejected by validation | Must specify whether null means delete or ignore |
| Empty string fields | Rejected by NotBlank | May be rejected or have explicit semantics |
| LDAP operation | REPLACE allowlisted fields | Modify only requested fields |

Do not use a nullable DTO without distinguishing omitted fields from explicitly null fields if your API supports PATCH. Use JSON Merge Patch / JSON Patch or a request model that explicitly distinguishes field states (absent/present/null), and write tests for every case.

## 11. Multi-valued attributes: mapping must preserve cardinality

An LDAP attribute can have one or many values. Example:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
mail: an@example.org
mail: an.tran@example.net
telephoneNumber: +84-28-5550-0101
telephoneNumber: +84-90-555-0101
~~~

If the API wants to return all values:

~~~java
package org.example.directory.api.dto;

import java.util.List;

public record UserContactResponse(
        String username,
        List<String> emails,
        List<String> phoneNumbers) {
}
~~~

Use **LdapTemplate.search** with a mapper reading all values:

~~~java
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.DirContextOperations;

public UserContactResponse mapContact(DirContextOperations entry) {
    String[] emails = entry.getStringAttributes("mail");
    String[] phones = entry.getStringAttributes("telephoneNumber");

    return new UserContactResponse(
            entry.getStringAttribute("uid"),
            emails == null ? List.of()
                    : List.copyOf(Arrays.asList(emails)),
            phones == null ? List.of()
                    : List.copyOf(Arrays.asList(phones)));
}
~~~

**Never use getStringAttribute("mail") if the contract requires all emails**: the single-value getter reads only one value. Use **getStringAttributes** to obtain an array and convert it to a List.

If the schema/server does not guarantee value order, the API must not claim the order is meaningful. If a primary email is needed, establish an explicit rule (such as a separate attribute/marker or application policy) rather than treating the first element as primary.

### 11.1. Searching and mapping directly with ContextMapper

When the ODM repository only maps core fields, LdapTemplate can build use-case-specific projections:

~~~java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<UserContactResponse> findContacts(
        LdapTemplate ldapTemplate, String uid) {
    return ldapTemplate.search(
            query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "mail", "telephoneNumber")
                .countLimit(100)
                .timeLimit(2000)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            (ContextMapper<UserContactResponse>) raw ->
                mapContact((DirContextOperations) raw));
}
~~~

**attributes(...)** restricts returned data. It shrinks payload size and ensures code depends only on needed attributes. However, limiting projections does not replace ACLs; the bind account must still have appropriate read permissions.

## 12. Not every LDAP attribute belongs in the domain or API

| Data category | Examples | Handling |
| --- | --- | --- |
| Business attributes | uid, cn, sn, mail | Select and map per use case |
| Multi-valued attributes | member, mail, telephoneNumber | Preserve cardinality and semantics |
| DN | @Id Name | Keep in persistence adapter; expose only if contract genuinely requires |
| Object classes | objectClass | Use for mapping/schema; do not auto-expose in API |
| Operational attributes | createTimestamp, modifyTimestamp, entryUUID | Use only when needed by business logic with clear policy |
| Secrets | userPassword, unicodePwd, credentials | Never return in DTOs; never log |
| Binary | jpegPhoto, certificate | Map to dedicated resource/metadata; do not serialize arbitrarily |
| Attributes unreadable due to ACL | Hidden values | Distinguish absent, unauthorized to read, and unreturned |
| Custom vendor attributes | AD/LDAP server-specific fields | Isolate in dedicated adapters; do not leak into shared APIs |

An API response **should not be a raw dump of an LDAP entry**. Select only attributes required by the use case while accounting for ACLs and caller privileges. A service account can often read more than an end user is allowed to view.

### 12.1. Missing values and read permissions

When a mapper sees null or misses an attribute, several causes are possible:

- The entry genuinely lacks the attribute.
- The attribute exists, yet the service account lacks read permission.
- The search projection did not request that attribute.
- The server returned incomplete data due to referrals, size/time limits, or errors.

Not every LDAP provider API lets you distinguish all of these cases portably. If business logic must know the reason, design dedicated permission checks and test against the target server; never turn "attribute not visible" into "user has no data".

## 13. Mapping group memberships to the API

An LDAP group may store:

~~~ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

Do not return raw DNs directly:

~~~json
{
  "member": [
    "uid=an,ou=people,dc=example,dc=org",
    "uid=binh,ou=people,dc=example,dc=org"
  ]
}
~~~

Instead, the API can return:

~~~json
{
  "groupName": "backend",
  "members": [
    {"username": "an", "displayName": "An Tran"},
    {"username": "binh", "displayName": "Binh Le"}
  ]
}
~~~

To achieve that, the application service must resolve DNs into user models per policy. For large groups, avoid **N+1 LDAP searches**: use batch lookups or bounded searches, paging, TTL caching, and ACL checks. Also account for stale member DNs, referrals, and members in other naming contexts.

**Do not treat memberOf as the sole source of authorization** when the directory uses nested groups, primary groups, or vendor-specific semantics. The API should model the exact relationship required by business logic.

## 14. Mapping and security

Separating DTOs alone does not automatically secure the application. You must also enforce:

- **Write field allowlist:** modify only attributes permitted by the use case.
- **User/resource authorization:** the service checks whether the caller is authorized to read email/phone or edit the target user's contact details.
- **Do not trust client-supplied DNs:** resolve DNs via server-side lookups and controlled search bases.
- **Filter safety:** use LdapQueryBuilder/Filter APIs; never concatenate raw input into LDAP filters.
- **DN safety:** use LdapNameBuilder/Rdn; DN escaping and filter escaping follow different syntax rules.
- **TLS:** LDAPS or StartTLS with CA/hostname verification; never disable trust validation.
- **Secrets:** never log bind passwords, user passwords, tokens, or full LDAP exceptions.
- **Error mapping:** never expose diagnostic messages, stack traces, or server topology to HTTP clients.
- **PII:** minimize fields, mask logs, and enforce retention policies for profile data.
- **Mass assignment:** never deserialize requests into PersonEntry and call save; clients may only submit request DTO fields.

Dangerous example:

~~~java
// Do not do this: callers can submit dn/objectClass/member
// if the entity is used directly as the request body.
@PutMapping("/{uid}")
public void update(@RequestBody PersonEntry entry) {
    repository.save(entry);
}
~~~

Instead, accept **UpdateContactRequest** and execute an allowlisted command as shown in Section 10.

## 15. Testing mapping boundaries

Test each boundary separately:

1. **Mapper unit tests:** LDAP fields map cleanly to domain and DTO; null, empty, and multi-valued fields follow the contract.
2. **Application service tests:** 0/1/multiple matches; authorization; no LDAP modify invoked when validation fails.
3. **Controller tests:** JSON contains only public fields; no DN/objectClass/extra attributes leak; status codes match contract.
4. **LDAP integration tests:** ODM mapping matches schema, searches request exact attributes, modifies target the right DN, and non-allowlisted attributes remain intact.

### 15.1. Unit testing the mapper

~~~java
package org.example.directory.mapping;

import org.example.directory.persistence.PersonEntry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class DirectoryUserMapperTest {
    private final DirectoryUserMapper mapper =
            new DirectoryUserMapper();

    @Test
    void mapsDirectoryFieldsToDomain() {
        PersonEntry entry = new PersonEntry();
        entry.setUid("an");
        entry.setCommonName("An Tran");
        entry.setSurname("Tran");
        entry.setEmail("an@example.org");
        entry.setPhoneNumber("+84-28-5550-0101");

        var user = mapper.toDomain(entry);

        assertEquals("an", user.username());
        assertEquals("An Tran", user.displayName());
        assertEquals("an@example.org", user.email());
        assertEquals("+84-28-5550-0101", user.phoneNumber());
    }

    @Test
    void preservesMissingOptionalContactValues() {
        PersonEntry entry = new PersonEntry();
        entry.setUid("binh");
        entry.setCommonName("Binh Le");

        var user = mapper.toDomain(entry);

        assertNull(user.email());
        assertNull(user.phoneNumber());
    }
}
~~~

### 15.2. Controller test confirming DN is not exposed

~~~java
package org.example.directory.api;

import org.example.directory.api.mapping.UserApiMapper;
import org.example.directory.application.DirectoryUserQueryService;
import org.example.directory.domain.DirectoryUser;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(UserController.class)
@Import(UserApiMapper.class)
class UserControllerTest {
    @Autowired MockMvc mvc;
    @MockBean DirectoryUserQueryService queryService;

    @Test
    void responseContainsOnlyPublicContractFields() throws Exception {
        when(queryService.findByUsername("an"))
                .thenReturn(new DirectoryUser(
                        "an", "An Tran", "an@example.org", null));

        mvc.perform(get("/api/users/an"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("an"))
                .andExpect(jsonPath("$.displayName").value("An Tran"))
                .andExpect(jsonPath("$.email").value("an@example.org"))
                .andExpect(jsonPath("$.dn").doesNotExist())
                .andExpect(jsonPath("$.objectClass").doesNotExist())
                .andExpect(jsonPath("$.userPassword").doesNotExist());
    }
}
~~~

This snippet illustrates testing with Spring Boot 3; **@MockBean** can be replaced by the corresponding bean-mocking annotation in your Spring Boot version. If security filters are enabled, the test configuration must supply proper authentication/authorization rather than disabling security checks in production.

### 15.3. Integration testing with LDAP

Test data:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
telephoneNumber: +84-28-5550-0101
~~~

Tests should verify:

- Repository finds the exact entry by uid.
- ODM maps @Id Name, cn, sn, and declared fields accurately.
- API returns the expected DTO without exposing the DN.
- Contact update modifies only mail and telephoneNumber.
- LDAP attributes outside the allowlist remain untouched.
- When email is absent or multi-valued, the mapper/API follows the defined policy.
- A service account lacking permissions produces the proper mapped error without leaking diagnostics.

### 15.4. Test matrix

| Case | Input/data | Expected outcome to verify |
| --- | --- | --- |
| User exists | Single entry uid=an | DTO has expected public fields |
| Not found | No matching entry | 404 per contract |
| Duplicate username | Two entries in search base | 409/ambiguous; do not pick the first entry |
| Missing optional attribute | No mail/phone | null/omitted per API contract |
| Multi-valued attribute | Two emails or two phones | No values dropped if API supports a list |
| DN changed | Move user to another OU | API never leaks old DN |
| Disallowed field | Request adds objectClass/dn | Rejected or ignored per contract; never written to LDAP |
| Invalid email format | Request validation fails | 400; no LDAP Modify sent |
| PATCH omits field | Only email sent | Phone remains intact |
| PATCH sends null | Null field per contract | Explicit delete/no-op handling |
| LDAP ACL denies | Service account lacks permission | Proper error mapping without server details |
| TLS error | Invalid certificate | Connection rejected |
| Multi-value replace | Multiple emails present | Other values not unintentionally deleted |
| Group response | Member DNs across entries | DTO returns user summaries, not raw DNs |
| Operational attribute | modifyTimestamp/entryUUID | Exposed only when explicitly approved |

## 16. Common bugs and fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| dn appears in JSON | Returned ODM entity directly | Use response DTO and API mapper |
| Client sends objectClass and entity gets saved | Mass assignment | Separate request DTO and allowlisted modifications |
| Email drops a value | ODM/API uses single field for multi-valued attribute | Use collection and getStringAttributes |
| Missing field written as empty string | Mapper defaults null to "" | Define explicit null/absent/empty semantics |
| PUT wipes unsent attributes | Rebound entire entry from request | Call modifyAttributes only on allowlisted fields |
| DN leaks in URL/logs | Routing by DN or logging persistence objects | Use business identifiers and selective logging |
| Repository finder returns multiple users | No uniqueness in scope | Handle ambiguity and tighten base/policy |
| API breaks when LDAP schema changes | DTO coupled directly to persistence model | Separate domain and API contracts |
| Attribute cannot be read | ACL denial or attribute absent | Distinguish permission denial from missing data |
| Controller returns raw LDAP exception | Missing error boundary | Map exceptions safely to ProblemDetail |

## 17. Summary and self-practice exercises

**Separating the directory data model from the API model** prevents LDAP schemas from dictating your HTTP contracts. **PersonEntry** maps DN/objectClass/attributes; **DirectoryUser** models business data; **UserResponse** and **UpdateContactRequest** govern exposed and accepted payloads.

On reads, repositories/`LdapTemplate` fetch entries, a mapper translates them into the domain model, and an API mapper produces the response DTO. On writes, the request DTO undergoes validation and authorization, converts into a command, and the service updates only allowlisted LDAP attributes. This keeps DNs and directory details inside the adapter, preserves multi-valued attributes, and prevents over-posting.

**Exercises:**

1. Create PersonEntry, DirectoryUser, and UserResponse; explain why the three classes should not be used interchangeably.
2. Write a mapper from the LDAP entity to the domain model and handle missing mail values.
3. Change mail from single-valued to multi-valued. Update the domain and API DTOs so no data is lost.
4. Write a controller returning UserResponse; verify JSON omits dn, objectClass, and userPassword.
5. Write a request DTO allowing only email/phone updates and a service using modifyAttributes with an allowlist.
6. Compare PUT and PATCH semantics when fields are omitted or sent as null.
7. When a username appears twice in the directory, what should the service return? Why not take the first element?
8. Design a group membership response returning username/displayName instead of DNs while avoiding N+1 searches.
9. Distinguish an attribute missing due to absent data from one unreadable due to ACLs.
10. Explain how to evolve to API v2 without changing the LDAP schema, and how to evolve the LDAP schema without breaking v1 clients.

### References

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — ODM, LdapTemplate, ContextMapper, and LDAP attributes.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — LdapRepository, entry mapping, and query methods.
- [Spring Framework Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html) — controllers, request/response handling, and validation integration.
- [Spring Boot Validation](https://docs.spring.io/spring-boot/reference/io/validation.html) — Bean Validation in Spring Boot applications.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — entries, objectClasses, attribute syntax, and naming.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511) — Search, Modify, and attribute values.
