# Spring Boot Maven Plugin and the Purpose of `repackage`

## 1. The Spring Boot Packaging Problem

In Maven, a `packaging=jar` project is normally packaged by the Maven JAR Plugin into a JAR containing the application's `.class` files and resources. Dependencies such as Spring Framework, Jackson, or logging libraries remain separate JARs; having only an ordinary JAR does not mean you have the entire runtime classpath needed to run from a single file.

**Spring Boot Maven Plugin** is the plugin with coordinates `org.springframework.boot:spring-boot-maven-plugin`. The central goal of this lesson is **`spring-boot:repackage`**. It reads the JAR or WAR created by standard packaging and transforms it into an **executable archive**: embedding required libraries into the archive and adding the Spring Boot loader and metadata so it can launch via `java -jar`.

Practical goals:

- Simplify deployment: the application and runtime dependencies reside in a single JAR/WAR whose structure Boot understands.
- Avoid manually constructing long, error-prone `-classpath` arguments in production.
- Provide a bootstrap mechanism capable of loading nested JARs inside the archive.
- Keep release packaging tied to the exact source, Maven version, and dependency graph.
- Produce either an **executable JAR** or an **executable WAR** depending on deployment needs.

**Repackage does not compile Java, does not re-run unit tests, and does not automatically turn the application into a native binary.** It is a post-packaging step that modifies the archive's contents.

```text
Java sources + resources + dependencies
     |
     v
Maven compile / resources / test
     |
     v
Maven JAR Plugin or Maven WAR Plugin
     |     standard JAR/WAR
     v
Spring Boot Maven Plugin: repackage
     |
     +-- Spring Boot loader classes
     +-- BOOT-INF or WEB-INF structure
     +-- nested runtime dependency JARs
     +-- manifest Main-Class / Start-Class
     |
     v
Executable Spring Boot JAR/WAR
     |
     +-- java -jar ...
     +-- install / deploy / container workflow as appropriate
```

This lesson uses **Spring Boot 3.4.2** for Java 17 examples. This version is pinned for instructional stability and **is not claimed to be the latest release**. When upgrading versions, check the documentation for the matching Spring Boot Maven Plugin because parameters and defaults can change.

## 2. Plugin, Goal, Phase, and Packaging Are Distinct Concepts

| Concept | Example | Role |
| --- | --- | --- |
| Plugin | `spring-boot-maven-plugin` | Provides Spring Boot-related goals |
| Goal | `spring-boot:repackage` | Converts an existing JAR/WAR into an executable archive |
| Other goal | `spring-boot:run` | Runs the application in development mode |
| Other goal | `spring-boot:build-image` | Builds an OCI container image using buildpacks workflow |
| Phase | `package` | Point in the lifecycle where the archive is packaged |
| Packaging | `jar` or `war` | Selects the project's standard packaging mapping |
| Execution | `repackage` | A configured invocation of a goal bound to the lifecycle |
| Artifact | `app-1.0.jar`, `app-1.0-exec.jar` | Built file used to run or distribute |

A Maven lifecycle run consists of multiple phases. When running `mvn package`, Maven proceeds through compilation, testing, and goals bound to the `package` phase. In a properly configured Spring Boot project, **the JAR/WAR is built first, and then repackaged**.

Compare commands:

```bash
mvn clean package
mvn spring-boot:run
mvn spring-boot:repackage
mvn package spring-boot:repackage
```

- `clean package`: standard way to create the archive according to bound executions.
- `spring-boot:run`: launches from project/classpath during development; not proof that the JAR has been repackaged.
- `spring-boot:repackage` invoked directly: requires an existing input archive; does not automatically compile/package everything beforehand.
- `package spring-boot:repackage`: appropriate when invoking `repackage` manually and no automatic `repackage` execution has been configured yet. If already auto-bound, this risks running `repackage` twice.

The `repackage` goal has a default phase of `package`. However, whether it participates in the lifecycle automatically depends on **plugin configuration/execution**; merely adding a Spring Boot dependency or importing the BOM does not guarantee the goal runs.

## 3. Order Matters: The Archive Must Exist Before `repackage`

With `<packaging>jar</packaging>`:

```text
mvn clean package
  ├─ resources:resources
  ├─ compiler:compile
  ├─ compiler:testCompile
  ├─ surefire:test
  ├─ jar:jar              -> ordinary JAR
  └─ spring-boot:repackage -> executable JAR
```

With `<packaging>war</packaging>`, the corresponding packaging step is handled by the Maven WAR Plugin. `repackage` **does not replace the initial archive creation mechanism**. If it runs before the goal that produces the archive, you may encounter a missing source artifact error.

When multiple custom plugin executions share the `package` phase, check goal order, especially if the POM explicitly redeclares the JAR/WAR Plugin in an unusual way. With explicitly declared plugins serving similar roles, ensure the JAR/WAR Plugin creates its output **before** the Spring Boot Plugin.

**Practical rule:** once `repackage` is bound to the build, run `mvn clean package` and check the log. Do not "fix" missing source archive errors by calling `repackage` before building or copying an old JAR into `target/`.

## 4. Ordinary JAR vs. Executable Spring Boot JAR

An ordinary JAR might contain:

