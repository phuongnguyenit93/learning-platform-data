# Declaring Dependencies with Gradle or Maven

To use **Spring Data LDAP** in a Java application, you first need to declare the right libraries in your build system. Dependency selection determines whether your project can use **LdapRepository** to work with LDAP entries, **LdapTemplate** to build detailed queries, and whether it has the right tooling for testing against an LDAP directory.

This lesson walks through **Maven** and **Gradle** configuration for the Spring Data LDAP curriculum, explaining which dependencies are required, how versions are managed, how the library choices differ, and how to verify the classpath before writing CRUD logic, DN/objectClass mappings, or filters. The examples use **Spring Boot 4.2.0** and **Java 21** for a consistent configuration set. When working on an existing project, keep the Spring Boot version already chosen by the project and use its corresponding BOM; do not upgrade on your own just to copy an example.

## 1. Which Library Layers Does Spring Data LDAP Need?

Spring Data LDAP is not an LDAP server. It provides Java APIs to access an LDAP directory, while a server such as OpenLDAP or Active Directory stores the data and enforces schemas, objectClasses, and access permissions.

~~~mermaid
flowchart TD
  A["Application / service code"] --> B["Spring Data LDAP: LdapRepository, mapping"]
  B --> C["Spring LDAP: LdapTemplate, ContextSource"]
  C --> D["JNDI / LDAP provider in the JDK"]
  D --> E[("LDAP server: DN, entry, schema, ACL")]
  F["spring-boot-starter-data-ldap"] -. "Bundles libraries and assists configuration" .-> B
  F -.-> C
~~~

| Dependency / Component | Role | When Needed |
| --- | --- | --- |
| **org.springframework.boot:spring-boot-starter-data-ldap** | Spring Boot starter for Spring Data LDAP; pulls in the appropriate components to use repositories and LDAP integration | **Default choice** for a Spring Boot application learning the repository model |
| **org.springframework.data:spring-data-ldap** | Spring Data LDAP library: repository abstraction, support for binding domain models to entries | When configuring Spring Data LDAP manually without a starter |
| **org.springframework.ldap:spring-ldap-core** | Spring LDAP: LdapTemplate, ContextSource, LDAP query APIs, and other LDAP operations | When accessing LDAP solely via template, or when configuring without a starter |
| **java.naming** (JDK) | Contains JNDI: DirContext, LdapContext, Name, LdapName | Part of the JDK; **do not** add via Maven/Gradle |
| **org.springframework.boot:spring-boot-starter-data-ldap-test** | Provides Spring Data LDAP test support in Spring Boot 4 | Used in **test scope** when testing repositories/LDAP |
| **com.unboundid:unboundid-ldapsdk** | Embedded in-memory LDAP server for testing | Used in **test scope**, avoiding dependency on a shared LDAP server |

**Library selection rule:** If the goal is to use **LdapRepository**, prefer the **spring-boot-starter-data-ldap** starter. If you only use **LdapTemplate**, you can use Spring Boot 4's **spring-boot-starter-ldap**, or declare **spring-ldap-core** according to an appropriate configuration model. If you already use the Data LDAP starter, **there is no need to redundantly declare** spring-data-ldap and spring-ldap-core just to have them on the classpath.

Spring Data LDAP differs from **Spring Data JPA**. LDAP stores entries with hierarchical DNs and schema-defined objectClasses; JPA works with entities in a relational database. You do not need to add **spring-boot-starter-data-jpa** or a JDBC driver to query pure LDAP.

## 2. Checking Prerequisites Before Declaring Dependencies

For the **Spring Boot 4.2.0** examples, the build environment must satisfy:

- **JDK 17 or higher**; this lesson uses **JDK 21** via a Maven property or Gradle toolchain.
- **Maven 3.6.3 or higher** if choosing Maven.
- **Gradle 8.14 or higher in the 8.x branch**, or **Gradle 9.x** if choosing Gradle.
- Connectivity to an artifact repository, typically **Maven Central**, to download dependencies.

Quick check:

~~~bash
java -version
mvn -version
gradle --version
~~~

Typically, a project already includes a **Maven Wrapper** (`mvnw`, `mvnw.cmd`) or **Gradle Wrapper** (`gradlew`, `gradlew.bat`). Prefer the repository's wrapper so all development machines share the same tool version. On Windows, use **mvnw.cmd** or **gradlew.bat** accordingly; the example commands below are written for a Unix shell.

