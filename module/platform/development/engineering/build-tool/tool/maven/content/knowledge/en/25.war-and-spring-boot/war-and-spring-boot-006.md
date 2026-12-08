# Spring Boot Parent vs. Importing Dependency Management BOM in Maven

With Maven, a Spring Boot project can receive a curated set of tested dependency versions in two ways: (1) **inheriting `spring-boot-starter-parent`**; or (2) **importing the `spring-boot-dependencies` BOM** into `dependencyManagement`. Both usually allow declaring `spring-boot-starter`, `spring-boot-starter-test`, and many other libraries without specifying individual `<version>` tags, provided they target the same Spring Boot release.

**However, parent inheritance and BOM import are NOT equivalent.** Spring Boot Starter Parent is a POM inherited by Maven, supplying dependency management, versions, and plugin configurations, compiler defaults, resource filtering, and the `spring-boot:repackage` execution. A BOM import only imports **`dependencyManagement` entries**; it **does not import `pluginManagement`, `build/plugins`, executions, or BOM properties the way a parent does**. Therefore, a BOM-only application may compile yet only produce a plain JAR that cannot run via `java -jar` if the Spring Boot Maven Plugin is not configured.

This lesson explains both models, when to choose each, how to use a corporate parent, overriding dependency versions, configuring compiler/plugins, building executable JARs and WARs, and hands-on practice with **two Java 17 applications sharing identical source code**. Examples use Spring Boot **3.5.7** (a real release published on 2025-10-23), Maven 3.9.x, and Java 17+. This version is pinned for lab reproducibility and **is not claimed to be the latest version**.

## 1. Distinguishing Components in a Spring Boot POM

| Component | Meaning | What It Does NOT Do Automatically |
| --- | --- | --- |
| `<parent>` | Selects a parent POM for Maven model inheritance | Cannot have two direct parents |
| `spring-boot-starter-parent` | Parent providing Boot dependency management + build defaults | Does not automatically add every Spring starter to the app |
| `spring-boot-dependencies` | BOM managing versions of Boot and related libraries | Does not automatically configure Maven plugins on import |
| `<dependencyManagement>` | Declares default version/scope/exclusions for matching dependencies | Does not download undeclared dependencies |
| `<dependencies>` | Declares dependencies the project actually uses | Does not control JAR repackaging |
| `<pluginManagement>` | Manages plugin versions/configs/executions when plugins are used | Does not automatically invoke every plugin goal |
| `<build><plugins>` | Declares active plugins and execution bindings | Does not automatically add the Spring BOM |
| `spring-boot-maven-plugin` | Goals such as `run`, `repackage`, `build-image` | Does not automatically run `repackage` just from BOM import |
| `spring-boot-starter` | Starter dependency providing basic Boot runtime | Not a parent or BOM |
| `maven-compiler-plugin` | Compiles with a specific Java target/release | Does not get version/config automatically from BOM import |

**Formula to remember:** *parent = inheritance of the Maven project model; BOM import = importing only dependency management entries*. This is a fundamental Maven rule, not a Spring Boot-specific limitation.

### 1.1. Why Do Both `starter-parent` and `dependencies` BOM Exist?

`spring-boot-starter-parent` is a convenient parent POM that itself inherits from `spring-boot-dependencies`. The Spring Boot dependency BOM contains curated versions of Spring Framework and many third-party libraries. Using the parent gives you dependency management **alongside** opinionated build defaults provided by Spring Boot. Using BOM import gives you dependency version management **without imposing the Starter Parent's build policy**.

Diagram:

```text
A. USING STARTER PARENT

your-app (pom.xml)
  └── parent: spring-boot-starter-parent:3.5.7
         ├── parent: spring-boot-dependencies:3.5.7
         ├── dependencyManagement
         ├── compiler, resource filtering, encoding defaults
         ├── pluginManagement and repackage execution
         └── other build conventions

B. IMPORTING BOM

your-app (pom.xml)
  ├── parent: corporate-parent (optional)
  ├── dependencyManagement
  │      └── import spring-boot-dependencies:3.5.7
  └── build/plugins managed by app or corporate parent
         ├── compiler, Surefire, Resources, JAR/WAR plugins
         └── spring-boot-maven-plugin:repackage if needed
```

In diagram B, a corporate parent is optional. If no parent is declared, the project still inherits Maven's Super POM; BOM import only updates dependency management.

## 2. Inheriting Spring Boot Starter Parent