```text
META-INF/MANIFEST.MF
dev/course/BootRepackageApplication.class
dev/course/GreetingService.class
META-INF/maven/...
```

For a Spring Boot 3.4.x executable JAR layout, you typically see:

```text
boot-repackage-demo-1.0.0-SNAPSHOT.jar
├── META-INF/MANIFEST.MF
├── org/springframework/boot/loader/
│   └── launch/JarLauncher.class
└── BOOT-INF/
    ├── classes/
    │   └── dev/course/
    │       ├── BootRepackageApplication.class
    │       └── GreetingService.class
    ├── lib/
    │   ├── spring-boot-3.4.2.jar
    │   ├── spring-context-....jar
    │   └── ... (other dependency JARs)
    ├── classpath.idx (if present)
    └── layers.idx    (if present)
```

These items are representative entries, not an exhaustive list. ZIP entry order and certain metadata vary by plugin/version.

**`BOOT-INF/classes`** holds compiled application classes/resources; **`BOOT-INF/lib`** holds nested runtime dependency JARs. The Spring Boot loader knows how to locate libraries inside nested JARs and construct the application classloader.

A traditional Java classpath does not natively know to load classes from `BOOT-INF/classes` or unpack every JAR under `BOOT-INF/lib`. Therefore:

```bash
java -jar target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
```

is the standard way to run a Spring Boot executable JAR, whereas:

```bash
java -cp target/boot-repackage-demo-1.0.0-SNAPSHOT.jar dev.course.BootRepackageApplication
```

**is not equivalent**, because the standard JVM classpath does not use Boot's nested-archive loader in the same way.

### 4.1. `repackage` vs. Maven Shade Plugin

The Maven Shade Plugin typically merges/transforms dependency classes and resources via shading, with options for package relocation and resource transformers. The Spring Boot Plugin typically keeps dependency JARs **nested under `BOOT-INF/lib`** and adds a loader.

Both can produce a single archive containing runtime libraries, yet they use different structures and classloading mechanisms. You do not need the Shade Plugin just to run a typical Spring Boot app via `java -jar`; combining both plugins arbitrarily can cause archive/manifest conflicts.

## 5. Manifest and the `Main-Class` / `Start-Class` Launch Path

After repackaging, an executable JAR manifest typically contains entries similar to:

```text
Manifest-Version: 1.0
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: dev.course.BootRepackageApplication
Spring-Boot-Version: 3.4.2
Spring-Boot-Classes: BOOT-INF/classes/
Spring-Boot-Lib: BOOT-INF/lib/
```

These are **illustrative key entries**, not a verbatim real manifest dump. The plugin may add other metadata and line wrapping.

- **`Main-Class`** points to the **Spring Boot launcher** that the JVM invokes first.
- **`Start-Class`** specifies the application class launched after the classpath is prepared.
- **`Spring-Boot-Classes` / `Spring-Boot-Lib`** indicate where classes/dependencies live inside the archive.

For a WAR layout, `Main-Class` is typically `org.springframework.boot.loader.launch.WarLauncher`.

**Do not directly set `Main-Class` in the Maven JAR Plugin** to the application class name and expect the Spring Boot loader to boot properly: the `repackage` goal manages the manifest itself. If there are multiple `main` classes and the plugin cannot pick one, configure `mainClass` on the Spring Boot Plugin.

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <configuration>
        <mainClass>dev.course.BootRepackageApplication</mainClass>
    </configuration>
</plugin>
```

This is only a snippet placed inside `build/plugins`, not a complete POM. Remember to distinguish the **`mainClass` configuration** from the generated **`Start-Class` manifest attribute**.

## 6. Spring Boot Starter Parent Preconfigures the `repackage` Execution

Many Spring Boot applications use the parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.4.2</version>
    <relativePath/>
</parent>
```

This parent provides dependency/plugin management and preconfigures an execution with **ID `repackage`** for the Spring Boot Maven Plugin. Consequently, when using the starter parent, you usually only declare:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

Maven merges the parent configuration, and the `repackage` goal runs during the `package` phase per the parent setup.

**Do not add another execution with a different ID for the `repackage` goal** simply because you saw online examples using `<executions>`. If the parent already defines the execution, a new execution can cause duplicate runs. When customizing the inherited execution, use the matching **ID `repackage`**.

Distinctions:

| Setup | Result |
| --- | --- |
| Starter parent + Boot Plugin in `build/plugins` | `repackage` execution is configured |
| Only adding `spring-boot-starter` dependency | Does not guarantee Boot Plugin/`repackage` |
| Only importing `spring-boot-dependencies` BOM | Gives dependency versions, **does not provide plugin executions** |
| Internal parent + Boot Plugin with explicit goal | Can bind `repackage` if configured properly |
| Running only `spring-boot:run` | Runs app from project, does not prove an executable artifact is built |

## 7. A Runnable Java 17 Spring Boot Project from Scratch

The example is a **non-web Spring Boot application**: it initializes the Spring Context, prints a greeting via `CommandLineRunner`, and closes the Context. This approach verifies `java -jar` without needing a database, server, or port.

### 7.1. Directory Structure

```text
boot-repackage-demo/
├── pom.xml
└── src/
    ├── main/java/dev/course/
    │   ├── BootRepackageApplication.java
    │   └── GreetingService.java
    └── test/java/dev/course/
        └── GreetingServiceTest.java
```

