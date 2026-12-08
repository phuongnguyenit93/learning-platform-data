# When Do You Need a Custom Plugin Instead of Configuring an Existing Plugin in Maven?

## 1. The Decision to Make

Maven primarily executes builds through **plugin goals**. The Compiler Plugin compiles source code; the Surefire Plugin runs tests; the Resources Plugin processes resources; the JAR Plugin creates artifacts. These plugins already provide parameters, goals, and executions sufficient for most Java build requirements.

When a new requirement arises, the development team has several options: configure an existing plugin, combine plugins, share configuration via a parent POM, invoke a CLI tool, write an Enforcer rule, or **develop a custom Maven plugin**. Choosing the wrong solution often makes the build overly complex, hard to debug, and expensive to maintain.

**Rule of thumb:** only develop a custom plugin when there is **reusable new behavior** and the benefit of deep Maven integration outweighs the maintenance cost. A long POM or a hard-to-find plugin option **is not by itself a sufficient reason**.

This article provides decision criteria, ways to discover existing capabilities, trade-offs by scale, along with a complete Maven 3.9.x / Java 17 example. The example is a **release policy Maven plugin** that checks the relationship between the Maven project version and metadata in a configuration file. The files that can be copied into a hands-on project include the plugin POM, Java Mojo, validation logic, JUnit tests, consumer POM, policy file, and Main Java class.

## 2. Understanding Plugin, Goal, Phase, and Execution

| Term | Meaning | Example |
| --- | --- | --- |
| Plugin | Artifact containing one or more Maven goals | `maven-compiler-plugin` |
| Mojo/goal | An action provided by a plugin | `compiler:compile` |
| Lifecycle phase | Build coordination milestone | `validate`, `compile`, `test`, `package`, `verify` |
| Execution | Binds a goal to a phase and configuration | Running `enforcer:enforce` at `validate` |
| Parameter | Data that a plugin allows customizing | `release=17` |
| `build/plugins` | Plugins/goals actually used by the project | Compiler, Surefire |
| `pluginManagement` | Manages versions/default config, does not automatically create new executions | Corporate parent |
| `packaging=maven-plugin` | Maven project type used to build a plugin JAR | Custom goal |
| Core extension | Extends Maven core/session, distinct from an ordinary build plugin | Tracing/lifecycle extension |

Example when you only want Java 17:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
```

This is a **plugin configuration fragment**, not a complete POM. There is no need to write a new plugin just to invoke the compiler with Java 17.

### Distinguishing the Role of a Parent POM

If multiple repositories need the same Maven/JDK versions, Surefire options, plugin versions, or quality checks, creating a **parent POM** with `pluginManagement`/executions is usually easier than building a custom Java plugin. A parent POM only shares **configuration**; writing a Mojo only makes sense if you need to add **new execution logic**.

`<pluginManagement>` differs from `<build><plugins>`: managing a version does not automatically cause a goal to run in the lifecycle unless the goal is bound by default or instantiated/bound by the project.

## 3. Order of Solutions to Consider

When facing a new build requirement, evaluate options in order from lowest to highest cost:

1. **Look for an option/goal in the plugin already in use.** Check documentation and `help:describe -Ddetail`. A single parameter may solve it immediately.
2. **Add an execution for an existing goal.** If the action is right but runs in the wrong phase, use `<executions><execution><phase>...`.
3. **Use a parent POM/`pluginManagement`/profiles.** When the goal is consistent application across multiple modules/repos.
4. **Combine existing plugins.** For example, Resources + Compiler, Build Helper + Source Plugin, JAR/Assembly/Shade, Enforcer + Dependency Plugin.
5. **Extract a testable CLI/script.** When the task does not need the Maven model, is only used locally, or fits an external tool outside Maven.
6. **Write a custom Enforcer rule.** When the job is primarily checking a policy and failing/passing.
7. **Write a custom Maven plugin.** When you need multiple goals, lifecycle integration, project/artifact context, reusable build behavior, and a parameter contract.
8. **Write a core extension.** Only when an ordinary Mojo is insufficient because you must intercept Maven core/session/events/resolution; complexity is significantly higher.

**Benefit of this approach:** choose the simplest, least-privileged tool that still satisfies the requirement, rather than forcing the build team to maintain a new Maven API just to run a script.

## 4. Solution Selection Matrix

| Practical Requirement | Preferred Solution | When a Custom Plugin Is Worth Considering |
| --- | --- | --- |
| Pin Java release, compiler flags | Maven Compiler Plugin | When code generation/integration unavailable elsewhere is needed |
| Restrict Maven/JDK/dependency versions | Maven Enforcer Plugin | If a multi-step policy cannot be expressed with rules |
| Run unit and integration tests | Surefire/Failsafe Plugin | If a new test protocol is not supported |
| Copy/filter resources | Maven Resources Plugin | If domain-specific data transformation is required |
| Add a generated source directory | Build Helper Maven Plugin | If source content itself must be generated |
| Package JAR/WAR or fat JAR | JAR/WAR/Shade/Assembly | If the output format is genuinely new |
| Copy dependency artifacts | Maven Dependency Plugin | When domain-specific artifact export is needed |
| Share 10 plugin versions | Parent POM and `pluginManagement` | Usually no custom plugin needed |
| Run an external tool outside Maven | `exec-maven-plugin`/`maven-antrun-plugin` | When scattered scripts turn into a hard-to-verify workflow |
| Prohibit non-compliant release policies | Built-in/custom Enforcer rule | When standalone goals or deep Maven model/artifact integration are needed |
| Generate reports and attach custom artifacts | Find a corresponding plugin | May be justified with a custom Mojo |
| Intercept Maven core/session | Existing core extension | This is a different extension type, not a plugin goal |

**Check the actual plugin version and goal documentation.** A feature may already exist in a newer plugin version; do not reimplement logic just because you are reading documentation for an older version.

## 5. Checking Existing Plugins Before Creating a New Project

### 5.1. Reading `help:describe`

Example viewing Compiler Plugin parameters:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.14.1 -Dgoal=compile -Ddetail
```