To use the Starter Parent, the POM sets:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.7</version>
    <relativePath/>
</parent>
```

An empty `<relativePath/>` stops Maven from trying to resolve `../pom.xml` as a local parent when it is not the Spring Boot Starter Parent. Maven resolves the parent through configured repositories if no matching local source is provided.

Per the Spring Boot 3.5 Maven Plugin guide, the Starter Parent provides:

- Java 17 as the default compiler level in the Boot 3.5 line; adjustable via `java.version`.
- UTF-8 source encoding.
- Compiler `-parameters` flag to retain parameter names for reflection/binding.
- Library version management through the parent chain containing `spring-boot-dependencies`.
- A preconfigured `spring-boot:repackage` execution with ID `repackage`.
- Proper resource filtering for `application.properties` and `application.yml`, using `@...@` Maven delimiters so Spring placeholders are not broken.
- Other helpful plugin defaults/profiles, depending on release.

**Note:** "preconfigured repackage execution" does not mean you only need the parent and can omit the Spring Boot Maven Plugin. For simple projects, you still declare **`spring-boot-maven-plugin` under `build/plugins`**, without declaring an execution manually because the parent manages it.

### 2.1. Declaring Dependencies Without Versions

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Both are dependencies with managed versions. However, **the parent does not automatically pull in undeclared starters**: if you need Spring Web, Data JPA, or Security, the project must still add the corresponding starter under `<dependencies>`. Conversely, a library outside the BOM list may still require an explicit version.

## 3. Importing the Spring Boot BOM Instead of Inheriting the Parent

Standard Maven syntax:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.5.7</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is not a standalone POM; it goes inside `<project>`. `type=pom` indicates a POM artifact; `scope=import` inside `dependencyManagement` instructs Maven to import the BOM's dependency management entries.

When the project declares `spring-boot-starter`/`spring-boot-starter-test` in `<dependencies>`, versions resolve from the imported BOM. **You do not need to write versions for managed starters**, and there is no reason to declare the BOM as a compile/runtime dependency.

### 3.1. What Is Not Imported

Importing the BOM **does not** bring in:

- `<build>`, `<plugins>`, and `<pluginManagement>` of the BOM.
- The `spring-boot:repackage` execution from Starter Parent.
- Compiler Plugin version/`release`/`parameters` from Starter Parent.
- Starter Parent's Maven resource filtering rules.
- Properties from the BOM via inheritance for child POM overrides.
- Maven profiles/build policies from the Spring Boot parent.

Therefore, if an organization has a corporate parent enforcing Compiler, Surefire, Checkstyle, JaCoCo, Enforcer, etc., and only wants Boot library versions, BOM import is the right fit. The corporate parent continues controlling build plugins and their versions.

### 3.2. Plugins Still Need Proper Versions and Executions

In a BOM-only project, the snippet below **is not enough to guarantee repackaging**:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <version>3.5.7</version>
</plugin>
```

It only declares the plugin. Without an execution or lifecycle binding, Maven `package` may still produce a plain JAR. For an executable Boot JAR, add:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <version>3.5.7</version>
    <executions>
        <execution>
            <id>repackage</id>
            <goals>
                <goal>repackage</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

The `repackage` goal has default phase `package` in plugin metadata, so `<phase>package</phase>` is not mandatory in this execution. The Maven JAR Plugin creates the base archive; the Spring Boot plugin **repackages** it into an executable archive. This configuration is used in the complete BOM-only POM in the hands-on section.

## 4. Full Comparison Table

| Criterion | Inheriting `spring-boot-starter-parent` | Importing `spring-boot-dependencies` BOM |
| --- | --- | --- |
| Declaration | `<parent>` | `<dependencyManagement>` + `type=pom` + `scope=import` |
| Managed dependency versions | Yes | Yes |
| Automatically adds dependencies to classpath | No | No |
| Brings build configuration | Yes, via inheritance | No |
| Manages compiler Java defaults | Yes, per parent | Only if app/corporate parent declares them |
| Resource filtering conventions | Yes, per parent | Not imported |
| Maven plugin version management | Yes, in parent chain | Not imported |
| Boot Plugin `repackage` execution | Preconfigured in parent; active when plugin declared | Declare manually or via another parent |
| Plugin declarations in app | Still needed for plugins outside lifecycle defaults | Still needed |
| Can use corporate parent directly | Cannot have two direct parents | Yes |
| Override managed version via Boot property | Possible via inherited property `slf4j.version` | Does not work equivalently; use `dependencyManagement` |
| Ease of starting a new Boot project | Very convenient | More build configuration |
| Independent control over Maven policy | Via parent/overrides | High; corporate parent manages itself |
| Produces executable JAR | Yes, when Boot plugin runs | Yes, if Boot plugin/`repackage` is configured |
| Recommended for library JARs | Possible, though repackage unneeded for libraries | Convenient to manage libraries with BOM without forcing repackage |