Requires JDK 17+, a compatible Maven (e.g., Maven 3.9.x), and network access to download dependencies on the first run if not yet in the local cache. Save sources containing Vietnamese text in UTF-8.

### 7.2. Complete POM

Create `boot-repackage-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.2</version>
        <relativePath/>
    </parent>

    <groupId>dev.course</groupId>
    <artifactId>boot-repackage-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <java.version>17</java.version>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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

Key takeaways:

1. Parent 3.4.2 manages starter dependencies and the `repackage` execution; the Boot Plugin is declared in `build`.
2. `spring-boot-starter` supplies the Spring Boot runtime without configuring an HTTP server.
3. `spring-boot-starter-test` in `test` scope provides JUnit Jupiter for testing.
4. Java 17 and UTF-8 source encoding are configured explicitly.
5. The POM contains no custom `repackage` execution because the parent already supplies it.
6. The project uses no internal parent and requires no other files or modules to run.

### 7.3. GreetingService.java

Create `src/main/java/dev/course/GreetingService.java`:

```java
package dev.course;

import org.springframework.stereotype.Service;

@Service
public class GreetingService {
    public String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên không hợp lệ");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

`@Service` allows component scanning to create the bean. The `greet` method uses Java 17 APIs and guards against null/blank inputs.

### 7.4. BootRepackageApplication.java

Create `src/main/java/dev/course/BootRepackageApplication.java`:

```java
package dev.course;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class BootRepackageApplication {
    public static void main(String[] args) {
        try (ConfigurableApplicationContext context =
                     SpringApplication.run(
                             BootRepackageApplication.class, args)) {
            // Context will be closed after CommandLineRunner.
        }
    }

    @Bean
    CommandLineRunner greetingRunner(GreetingService service) {
        return args -> System.out.println(
                "APP_READY: " + service.greet(" Lan "));
    }
}
```

`SpringApplication` initializes the Context, executes `CommandLineRunner`, and returns the Context to `main`. The `main` method closes the Context via try-with-resources. Since the project has no embedded server, the process exits once finished.

**Stdout line generated by the program:**

```text
APP_READY: Xin chào, Lan!
```

Spring Boot may print a banner and startup logs depending on configuration; the run command below disables them to make the application output easy to see.

### 7.5. GreetingServiceTest.java

Create `src/test/java/dev/course/GreetingServiceTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServiceTest {
    private final GreetingService service = new GreetingService();

    @Test
    void greetsVietnameseName() {
        assertEquals("Xin chào, Lan!",
                service.greet(" Lan "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> service.greet(" "));
    }

    @Test
    void rejectsNullName() {
        assertThrows(IllegalArgumentException.class,
                () -> service.greet(null));
    }
}
```

These are **3 unit tests**; they do not start a Spring context or open network connections. Spring Boot's Surefire/parent plugin setup uses the test classpath with JUnit Jupiter to run them.

### 7.6. Building and Expected Results

From `boot-repackage-demo`:

```bash
mvn -version
mvn clean package
```

With a suitable JDK/Maven/registry, Maven compiles the code, runs 3 tests, and builds the executable Spring Boot JAR. Visible files include:

```text
target/classes/dev/course/BootRepackageApplication.class
target/classes/dev/course/GreetingService.class
target/test-classes/dev/course/GreetingServiceTest.class
target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
target/boot-repackage-demo-1.0.0-SNAPSHOT.jar.original
target/surefire-reports/
```

The `.jar.original` file is **a local backup typically produced when `repackage` replaces the primary artifact**. It is not an `original`-classified artifact intended for consumption via a Maven repository.

Corresponding test results in the log:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
... spring-boot-maven-plugin:3.4.2:repackage (repackage) ...
BUILD SUCCESS
```

These are **key metrics/phrases to look for**, not a verbatim full log.

### 7.7. Running the Repackaged JAR

```bash
java -jar target/boot-repackage-demo-1.0.0-SNAPSHOT.jar --spring.main.banner-mode=off --logging.level.root=OFF
```

The **exact stdout line** produced by application code:

```text
APP_READY: Xin chào, Lan!
```

Do not add JAR dependencies to the CLI classpath: the Spring Boot loader inside the executable archive manages nested libraries. If startup logs from some component still appear, distinguish them from the line printed by `CommandLineRunner`; logging output is not stable business stdout.

### 7.8. Inspecting Contents

```bash
jar tf target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
```

Look for entries:

```text
org/springframework/boot/loader/launch/JarLauncher.class
BOOT-INF/classes/dev/course/BootRepackageApplication.class
BOOT-INF/classes/dev/course/GreetingService.class
BOOT-INF/lib/spring-boot-3.4.2.jar
```

Do not assume the output contains only four entries. You will see many other dependency JARs, the manifest, and metadata. If the file only has `dev/course/*.class` at the root and no `BOOT-INF`, you may be inspecting an ordinary JAR that has not been repackaged.

## 8. Checking the Manifest with a Standalone Java 17 Program

Create `InspectBootJar.java` **outside the Spring Boot project**, in the folder containing the JAR or a test directory. It requires no libraries outside the JDK:

```java
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public class InspectBootJar {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Requires a JAR path");
        }

        try (JarFile jar = new JarFile(args[0])) {
            Manifest manifest = jar.getManifest();
            if (manifest == null) {
                throw new IllegalStateException("Missing manifest");
            }

            var attributes = manifest.getMainAttributes();
            System.out.println("Main-Class="
                    + attributes.getValue("Main-Class"));
            System.out.println("Start-Class="
                    + attributes.getValue("Start-Class"));

            boolean hasMainClass = jar.getEntry(
                    "BOOT-INF/classes/dev/course/"
                    + "BootRepackageApplication.class") != null;
            boolean hasNestedDependency = jar.stream().anyMatch(
                    entry -> entry.getName().startsWith("BOOT-INF/lib/")
                            && entry.getName().endsWith(".jar"));

            System.out.println("BootClass=" + hasMainClass);
            System.out.println("NestedDependency=" + hasNestedDependency);
        }
    }
}
```

Run from the location of `InspectBootJar.java`, passing the path to the JAR; if you placed the inspector at the project root:

```bash
java InspectBootJar.java target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
```

With the sample project, expected stdout:

```text
Main-Class=org.springframework.boot.loader.launch.JarLauncher
Start-Class=dev.course.BootRepackageApplication
BootClass=true
NestedDependency=true
```

The program verifies **the actual manifest and archive layout**. It is written for JARs; if used to inspect a WAR, the two `BOOT-INF` assertions will evaluate to `false` because a WAR uses `WEB-INF` paths. Do not use those `false` values to conclude a WAR is packaged incorrectly.

## 9. Without the Starter Parent: Configuring `repackage` Yourself

An organization with its own parent POM might only import the BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.4.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The BOM manages **dependency versions**; it does not add plugin executions. To have `repackage` run automatically in the Maven lifecycle, configure the Spring Boot Plugin with its version and execution:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
        </plugin>

        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
            <version>3.4.2</version>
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
```

These two snippets **belong inside a larger complete POM**, not a runnable POM on their own. The project must add `<project>`, coordinates, dependencies, and any required settings. Placing `maven-jar-plugin` before the Spring Boot Plugin in the list helps express the order of building the ordinary archive first and repackaging afterward. The `repackage` goal has a default phase of `package`; you may also write explicitly:

```xml
<execution>
    <id>repackage</id>
    <phase>package</phase>
    <goals>
        <goal>repackage</goal>
    </goals>
</execution>
```

**Do not add a second execution** for the same goal, and do not bind the goal to a phase before the input archive exists.

Differences between the two approaches:

| Feature | Starter parent | Importing Spring Boot BOM only |
| --- | --- | --- |
| Managed Spring dependencies | Yes | Yes |
| Parent build defaults | Yes | Not inherited automatically |
| Standard `repackage` plugin execution | Preconfigured when plugin is used | Must configure manually |
| Plugin version management | Includes parent defaults | Manage manually / via internal `pluginManagement` |
| Arbitrary internal parent | Only one direct parent allowed | Can use BOM alongside own parent |

Run `mvn help:effective-pom` whenever you suspect a parent POM, profiles, or `pluginManagement` changed behavior.

## 10. `exec` Classifier to Keep Both Ordinary JAR and Executable JAR

By default, `spring-boot:repackage` **sets no classifier**, so the executable archive replaces the project's primary artifact; the original JAR is typically renamed to a `.jar.original` backup file in the output directory.

This is suitable for an application meant only to be executed. However, a Spring Boot executable JAR puts application classes under `BOOT-INF/classes`, so **it should not be used as an ordinary library dependency** for another Java module.

If both variants are needed:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <configuration>
        <classifier>exec</classifier>
    </configuration>
</plugin>
```

With the starter parent, this configuration reuses the existing `repackage` execution. After `package`:

```text
target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
target/boot-repackage-demo-1.0.0-SNAPSHOT-exec.jar
```

- The file without a classifier is the ordinary JAR, usable as a normal classpath dependency.
- The file with classifier `exec` is the executable Boot JAR with nested dependencies/loader.
- If `attach=true` (default), Maven can `install`/`deploy` both the primary artifact and the executable attachment.
- To run the app, you must run `java -jar target/boot-repackage-demo-1.0.0-SNAPSHOT-exec.jar`.

A cleaner architectural alternative for many projects is **separating the library module from the boot-application module**. Other modules then depend on the library JAR, while the Boot app depends on the library and is repackaged for deployment.

### 10.1. `attach=false` and `skip` Are Not the Same as `classifier`

Example:

```xml
<configuration>
    <classifier>exec</classifier>
    <attach>false</attach>
</configuration>
```

This is an experimental configuration snippet. The repackaged archive with the classifier still appears under `target/`, yet `attach=false` means **do not attach it to the project for Maven install/deploy**.

Conversely, `skip=true` tells Maven to skip the `repackage` goal itself per configuration. Setting a classifier only changes the variant's name/identity; **it does not disable `attach`**.

Parameters to remember:

| Parameter | Role |
| --- | --- |
| `attach` | Registers repackaged artifact for install/deploy (default true) |
| `classifier` | Produces a variant like `exec` alongside the primary artifact |
| `mainClass` | Selects the application's startup class |
| `layout` | Selects `JAR`, `WAR`, `ZIP`/`DIR`, or `NONE` structure |
| `skip` | Skips `repackage` when enabled |
| `includes`/`excludes` | Filters dependencies packaged into the archive |
| `excludeDevtools` | Excludes `spring-boot-devtools` from the archive by default |
| `excludeDockerCompose` | Excludes `spring-boot-docker-compose` by default per version |
| `layers` | Configures layer metadata |
| `outputTimestamp` | Stabilizes entry timestamps to support reproducibility |
| `requiresUnpack` | Marks certain dependencies to be unpacked at runtime |

Do not exclude dependencies indiscriminately just to shrink archive size if they are needed at runtime. A smaller archive that throws missing class errors at runtime is a broken artifact.

## 11. Spring Boot WAR: Differences from Executable JAR

WAR is meant for servlet web applications. When the Spring Boot Plugin repackages a WAR with the corresponding layout, its typical structure is:

```text
boot-war-demo-1.0.0-SNAPSHOT.war
├── META-INF/MANIFEST.MF
├── org/springframework/boot/loader/
│   └── launch/WarLauncher.class
└── WEB-INF/
    ├── classes/
    │   └── dev/course/WarDemoApplication.class
    ├── lib/
    │   └── ... runtime dependency JARs ...
    └── lib-provided/
        └── ... provided dependencies ...
```

Key differences:

| Item | Executable JAR | Executable WAR |
| --- | --- | --- |
| Packaging | `jar` | `war` |
| Application classes | `BOOT-INF/classes` | `WEB-INF/classes` |
| Nested runtime JARs | `BOOT-INF/lib` | `WEB-INF/lib` |
| Provided server deps | Does not use `WEB-INF/lib-provided` model | `WEB-INF/lib-provided` |
| Launcher | Usually `JarLauncher` | Usually `WarLauncher` |
| Runnable via `java -jar` | Yes when properly repackaged | Yes when properly repackaged |
| Direct deploy to external servlet container | Not the normal mode | Possible with compatible WAR/initializer/container |

In Spring Boot 3.x, Servlet applications use the Jakarta Servlet namespace. An external servlet container must be compatible (e.g., Tomcat 10.1 within the supported version range); do not assume legacy Tomcat 9/Javax Servlet can deploy a Spring Boot 3 WAR.

**Purely reactive Spring WebFlux is not supported for traditional WAR deployment under Spring Boot's Servlet WAR guidance.**

## 12. Separate WAR Project: Packaging and Launching an HTTP Endpoint

This second example **is an independent project**, separate from the CLI project in Section 7.

### 12.1. Structure

```text
boot-war-demo/
├── pom.xml
└── src/
    ├── main/java/dev/course/
    │   ├── WarDemoApplication.java
    │   └── GreetingController.java
    └── test/java/dev/course/
        └── GreetingControllerTest.java
```

### 12.2. Complete WAR POM

Create `boot-war-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.2</version>
        <relativePath/>
    </parent>

    <groupId>dev.course</groupId>
    <artifactId>boot-war-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>war</packaging>

    <properties>
        <java.version>17</java.version>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-tomcat</artifactId>
            <scope>provided</scope>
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

Why use `spring-boot-starter-tomcat` with `provided` scope?

- When deploying the WAR onto an external servlet container, the server already supplies Tomcat/Servlet runtime; an embedded Tomcat should not be placed in `WEB-INF/lib` to cause collisions.
- When repackaging an executable WAR, the Boot Plugin places suitable `provided` dependencies into `WEB-INF/lib-provided` so `java -jar ...war` can still run the embedded container.
- Removing the web server dependency altogether instead of marking it `provided` can leave the executable WAR unable to start on its own.

The Spring Boot starter parent configures the Maven WAR Plugin appropriately for `war` packaging. There is no need to declare another WAR plugin just for the example.

### 12.3. WarDemoApplication.java

Create `src/main/java/dev/course/WarDemoApplication.java`:

```java
package dev.course;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class WarDemoApplication extends SpringBootServletInitializer {
    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(WarDemoApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(WarDemoApplication.class, args);
    }
}
```

`SpringBootServletInitializer` with `configure` gives an external container the hook to initialize the application; `main` runs the archive via the Boot launcher. This is the pattern documented by Spring Boot for traditional WARs.

### 12.4. GreetingController.java

Create `src/main/java/dev/course/GreetingController.java`:

```java
package dev.course;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GreetingController {
    @GetMapping("/hello")
    public String hello() {
        return "Hello from WAR";
    }
}
```

### 12.5. GreetingControllerTest.java

Create `src/test/java/dev/course/GreetingControllerTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingControllerTest {
    @Test
    void returnsGreeting() {
        assertEquals("Hello from WAR",
                new GreetingController().hello());
    }
}
```

This is a unit test of a Java method, **not an HTTP integration test**. HTTP will be tested separately after launching the WAR.

### 12.6. Build, Run, and Make an HTTP Call

```bash
mvn clean package
java -jar target/boot-war-demo-1.0.0-SNAPSHOT.war --server.port=18080 --spring.main.banner-mode=off
```

The web app keeps running to accept requests, so open a second terminal.

Bash/zsh:

```bash
curl -fsS http://localhost:18080/hello
```

PowerShell:

```powershell
Invoke-RestMethod -Uri "http://localhost:18080/hello" -Method Get
```

**Expected HTTP response body**:

```text
Hello from WAR
```

This is the **HTTP response**, not the full stdout of the Spring Boot server. After checking, stop the server with Ctrl+C in the first terminal.

Inspect the archive:

```bash
jar tf target/boot-war-demo-1.0.0-SNAPSHOT.war
```

Look for `WEB-INF/classes/dev/course/WarDemoApplication.class`, `WEB-INF/classes/dev/course/GreetingController.class`, `WEB-INF/lib/`, `WEB-INF/lib-provided/`, and `WarLauncher.class`. These are typical paths in a Spring Boot executable WAR.

### 12.7. Deploying to an External Servlet Container

Deploying a WAR to an external servlet container requires:

1. `packaging=war` and the WAR Plugin creating an appropriate archive.
2. An entry point extending `SpringBootServletInitializer` as shown.
3. Embedded servlet container dependency with `scope=provided`, matching the runtime container version.
4. A Servlet container compatible with Jakarta Servlet and a compatible Java runtime.
5. Proper context path, app configuration, connection settings, and permissions.

On an external server, the URL may include a **context path tied to the WAR name**, not necessarily `http://server/hello`. Check the server configuration. Running via `java -jar` **does not automatically prove** the WAR can deploy to every servlet server.

Do not deploy directly to a production server just for practice. The lesson only requires running the local executable WAR and checking the HTTP endpoint.

## 13. Layouts, Layers, and Executable Artifacts

The `repackage` goal has a `layout` parameter:

| Layout | Behavior |
| --- | --- |
| `JAR` | Boot executable JAR, `BOOT-INF/classes` and `BOOT-INF/lib` |
| `WAR` | Boot executable WAR, `WEB-INF/classes`, `WEB-INF/lib`, and `lib-provided` |
| `ZIP` / `DIR` | JAR-like layout using `PropertiesLauncher` |
| `NONE` | Bundles dependencies/resources **without adding a bootstrap loader** |

Usually, let the plugin auto-select the layout from the archive type. **`layout=NONE` is not an executable Boot archive like `JAR`/`WAR`**, as it has no loader; running it requires another bootstrap/classpath mechanism.

Spring Boot 3.4 can write layer metadata into executable archives to help Docker/OCI images leverage caching. Layers typically include:

- `dependencies`: non-SNAPSHOT third-party dependencies.
- `spring-boot-loader`: loader classes.
- `snapshot-dependencies`: SNAPSHOT dependencies.
- `application`: application classes/resources and corresponding module dependencies.

Layer metadata such as `BOOT-INF/layers.idx` or `WEB-INF/layers.idx` **does not change the classpath**; it only describes archive layering.

Optional configuration to disable layer metadata:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <configuration>
        <layers>
            <enabled>false</enabled>
        </layers>
    </configuration>
</plugin>
```

This is a snippet, not a complete POM. Disabling layers does not remove runtime dependencies. Also, do not confuse the `spring-boot:build-image` goal (building an OCI image) with `spring-boot:repackage` (building an executable archive).

## 14. Which Dependencies Are Placed Inside the Executable Archive?

The Spring Boot Plugin uses the dependency graph and settings including `excludes`/`includes` to decide which libraries to package.

- Runtime libraries such as Spring Boot, Spring Context, and logging are placed into the archive per the dependency graph.
- Test dependencies such as JUnit Jupiter are only used during test compilation/execution and are normally **not included in the runtime Boot JAR**.
- For an executable WAR, certain servlet container `provided` dependencies are placed under `WEB-INF/lib-provided` to support `java -jar` mode without conflicting with an external container.
- Spring Boot devtools and Docker Compose support have default plugin exclusion rules.
- Some libraries require unpacking at runtime; `requiresUnpack` is an advanced feature for specific cases.

Example excluding a dependency:

```xml
<configuration>
    <excludes>
        <exclude>
            <groupId>org.example</groupId>
            <artifactId>unused-tool</artifactId>
        </exclude>
    </excludes>
</configuration>
```

`org.example:unused-tool` is a **fictional** coordinate, not present in the runnable POM. Do not add excludes blindly just to shrink JAR size; excluding a library needed at runtime can cause `ClassNotFoundException`/`NoClassDefFoundError`.

**`repackage` is not a security scanning plugin.** Scan dependencies for vulnerabilities, check resources for secrets, and use secure runtime configuration separately.

## 15. Different Profiles: Maven vs. Spring

A common point of confusion:

```bash
mvn -Pdev clean package
java -jar target/boot-repackage-demo-1.0.0-SNAPSHOT.jar --spring.profiles.active=dev
```

- `-Pdev` in Maven **activates a Maven profile** to adjust the build model, plugins, or dependencies.
- `--spring.profiles.active=dev` is an **application argument when running Spring Boot**, affecting app configuration.
- A JVM system property for a Spring profile is placed **before** `-jar`:

```bash
java -Dspring.profiles.active=dev -jar target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
```

Do not assume changing a Spring profile rebuilds the executable archive. Runtime profiles do not trigger `repackage`, and a Maven profile does not activate a Spring profile by default.

For organizations wanting to produce executables only for certain environments, the plugin execution can be bound inside a release Maven profile with active phase/profile checks, ensuring the pipeline runs up to `package` with that profile active.

## 16. `repackage`, `install`, and `deploy`

After `mvn package`, output resides in `target/`. `mvn install` places the project artifact and valid attachments into the local Maven repository; `mvn deploy` publishes them to a configured and authorized remote repository.

Without classifier:

```text
target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
  -> executable JAR is the primary artifact after repackage
```

With `exec` classifier:

```text
target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
  -> ordinary primary JAR
target/boot-repackage-demo-1.0.0-SNAPSHOT-exec.jar
  -> executable attached JAR (if attach=true)
```

The local repository can be configured via `settings.xml` or `-Dmaven.repo.local`. `.jar.original` is merely a local backup, **not an artifact classifier** for consumption.

Do not run `mvn deploy` against an organization repository just for practice. Deployment can affect downstream consumers and requires permissions/credentials/policy approval.

## 17. Common Errors and How to Handle Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `java -jar` reports no main manifest attribute | JAR not repackaged or missing manifest/main class | Check plugin execution and archive manifest |
| Main class not found error | Multiple candidates or no valid `main` method | Set `mainClass` in Boot Plugin |
| `repackage` cannot find source JAR/WAR | Goal ran before packaging or called directly too early | Run `package` first; check execution plan |
| `repackage` runs twice | Starter parent already has execution and POM added a new one | Use inherited execution ID `repackage` |
| Importing BOM alone produces no executable JAR | BOM does not configure plugins | Add Boot Maven Plugin with proper execution |
| `java -cp executable.jar YourApp` fails to find class | Classes live in `BOOT-INF/classes` | Run with `java -jar` or use ordinary JAR/classpath |
| Consumer fails to compile against Boot JAR dependency | Primary artifact is an executable JAR | Use a library module or `exec` classifier |
| Build outputs JAR without `BOOT-INF` | Plugin not activated, skipped, or looking at ordinary JAR | Check manifest, plugin logs, and effective POM |
| JAR missing runtime class | Dependency excluded or wrong scope | Check dependency tree and `repackage` config |
| Spring Boot web server fails to start | Port conflict, bad config, or missing dependency | Check port, logs, and `starter-web` |
| Standalone WAR runs but external server fails | Incompatible servlet container, missing initializer, or wrong Tomcat scope | Check Jakarta Servlet, initializer, and `provided` |
| `.jar.original` is not published | It is a local backup file | To keep ordinary JAR as primary, use `exec` classifier |
| `layout=NONE` fails on `java -jar` | No bootstrap loader | Use `JAR`/`WAR` layout or another launcher |
| WAR lacks `WEB-INF/lib-provided` | No `provided` dependencies or wrong packaging/config | Check POM and `jar tf` |
| CLI app prints one line and exits | Non-web project closes context | Expected demo behavior |
| `spring-boot:run` works but JAR fails | Runtime classpath differs from archive, missing repackage, or excluded lib | Inspect the actual artifact |
| CI build differs from local | Different Java/Boot/plugin versions, Maven profiles, or repositories | Compare `mvn -version`, effective POM, dependency tree |
| JAR heavier than expected | Contains nested runtime dependencies | Inspect graph and dependencies instead of deleting JARs blindly |

A `BUILD SUCCESS` build only proves the goals executed by Maven succeeded. To confirm the artifact actually runs, **execute the exact JAR/WAR and check its output**.

## 18. Debugging with Maven and JDK

Useful commands:

```bash
mvn -version
mvn help:effective-pom
mvn help:active-profiles
mvn dependency:tree
mvn clean package
jar tf target/boot-repackage-demo-1.0.0-SNAPSHOT.jar
```

To inspect goal parameters:

```bash
mvn help:describe -Dplugin=org.springframework.boot:spring-boot-maven-plugin -Dgoal=repackage -Ddetail
```

In the effective POM, look for the plugin under `build/plugins`, its version, execution ID `repackage`, and attributes `classifier`, `attach`, `layout`. In the build log, verify the Maven JAR/WAR Plugin **created the archive before** the Spring Boot Plugin.

If verbose logs are needed:

```bash
mvn -X clean package
```

Debug logs can reveal paths, repository URLs, environment arguments, or internal details; do not share raw logs publicly without reviewing them.

### 18.1. What Is Needed to Verify an Executable JAR?

1. The JAR file exists in `target`.
2. The archive contains `BOOT-INF/classes` and `BOOT-INF/lib`.
3. The manifest has `Main-Class` pointing to the loader and `Start-Class` pointing to the application main.
4. `java -jar ...` runs on a suitable JVM.
5. Startup output/behavior is correct (CLI demo prints one line; WAR demo returns HTTP body).
6. Required tests actually ran without being silently skipped.
7. If publishing an `exec` classifier, the exact classified artifact is installed/deployed.

## 19. CI, Security, and Reproducibility

Example CI job:

```bash
mvn -B -ntp clean verify
```

Because `verify` follows `package`, Boot Plugin `repackage` (if bound) has run. Still, CI pipelines producing executable artifacts should include a smoke test against the executable JAR/WAR, especially when dependencies, profiles, or Spring Boot versions change.

Checklist:

- Pin Spring Boot and JDK versions, and manage plugin versions consistently.
- Disallow test skipping in primary verification jobs.
- Confirm the `repackage` goal runs exactly once in the intended phase.
- Ensure the input archive is created before the Boot Plugin runs.
- Align `classifier`/attachment with purpose: standalone executable app or library module.
- Inspect nested libraries, manifest, `Start-Class`, and output.
- For WARs, test in embedded mode or on a compatible external container per deployment plan.
- Do not embed secrets, access tokens, or sensitive configuration in JAR/WAR resources.
- Review dependency vulnerabilities and upgrade versions per policy.
- When reproducible builds are needed, control timestamps, contents, plugin versions, generated resources, and environment.

The Boot Plugin provides `outputTimestamp` and layer metadata configuration, yet a timestamp value **does not by itself guarantee** byte-for-byte reproducibility if inputs differ.

## 20. Self-Check Exercises

1. Explain the difference between the Maven JAR Plugin and the `spring-boot:repackage` goal.
2. Why does `repackage` require an ordinary JAR/WAR to exist first? Does `mvn spring-boot:repackage` run `package` automatically?
3. Using the Java 17 POM in Section 7, run `mvn clean package`; verify 3 JUnit tests pass and the executable JAR exists.
4. Use `jar tf` to point out `BOOT-INF/classes/dev/course/BootRepackageApplication.class` and nested libraries in `BOOT-INF/lib`.
5. Run `java -jar ... --spring.main.banner-mode=off --logging.level.root=OFF`. Why is `-cp` not needed?
6. Run `InspectBootJar.java` and explain why `Main-Class=JarLauncher` and `Start-Class=BootRepackageApplication`.
7. Remove the Boot Plugin from `build/plugins` on an experimental branch, rebuild, and observe how the archive changes.
8. When not using the starter parent and only importing the BOM, what must be declared for `repackage` to run automatically?
9. Add `<classifier>exec</classifier>` and rebuild. What distinct roles do the two JARs serve?
10. If `attach=false` is set with the `exec` classifier, does `install`/`deploy` automatically publish the executable attachment?
11. Why should a Boot executable JAR not be used directly as an ordinary library dependency? When should a module be split out?
12. Compare `spring-boot:run` with `java -jar`. Do both commands test the same archive?
13. Create the WAR project from Section 12, start the web server with `java -jar ...war`, call `/hello`, and record the HTTP response.
14. Why does `spring-boot-starter-tomcat` need `provided` scope when deploying a WAR to external Tomcat?
15. Compare `BOOT-INF/lib` and `WEB-INF/lib-provided`.
16. Can a Spring Boot 3 WAR deploy to a servlet container that only supports `javax.servlet`? Why or why not?
17. If changed to `layout=NONE`, will `java -jar` still work like the `JAR` layout?
18. Which two layers do `mvn -Pdev` and `--spring.profiles.active=dev` act upon?
19. When releasing both ordinary and executable artifacts, which coordinates/classifiers should be verified?
20. If a JAR boots fine locally but fails on CI, in what order will you inspect JDK, profiles, artifact, dependencies, and logs?

## 21. Summary

The **Spring Boot Maven Plugin** creates executable archives for Spring Boot applications. The **`repackage`** goal takes a Maven-packaged JAR/WAR and adds nested runtime dependencies, the Spring Boot loader, and manifest entries so it can run with **`java -jar`**.

Three key takeaways:

- **Mechanism:** The Maven JAR/WAR Plugin builds the archive first; the Spring Boot Maven Plugin repackages it afterward. `repackage` does not replace the compiler or test runner.
- **Configuration:** The starter parent preconfigures the `repackage` execution; importing the BOM alone provides no execution. Use `classifier=exec` when you need to keep the ordinary JAR as primary alongside an executable JAR.
- **JAR and WAR:** Executable JARs use `BOOT-INF/classes`, `BOOT-INF/lib`, `JarLauncher`; executable WARs use `WEB-INF/classes`, `WEB-INF/lib`, `WEB-INF/lib-provided`, `WarLauncher`. External WAR deployment requires an initializer and a compatible servlet container.

In the Java 17 project, three tests verify the service, and the executable JAR prints **`APP_READY: Xin chào, Lan!`**. The separate WAR project serves HTTP endpoint `/hello` returning **`Hello from WAR`**. Always verify outcomes using the actual archive, manifest, launch command, and output rather than looking only at `BUILD SUCCESS`.

## 22. Official Documentation

- [Spring Boot 3.4 — Maven Plugin: Packaging Executable Archives](https://docs.spring.io/spring-boot/3.4/maven-plugin/packaging.html)
- [Spring Boot 3.4 — Maven Plugin: Using the Plugin](https://docs.spring.io/spring-boot/3.4/maven-plugin/using.html)
- [Spring Boot 3.4 — Maven Plugin: Goals](https://docs.spring.io/spring-boot/3.4/maven-plugin/goals.html)
- [Spring Boot 3.4 — Traditional Deployment](https://docs.spring.io/spring-boot/3.4/how-to/deployment/traditional-deployment.html)
- [Spring Boot 3.4 — Executable Jar Specification](https://docs.spring.io/spring-boot/3.4/specification/executable-jar/index.html)
- [Spring Boot — Use a Spring Boot Application as a Dependency](https://docs.spring.io/spring-boot/how-to/build.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
