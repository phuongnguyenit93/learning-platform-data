# Enabling and Configuring `@EnableLdapRepositories`

## 1. Purpose and Context

In **Spring Data LDAP**, `@EnableLdapRepositories` enables detection of LDAP repository interfaces and creates the corresponding implementation beans so the application can access an **LDAP directory service** using the repository model. Learners need to distinguish three responsibilities:

1. **Enabling repositories**: Spring scans Java packages containing repository interfaces and creates proxies.
2. **Connecting to the directory**: `ContextSource` provides the server address, base DN, and bind identity; `LdapTemplate` executes LDAP operations.
3. **Mapping entries**: ODM annotations map an entry's `DN`, `objectClass`, and attributes to a Java object.

`@EnableLdapRepositories` handles only the first responsibility and wires repositories to `LdapTemplate`. It does **not** create the LDAP tree, bind accounts, schema, entries, or configure a secure connection on its own.

The running example uses an illustrative directory:

```text
dc=example,dc=org                        <- connection base DN
└── ou=people                             <- branch containing users
    ├── uid=alice                         <- full DN: uid=alice,ou=people,dc=example,dc=org
    └── uid=bob
```

An entry `uid=alice` has object classes `top`, `person`, `organizationalPerson`, `inetOrgPerson` and attributes such as `uid`, `cn`, `sn`, `mail`. These names and structure are example data only; a real system must use the schema and DN paths permitted by its server.

Processing flow:

```text
Service / Controller
       |
       v
DirectoryUserRepository (interface)
       |  proxy created by @EnableLdapRepositories
       v
Spring Data LDAP repository implementation
       |
       v
LdapTemplate -> ContextSource -> LDAP/LDAPS server
       |
       v
ODM: @Entry / @Id / @Attribute <-> LDAP entry
```

## 2. Prerequisites

- The application has **Spring Data LDAP** and **Spring LDAP** on the classpath. With Spring Boot, the common choice is the `spring-boot-starter-data-ldap` starter with versions managed by Spring Boot.
- An LDAP/LDAPS server is running, with the base DN and target branch (for example `ou=people`) existing, and a bind account with appropriate read/write permissions.
- Object classes and attributes are defined according to the schema: `inetOrgPerson` typically requires `cn` and `sn`; `uid` and `mail` depend on the data and server policy.
- Network configuration, server certificates, and directory access permissions are prepared before attempting write operations.

Example Maven dependency declaration **when the project uses Spring Boot and manages dependencies with Boot's BOM/plugin**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

No JPA dependency is needed to work with LDAP. JPA/Spring Data `@Entity` or `@Id` annotations do not replace Spring LDAP ODM annotations.

## 3. Enabling Repositories in Spring Boot

With the LDAP starter, Spring Boot usually **auto-configures** `ContextSource`, `LdapTemplate`, and LDAP repositories, scanning from the main application package and its subpackages. When code is organized following the default structure, many applications **do not need to declare** `@EnableLdapRepositories`.

However, if repositories reside outside the default scan scope or you need to specify which repositories use which `LdapTemplate`, configure the annotation explicitly:

```java
package com.example.identity.config;

import com.example.identity.ldap.DirectoryUserRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackageClasses = DirectoryUserRepository.class
)
public class LdapRepositoryConfiguration {
}
```

`basePackageClasses` uses **the package containing the specified class/interface** as the scan root. Here `DirectoryUserRepository` acts as a marker so configuration does not depend on typo-prone package strings. Spring still discovers all eligible repository interfaces in that package; it does not register only the single interface passed in.

The connection can be declared in `application.yml`:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Example environment variable values for a test environment: `LDAP_URL=ldaps://ldap.example.org:636`, `LDAP_BIND_DN=cn=service-reader,ou=system,dc=example,dc=org`. Retrieve passwords from a secret manager or environment variables; never commit real passwords to Git. Use **LDAPS** or **StartTLS** with appropriate certificate verification configured in production environments.

> **Distinguishing the two types of base**: `basePackageClasses`/`basePackages` are **Java packages** to scan; `spring.ldap.base` is a **DN in the LDAP tree**. Do not swap the two values. For example, `com.example.identity.ldap` is not an LDAP DN and `dc=example,dc=org` is not a Java package.

## 4. Defining the Entry and Repository for the Example

Before seeing `@EnableLdapRepositories` in action, we need a valid ODM entity and repository. The example uses package `com.example.identity.ldap`:

```java
package com.example.identity.ldap;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryUser {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public DirectoryUser() {}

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

Key points to read carefully:

- `@Entry` belongs to `org.springframework.ldap.odm.annotations`; `base = "ou=people"` restricts the entry scope of `DirectoryUser` **relative to** the `ContextSource` base DN.
- `@Id` must be `org.springframework.ldap.odm.annotations.Id` and the DN field has type `javax.naming.Name` (or an implementation class such as `LdapName`). This is an **LDAP identifier**, not an auto-incrementing numeric key.
- `@Attribute` maps a Java field to an LDAP attribute name. The Java field is named `surname`, while the LDAP attribute remains `sn`.
- `@DnAttribute(value = "uid", index = 0)` allows ODM to extract `uid` from the RDN and helps compute the DN when creating new entries. Only use this rule when data follows a DN format like `uid=<value>,ou=people,...`. Changing `uid` can cause a DN rename/entry move; consider carefully before modifying it.
- `objectClasses` must match the schema and object classes of the entry. When creating a new entry, LDAP requires all mandatory attributes and must allow the declared object classes.

Creating the repository:

```java
package com.example.identity.ldap;

import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryUserRepository extends LdapRepository<DirectoryUser> {
    Optional<DirectoryUser> findByUid(String uid);
    List<DirectoryUser> findBySurname(String surname);
}
```

Only the interface is needed; Spring Data generates the implementation at runtime when `@EnableLdapRepositories` detects it. `LdapRepository<T>` takes only **one** entity type parameter and inherits CRUD operations with ID type `Name`. Writing `LdapRepository<DirectoryUser, Long>` has the wrong number of type parameters; `CrudRepository<DirectoryUser, Long>` is also unsuitable for an LDAP DN.

`findByUid` and `findBySurname` are parsed into queries based on the entity's property names. Parameters are handled through the framework's query mechanism, helping reduce the risk of concatenating filters from user-supplied strings.

## 5. How to Write `@EnableLdapRepositories` and Important Attributes

```java
// Scan package by string:
@EnableLdapRepositories(basePackages = "com.example.identity.ldap")

// Shorthand syntax for basePackages:
@EnableLdapRepositories("com.example.identity.ldap")

// Scan by package of the specified interface:
@EnableLdapRepositories(basePackageClasses = DirectoryUserRepository.class)
```

These three approaches are mutually interchangeable within a single configuration; do not use `value` and `basePackages` simultaneously. If no package is declared, Spring scans from the package containing the class annotated with `@EnableLdapRepositories`. Therefore, placing the configuration class deep inside `com.example.identity.config` may prevent repositories in `com.example.identity.ldap` from being discovered.

| Attribute | Function | When to Use |
| --- | --- | --- |
| `value` / `basePackages` | Specifies one or more Java packages to scan for repositories. | Repository structure spans multiple packages. |
| `basePackageClasses` | Specifies packages via real classes/interfaces, avoiding string typos. | Recommended for stable and refactor-friendly configuration. |
| `ldapTemplateRef` | Bean name of the `LdapTemplate` used by repositories; defaults to `ldapTemplate`. | Multiple directory connections or custom template bean names. |
| `includeFilters` / `excludeFilters` | Narrows the set of repositories discovered within selected packages. | A package contains multiple repository groups. |
| `repositoryImplementationPostfix` | Suffix for finding custom implementations, defaults to `Impl`. | Repositories have custom-written implementations. |
| `queryLookupStrategy` | How queries are resolved: derived from method names or using declared queries. | Enforcing a policy for query methods. |
| `namedQueriesLocation` | Resource path for named queries. | Using externalized named queries outside source code. |

The most error-prone point is usually `ldapTemplateRef`: the annotation **references by bean name**, so the configured name and the bean name must match exactly. `@EnableLdapRepositories` also does not automatically pick a different template merely because multiple `LdapTemplate` beans exist in the application context.

## 6. Pure Spring Configuration Without Auto-Configuration

This is the Java Config variant when the application needs to manually create `ContextSource` and `LdapTemplate` (instead of Boot's auto-configuration):

```java
package com.example.identity.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
@EnableLdapRepositories(basePackages = "com.example.identity.ldap")
public class ManualLdapConfiguration {