If your system runs **Spring Boot 3.x**, choose the Java, Gradle/Maven, and Spring Data version set compatible with that branch. Do not mix a Boot 4.x starter into a Boot 3.x project just because the Maven coordinates look similar.

## 3. Maven: Complete pom.xml Example

In a Maven project using Spring Boot, **spring-boot-starter-parent** provides plugin configuration and dependency management from the Spring Boot BOM. That allows dependencies managed by the BOM to omit their own **version** tag.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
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

    <groupId>org.example</groupId>
    <artifactId>ldap-learning</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <name>ldap-learning</name>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <!-- Spring Data LDAP repository + Spring LDAP integration -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-ldap</artifactId>
        </dependency>

        <!-- General testing library suite (JUnit Jupiter, AssertJ, Mockito...) -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>

        <!-- Support for @DataLdapTest and Spring Boot 4 LDAP test configuration -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-ldap-test</artifactId>
            <scope>test</scope>
        </dependency>

        <!-- Embedded LDAP server for integration testing -->
        <dependency>
            <groupId>com.unboundid</groupId>
            <artifactId>unboundid-ldapsdk</artifactId>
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
~~~

### 3.1. Analyzing the Key Parts

| POM Element | Purpose |
| --- | --- |
| **parent: spring-boot-starter-parent** | Provides dependency/plugin management and build defaults for Spring Boot |
| **java.version** | Specifies the Java version used to compile the project |
| **spring-boot-starter-data-ldap** | Primary dependency for working with LDAP repositories |
| **spring-boot-starter-test** | Supports unit tests and common Spring Boot testing needs |
| **spring-boot-starter-data-ldap-test** | Adds Spring Data LDAP test configuration and utilities |
| **unboundid-ldapsdk** | Provides an embedded LDAP server in the test environment |
| **spring-boot-maven-plugin** | Supports Spring Boot build/run tasks; not an LDAP driver |

Maven automatically downloads the **transitive dependencies** published by the starter. For example, Spring Data LDAP repository interfaces and the LdapTemplate API come from different artifacts, yet typically you only need to declare one Data LDAP starter at the application level.

### 3.2. When the Project Has Its Own Parent

Some organizations use an internal parent POM and cannot change the parent to **spring-boot-starter-parent**. In that case, you can manage versions via the BOM:

~~~xml
<properties>
    <spring-boot.version>4.2.0</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
</dependencies>
~~~

This is a configuration snippet **placed inside an existing POM**, not a standalone pom.xml file. The BOM manages **dependency versions**, but it does not replace all the plugin configuration and build defaults provided by **spring-boot-starter-parent**. If you do not use the Boot parent, you must separately manage the versions and configuration of required Maven plugins.

### 3.3. Verifying Maven Dependencies

From the directory containing pom.xml:

~~~bash
./mvnw -q -DskipTests compile
./mvnw dependency:tree -Dincludes=org.springframework.boot,org.springframework.data,org.springframework.ldap,com.unboundid
./mvnw test
~~~

On Windows you can use **mvnw.cmd**. When inspecting the dependency tree, verify that the **spring-boot-starter-data-ldap** starter is present and that **spring-data-ldap** and **spring-ldap-core** resolve under the same version management. **unboundid-ldapsdk** is only needed on the test classpath; there is no reason to ship an embedded LDAP server in production runtime.

## 4. Gradle Groovy DSL: build.gradle

If the project uses **Gradle** with a **build.gradle** file, you can declare dependencies as follows:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'org.example'
version = '0.0.1-SNAPSHOT'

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
    testImplementation 'org.springframework.boot:spring-boot-starter-data-ldap-test'
    testImplementation 'com.unboundid:unboundid-ldapsdk'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

**implementation** declares libraries used by main code, while **testImplementation** adds libraries only to the test classpath. The **io.spring.dependency-management** Gradle plugin works alongside the Spring Boot plugin to import the corresponding BOM, letting you omit versions on managed dependencies.

The **settings.gradle** file can contain:

~~~groovy
rootProject.name = 'ldap-learning'
~~~

If the project prefers to use Gradle's native BOM support without applying the **io.spring.dependency-management** plugin, the alternative configuration is:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform(org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES)
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'

    testImplementation platform(org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES)
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-data-ldap-test'
    testImplementation 'com.unboundid:unboundid-ldapsdk'
}
~~~

These two dependency management approaches are **two independent alternatives**; there is no need to combine both in the same setup. In multi-module projects, apply the BOM to the modules containing the relevant dependencies or use a centralized shared build configuration.