Neither approach is inherently "wrong". Parent inheritance suits cases where you accept Boot defaults; BOM fits when you must keep an organizational parent and manage build configuration yourself.

## 5. Hands-On: Two Java 17 Maven Projects with Identical Functionality

The exercise comprises two projects:

- `boot-parent-demo` using the Starter Parent.
- `boot-bom-demo` using BOM import and **not** inheriting the Starter Parent.

Both share **the exact same three source/resource/test files** and identical Java behavior. We run `SpringApplication` without starting a web server and print `boot-mode=READY` from an `ApplicationRunner`. After building, inspect the Boot-repackaged JAR and run it with `java -jar`.

Environment: JDK 17+, Maven 3.9.x, and repository access for Spring Boot 3.5.7 and Maven plugins. Once built, running the resulting JAR requires neither an IDE nor Maven.

Structure:

```text
boot-parent-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/boot/DemoApplication.java
    │   └── resources/application.properties
    └── test/java/vn/example/boot/DemoApplicationTest.java

boot-bom-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/boot/DemoApplication.java
    │   └── resources/application.properties
    └── test/java/vn/example/boot/DemoApplicationTest.java
```

### 5.1. Complete POM of `boot-parent-demo`

File `boot-parent-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.7</version>
        <relativePath/>
    </parent>

    <groupId>vn.example</groupId>
    <artifactId>boot-parent-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter</artifactId>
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

This is a complete POM. The `spring-boot-maven-plugin` version and `repackage` execution come from the parent's plugin management. There is no need to repeat `<executions>` just to invoke default `repackage`.

### 5.2. Complete POM of `boot-bom-demo`

File `boot-bom-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>boot-bom-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <spring-boot.version>3.5.7</spring-boot.version>
        <java.version>17</java.version>
        <maven.compiler.release>${java.version}</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
            <artifactId>spring-boot-starter</artifactId>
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
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                    <parameters>true</parameters>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
                <version>${spring-boot.version}</version>
                <executions>
                    <execution>
                        <id>repackage</id>
                        <goals>
                            <goal>repackage</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

Points to read carefully:

1. `<spring-boot.version>3.5.7</...` is a **project-defined** property used for both the BOM import and Spring Boot Maven Plugin, keeping their versions aligned.
2. `<java.version>17</...` **does not automatically affect the compiler just because a BOM is imported**. Here the project explicitly sets `maven.compiler.release=${java.version}`, and the Compiler Plugin uses `<release>${maven.compiler.release}</release>`.
3. `<parameters>true</parameters>` reproduces compiler parameter metadata, useful for Spring binding.
4. Surefire/Resources/JAR/Clean Plugin versions are **explicitly pinned** because BOM import does not import `pluginManagement`.
5. The Spring Boot Maven Plugin **has its own version and execution**, ensuring `mvn package` actually repackages the JAR.
6. `spring-boot-starter`/`spring-boot-starter-test` still omit versions because the BOM manages them.
7. Resource filtering is not enabled in the example POM since `application.properties` uses no Maven placeholders; this keeps both projects functionally identical at runtime.

In projects with a corporate parent, many of the version/plugin configurations shown here can be centralized in the internal parent rather than copied into every module.

### 5.3. Complete Java Source Used by Both

File `src/main/java/vn/example/boot/DemoApplication.java`:

```java
package vn.example.boot;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.Banner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class DemoApplication {

    public static void main(String[] args) {
        SpringApplication app = new SpringApplication(DemoApplication.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setBannerMode(Banner.Mode.OFF);
        app.run(args);
    }

    public static String status() {
        return "boot-mode=READY";
    }

    @Bean
    ApplicationRunner startupStatus() {
        return args -> System.out.println(status());
    }
}
```

This is a real Spring Boot app starting an `ApplicationContext`, without a servlet/web server because `WebApplicationType.NONE` is set. `ApplicationRunner` prints a deterministic line after context startup. It is recognized by the Spring Boot Maven Plugin to produce an executable JAR with the Boot loader when `repackage` runs.