The Maven Help Plugin reports goals, parameters, user properties, and default values according to the plugin descriptor.

Also check the web documentation for the exact version because:
- A parameter's default may change;
- A goal may already be bound by default by the packaging;
- An older plugin version may not support a new option;
- A parameter may apply to goal A but not exist on goal B.

### 5.2. Inspecting the Effective POM

```bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
```

Use this to verify inheritance and active profiles. It does not by itself prove that a goal actually ran. Check the Maven build log as well to see actual plugin executions.

### 5.3. Evaluating Third-Party Plugins

A community plugin is worth using when it has valid releases, a trustworthy source/repository, a clear license, Maven/JDK compatibility, an issue tracker, and security fixes. Do not pick an abandoned plugin or one from an unknown repository just to save a few lines of XML.

## 6. Example Where You Should Configure Enforcer Instead of Writing a New Plugin

An organization requires JDK 17+ and Maven 3.9+. Maven Enforcer already has built-in rules:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>enforce-toolchain</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireMavenVersion>
                        <version>[3.9,)</version>
                    </requireMavenVersion>
                    <requireJavaVersion>
                        <version>[17,)</version>
                    </requireJavaVersion>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is a fragment added to `<build><plugins>` of a POM, not a standalone POM file. Do not create a custom `CheckJdkMojo` just to check the conditions above.

Requirements such as enforcing test coverage, running Checkstyle, building a source JAR, generating a Javadoc JAR, or adding a source root should also start with existing plugins.

## 7. When Is a Custom Plugin Truly Justified?

A new plugin is justified when several of the following hold together:

- **New domain logic:** No built-in plugin/goal expresses the full required behavior.
- **Tightly coupled to Maven:** Needs project version, project basedir, artifact metadata, lifecycle phase, attached outputs, or reactor context.
- **Used across many repositories:** Need to share policy/code and upgrade it via a single artifact version.
- **Clear parameter API:** Users can configure or override a valid set of options.
- **Clear failure semantics:** Maven fails on violation with a message indicating how to fix it.
- **Deterministic output:** Does not silently write clock/user/path/random data into artifacts.
- **Acceptable testing cost:** Has unit and integration tests, verifying Maven/JDK compatibility.
- **Clear ownership:** Someone is responsible for security, releases, migration, versioning, and user support.

### Signs You Should NOT Write a Plugin

If it is just a single Linux command in one repo, requirements are unclear, there is no owner, or a built-in Enforcer rule solves it cleanly, a custom plugin will likely cost more than it is worth.

**Decision question:** Does the missing logic belong to *Maven behavior* or is it simply *a script that could run anywhere*?

## 8. Hands-on Lab: A Policy Specific Enough to Illustrate a Plugin

Suppose a team mandates:

- Every project has a `config/release-policy.properties` file.
- `release.channel` only accepts `stable` or `preview`.
- A Maven version ending in `-SNAPSHOT` must use `preview`.
- A version not ending in `-SNAPSHOT` must use `stable`.
- `release.owner` must be a valid team ID starting with a lowercase letter; the rest allows lowercase letters, digits, and hyphens.

This is an **example policy**, not a Maven standard rule. It combines project version metadata, file contents, and a multi-condition business rule. It could still be implemented as a **custom Enforcer rule**, but here we intentionally create a standalone Mojo to learn Maven plugin packaging and lifecycle.

Expected matrix:

| Project version | Channel | Owner | Result |
| --- | --- | --- | --- |
| `1.0.0` | `stable` | `platform` | PASS |
| `1.1.0-SNAPSHOT` | `preview` | `platform` | PASS |
| `1.0.0` | `preview` | `platform` | FAIL |
| `1.1.0-SNAPSHOT` | `stable` | `platform` | FAIL |
| `1.0.0` | `stable` | empty | FAIL |
| `1.0.0` | missing file | — | FAIL |

### 8.1. Workspace Structure

```text
plugin-lab/
├── release-policy-maven-plugin/
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/example/build/policy/
│       │   ├── PolicyValidator.java
│       │   └── CheckPolicyMojo.java
│       └── test/java/com/example/build/policy/
│           └── PolicyValidatorTest.java
└── sample-app/
    ├── pom.xml
    ├── config/release-policy.properties
    └── src/main/java/com/example/app/Main.java
```

The two directories are **two independent Maven projects**. There is no root aggregator POM. You must install or publish the plugin before the consumer can resolve the goal.

### 8.2. Complete Plugin POM

Create `release-policy-maven-plugin/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.build</groupId>
    <artifactId>release-policy-maven-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>3.9.16</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>3.16.0</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-plugin-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a **complete POM**, usable with Maven 3.9.x and JDK 17 with repositories configured for the pinned artifacts.

Key points:
- Packaging `maven-plugin` differs from standard `jar`.
- `maven-plugin-api` provides `AbstractMojo`, `MojoFailureException`, and `MojoExecutionException`.
- `maven-plugin-annotations` provides `@Mojo`, `@Parameter`, and `LifecyclePhase`.
- Both dependencies for the Maven Plugin API/annotations use `provided`, avoiding bundling them as runtime dependencies of the plugin.
- Maven Plugin Plugin `3.16.0` generates the plugin descriptor during `process-classes` per the Maven plugin lifecycle.
- Maven Compiler Plugin pins Java release 17, meaning the plugin **requires a JDK 17+ runtime** when running inside the Maven process.
- Surefire runs JUnit tests in the test phase.
- Although Maven Plugin API `3.9.16` is chosen for the example, production projects must test the minimum supported Maven core version and Maven 4 if support is claimed.

### 8.3. Separating Business Logic from Maven: `PolicyValidator.java`

File `release-policy-maven-plugin/src/main/java/com/example/build/policy/PolicyValidator.java`:

```java
package com.example.build.policy;

import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public final class PolicyValidator {

    private PolicyValidator() {
    }

    public static void validate(Path file, String projectVersion)
            throws IOException {
        if (file == null || !Files.isRegularFile(file)) {
            throw new IllegalArgumentException("Release policy file is missing");
        }
        if (projectVersion == null || projectVersion.isBlank()) {
            throw new IllegalArgumentException("Project version is missing");
        }

        Properties values = new Properties();
        try (Reader reader =
                     Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            values.load(reader);
        }

        String channel = values.getProperty("release.channel", "");
        String owner = values.getProperty("release.owner", "");

        if (!"stable".equals(channel) && !"preview".equals(channel)) {
            throw new IllegalArgumentException(
                    "release.channel must be stable or preview");
        }

        String expected = projectVersion.endsWith("-SNAPSHOT")
                ? "preview" : "stable";
        if (!expected.equals(channel)) {
            throw new IllegalArgumentException(
                    "Project version " + projectVersion
                    + " requires release.channel=" + expected);
        }

        if (!owner.matches("[a-z][a-z0-9-]*")) {
            throw new IllegalArgumentException(
                    "release.owner must be a lowercase team id");
        }
    }
}
```

This is **compilable Java 17**. No Maven container is required to unit-test the business rule, because the logic only reads a `Path` and `String projectVersion` and throws exceptions for invalid cases.

Technical notes:
- `Properties.load(Reader)` reads from the configured UTF-8 `Reader`.
- String comparison uses `"stable".equals(...)` to avoid `NullPointerException`.
- `-SNAPSHOT` is the example suffix. If an organization uses other qualifiers, the policy must be extended explicitly.
- Do not log the entire file because a production policy file might contain sensitive data.
- Produces no random output, so this check is deterministic for stable inputs.
- If the policy requires rejecting duplicate properties, a dedicated strict parser is needed; `Properties` by default silently overwrites duplicate keys. This is a known limitation of the example.

### 8.4. Adapter for Maven: `CheckPolicyMojo.java`

File `release-policy-maven-plugin/src/main/java/com/example/build/policy/CheckPolicyMojo.java`:

```java
package com.example.build.policy;

import java.io.File;
import java.io.IOException;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugin.MojoFailureException;
import org.apache.maven.plugins.annotations.LifecyclePhase;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;

@Mojo(
    name = "check-policy",
    defaultPhase = LifecyclePhase.VALIDATE,
    threadSafe = true
)
public final class CheckPolicyMojo extends AbstractMojo {

    @Parameter(
        property = "releasePolicy.file",
        defaultValue = "${project.basedir}/config/release-policy.properties",
        required = true
    )
    private File policyFile;