    @Bean
    public LdapContextSource contextSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("ldap.url"));
        source.setBase(env.getRequiredProperty("ldap.base"));
        source.setUserDn(env.getRequiredProperty("ldap.bindDn"));
        source.setPassword(env.getRequiredProperty("ldap.bindPassword"));
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

The values `ldap.url`, `ldap.base`, `ldap.bindDn`, and `ldap.bindPassword` must be loaded into the Spring `Environment` from external configuration. Spring manages the lifecycle of `LdapContextSource` when it is created as a `@Bean`. When using Boot, prefer the auto-configuration in Section 3 to avoid creating two sets of beans with duplicate responsibilities.

DN path explanation: If `source.setBase("dc=example,dc=org")` and the entity has `@Entry(base = "ou=people")`, the user entry `alice` has the full DN `uid=alice,ou=people,dc=example,dc=org`. DNs passed to Spring LDAP are normally **relative to** the base DN in `ContextSource`; do not append `dc=example,dc=org` again yourself.

## 7. Multiple Directories or Multiple Templates

An application may query two LDAP servers, such as an HR directory and a partner directory. In that case, create two `ContextSource` beans and two corresponding `LdapTemplate` beans, then bind each repository group to its respective template:

```java
@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.identity.hr",
    ldapTemplateRef = "hrLdapTemplate"
)
class HrLdapRepositoriesConfig {
    // Bean hrLdapTemplate must be declared in the ApplicationContext.
}

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.identity.partners",
    ldapTemplateRef = "partnerLdapTemplate"
)
class PartnerLdapRepositoriesConfig {
    // Bean partnerLdapTemplate must be declared in the ApplicationContext.
}
```

The two repository package groups should **not overlap** to avoid registering an interface twice or accidentally querying the wrong directory. If also using Spring Boot auto-configuration, check the automatic scan scope to prevent duplicate bean registration. When renaming a template (for example `hrLdapTemplate`), be sure to declare the corresponding `ldapTemplateRef`; the annotation's default remains `ldapTemplate`.

## 8. Using the Repository After Enabling

A service can inject the repository just like other Spring Data repositories:

```java
package com.example.identity.service;

import com.example.identity.ldap.DirectoryUser;
import com.example.identity.ldap.DirectoryUserRepository;
import java.util.Optional;
import javax.naming.Name;
import org.springframework.stereotype.Service;

@Service
public class DirectoryUserService {
    private final DirectoryUserRepository users;

    public DirectoryUserService(DirectoryUserRepository users) {
        this.users = users;
    }

    public Optional<DirectoryUser> findByUid(String uid) {
        return users.findByUid(uid);
    }

    public DirectoryUser create(String uid, String fullName,
                                String surname, String email) {
        DirectoryUser user = new DirectoryUser();
        user.setUid(uid);
        user.setCommonName(fullName);
        user.setSurname(surname);
        user.setEmail(email);
        return users.save(user);
    }

    public DirectoryUser changeEmail(Name dn, String email) {
        DirectoryUser user = users.findById(dn).orElseThrow();
        user.setEmail(email);
        return users.save(user);
    }

    public void delete(Name dn) {
        users.deleteById(dn);
    }
}
```

In this example, `create` only succeeds if the `ou=people` branch exists, `uid` forms a valid RDN, `cn`/`sn` satisfy the schema, the entry does not already exist, and the bind account has write permission. The example is kept simple to demonstrate the repository: a production service needs input validation, duplicate UID/race-condition handling, and creation/deletion authorization policies. `changeEmail` preserves `uid` to avoid unintentionally changing the DN.