### 5.4. Resources and JUnit Test

File `src/main/resources/application.properties`:

```properties
spring.main.banner-mode=off
logging.level.root=OFF
```

This file uses no Maven placeholders, so filtering is unnecessary. `SpringApplication` in Java also turns off the banner; logging config here reduces unrelated startup output. In other environments, stderr warnings may still appear; **do not mistake the single application output line for the entire JVM log**.

File `src/test/java/vn/example/boot/DemoApplicationTest.java`:

```java
package vn.example.boot;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DemoApplicationTest {
    @Test
    void expectedStatus() {
        assertEquals("boot-mode=READY", DemoApplication.status());
    }
}
```

This is a **plain unit test** of the `status()` method; it **does not start a Spring context in JUnit**. The test verifies the code and JUnit provider/Surefire; verifying the Spring context and Boot executable JAR happens via `java -jar`. In real applications, add `@SpringBootTest` or integration tests when validating auto-configuration/bean wiring.

### 5.5. Maven and Java Commands

Open a terminal in `boot-parent-demo`:

```bash
java -version
mvn --version
mvn -B clean verify
java -jar target/boot-parent-demo-1.0.0.jar
```

Then switch to `boot-bom-demo` and run:

```bash
java -version
mvn --version
mvn -B clean verify
java -jar target/boot-bom-demo-1.0.0.jar
```

**Applications in both projects print the following stdout line** if build and startup succeed:

```text
boot-mode=READY
```

This is **the line printed by `ApplicationRunner`**; Maven/Java logs may contain additional content depending on the environment. `mvn clean verify` runs compilation, unit tests, and the `package` phase, where the Boot `repackage` execution builds the executable archive. When Java 17+ launches the JAR, the Boot loader starts the `ApplicationContext` and runs the runner.

Key output files:

```text
boot-parent-demo/target/boot-parent-demo-1.0.0.jar
boot-bom-demo/target/boot-bom-demo-1.0.0.jar
```

These are relative paths **on the filesystem per project**, not two JARs in the same directory. The plugin may preserve the pre-repackage JAR with a `.jar.original` suffix; do not use `.original` to test the executable Boot app.

## 6. Verifying the JAR Was Repackaged Properly

A Spring Boot 3.5 executable JAR typically has the layout:

```text
META-INF/MANIFEST.MF
BOOT-INF/classes/vn/example/boot/DemoApplication.class
BOOT-INF/classes/application.properties
BOOT-INF/lib/...
org/springframework/boot/loader/...
```

In each project after `package`:

```bash
jar tf target/boot-parent-demo-1.0.0.jar
```

Or:

```bash
jar tf target/boot-bom-demo-1.0.0.jar
```

These are **key entries to look for in the listing**, not the complete stdout. The JAR may also contain Maven metadata, index layers, and many dependencies.

### 6.1. `Main-Class` and `Start-Class` of Spring Boot

An executable JAR manifest generated by Spring Boot 3.5 typically has entries like:

```text
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: vn.example.boot.DemoApplication
```

- `Main-Class` is usually the **Boot loader**, not directly the application class.
- `Start-Class` points to the application entry point.
- `BOOT-INF/lib` holds nested runtime JARs that the Boot loader knows how to load.
- `BOOT-INF/classes` holds application classes and resources.

Setting `Main-Class` in the Maven JAR Plugin to `vn.example.boot.DemoApplication` while keeping a nested JAR layout can break the loader mechanism. Let the **Spring Boot Maven Plugin** manage the manifest of the repackaged archive.

### 6.2. When BOM-Only Is Missing `repackage`

If you only have BOM import, `<dependencies>`, and `<plugin>spring-boot-maven-plugin</plugin>` **without an execution**, `mvn package` may build a plain JAR containing only:

```text
vn/example/boot/DemoApplication.class
application.properties
META-INF/MANIFEST.MF
```

A regular JAR may fail to run with `java -jar`: `Main-Class` can be missing and runtime dependencies are not embedded in the expected layout. On `no main manifest attribute` or missing Boot loader errors, inspect the `repackage` execution and Maven build log before altering libraries in the BOM.

### 6.3. Do Not Accidentally Run `repackage` Twice