    @Parameter(
        defaultValue = "${project.version}",
        readonly = true,
        required = true
    )
    private String projectVersion;

    @Override
    public void execute()
            throws MojoExecutionException, MojoFailureException {
        try {
            PolicyValidator.validate(
                    policyFile.toPath(), projectVersion);
            getLog().info(
                    "Release policy valid for version " + projectVersion);
        } catch (IllegalArgumentException exception) {
            throw new MojoFailureException(exception.getMessage());
        } catch (IOException exception) {
            throw new MojoExecutionException(
                    "Cannot read release policy file", exception);
        }
    }
}
```

**Role of the annotations:**

| Annotation/API | Effect |
| --- | --- |
| `@Mojo(name="check-policy")` | Registers a Maven goal |
| `defaultPhase=LifecyclePhase.VALIDATE` | Indicates the default phase of the goal when bound |
| `threadSafe=true` | Declares the goal safe for parallel Maven when the implementation genuinely uses no shared mutable state |
| `@Parameter(property="releasePolicy.file")` | Allows overriding the file via a Maven property |
| `${project.basedir}` | File path relative to the consumer project |
| `${project.version}` | Retrieves the version from the Maven project model |
| `getLog().info(...)` | Logs via the Maven API instead of `System.out.println` |
| `MojoFailureException` | Policy violation, expected build failure |
| `MojoExecutionException` | Unexpected I/O, execution error |

**Important:** `@Mojo(defaultPhase=VALIDATE)` **does not automatically cause every Maven project to run that goal**. The consumer must declare a plugin execution in its POM or invoke the full-coordinate goal on the command line.

**Thread safety:** The implementation only reads a file belonging to the current project and uses no static mutable state, so `threadSafe=true` is appropriate for the example. A plugin that writes to the same shared file from multiple modules must not be declared thread-safe merely by adding the annotation.

### 8.5. Unit Tests: `PolicyValidatorTest.java`

File `release-policy-maven-plugin/src/test/java/com/example/build/policy/PolicyValidatorTest.java`:

```java
package com.example.build.policy;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PolicyValidatorTest {

    @TempDir
    Path tempDir;

    private Path writePolicy(String text) throws Exception {
        Path file = tempDir.resolve("release-policy.properties");
        return Files.writeString(file, text, StandardCharsets.UTF_8);
    }

    @Test
    void stableReleasePasses() throws Exception {
        Path file = writePolicy(
                "release.channel=stable\nrelease.owner=platform\n");
        assertDoesNotThrow(
                () -> PolicyValidator.validate(file, "1.0.0"));
    }

    @Test
    void snapshotPreviewPasses() throws Exception {
        Path file = writePolicy(
                "release.channel=preview\nrelease.owner=platform\n");
        assertDoesNotThrow(
                () -> PolicyValidator.validate(file, "1.1.0-SNAPSHOT"));
    }

    @Test
    void previewOnReleaseFails() throws Exception {
        Path file = writePolicy(
                "release.channel=preview\nrelease.owner=platform\n");
        assertThrows(IllegalArgumentException.class,
                () -> PolicyValidator.validate(file, "1.0.0"));
    }

    @Test
    void missingOwnerFails() throws Exception {
        Path file = writePolicy("release.channel=stable\n");
        assertThrows(IllegalArgumentException.class,
                () -> PolicyValidator.validate(file, "1.0.0"));
    }

    @Test
    void missingFileFails() {
        Path file = tempDir.resolve("absent.properties");
        assertThrows(IllegalArgumentException.class,
                () -> PolicyValidator.validate(file, "1.0.0"));
    }
}
```

**Five tests** consisting of two success cases and three expected failure cases. `@TempDir` lets each test operate in its own folder. These are logic unit tests; they do not yet verify the Maven plugin descriptor, parameter injection, or lifecycle binding — you must also run a consumer project.

### 8.6. Building, Testing, and Installing the Plugin

From `plugin-lab`:

```bash
mvn -B -ntp -f release-policy-maven-plugin/pom.xml clean install
```

With a suitable environment and repositories, expected results:
- Compiles the two plugin/validator classes.
- Runs **5 JUnit tests**, 0 failures/errors.
- Generates the descriptor via `maven-plugin-plugin`.
- Packages the plugin JAR and installs it alongside the POM into the **local Maven repository**.

Verify:

```bash
jar tf release-policy-maven-plugin/target/release-policy-maven-plugin-1.0.0.jar
```

Look for the entry:

```text
META-INF/maven/plugin.xml
```

This file maps goals/parameters for Maven. **Having `CheckPolicyMojo.class` without the descriptor is not enough for Maven to use it as a plugin goal.**

Running `mvn install` **does not publish to a remote repository**. If CI runs on another machine, you must publish to a valid repository/`pluginRepositories` or install from source inside the pipeline.

## 9. Consumer POM: Using the Plugin as a Quality Gate

Create `sample-app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.app</groupId>
    <artifactId>sample-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>com.example.build</groupId>
                <artifactId>release-policy-maven-plugin</artifactId>
                <version>1.0.0</version>
                <executions>
                    <execution>
                        <id>validate-release-policy</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>check-policy</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a **standalone** consumer POM with a pinned plugin version. The plugin is declared under `<build><plugins>`, **not placed in `<dependencies>`** like a library JAR.