## 5. Gradle Kotlin DSL: build.gradle.kts

A Gradle Kotlin DSL project uses Kotlin function-call syntax with parentheses and double-quoted strings:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "4.2.0"
    id("io.spring.dependency-management") version "1.1.7"
}

group = "org.example"
version = "0.0.1-SNAPSHOT"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-starter-data-ldap-test")
    testImplementation("com.unboundid:unboundid-ldapsdk")
}

tasks.test {
    useJUnitPlatform()
}
~~~

In **settings.gradle.kts**, declare:

~~~kotlin
rootProject.name = "ldap-learning"
~~~

Do not mix Groovy syntax from **build.gradle** (for example `implementation 'group:artifact'`) into **build.gradle.kts**, because Kotlin DSL requires function-call syntax such as `implementation("group:artifact")`.

### 5.1. Verifying the Gradle Classpath

~~~bash
./gradlew compileJava
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-data-ldap --configuration runtimeClasspath
./gradlew test
~~~

On Windows, use **gradlew.bat**. The **dependencyInsight** command is useful when a library is pulled in by multiple dependencies and you want to see which version was chosen and along which path.

## 6. Between Starter, Core, and Security: Choosing the Right Dependency

A common mistake is adding a library simply because its name contains "LDAP" without matching the actual business requirement.

| Requirement | What to Declare | Why |
| --- | --- | --- |
| Repositories and entry mapping with **@Entry**, **@Attribute**, **@Id** | **spring-boot-starter-data-ldap** | Provides Spring Data LDAP together with the appropriate connection layer |
| Only reading/modifying attributes with **LdapTemplate** in Spring Boot 4 | **spring-boot-starter-ldap** | Suitable when not using repositories |
| Configuring Spring LDAP without a Spring Boot starter | **spring-ldap-core** and required components | Manually configure ContextSource, LdapTemplate, and dependency management |
| Authenticating application accounts against LDAP via Spring Security | **spring-security-ldap** and appropriate Spring Security configuration | This is an authentication/authorization concern, not automatically handled by the Data LDAP starter |
| Testing repositories on an embedded LDAP server | **spring-boot-starter-data-ldap-test** and **unboundid-ldapsdk** | Creates an integration environment with a real directory, DNs, schemas, and filters |
| Mapping JPA entities to a relational database | **spring-boot-starter-data-jpa** | Does not replace Spring Data LDAP |

In Spring Boot 4.x, **spring-boot-starter-ldap** and **spring-boot-starter-data-ldap** are two distinct choices. Do not assume that a starter containing only LDAP core includes Spring Data repositories. Likewise, **spring-security-ldap** does not enable LDAP authentication on its own without configuring the security mechanism.

### 6.1. Spring Security LDAP Dependency Example, When Actually Needed

In Maven, add inside the **dependencies** block of a POM whose versions are managed by Spring Boot:

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-ldap</artifactId>
</dependency>
~~~

Or with Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.security:spring-security-ldap'
}
~~~

Depending on your web authentication and HTTP security needs, the project may also require the corresponding Spring Security starter. Simply adding **spring-security-ldap** does not create a login endpoint, define a user search, or grant any permissions in OpenLDAP.

## 7. After Adding Dependencies, What Does Spring Boot Auto-Configure?

When the Data LDAP starter is on the classpath, Spring Boot can auto-configure **LdapContextSource**, **LdapTemplate**, and detect **LDAP repositories** through auto-configuration and component scanning. The application still must provide the **endpoint**, **base DN**, and authentication details for the real directory.

Example **src/main/resources/application.yml**:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=reader,ou=services,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
~~~

Here:

- **urls** specifies the LDAP server and connection protocol; **ldaps://** requires active TLS and appropriate trust material.
- **base** is the suffix/base DN from which the library computes relative DNs. For example, if base is **dc=example,dc=org**, queries for employees typically only need **ou=people**.
- **username** is the DN of the account used to **bind**, not the user ID of the caller invoking an API.
- **password** is read from the **LDAP_BIND_PASSWORD** environment variable, avoiding committing real passwords to source control.

This configuration alone does not prove LDAP connectivity will succeed: the LDAP server must be running, its certificate trusted by the JVM, the bind account valid, entries compliant with the schema, and ACL permissions sufficient. **Do not disable certificate verification** when testing LDAPS connections; configure an appropriate CA/truststore or SSL bundle for your Boot version and environment.

### 7.1. Quick Check of Classes on the Classpath

