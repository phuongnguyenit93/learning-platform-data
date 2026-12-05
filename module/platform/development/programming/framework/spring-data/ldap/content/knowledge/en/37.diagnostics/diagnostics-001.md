# Unable to Create ContextSource, LdapTemplate, or Repository

> **Chapter:** Diagnostics  
> **Scope:** SPRING_DATA_LDAP — accessing an LDAP directory via Spring Data LDAP repositories, mapping entries to Java objects, and performing low-level operations with Spring LDAP (`LdapTemplate`).

## Objectives

After this lesson, learners can:

1. Distinguish between **missing bean**, **bean initialization failure**, **repository not discovered**, and **directory connection failure** errors.
2. Trace the dependency chain `ContextSource` → `LdapTemplate` → `LdapRepository` to locate the root cause.
3. Verify the starter, BOM, `spring.ldap.*` configuration, auto-configuration conditions, and package scanning scope.
4. Resolve `@Entry`, `@Id`, DN, `objectClass`, query method, and template bean name mapping errors.
5. Diagnose the LDAP server/bind/TLS/schema using safe read-only operations while preparing integration tests with a directory.

## 1. Understanding the Path of an LDAP Request

Spring Boot supports auto-configuration for LDAP. When the classpath and conditions match, Boot can create an `LdapContextSource` from `spring.ldap.*` properties along with `LdapTemplate`; Spring Data LDAP creates repository proxies to work with ODM objects.

```mermaid
flowchart TD
    A["Spring Boot: starter, BOM, auto-config"] --> B["ContextSource / LdapContextSource"]
    B --> C["LdapTemplate"]
    C --> D["Spring Data LDAP: LdapRepository proxy"]
    E["Repository scan + @Entry, @Id"] --> D
    D --> F["Service / Controller"]
    C --> G["LDAP directory: DN, schema, ACL"]
    B -. "provides LDAP context / bind on use" .-> G
```

- **`ContextSource`** is responsible for providing LDAP contexts (typically connections/binds). It holds the URL, base DN, bind identity, and authentication configuration.
- **`LdapTemplate`** calls `ContextSource` to perform search, lookup, bind, update, unbind, and resource cleanup.
- **`LdapRepository`** is a Spring Data LDAP interface; Spring initializes an implementation/proxy for CRUD and query methods based on domain mapping.

**Crucial point:** the `LdapContextSource` bean can be created successfully **before** the LDAP server is actually contacted. If the app calls `repository.findAll()` inside `@PostConstruct`, a network error occurs during startup and may be wrapped in `BeanCreationException`; in this case, the real root cause is still directory communication.

## 2. Reading Stack Traces Properly

Example:

```text
UnsatisfiedDependencyException: Error creating bean 'personService'
  Caused by: BeanCreationException: Error creating bean 'personRepository'
    Caused by: NoSuchBeanDefinitionException:
      No bean named 'ldapTemplate' available
```

Do not start by modifying the `PersonService` constructor. This is the outermost layer of an error chain: the repository needs a template named `ldapTemplate`, but Spring has not provided it. Extract the **deepest `Caused by`, bean name, and timing of failure**, then inspect each dependency layer.

| Symptom | Error Category | First Check |
| --- | --- | --- |
| `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError` | Missing or incompatible dependency | Starter, runtime classpath, Spring Boot BOM |
| `No qualifying bean of type 'ContextSource'` | Source bean not registered | Auto-configuration, `@SpringBootApplication`, manually declared bean |
| `Error creating bean with name 'contextSource'` | Source bean registered but failed to initialize | `Caused by`, property binding, TLS/SSL bundle, lifecycle |
| `No qualifying bean of type 'LdapTemplate'` | Template missing | `ContextSource`, auto-config conditions, manual config |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type | `@Primary`, `@Qualifier`, and template selection configuration |
| `No qualifying bean of type 'PersonRepository'` | Repository not discovered | Package scan, interface, and Spring Data LDAP starter |
| `Error creating bean with name 'personRepository'` | Proxy/ODM/query failure | `ldapTemplateRef`, `@Entry`, `@Id`, property name |
| `CommunicationException`, `AuthenticationException` | LDAP connection or bind | URL/port, firewall, TLS, bind account |
| `NameNotFoundException`, `SchemaViolationException` | DN, entry, or schema | Base DN, objectClass, attributes, and ACL |