The consumer binds the goal to the `validate` phase to fail early before compilation. You can override the file with a fragment **inside the plugin**:

```xml
<configuration>
    <policyFile>${project.basedir}/config/service-release.properties</policyFile>
</configuration>
```

Or via the user property `-DreleasePolicy.file=...`; test the precedence of important overrides in your supported Maven version.

### 9.1. File `sample-app/config/release-policy.properties`

```properties
release.channel=stable
release.owner=platform
```

With project version `1.0.0`, the policy is valid.

### 9.2. File `sample-app/src/main/java/com/example/app/Main.java`

```java
package com.example.app;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from sample-app");
    }
}
```

The Maven plugin only checks the policy before compilation; it does not affect the Java main class.

### 9.3. Running the Consumer

After installing the plugin beforehand:

```bash
mvn -B -ntp -f sample-app/pom.xml validate
```

The Maven log on success will contain:

```text
[INFO] Release policy valid for version 1.0.0
```

This is **only one expected log line**, not the full Maven stdout. The INFO level and prefix format may vary by Maven version.

Build/verify:

```bash
mvn -B -ntp -f sample-app/pom.xml clean verify
```

Run Java from the `plugin-lab` root:

```bash
java -cp sample-app/target/classes com.example.app.Main
```

**Exact stdout of Java main:**

```text
Hello from sample-app
```

Do not use `java -jar` when there is no `Main-Class` manifest entry; this POM only produces a library-style JAR.

### 9.4. Testing an Invalid Policy

In a practice copy, change the `.properties` file to:

```properties
release.channel=preview
release.owner=platform
```

Keeping POM version `1.0.0`, run:

```bash
mvn -B -ntp -f sample-app/pom.xml validate
```

**Expectation:** Maven fails during `validate` with part of the message:

```text
Project version 1.0.0 requires release.channel=stable
```

Because `PolicyValidator` throws `IllegalArgumentException`, the Mojo converts it into `MojoFailureException`. That is an **expected policy failure**, not a Maven dependency-resolution error.

Restore `stable` after testing.

### 9.5. Testing a Valid SNAPSHOT

Change the consumer version to `1.1.0-SNAPSHOT`, policy:

```properties
release.channel=preview
release.owner=platform
```

The `check-policy` goal should PASS, because `projectVersion.endsWith("-SNAPSHOT")` is true. Revert both version and channel before doing a production release.

## 10. Testing a Plugin at Multiple Layers

### Unit Tests

`PolicyValidatorTest` tests domain logic without needing a Maven process. The advantage is fast tests with clear inputs and expected results.

### Plugin Descriptor and Injection

After `mvn package`, inspect `META-INF/maven/plugin.xml`, goal `check-policy`, and parameters `policyFile` and `projectVersion`. If the JAR does not contain the descriptor, check `<packaging>maven-plugin</packaging>`, `@Mojo`, and the Maven Plugin Plugin goal.

You can use the Help Plugin to inspect the published goal:

```bash
mvn -B -ntp -f sample-app/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=com.example.build:release-policy-maven-plugin:1.0.0 -Dgoal=check-policy -Ddetail
```

### Integration Tests

Test on a real consumer project:
1. Release + stable: PASS.
2. SNAPSHOT + preview: PASS.
3. Release + preview: FAIL.
4. Missing file: FAIL.
5. Missing/invalid owner: FAIL.
6. Custom file override: correct file.
7. Multi-module reactor: no cross-module contamination of project version/basedir.
8. Target Maven/JDK versions: plugin loads successfully.
9. Parallel build if `threadSafe=true` is declared.
10. Does not print sensitive file contents to logs.

The **Apache Maven Plugin Testing Harness** helps test Mojo/component injection; starting from 3.4.0 the project supports JUnit 5 `MojoExtension` and `@MojoTest`. For production plugins, add harness tests alongside unit and CLI integration tests.

**Passing pure unit tests does not mean the Maven plugin works.** Goal descriptor, Maven classloader, POM execution binding, and repository lookup still must be verified separately.

## 11. Choosing a Lifecycle Phase and Invoking the Goal

Invoke standalone via full coordinates:

```bash
mvn -B -ntp -f sample-app/pom.xml com.example.build:release-policy-maven-plugin:1.0.0:check-policy
```

Or bind into the consumer lifecycle:

```xml
<executions>
    <execution>
        <id>validate-release-policy</id>
        <phase>validate</phase>
        <goals>
            <goal>check-policy</goal>
        </goals>
    </execution>
</executions>
```

This fragment is already in the consumer POM. Common phase choices:
- `validate`: check config/policy without needing compiled classes.
- `generate-sources`: generate Java source before compile.
- `process-resources`: prepare resources for the artifact.
- `package`: process the artifact after packaging.
- `verify`: verify post-conditions after tests/packaging.
- `deploy`: publish; must ensure credentials, permissions, and release semantics.

**Do not create a Mojo that re-runs `mvn clean verify` via a subprocess and binds itself to `verify`**. This can cause recursive builds, double execution, deadlocks, and complex diagnostics. Forking a lifecycle is an advanced technique requiring strong justification.

## 12. Plugin Naming, Prefix, and Distribution

Plugins outside Apache Maven should follow the `your-prefix-maven-plugin` convention, e.g., `release-policy-maven-plugin`.

The `maven-your-prefix-plugin` form is reserved for official Apache Maven plugins (`org.apache.maven.plugins`) and should not be used for custom plugins.

The prefix `release-policy` can be inferred from `artifactId` and plugin group metadata, but the short command:

```bash
mvn release-policy:check-policy
```

does not always resolve if Maven does not yet know the plugin group, lacks metadata, or settings omit `pluginGroups`.

**Recommendation for guides and CI:** use full-coordinate syntax on initial runs:

```bash
mvn com.example.build:release-policy-maven-plugin:1.0.0:check-policy
```

### Repositories and `pluginRepositories`

- `<pluginRepositories>` or Maven settings/mirrors are used to locate **build plugins**.
- `<repositories>` are used for **project dependencies**.
- `mvn install` only saves the plugin JAR/POM into the **local** repository.
- `mvn deploy` publishes the plugin to **remote**, given valid `distributionManagement`/credentials and release policy.

A plugin that only exists in a developer's local repository will cause CI or teammates' machines to hit `PluginResolutionException`. Do not replace credentials by committing tokens in the POM.

## 13. When Should You Write a Custom Enforcer Rule Instead of a Mojo?

An **Enforcer rule** is the closest alternative when the need is simply a PASS/FAIL policy.

Choose a custom Enforcer rule if:
- There is a single invariant, generating no files or artifacts.
- The team already uses Maven Enforcer as its quality gate.
- You want to leverage existing `enforcer:enforce`.
- You only need to test a policy, without needing standalone plugin goals.

Choose a custom Maven plugin if:
- You need multiple goals with distinct responsibilities.
- You need integration with project artifacts, source roots, or output attachments.
- You want a dedicated lifecycle API and parameter contract.
- There are many consumer repos needing shared documentation/semantics.
- There is a dedicated owner/team for maintenance and releases.

**The `check-policy` example in this article could use a custom Enforcer rule.** Choosing a Mojo here is solely to illustrate when a team decides it needs a standalone plugin goal; it does not imply Enforcer cannot do it.

## 14. Script/CLI Tool or Maven Plugin?

An independent CLI tool can be invoked via `exec-maven-plugin` or `maven-antrun-plugin`. This is a reasonable solution when:
- The tool already exists and already has tests;
- It does not need to read Maven internals;
- It is used in a single project or small CI workflow;
- You can control exit codes, environment, timeouts, and paths.

Drawbacks when applied broadly:
- Shell quoting differs between Windows and Linux;
- Requires an external language/runtime/toolchain;
- Scattered script copies are hard to upgrade;
- No Maven plugin descriptor/parameter documentation;
- Logging, error classification, caching, and lifecycle integration may be less clear.

If the job swells into multiple nested shell commands reused across many repos, a proper plugin can help **encapsulate the API and limit drift**. However, you do not need to turn every CLI tool into a Maven plugin.

## 15. Ordinary Plugin vs. Maven Core Extension

An ordinary Maven plugin executes a goal during the lifecycle. A core extension can be loaded from `.mvn/extensions.xml` and intercept the Maven session, event spying, resolution, or lifecycle internals.

**Do not develop a core extension** if you only want to validate files, generate source, copy resources, or attach an artifact with a Mojo. Core extensions carry larger compatibility/security impact, so they are a rare choice when plugin goals cannot suffice.

## 16. Performance, Reproducibility, and Thread Safety

### Thread Safety

If a plugin is attached across multiple modules, Maven may run modules in parallel with `-T`. A Mojo declaring `threadSafe=true` must avoid:
- Static mutable caches shared across goals;
- Writing to the same global file for all modules;
- Writing to the local repo without locking;
- Using dependency libraries that are not thread-safe.

The policy example only reads a file in `project.basedir` and has no shared mutable state, so declaring `threadSafe` has a sound basis. Plugins that produce output must write under a per-module path or provide explicit synchronization.