For more flexible searches, `LdapRepository` also supports an `LdapQuery` argument:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// Given DirectoryUserRepository repository:
var matches = repository.findAll(
    query().where("mail").is("alice@example.org")
);
```

Do not directly concatenate LDAP filter strings such as `"(&(uid=" + input + "))"` from untrusted data. For manual filters, use `LdapQueryBuilder` or query placeholders that are properly escaped by the framework; SpEL expressions in `@Query` require extra scrutiny because they do not automatically escape values like normal parameters.

**Limitation to remember:** LDAP repositories do not provide full `Pageable` and `Sort` pagination/sorting capabilities like many other Spring Data stores. When large searches or search controls are needed, consider `LdapTemplate` and mechanisms supported by the LDAP server instead of assuming all JPA APIs apply.

## 9. Verifying the Configuration

Verify in the following order, as each step isolates a distinct category of errors:

1. **Context initialization:** the application starts, and the `DirectoryUserRepository` bean is registered and injected successfully. If the bean is missing, check package scanning and verify the annotation `org.springframework.data.ldap.repository.config.EnableLdapRepositories`.
2. **Connection and bind:** try querying an existing entry with the service account; check URL, TLS, bind DN, read permissions, and base DN.
3. **ODM and schema:** verify the returned entry has the expected `objectClass`; `uid`, `sn`, and `cn` map properly; the DN is not duplicated.
4. **Controlled writes:** use a test directory and dedicated test entries to test create, update, and delete, then clean up the test data. Avoid running delete operations on a shared directory.

Example integration test, **assuming** the test directory has been seeded with entry `uid=alice` having `sn=Nguyen`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.example.identity.ldap.DirectoryUserRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DirectoryUserRepositoryIT {
    @Autowired
    DirectoryUserRepository repository;

    @Test
    void findsExistingEntryByUid() {
        var user = repository.findByUid("alice").orElseThrow();
        assertThat(user.getSurname()).isEqualTo("Nguyen");
        assertThat(user.getDn()).isNotNull();
    }
}
```

This test verifies end-to-end from repository configuration to connection and LDAP mapping. The test must be configured to connect to a real test directory or an ephemeral LDAP server with matching seed data; running a test with only an empty context is not enough to confirm queries work.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for repository | Package not scanned or missing Spring Data LDAP dependency. | Specify `basePackageClasses`, verify annotation imports and classpath. |
| Bean `ldapTemplate` not found | `LdapTemplate` not configured or wrong `ldapTemplateRef` name. | Declare bean with matching name, or point to the actual template name. |
| `AuthenticationException` / bind failure | Wrong bind DN/password, locked account, or different authentication mechanism. | Test bind with a test account and check directory configuration. |
| `CommunicationException` / TLS handshake error | Wrong host, port, `ldap://`/`ldaps://` scheme, certificate/truststore. | Check network, URL, certificate validation, and TLS configuration. |
| Search returns empty even though entry exists | Wrong base DN or `@Entry(base=...)`; `objectClass` mismatch; account lacks search permission. | Compare full DN and LDAP schema against the actual entry. |
| `InvalidAttributeValueException` / `SchemaViolationException` on save | Missing required attribute or invalid `objectClass`. | Check `cn`, `sn`, object classes, and server schema rules. |
| Write fails with `InsufficientAccessRightsException` | Bind account only has read permission. | Grant appropriate least-privilege permissions or use a dedicated service account. |
| Repository registered multiple times | Overlapping `@EnableLdapRepositories` regions or conflict with auto-config. | Separate scan scopes clearly and review configuration classes. |
| `@Id` not found or DN handled incorrectly | Accidentally used `org.springframework.data.annotation.Id`; used `Long` instead of `Name`; duplicated base DN. | Use `org.springframework.ldap.odm.annotations.Id`, `javax.naming.Name`, and the proper relative DN. |

**Operational note:** successful initialization of a repository bean **does not prove** the LDAP server is ready: many connection errors only surface during the first query. Set appropriate timeouts, monitor connection errors, and test against a real directory before deploying to production.

## 11. Practice Exercises

1. Given packages `com.example.app.config`, `com.example.app.ldap`, and `com.example.app.jpa`, write a configuration that scans only LDAP repositories in `com.example.app.ldap`; explain why `@EnableLdapRepositories` does not accept `dc=example,dc=org` as `basePackages`.
2. Migrate a configuration from one `LdapTemplate` to two templates `employeesLdapTemplate` and `partnersLdapTemplate`. Identify `ldapTemplateRef`, package scopes, and a test confirming each repository calls the right directory.
3. For entry `uid=alice,ou=people,dc=example,dc=org`, indicate the values of `spring.ldap.base`, `@Entry(base=...)`, and `@DnAttribute` in the example. If search results are empty, which factor would you check first?
4. Write an integration test reading `uid=alice` from a test directory, verifying `cn` and `sn`, and then updating `mail` on a writable test entry. Do not use a production directory for this exercise.

## References

- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): enabling repositories and configuring `LdapTemplate`.
- [Spring Data LDAP — EnableLdapRepositories API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html): annotation parameters and default values.
- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): query derivation from method names, `@Query`, and parameter encoding.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and DN rules.
- [Spring Boot — Working with NoSQL Technologies, LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html): auto-configuration, connection properties, SSL, and repository discovery.
