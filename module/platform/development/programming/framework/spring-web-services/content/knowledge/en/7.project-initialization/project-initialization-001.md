# Choosing a Compatible Set of JDK, Spring Framework, Spring Boot, and Spring-WS Versions

## Learning Objectives

In the **Project Initialization** chapter of the **SPRING_WEB_SERVICES** module, we need to select a technology stack stable enough to build **contract-first** SOAP services: designing XSD/WSDL, JAXB mapping, implementing endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing with enterprise systems.

After this lesson, you will be able to:

1. Understand the **four version layers**: JDK, Spring Framework, Spring Boot, Spring Web Services (Spring-WS), along with the roles of Servlet/Jakarta EE, Maven/Gradle, and XML security libraries.
2. Consult the **System Requirements and dependency management documentation** to pick a version set managed and tested together, rather than combining releases by guesswork.
3. Distinguish between **minimum Java**, Java used to run Maven/Gradle, Java used to compile, Java running in production, and Java supported by libraries.
4. Initialize a Spring Boot project with the **Web Services starter** and the right branch BOM without accidentally mixing Spring Framework/Spring-WS from two different generations.
5. Understand changes related to **Jakarta EE**, JAXB, Servlet container, WSS4J, SOAP message factory, and SOAP client when upgrading.
6. Diagnose dependency errors using the Maven/Gradle dependency tree, then test a real SOAP endpoint instead of drawing conclusions from compilation results alone.
7. Write a **version selection decision** with rationale, constraints, testing, and a patch update plan.

## 1. Why Is Choosing Versions the First Step of a SOAP Project?

A SOAP application does not use Spring Boot alone. Its dependency chain typically includes:

```mermaid
flowchart TD
    A[JDK running build and application] --> B[Spring Boot and dependency management]
    B --> C[Spring Framework]
    B --> D[Spring Web Services]
    C --> E[Servlet / Jakarta APIs]
    D --> E
    D --> F[JAXB, XML parser, SOAP message factory]
    D --> G[WS-Security, WSS4J, XML Signature]
    B --> H[Maven or Gradle, plugins, test runner]
    F --> I[SOAP Endpoint and SOAP Client]
    G --> I
    E --> I
```

If one component requires an API or bytecode that another component does not provide, the application may:

- **Fail to compile**: `package jakarta.xml.bind does not exist`, `cannot find symbol`.
- **Compile but fail to start**: `NoSuchMethodError`, `NoClassDefFoundError`, or `BeanCreationException`.
- **Start up but fail when receiving SOAP**: unable to create `MessageDispatcherServlet`, unable to read XSD/WSDL, JAXB marshalling with the wrong namespace.
- **Fail only when security is enabled**: WSS4J, XML parser, signature library, or certificates depend on incompatible versions.
- **Run but lack operational support**: Java/container too old, libraries no longer receiving patches, configurations mismatching enterprise policies.

Therefore, choosing versions is an **architectural and operational decision**, not just changing a number in `pom.xml` or `build.gradle`.

## 2. Understand Each Layer's Role Before Choosing

| Component | Main Role | What to Verify |
| --- | --- | --- |
| **JDK** | JVM runtime, Java compiler, TLS/crypto provider, build tools. | Minimum/maximum supported version; organization-approved LTS JDK; ability to run build and production. |
| **Spring Framework** | IoC/DI, web infrastructure, OXM, resource abstractions, exception handling, foundation for Spring-WS. | Which Framework branch is managed by the chosen Spring Boot; Java and Jakarta EE requirements. |
| **Spring Boot** | Auto-configuration, starters, dependency management (BOM), build plugins, web server, configuration. | Supported stable version; System Requirements; managed starters and modules. |
| **Spring Web Services** | SOAP endpoints, `WebServiceTemplate`, WSDL exposure, payload mapping, SOAP Faults, and interceptors. | Spring-WS managed by Boot BOM; compatibility with Spring Framework, Jakarta, and SOAP stack. |
| **Servlet container** | Receives HTTP and provides Servlet API for Spring-WS SOAP/HTTP. | Servlet/Jakarta EE baseline, compatible Tomcat/Jetty; reverse proxy/TLS configuration. |
| **JAXB/Jakarta XML Bind** | Generates classes from XSD, marshals/unmarshals XML to/from Java objects. | Uses the right generation of `jakarta.xml.bind.*`; JAXB runtime/codegen available and aligned. |
| **WS-Security / WSS4J** | Verifies/attaches signatures, tokens, timestamps, encryption, certificates. | Managed version, algorithms/policies, crypto provider, XML security dependencies. |
| **Maven/Gradle** | Resolves dependencies, runs Java compiler and tests, packages artifacts. | Whether the build tool version and the JDK running the build tool are supported. |

**Practical order of priority:** choose a Spring Boot branch that fits project requirements, let **Boot's BOM select Spring Framework, Spring-WS, and most dependencies**, then select a JDK, build tool, and security configuration that can run on that branch.

Do not start with "Spring Framework 7.1 + Spring-WS 4.1 will probably work", and then try to force Spring Boot to follow; that choice may fall outside tested combinations.

## 3. Verified Version Reference Table

The following values are verified against **official Spring Boot documentation as of November 27, 2026**. They illustrate **two real branches**; newer patches and support windows may change after this date.

| Criterion | Spring Boot 3.5.x Branch | Spring Boot 4.2.x Branch |
| --- | --- | --- |
| Referenced docs/BOM release | **Spring Boot 3.5.16** | **Spring Boot 4.2.0** |
| Bundled Spring Framework per inspected branch | **6.2.19** | **7.1.0** |
| Spring-WS managed by Boot | **4.1.4** | **5.1.0** |
| Boot minimum Java | **17** | **17** |
| Boot-published compatible Java range | **17–25** | **17–27** |
| Common embedded Servlet container | **Tomcat 10.1**, Servlet 6.0 | **Tomcat 11.0**, Servlet 6.1 |
| Target Jakarta EE baseline | **Jakarta EE 10** generation of Spring 6/Boot 3 | **Jakarta EE 11** generation of Spring 7/Boot 4 |
| Maven supported by Boot | **3.6.3+** | **3.6.3+** |
| Gradle supported by Boot | **7.6.4+ on 7.x branch**, or **8.4+ on 8.x branch** | **8.14+ on 8.x branch**, or **9.x** |
| Recommended Web Services starter | `spring-boot-starter-web-services` | `spring-boot-starter-webservices` |
| When to consider | Systems currently on Spring 6 / Tomcat 10.1 or needing a phased upgrade path. | New projects when all dependencies and containers are ready for Spring 7 / Jakarta EE 11. |

