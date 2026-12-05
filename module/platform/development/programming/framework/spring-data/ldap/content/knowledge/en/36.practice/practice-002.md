# User Management with ODM and LDAP Repository

## 1. Objectives and Practice Scenario

In **Spring Data LDAP**, a Java application can manage entries in an LDAP directory service through repository interfaces and **Object-Directory Mapping (ODM)**. Developers do not need to write low-level JNDI operations to read and write attributes, yet they still must understand **DNs**, `objectClass`, schemas, queries, CRUD, security, and directory limitations.

This lab builds an internal API to create, look up, update email, and delete users using **Spring Boot + Spring Data LDAP + LDAP Repository**. Data is stored under the `ou=people` branch of a **dedicated test directory**.

Upon completion, you will be able to:

1. Prepare an LDAP server with a base DN and a user branch.
2. Enable repositories and configure `ContextSource`/`LdapTemplate` via Spring Boot configuration.
3. Map an `inetOrgPerson` entry to a Java entity using `@Entry`, `@Id`, `@DnAttribute`, and `@Attribute`.
4. Write repository methods `findByUid` and `findBySurname`, and use `save`/`delete`.
5. Build a REST API with input validation and distinct handling for not found, conflict, and service unavailable errors.
6. Test CRUD operations against a real directory, verifying DNs, LDAP attributes, and filter safety.

### Target LDAP Tree

```text
dc=example,dc=org                      <- base DN in Spring configuration
└── ou=people                           <- users branch
    ├── uid=linh
    └── uid=an

Linh's full DN:
uid=linh,ou=people,dc=example,dc=org
```

Illustrative entry:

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

`uid=linh` is the entry's RDN (*Relative Distinguished Name*); `ou=people` is the branch DN. `cn` and `sn` are mandatory attributes of `person`. `objectClass` values must be valid for the schema used by the directory server; you cannot arbitrarily add a Java attribute and expect the server to accept it.

## 2. Architecture and Sample Project

```text
HTTP client
    |
    v
DirectoryPersonController     -- request, validation, HTTP status
    |
    v
DirectoryPersonService        -- create/read/update/delete business logic
    |
    v
DirectoryPersonRepository     -- LdapRepository<DirectoryPerson>
    |
    v
Spring Data LDAP ODM          -- @Entry / @Id / @Attribute
    |
    v
LdapTemplate -> ContextSource -> LDAP/LDAPS directory
```

Stack choices for this lab: **Java 17**, **Maven**, **Spring Boot 3.5.0**, and a test OpenLDAP instance. Code examples reside in package `com.example.directory`:

```text
ldap-users-lab/
├── pom.xml
├── src/main/resources/application.yml
├── src/main/java/com/example/directory/
│   ├── DirectoryApplication.java
│   ├── config/DirectoryRepositoryConfig.java
│   ├── domain/DirectoryPerson.java
│   ├── repository/DirectoryPersonRepository.java
│   ├── service/DirectoryPersonService.java
│   └── api/
│       ├── CreatePersonRequest.java
│       ├── ChangeMailRequest.java
│       ├── PersonResponse.java
│       ├── DirectoryPersonController.java
│       └── DirectoryExceptionHandler.java
└── src/test/java/com/example/directory/
    └── DirectoryPersonIntegrationTest.java
```

This is a **project structure for you to create yourself**. This document only describes the lab and does not create Java files or other resources in the lesson module.

## 3. Preparing the Test LDAP Server

Use an OpenLDAP instance dedicated to the lab; if Docker is available, you can start a sample container as follows (PowerShell):

```powershell
docker run -d --name ldap-practice -p 127.0.0.1:1389:389 -e LDAP_ORGANISATION="Example Org" -e LDAP_DOMAIN="example.org" -e LDAP_ADMIN_PASSWORD="lab-only-secret" osixia/openldap:1.5.0
```