### Reproducible Outputs

If a plugin generates code/artifacts:
- Sort files/entries deterministically;
- Use UTF-8 and controlled timezone/locale;
- Do not embed `Instant.now()`, username, hostname, or absolute checkout paths;
- Honor `project.build.outputTimestamp` when using archive-aware tools;
- Place output under `project.build.directory` (usually `target`) and avoid modifying tracked source files;
- Verify two clean builds via hash/Artifact Plugin comparison.

**Read/validate-only plugins** should keep logic deterministic; avoid uncached network requests and current-time data unless required by policy.

### Logging, Errors, and Security

Distinguish clearly:
- Correctable policy violation -> `MojoFailureException`.
- File I/O error / unexpected exception -> `MojoExecutionException`.
- Optional input with documented fallback -> log the fallback clearly.
- Missing required input -> fail early.

Do not catch `Exception` and treat it as success. Do not log secrets or entire properties files. CI build plugins run with the runner's filesystem/network privileges, so plugins represent **a supply-chain risk** requiring security review.

## 17. Compatibility and Versioning of a Custom Plugin

When a plugin is used across multiple repos, the following become the **public API of the build system**:
- Goal name and parameter names;
- Defaults/user properties;
- Lifecycle phases and failure behavior;
- Minimum Maven/JDK runtime;
- Output paths/formats;
- Plugin version and artifact coordinates.

A seemingly small change can break consumers:
- Renaming `check-policy` to `validate` without keeping an alias.
- Changing the `policyFile` default directory.
- Bumping the plugin bytecode target from Java 17 to Java 21.
- Changing a warning into a failure by default.
- Dropping `release.channel=preview` without a migration path.

**Must have:** changelog, compatibility matrix, release notes, deprecation window, migration docs, and integration tests against real consumer POMs.

### Cost/Benefit Before Release

| Approach | Initial Cost | Long-Term Cost |
| --- | --- | --- |
| Configure existing plugin | Low | Tracking plugin version/changes |
| Parent POM + Enforcer | Low–medium | Managing inheritance/profiles |
| Script/CLI | Low–medium | Cross-platform, environment/toolchain |
| Custom Enforcer rule | Medium | Rule API, tests, versioning |
| Custom Maven plugin | Higher | API/compatibility, publishing, security, user support |
| Core extension | Very high | Maven core behavior/compatibility |

There is no absolute threshold like "over 20 repos means write a plugin." Decide based on reuse, complexity, maintenance, and drift risk across projects.

## 18. Common Errors and How to Handle Them

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Goal not found | Missing descriptor or wrong `@Mojo(name=...)` | Check JAR and `plugin.xml` |
| `No plugin descriptor found` | Project uses `jar` instead of `maven-plugin` or descriptor goal failed | Check packaging/Plugin Plugin |
| `No plugin found for prefix` | Maven cannot find group/prefix metadata | Use full coordinates |
| `PluginResolutionException` | Plugin not installed/published or wrong `pluginRepositories` | Check local/remote repo |
| Goal does not run on `mvn validate` | Consumer did not bind execution | Check `<executions><phase>validate` |
| `policyFile` null | Incorrect parameter injection/descriptor | Help Plugin + integration test |
| JDK too old | Plugin compiled for Java 17 | Check `mvn -version` |
| Invalid business policy | Validation intentionally failed | Fix config/version |
| File unreadable | I/O error | Check permissions/path |
| Helper test passes but plugin fails | Descriptor/binding not tested | Consumer integration |
| Plugin uses `System.out` | Logging not following Maven conventions | Use `getLog()` |
| Logs contain secrets | Logging raw properties/user parameters | Redact, restrict logging |
| `-T` causes race | Shared mutable state/global output | Check thread safety |
| CI fails to resolve plugin | Installed only on dev machine | Publish/install in CI |
| Maven 4 upgrade fails | Different plugin API/core compatibility | Test matrix beforehand |
| Plugin under `<dependencies>` does not run | Not declared as a build plugin | Move into `<build><plugins>` |
| `pluginManagement` does not run goal | Only manages version/config | Bind/instantiate plugin |
| `BUILD SUCCESS` but policy never ran | Missing execution or inactive profile | Check build log |
| Plugin fails to write expected output | Wrong phase/basedir/permissions | Check goal contract |
| `target` files written non-deterministically | Timestamp/random/ordering | Reproducibility tests |

### Debug Checklist

1. Record Maven/JDK/plugin GAV.
2. Read the Maven plugin build log; verify 5 JUnit tests.
3. Check `META-INF/maven/plugin.xml` inside the JAR.
4. Invoke the goal using full coordinates.
5. Run `help:describe -Ddetail`.
6. Check consumer execution binding.
7. Check `@Parameter` values, defaults, and paths.
8. Distinguish `MojoFailureException` vs `MojoExecutionException`.
9. Run valid/invalid consumer integration tests.
10. Test supported Maven/JDK versions.
11. Verify parallel behavior if `threadSafe`.
12. Review security/logs before publishing.