With Starter Parent, execution ID `repackage` is already managed. Adding an execution with a different ID on the same plugin can cause the goal to execute twice in the same phase. To customize the existing execution (e.g., adding a classifier), use **the exact `<id>repackage</id>`** so Maven merges by execution ID rather than creating an unintended second execution.

Once an execution is declared in the POM, `mvn clean verify` is usually sufficient. Running `mvn package spring-boot:repackage` can invoke the goal directly **a second time** on a build that already binds it; avoid doing so without clear intent.

## 7. Differences in Version Overrides: Inherited Properties vs. BOM Import

One of the trickiest points is that properties like `slf4j.version` or `jackson.version` appear in Spring Boot dependency management, yet **overrides behave differently between the two models**.

### 7.1. When Inheriting Starter Parent

A child project can override a property used by the parent to define managed versions. Example **syntax illustration**, not a recommendation to swap libraries:

```xml
<properties>
    <java.version>17</java.version>
    <slf4j.version>2.0.17</slf4j.version>
</properties>
```

When that property is actually used by the Boot parent to manage a library, the child's value participates in effective `dependencyManagement`. Verify actual resolved versions with `mvn dependency:tree`, as parent/child/profiles may have other overrides.

**Compatibility warning:** Spring Boot curates a tested set of versions. Upgrading/downgrading core libraries individually (Spring Framework, SLF4J, Jackson, Tomcat, etc.) can introduce binary incompatibility, auto-configuration failures, or security regressions. Require clear justification, tests, changelog review, and policy approval.

### 7.2. When Importing the BOM Without Starter Parent

If a POM only imports `spring-boot-dependencies`, declaring:

```xml
<properties>
    <slf4j.version>2.0.17</slf4j.version>
</properties>
```

**does not override managed entries via inherited properties the way the parent model does**. Spring Boot Maven docs explicitly note this limitation. A BOM import only brings in dependency management entries already resolved in the BOM's context.

To override a dependency, declare a **direct entry in `dependencyManagement` before the BOM import**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.17</version>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.5.7</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This snippet **illustrates precedence**, and is not required for the two runnable POMs. It only overrides `org.slf4j:slf4j-api`, without adjusting all related artifacts in that framework. To replace an entire release train, import a BOM managing that group before the Spring Boot BOM per Boot documentation.

### 7.3. Order of BOM Imports Matters

When two imported BOMs manage the same dependency, Maven applies precedence rules; for duplicate imported entries without a direct overriding declaration, the BOM appearing earlier typically takes precedence. Direct managed dependencies in the project, parent management, and explicit dependency versions can also affect resolution.

To minimize surprises:

1. Import only the BOMs you need.
2. Declare intentional direct managed overrides explicitly.
3. Verify resolved versions with `dependency:tree` and `effective-pom`.
4. Keep the Spring Boot BOM and Boot Maven Plugin aligned on major/minor/patch per tested release.
5. Do not rely on an undefined property inside a POM importing a BOM.

**Distinction:** `spring-boot.version` in the BOM-only POM in Section 5 is a self-defined project property controlling the **BOM coordinate version** and **plugin version**; that is completely valid. What is not equivalent is setting a child property expecting to override **values internal to entries already imported from the BOM**.

## 8. When a Company Has a Corporate Parent

Each Maven project can have only **one direct parent**. Thus, the following is **intentionally invalid**:

```xml
<!-- Cannot have two direct parent elements in the same project -->
<parent>...corporate-parent...</parent>
<parent>...spring-boot-starter-parent...</parent>
```

Two valid strategies:

### 8.1. Corporate Parent Inherits Spring Boot Parent

```text
app
 └─ corporate-parent:2.1.0
      └─ spring-boot-starter-parent:3.5.7
           └─ spring-boot-dependencies:3.5.7
```

The corporate parent can layer `pluginManagement`/Enforcer/JaCoCo/supply-chain policies atop Boot defaults, and apps inherit the corporate parent. Suitable when most modules in the organization are Boot apps and the organization accepts Boot parent as the base.

### 8.2. Independent Corporate Parent, App Imports Boot BOM

```text
app
 ├─ corporate-parent:2.1.0 (compiler, tests, code quality)
 ├─ dependencyManagement/import: spring-boot-dependencies:3.5.7
 ├─ dependencies: spring-boot-starter, spring-boot-starter-test
 └─ spring-boot-maven-plugin:repackage (if executable app)
```