The sample container configures base `dc=example,dc=org` and admin bind DN `cn=admin,dc=example,dc=org`. This is **unencrypted LDAP on localhost** for learning only. In production, use **LDAPS or StartTLS**, verify certificates, manage secrets securely, and use a least-privilege account.

Create `people.ldif`:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
```

Once the server is up, load the OU:

```powershell
docker cp people.ldif ldap-practice:/tmp/people.ldif
docker exec ldap-practice ldapadd -x -H ldap://127.0.0.1:389 -D "cn=admin,dc=example,dc=org" -w lab-only-secret -f /tmp/people.ldif
```

If the OU already exists, do not load it again; a duplicate DN error does not mean the directory is broken. Verify the branch:

```powershell
docker exec ldap-practice ldapsearch -x -H ldap://127.0.0.1:389 -D "cn=admin,dc=example,dc=org" -w lab-only-secret -b "ou=people,dc=example,dc=org" "(objectClass=*)" dn
```

If you are not using Docker, provide a test LDAP server with `dc=example,dc=org`, `ou=people`, a bind account, and permissions to create, read, update, and delete test entries.

## 4. Installing Dependencies and Configuring Spring Boot

### 4.1. Creating pom.xml

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>ldap-users-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-ldap</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

`spring-boot-starter-data-ldap` provides Spring Data LDAP repositories and Spring LDAP ODM; JPA is not needed to store users in the directory. To keep Spring Data and Spring LDAP versions compatible, rely on Spring Boot's dependency management rather than declaring individual library versions.

### 4.2. Configuring application.yml

```yaml
server:
  port: 8080

spring:
  ldap:
    urls: ${LDAP_URL:ldap://127.0.0.1:1389}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN:cn=admin,dc=example,dc=org}
    password: ${LDAP_BIND_PASSWORD}
```

Set the environment variable before running the application in PowerShell:

```powershell
$env:LDAP_BIND_PASSWORD = "lab-only-secret"
mvn spring-boot:run
```

The password above is for the lab container only. In real applications, never place passwords in source code, Git, logs, or HTTP responses. `spring.ldap.base` is the connection's root DN, which is **different** from the Java package scanned by `@EnableLdapRepositories`.

### 4.3. Main Class and Repository Configuration

Create `DirectoryApplication.java`:

```java
package com.example.directory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DirectoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(DirectoryApplication.class, args);
    }
}
```

Spring Boot can auto-configure LDAP repositories when the dependencies and packages match. To make the scanning mechanism explicit for this lab, create `config/DirectoryRepositoryConfig.java`:

```java
package com.example.directory.config;