**Exact meaning of the table:**

- **3.5.16/4.2.0** are **documentation reference checkpoints**, not a guarantee that they are always the latest releases.
- **6.2.19/7.1.0** and **4.1.4/5.1.0** are the versions published in their respective BOMs. When changing a Boot patch/minor version, re-read the managed dependencies table for that **exact Boot version**.
- "Minimum Java 17" does not mean any combination of **any newer JDK + any older Gradle** will work. Build tools have **their own Java compatibility matrix**.
- "Compatible up to Java 27" is the range published by Boot at this checkpoint; add-ons such as XML security, older SOAP client libraries, or internal enterprise libraries still require testing.
- **Do not mix the two columns** by forcing `spring-ws-core:4.1.4` into Boot 4.2 or Spring Framework 7 into Boot 3.5 without clear evidence and necessity.

Sources used for the table:

- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 3.5 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot 4.2 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Boot — Build Systems and Starters](https://docs.spring.io/spring-boot/reference/using/build-systems.html)

### 3.1. Consistent Selection Examples

**Set A — for a project maintaining Spring 6:**

```text
Dev / production JDK:      21 (within Boot 3.5 published range)
Spring Boot:               3.5.x (pin to supported patch)
Spring Framework:          6.2.x (let Boot BOM choose)
Spring Web Services:       4.1.x (let Boot BOM choose)
Servlet container:         Tomcat 10.1 / Servlet 6.0
Build tool:                Maven meeting requirement, or supported Gradle
JAXB:                      jakarta.xml.bind.* (not javax.xml.bind.*)
```

**Set B — new application based on Spring 7:**

```text
Dev / production JDK:      21 or 25 after testing
Spring Boot:               4.2.x (pin to supported patch)
Spring Framework:          7.1.x (let Boot BOM choose)
Spring Web Services:       5.1.x (let Boot BOM choose)
Servlet container:         Tomcat 11 / Servlet 6.1
Build tool:                Maven meeting requirement, or Gradle compatible with JDK
JAXB:                      jakarta.xml.bind.*; verify codegen tool
```

These examples do not mean JDK 21 is always the best choice. The selection depends on enterprise standards, security patches, support timelines, container images, monitoring tools, and especially compatibility with **partner SOAP systems**.

## 4. Rules for Choosing a Version Set Based on Project Constraints

Before opening Spring Initializr, answer the following questions.

### 4.1. New Project or Upgrading an Existing One?

**A new project** can prefer a newer supported Boot branch if all related dependencies (JAXB codegen, client-side SOAP library, WSS4J, deployment container, build plugins) are already compatible. At this documentation checkpoint, **Boot 4.2 + Spring Framework 7.1 + Spring-WS 5.1** is an officially managed dependency set.

**An active project** must assess change scope and support policies. If the system recently moved to Spring Boot 3.5 and Servlet 6.0, jumping straight to Boot 4.2 may entail moving to Servlet 6.1, updating removed APIs, and auditing Spring Security/WSS4J. An upgrade can be split into small milestones, each backed by SOAP contract and security tests.

### 4.2. Are There Organizational JDK Restrictions?

If the enterprise only permits **Java 11**, the **Spring Boot 3.5 and 4.2 branches are unsuitable** because the minimum requirement is Java 17. Two paths should be discussed:

1. Upgrade the Java runtime, toolchain, and containers so modern Spring can be used.
2. If upgrading is not possible, treat it as a legacy system constraint with dedicated operational/security planning and review the support lifecycle of the older stack. Never treat forcing versions downward as a safe solution for a new project.

If the enterprise allows Java 17/21/25, pick an **organization-standardized LTS version**, specify the JDK patch, and verify runtime capability across all environments. Java 21 and Java 25 are two commonly considered LTS options; there is no requirement that every project pick the newest Java just because Boot supports it.

### 4.3. Are There Servlet Container and Jakarta EE Requirements?

According to current documentation, Spring Boot 4.2 uses **Servlet 6.1** and corresponding servers such as Tomcat 11. Applications deployed as WARs to enterprise-managed application servers must verify that the server **actually provides the matching Servlet API**. Do not compile against Servlet 6.1, deploy to a container supporting only Servlet 6.0, and hope every API is available.

Spring Boot 3.5 pairs with the Spring 6 branch and commonly Tomcat 10.1. If a partner or infrastructure uses proxies, servlet filters, or libraries only compatible with an older container, factor runtime compatibility into branch selection.

### 4.4. Are There Third-Party Libraries Outside the BOM?

Make an inventory:

- JAXB generator and JAXB runtime.
- SOAP client library, WS-Addressing, SAAJ/MessageFactory depending on stack.
- WSS4J, Apache Santuario XML Security, crypto providers.
- HTTP transport/TLS client, Apache HttpClient if used.
- Maven/Gradle plugins for generating classes from XSD/WSDL.
- SOAP testing tools: Spring-WS Test, SoapUI, CXF client, or partner test harnesses.
- Internal libraries importing `javax.*` or depending on Spring 5/6.

For each dependency **not managed by Boot**, review release notes, Java/Jakarta baseline, transitive dependencies, version support, and integration test feedback. That is why you must pick **the entire set**, not just the highest version number of each library.

## 5. Boot BOM — Framework — Spring-WS Relationship

### 5.1. What Is a BOM?

A **BOM (Bill of Materials)** is a dependency version list published by a framework so libraries operate as a unified set. In a Spring Boot application, the BOM manages common versions of:

- Spring Framework modules such as `spring-core`, `spring-context`, `spring-webmvc`.
- Spring Web Services modules such as `spring-ws-core`, `spring-ws-security`, and `spring-ws-test`.
- Many supporting libraries such as logging, JAXB/Jakarta, testing, validation, and related runtimes.

The Maven parent `spring-boot-starter-parent` imports Boot's dependency management mechanism. With Gradle, you can use the Spring Dependency Management Plugin or Gradle native `platform` to apply the BOM. With the right BOM in place, managed dependencies **do not require specifying individual artifact versions**.

Example of clean declarations under the Boot Maven parent:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webservices</artifactId>
</dependency>

<!-- Add only if the project needs WS-Security processing -->
<dependency>
    <groupId>org.springframework.ws</groupId>
    <artifactId>spring-ws-security</artifactId>
</dependency>
```

In the Boot 4.2 example, the BOM automatically manages `spring-ws-security` at the same line version as `spring-ws-core`. You do not need to declare `<version>5.1.0</version>` on each library.

### 5.2. Rules to Avoid Overlapping Versions

**Recommended:**

```text
Choose Spring Boot 4.2.x
    -> Import matching Boot BOM
        -> Use Boot 4 webservices starter
            -> If needed, add spring-ws-security without declaring a version
                -> Inspect the resolved dependency tree
```

**Needs investigation before use:**

```xml
<!-- Risky example: forcing Framework 6 into a Boot 4.2 / Framework 7 app -->
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-context</artifactId>
    <version>6.2.19</version>
</dependency>
```

Or:

```xml
<!-- Risky example: forcing Spring-WS 4.1 into Boot 4.2 which manages Spring-WS 5.1 -->
<dependency>
    <groupId>org.springframework.ws</groupId>
    <artifactId>spring-ws-core</artifactId>
    <version>4.1.4</version>
</dependency>
```

Maven itself may still **resolve** such dependencies, yet runtime correctness is not guaranteed. Do not take "`mvn package` succeeded" as proof that the dependency set is compatible with SOAP, JAXB, security, and the Servlet container.

**Version numbers do not have to match across projects.** Boot `4.2`, Spring Framework `7.1`, and Spring-WS `5.1` are separate projects with **different versioning schemes**. The right question is "Which versions does the BOM/matrix support?", not "Why aren't all three 4.2?".

## 6. JDK: Distinguishing Build Runtime, Compilation, and Production

A project may encounter at least **four Java values**:

1. **Shell/IDE Java**: output of `java -version` on the developer machine.
2. **JDK running Maven or Gradle**: check `mvn -version` or `./gradlew --version`. It can differ from terminal Java if the IDE/toolchain sets it separately.
3. **JDK and release target used to compile**: e.g., compiling on JDK 21 while producing bytecode and restricting APIs to Java 17 via `--release 17`.
4. **Production JVM**: the version inside the Docker image, VM, or application server actually starting the application.

**Compatibility is the intersection of all conditions**: Boot, Spring-WS, build plugins, Gradle/Maven runtime, SOAP libraries, and the production JVM.

### 6.1. Checking the Environment

```bash
java -version
javac -version
mvn -version

# If using Gradle Wrapper:
./gradlew --version
```

On Windows PowerShell, you can run `.\gradlew.bat --version` or `.\mvnw.cmd -version` if the wrapper was generated; adapt command syntax to your shell.

### 6.2. Java Toolchains Do Not Replace Checking Build-Tool Runtime

Suppose you choose Java 25 for the application, but use **Gradle 8.14** running on Java 25. Even though Boot 4.2 supports Gradle 8.14+ and supports Java 25, **Gradle 8.14 is not listed as able to run on Java 25** in Gradle's matrix. Per current Gradle documentation, running Gradle on Java 25 requires **Gradle 9.1.0+**.

Consider all of these simultaneously:

```text
Spring Boot  ↔ supported Gradle version
Gradle       ↔ JDK used to run Gradle
Java plugin  ↔ JDK toolchain used to compile/test
Application  ↔ JDK used to run in production
```

Example of a consistent set with Boot 4.2:

```text
Boot:                4.2.0
Gradle wrapper:      9.1+ (if running Gradle itself on JDK 25)
Gradle daemon JVM:   25
Java toolchain:      25
Production JVM:      25 (same managed patch level)
```

Alternatively, use Gradle 8.14 with **Gradle daemon running JDK 21**, Java toolchain 21, and production JVM 21. Final choices must follow the Gradle matrix and organizational policy; Gradle separates **running the build tool** from **compiling/testing via toolchains**.

Source: [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html).

### 6.3. Why Pin the JDK Patch Level?

Unlike the Java major version (17/21/25), the JDK **patch** number affects security fixes, TLS, truststores, crypto handling, and runtime behavior. In SOAP integrations with WS-Security, XML Signature, and certificates, keeping JDK patches updated is a critical operational task.

Record all of the following:

- Approved Java major version and distribution (e.g., Temurin or enterprise-supported distribution).
- Specific patch level or scheduled patch policy.
- JDK in CI/build images, local development, and production.
- List of algorithms/TLS versions/certificates disabled by JDK security policy, if any.
- Re-evaluation date and test results whenever changing patches.

Do not put private keys or keystore passwords into version selection documents.

## 7. Maven: Creating a Consistent Spring Boot 4.2 Setup

Example for a **new project** using Spring Boot **4.2.0**, Java **21**, and Spring-WS **5.1** via BOM:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
             http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>soap-order-service</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <name>soap-order-service</name>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <!-- Boot 4: starter for Spring Web Services -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webservices</artifactId>
        </dependency>

        <!-- Add when the application needs WS-Security/WSS4J -->
        <dependency>
            <groupId>org.springframework.ws</groupId>
            <artifactId>spring-ws-security</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webservices-test</artifactId>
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

This example demonstrates **version management**, not a full implementation of WSDL/XSD, JAXB generated classes, truststores, or WS-Security verification policies. Only add `spring-ws-security` when that capability is truly needed; a demo application without message-level security can omit this dependency.

Key points to observe:

- `parent` manages dependencies, so **there is no need** to manually specify `spring-framework` and `spring-ws-core` versions.
- Choose **`spring-boot-starter-webservices`** on Boot 4.2. The older name `spring-boot-starter-web-services` may still exist for compatibility but is marked **deprecated**; new examples should use the recommended name.
- Java 21 falls within Boot 4.2's supported range. If switching to Java 25, update CI, production JDK, and build tools as analyzed earlier.
- `spring-boot-starter-webservices-test` provides test libraries for Spring Web Services in Boot 4; real security testing still requires proper configuration and test data.

If an enterprise uses a custom Maven parent (instead of inheriting Boot's parent), you can import the **`spring-boot-dependencies` BOM inside `dependencyManagement`** and configure plugins separately. Do not declare overlapping dependency management blocks simultaneously without understanding precedence and override strategy.

### 7.1. Maven Wrapper and Resolution Output

From a project directory with Maven Wrapper:

```bash
./mvnw -version
./mvnw dependency:tree
./mvnw test
./mvnw package
```

In Windows PowerShell, you can use `.\mvnw.cmd` with the same arguments. Inspect the dependency tree for:

- A coherent Spring Framework version set for Boot 4.2 (`7.1.x` from the BOM).
- `spring-ws-core` and `spring-ws-security` on the same Boot-managed branch (`5.1.x` at this checkpoint).
- No `spring-context:6.x` or `spring-ws-core:4.x` pulled in by direct declarations or override configs.
- No unintended generational mismatch across Servlet/Jakarta APIs and JAXB/WSS4J libraries.

To narrow down the dependency tree, the Maven Dependency Plugin supports filtering parameters, for example:

```bash
./mvnw dependency:tree "-Dincludes=org.springframework.ws:*"
./mvnw dependency:tree "-Dincludes=org.springframework:*"
```

Reading `dependency:tree` alone is not enough to prove all SOAP behaviors are correct, but it catches many classpath conflicts early.

## 8. Gradle: Using BOM and Toolchain with the Same Version Set

For a project choosing Spring Boot **4.2.0**, you can use **Gradle Groovy DSL** and manage versions through Gradle's native `platform`.

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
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
    // Use Boot BOM for both runtime and test.
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    testImplementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')

    implementation 'org.springframework.boot:spring-boot-starter-webservices'
    implementation 'org.springframework.ws:spring-ws-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-webservices-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

The snippet above chooses **one approach** to dependency management via Gradle native platform. An alternative setup uses the **`io.spring.dependency-management` plugin** to import Boot's BOM; in that case, repeating `platform(...)` as shown is unnecessary. Pick one clear approach so the dependency graph stays readable and you avoid two version sources controlling the same artifact.

### 8.1. Important Notes for Gradle

- **Java toolchain 21** determines the JDK used to compile/test as configured, not necessarily the JVM running the Gradle daemon itself.
- The build script assumes the Gradle Wrapper uses a version supported by Boot 4.2 (Gradle 8.14+ or 9.x), and that the JVM running Gradle is compatible with that Gradle release.
- If upgrading Java to 25 and having Gradle **run on JDK 25**, pick Gradle **9.1+** per the Gradle matrix; do not just change `JavaLanguageVersion.of(21)` to `of(25)` and ignore the wrapper.
- Only add needed starters/libraries; `spring-boot-starter-webservices` provides SOAP integration, so you do not need to add a REST starter just to use SOAP.
- If company processes use a centrally managed BOM, verify the final BOM source and how Gradle resolves version conflicts.

### 8.2. Checking Dependencies with Gradle

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ws-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-context --configuration runtimeClasspath
./gradlew test
```

In Windows PowerShell: `.\gradlew.bat`. The `dependencyInsight` command reveals why a version was selected and which dependency requested another version; this is very helpful when maintaining projects integrating multiple SOAP client libraries.

## 9. Which Starter Does a Spring Boot 3.5 Project Use?

If choosing **Boot 3.5.x**, the Web Services starter is named **`spring-boot-starter-web-services`** (with a hyphen between `web` and `services`) in that branch's documentation. Example declaration:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
    <relativePath/>
</parent>

<properties>
    <java.version>21</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>
</dependencies>
```

This is a **snippet** of `pom.xml`, not a complete standalone POM. With Boot 3.5.16, the verified official dependency coordinate for `spring-ws-core` and `spring-ws-security` is **4.1.4**. If needed, declare `spring-ws-security` without a version so the BOM handles it.

**When upgrading from Boot 3.5 to 4.2**, the **recommended** starter name changes from `spring-boot-starter-web-services` to `spring-boot-starter-webservices`. This is a build-level library change independent of WSDL/XSD XML structure, though copying an old artifact name from another branch's documentation can cause project initialization errors.

References: [Spring Boot 3.5 — Web Services](https://docs.spring.io/spring-boot/3.5/reference/io/webservices.html) and [Current Spring Boot — Web Services](https://docs.spring.io/spring-boot/reference/io/webservices.html).

## 10. Jakarta EE and JAXB: Common Breakpoints During Upgrades

### 10.1. From javax to jakarta

Older Java EE systems often contain code like:

```java
// Example in legacy project
import javax.xml.bind.JAXBElement;
import javax.xml.bind.annotation.XmlRootElement;
import javax.servlet.http.HttpServletRequest;
```

Spring Framework 6+/Boot 3+ systems use the corresponding Jakarta APIs:

```java
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.servlet.http.HttpServletRequest;
```

This is a **Java API namespace** transition; it does not mean business schema XML namespaces must change from `urn:example:orders:v1` to something else.

**Common error:** the XSD file is unchanged, yet Java classes generated from the XSD still import `javax.xml.bind.annotation.*` because the codegen tool is too old. When moved to Boot 4, the project may fail to compile or suffer runtime mismatches. Upgrade the JAXB plugin/codegen to one compatible with Jakarta, **regenerate the Java sources**, then verify XML namespaces, element names, and marshalling.

### 10.2. Java 17+ No Longer Includes JAXB in the Default JDK

JAXB was removed from the JDK in modern Java releases. When using Java 17/21/25, do not assume the JDK alone is enough to instantiate `JAXBContext`.

- **JAXB API** such as `jakarta.xml.bind.JAXBContext` must be on the classpath.
- **JAXB runtime provider** must perform marshalling/unmarshalling.
- **Code generation** (`xjc` or a Maven/Gradle plugin) is a separate build component that may require a version compatible with Jakarta and the current JDK.
- Starters/BOMs may manage or pull in some dependencies; **inspect the actual dependency tree** before manually adding multiple versions.

This lesson does not lock in a full JAXB generation plugin setup to avoid tying you to one specific codegen version. When implementing, select a maintained plugin compatible with the Java/Jakarta level of your chosen Boot branch and use integration tests to verify that generated classes read/write XML conforming to the XSD.

### 10.3. Spring Framework 7 and Jakarta EE 11

Spring Framework 7 / Boot 4 targets **Jakarta EE 11** and **Servlet 6.1** as its baseline per release/migration documentation. This can affect:

- The Servlet container when deploying WARs.
- Filters and Servlet APIs used by external libraries.
- Bean Validation, JPA, JMS, and other Jakarta APIs if the SOAP project integrates with them.
- Libraries with transitive dependencies on older Servlet/Jakarta generations.
- APIs deprecated or removed when bumping Spring major versions.

Therefore, **do not** look only at the Spring-WS version. A SOAP endpoint that runs fine on local embedded Tomcat still needs runtime compatibility checks when deployed as a WAR to another application server.

## 11. What Additional Version Constraints Do SOAP, XML, and WS-Security Impose?

Even with the right Boot BOM chosen, enterprise integration capabilities still need dedicated verification.

### 11.1. XSD/WSDL Should Not Change Just Because Spring Upgraded

If Spring-WS upgrades from 4.1 to 5.1, XML Schemas/WSDLs already agreed upon with partners **should not silently change** simply because a Java library changed version. Verify:

- Public WSDL still has the exact namespace, `wsdl:portType`, `binding`, `service`, and `soap:address`.
- Endpoint mappings still match `@PayloadRoot(namespace, localPart)`.
- JAXB classes marshal/unmarshal the same global elements and data types.
- SOAP 1.1/1.2 message factory, `Content-Type`, and SOAPAction match the contract.
- SOAP Fault codes, fault details, and HTTP statuses still comply with the agreement.

A dependency change can affect **XML serialization** (element order, namespace prefixes, `xsi:nil`, date/time formats) even when Java methods remain identical. Test with sample payloads and real clients.

### 11.2. Security Stack Is Its Own Dependency Subsystem

If the service uses Spring-WS `Wss4jSecurityInterceptor` or an equivalent mechanism, verify:

- The Spring-WS Security module matches the Spring-WS Core branch.
- WSS4J and XML Signature/XML Encryption library versions selected by dependency management.
- JDK crypto providers and algorithm policies; certificate/keystore/truststore configurations.
- Support for verifying and generating **UsernameToken**, **Timestamp**, **Signature**, and **Encryption** per partner profiles.
- Behavior when a required header is missing, a certificate is untrusted, a signature is invalid, or a timestamp is expired.
- Secure parser settings protecting against XXE, external entities, entity expansion, signature wrapping, and oversized XML payloads.

Do not treat `mustUnderstand` as a security check. It expresses an obligation to process a SOAP Header; signature/token validity must still be verified by the configured security stack.

### 11.3. SOAP Client Libraries Can Become an Upgrade Bottleneck

The server may use Spring-WS 5.1 while partners use CXF, Axis, JAX-WS/Jakarta XML WS, or custom SDKs. **Both sides do not need to run the same Java library version.** The requirement is compatible **SOAP/WSDL/XSD/WS-Security** exchange.

Explicitly test:

- WSDL imports and XSD schemas loaded by client generators.
- Request and response XML matching QNames, schemas, and SOAP versions.
- Required headers, SOAPAction, and WS-Addressing if applicable.
- TLS/mTLS, signing algorithms, certificates, and SOAP Faults.
- Large payloads, timeouts, and retry/idempotency per policy.

**Do not resolve conflicts in a single application** by placing two major versions of Spring-WS and multiple versions of Spring Framework onto the same classpath hoping the classloader picks the right ones.

## 12. Spring-WS Boot Auto-Configuration: Basic Smoke Test

The goal of the initial verification step after locking the version set is: **the application starts up, WSDL/XSD are exposed, and the endpoint receives/returns contract SOAP messages**. Add security tests right after verifying the basic foundation.

### 12.1. Recommended Project Structure

```text
soap-order-service/
├─ pom.xml                       (or build.gradle + settings.gradle)
├─ mvnw / mvnw.cmd                (if using Maven Wrapper)
├─ src/
│  ├─ main/
│  │  ├─ java/com/example/soap/
│  │  │  ├─ SoapApplication.java
│  │  │  ├─ config/WebServiceConfig.java
│  │  │  ├─ endpoint/OrderEndpoint.java
│  │  │  └─ ... (JAXB classes generated from XSD)
│  │  └─ resources/
│  │     ├─ application.yml
│  │     ├─ xsd/orders.xsd
│  │     └─ wsdl/                 (if exposing static WSDLs)
│  └─ test/
│     └─ java/.../OrderEndpointIntegrationTest.java
```

Main application example:

```java
package com.example.soap;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SoapApplication {
    public static void main(String[] args) {
        SpringApplication.run(SoapApplication.class, args);
    }
}
```

Spring Boot provides auto-configuration for Spring Web Services when the corresponding starter is present. With current Boot, static WSDL locations can be configured via:

```yaml
spring:
  webservices:
    wsdl-locations: classpath:/wsdl
```

Spring Boot documentation also describes auto-registering `SimpleWsdl11Definition` and `SimpleXsdSchema` for matching WSDLs/XSDs. This is a **document exposure** mechanism; if you need to generate WSDL from XSD using `DefaultWsdl11Definition`, you must configure beans/paths following Spring-WS conventions and test them directly.

**Note:** Having only `SoapApplication` and `application.yml` above does not create a business endpoint. A complete project still needs XSD/WSDL, JAXB or payload models, `@Endpoint`, schema validation, Fault handling, and security. The goal of this step is to confirm the starter and auto-configuration work before adding features.

### 12.2. Smoke Tests to Run After Initialization

```text
1. Build and unit tests pass in CI with the locked JDK.
2. Spring Boot starts with no classpath/bean/Servlet errors.
3. WSDL/XSD URLs are reachable per public configuration.
4. SOAP client sends a request with the expected payload QName.
5. Endpoint returns a matching response that validates against the XSD.
6. Send an invalid-schema payload: receive the configured error.
7. Send a request missing a required WS-Security Header: request is rejected.
8. Test invalid certificate/timestamp: proper security SOAP Fault returned.
9. Test through the deployment environment's reverse proxy and TLS.
10. Inspect the dependency tree inside the production artifact.
```

Do not conclude "100% compatible" just because Spring Initializr generated the project cleanly. **Real compatibility** is the combined outcome of build, startup, XML contract, SOAP transport, and security integration tests.

## 13. Standard Process for Selecting a Version Set Before Coding

```mermaid
flowchart TD
    A[Gather JDK and enterprise environment requirements] --> B[Choose supported Spring Boot major/minor]
    B --> C[Read System Requirements for exact version]
    C --> D[Read managed dependency coordinates]
    D --> E[Choose JDK, Maven/Gradle, and Servlet container]
    E --> F[Check JAXB, SOAP client, WSS4J, Jakarta]
    F --> G{All constraints compatible?}
    G -- No --> H[Adjust Boot/JDK/tool or upgrade plan]
    H --> C
    G -- Yes --> I[Lock parent/BOM and starter]
    I --> J[Inspect dependency tree]
    J --> K[Build + startup + SOAP contract/security smoke tests]
    K --> L{All pass?}
    L -- No --> M[Analyze errors and actual dependencies]
    M --> F
    L -- Yes --> N[Record ADR/compatibility baseline and update schedule]
```

### 13.1. Decision Record Template (ADR)

A short record usable in a project:

```markdown
# ADR: SOAP Service Technology Baseline

Evaluation date: 2026-11-27
Scope: SubmitOrder SOAP service, Java, Spring-WS, SOAP 1.1.

Decision:
- JDK: 21 LTS, patches managed by platform team.
- Spring Boot: 4.2.0 (patch updates per operational process).
- Spring Framework: version managed by Boot BOM (7.1.0 at this checkpoint).
- Spring-WS: version managed by Boot BOM (5.1.0 at this checkpoint).
- Build: Maven Wrapper per internal standard, Maven version meeting Boot requirements.
- Container: embedded Tomcat 11/Servlet 6.1.
- Starter: spring-boot-starter-webservices.
- Security: TLS/mTLS and WS-Security per integration policy; separate certificate management.
- Validation: XSD, SOAP Fault, interceptors, conformance tests against real endpoint.

Deployment conditions:
- JAXB codegen compatible with Jakarta and selected JDK.
- No mixed Spring Framework/WS major versions found in dependency tree.
- WSDL/XSD tested by partner and SOAP request/response/Fault verified compatible.
- Gateway/SSL/certificates verified in pre-production environment.
- Relevant CVEs/patches evaluated prior to release.

On change:
- Recheck official BOM + release notes + tool compatibility.
- Re-run contract, security, and smoke tests.
```

This snippet is a **documentation template**, not an actual ADR file created in the module. Do not copy these exact version numbers verbatim if your organization selects a different JDK/Boot or newer patches are available at setup time.

## 14. Upgrading Spring Boot 3.5 → 4.2: What Needs Checking?

This is a **major transition** for Boot and Spring Framework, so plan carefully:

| Change Area | Questions to Ask |
| --- | --- |
| **Java** | Are local, CI, and production Java runtimes on a supported version? Is there a build vs. runtime mismatch? |
| **Spring Framework** | Do APIs removed/changed in Spring 7 affect application code or internal libraries? |
| **Servlet/Jakarta** | Does the server already support Servlet 6.1/Jakarta EE 11? Do any dependencies cling to older Servlet/Jakarta APIs? |
| **Web Services Starter** | Did you switch to the new `spring-boot-starter-webservices` name? |
| **Spring-WS** | Are there API compatibility changes in SOAP message factory, endpoint mapping, interceptors, or client templates? |
| **JAXB/XSD** | Does the class generator still emit `javax.xml.bind`? Did XML output change namespaces, types, or formatting? |
| **WS-Security** | Are WSS4J, certificates, signatures, timestamps, callbacks, and algorithm support accurate? |
| **Build tool** | Do Maven/Gradle wrappers, Java toolchains, and codegen plugins work with the new JDK? |
| **Contract** | Do exposed WSDLs, XSDs, SOAP Headers, Faults, and binding/Content-Type still satisfy legacy clients? |
| **Operations** | Do TLS, reverse proxies, metrics/logging, request size limits, thread pools, and container images need tuning? |

Practical steps:

1. Update patches **within the current 3.5.x branch** and resolve deprecation warnings before the major jump.
2. Capture a baseline of SOAP requests/responses/Faults and collect WSDLs/XSDs actively used by partners.
3. Switch the Boot parent/plugin/BOM to the chosen 4.x release; update the starter name as appropriate.
4. Let the BOM re-select Spring Framework and Spring-WS; remove version overrides that are no longer justified.
5. Update APIs and dependencies for Jakarta EE 11/Servlet 6.1, and upgrade JAXB plugins.
6. Run the dependency tree, build, and startup; then test SOAP endpoints, WS-Security, certificates, and client compatibility.
7. Deploy to a staging environment close to production; if compatibility impact is high, keep legacy contract/endpoint versions active during migration.

Refer to official change logs: [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) and [Spring Framework 7.0 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-7.0-Release-Notes). Even when targeting Boot 4.2 directly, you still need to understand **4.0** changes because that is the major boundary a 3.5 application crosses.

## 15. Diagnosing Compatibility Issues by Symptom

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Running bytecode compiled for a higher Java version than the JVM runtime. | `java -version`; compiler/toolchain version; Java in container/CI. |
| `NoSuchMethodError` on startup | Two Spring or add-on libraries compiled against different API versions. | Maven/Gradle dependency tree, conflict resolution, remove BOM-deviating overrides. |
| `NoClassDefFoundError: javax/xml/bind/...` | Legacy class/library still uses `javax` JAXB. | Generated source imports, codegen plugin, JAXB dependency tree. |
| `NoClassDefFoundError: jakarta/servlet/...` | Wrong servlet container/API or missing Servlet/Jakarta runtime. | Target container, WAR/JAR packaging, server Servlet version. |
| Failed to create SOAP endpoint | Missing starter/auto-configuration, bean, servlet mapping, or package scan. | Startup logs, starter version, `@Endpoint` bean, configuration namespace. |
| WSDL readable but client calls fail | Wrong `soap:address` URL, SOAP version, Content-Type, SOAPAction, or TLS. | Compare exposed WSDL and actual HTTP SOAP request; check proxy. |
| JAXB marshal/unmarshal errors | Missing JAXB provider, wrong generated code version, or XSD namespace mismatch. | JAXB runtime + codegen, real XML samples, schema validation. |
| Unexpected SOAP Fault | Incompatible Fault mapping, Spring-WS, or SOAP version. | Wire-level SOAP, handlers/interceptors, and fault contract. |
| WS-Security signature rejected | Crypto policy/certificate/provider, algorithm, ID reference, or canonicalization. | WSS4J config, truststore/keystore, valid signed parts, timestamp. |
| Gradle refuses to run on new JDK | Gradle runtime does not support that Java version yet, even if Boot does. | `./gradlew --version` and Gradle Java compatibility matrix. |
| WAR deploy fails while local JAR runs fine | External container does not meet the Servlet/Jakarta baseline. | Application server version, Servlet API, and runtime classpath. |

**Investigation method:** start from the first error with a concrete root cause, inspect actual resolved dependencies, verify requirements for that **exact version**, then run a minimal reproducible test. Never fix issues by randomly adding multiple versions of `spring-core` or `spring-ws-core` to the POM.

## 16. Common Mistakes When Selecting Versions

### 16.1. "Minimum Java 17 means running Java 27 across all tools will work"

False. Gradle wrappers, JAXB generators, crypto providers, or partner SOAP libraries might not support Java 27 yet. Verify **every layer**, especially the build tool runtime and dependencies outside Boot's management.

### 16.2. "Spring Boot and Spring Framework should share the same major number"

False. Spring Boot 4.2 is managed alongside Spring Framework 7.1; each project has its own lifecycle and numbering scheme. Trust the BOM and System Requirements rather than eyeballing version digits.

### 16.3. "Grab the latest Spring-WS and drop it into an older Boot"

This can introduce API skew or transitive dependency conflicts. If you need a Spring-WS version outside the BOM, document the technical reason, override list, credible compatibility matrix, and thorough tests; by default, stick to the Boot-managed version.

### 16.4. "Inheriting Boot parent while hardcoding versions on every dependency"

This defeats the purpose of dependency management and increases conflict risk. Only specify a version when **not managed by the BOM** or for a controlled exception.

### 16.5. "Passing build means SOAP and WS-Security pass"

No. JAXB namespace conflicts, SOAP versions, namespace prefixes, SOAP Faults, signatures, or certificates may surface only during live client communication. Send real messages and test error paths too.

### 16.6. "Upgrading Boot automatically improves WSDL/XSD"

No. Boot/Spring-WS is the **implementation stack**. XSD/WSDL is the **contract** agreed with partners. Framework updates do not grant permission to alter payloads/schemas or fault messages; all interface changes must be versioned.

### 16.7. "Spring Initializr dependencies are identical between 3.5 and 4.2"

No. Starters and modules can be renamed or split across major releases. For example, the recommended Web Services starter is `spring-boot-starter-web-services` in 3.5 and `spring-boot-starter-webservices` in 4.2. Read docs for the **chosen branch**, never copy an old POM blindly.

## 17. Practice Exercises

### Exercise 1 — Choosing a Compatible Set

An enterprise runs JDK 21, Servlet container Tomcat 11, and wants to initialize a new SOAP service. The team wants to use Spring Boot 4.2.0. Which Spring Framework and Spring-WS versions are managed by the Boot BOM at this lesson's checkpoint?

**Answer:** Spring Framework **7.1.0**, Spring-WS **5.1.0** per Boot 4.2.0 dependency coordinates. JDK 21 is within Boot's published Java range. Verify Tomcat 11 satisfies Servlet 6.1 and check other WS-Security/JAXB dependencies before finalizing the release.

### Exercise 2 — Detecting a Conflict

A POM inherits `spring-boot-starter-parent:4.2.0` but explicitly declares:

```xml
<dependency>
    <groupId>org.springframework.ws</groupId>
    <artifactId>spring-ws-core</artifactId>
    <version>4.1.4</version>
</dependency>
```

Should this be kept?

**Answer:** It should not be kept as a default choice. Boot 4.2.0 manages Spring-WS 5.1.0; forcing 4.1.4 skews the dependency set and can cause errors with Framework 7/Jakarta. Remove the version override, rely on the starter/BOM, and run the dependency tree; only consider an exception after verifying support and testing.

### Exercise 3 — New Java with Old Gradle

A project uses Boot 4.2.0, wants to run the build itself on JDK 25, and chooses Gradle 8.14. What is the issue?

**Answer:** Boot supports JDK 25 and Gradle 8.14 is within Boot's allowed build tool range, but **Gradle 8.14 is not confirmed to run on JDK 25**. If the Gradle daemon runs JDK 25, select Gradle **9.1+** per the Gradle matrix. Otherwise, use a JDK supported by Gradle 8.14 to run the build tool, configuring a separate Java toolchain where appropriate.

### Exercise 4 — JAXB Error After Upgrade

Migrating from Boot 2.x to Boot 4.2, the XSD remains valid, yet generated Java sources import `javax.xml.bind.annotation.XmlRootElement`. What is the cause and how do you fix it?

**Answer:** The JAXB generation tool or generated sources belong to the `javax` API generation. Boot 4 projects use Jakarta. Update the JAXB codegen/runtime to a Jakarta-compatible version, regenerate the classes, and test marshalling/unmarshalling against the schema rather than blindly adding an old JAXB bundle to silence compile errors.

### Exercise 5 — Client Using a Different Library Than Server

The server uses Spring-WS 5.1, while a partner uses a SOAP client built with a different version of Apache CXF. Must both sides use the same Java library version?

**Answer:** No. Interoperability depends on compatible **WSDL/XSD, SOAP version, SOAPAction, SOAP Headers, Faults, WS-Security, and TLS**, not matching library names or versions. Both sides must test real requests/responses/Faults and agree on the security profile.

### Exercise 6 — Choosing the Branch-Specific Maven Starter

Fill in the Spring Web Services starter name for both branches from the table:

```text
Spring Boot 3.5.x -> ______________________________
Spring Boot 4.2.x -> ______________________________
```

**Answer:** `spring-boot-starter-web-services` for Boot 3.5.x; `spring-boot-starter-webservices` for Boot 4.2.x. The older name in Boot 4 is marked deprecated, so new projects should select the current name.

### Exercise 7 — Production Deployment Scenario

A project compiles with JDK 21, sets the Java release target to 21, but deploys to a Java 17 Docker image. Why might it fail to start even though both Java 17 and 21 are within Boot 4.2's supported range?

**Answer:** Java 21 bytecode cannot run on a Java 17 JVM. "Boot supports Java 17–27" does not mean classes compiled for Java 21 can run backward on Java 17. Align the production JDK with the compile target or compile with `--release 17` while ensuring all dependencies support Java 17.

### Exercise 8 — Choosing Versions During a Security Advisory

An XML Signature library receives a security advisory. The dev team wants to immediately add `<version>...` to the dependency without checking the Boot BOM. What should be done?

**Suggested answer:** Verify the advisory and affected versions, check whether the Boot BOM/WS-Security has a new managed patch, and prefer upgrading to a supported maintenance release. If an emergency override is required, document the reason, scope, and compatibility with WSS4J/Spring-WS, run security tests (signature, token, timestamp, encryption), and schedule removing the override once the BOM updates.

## 18. Version Selection Checklist Before Creating a Project

- [ ] Documented target JDKs across **local, CI, build tool, container, and production**, including patch policy.
- [ ] Selected an organization-approved Spring Boot major/minor/patch; read **System Requirements for that exact branch**.
- [ ] Checked **managed dependency coordinates** to confirm exact Framework and Spring-WS versions.
- [ ] Verified Maven/Gradle and the JDK running the build tool are compatible; locked wrapper version.
- [ ] Selected the branch-appropriate Web Services starter without carrying over deprecated names out of habit.
- [ ] Confirmed no unjustified Spring Framework/Spring-WS major overrides exist in POM/Gradle.
- [ ] Verified the Servlet container supports Boot's Servlet/Jakarta baseline.
- [ ] Verified JAXB generated classes and runtime use compatible Jakarta APIs.
- [ ] Audited SOAP client libraries, WSS4J, XML security, and crypto providers.
- [ ] Managed XSD/WSDL as a contract independent of implementation versions.
- [ ] Verified build, startup, schema validation, SOAP request/response/Fault, interceptors, and WS-Security test results.
- [ ] Recorded the version decision, rationale, exceptions, documentation sources, and patch update plan.

## 19. Official Resources to Refresh the Version Matrix Yourself

Because Spring releases new versions frequently, **always double-check before creating a real project**. The official links below let you verify without memorizing the numbers in this lesson:

1. [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) — Java, Spring Framework, Maven/Gradle, and Servlet containers supported on the current branch.
2. [Spring Boot — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html) — actual versions managed by Boot, including `spring-ws-core` and `spring-ws-security`.
3. [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html) — reference for projects on the Spring 6 generation.
4. [Spring Boot 3.5 — Managed Dependencies](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html) — reference for Spring-WS 4.1.x and related modules.
5. [Spring Boot — Web Services](https://docs.spring.io/spring-boot/reference/io/webservices.html) — starters, auto-configuration, WSDL exposure, `WebServiceTemplate`.
6. [Spring Boot — Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html) — starter names and changes/deprecations across branches.
7. [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — which Gradle version runs on which JDK.
8. [Spring Framework 7.0 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-7.0-Release-Notes) — Java/Jakarta baseline and changes when upgrading to Spring 7.
9. [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) — major changes when moving from Boot 3 to Boot 4.
10. [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/reference/) — endpoints, WSDL, SOAP clients, interceptors, WS-Security, and Spring-WS-specific concepts.

The version examples in this lesson were verified on **November 27, 2026**. Beyond this date, identify the appropriate stable/maintenance versions for your needs and re-verify dependency coordinates instead of assuming an older patch line should still be used.

## Key Takeaways

**Choose Spring Boot first, let Boot's BOM manage Spring Framework and Spring-WS; then verify JDK, Maven/Gradle, Servlet/Jakarta, JAXB, SOAP client, and WS-Security compatibility together.** Minimum Java does not tell the whole story, and a passing build does not guarantee contract-compliant SOAP exchanges.

With **contract-first** Spring Web Services, framework versions must be chosen so that **XSD/WSDL remain unbroken**, endpoints/JAXB accept the exact payload, SOAP clients exchange proper Envelopes/Faults, and security interceptors verify signatures, certificates, and timestamps. Periodically checking official docs, running the dependency tree, and running integration tests in a production-like environment is how stable enterprise SOAP services are maintained.
