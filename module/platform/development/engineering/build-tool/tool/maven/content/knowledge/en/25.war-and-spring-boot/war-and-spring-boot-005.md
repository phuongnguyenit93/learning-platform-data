# Distinguishing a Regular JAR from a Spring Boot Executable JAR

## 1. What Problem Does This Lesson Solve?

Both are `.jar` files and both can be built by Maven, yet a **regular JAR** and a **Spring Boot executable JAR** do not necessarily share the same internal structure. Relying solely on the filename extension or the `BUILD SUCCESS` message makes it very easy to misdiagnose deployment issues.

For example:

- A regular JAR contains `demo/boot/BootJarLabApplication.class` directly at the archive root.
- A JAR **repackaged** by the Spring Boot Maven Plugin can contain that class at `BOOT-INF/classes/demo/boot/BootJarLabApplication.class`.
- Spring Framework libraries and selected runtime dependencies reside under `BOOT-INF/lib/*.jar` as **JARs nested inside a JAR**.
- The manifest of a Boot executable JAR typically sets `Main-Class` to the **Spring Boot launcher**, while `Start-Class` points to the application's actual `main` class.
- Running `java -cp app.jar demo.boot.BootJarLabApplication` on a repackaged JAR is not equivalent to `java -jar app.jar`: the application class is not at a standard classpath root.
- A regular JAR **can still be run with `java -jar`** if it has an appropriate `Main-Class` and all runtime dependencies are provided. "Regular JAR" does not mean "permanently non-executable".

Lesson objectives:

1. Recognize the structure of a **plain/thin JAR** and a **Spring Boot executable/fat JAR with nested JARs**.
2. Explain Maven's `jar:jar` → `spring-boot:repackage` mechanism.
3. Read `META-INF/MANIFEST.MF` and distinguish `Main-Class` from `Start-Class`.
4. Use `jar tf` and `JarFile` to inspect the locations of classes, resources, and libraries.
5. Build **two JAR types from the same Java 17 project** for an exact comparison.
6. Understand `.jar.original`, classifiers, dependency rules, and common deployment/CI pitfalls.
7. Avoid confusing Boot JAR, shaded JAR, executable WAR, exploded archive, and container image.

Examples use **Spring Boot 3.5.0**, JDK 17+, and Maven 3.9.x or a compatible Maven version. Version 3.5.0 is **intentionally pinned for learning packaging**, not claimed to be the latest Spring Boot release.

## 2. Both Formats Are JAR/ZIP, Differing in Layout and Launcher

A JAR is a ZIP-based archive. The ZIP/JAR format itself does not mandate which directory classes must sit in; the runtime class loader and packaging tool decide how entries are used.

### 2.1. Regular JAR from the Maven JAR Plugin

A standard `jar` Java project is compiled by the Maven Compiler Plugin into `target/classes`; the Maven JAR Plugin packages from that output:

~~~text
plain-app.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── maven/...
├── demo/
│   └── app/
│       └── Main.class
├── config/
│   └── app.properties
└── ...
~~~

In this layout:

- Class `demo.app.Main` has entry `demo/app/Main.class`.
- File `src/main/resources/config/app.properties` typically has entry `config/app.properties`.
- Main classes/resources sit **directly under the archive's classpath root**.
- Dependency JARs **are not automatically embedded** just because they are declared in Maven `<dependencies>`.
- The manifest may or may not include `Main-Class`, depending on configuration and the JAR's purpose.

Such a library JAR integrates naturally onto another application's classpath: `demo/app/Main.class` sits right where standard class loaders look for binary name `demo.app.Main`.

### 2.2. Spring Boot Executable JAR

After the Spring Boot Maven Plugin runs `repackage` on the existing JAR:

~~~text
boot-app.jar
├── META-INF/
│   └── MANIFEST.MF
├── org/
│   └── springframework/
│       └── boot/
│           └── loader/
│               └── launch/
│                   └── JarLauncher.class
└── BOOT-INF/
    ├── classes/
    │   ├── demo/
    │   │   └── app/
    │   │       └── Main.class
    │   └── config/
    │       └── app.properties
    ├── lib/
    │   ├── spring-boot-....jar
    │   ├── spring-context-....jar
    │   └── other-dependencies....jar
    ├── classpath.idx   (if generated)
    └── layers.idx      (if generated)
~~~

The diagram uses `...` in filenames for **illustration**, not an exact listing for a specific project/version. Certain entries appear only depending on options and plugins.

In the Boot layout:

- Application code: `BOOT-INF/classes/`.
- Main resources: also under `BOOT-INF/classes/`.
- Runtime libraries selected by repackaging: `BOOT-INF/lib/`, where each dependency typically remains an individual JAR file.
- Bootstrap loader: placed at the **archive root** so the JVM can find the launcher class named in the manifest.
- Manifest `Main-Class`: typically `org.springframework.boot.loader.launch.JarLauncher` for Spring Boot 3.2+ in standard JAR layout.
- Manifest `Start-Class`: name of the application's own class containing `main()`.

**Key point:** a Spring Boot executable JAR is not simply "a regular JAR with `Main-Class` added". It has a **new layout and dedicated launcher** so nested dependency JARs are read properly at runtime.

## 3. Quick Comparison Table

| Criterion | Regular Plain/Thin JAR | Default Spring Boot Executable JAR |
| --- | --- | --- |
| Physical format | ZIP/JAR | ZIP/JAR |
| Application class location | `demo/app/Main.class` | `BOOT-INF/classes/demo/app/Main.class` |
| Main resource location | `config/app.properties` | `BOOT-INF/classes/config/app.properties` |
| Dependency location | Typically external JARs, or provided by another packaging step | Nested JARs under `BOOT-INF/lib/` per repackage policy |
| Runtime class loader | Standard Java classpath/loading | Boot loader sets up class loader for nested JARs |
| Manifest `Main-Class` | May be absent, or point to app main | Typically points to Boot `JarLauncher` |
| Manifest `Start-Class` | Not required | Points to application's main class |
| Running with `java -jar` | Possible if manifest/runtime classpath are valid | Designed to be run this way |
| Used as Maven dependency/library JAR | Suitable when API/classes are at archive root | Unsuitable as a direct dependency JAR in default layout |
| Packaging tool | `maven-jar-plugin:jar` | `jar:jar` followed by `spring-boot:repackage` |
| CI verification | Verify classes/resources, manifest, and external runtime libs | Verify `BOOT-INF` layout, libs, launcher, and app startup |
| Running in containers | Possible with proper classpath/distribution | Can use `java -jar` or leverage layers |
| Filename | `*.jar` | Also `*.jar`; **cannot distinguish by extension alone** |

The table depicts the **default layouts**. The Maven Shade Plugin produces a different uber JAR style, Spring Boot supports custom layouts/classifiers, and some plain JARs can run standalone without Boot.

## 4. Why Must Spring Boot Use a Dedicated Launcher?

The Java launcher supports:

~~~bash
java -jar app.jar
~~~

The JVM reads `META-INF/MANIFEST.MF` and looks up `Main-Class`. For a standard JAR, the class loader does not inherently understand that:

~~~text
outer.jar!/BOOT-INF/lib/spring-context.jar!/org/springframework/...
~~~

is a secondary classpath JAR **nested inside another JAR**. You cannot simply drop nested dependency JARs into a plain JAR and expect the standard Java classpath loader to discover them automatically.

Spring Boot solves this with the **Spring Boot Loader**:

1. The JVM locates the bootstrap launcher's `Main-Class` **at the root of the outer JAR**.
2. `JarLauncher` recognizes `BOOT-INF/classes/` and `BOOT-INF/lib/`.
3. The Boot Loader constructs a classpath/class loader capable of reading nested JARs.
4. The launcher reads `Start-Class` from the manifest.
5. The launcher transfers execution to the application's `main(String[] args)`.

Conceptual call chain:

~~~text
java -jar boot-app.jar
          |
          v
META-INF/MANIFEST.MF
          |
          +-- Main-Class: org.springframework.boot.loader.launch.JarLauncher
          |
          v
Spring Boot Loader
          |
          +-- BOOT-INF/classes/
          +-- BOOT-INF/lib/*.jar
          |
          v
Start-Class: demo.boot.BootJarLabApplication
          |
          v
SpringApplication.run(...)
          |
          v
Application running
~~~

The launcher name `org.springframework.boot.loader.launch.JarLauncher` applies to modern Boot versions such as 3.5.0; in older Spring Boot 2.x docs, you may see `org.springframework.boot.loader.JarLauncher`. **Do not copy the legacy launcher name into the manifest of a new Boot project** when the plugin generates the right metadata automatically.

## 5. Manifest: `Main-Class` vs. `Start-Class`

A Boot executable JAR with the default layout typically has manifest entries like:

~~~text
Manifest-Version: 1.0
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: demo.boot.BootJarLabApplication
Spring-Boot-Version: 3.5.0
~~~

This is an **illustrative excerpt**; Maven Archiver may add other attributes and line order is not fixed. `Spring-Boot-Version` depends on the built version.

- **`Main-Class`:** the class **directly invoked by the JVM** when running `java -jar`. For a Boot executable JAR, this is the **Boot launcher**, not necessarily a class written by the developer.
- **`Start-Class`:** the Spring Boot application's `main()` class; the Boot launcher calls it after setting up the proper classpath.
- **`Spring-Boot-Version`:** Boot version metadata generated by the plugin.
- **`Class-Path`:** not a list needed to point to nested `BOOT-INF/lib/*.jar` files in a normal Boot layout; the Boot loader infers their classpath.

For a **manually configured plain executable JAR**, the manifest might be:

~~~text
Manifest-Version: 1.0
Main-Class: demo.boot.BootJarLabApplication
~~~

However, this **does not package Spring dependencies**. If the main class bootstraps Spring Framework without those libraries on the runtime classpath, the program can still fail with `NoClassDefFoundError` even with the right `Main-Class`.

## 6. Maven Flow: `jar:jar` First, `spring-boot:repackage` Second

A Spring Boot project with `jar` packaging normally goes through:

~~~text
generate-sources / process-resources / compile
                       |
                       v
                     test
                       |
                       v
                  package phase
                       |
                       +-- maven-jar-plugin:jar
                       |       |
                       |       +-- creates regular JAR archive
                       |
                       +-- spring-boot-maven-plugin:repackage
                               |
                               +-- reorganizes classes/resources
                               +-- places dependencies in BOOT-INF/lib
                               +-- adds Boot Loader
                               +-- updates manifest
                               +-- produces executable JAR
                       |
                       v
                verify / install / deploy
~~~

The Maven JAR Plugin must build the **source archive** first; Spring Boot `repackage` is neither a compiler nor a lifecycle replacement for `jar:jar`. The plugin documentation emphasizes that `repackage` **is not meant to be invoked standalone from the command line on an unpackaged directory**.

In a project using `spring-boot-starter-parent`, the `repackage` execution is preconfigured by the parent. You still declare the plugin in `<build><plugins>`:

~~~xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
</plugin>
~~~

If **not using** `spring-boot-starter-parent`, you usually must configure the goal execution explicitly (along with appropriate version/plugin management):

~~~xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>repackage</id>
            <goals>
                <goal>repackage</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This snippet only describes plugin configuration and **is not a standalone POM**. With `starter-parent`, do not configure a duplicate second execution if the parent already defines the `repackage` execution: it can cause the repackage goal to run redundantly or create confusing configuration.

### Which Command Is Right?

~~~bash
mvn -B -ntp clean package
~~~

runs the full lifecycle up to `package`, including creating the JAR and repackaging if the Boot execution is active.

~~~bash
mvn -B -ntp package spring-boot:repackage
~~~

is a valid manual invocation when you intentionally want to run the goal after `package`. **If the POM already binds `repackage` to `package`**, this command can cause an unnecessary extra repackage; do not use it as the lab's default build command.

Do not run `mvn spring-boot:repackage` on a completely clean project and treat it as equivalent to `mvn package`; the goal may fail to find the source archive to process.

## 7. Java 17 Lab: One Project, Two JAR Styles

We use **the exact same `pom.xml` and code** to produce:

- Plain JAR: temporarily skip the Spring Boot repackage step using the plugin's actual user property.
- Boot executable JAR: re-enable repackage with default configuration.
- Both are inspected via `jar tf` and a standalone Java 17 program `JarLayoutProbe.java` using JDK `JarFile`.
- Finally, run the Boot executable JAR with `java -jar` to verify the Boot loader works.

### 7.1. Project Structure

~~~text
boot-jar-layout-lab/
├── pom.xml
├── tools/
│   └── JarLayoutProbe.java
└── src/
    ├── main/
    │   ├── java/
    │   │   └── demo/boot/BootJarLabApplication.java
    │   └── resources/
    │       ├── application.properties
    │       └── config/build-label.txt
    └── test/
        ├── java/demo/boot/BootJarLabApplicationTest.java
        └── resources/fixtures/test-only.txt
~~~

`tools/JarLayoutProbe.java` is solely for **external archive inspection**. It is **not** under `src/main/java`, so Maven does not package it into the application JAR. You can run it via Java 17 source-file mode without installing extra libraries.

### 7.2. Complete POM

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>demo.boot</groupId>
    <artifactId>boot-jar-layout-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <java.version>17</java.version>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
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
                <configuration>
                    <mainClass>demo.boot.BootJarLabApplication</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Why is this POM sufficient for the lab?**

- `spring-boot-starter-parent:3.5.0` manages dependency/plugin versions and common settings, including the `spring-boot:repackage` execution.
- `spring-boot-starter` supplies Spring Boot core, auto-configuration, logging, and base libraries; it does not add a web server if no web starter is declared.
- `spring-boot-starter-test` provides JUnit/test dependencies needed for the two tests in the demo.
- `<java.version>17</java.version>` selects Java 17 per parent configuration. A real compatible JDK must be installed on the machine/CI.
- `<mainClass>` explicitly specifies the main class, avoiding ambiguity if multiple `main()` classes exist.
- With this parent, you only need to **declare** `spring-boot-maven-plugin`; no need to rewrite `<executions>`.
- `project.build.outputTimestamp` supports reproducible archive timestamps when relevant plugins use that value, though it does not by itself guarantee identical JAR contents across builds with different inputs.

This is a **complete POM**, unlike the illustrative XML fragments in later sections.

### 7.3. `src/main/resources/application.properties`

~~~properties
spring.main.web-application-type=none
spring.main.banner-mode=off
spring.main.log-startup-info=false
logging.level.root=OFF
demo.label=boot-layout-lab
~~~

The demo app runs as a **non-web Spring Boot application**, opening no HTTP port. We turn off the banner and suppress startup logs to clearly observe `System.out.println` lines from `CommandLineRunner`. Unexpected log output may still depend on version/environment; do not treat printing exactly two lines as an absolute rule for every Spring Boot application.

### 7.4. `src/main/resources/config/build-label.txt`

~~~text
resource-from-jar
~~~

The resource is copied by Maven into the main classpath. While still a **plain JAR**, the entry is typically:

~~~text
config/build-label.txt
~~~

Once **repackaged**, the entry becomes:

~~~text
BOOT-INF/classes/config/build-label.txt
~~~

Even though the physical entry paths differ, the program still uses the logical classpath resource path:

~~~text
/config/build-label.txt
~~~

because the Boot Loader maps `BOOT-INF/classes` as the application classpath root.

### 7.5. `src/test/resources/fixtures/test-only.txt`

~~~text
fixture-only
~~~

This is a **test fixture**. It appears in `target/test-classes` for JUnit and is not packaged into the final Boot executable JAR as a main resource.

### 7.6. `src/main/java/demo/boot/BootJarLabApplication.java`

~~~java
package demo.boot;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class BootJarLabApplication {

    public static void main(String[] args) {
        SpringApplication.run(BootJarLabApplication.class, args);
    }

    @Bean
    CommandLineRunner showPackaging(
            @Value("${demo.label}") String label) {
        return args -> {
            String marker;

            try (InputStream input =
                    BootJarLabApplication.class.getResourceAsStream(
                            "/config/build-label.txt")) {
                if (input == null) {
                    throw new IllegalStateException(
                            "Missing config/build-label.txt");
                }
                marker = new String(
                        input.readAllBytes(),
                        StandardCharsets.UTF_8
                ).strip();
            }

            System.out.println("label=" + label);
            System.out.println("marker=" + marker);
        };
    }
}
~~~

**Code explanation:**

- `@SpringBootApplication` enables Spring Boot configuration by convention.
- `SpringApplication.run(...)` boots the Spring application context.
- `CommandLineRunner` executes once the context is initialized.
- `@Value("${demo.label}")` reads the property from `application.properties`.
- `getResourceAsStream("/config/build-label.txt")` reads the resource **from the classpath**, without assuming the source tree exists on the deployment machine.
- The code checks for a null resource and fails explicitly instead of silently using a missing file.
- `System.out.println` prints two lines belonging to the **application**, not an exhaustive list of logs Spring/Maven/JVM may produce.

The two lines **printed by the code in `CommandLineRunner`** when the resource is intact:

~~~text
label=boot-layout-lab
marker=resource-from-jar
~~~

This code **does not run during Maven compile**. It runs when launching the application via the Boot launcher, e.g., `java -jar` on the repackaged artifact.

### 7.7. `src/test/java/demo/boot/BootJarLabApplicationTest.java`

~~~java
package demo.boot;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

class BootJarLabApplicationTest {

    @Test
    void mainResourceIsPresent() throws Exception {
        try (InputStream input =
                BootJarLabApplication.class.getResourceAsStream(
                        "/config/build-label.txt")) {
            assertNotNull(input);
            String value = new String(
                    input.readAllBytes(),
                    StandardCharsets.UTF_8
            ).strip();
            assertEquals("resource-from-jar", value);
        }
    }

    @Test
    void testFixtureIsPresentInTests() throws Exception {
        try (InputStream input =
                BootJarLabApplicationTest.class.getResourceAsStream(
                        "/fixtures/test-only.txt")) {
            assertNotNull(input);
            String value = new String(
                    input.readAllBytes(),
                    StandardCharsets.UTF_8
            ).strip();
            assertEquals("fixture-only", value);
        }
    }
}
~~~

This test does not start a Spring context; it only verifies classpath/resources while Surefire runs. **Passing tests do not prove the Boot executable JAR has the right layout**, because the test classpath may come from `target/classes` and `target/test-classes` rather than the post-repackage archive.

## 8. Creating a Regular JAR from That Same Project

We use the **actual user property of the Spring Boot Maven Plugin** to temporarily skip the `repackage` step:

~~~bash
mvn -B -ntp clean package -Dspring-boot.repackage.skip=true
~~~

With the POM in Section 7, the `spring-boot:repackage` goal is configured and recognized, then skipped; Maven still performs normal JAR packaging. When successful, the main file is typically:

~~~text
target/boot-jar-layout-lab-1.0.0.jar
~~~

To view entries:

~~~bash
jar tf target/boot-jar-layout-lab-1.0.0.jar
~~~

Entries to note in the **plain JAR**:

~~~text
META-INF/MANIFEST.MF
demo/boot/BootJarLabApplication.class
application.properties
config/build-label.txt
...
~~~

The `...` indicates additional metadata/entries depending on plugins. You should not see nested dependencies `BOOT-INF/lib/*.jar` or application classes under `BOOT-INF/classes/...` in this plain version from the POM.

**Never conclude:** "Because the file has `BootJarLabApplication.class` at the root, `java -jar` will work." With a plain JAR, the manifest might omit `Main-Class`; even if `Main-Class` is set directly, runtime still needs Spring dependencies **outside the JAR**, or another packaging strategy.

You can supply external JARs and an appropriate classpath to run a plain JAR, though in this lesson we **intentionally avoid turning the plain JAR into a full distribution**. The goal is comparing output structures.

## 9. Creating a Spring Boot Executable JAR from the Same Code

Run again from a clean state, **without passing the skip flag**:

~~~bash
mvn -B -ntp clean package
~~~

Because the POM uses `starter-parent` and declares the Spring Boot plugin:

1. Maven compiles and runs the two JUnit tests.
2. The Maven JAR Plugin creates the regular JAR in the `package` phase.
3. The Spring Boot Maven Plugin runs `repackage`.
4. The final archive `target/boot-jar-layout-lab-1.0.0.jar` becomes a **Boot executable JAR**.
5. Under default configuration, the plugin typically preserves the pre-repackage JAR with a `.jar.original` suffix, such as `target/boot-jar-layout-lab-1.0.0.jar.original`.

Inspect:

~~~bash
jar tf target/boot-jar-layout-lab-1.0.0.jar
~~~

Important entries:

~~~text
META-INF/MANIFEST.MF
org/springframework/boot/loader/launch/JarLauncher.class
BOOT-INF/classes/demo/boot/BootJarLabApplication.class
BOOT-INF/classes/application.properties
BOOT-INF/classes/config/build-label.txt
BOOT-INF/lib/spring-boot-...jar
BOOT-INF/lib/spring-context-...jar
...
~~~

Library JAR names are abbreviated; exact versions depend on Spring Boot 3.5.0 dependency management. `BOOT-INF/classes/fixtures/test-only.txt` **should not appear**, as the fixture lives in the test source set.

### Comparing `.jar.original` When Present

If the plugin created the pre-repackage backup:

~~~bash
jar tf target/boot-jar-layout-lab-1.0.0.jar.original
~~~

The `jar tf` tool still reads the file because **its internal format is JAR/ZIP** despite the `.original` suffix. This version typically has classes under:

~~~text
demo/boot/BootJarLabApplication.class
~~~

without nested dependency libraries under `BOOT-INF/lib`.

**Do not mistakenly distribute `.jar.original` instead of the Boot executable JAR** if the deployment service expects to run via `java -jar` with no external classpath.

## 10. Running the Boot JAR with `java -jar`

~~~bash
java -jar target/boot-jar-layout-lab-1.0.0.jar
~~~

With the code above, the program prints these application lines:

~~~text
label=boot-layout-lab
marker=resource-from-jar
~~~

These are the **two lines printed directly by `CommandLineRunner`**. Other log lines (if any) depend on logging, JVM, and environment; do not claim total console output will always consist solely of these two lines.

Because `spring.main.web-application-type=none` is configured, the demo does not spin up an HTTP server/port. Once the runner finishes and no non-daemon background work keeps the JVM alive, the process exits normally.

**Important:** If you type:

~~~bash
java -cp target/boot-jar-layout-lab-1.0.0.jar demo.boot.BootJarLabApplication
~~~

on a default Boot executable JAR, the standard Java classpath loader **does not automatically treat `BOOT-INF/classes` as a classpath root**; the command may report that the main class could not be found. This is **layout-driven behavior**, not necessarily a bug where the Spring Boot Maven Plugin missed packaging the class.

Use `java -jar` to invoke the Boot launcher, or if the project needs to launch classes directly via a standard Java classpath, use a **plain JAR with external dependencies** properly.

## 11. Inspecting the Real Manifest, Not Just the JAR Filename

A portable method is using `jar --extract` in a separate inspection directory; for example:

~~~bash
mkdir inspect-boot
cd inspect-boot
jar --extract --file ../target/boot-jar-layout-lab-1.0.0.jar META-INF/MANIFEST.MF
~~~

Then read `META-INF/MANIFEST.MF` with a text editor or OS command. You will see:

~~~text
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: demo.boot.BootJarLabApplication
~~~

These attributes are **characteristic of a Boot executable JAR** with standard JAR layout. In this lab, the Spring Boot plugin **manages** `Main-Class`/`Start-Class` of the repackaged JAR. If you need to change the app main class, configure the Spring Boot plugin `<mainClass>` instead of trying to override `Main-Class` in the Maven JAR Plugin.

**Note:** For an archive using another launcher type (`WAR`/`ZIP`/`PropertiesLauncher`), `Main-Class` can differ. Do not hardcode `JarLauncher` for every Spring Boot output regardless of layout.

## 12. Automated Java 17 Layout Comparison Tool: `JarLayoutProbe.java`

You can inspect the JAR using a **standalone, Spring-free** Java program requiring only JDK 17. Create `tools/JarLayoutProbe.java`:

~~~java
import java.nio.file.Path;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public class JarLayoutProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: JarLayoutProbe <path-to-jar>");
        }

        try (JarFile jar = new JarFile(Path.of(args[0]).toFile())) {
            boolean rootClass = jar.getJarEntry(
                    "demo/boot/BootJarLabApplication.class") != null;

            boolean bootClass = jar.getJarEntry(
                    "BOOT-INF/classes/demo/boot/BootJarLabApplication.class") != null;

            boolean bootResource = jar.getJarEntry(
                    "BOOT-INF/classes/config/build-label.txt") != null;

            boolean nestedLib = jar.stream().anyMatch(entry ->
                    entry.getName().startsWith("BOOT-INF/lib/")
                    && entry.getName().endsWith(".jar"));

            Manifest manifest = jar.getManifest();
            String main = manifest == null ? null
                    : manifest.getMainAttributes().getValue("Main-Class");
            String start = manifest == null ? null
                    : manifest.getMainAttributes().getValue("Start-Class");

            System.out.println("root-class=" + rootClass);
            System.out.println("boot-class=" + bootClass);
            System.out.println("boot-resource=" + bootResource);
            System.out.println("nested-lib=" + nestedLib);
            System.out.println("manifest-main=" + main);
            System.out.println("manifest-start=" + start);
        }
    }
}
~~~

Advantages:

- `java.util.jar.JarFile` reads archive entries directly.
- No need to extract the JAR to disk.
- `getJarEntry` distinguishes exact entry names and case sensitivity.
- `JarFile.stream()` verifies at least one nested library JAR exists.
- `Manifest` reads attributes structurally, avoiding substring parsing.
- The program uses the Java 17 standard library; it **has no Spring dependency** so it can inspect both plain JARs and Boot executable JARs.

### 12.1. Running on the Plain JAR

After the plain build command in Section 8:

~~~bash
java tools/JarLayoutProbe.java target/boot-jar-layout-lab-1.0.0.jar
~~~

Java 17 supports **source-file mode**, so manual compilation with `javac` is not required for a single file. Expected structural values:

~~~text
root-class=true
boot-class=false
boot-resource=false
nested-lib=false
~~~

`manifest-main` and `manifest-start` may be `null` or values written by plugin/manifest config depending on regular JAR setup; **do not rely on these values alone to classify layout**.

### 12.2. Running on the Boot Executable JAR

After the Boot build command in Section 9:

~~~bash
java tools/JarLayoutProbe.java target/boot-jar-layout-lab-1.0.0.jar
~~~

Expected data:

~~~text
root-class=false
boot-class=true
boot-resource=true
nested-lib=true
manifest-main=org.springframework.boot.loader.launch.JarLauncher
manifest-start=demo.boot.BootJarLabApplication
~~~

These are the lines **printed by `JarLayoutProbe`**, matching the lab's default Spring Boot 3.5.0 packaging. If an application is repackaged with a custom layout/classifier or changed plugin behavior, output may differ and must be checked against the matching version's docs.

### 12.3. Prefer Using `javac` Separately?

You can compile the tool into a standalone class file:

~~~bash
javac -d tools tools/JarLayoutProbe.java
java -cp tools JarLayoutProbe target/boot-jar-layout-lab-1.0.0.jar
~~~

This `javac` command places `JarLayoutProbe.class` inside `tools`, which is not a Maven main source root and therefore does not alter JAR contents unless you configure Maven to scan that directory.

Do not run these commands from a different working directory without adjusting relative paths. On Windows PowerShell, `/` separators in Java file paths are still accepted by Windows Java tools in appropriate contexts.

## 13. Why Should a Spring Boot JAR Not Be Used Directly as a Library Dependency?

Another Java project declares a dependency:

~~~xml
<dependency>
    <groupId>demo.boot</groupId>
    <artifactId>boot-jar-layout-lab</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

If the Maven artifact it receives is a **default Boot executable JAR**, the application class `demo.boot.BootJarLabApplication` resides under:

~~~text
BOOT-INF/classes/demo/boot/BootJarLabApplication.class
~~~

instead of:

~~~text
demo/boot/BootJarLabApplication.class
~~~

The Java compiler/class loader in the dependent project typically **does not** treat `BOOT-INF/classes` as a classpath root when simply adding that JAR as an ordinary dependency. Therefore, Spring Boot recommends separating **library/shared code** into an independent plain JAR module, while keeping the executable application in another module.

Common design solution:

~~~text
multi-module/
├── pom.xml
├── business-api/            plain JAR, used as a dependency
│   └── pom.xml
└── service-app/             Boot executable JAR
    └── pom.xml
~~~

`service-app` depends on `business-api`. Reusable library APIs are not tucked inside an executable archive and reused as a normal library.

## 14. Keeping Both Plain JAR and Boot JAR: Using a `classifier`

If a single module must produce both artifacts, the Spring Boot Maven Plugin supports `classifier`. For instance, in a POM using `spring-boot-starter-parent`, inside the plugin:

~~~xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <configuration>
        <mainClass>demo.boot.BootJarLabApplication</mainClass>
        <classifier>exec</classifier>
    </configuration>
</plugin>
~~~

**This configuration replaces the plugin block in the demo POM**, rather than adding a duplicate plugin entry to the list. When built cleanly:

~~~text
target/boot-jar-layout-lab-1.0.0.jar       plain JAR
target/boot-jar-layout-lab-1.0.0-exec.jar  Spring Boot executable JAR
~~~

The `exec` classifier distinguishes the two artifacts. With default `attach` behavior, the classified artifact is installed/deployed by Maven alongside the main artifact.

Run:

~~~bash
mvn -B -ntp clean package
java -jar target/boot-jar-layout-lab-1.0.0-exec.jar
~~~

And if used as a dependency, other modules typically declare the plain main artifact (no classifier) rather than the executable artifact.

**Technical note:** The Spring Boot Maven Plugin handles classifiers specially if an attached archive with the same classifier already exists. Do not pick a classifier that collides with artifacts produced by another plugin without checking their interaction. In a project needing only an executable application, leaving the classifier unset is usually simpler.

## 15. `.jar.original` Is Not an Alternative Like `classifier`

Two distinct concepts:

- **`.jar.original`**: The Spring Boot plugin can rename the original JAR before repackaging to keep it on the filesystem when the Boot JAR replaces the main artifact. It **does not automatically become a Maven artifact classifier** addressable as `groupId:artifactId:jar:original:version`.
- **`exec` classifier**: separates two artifacts with explicit Maven coordinates, enabling proper dependency/attach/install/deploy management per policy.

For projects needing to share code as a library, a classifier or a separate module may be appropriate; never tell downstream services "just grab `.jar.original` from another build's `target` directory" as a dependency.

When a pipeline uploads artifacts, confirm **which file** is used: `*-exec.jar`, `*.jar`, or `*.jar.original`. A script matching wildcard `target/*.jar*` can easily pick the wrong file.

## 16. Commands That Easily Cause Confusion

| Command | Meaning | Common Misconception |
| --- | --- | --- |
| `mvn package` | Runs lifecycle up to `package`, including `repackage` if active | Does not always produce only a plain JAR |
| `mvn jar:jar` | Directly invokes the Maven JAR Plugin goal | Does not automatically run prior lifecycle phases |
| `mvn spring-boot:repackage` | Directly invokes the `repackage` goal | Needs an already-built source JAR; not a compiler |
| `mvn spring-boot:run` | Runs the Spring Boot app from the project in Maven | Does not prove the executable JAR is packaged right |
| `java -jar target/app.jar` | Runs via the archive's manifest launcher | Depends on the exact artifact used |
| `java -cp app.jar my.app.Main` | Runs main class via standard classpath loader | May fail to find classes inside `BOOT-INF/classes` |
| `jar tf app.jar` | Lists archive entries | Does not start the application |
| `java tools/JarLayoutProbe.java app.jar` | Runs Java source-file tool to inspect JAR | Modifies no artifact; not a Spring Boot application |

In particular, `spring-boot:run` can succeed in an IDE/Maven dev loop because classes and dependencies are available outside the archive. **It does not replace testing `java -jar` on the actual executable artifact.**

## 17. Why Not Just Use the Maven Shade Plugin?

The Maven Shade Plugin and Spring Boot `repackage` can both produce a "single JAR file" distribution, yet their packaging approaches **differ**:

### Shaded/Uber JAR

A shaded JAR can merge class files/resources from multiple dependencies **into the same archive root**:

~~~text
shaded-app.jar
├── demo/app/Main.class
├── org/apache/commons/...
├── com/fasterxml/jackson/...
├── META-INF/MANIFEST.MF
└── ...
~~~

Depending on Shade configuration, packages can be relocated, entries filtered, and service resources merged. When multiple dependencies contain the same path, appropriate collision handling/transformers must be configured.

### Spring Boot Nested-JAR Executable JAR

~~~text
boot-app.jar
├── BOOT-INF/classes/demo/app/Main.class
├── BOOT-INF/lib/library-a.jar
├── BOOT-INF/lib/library-b.jar
├── org/springframework/boot/loader/...
└── META-INF/MANIFEST.MF
~~~

Each dependency is kept as a **nested archive** inside the outer JAR, rather than unpacking and merging class files into one shared root.

**Practical trade-offs:**

- Nested layout preserves clear dependency JAR boundaries and supports the Boot loader.
- Shading can fit libraries/CLIs or specific relocation goals.
- Shading risks incomplete handling of duplicate classes/resources and `META-INF/services` if misconfigured.
- Boot nested JARs require a launcher and have specific rules regarding ZIP entry compression and class loaders.
- Do not combine Shade and Boot `repackage` out of habit; if used together, verify execution order and which artifact serves as source/target for each plugin.

## 18. Nested Libraries Are Not Extracted in Full on Every Run

The Spring Boot Loader supports locating and reading nested JAR contents via a specialized mechanism. It is incorrect to think `java -jar boot-app.jar` always extracts **all of `BOOT-INF/lib`** to the filesystem before the JVM can run.

Inside the Boot Loader, `NestedJarFile` maps ZIP entries to data offsets inside the outer archive for proper access. Certain special libraries require unpacking because they make filesystem/JAR assumptions; the plugin provides `requiresUnpack` for those cases.

### Zip Compression Restriction

In the Boot nested JAR format, the entry **wrapping a dependency JAR inside the outer JAR** must use ZIP method `STORED` so the Boot Loader can seek properly into the nested library's contents. Inside the dependency JAR itself, data can still be compressed; therefore, do not interpret "STORED nested JAR" as "all bytecode in every JAR is uncompressed".

**Do not arbitrarily re-zip an executable JAR with random tools without understanding nested dependency compression rules.** Manipulating the ZIP without preserving the format can yield an archive that still lists cleanly under `jar tf` yet fails to launch via the Boot loader.

## 19. `classpath.idx` and `layers.idx`

Many Boot executable JARs include index files:

~~~text
BOOT-INF/classpath.idx
BOOT-INF/layers.idx
~~~

- **`classpath.idx`** describes the classpath ordering of nested dependency JARs when the Boot launcher uses the archive; typically generated by the build plugin. It is neither a Maven `pom.xml` nor a Java manifest `Class-Path` list.
- **`layers.idx`** describes how archive contents split into logical layers for container image caching/packaging.
- Layering **does not turn a JAR into a Docker image**. It only provides metadata so image builders can separate parts and cache efficiently.
- Index files are not guaranteed in every Boot JAR/custom layout. Do not treat the absence of an index file as sole proof that a JAR is not a Boot executable.

Default layers typically include:

~~~text
dependencies
spring-boot-loader
snapshot-dependencies
application
~~~

These names are **layer labels**, not necessarily four directories appearing directly at the outer JAR root.

If you only change application code, the container layer holding dependencies can reuse cache. However, this depends on the Dockerfile/buildpacks and image creation workflow; `layers.idx` alone does not guarantee smaller images or faster builds.

## 20. Executable JAR and Executable WAR of Spring Boot Do Not Share the Same Layout

Although the topic group is **WAR and Spring Boot**, this lesson focuses on comparing a regular JAR with a **Boot executable JAR**. Still, you must recognize the differences to avoid mischecking WAR artifacts.

A Boot executable WAR typically has:

~~~text
app.war
├── META-INF/MANIFEST.MF
├── org/springframework/boot/loader/...
└── WEB-INF/
    ├── classes/demo/app/Main.class
    ├── lib/dependency-a.jar
    └── lib-provided/servlet-container-dependency.jar
~~~

For WARs:

- Application classes are at `WEB-INF/classes`.
- Regular dependencies are at `WEB-INF/lib`; suitable `provided` dependencies may be at `WEB-INF/lib-provided` to avoid conflicts when deploying to a traditional servlet container.
- The Boot launcher when running a WAR as an executable is typically `WarLauncher`.
- A WAR also targets deployment to an external servlet container, with configuration requirements differing from a plain executable JAR.

**Do not** apply a policy requiring "`BOOT-INF/classes` and `BOOT-INF/lib`" to a WAR without checking packaging. They are two different layouts.

## 21. Other Layout Configurations: `JAR`, `WAR`, `ZIP`, `NONE`

The Spring Boot Maven Plugin has a `layout` property for `repackage`. Options commonly described in docs:

- `JAR`: standard executable JAR layout with `JarLauncher`.
- `WAR`: executable WAR layout with `WarLauncher`.
- `ZIP` (alias `DIR`): JAR-like layout using `PropertiesLauncher` and customizable loader paths.
- `NONE`: bundles dependencies in a nested structure **without including a bootstrap launcher**, and thus **is not an executable Boot JAR by itself**.

Illustrative plugin configuration snippet:

~~~xml
<configuration>
    <layout>JAR</layout>
    <mainClass>demo.boot.BootJarLabApplication</mainClass>
</configuration>
~~~

This is a child XML configuration snippet, not a standalone POM. In the demo project with `jar` packaging, the default layout already fits; **no need to set `layout` manually** just to run `java -jar`.

If customizing the Boot loader/classpath, read the docs for the **exact Spring Boot Maven Plugin version in use**, rather than taking Spring Boot 2.x parameters and applying them to 3.x/4.x.

## 22. Why Might `repackage` Be Skipped Unintentionally?

Lab command:

~~~bash
mvn -B -ntp clean package -Dspring-boot.repackage.skip=true
~~~

is an **intentional skip** to produce a plain JAR. However, if this flag accidentally shows up in CI, the release artifact can become a plain JAR and fail to boot as expected in production.

Other causes:

- Failing to declare `spring-boot-maven-plugin` in `<build><plugins>` while assuming the parent runs all plugins automatically.
- Not using `spring-boot-starter-parent` and also failing to declare a `repackage` execution.
- A profile overriding `skip` or making the execution inactive.
- Running `mvn jar:jar` directly instead of `mvn package`.
- The build stopped at `test` and never reached `package`.
- Another plugin running after `repackage` and replacing the artifact with a plain JAR or corrupting the layout.
- CI picking `*.jar.original` or an unclassified artifact instead of `*-exec.jar`.
- A module with `pom` packaging when scripts expect a JAR file.
- A release step picking up a stale JAR from a previous build in `target`.

When troubleshooting, **do not guess from the artifact name**. Run `jar tf`, inspect the manifest, check Maven execution logs, and rebuild from `clean package` for solid evidence.

## 23. Reading the Maven Build Log to Confirm Goal Execution Order

Run:

~~~bash
mvn -B -ntp clean package
~~~

Look for goals/IDs matching:

~~~text
... compiler:...:compile (default-compile) ...
... surefire:...:test (default-test) ...
... jar:...:jar (default-jar) ...
... spring-boot:3.5.0:repackage (repackage) ...
BUILD SUCCESS
~~~

This is an **illustrative excerpt**, not an actual transcript from a single run. Compiler/Surefire/JAR plugin versions are managed by the parent; formatting and detailed output can vary.

If only `jar:jar` appears without an active `spring-boot:repackage`, check the POM, active Maven profiles, and `spring-boot.repackage.skip`.

You can run:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

to inspect the effective model, including inherited plugin executions. However, **effective POM only proves configuration**, not that the goal actually ran; correlate logs with archive entries.

## 24. Distinguishing `spring-boot:run` from `java -jar`

Two common launch methods:

~~~bash
mvn spring-boot:run
java -jar target/boot-jar-layout-lab-1.0.0.jar
~~~

- `spring-boot:run` typically uses development output classes and the dependency classpath. It does not necessarily run the repackaged JAR.
- `java -jar` runs the **packaged artifact** and passes through the executable archive's launcher.

If `spring-boot:run` succeeds while `java -jar` fails, the bug may lie in packaging/plugin/repackage, missing archive files, manifest, custom layout, or runtime environment. Always test the final artifact, not just dev mode.

Similarly, unit tests in `mvn test` can PASS because they see dependencies and resources on the Maven test classpath, while the final JAR is still missing files due to incorrect packaging excludes.

## 25. Verifying Resources and Test Fixtures Across Both Layouts

In the lab, the main resource:

~~~text
src/main/resources/config/build-label.txt
~~~

gets different entry paths:

~~~text
Plain JAR: config/build-label.txt
Boot JAR:  BOOT-INF/classes/config/build-label.txt
~~~

In Java code, the application still uses:

~~~java
BootJarLabApplication.class.getResourceAsStream(
        "/config/build-label.txt");
~~~

The Spring Boot launcher configures the classpath so logical resource lookups continue using `config/build-label.txt`. **Do not hardcode `/BOOT-INF/classes/config/build-label.txt` in application code.**

Test resource:

~~~text
src/test/resources/fixtures/test-only.txt
~~~

normally goes to `target/test-classes/fixtures/test-only.txt` and is **not** placed in the final executable JAR. That holds for the lab; if you customize packaging resources differently, inspect the archive to confirm reality.

Security risk: resources packaged into a Boot executable JAR could expose tokens, internal configs, or PII. Never treat "the file is inside `BOOT-INF/classes`" as a security boundary; anyone receiving the artifact can read it as a ZIP archive.

## 26. Security, Licensing, and Dependencies in `BOOT-INF/lib`

A Boot executable JAR bundles many dependency JARs under `BOOT-INF/lib`, making deployment convenient. However, "having libraries bundled in one archive" **does not mean** every dependency is secure or properly licensed.

A release review workflow may require:

1. Inspecting the resolved dependency graph and plugin management.
2. Checking BOM or Spring Boot dependency management versions.
3. Generating an SBOM per organizational process.
4. Scanning nested JAR dependencies for vulnerabilities and license compliance.
5. Keeping secrets/test fixtures/debug data out of artifacts.
6. Verifying artifact reproducibility/provenance.
7. Confirming native libraries/OS dependencies in the target runtime environment.

Spring Boot `repackage` excludes certain development tools under default plugin policy; do not assume that excludes **every** unsuitable dependency. If a specific dependency needs excluding, check Boot Maven Plugin options instead of manually editing the ZIP after build.

## 27. How Do Layers Work When Creating Container Images?

A Boot JAR with `BOOT-INF/layers.idx` helps tooling split contents into parts:

~~~text
dependencies           infrequently changing release libraries
spring-boot-loader     bootstrap classes
snapshot-dependencies  frequently changing SNAPSHOT libraries
application            application classes and resources
~~~

A container workflow can store relatively stable parts in separate Docker/OCI layers for caching. However:

- `layers.idx` is not a Dockerfile.
- A plain JAR can also be containerized with a suitable startup classpath/distribution.
- Boot JARs can use buildpacks or Dockerfiles; layout and startup strategy vary by system.
- A container image **does not replace** verifying the built JAR itself.
- If using Boot tools mode like `java -Djarmode=tools -jar app.jar extract`, check exact versions and options; tools can offer different extract/layers modes across releases.

Do not repackage twice just to containerize when a plugin or buildpacks already produce a valid image. Follow a consistent workflow and test what actually runs.

## 28. Common Error Debugging: Decision Table

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| `java -jar ...` reports `no main manifest attribute` | Plain JAR, repackage skipped/not run, or bad manifest | Check `META-INF/MANIFEST.MF` |
| `Could not find or load main class demo.boot...` with `-cp boot.jar` | App classes live in `BOOT-INF/classes`, not archive root | `jar tf`; use `java -jar` |
| Spring-related `ClassNotFoundException` | Missing runtime dependencies or wrong custom packaging/classpath | Check `BOOT-INF/lib` and dependency graph |
| `NoClassDefFoundError` with plain JAR | Runtime lacks external dependency JARs | Configure startup classpath or Boot distribution |
| `Main-Class` points to app while archive has `BOOT-INF` layout | Manifest misconfigured/overwritten after repackage | Check Boot plugin manifest management |
| Incorrect `Start-Class` | Multiple main classes or wrong plugin config | Set Boot plugin `<mainClass>` explicitly |
| JAR has `BOOT-INF/classes` without `BOOT-INF/lib` | Repackage config, `NONE` layout, exclusions, or project has no runtime libs | Inspect POM, logs, and artifact |
| `java -jar` fails while `spring-boot:run` PASSES | Dev classpath differs from artifact runtime | Clean build and inspect JAR |
| `.jar.original` fails to run | Pre-repackage backup without Boot launcher/deps | Run the repackaged JAR instead |
| Another project using Boot JAR as dependency reports missing classes | Application classes reside under `BOOT-INF/classes` | Use a separate plain library JAR/module |
| Executable JAR breaks after re-zipping | Nested ZIP entries lost required layout/compression | Check nested JAR restrictions; rebuild via plugin |
| Works locally, fails in CI | Different JDK/Maven/profiles/artifact name/permissions | `mvn -version` and exact CI command |
| Missing `layers.idx` | Layers disabled or different version/config | Do not use index presence as sole classification check |
| App runs but resource not found | Wrong resource path or not copied | Check `BOOT-INF/classes/...` and `getResourceAsStream` |
| Garbled Vietnamese characters in properties | Wrong resource encoding or Java properties reader | Inspect bytes/UTF-8/Reader |

**Do not blame packaging for every `ClassNotFoundException`.** It can also stem from version mismatches, dependency exclusions, reflection, custom class loaders, or an incompatible runtime JDK. Read the actual root cause and stack trace.

## 29. Practice Exercises with Answers

1. **Where does a regular JAR created by the Maven JAR Plugin place the main class?**  
   **Answer:** Usually at the archive root matching its package path, e.g. `demo/app/Main.class`.

2. **Where does a Spring Boot executable JAR place the main application class?**  
   **Answer:** `BOOT-INF/classes/demo/app/Main.class` in the standard JAR layout.

3. **Where does Spring Boot place nested dependency JARs?**  
   **Answer:** `BOOT-INF/lib/`.

4. **Why not just embed dependency JAR files inside a plain JAR and run it?**  
   **Answer:** Standard Java loaders do not understand nested archive classpaths; Boot uses a dedicated launcher.

5. **In a Boot manifest, what is `Main-Class` usually?**  
   **Answer:** The Boot launcher, e.g., `org.springframework.boot.loader.launch.JarLauncher` in Boot 3.5.

6. **In a Boot manifest, what is `Start-Class` usually?**  
   **Answer:** The application class containing the `main` method.

7. **Can a regular JAR use `java -jar`?**  
   **Answer:** Yes, if it has a valid `Main-Class` and all runtime dependencies are provided.

8. **Which Maven goal creates the base JAR before repackaging?**  
   **Answer:** `maven-jar-plugin:jar` in the `package` phase per the JAR lifecycle.

9. **Which Maven goal converts the base JAR into a Boot executable JAR?**  
   **Answer:** `spring-boot:repackage`.

10. **When using `starter-parent` and declaring the Boot plugin, do you need to declare a new `repackage` execution?**  
    **Answer:** No; `starter-parent` already configures that execution.

11. **Without `starter-parent`, what must be added?**  
    **Answer:** Manage the version and bind the `repackage` goal to the lifecycle using a proper execution.

12. **Why should `spring-boot:repackage` not be run on a clean project?**  
    **Answer:** The goal requires a source archive already produced by `package`.

13. **Which flag in the lab temporarily skips repackaging?**  
    **Answer:** `-Dspring-boot.repackage.skip=true`.

14. **After repackaging without a classifier, what name is the original JAR usually kept under on the filesystem?**  
    **Answer:** Usually `*.jar.original` per default plugin behavior.

15. **Can `.jar.original` be used automatically as a Maven dependency classifier?**  
    **Answer:** No; it is merely a preserved original file, different from the classifier mechanism.

16. **To create both a plain JAR and an executable JAR in the same build, what should you choose?**  
    **Answer:** Use a classifier like `exec`, or better yet extract a library module when the goal is code sharing.

17. **Why is a Boot executable JAR unsuitable as a direct dependency?**  
    **Answer:** Application classes reside under `BOOT-INF/classes` rather than the standard classpath root.

18. **Which command shows whether a JAR has `BOOT-INF/lib`?**  
    **Answer:** `jar tf file.jar`, or Java `JarFile`.

19. **How does the resource path from source `config/build-label.txt` change upon repackaging?**  
    **Answer:** The entry moves to `BOOT-INF/classes/config/build-label.txt`, while the logical classpath resource path remains `/config/build-label.txt`.

20. **What is the standard way to run a default Boot executable JAR?**  
    **Answer:** `java -jar app.jar`.

21. **Why can `java -cp app.jar ...` fail on a Boot JAR?**  
    **Answer:** App classes are not at the JAR root; the command bypasses the Boot loader.

22. **Does `spring-boot:run` prove the executable JAR was packaged properly?**  
    **Answer:** No; it mainly supports running directly from the Maven project.

23. **What is `classpath.idx` for?**  
    **Answer:** Describes the order of nested JARs on the classpath when using the Boot loader as appropriate.

24. **Does `layers.idx` turn a JAR into a Docker image?**  
    **Answer:** No; it only describes layer metadata for image-building tooling.

25. **What layout does a Boot executable WAR have?**  
    **Answer:** Usually `WEB-INF/classes`, `WEB-INF/lib`, and possibly `WEB-INF/lib-provided`, unlike a Boot JAR.

26. **Does Boot layout `NONE` include an executable launcher by default?**  
    **Answer:** No; layout `NONE` does not bundle a launcher like the `JAR` layout.

27. **Does a shaded JAR necessarily contain nested JARs under `BOOT-INF/lib`?**  
    **Answer:** No; Shade usually merges classes/resources into the same archive.

28. **Why must nested dependency JAR entries use ZIP `STORED`?**  
    **Answer:** So the Boot loader can seek into nested JAR contents by design.

29. **Which two commands reproduce the difference from the same code?**  
    **Answer:** `mvn clean package -Dspring-boot.repackage.skip=true` for plain, and `mvn clean package` for the Boot JAR with a lab-style POM.

30. **Which Java 17 API inspects JAR entries?**  
    **Answer:** `java.util.jar.JarFile` with `getJarEntry` and `getManifest`.

31. **Why shouldn't you draw conclusions solely from the `.jar` extension?**  
    **Answer:** Plain JARs, shaded JARs, and Boot executable JARs can all share the same extension.

32. **When CI accidentally uploads a regular JAR instead of a Boot JAR, what should you inspect?**  
    **Answer:** Exact artifact filename/classifier, Maven repackage log, manifest, and `BOOT-INF` entries.

33. **In the lab, should the test fixture appear at `BOOT-INF/classes/fixtures/test-only.txt`?**  
    **Answer:** No; the fixture is a test resource and does not belong in the main artifact.

34. **Does the Boot Loader always extract all nested libs on startup?**  
    **Answer:** No; the loader accesses nested entries without extracting everything by default.

35. **Can a re-zipped Boot JAR fail even though `jar tf` still lists it?**  
    **Answer:** Yes; it can violate ZIP compression or loader layout requirements.

## 30. Pre-Deploy Artifact Review Checklist

- [ ] Clearly identify whether the release artifact is a **plain JAR**, Boot executable JAR, or executable WAR.
- [ ] Use Maven Wrapper/JDK and pinned compatible plugin versions for CI builds.
- [ ] Run `mvn clean package` or `clean verify` with the right profiles, settings, and build flags.
- [ ] Verify `spring-boot:repackage` actually ran and was not skipped unintentionally.
- [ ] Verify the JAR Plugin created the archive before the Boot Plugin repackaged it.
- [ ] Run `jar tf` to inspect entries of the actual artifact.
- [ ] For Boot JARs: confirm `BOOT-INF/classes` holds application classes and resources.
- [ ] For Boot JARs: confirm `BOOT-INF/lib` contains libraries matching selected dependencies.
- [ ] For Boot JARs: confirm the Boot launcher class exists at the root.
- [ ] Inspect the manifest and verify `Main-Class` and `Start-Class` for the version/layout.
- [ ] Run `java -jar` on the exact executable artifact, not just `spring-boot:run`.
- [ ] Do not use a Boot repackaged application artifact as an ordinary library dependency.
- [ ] If both artifacts are required, configure `classifier` explicitly; avoid uploading `.jar.original` by mistake.
- [ ] Check runtime resource paths via classpath APIs, without hardcoding `BOOT-INF/classes` in application code.
- [ ] Do not ship test fixtures, secrets, or dev-only configs in the main JAR.
- [ ] Do not manually re-zip nested JARs without obeying ZIP compression/layout rules.
- [ ] If using layered JARs/containers, check `layers.idx` and the image startup strategy.
- [ ] If using an executable WAR, apply `WEB-INF` layout rules instead of Boot JAR policies.
- [ ] Maintain dependency/security/licensing/provenance reports for the final artifact.
- [ ] Ensure local/CI/production use matching JAR paths, classifiers, Java runtimes, and startup commands.

## 31. Official Reference Documentation

- [Spring Boot — Packaging Executable Archives (Maven Plugin)](https://docs.spring.io/spring-boot/3.5/maven-plugin/packaging.html): how `repackage`, `.original`, classifier, manifest, and layouts work.
- [Spring Boot — Create an Executable JAR with Maven](https://docs.spring.io/spring-boot/3.5/how-to/build.html): starter-parent, boot plugin, dependency JARs, and classifiers.
- [Spring Boot — Executable JAR: Nested JARs](https://docs.spring.io/spring-boot/3.5/specification/executable-jar/nested-jars.html): `BOOT-INF/classes`, `BOOT-INF/lib`, loader classes, `classpath.idx`, and `layers.idx`.
- [Spring Boot — Launching Executable Jars](https://docs.spring.io/spring-boot/3.5/specification/executable-jar/launching.html): `JarLauncher`, `WarLauncher`, `PropertiesLauncher`, `Main-Class`, and `Start-Class`.
- [Spring Boot — NestedJarFile](https://docs.spring.io/spring-boot/3.5/specification/executable-jar/jarfile-class.html): how nested dependencies are read.
- [Spring Boot — Executable Jar Restrictions](https://docs.spring.io/spring-boot/3.5/specification/executable-jar/restrictions.html): ZIP `STORED` and class-loader caveats.
- [Spring Boot — Efficient Deployments](https://docs.spring.io/spring-boot/3.5/reference/packaging/efficient.html): exploded JAR/layers/optimized startup.
- [Apache Maven — Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/): packaging plain JARs.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `package`/`verify` phases.
- [Oracle Java 17 — jar Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html): `jar tf` and archive inspection.
- [Oracle Java 17 — JarFile API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarFile.html): reading manifest/entries in Java.

**Remember:** The difference lies not in the `.jar` suffix, but in **classpath layout and launch mechanism**. A plain JAR puts classes/resources at the archive root and typically needs runtime dependencies supplied separately; a Boot executable JAR uses `BOOT-INF/classes`, nested `BOOT-INF/lib`, the Boot loader, and the `Main-Class`/`Start-Class` manifest pair. To be sure which artifact is in use, **inspect the final JAR itself**, run `java -jar`, and cross-check the `repackage` build log instead of guessing from the filename.