After compiling, the following imports should be recognized by your IDE/JDK:

~~~java
import javax.naming.Name; // JNDI included in the JDK
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.data.ldap.repository.LdapRepository;
~~~

**@Id** for an LDAP entry in this example is **org.springframework.ldap.odm.annotations.Id**, not **org.springframework.data.annotation.Id** from some other Spring Data modules. This is an easy detail to get wrong when an IDE auto-suggests imports.

An entity example illustrating the goal of these dependencies:

~~~java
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

    // Constructors and getters/setters omitted.
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    Optional<Person> findByUid(String uid);
}
~~~

With Spring Boot, repositories are discovered via default package scanning if placed properly in the project. You can customize scanning with **@EnableLdapRepositories** when needed. The code above only illustrates the APIs provided by the dependencies; running real queries requires a Spring Boot application class, a directory with matching data, and connection configuration.

## 8. Dependencies for Integration Testing with an LDAP Directory

Testing LDAP is not just testing Java logic. A query or a **save(...)** call also depends on DN structure, schema rules, **objectClass**, LDAP filters, and ACL permissions.

### 8.1. Why Should UnboundID Be on the Test Classpath?

Spring Boot supports the **UnboundID** embedded LDAP server. When this dependency is present in the test environment and **spring.ldap.embedded.base-dn** is configured appropriately, tests can execute operations against a temporary directory without needing a real LDAP account.

Example **src/test/resources/application.yml**:

~~~yaml
spring:
  ldap:
    base: "dc=example,dc=org"
    embedded:
      base-dn: "dc=example,dc=org"
      ldif: "classpath:ldap-test.ldif"
~~~

Create **src/test/resources/ldap-test.ldif** in your practice project:

~~~ldif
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
~~~

When setting **base-dn** to match the suffix of your sample data, check how the embedded server initializes in your version: the base entry may already be created by configuration, so the LDIF file may need adjustment to avoid **entryAlreadyExists** if the environment already creates the root entry. The goal is to ensure the data and base DN align with how Spring Boot initializes UnboundID.

With Spring Boot 4.x, data-slice tests use **@DataLdapTest** with the following import:

~~~java
import org.springframework.boot.data.ldap.test.autoconfigure.DataLdapTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.ldap.core.LdapTemplate;
import static org.assertj.core.api.Assertions.assertThat;

@DataLdapTest
class PersonDirectoryTest {
    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void contextHasLdapTemplate() {
        assertThat(ldapTemplate).isNotNull();
    }
}
~~~

This is a minimal **wiring/auto-configuration** check; it does not yet prove that queries and mappings are correct. Complete tests should query the loaded entries and verify DNs, attributes, schemas, and ACL behavior using an appropriate server. OpenLDAP and UnboundID ACLs are not completely identical, so OpenLDAP-specific ACL rules should be tested further against a real OpenLDAP instance (for example via Testcontainers or a dedicated test environment).

**Version note:** In Spring Boot 4, the import for **@DataLdapTest** is **org.springframework.boot.data.ldap.test.autoconfigure.DataLdapTest**, and the LDAP test module is split into its own artifact. Spring Boot 3.x guides may use a different package or test starter declaration; always check the documentation matching your project's version.

## 9. Managing Dependency Versions to Avoid Conflicts

Common issues do not stem from Maven/Gradle syntax, but from mixing library branches:

- **The Spring Boot BOM** chooses a compatible set of Spring Framework, Spring LDAP, and Spring Data versions to run together.
- **Starters** pull in required libraries, but do not replace BOM management when a project customizes its build.
- **Transitive dependencies** may pull the same library along multiple paths; the build tool has to pick a single final version.
- **Version overrides** should only be done when there is a clear requirement and compatibility has been verified, because an LDAP module from another generation may no longer match the APIs of the running Spring Data/Boot version.

Example to avoid in a Boot-managed project:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'

    // Do not add an arbitrary spring-ldap-core version to "fix" a build error.
    // implementation 'org.springframework.ldap:spring-ldap-core:ANY_VERSION'
}
~~~

If you detect a dependency conflict, read **mvn dependency:tree** or **gradlew dependencyInsight** before changing the BOM. In multi-module Maven builds, make sure the LDAP-using module inherits dependencyManagement from the right parent; in Gradle, verify that each subproject applies the appropriate plugin/BOM.

### 9.1. Dependency Scopes and the Compile/Test Distinction