import com.example.directory.repository.DirectoryPersonRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackageClasses = DirectoryPersonRepository.class
)
public class DirectoryRepositoryConfig {
}
```

`basePackageClasses` uses the package of the specified interface as the scan root; Spring Data registers repository implementations at runtime. If your system already has multiple `@EnableLdapRepositories` configurations, avoid overlapping scan scopes. `@EnableLdapRepositories` **does not create LDAP accounts or OU branches automatically**.

## 5. Creating the ODM Entity

Create `domain/DirectoryPerson.java`:

```java
package com.example.directory.domain;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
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

    @DnAttribute(value = "uid", index = 0)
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
    public void setCommonName(String commonName) { this.commonName = commonName; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

| Annotation | Function | Notes |
| --- | --- | --- |
| `@Entry(base="ou=people", objectClasses=...)` | Declares the entry subtree and object classes. | `ou=people` is relative to base `dc=example,dc=org`. |
| `@Id` | Marks the entry's DN. | Import `org.springframework.ldap.odm.annotations.Id`; the required type is `javax.naming.Name`. |
| `@DnAttribute(value="uid", index=0)` | Uses UID as the RDN when creating/computing the DN. | With a single RDN and base OU, `index=0` points directly to the `uid` component. |
| `@Attribute(name="uid")` | Maps the `uid` attribute value. | `@DnAttribute` can still be paired with attribute mapping. |
| `@Attribute(name="cn")` | Maps `commonName` to `cn`. | `cn` is a required attribute per `person`. |
| `@Attribute(name="sn")` | Maps `surname` to `sn`. | `sn` is also a required attribute. |
| `@Attribute(name="mail")` | Maps `email` to `mail`. | Depends on server schema and policy. |

When `uid="linh"`, ODM can compute the relative DN `uid=linh,ou=people` using `@DnAttribute(index=0)` and `@Entry.base`; prepending the connection base yields `uid=linh,ou=people,dc=example,dc=org`. Changing UID is an **RDN/rename operation** that affects the DN; this lab only updates email so identities are not accidentally renamed.

## 6. Declaring the LDAP Repository

Create `repository/DirectoryPersonRepository.java`:

```java
package com.example.directory.repository;

import com.example.directory.domain.DirectoryPerson;
import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);

    List<DirectoryPerson> findBySurname(String surname);
}
```

Key points:

- `LdapRepository<T>` takes **one** entity type parameter because the LDAP ID type defaults to `javax.naming.Name`; `LdapRepository<DirectoryPerson, Long>` is invalid.
- `findByUid` is derived from the `uid` field in the entity.
- `findBySurname` is derived from the Java field `surname`, which maps to the LDAP `sn` attribute via `@Attribute`.
- `save`, `findById`, `delete`, and `deleteById` are inherited; Spring Data generates query implementations automatically without writing manual DAOs.
- For LDAP, repositories do not provide full JPA-style pagination or sorting. To filter large datasets, consider `LdapTemplate`, search bases, and search limits.

Derived queries encode parameter values via the framework; never concatenate filters like `"(uid=" + uid + ")"` from untrusted input.

## 7. DTOs and Validation

Separate request/response types from the LDAP entity to avoid exposing DNs or internal attributes in every API response.

Create `api/CreatePersonRequest.java`:

```java
package com.example.directory.api;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreatePersonRequest(
    @NotBlank
    @Pattern(regexp = "^[a-z][a-z0-9._-]{2,31}$")
    String uid,

    @NotBlank @Size(max = 100) String commonName,
    @NotBlank @Size(max = 100) String surname,
    @NotBlank @Email @Size(max = 200) String email
) {}
```

The rule that UIDs start with a lowercase letter, are 3–32 characters long, and only allow lowercase letters/digits/dots/underscores/hyphens is a **lab rule**, not a general LDAP restriction. For more complex DN values, use `LdapNameBuilder` to escape RDN components properly.

Create `api/ChangeMailRequest.java`:

```java
package com.example.directory.api;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ChangeMailRequest(
    @NotBlank @Email @Size(max = 200) String email
) {}
```

Create `api/PersonResponse.java`:

```java
package com.example.directory.api;

import com.example.directory.domain.DirectoryPerson;

public record PersonResponse(
    String uid,
    String commonName,
    String surname,
    String email
) {
    public static PersonResponse from(DirectoryPerson p) {
        return new PersonResponse(
            p.getUid(), p.getCommonName(), p.getSurname(), p.getEmail()
        );
    }
}
```

## 8. Service Implementing CRUD

Create `service/DirectoryPersonService.java`:

```java
package com.example.directory.service;

import com.example.directory.api.ChangeMailRequest;
import com.example.directory.api.CreatePersonRequest;
import com.example.directory.api.PersonResponse;
import com.example.directory.domain.DirectoryPerson;
import com.example.directory.repository.DirectoryPersonRepository;
import java.util.List;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPersonService {
    private final DirectoryPersonRepository repository;

    public DirectoryPersonService(DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public PersonResponse create(CreatePersonRequest request) {
        if (repository.findByUid(request.uid()).isPresent()) {
            throw new UserAlreadyExists(request.uid());
        }

        DirectoryPerson person = new DirectoryPerson();
        person.setUid(request.uid());
        person.setCommonName(request.commonName());
        person.setSurname(request.surname());
        person.setEmail(request.email());

        try {
            // DN is computed by ODM from @DnAttribute and @Entry.base.
            return PersonResponse.from(repository.save(person));
        } catch (NameAlreadyBoundException ex) {
            // Two concurrent requests may both pass the check.
            throw new UserAlreadyExists(request.uid(), ex);
        }
    }

    public PersonResponse get(String uid) {
        return PersonResponse.from(requireUser(uid));
    }

    public List<PersonResponse> searchBySurname(String surname) {
        return repository.findBySurname(surname).stream()
            .map(PersonResponse::from)
            .toList();
    }

    public PersonResponse updateEmail(String uid, ChangeMailRequest request) {
        DirectoryPerson person = requireUser(uid);
        person.setEmail(request.email());
        return PersonResponse.from(repository.save(person));
    }

    public void delete(String uid) {
        repository.delete(requireUser(uid));
    }

    private DirectoryPerson requireUser(String uid) {
        return repository.findByUid(uid)
            .orElseThrow(() -> new UserNotFound(uid));
    }

    public static class UserNotFound extends RuntimeException {
        public UserNotFound(String uid) {
            super("UID not found: " + uid);
        }
    }

    public static class UserAlreadyExists extends RuntimeException {
        public UserAlreadyExists(String uid) {
            super("UID already exists: " + uid);
        }
        public UserAlreadyExists(String uid, Throwable cause) {
            super("UID already exists: " + uid, cause);
        }
    }
}
```

Create: validate DTO → perform preliminary UID check → build entity → `repository.save`. Checking `findByUid` beforehand does not replace DN uniqueness enforcement by the LDAP server; since two concurrent requests can pass this check, handle duplicate DN errors from the server.

Update: load existing entity → modify `mail` → `save`. Delete: load entity → `delete`. If the UID is not found, raise a domain exception. Searching by surname returns an empty list when nothing matches; that is not a connection failure.

## 9. Controller and HTTP Status Handling

Create `api/DirectoryPersonController.java`:

```java
package com.example.directory.api;

import com.example.directory.service.DirectoryPersonService;
import jakarta.validation.Valid;
import java.net.URI;
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/directory/users")
public class DirectoryPersonController {
    private final DirectoryPersonService service;

    public DirectoryPersonController(DirectoryPersonService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<PersonResponse> create(
            @Valid @RequestBody CreatePersonRequest request) {
        PersonResponse person = service.create(request);
        return ResponseEntity.created(
            URI.create("/api/directory/users/" + person.uid())
        ).body(person);
    }

    @GetMapping("/{uid}")
    public PersonResponse get(@PathVariable String uid) {
        return service.get(uid);
    }

    @GetMapping
    public List<PersonResponse> search(@RequestParam String surname) {
        return service.searchBySurname(surname);
    }

    @PatchMapping("/{uid}/email")
    public PersonResponse updateEmail(
            @PathVariable String uid,
            @Valid @RequestBody ChangeMailRequest request) {
        return service.updateEmail(uid, request);
    }

    @DeleteMapping("/{uid}")
    public ResponseEntity<Void> delete(@PathVariable String uid) {
        service.delete(uid);
        return ResponseEntity.noContent().build();
    }
}
```

Create `api/DirectoryExceptionHandler.java`:

```java
package com.example.directory.api;

import com.example.directory.service.DirectoryPersonService.UserAlreadyExists;
import com.example.directory.service.DirectoryPersonService.UserNotFound;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DirectoryExceptionHandler {

    @ExceptionHandler(UserNotFound.class)
    public ResponseEntity<ProblemDetail> notFound(UserNotFound ex) {
        return result(HttpStatus.NOT_FOUND, ex.getMessage());
    }

    @ExceptionHandler(UserAlreadyExists.class)
    public ResponseEntity<ProblemDetail> conflict(UserAlreadyExists ex) {
        return result(HttpStatus.CONFLICT, ex.getMessage());
    }

    @ExceptionHandler({
        CommunicationException.class,
        ServiceUnavailableException.class
    })
    public ResponseEntity<ProblemDetail> unavailable(Exception ex) {
        return result(HttpStatus.SERVICE_UNAVAILABLE,
            "LDAP service is temporarily unavailable");
    }

    private ResponseEntity<ProblemDetail> result(
            HttpStatus status, String detail) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(status, detail);
        return ResponseEntity.status(status).body(body);
    }
}
```

Spring MVC combined with Bean Validation typically returns `400 Bad Request` when `@Valid` fails. The handlers above cover only the specified cases; production systems should additionally categorize permission, schema, authentication, mapping, and logging errors appropriately. In particular, a bind failure on the **service account** does not automatically correspond to an HTTP `401` for the end user.

## 10. Executing CRUD Requests

Start the container, create `ou=people`, set `LDAP_BIND_PASSWORD`, and run `mvn spring-boot:run`. Use PowerShell to make HTTP requests.

### 10.1. Creating a User

```powershell
$body = @{
  uid = "linh"
  commonName = "Linh Nguyen"
  surname = "Nguyen"
  email = "linh@example.org"
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "http://localhost:8080/api/directory/users" -ContentType "application/json" -Body $body
```

Expected: HTTP `201` and a response DTO with four fields. The LDAP server holds the entry `uid=linh,ou=people,dc=example,dc=org`.

### 10.2. Getting a User and Searching by Surname

```powershell
Invoke-RestMethod "http://localhost:8080/api/directory/users/linh"
Invoke-RestMethod "http://localhost:8080/api/directory/users?surname=Nguyen"
```

Expected: GET by UID returns one DTO; searching by surname returns a list including Linh. `surname=KhongTonTai` returns an empty list. GET for a nonexistent UID returns `404`.

### 10.3. Updating Email

```powershell
$newMail = @{ email = "linh.new@example.org" } | ConvertTo-Json
Invoke-RestMethod -Method Patch -Uri "http://localhost:8080/api/directory/users/linh/email" -ContentType "application/json" -Body $newMail
```

Expected: the `mail` field changes to `linh.new@example.org`; UID and DN remain unchanged.

### 10.4. Deleting an Entry

```powershell
Invoke-WebRequest -Method Delete -Uri "http://localhost:8080/api/directory/users/linh"
```

Expected: HTTP `204 No Content`. Reading this UID again returns `404`. If you try creating the same UID again after successful deletion, the server will allow creating a new entry.

### 10.5. Inspecting Data Directly in the Directory

```powershell
docker exec ldap-practice ldapsearch -x -H ldap://127.0.0.1:389 -D "cn=admin,dc=example,dc=org" -w lab-only-secret -b "ou=people,dc=example,dc=org" "(uid=linh)" dn uid cn sn mail objectClass
```

Run `ldapsearch` after creating, updating, and deleting to see the actual server state. A successful JSON API response alone is not enough to prove the entry was written properly: cross-check the DN and attributes in the directory.

## 11. Integration Testing with a Test Directory

Create `src/test/java/com/example/directory/DirectoryPersonIntegrationTest.java`:

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.directory.api.ChangeMailRequest;
import com.example.directory.api.CreatePersonRequest;
import com.example.directory.repository.DirectoryPersonRepository;
import com.example.directory.service.DirectoryPersonService;
import com.example.directory.service.DirectoryPersonService.UserNotFound;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DirectoryPersonIntegrationTest {
    @Autowired
    private DirectoryPersonService service;

    @Autowired
    private DirectoryPersonRepository repository;

    @Test
    void createsReadsUpdatesAndDeletesEntry() {
        String uid = "lab" + UUID.randomUUID()
            .toString().replace("-", "").substring(0, 10);
        boolean created = false;

        try {
            var result = service.create(new CreatePersonRequest(
                uid, "Lan Nguyen", "Nguyen", "lan@example.org"
            ));
            created = true;
            assertThat(result.uid()).isEqualTo(uid);
            assertThat(service.get(uid).commonName()).isEqualTo("Lan Nguyen");

            var fromLdap = repository.findByUid(uid).orElseThrow();
            assertThat(fromLdap.getDn()).isNotNull();
            assertThat(fromLdap.getSurname()).isEqualTo("Nguyen");

            service.updateEmail(uid,
                new ChangeMailRequest("lan.new@example.org"));
            assertThat(service.get(uid).email())
                .isEqualTo("lan.new@example.org");

            service.delete(uid);
            created = false;
            assertThat(repository.findByUid(uid)).isEmpty();
            assertThatThrownBy(() -> service.get(uid))
                .isInstanceOf(UserNotFound.class);
        } finally {
            if (created) {
                repository.findByUid(uid).ifPresent(repository::delete);
            }
        }
    }
}
```

Run:

```powershell
mvn test
```

The test **requires a running test LDAP server with the OU loaded**; otherwise it will fail with a connection error rather than proving anything wrong with CRUD. Using a random UID avoids data collisions across runs; `finally` attempts to clean up the entry if the test exits early. If LDAP disconnects during cleanup, check and clean up manually.

### Extended Test Cases

| Case | Action | Expected |
| --- | --- | --- |
| Duplicate UID | POST twice with the same UID. | Second call returns `409 Conflict` without overwriting. |
| Nonexistent UID | GET a UID that has not been created. | `404 Not Found`. |
| Search with no matches | `surname=KhongCo`. | List `[]`, not a connection error. |
| Invalid input | UID with disallowed characters or malformed email. | HTTP `400`, nothing written to LDAP. |
| Missing required schema attribute | Create `inetOrgPerson` without `sn` via a test client. | Server reports a schema error; entry is not created. |
| Read-only ACL | Use a read-only LDAP account. | Queries succeed; write/delete operations are denied. |
| LDAP disconnected | Stop the container in the test environment. | Service error, never returns a fake empty list. |
| Special characters in filter | Input contains `*`, `(`, `)`, or backslashes. | Filter treats input as a literal value without adding unintended query conditions. |

## 12. Comparing Repository and LdapTemplate

| Need | Recommended API | Reason |
| --- | --- | --- |
| ODM entity CRUD | `LdapRepository<DirectoryPerson>` | Less code, integrates cleanly with services and query methods. |
| Look up users by field | `findByUid`, `findBySurname` | Generates queries based on mapped properties. |
| Flexible queries with custom base/filter | `LdapTemplate` + `LdapQueryBuilder` | Fine-grained control over filter criteria and search scope. |
| Return DTO from a few attributes | `LdapTemplate` + `AttributesMapper` | No need to hydrate a full entity. |
| Add/remove values in multi-valued attributes | `LdapTemplate.modifyAttributes` | Explicit `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` control. |
| LDAP controls and server-specific queries | Spring LDAP/JNDI with `LdapContext` | Repositories do not support all SQL-style paging features by default. |

Example of looking up a UID with `LdapTemplate` and the filter builder:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

List<String> commonNames(LdapTemplate template, String input) {
    return template.search(
        query().base("ou=people").where("uid").is(input),
        (AttributesMapper<String>) attrs ->
            (String) attrs.get("cn").get()
    );
}
```

`LdapQueryBuilder` applies proper escaping to filter parameters; when constructing DNs manually, use a DN builder API (such as `LdapNameBuilder`), because **DN escaping differs from LDAP filter escaping**. Never build filters from raw input via string concatenation.

## 13. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Repository bean not found. | Package not scanned or missing LDAP starter. | Check `@EnableLdapRepositories`, packages, and dependencies. |
| `ldapTemplate` missing. | `ContextSource`/template not configured, bean name mismatch. | Check `spring.ldap.*` and auto-configuration. |
| `AuthenticationException` during query. | Wrong bind DN, password, or authentication policy. | Verify bind credentials and secrets. |
| `CommunicationException`, TLS failure. | Wrong URL/port, network, truststore, or timeout. | Check endpoint, certificates, and connectivity. |
| `NameNotFoundException` on create. | `ou=people` missing or wrong base DN. | Inspect the LDAP tree with `ldapsearch`. |
| `NameAlreadyBoundException`. | DN already exists. | Check UID and handle conflicts. |
| `SchemaViolationException`. | Missing `cn`/`sn`, wrong `objectClass`/attributes. | Compare server schema with ODM annotations. |
| `NoPermissionException`. | Bind account lacks operation privileges. | Check ACLs; do not escalate privileges blindly. |
| `findBySurname` returns no data. | Wrong query property/mapping or wrong base DN. | Check `@Attribute(name="sn")` and actual directory data. |
| Changing UID causes rename error. | UID is an RDN component. | Separate DN rename logic from email updates. |

An application may create the repository bean successfully and only fail to connect to LDAP on the first query. That is why you need integration tests that actually talk to the server rather than only testing Spring context startup.

## 14. Security and Production Deployment Notes

This lab uses an admin bind, unencrypted localhost LDAP, and an unauthenticated API for ease of learning; in production, make the following changes:

- Require authentication and authorization for the CRUD API; audit who created, modified, or deleted users.
- Use LDAPS/StartTLS with certificate verification; never disable TLS checks to work around connection errors.
- Replace the admin bind with a service account granted only the required permissions on the exact OU.
- Never log passwords, DNs containing sensitive data, raw filters, or stack traces in API responses.
- Cap search result counts; configure timeouts and use narrow search scopes.
- Handle concurrent modification conflicts; do not treat multiple `save` calls as an ACID transaction.
- Design UID renames and group membership management separately, as those changes can affect other entries.
- Establish backup/recovery and operational procedures for real data, especially before enabling bulk deletions.

## 15. Practice Exercises and Acceptance Checklist

### Extension Exercises

1. Add `telephoneNumber` to the ODM entity and DTO; perform creation, update, and verification in LDAP.
2. Add an API to search by `mail`; explain the difference between querying by Java field name and LDAP attribute name.
3. Implement UID renaming in a test environment, update any necessary references, and handle target DN conflicts.
4. Create a read-only bind account and verify that reads succeed while modify/delete operations are denied.
5. Compare `repository.findByUid` with `LdapTemplate.search` when input contains special characters.
6. Write an integration test simulating an unavailable LDAP server and verify that the API does not pretend to return an empty list.

### Completion Checklist

- [ ] Test LDAP server is ready and `ou=people` exists.
- [ ] Application creates `LdapTemplate` and `DirectoryPersonRepository` beans.
- [ ] POST creates a user with valid `uid`, `cn`, `sn`, and `mail`.
- [ ] GET by UID and search by surname return data from the directory.
- [ ] PATCH updates email while keeping the DN unchanged.
- [ ] DELETE removes the entry, and subsequent GET returns `404`.
- [ ] Duplicate UID returns `409`, and validation failures return `400`.
- [ ] Integration test passes against the test directory and cleans up data.
- [ ] Can explain `@Id Name`, `@DnAttribute(index=0)`, and `@Entry.base`.
- [ ] Understands production constraints: TLS, ACLs, schemas, escaping, timeouts, renames, and concurrency.

## 16. References

- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): repositories, ID types, and scan scopes.
- [Spring Data LDAP — Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html): using ODM entities and repositories.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, and `@DnAttribute`.
- [Spring LDAP — Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `ContextSource`, DNs, and queries.
- [Spring Boot — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html): Spring LDAP connection auto-configuration.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP Search, Add, Modify, Delete, and result codes.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, DNs, attributes, and schemas.
- [RFC 4515 — LDAP Filter Syntax](https://www.rfc-editor.org/rfc/rfc4515): LDAP filter syntax and escaping.