The organization keeps a shared parent across Java libraries, Spring Boot services, and other modules; Boot only manages dependency versions. The trade-off is aligning plugin versions/bindings in the corporate parent or per app.

**Corporate coordinates in both diagrams are conceptual examples**, not published artifacts to resolve. The two runnable POMs in Section 5 require no corporate parent and can run directly.

### 8.3. Parent vs. Aggregator

A POM with `<modules>` only acts as a reactor aggregator; modules do not automatically inherit from it without `<parent>`. When multiple services in a repository use different Boot BOMs, inspect each module's **effective POM**, not just the aggregator POM.

## 9. Resource Filtering: Spring Placeholders vs. Maven Placeholders

The parent defines special Maven Resources Plugin conventions to prevent collisions between Spring and Maven placeholders.

Example `application.properties`:

```properties
service.name=@project.name@
spring.datasource.url=${DB_URL:jdbc:h2:mem:demo}
```

In a project with properly configured Maven filtering:

- `@project.name@` is a placeholder Maven can replace with the project name when **filtering is enabled and `@...@` delimiters are supported**.
- `${DB_URL:jdbc:h2:mem:demo}` is a **Spring Environment** placeholder evaluated by Spring at runtime, not something Maven build should replace.
- If a BOM-only project enables Resources Plugin filtering with default `${*}` delimiters without care, Maven risks altering values meant for Spring.

**Do not enable `<filtering>true</filtering>` for binary resources** like images, ZIPs, or fonts; text filtering can corrupt bytes. Teams can separate filtered resources from unfiltered resources.

In the runnable example, `application.properties` only contains `spring.main.banner-mode` and `logging.level.root` with no placeholders; therefore, despite differing defaults, parent and BOM setups behave identically.

### 9.1. Java Release and `-parameters`

Spring Boot 3.5 requires Java 17 or higher. The parent sets compiler defaults; a BOM-only POM should declare explicitly:

```xml
<properties>
    <java.version>17</java.version>
    <maven.compiler.release>${java.version}</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

and the Compiler Plugin:

```xml
<configuration>
    <release>${maven.compiler.release}</release>
    <parameters>true</parameters>