| Maven | Gradle | Meaning |
| --- | --- | --- |
| **compile** (default) | **implementation** | Used for production code |
| **test** | **testImplementation** | Used only in tests |
| **runtime** | **runtimeOnly** | Present at runtime, but not directly referenced when compiling main code |

In labs, placing **unboundid-ldapsdk** in **test**/**testImplementation** is usually sufficient. If test code directly imports UnboundID APIs, testImplementation is the right choice; if you only need the server auto-configured via classpath presence without importing the library, you can consider **testRuntimeOnly**.

## 10. Common Setup Errors and How to Verify

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| **Could not find spring-boot-starter-data-ldap** | Wrong coordinates, Maven Central unreachable, or misconfigured BOM/repository | Confirm **org.springframework.boot:spring-boot-starter-data-ldap** and repositories |
| **package org.springframework.data.ldap.repository does not exist** | Missing Data LDAP starter; only spring-ldap-core was declared | Inspect the build dependency tree and repository imports |
| **package org.springframework.ldap.core does not exist** | Missing Spring LDAP or dependency failed to download | Check the runtime/compile classpath |
| **NoClassDefFoundError / NoSuchMethodError** | Mixed Spring Framework, Spring LDAP, Spring Data, or plugin versions | Check the BOM and dependency conflicts |
| **No qualifying bean of type LdapTemplate** | Missing auto-configuration, auto-config disabled, or incomplete manual bean setup | Check the starter, auto-config conditions, and ContextSource |
| **No bean for PersonRepository** | Repository scan excludes the package or repository support is not enabled | Check the main package and @EnableLdapRepositories |
| **Could not resolve dependency** | Network, proxy, DNS, repository, or artifact registry SSL error | Check connectivity and repository/proxy settings |
| **LDAP connection refused / CommunicationException** | Build succeeded, but the LDAP server is down or endpoint is wrong | Check spring.ldap.urls, host, port, and TLS |
| **Invalid credentials / Insufficient access** | Wrong bind DN/password or insufficient ACLs | Check the bind account and permissions on the LDAP server |
| **Schema violation on save** | Entry is missing a required attribute or has an invalid objectClass | Check DN, cn/sn, and the directory schema |

**Distinguishing the two error categories:** "cannot resolve artifact/import" errors occur at **build/classpath** time; "invalid credentials/schema violation" errors occur when the application actually communicates with the **LDAP server**. Adding another dependency will not fix server-side ACLs, DNs, or schemas.

### Post-Configuration Verification Workflow

1. Run **compile** to confirm libraries download and the IDE resolves imports.
2. Inspect the dependency tree to check **spring-data-ldap**, **spring-ldap-core**, and the selected BOM.
3. Run a minimal **@DataLdapTest** if integrating embedded LDAP.
4. Test real queries against a mock entry with proper **DN**, **objectClass**, **cn**, **sn**, and read permissions.
5. Only after the build/classpath is solid should you dive into diagnosing LDAPS connections, LDAP filters, ACLs, and schema errors.

## 11. Key Takeaways and Self-Check Questions

**Key takeaway:** In Spring Boot, the standard way to learn **Spring Data LDAP repositories** is to declare **spring-boot-starter-data-ldap** with appropriate dependency management. Maven typically uses parent/BOM, while Gradle uses the dependency management plugin or native BOM support. LDAP test libraries and the embedded server belong in **test scope**. Dependencies only provide APIs and auto-configuration; when accessing a real directory, you still need the right DN, objectClass, schema, filter, endpoint, TLS, and bind permissions.

Answer the following questions on your own:

1. Why is **spring-boot-starter-data-ldap** a better fit than **spring-ldap-core** if the application needs **LdapRepository**?
2. What benefit does the Spring Boot BOM bring when a project uses multiple Spring libraries?
3. How does **testImplementation** differ from **implementation**? Why should UnboundID normally not be included in production runtime?
4. Why does a successful build not guarantee that **findByUid(...)** will return LDAP data?
5. When encountering **NoSuchMethodError**, how should you inspect the dependency tree before changing source code?
6. Do you need to add **spring-data-jpa** or **spring-security-ldap** just to use LDAP repositories?

## Official Reference Documentation

- [Spring Boot — LDAP and embedded LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [Spring Boot — Managing Dependencies with Gradle](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html)
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Spring LDAP — Getting Spring LDAP](https://docs.spring.io/spring-ldap/reference/getting-spring-ldap.html)

The examples pin specific versions for reproducibility during learning; when starting a new project, check GA versions, Java/build tool requirements, and the corresponding official documentation before upgrading.