## 19. Practice Exercises

1. A project only wants Java 17 and Surefire 3.5.4: is a custom plugin needed? **No**, use Compiler/Surefire and a parent POM.
2. Need to fail the build if Maven is older than 3.9: what should you use? **Enforcer `requireMavenVersion`**.
3. Want to add a new source root: which plugin should you check first? **Build Helper Maven Plugin**.
4. Have a tested CLI tool used in only one repo: lightest option? **exec/script** if portability and security fit.
5. Have a policy shared across 35 repos that needs to read `project.version`: what solution? **Check a custom Enforcer rule first**, then consider a Mojo if standalone goal APIs are needed.
6. Plugin has `@Mojo` but the JAR lacks a descriptor: does Maven know the goal? **No**.
7. Why is `@Mojo(defaultPhase=VALIDATE)` not enough for consumers to run automatically? **Execution/binding is required**.
8. Consumer POM places the plugin under `<dependencies>`: is that right? **No**, goals belong under `<build><plugins>`.
9. What happens for `1.2.0-SNAPSHOT` with channel `stable` in the demo? **FAIL**, requires `preview`.
10. Plugin writes to a single global file from every module yet sets `threadSafe=true`: valid? **No**, shared side effects must be fixed.
11. Unit tests for `PolicyValidator` pass but the consumer fails: where to look? **Descriptor, parameters, plugin resolution, lifecycle binding**.
12. When Maven 3 passes but Maven 4 fails, can you claim Maven 4 support? **No**, compatibility must be tested.
13. What does the consumer Java `Main` print? **Hello from sample-app**.
14. When a policy file contains secrets, should you print `Properties` to the log? **No**.
15. A requirement already exists in Enforcer and is needed across 20 repos: parent POM or custom plugin? **Prefer parent + Enforcer**, do not build an unnecessary Mojo.

## 20. Checklist Before Writing or Releasing a Plugin

- [ ] Requirement is genuinely new behavior, not just repeated configuration.
- [ ] Checked docs/`help:describe` for existing plugins.
- [ ] Evaluated parent POM, `pluginManagement`, and profiles.
- [ ] Evaluated Enforcer built-in/custom rules.
- [ ] Considered script/CLI and portability issues.
- [ ] Clear reuse value, lifecycle integration, and owner.
- [ ] Plugin named following the `...-maven-plugin` convention.
- [ ] Uses `<packaging>maven-plugin</packaging>`.
- [ ] `@Mojo` goals and `@Parameter` parameters have a clear contract.
- [ ] Maven Plugin Plugin generates `META-INF/maven/plugin.xml`.
- [ ] Plugin API/annotations/Compiler versions are pinned.
- [ ] Has unit tests and integration tests on a consumer POM.
- [ ] Goals are bound to the appropriate phase.
- [ ] Business errors and I/O errors are distinguished.
- [ ] Does not log secrets; does not write outside allowed filesystem scope.
- [ ] Thread-safety tested if parallel support is claimed.
- [ ] Reproducibility strategy in place if generating artifacts.
- [ ] Consumers have valid repository/`pluginRepositories` configured.
- [ ] Maven/JDK runtime compatibility verified.
- [ ] Has owner, changelog, migration plan, and security review.
- [ ] Better ROI than lighter configuration/custom rule solutions.

**Conclusion:** Before developing a Maven plugin, ask **whether an existing plugin already has a goal/parameter that meets the need**, then check parent POM, Enforcer, build-helper, and scripts/CLIs. When you truly need domain-specific behavior reused across builds, deeply integrated with the Maven lifecycle/model, and backed by testing, versioning, and ownership, a custom plugin can be the right choice. Clearly design `@Mojo`, `@Parameter`, the descriptor, phases, exception semantics, and consumer contract; do not build a new plugin merely to avoid learning existing Maven configuration.

## Official References

- [Apache Maven — Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Plugin Plugin — Overview](https://maven.apache.org/plugin-tools/maven-plugin-plugin/)
- [Apache Maven Plugin Plugin — Java Annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html)
- [Apache Maven Plugin Plugin — plugin:descriptor](https://maven.apache.org/plugin-tools/maven-plugin-plugin/descriptor-mojo.html)
- [Apache Maven — Plugin Prefix Resolution](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html)
- [Apache Maven Help Plugin — help:describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html)
- [Apache Maven Enforcer — Built-in Rules](https://maven.apache.org/enforcer/enforcer-rules/)
- [Apache Maven — Plugin Testing Harness](https://maven.apache.org/plugin-testing/maven-plugin-testing-harness/)
- [Apache Maven — Plugins Compatibility Plan](https://maven.apache.org/developers/compatibility-plan.html)