# Choosing Compatible Spring Boot, Spring Data LDAP, and Spring LDAP Versions

> **Chapter:** Setup  
> **Scope:** SPRING_DATA_LDAP — accessing an LDAP directory service with Spring Data LDAP repositories, mapping hierarchical entries to Java objects, and using Spring LDAP when lower-level operations are needed.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of **Spring Boot**, **Spring Data LDAP**, and **Spring LDAP** in a Java application.
2. Choose a compatible version set based on the **Spring Boot dependency management/BOM**, instead of manually combining independent versions.
3. Configure Maven or Gradle to use `spring-boot-starter-data-ldap` and verify the versions actually resolved.
4. Recognize the risks of mixing **major versions**, prepare an LDAP environment, and distinguish dependency errors from connection, bind, or schema errors.

## 1. How Do the Three Components Work Together?

LDAP (Lightweight Directory Access Protocol) provides access to an entry tree in a directory such as OpenLDAP or Active Directory. Each entry is identified by a **DN** (*Distinguished Name*), contains attributes, and is constrained by `objectClass` and a schema. An application commonly needs to look up accounts by `uid` or `mail`, read DNs, modify attributes, and control access permissions.

| Component | Primary Responsibility | Common APIs / Capabilities |
| --- | --- | --- |
| **Spring Boot** | Bootstraps the application, auto-configures `ContextSource`, `LdapTemplate`, and repositories when matching dependencies are present; manages library versions via BOM | `spring-boot-starter-data-ldap`, `spring.ldap.*` |
| **Spring Data LDAP** | Maps LDAP entries to Java objects and provides the repository model for searching, saving, updating, and deleting | `@Entry`, `@Id`, `@Attribute`, `LdapRepository` |
| **Spring LDAP** | Provides the lower-level LDAP operations layer: connecting/binding, searching by filter, reading/writing entries, handling DNs | `LdapTemplate`, `LdapContextSource`, `LdapQuery` |

Typical dependency flow:

```mermaid
flowchart TD
    A["Spring Boot Application"] --> B["Spring Data LDAP: repositories and entry mapping"]
    B --> C["Spring LDAP: LdapTemplate / ContextSource"]
    C --> D["LDAP directory: DN, objectClass, schema"]
    E["Spring Boot BOM / dependency management"] -. "selects version" .-> B
    E -. "selects version" .-> C
```

**Key takeaway:** Spring Data LDAP builds on top of Spring LDAP's mechanisms; Spring Boot selects matching versions for both. The **LDAP server** version and the **Spring LDAP library** version are two separate concepts: the server must support the protocol, schema, and security mechanisms you need, but it does not need to have the "same version number" as the Java library.

## 2. Why Shouldn't You Pick the Three Versions Independently?

Each Spring Boot branch is tested and released with a specific set of Spring Framework, Spring Data, and Spring LDAP versions. If you add `spring-data-ldap:4.x` to a project still running Spring Boot 3.5 and Spring Framework 6.x, the application may encounter missing class/method errors due to underlying API differences. Likewise, forcing `spring-ldap-core` onto a different major version can break the consistency of the dependency tree.

Practical rules:

- **Choose the Spring Boot version first**, considering Java requirements, maintenance window, build plugins, and the project's upgrade readiness.
- Use the **Spring Boot parent/BOM** to manage Spring Data and Spring LDAP dependencies. Declare starters **without specifying an explicit version**.
- When you need to verify the version set, check the **Managed Dependency Coordinates** page for your exact Spring Boot branch and your project's dependency tree output.
- Override the BOM only when you have a specific requirement, have read the release notes, and have run compatibility tests. Prefer upgrading to a patch release within the same Boot branch before considering overriding individual libraries.

### Version Set Reference Table

Examples of version sets published in Spring Boot's dependency management documentation at the time of writing (**26/11/2026**):