</configuration>
```

`--release 17` directs the compiler to target Java 17 APIs and class-file compatibility when the JDK supports it. `-parameters` retains parameter names so framework features/name-based binding work. It **does not install JDK 17**; Maven must still run on a compatible JDK.

## 10. WAR and Spring Boot: BOM Does Not Decide Artifact Type

This lesson belongs to the WAR and Spring Boot topic, so note that parent/BOM **does not decide** whether an application packages as a JAR or WAR. `<packaging>`, plugins, and source code/runtime contracts decide that.

For the two demos, `<packaging>jar</packaging>` and Boot `repackage` produce an executable JAR with `BOOT-INF/classes` and `BOOT-INF/lib`.

For a servlet application intended for WAR deployment, you typically must:

- Choose `<packaging>war</packaging>` and manage the Maven WAR Plugin.
- Add Web/Servlet stack dependencies matching the Spring Boot version.
- When deploying to an **external servlet container**, extend `SpringBootServletInitializer` and configure the embedded servlet container dependency scope per Boot guidance.
- If an **executable WAR** is needed, run Boot Maven Plugin `repackage` on the WAR archive and verify the loader/layout.
- Inspect `WEB-INF/classes`, `WEB-INF/lib`, and when applicable `WEB-INF/lib-provided`.

**Do not merely change `jar` to `war` in the console demo POM and claim it is a deployable web app.** You need controllers, servlet configuration, and real servlet container testing. This belongs to packaging design, not BOM import capabilities.

The Spring Boot Maven Plugin handles `repackage` for both executable JARs and WARs when configured properly. The parent supplies execution defaults; BOM-only requires binding the execution explicitly.

## 11. Migrating from Starter Parent to BOM-Only

A migration workflow to avoid "dependencies present, wrong JAR":

1. **Capture a baseline** via `mvn --version`, `help:effective-pom`, `dependency:tree`, test reports, and manifest/JAR layout.
2. Replace `spring-boot-starter-parent` with the desired corporate parent (if any), or remove the explicit parent.
3. Import `spring-boot-dependencies` for the same Spring Boot release in `dependencyManagement`.
4. Keep starter dependencies as before; do not add explicit versions to Boot-managed artifacts.
5. Restore Java release/encoding/`-parameters` and Maven plugin versions/configs previously supplied by the old parent.
6. Configure `spring-boot-maven-plugin` **with the matching version** and bind `repackage` if an executable archive is needed.
7. Check resource filtering; separate Maven `@...@` from Spring `${...}`.
8. Convert property-based dependency overrides to direct `dependencyManagement`/BOM precedence if needed, with review.
9. Run `mvn -B clean verify` and inspect Surefire/Failsafe logs to confirm tests actually ran.
10. Verify JAR/WAR output and `java -jar` outside an IDE.
11. Ensure CI/deploy uses the exact verified artifact rather than rebuilding a different binary.
12. Once verified, apply the pattern to remaining modules by compatible groups.

If migrating back from BOM-only to Starter Parent, **do not keep a `repackage` execution with a different ID** alongside the parent's managed execution; it can run twice. Use the effective POM to clean up redundant plugin configs carefully.

## 12. Debugging with Maven: Inspecting Effective POM and Actual Artifacts

From each project:

```bash
mvn --version
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn dependency:tree
mvn -B clean verify
```

Help/Dependency Plugin goals may require repository downloads. The effective POM reveals the model after merging, inheritance, and imports, yet **does not prove every goal executed**. Check the build log to confirm `compiler:compile`, `surefire:test`, `jar:jar`, and `spring-boot:repackage` ran the right number of times with the expected versions.

### 12.1. Checklist Comparing Two Effective POMs

| Item | With Parent | With BOM |
| --- | --- | --- |
| Spring Boot managed versions | From parent/BOM chain | From imported BOM |
| Compiler Plugin version | Inherited from parent | Manual / corporate parent |
| Java release | Boot defaults and `java.version` | Explicit `release`/property |
| Resources Plugin | Includes Boot filtering conventions | Per explicit/corporate configuration |
| Surefire | Managed by parent | Explicit/corporate version |
| Boot Maven Plugin version | Managed by parent | Pinned `3.5.7` |
| Repackage execution | Supplied by parent when plugin used | Declared goal/execution manually |
| Build output | Executable Boot archive if plugin runs | Executable Boot archive only if `repackage` runs |

Beyond the effective POM, run:

```bash
mvn dependency:tree -Dincludes=org.springframework.boot
```

to view Boot versions, and full `mvn dependency:tree` when diagnosing transitive conflicts. If a corporate parent or profiles intervene, two projects can resolve different dependency versions even with the same Spring Boot BOM.

### 12.2. Checking Manifest and Archive

After `package`, run:

```bash
jar tf target/boot-parent-demo-1.0.0.jar
```

or substitute the BOM project's JAR name. In an executable Boot archive, look for `BOOT-INF/classes`, `BOOT-INF/lib`, and `org/springframework/boot/loader`. If absent, check the `repackage` goal before blaming managed dependency versions.

`mvn spring-boot:run` runs the application using the build classpath and **is not proof** that the packaged JAR is executable. Always smoke-test the actual JAR with `java -jar`.

## 13. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Imported BOM but starters report missing version | BOM placed wrongly or missing `type=pom`/`scope=import` | Check `dependencyManagement` and effective POM |
| Starter missing from classpath | Only imported BOM without declaring dependency | Add starter to `dependencies` |
| Both Boot parent and corporate parent present | Two direct `<parent>` tags are invalid | Pick one parent; use BOM import or parent chain |
| BOM-only reports outdated compiler source/target | Missing Compiler Plugin version/release | Pin compiler, `release=17` |
| BOM-only `java.version=17` has no effect | Property not wired to compiler | Wire property into `maven.compiler.release`/config |
| BOM-only JAR fails `java -jar` | Missing `spring-boot:repackage` | Bind execution + verify JAR layout |
| Boot Maven Plugin lacks version | BOM import does not manage plugins | Pin plugin version / corporate `pluginManagement` |
| Parent uses plugin config but `repackage` doesn't run | Plugin not actually declared or skipped | Declare Boot Maven Plugin in `build/plugins` |
| `repackage` runs twice | Added new execution alongside parent's `repackage` ID | Merge with same ID or remove duplicate |
| `slf4j.version` does not override in BOM-only | BOM import lacks parent property inheritance | Direct `dependencyManagement` override before BOM |
| `${DB_URL}` placeholder substituted wrongly | Maven filtering collides with Spring runtime placeholder | Configure `@...@` or disable Maven filtering |
| `NoClassDefFoundError` after upgrading dependency | Version override broke binary compatibility or missing library | Check dependency tree/runtime JAR |
| `BOOT-INF/lib` missing runtime lib | Unexpected scope/exclusion/repackage | Inspect POM graph and JAR archive |
| Using Spring Boot Plugin 4.x with BOM 3.5 | Unverified version divergence | Align plugin with Spring Boot release |
| WAR fails to run/deploy | Wrong servlet initializer/scope/WAR Plugin/container | Check packaging contract and test container |
| Maven succeeds yet runs no tests | Plugin/provider/skip flags/test patterns | Check Surefire reports and counts |

### 13.1. When Should You Avoid Spring Boot Starter Parent?

- An organization already standardized an independent parent across multiple module types and does not want that parent inheriting Boot.
- The project only needs Boot-managed dependency versions while outputting a **library JAR** or an artifact not needing the executable Boot loader.
- The build needs compiler/Surefire/resources/packaging policies incompatible with Boot defaults where overrides become hard to maintain.
- A monorepo with multiple version trains/frameworks must coordinate BOMs explicitly.

Conversely, for a new Spring Boot application without a mandatory corporate parent and aiming to minimize POM boilerplate, Starter Parent is convenient and officially recommended by Boot.

## 14. Practice Questions and Answers

**Q1.** Why can `spring-boot-starter-test` be declared without a version in both parent and BOM import setups?

**Answer:** Because both provide the corresponding dependency management. However, the test dependency must still be declared in `dependencies`.

**Q2.** Does importing `spring-boot-dependencies` automatically add the `spring-boot:repackage` execution to the project?

**Answer:** No. BOM import only transfers `dependencyManagement` entries; Boot plugin goals/versions must be declared in the app POM or corporate parent.

**Q3.** Does Maven allow declaring both a corporate parent and the Spring Boot parent directly?

**Answer:** No. Each POM has one direct parent. You can form a parent chain or use corporate parent + Boot BOM import.

**Q4.** A BOM-only project sets `<java.version>17</java.version>`. Does that automatically force the compiler to target release 17?

**Answer:** Not yet. The POM or corporate parent must reference the property in the Compiler Plugin's `release` or `maven.compiler.release`.

**Q5.** Why can a parent-style `slf4j.version` override fail to work when only importing the BOM?

**Answer:** BOM import does not inherit the BOM's property model like a parent does; use a direct `dependencyManagement` override or a higher-precedence imported BOM with review.

**Q6.** With the same BOM 3.5.7, do two projects always produce the same JAR type?

**Answer:** No. Packaging and Maven plugin executions are build configurations; they can differ completely even with identical dependencies.

**Q7.** Must a Java library module that only wants Boot-managed dependency versions bind `repackage`?

**Answer:** No. Standard library JARs are normally resolved by Maven/Gradle consumers; an executable Boot loader is unneeded unless product design requires it.

**Q8.** After migrating parent → BOM-only, `mvn clean verify` passes, yet the JAR lacks `BOOT-INF/lib`. What should you check first?

**Answer:** Whether `spring-boot-maven-plugin:repackage` is bound and running, then check artifact path/manifest. There is no immediate reason to change the BOM version.

**Q9.** Why let Maven filtering target `@project.version@` while letting Spring handle `${DB_URL:...}`?

**Answer:** The two placeholders belong to two different stages: Maven build time and Spring runtime. Maven filtering with the wrong delimiters can overwrite or break Spring placeholders.

**Q10.** Which approach is simpler for starting a new Boot app without a corporate parent, and which fits when a corporate parent exists?

**Answer:** Starter Parent is usually simpler for new apps; BOM import fits with a corporate parent, provided required plugins, versions, and executions are configured.

## 15. Official Documentation

- [Spring Boot 3.5 — Maven Plugin: Inheriting the Starter Parent / Without the Parent](https://docs.spring.io/spring-boot/3.5/maven-plugin/using.html)
- [Spring Boot 3.5 — Packaging Executable Archives](https://docs.spring.io/spring-boot/3.5/maven-plugin/packaging.html)
- [Spring Boot 3.5 — Build Systems / Dependency Management](https://docs.spring.io/spring-boot/3.5/reference/using/build-systems.html)
- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 3.5 — Building an Executable Jar with Maven](https://docs.spring.io/spring-boot/3.5/how-to/build.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Spring Boot 3.5.7 release announcement](https://spring.io/blog/2025/10/23/spring-boot-3-5-7-available-now)