## 3. Establishing a Minimal Baseline for Comparison

For a Spring Boot project using Maven and the Spring Boot parent/BOM, the standard dependency is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

For Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
}
```

Spring Boot manages Spring Data LDAP and Spring LDAP versions via the BOM. **Do not manually mix Spring Data LDAP/Spring LDAP versions across different major versions**. Having `spring-ldap-core` allows using `LdapTemplate`, but by itself it is not enough to declare Spring Data LDAP repositories if the repository/ODM modules are missing.

Example development LDAP connection configuration:

```yaml
spring:
  ldap:
    urls: "ldap://localhost:389"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

The placeholders require corresponding environment variables. Do not put production passwords in repositories, command-line arguments, or logs. When configuring profiles, confirm that `application-dev.yml`/`application-test.yml` is actually loaded and not overridden by another environment variable.

Meaning of the properties:

- `spring.ldap.urls` is the connection URL to the directory, requiring the correct scheme, hostname, port, and network access.
- `spring.ldap.base` is the DN suffix for relative LDAP operations. If `dc=example,dc=org` is set, a search base of `ou=people` corresponds to `ou=people,dc=example,dc=org`.
- `spring.ldap.username` is the bind identity; many directories use a full DN, though Active Directory may support other formats.
- `spring.ldap.password` provides the secret for the bind account.
- `spring.ldap.ssl.*` on supported Spring Boot branches is used for LDAPS and must be configured according to the exact running version.

### Checking Runtime Versions

```bash
mvn dependency:tree
```

Or:

```bash
./gradlew dependencyInsight --dependency spring-data-ldap --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ldap-core --configuration runtimeClasspath
```

Verify that the starter is active at runtime, not only declared in `testImplementation`, and that resolved versions match the BOM. On Windows, use `gradlew.bat` instead of `./gradlew`.

## 4. Unable to Create `ContextSource`

Typical message:

```text
Parameter 0 of constructor in ...PersonService
required a bean of type 'org.springframework.ldap.core.ContextSource'
that could not be found.
```

This **missing bean** message does not mean the LDAP server is down. Spring cannot find the corresponding Java object in the application context.

### Possible Causes

1. **Missing starter:** `spring-boot-starter-data-ldap` or `spring-ldap-core` has not been added to the runtime classpath.
2. **Auto-configuration did not run:** missing `@SpringBootApplication`/`@EnableAutoConfiguration`, classpath does not satisfy conditions, or LDAP auto-configuration is excluded.
3. **Custom `ContextSource` outside component scan:** the `@Configuration` class is not scanned or imported.
4. **A custom bean caused the default configuration to back off:** a custom source with wrong dependencies, lifecycle, or creation conditions.
5. **Multiple source beans:** the actual error is `NoUniqueBeanDefinitionException` instead of a missing bean; check candidate names and types.

### Diagnosing Auto-Configuration Conditions

Start the application with `--debug`:

```bash
mvn spring-boot:run -Dspring-boot.run.arguments=--debug
```

Or:

```bash
java -jar app.jar --debug
```

In the **Condition Evaluation Report**, search for LDAP-related configurations and check whether they are positive matches or negative matches. Common reasons include: missing class, a corresponding bean already exists, or auto-configuration was excluded. This identifies **why Spring did not create the bean** instead of repeatedly adding `@Bean` methods.

`--debug` only helps observe the Spring application; it does not test the LDAP network connection. Keep logs at the necessary level and do not log credentials or filters containing sensitive data.

## 5. Unable to Create `LdapTemplate`

Example:

```text
No qualifying bean of type 'org.springframework.ldap.core.LdapTemplate'
available: expected at least 1 bean
```

Check in order:

1. Is there already a valid `ContextSource` bean?
2. Is Spring Boot running LDAP template auto-configuration?
3. Is `LdapTemplate` defined in manual configuration outside package scan?
4. Are there multiple `ContextSource` beans and is the template constructor parameter receiving the wrong bean?
5. Is the repository looking for the default template named `ldapTemplate` while you created a template with a different name?

If you need to declare both beans manually because the project does not use auto-configuration, here is a JavaConfig example for a single LDAP endpoint:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class ManualLdapConfiguration {

    @Bean
    ContextSource contextSource(
            @Value("${spring.ldap.urls}") String url,
            @Value("${spring.ldap.base}") String base,
            @Value("${spring.ldap.username}") String bindDn,
            @Value("${spring.ldap.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean(name = "ldapTemplate")
    LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

This example is for **a single LDAP URL and simple bind**. When the `LdapContextSource` bean is managed by Spring, Spring handles lifecycle initialization for it; there is no need to call `afterPropertiesSet()` manually. To use LDAPS/StartTLS, referrals, or multiple endpoints, add the appropriate configuration.

In a standard Boot application, prefer letting auto-configuration create the beans. Unplanned addition of custom beans alongside it easily leads to duplicate beans, wrong bean selection, or losing SSL configuration that only applies to the auto-configured source.

## 6. Unable to Create Spring Data LDAP Repository

There are two completely different scenarios.

### 6.1. Spring Cannot Find the Repository Bean

```text
No qualifying bean of type
'com.example.directory.ldap.PersonRepository' available
```

Check the package scanning scope. Example valid structure:

```text
com.example.directory
├── DirectoryApplication.java      # @SpringBootApplication
├── ldap
│   ├── Person.java                # @Entry
│   └── PersonRepository.java      # LdapRepository<Person>
└── service
    └── PersonService.java
```

Having `@SpringBootApplication` in the root package `com.example.directory` allows auto-configuration to scan repositories and domain types in the default area. When repositories are outside this package tree, specify the exact location with `@EnableLdapRepositories`:

```java
package com.example.directory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@SpringBootApplication
@EnableLdapRepositories(basePackages = "com.acme.identity.ldap.repo")
public class DirectoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(DirectoryApplication.class, args);
    }
}
```

`com.acme.identity.ldap.repo` is an example name that must be replaced with the actual package path. Avoid overlapping scopes across multiple `@EnableLdapRepositories` annotations; if domain classes are outside the scan area, adjust domain/package scanning such as `@EntityScan` accordingly.

A Spring Data LDAP repository must be declared as an interface under this mechanism:

```java
package com.example.directory.ldap;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    Person findByUid(String uid);
}
```

In Spring Data LDAP, `LdapRepository` **takes only one type parameter**, the LDAP entity; the default ID type is `javax.naming.Name`. Do not mistakenly use `JpaRepository<Person, Long>`.

### 6.2. Repository Is Discovered but Proxy Creation Fails

Example:

```text
Error creating bean with name 'personRepository'
Caused by: PropertyReferenceException:
No property 'surnamee' found for type 'Person'
```

Fixing package scanning will not help here because Spring has already found the interface. Check:

- **Property names in methods:** `findBySurnamee` does not match the `surname` property on the Java class.
- **ODM annotations:** `@Entry`, `@Id`, and `@Attribute` must be imported from `org.springframework.ldap.odm.annotations`. JPA/Spring Data Commons `@Id` cannot replace LDAP ODM `@Id`.
- **DN/ID:** the ID field has type `javax.naming.Name`; do not default to a numeric primary key like in a relational database.
- **`objectClass` and schema:** required attributes such as `cn`, `sn` of `inetOrgPerson` and a valid DN must match the directory.
- **Template wiring:** does the repository find a template bean with the right name and type? See section 6.3.
- **Repository API support:** some `Pageable` and `Sort` patterns from JPA are not supported by Spring Data LDAP.

Example mapped entity:

```java
package com.example.directory.ldap;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public Person() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
}
```

`@Entry(base="ou=people")` here is a path relative to the base `dc=example,dc=org`. The names `cn`, `sn`, and `uid` must exist in the schema. Declaring the Java class does not automatically create the `ou=people` entry on the server; valid LDAP data is still required.

### 6.3. Repository Uses the Wrong Template

Spring Data LDAP defaults to selecting the template bean named **`ldapTemplate`**. When using a different template name or multiple directories, configure it explicitly:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
    basePackages = "com.example.directory.ldap",
    ldapTemplateRef = "peopleLdapTemplate"
)
public class PeopleRepositoryConfiguration {
    // Bean named peopleLdapTemplate must exist in the context.
}
```

Ensure the same repository is not registered a second time through another scan configuration. When injecting multiple sources/templates by type, use `@Qualifier` or `@Primary` explicitly; `ldapTemplateRef` is the way to select the bean **by name** for repositories.

## 7. Beans Exist but Connecting/Binding to the Directory Fails

The errors below typically appear when running `LdapTemplate.search(...)` or `repository.findByUid(...)`. If the application queries the directory during startup, they may also appear wrapped inside `BeanCreationException`.

| Java/LDAP Error | Primary Suspect | How to Check |
| --- | --- | --- |
| `ConnectException: Connection refused`, `CommunicationException` | Server not running, wrong host/port | DNS, TCP port, LDAP service |
| Timeout | Firewall, routing, slow server | Network between app host and directory |
| `AuthenticationException`, LDAP result code 49 | Bind DN/password, account, or policy | Verify bind identity with an LDAP tool |
| `SSLHandshakeException`, `PKIX path building failed` | Untrusted certificate/CA/hostname | Certificate chain and JVM trust material |
| `NameNotFoundException`, code 32 | Search base or entry DN does not exist | Review `spring.ldap.base` and relative DN |
| `NoPermissionException`, code 50 | ACL does not permit the operation | Bound account, read/write permissions |
| `SchemaViolationException`, code 65 | Missing or invalid `objectClass`/attribute | LDIF, schema, and `@Entry` mapping |
| `PartialResultException` | Referral or Active Directory specifics | Referral config, actual directory tree |

**Do not change Spring versions just because of bind, DN, or schema errors.** Those are responses from the LDAP server and must be diagnosed at the directory layer.

### Cross-Checking with an Independent LDAP Query

Using `ldapsearch` (OpenLDAP client) against a **test directory**:

```bash
ldapsearch -x \
  -H ldap://localhost:389 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  "(uid=lan)" dn cn sn objectClass
```

`-W` prompts for the password interactively so it is not exposed directly in the command. If the command outside Java also fails to connect or bind, fix the server, network, account, or ACL. If the LDAP client works while Java fails, inspect SSL trust material, profile configuration, base DN, and the `ContextSource` implementation.

For LDAPS, use `-H ldaps://host:636` and configure a trusted CA/truststore properly. StartTLS typically uses `ldap://` combined with `-ZZ` when supported by the server. Do not disable certificate validation as a temporary fix for production errors.

### Distinguishing LDAPS and StartTLS in Spring Boot 4.2

Spring Boot 4.2 supports `spring.ldap.ssl.bundle` or `spring.ldap.ssl.enabled` for the **auto-configured LDAPS context source**:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    ssl:
      bundle: "directory"
```

An SSL bundle named `directory` must be configured with the appropriate trust material elsewhere. This YAML snippet only illustrates the reference configuration; it is not a complete TLS configuration.

- If an SSL bundle is enabled with an `ldap://` URL, Spring Boot 4.2 **fails on startup**: bundles apply to `ldaps://`.
- StartTLS upgrades an `ldap://` connection and **is not configured via SSL bundle properties**. An appropriate authentication strategy is needed, such as `DefaultTlsDirContextAuthenticationStrategy`.
- If you create `ContextSource` manually, `spring.ldap.ssl.*` properties meant for the auto-configured source **do not apply automatically**; you must configure TLS on the custom bean.
- Verify the server certificate/hostname/trust chain and appropriate security level; do not use unencrypted LDAP for secret binds in production environments.

For Spring Boot 3.x, consult the exact reference page for the branch in use before applying new 4.x properties.

## 8. Inspecting the Bean List in a Running Application

If the context **starts successfully**, you can use a temporary diagnostic `ApplicationRunner`:

```java
import java.util.Arrays;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

@Configuration(proxyBeanMethods = false)
public class LdapBeansProbe {

    @Bean
    ApplicationRunner inspectLdapBeans(ApplicationContext context) {
        return args -> {
            System.out.println("ContextSource = " +
                Arrays.toString(context.getBeanNamesForType(ContextSource.class)));
            System.out.println("LdapTemplate = " +
                Arrays.toString(context.getBeanNamesForType(LdapTemplate.class)));
        };
    }
}
```

This probe helps observe bean names/types without querying the directory or printing credentials. If startup already fails, `ApplicationRunner` is not invoked; use the stack trace and `--debug` in section 4. Once troubleshooting is complete, remove the temporary probe.

In environments with Spring Boot Actuator, the `/actuator/beans` and `/actuator/conditions` endpoints also aid observation. Protect these endpoints and restrict access because they expose internal application structure.

## 9. Ordered Troubleshooting Methodology

```mermaid
flowchart TD
    A["LDAP / Spring runtime error"] --> B{"Did ApplicationContext start?"}
    B -->|No| C["Read deepest Caused by + --debug"]
    C --> D{"Error type?"}
    D -->|"Missing ContextSource"| E["Dependency + auto-config + custom config"]
    D -->|"Missing LdapTemplate"| F["ContextSource + template + bean name"]
    D -->|"Repository"| G["Package scan + ODM + query method + ldapTemplateRef"]
    B -->|Yes| H{"Do LDAP operations succeed?"}
    H -->|No| I["URL / TLS / bind / DN / schema / ACL"]
    H -->|Yes| J["Verify data and CRUD business logic"]
    E --> K["Fix root cause and re-verify"]
    F --> K
    G --> K
    I --> K
```

Practical workflow:

1. **Record the initial error:** bean name, class, deepest cause, and whether it occurred during startup or during search/bind.
2. **Check dependencies:** starter/BOM, no mixing of major versions, verify runtime classpath.
3. **Check auto-configuration:** `@SpringBootApplication`, active profiles, condition evaluation report, and exclusions.
4. **Check the bean chain:** `ContextSource` then `LdapTemplate` then repository; resolve missing/duplicate beans before touching the LDAP server.
5. **If repository fails:** check exact package, `LdapRepository<Person>`, ODM `@Entry`/`@Id`, `ldapTemplateRef`, and properties in derived queries.
6. **If beans are active:** inspect the directory with `ldapsearch`, base DN, filter, bind, certificates, and ACL/schema.
7. **Verify after fixing:** run a minimal read-only query, monitor real errors, remove temporary probes, and keep secrets out of logs.

Safe filter-based Java query:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class LdapSmokeCheck {

    public static List<String> findUid(LdapTemplate template, String uid) {
        return template.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attrs -> (String) attrs.get("uid").get()
        );
    }
}
```

`where("uid").is(uid)` safely builds the filter value; avoid concatenating `"(uid=" + uid + ")"` with user input. The search base `ou=people` assumes `spring.ldap.base=dc=example,dc=org`. If results are empty, re-check search base, scope, filter, read permissions, and sample data.

## 10. Three Real-World Cases for Diagnostic Practice

### Case A — Moving a Package Causes the Repository to Disappear

`PersonService` remains in `com.example.app`, while `PersonRepository` is moved to `com.acme.identity.repo`. The application reports `PersonRepository` is missing, while `LdapTemplate` still exists.

**Resolution:** adjust `@EnableLdapRepositories` scope or move the repository back into the scanned area. If the domain entity is also outside the scan area, adjust model scanning. Do not change the LDAP password: no LDAP operation has taken place yet.

### Case B — Two LDAP Servers, Multiple `ContextSource` Beans

The application adds a second source for another directory; the template or service constructor reports multiple candidates. Alternatively, the repository initializes but queries the wrong server.

**Resolution:** use descriptive bean names, `@Qualifier`/`@Primary` for injection by type, and `ldapTemplateRef` for repositories; ensure each repository package is registered only once.

### Case C — Startup Succeeds, `findByUid` Throws an Error When Called

`ContextSource`, `LdapTemplate`, and `PersonRepository` all exist. The first call hits `AuthenticationException` or `NameNotFoundException`.

**Resolution:** verify the bind DN/password or search DN; if `spring.ldap.base` is set and the full base is also placed in `@Entry`/query, fix the relative DN to avoid duplicating the base. Compare the same query with `ldapsearch` and check ACL/schema before changing dependencies.

## 11. Testing with Embedded LDAP and Real Directories

To verify wiring/mapping without affecting enterprise LDAP, Spring Boot can run UnboundID embedded LDAP for integration tests. Maven example (test scope):

```xml
<dependency>
    <groupId>com.unboundid</groupId>
    <artifactId>unboundid-ldapsdk</artifactId>
    <scope>test</scope>
</dependency>
```

Example `application-test.yml`:

```yaml
spring:
  ldap:
    embedded:
      base-dn: "dc=example,dc=org"
      ldif: "classpath:test-users.ldif"
    base: "dc=example,dc=org"
```

The `test-users.ldif` file must be prepared separately in the **test project** with the root/OU entries and valid `inetOrgPerson` entries. This is a configuration illustration and is not enough to run tests if the LDIF file does not exist yet.

Verify at two layers:

- **Spring layer:** `ContextSource`, `LdapTemplate`, and `PersonRepository` can be injected; query methods compile and create proxies properly.
- **Directory layer:** sample `uid` is found; DN, `objectClass`, and attributes match the schema; test CRUD with an account that has permissions in the test directory.

With embedded LDAP, Spring Boot may assign a random port and override client URL/credentials with the embedded server details; therefore, embedded test results **do not replace** testing LDAPS, TLS, ACLs, referrals, and schemas of a real LDAP server.

## 12. Diagnostic Completion Checklist

- [ ] Read the final `Caused by`, identified whether the error is a missing bean, duplicate bean, bean creation failure, or directory communication issue.
- [ ] Checked `spring-boot-starter-data-ldap`, BOM, and runtime classpath.
- [ ] Checked auto-configuration, active profiles, and exclusions using `--debug`.
- [ ] Confirmed `ContextSource` and `LdapTemplate` have the right count/type/name; if multiple beans exist, explicitly selected the appropriate one.
- [ ] Verified repository package, `LdapRepository<Entity>`, `@Entry`, ODM `@Id` of type `javax.naming.Name`, and `ldapTemplateRef`.
- [ ] Checked query method names, relative/base DNs, `objectClass`, schema, and LDAP permissions.
- [ ] Verified URL/bind/TLS with a safe read-only query.
- [ ] Kept credentials and sensitive directory data out of logs; removed debug probes after fixing.
- [ ] Tested wiring and LDAP behavior independently against a test directory.

## Official Documentation

- [Spring Boot — LDAP: Connections, ContextSource, LdapTemplate, Repositories, and LDAPS](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [Spring Boot — Auto-configuration and Condition Evaluation Report](https://docs.spring.io/spring-boot/reference/using/auto-configuration.html)
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Data LDAP — Configuration and ODM](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP — EnableLdapRepositories API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html)
- [Spring LDAP — ContextSource / LdapTemplate Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