| Spring Boot | `org.springframework.data:spring-data-ldap` | `org.springframework.ldap:spring-ldap-core` | Notes |
| --- | --- | --- | --- |
| **4.2.0** | **4.2.0** | **4.2.0** | Example for a new project using the Boot 4.2 branch |
| **4.1.3** | **4.1.3** | **4.1.3** | Another aligned set on Boot 4.x |
| **3.5.16** | **3.5.13** | **3.3.8** | Example for an application staying on Boot 3.5 |

The numbers above are **snapshots at specific patch releases**, not a rule that "every artifact always has the same version." For instance, with Boot 3.5.16, the three artifacts have three different version numbers yet still belong to the Boot-managed set. When reading this lesson at another time, look up the exact dependency page for the Boot version you plan to install.

Reference documentation: [Boot 4.2](https://docs.spring.io/spring-boot/4.2/appendix/dependency-versions/coordinates.html), [Boot 4.1](https://docs.spring.io/spring-boot/4.1/appendix/dependency-versions/coordinates.html), [Boot 3.5](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html).

### Distinguishing "Major Version Alignment" from "Managed by the BOM"

A rough rule of thumb is:

- **Boot 3.5.x → Spring Data LDAP 3.5.x → Spring LDAP 3.3.x**.
- **Boot 4.1.x → Spring Data LDAP 4.1.x → Spring LDAP 4.1.x**.
- **Boot 4.2.x → Spring Data LDAP 4.2.x → Spring LDAP 4.2.x**.

However, relying solely on major/minor numbers is not enough to conclude that every patch combination has been tested together. **The final source of truth is the BOM for your exact Boot version and the resolved dependency tree**, not guessing from version names.

## 3. Process for Selecting Versions for a Project

### Step 1 — Identify the Existing Platform

Check your JDK, current Spring Boot version, build tool (Maven/Gradle), other Spring libraries, and deployment requirements. Spring Boot **4.2.0 requires Java 17 at minimum**; the example below uses **Java 21** as a project choice, not as a mandatory minimum.

If a project is running stably on Boot 3.5, you can add Spring Data LDAP from the same branch without upgrading the entire application to Boot 4 yet. A major version migration requires evaluating changes across Spring Framework, Spring Security, APIs, and related libraries.

### Step 2 — Determine the Required LDAP API Level

| Need | Recommendation |
| --- | --- |
| Mapping entries to Java objects, repository CRUD, attribute-based queries | Use `spring-boot-starter-data-ldap` |
| Complex queries/filters, DN manipulation, or direct LDAP APIs | Use Spring LDAP's `LdapTemplate` (the Data LDAP starter also provides this foundation) |
| Accessing LDAP only with Spring LDAP, without repositories | You can use the corresponding Spring LDAP dependency and appropriate configuration; check the starter support for your chosen Boot branch |
| Authenticating users against LDAP via Spring Security | Also check the appropriate **Spring Security LDAP** dependency and configuration; this capability is separate from data repositories |

`spring-boot-starter-data-ldap` is the standard choice for the scope of this course because learners will practice **repositories**, **entry mapping**, and calling **`LdapTemplate`** when needed.

### Step 3 — Look Up the BOM, Don't Guess Library Versions

After selecting Boot 4.2.0, look up the following coordinates on that version's Managed Dependency Coordinates page:

- `org.springframework.data:spring-data-ldap`
- `org.springframework.data:spring-data-commons`
- `org.springframework.ldap:spring-ldap-core`
- `org.springframework.ldap:spring-ldap-odm` (if used)

Do not declare all four manually just because they appear in the BOM. The starter pulls in the required modules through transitive dependencies.

### Step 4 — Verify in the Actual Project

Run the command to inspect resolved dependencies and cross-check them against the BOM. If there is a conflict or an unexpected version, inspect direct dependencies, other BOMs, dependency management plugins, and version overrides.

## 4. Maven Example: Let Spring Boot Choose the Versions

The following template creates a **Spring Boot 4.2.0 + Java 21** project using Spring Data LDAP. The versions of Spring Data LDAP and Spring LDAP are managed by `spring-boot-starter-parent`.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>ldap-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-ldap</artifactId>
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

**Why is there no `<version>` on the starter?** The Spring Boot parent already provides version management for related dependencies. Adding explicit versions for `spring-data-ldap` or `spring-ldap-core` here would defeat the benefit of synchronized dependency management.

If the project cannot inherit from `spring-boot-starter-parent`, you can import the `spring-boot-dependencies` BOM into Maven's `<dependencyManagement>`; in that case, the build plugin must be configured separately. Do not both inherit the parent and import the BOM again without a reason.

### Verifying with Maven

```bash
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-ldap,org.springframework.ldap:spring-ldap-core
```

With the example POM, you should see `spring-data-ldap:4.2.0` and `spring-ldap-core:4.2.0` in the dependency tree. If the Boot patch version changes, **the output should match the BOM of the Boot version in use**, not necessarily 4.2.0.

When you want to inspect all related modules:

```bash
mvn dependency:tree
```

## 5. Gradle Example: Same Principles, Different Syntax

`build.gradle` (Groovy DSL), assuming a Gradle version that meets Spring Boot 4.2's requirements:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

The Spring Boot plugin combined with the dependency management plugin applies the corresponding BOM. Another option is to use Gradle's `platform(...)` capability to import the BOM; in either approach, manage versions centrally and avoid re-declaring versions for Spring Data LDAP/Spring LDAP.

Verify dependency resolution:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-ldap --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ldap-core --configuration runtimeClasspath
```

On Windows, you can run `gradlew.bat` instead of `./gradlew`. `dependencyInsight` is useful when you need to find out why a particular library version was selected or replaced by another version constraint.

## 6. Checking LDAP Connectivity After Choosing Dependencies

Picking the right versions **is not enough for the application to connect to a directory**. You also need the URL, bind account (if required by the directory), base DN, schema, and access permissions. Example development configuration for a private directory:

```yaml
spring:
  ldap:
    urls: "ldap://localhost:389"
    base: "dc=example,dc=org"
    username: "cn=app-reader,ou=service,dc=example,dc=org"
    password: "change-me-for-local-development-only"
```

This sample only illustrates property names; `localhost:389` must be replaced with the actual LDAP server. Never commit passwords into a repository or production configuration files. You can use environment variables or a secret manager to supply bind credentials.

In real environments, use **LDAPS or StartTLS** according to the directory's capabilities, verify the server certificate, and grant least-privilege permissions to the bind account. Java/Spring version numbers do not substitute for TLS, authorization, or schema validation.

When using Spring Boot and the appropriate starter, Boot can auto-configure `LdapContextSource` and `LdapTemplate`, as well as scan packages for repositories. The following concepts are central to upcoming hands-on lessons:

- **DN** uniquely identifies an entry's location in the tree, for example `uid=linh,ou=people,dc=example,dc=org`.
- **`objectClass` and schema** define valid/required attributes; schema errors are not dependency incompatibility errors.
- **Filters** must be built or escaped safely rather than concatenating user input directly into an LDAP string.

### Quick Testing Without Depending on a Corporate Directory

When isolated testing is needed, Spring Boot supports embedded UnboundID LDAP. Add the following dependency in Maven:

```xml
<dependency>
    <groupId>com.unboundid</groupId>
    <artifactId>unboundid-ldapsdk</artifactId>
    <scope>test</scope>
</dependency>
```

Then configure a test profile with a base DN, for example:

```yaml
spring:
  ldap:
    embedded:
      base-dn: "dc=example,dc=org"
```

Add test LDIF data and `spring.ldap.embedded.ldif` when tests need sample entries. If you want to run the embedded server in tests, avoid keeping a real LDAP URL configuration in the same profile, as that can cause the application to connect to the wrong server. CRUD tests must also ensure sample entries conform to the schema and the test account has write permissions.

## 7. Identify the Right Error Type Before Changing Versions

| Symptom | Cause to Check First | How to Diagnose |
| --- | --- | --- |
| `NoSuchMethodError`, `ClassNotFoundException`, or bean creation failure due to Spring APIs | Mixing major versions or overridden dependencies | Check `dependency:tree` / `dependencyInsight` and compare against the BOM |
| Cannot create repository or `LdapRepository` not found | Missing starter, wrong package scan, repository configuration | Check the starter and `@EnableLdapRepositories` if needed |
| `CommunicationException`, connection refused, or timeout | URL/port, DNS, firewall, server not running, TLS | Verify endpoint, port, and certificates |
| `AuthenticationException` on bind | Wrong DN/password, bind mechanism, or permissions | Check account credentials and directory configuration |
| `NameNotFoundException` or empty search results | Wrong base DN, search base, filter, or entry tree | Verify the full DN and search scope |
| `objectClass`/schema error or failure to save entry | Missing required attribute, schema/permission violation | Check LDIF, schema, and directory ACLs |

An LDAP error such as "DN not found" is usually fixed by correcting configuration or data. **Do not upgrade Spring LDAP on your own** if the dependency tree already matches the BOM and the real problem is connection, credentials, or schema.

## 8. Decision Scenarios

**Scenario A — Application currently runs on Boot 3.5.16 and needs LDAP repositories added.**  
Keep the Boot 3.5.16 parent/BOM and add `spring-boot-starter-data-ldap` without a version. When checking the dependency tree, expect Spring Data LDAP 3.5.13 and Spring LDAP 3.3.8. Do not directly add Spring Data LDAP 4.2 just because it is newer.

**Scenario B — New project with Java 21; the team chooses Boot 4.2.0.**  
Use the matching starter from the Boot 4.2.0 BOM. After resolution, confirm Spring Data LDAP 4.2.0 and Spring LDAP 4.2.0. Only then proceed to configure the LDAP server, entry mapping, and repositories.

**Scenario C — Need a security fix resolved in a newer Spring LDAP version.**  
First check whether a Spring Boot patch release on the same branch already manages the fixed version. If you must override directly, read the release notes and verify all related APIs, the dependency tree, integration tests with the directory, and TLS before deploying. Do not assume from a single version number that the whole set is compatible.

## 9. Self-Check Exercises

1. For a project using Spring Boot 3.5.16, should you manually set `spring-data-ldap:4.2.0`? Why or why not?
2. In Maven, which command shows which version `spring-ldap-core` resolves to?
3. If the dependency tree matches the BOM but the application throws `AuthenticationException`, what should you check first?
4. When choosing Boot 4.2.0 and Java 21, why doesn't `spring-boot-starter-data-ldap` need a declared version?

**Suggested Answers:** (1) No; let the Boot 3.5 BOM decide because mixing major versions easily causes API conflicts. (2) Use `mvn dependency:tree`, optionally filtered by `spring-ldap-core`. (3) Check the bind DN, password, authentication mechanism, account, and directory; this is not evidence of a version mismatch. (4) The Boot parent/BOM manages the starter version along with the Spring Data/Spring LDAP dependencies.

## 10. Checklist Before Writing Repositories

- [ ] Selected a **specific Spring Boot version** compatible with your JDK and build tool.
- [ ] Used `spring-boot-starter-data-ldap` and configured a valid parent/BOM.
- [ ] Did not manually pin versions for Spring Data LDAP/Spring LDAP without a verified reason.
- [ ] Checked the dependency tree and cross-referenced versions against **Managed Dependency Coordinates**.
- [ ] Identified the LDAP server, base DN, `objectClass`, schema, bind permissions, and secure connection method.
- [ ] Prepared a test directory or embedded LDAP for independent testing.

## Official Documentation

- [Spring Boot 4.2 — LDAP, auto-configuration, repositories, and embedded LDAP](https://docs.spring.io/spring-boot/4.2/reference/data/nosql.html)
- [Spring Boot 4.2 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/4.2/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.1 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/4.1/appendix/dependency-versions/coordinates.html)
- [Spring Boot 3.5 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/4.2/system-requirements.html)
- [Spring Data LDAP — Dependency Management with Spring Boot](https://docs.spring.io/spring-data/ldap/reference/data-commons/dependencies.html)
- [Spring LDAP — Getting Spring LDAP](https://docs.spring.io/spring-ldap/reference/getting-spring-ldap.html)
