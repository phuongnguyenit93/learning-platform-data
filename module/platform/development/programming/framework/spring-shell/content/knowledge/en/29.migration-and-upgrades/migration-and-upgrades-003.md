# Upgrading Spring Framework, Spring Boot, and Java in Sync

When upgrading a Spring Shell application, do not treat Spring Framework, Spring Boot, and Java versions as three independent numbers. Spring Boot is released with a baseline version of Spring Framework and a tested set of dependencies. Spring Shell also maintains a compatibility matrix with Spring Boot. Java, Maven, or Gradle must satisfy the requirements of the chosen Boot version. Changing only one dependency while keeping the others on an older generation can allow the application to compile yet fail at startup, command execution, or packaging.

The safe upgrade approach is to choose a compatible version tuple first, let the Spring Boot BOM manage Spring Framework and most Spring libraries, declare the Spring Shell version according to the official matrix, and set the Java toolchain and runtime within the supported range. Then upgrade step by step, inspect the dependency tree, and run tests against the real artifact.

This article focuses on Spring Shell 3.4.x/4.0.x, Spring Boot 3.4.x/3.5.x/4.0.x, Spring Framework 6.2.x/7.0.x, and Java 17 and above. Specific versions in the examples are reference milestones from current release documentation; when starting a new project, check the latest maintenance releases and support matrix.

## Understanding Relationships Between Versions

The three components play distinct roles:

- **Java** provides the compiler, bytecode, and runtime the application needs to run. Both the JDK used to build and the JRE/JDK in the deployment environment must be compatible.
- **Spring Framework** provides the container, dependency injection, transactions, events, resources, and core APIs.
- **Spring Boot** integrates the Framework with other libraries, providing auto-configuration, starters, plugins, and a managed set of dependencies.
- **Spring Shell** builds the command model, parser, terminal, components, and runners on top of Spring; its version must be compatible with a supported Spring Boot line.

The dependency relationships can be visualized as follows:

```mermaid
flowchart TD
    J[Java JDK and runtime] --> B[Spring Boot]
    B --> F[Spring Framework managed by Boot BOM]
    B --> D[Dependencies managed by Boot BOM]
    B --> S[Spring Shell compatible with Boot]
    S --> C[Command, parser, and terminal APIs]
    M[Maven or Gradle] --> J
    M --> B
    M --> S
```

The Spring Boot BOM is the central management point for most dependencies. Spring Shell has its own release versioning, so it should be selected from the compatibility matrix and declared explicitly. Java and build tools are chosen according to the system requirements of the Boot line.

## Reference Compatibility Matrix

The Spring Shell matrix publishes supported Spring Boot lines as follows:

| Spring Shell | Published compatible Spring Boot | Baseline Spring Framework | Java per Spring Boot requirements |
| --- | --- | --- | --- |
| 3.4.x | 3.4.x and 3.5.x | 6.2.x | Boot 3.4: Java 17–24; Boot 3.5: Java 17–25 |
| 4.0.x | 4.0.x | 7.0.x | Java 17–27 |

Current patch requirements illustrate differences across lines:

| Spring Boot patch | Minimum Spring Framework per system requirements | Supported Java |
| --- | --- | --- |
| 3.4.13 | 6.2.15 or later | 17 to 24 |
| 3.5.16 | 6.2.19 or later | 17 to 25 |
| 4.0.10 | 7.0.11 or later | 17 to 27 |

The Boot BOM selects the specific managed Framework patch for that release. The "minimum" column in system requirements documentation is not advice to manually pin a different Framework version in your build.

At the time of writing, Spring Boot documentation also lists Boot 4.2.0 with Spring Framework 7.1.0 or later and Java 17–27. However, the Spring Shell compatibility matrix published above only lists Boot 4.0.x paired with Shell 4.0.x, without explicitly listing Boot 4.1.x or 4.2.x. If you want to use newer Boot lines, verify the latest Spring Shell matrix or corresponding release notes before pairing versions; do not infer compatibility just because both share major version 4.

Java 17 is the minimum across the Boot lines above. Java 21 or 25 can be a good choice if all libraries, plugins, agents, and deployment environments support it. If the project still needs to run on Boot 3.4.x, do not use JDK 25 because that line only declares support up to Java 24.

## Why Should You Not Pin Spring Framework Manually?

Each Spring Boot release is tied to a baseline Spring Framework version. The `spring-boot-dependencies` BOM manages versions for modules like `spring-core`, `spring-context`, `spring-beans`, `spring-aop`, and related libraries. When upgrading Boot, the BOM updates them as a tested set.

For example, avoid declaring a separate Framework version like this:

```xml
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-context</artifactId>
    <version>7.0.11</version>
</dependency>
```

If the application still uses Spring Boot 3.5.x, this declaration can mix a Framework 7 module into a dependency set based on Framework 6.2. The result can be `NoSuchMethodError`, `ClassNotFoundException`, auto-configuration errors, or failures that only surface along a specific execution path.

When using Spring Boot, declare Spring dependencies without a version so the BOM selects the version:

```xml
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-context</artifactId>
</dependency>
```

Only override the Framework version when there is a specific technical reason, compatibility has been verified, and thorough testing is in place. For normal applications, upgrade the appropriate Spring Boot patch/minor to receive the managed Framework set.

## Choose a Version Tuple Before Editing the Build

Before updating `pom.xml` or `build.gradle`, create a target table:

| Component | Value to determine |
| --- | --- |
| Spring Shell | Line compatible with Boot, e.g., 3.4.x or 4.0.x |
| Spring Boot | A maintenance release within a supported line |
| Spring Framework | Let Boot BOM choose, do not set separately in build |
| Java | JDK used for compile/test and deployment runtime |
| Maven/Gradle | Wrapper meeting target Boot requirements |
| Spring Cloud or other portfolios | Release train compatible with target Boot |
| Database driver, logging, test library | Versions supporting target Java and Boot |

Example of two target tuples:

| Goal | Spring Shell | Spring Boot | BOM-managed Framework | Sample Java |
| --- | --- | --- | --- | --- |
| Maintain generation 3 | 3.4.3 | 3.5.16 | 6.2.x | 21 |
| Upgrade to generation 4 | 4.0.4 | 4.0.10 | 7.0.x | 21 or 25 |

Illustrative patch versions should be re-checked against the compatibility matrix and release notes when applying. Do not mix Spring Shell 4 with Boot 3.x or Spring Shell 3.4 with Boot 4.x simply because the build happens to resolve dependencies.

## Managing Versions with Maven

### Using `spring-boot-starter-parent`

With Spring Boot 3.5.x and Spring Shell 3.4.x, a minimal POM can declare:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
    <relativePath/>
</parent>

<properties>
    <java.version>21</java.version>
    <spring-shell.version>3.4.3</spring-shell.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.shell</groupId>
            <artifactId>spring-shell-dependencies</artifactId>
            <version>${spring-shell.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The Spring Boot parent provides dependency management from `spring-boot-dependencies`, default Java compiler settings, and appropriate Maven configurations. The Spring Shell version is declared separately because it is not a module automatically managed by the Spring Boot BOM.

When moving to Spring Boot 4.0.x and Spring Shell 4.0.x, update the two target versions and keep Java at a version supported by both build and runtime environments:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.0.10</version>
    <relativePath/>
</parent>

<properties>
    <java.version>21</java.version>
    <spring-shell.version>4.0.4</spring-shell.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.shell</groupId>
            <artifactId>spring-shell-dependencies</artifactId>
            <version>${spring-shell.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Spring Framework dependencies still do not need separate versions. Check starter and module names against the Spring Shell 4 migration guide if the project previously declared `spring-shell-standard`, `spring-shell-autoconfigure`, or JLine directly.

### Using BOM Without Inheriting the Boot Parent

If the project already has its own parent POM, you can import the Spring Boot BOM in `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.5.16</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Spring Boot and Spring Framework dependencies are then managed by the BOM. If you need to declare a Spring Shell version, use a dedicated property or declare the version directly on the Shell dependency.

In multi-module Maven projects, place the BOM in the parent/root POM so submodules receive consistent dependency management. Do not declare different versions of `spring-core` or `spring-context` across submodules.

## Managing Versions with Gradle

Gradle can use the `io.spring.dependency-management` plugin or native BOM support. Example using native BOM support:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.5.16')
    implementation platform('org.springframework.shell:spring-shell-dependencies:3.4.3')
    implementation 'org.springframework.shell:spring-shell-starter'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

When moving to generation 4, update the Boot plugin, BOM, and Spring Shell in sync:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.0.10'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.0.10')
    implementation platform('org.springframework.shell:spring-shell-dependencies:4.0.4')
    implementation 'org.springframework.shell:spring-shell-starter'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Do not declare a different `spring-context` version to "fix" a resolution error. Inspect dependency insight to identify which module is pulling in the conflicting version.

If using the `io.spring.dependency-management` plugin, the Spring Boot plugin can automatically import the corresponding BOM. In that case, you do not need to import the same BOM a second time. Pick one management approach and keep configuration consistent across modules.

## Synchronize Java Across Compile, Test, and Runtime

Changing `JAVA_HOME` on a developer machine alone is not enough. A project might compile with a new JDK yet emit bytecode for an older Java version; tests might run on a different JDK; a Docker image might contain an older JRE. Clearly specify:

- The JDK used by the IDE and Maven/Gradle wrapper.
- The Java toolchain used by compiler and test tasks.
- `--release` or `java.version`, which determines target APIs and bytecode.
- The JRE/JDK on the server or deployment base image.
- The Java version of CI agents and native image packaging environments if used.

With Maven using the Spring Boot parent, set:

```xml
<properties>
    <java.version>21</java.version>
</properties>
```

With Gradle, use a toolchain:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
```

The toolchain ensures the build selects the right JDK. `options.release` restricts APIs and bytecode to the chosen release. At deployment, the runtime must support the class files and APIs used by the application. For example, a build targeting Java 21 cannot run on Java 17.

Use Maven Wrapper or Gradle Wrapper and commit the wrapper configuration. That way CI and developer machines use the same build tool version rather than relying on globally installed Maven/Gradle.

## Choose Maven and Gradle Compatible with Target Boot

The system requirements of Boot lines also constrain build tools:

| Spring Boot | Maven | Gradle |
| --- | --- | --- |
| 3.4.x / 3.5.x | 3.6.3 or later | 7.x (7.6.4 or later) or 8.x (8.4 or later) |
| 4.0.x | 3.6.3 or later | 8.x (8.14 or later) or 9.x |

If upgrading to Boot 4.0, update the Gradle Wrapper before running CI builds. A developer machine with a newer Gradle can succeed while CI using an older wrapper fails at plugin configuration before compiling Java.

Do not only update `distributionUrl`; verify that Gradle plugins, Maven plugins, annotation processors, test plugins, code formatters, static analysis tools, and packaging plugins support the target Java/Boot versions.

## Upgrade Generation by Generation

### When Currently Using Spring Shell 3.4.x and Boot 3.4.x

A low-risk path is to upgrade patches within generation 3 first:

1. Upgrade Boot 3.4.x to the latest maintenance release suitable for your system.
2. Upgrade Shell to the corresponding 3.4.x maintenance release.
3. Let the BOM select Spring Framework 6.2.x.
4. Keep Java within Boot 3.4's supported range; 3.4.13 docs support up to Java 24.
5. Update tests, plugins, and drivers, then run the full smoke test suite.

If the goal is preparing for Boot 4, move through Boot 3.5.x first. Spring Boot recommends upgrading applications to the latest 3.5.x, resolving deprecated APIs, and checking external dependencies before moving to 4.0. Spring Shell likewise recommends upgrading to the latest 3.4.x before moving to Shell 4.

### When Currently Using Spring Boot 3.5.x

Boot 3.5.x and Spring Shell 3.4.x are a published compatible pair. The Boot BOM manages Spring Framework 6.2.x. The Boot 3.5 line supports Java 17–25 per current system requirements.

This is a good stopping point if the application cannot yet move to a major version due to third-party libraries, Spring Cloud, deployment environments, or code still relying on older APIs.

### When Moving to Spring Boot 4.0.x

Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4 or later when integrating with Boot. In the current compatibility matrix, the listed pair is Spring Shell 4.0.x with Spring Boot 4.0.x.

Before upgrading:

- Upgrade the application to the latest Boot 3.5.x and latest Shell 3.4.x.
- Remove or replace APIs deprecated in Boot 3.x.
- Check libraries outside the BOM such as Spring Cloud, SDKs, database drivers, and plugins.
- Verify that the JDK, Maven/Gradle, and runtime image meet Boot 4 requirements.
- Read both the Boot 4 and Spring Shell 4 migration guides, as these are two independent major changes.

Then update the Boot BOM/plugin to 4.0.x, Shell to 4.0.x, and let the BOM select Spring Framework 7.0.x.

## Changes to Review When Upgrading Spring Shell 3 to 4

Upgrading dependencies is not just changing version numbers in the POM. Spring Shell 4 introduces major changes:

| Area | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| Programming model | `@ShellComponent`, `@ShellMethod`, `@ShellOption` | `@Command`, `@Option`, `@Argument` |
| Command scanning in Spring Boot | Typically uses `@EnableCommand`/`@CommandScan` | Automatic command scanning in Boot; `@CommandScan` removed |
| `spring-shell-core` | Depends on Spring Boot and JLine depending on module config | No longer depends on Boot/JLine |
| Auto-configuration module | `spring-shell-autoconfigure` | Renamed to `spring-shell-core-autoconfigure` |
| JLine | Included in starter/some default dependencies | Add `spring-shell-jline` when JLine is needed |
| Standard command modules | Has `spring-shell-standard` and `spring-shell-standard-commands` | Consolidated into core |
| API packages | `org.springframework.shell` and `org.springframework.shell.standard` | Many APIs moved under `org.springframework.shell.core` |
| Test infrastructure | 3.x test APIs | Redesigned test utilities |

Example of a legacy command:

```java
@ShellComponent
public class GreetingCommands {

    @ShellMethod(key = "hello")
    public String hello(@ShellOption("--name") String name) {
        return "Hello " + name;
    }
}
```

In Spring Shell 4, migrate to the new command model per the migration guide:

```java
import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Component
public class GreetingCommands {

    @Command(name = "hello", description = "Greet a user")
    public String hello(@Option(longName = "name") String name) {
        return "Hello " + name;
    }
}
```

These are source code changes to address alongside dependencies. Review imports, command registration, availability, exception mapping, completion providers, runners, test clients, and TUI modules. If the application needs JLine history, line editing, or terminal UI, check the `spring-shell-jline` dependency rather than assuming core brings JLine in.

## Check the Dependency Tree After Upgrading

After updating the build, verify the actual resolved versions.

With Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework,org.springframework.boot,org.springframework.shell
```

To inspect the effective POM and dependency management:

```bash
./mvnw help:effective-pom
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-context --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-shell --configuration runtimeClasspath
```

Verify the following points:

- Only one Spring Framework line is present, matching the target Boot version.
- `spring-core`, `spring-context`, `spring-beans`, and `spring-aop` modules belong to the same Framework line.
- `spring-boot` and starter modules belong to the same Boot line.
- Spring Shell belongs to the compatible line in the matrix.
- No older dependency pulls in an older or out-of-BOM Framework or Boot version.
- No test library or build plugin requires a higher Java version than the chosen runtime.

If the dependency tree shows a module resolved to a version different from the BOM, locate the parent dependency pulling it in. Use intentional `dependencyManagement`/constraints or upgrade the parent library; do not add another version override without knowing the root cause.

## Check Spring Cloud and Libraries Outside the BOM

The Spring Boot BOM manages many libraries, but not every Spring project is managed by the same BOM. Spring Cloud has its own release train; third-party SDKs, database drivers, native image plugins, and observability tools also follow their own release schedules.

When upgrading Boot:

- Check the Spring Cloud compatibility matrix against the target Boot line.
- Select the matching Spring Cloud BOM if the application uses Spring Cloud.
- Check release notes for Spring Data, Spring Security, Spring Integration, Spring Batch, and other used modules for major changes.
- Check libraries manually pinned in `dependencyManagement`, Gradle constraints, or version catalogs.
- Verify that compile/test/packaging plugins and image builders support the new JDK.

Do not assume a library is compatible just because it resolves successfully. The resolver checks artifact existence and version constraints, not binary compatibility or runtime behavior.

## Testing After Upgrading

Upgrades should be verified across multiple layers:

| Test layer | What to verify |
| --- | --- |
| Compile | Source/APIs compatible with target Java and Framework |
| Unit tests | Services, parsers, converters, and validation work |
| Spring context tests | Auto-configuration, bean wiring, and command registration are correct |
| Shell tests | `help`, options, availability, exception resolvers, and outputs are correct |
| Interactive tests | REPL, prompt, completion, history, and TUI if present |
| Non-interactive tests | Exit codes, stdout/stderr, and script/batch runners are correct |
| Integration tests | Database, HTTP clients, security, and transactions work |
| Packaging tests | Executable JAR or container runs on the target runtime JDK |

A basic verification command:

```bash
./mvnw clean verify
```

Or:

```bash
./gradlew clean check bootJar
```

After tests pass, run the packaged artifact:

```bash
java -jar target/application.jar version
java -jar target/application.jar help
```

Adjust the JAR filename and commands to match your application. If the application supports an interactive shell, run an additional real terminal session or test harness to verify prompt and input; a successful non-interactive command does not prove the REPL works.

## Detecting and Resolving Compatibility Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Runtime Java is lower than compiled bytecode | Align runtime JDK with toolchain/release |
| `NoSuchMethodError` in Spring | Framework modules have mixed versions or dependency overrides | Check BOM and dependency tree |
| `ClassNotFoundException` for Spring Shell API | Module/package changed or needed module is no longer transitive | Read migration guide and add proper starter/module |
| Commands not found after Shell 4 upgrade | Still using legacy annotations or old command scanning | Migrate to `@Command` and 4.x registration rules |
| Missing JLine history/terminal editing | Core 4 does not pull JLine by default | Add starter or `spring-shell-jline` |
| Maven/Gradle fails to configure plugins | Wrapper or plugin does not meet target Boot requirements | Upgrade wrapper and corresponding plugins |
| Tests fail after Boot 4 upgrade | Test framework or APIs changed | Update test dependencies and migrate test code |
| Spring Cloud incompatible | Release train does not match Boot | Choose Cloud BOM per compatibility matrix |
| Build passes but production fails | Runtime JDK, env config, or dependencies differ from CI | Run smoke tests on released image/JAR |

When encountering `NoSuchMethodError` or `ClassNotFoundException`, note the failing class and method, inspect the dependency tree to find which JAR actually provides that class, and determine which dependency pulled the wrong version. Do not try to fix it by randomly adding another JAR to the classpath.

## Deployment and Rollback Strategy

For a major upgrade, create a dedicated migration branch and keep upgrade commits reversible. Before releasing:

1. Record the current version tuple and baseline build/test results.
2. Update JDK and build tools in CI, then verify the old build still runs on the target JDK if possible.
3. Upgrade Boot patch/minor within the current line and address deprecated APIs.
4. Upgrade Spring Shell within the compatible line.
5. Run tests and deploy to staging to verify behavior.
6. When ready, upgrade Boot/Shell major versions along with required Framework and source changes.
7. Run smoke tests on the new artifact and archive the dependency tree as release evidence.
8. Keep pre-upgrade artifacts, configurations, and images for rollback.

If database schemas or data formats changed, a binary rollback alone may not suffice. Design data migrations to be backward-compatible or prepare a dedicated recovery plan before deployment.

## Synchronized Upgrade Checklist

- [ ] Accurately identify current Spring Shell, Spring Boot, Spring Framework, Java, and build tool versions.
- [ ] Select a version tuple per the Spring Shell/Boot compatibility matrix.
- [ ] Let the Spring Boot BOM manage Spring Framework and Spring dependencies.
- [ ] Declare the Spring Shell version from the supported line.
- [ ] Configure Java toolchain, compiler release, and runtime within the same supported range.
- [ ] Upgrade Maven/Gradle Wrapper to meet target Boot requirements.
- [ ] Check Spring Cloud and dependencies outside the BOM.
- [ ] Address deprecated APIs before moving to Boot major.
- [ ] Review breaking changes across Spring Shell, Framework, and Boot.
- [ ] Run dependency tree/insight to detect version conflicts.
- [ ] Run clean verify/check and interactive/non-interactive tests.
- [ ] Run smoke tests on the packaged JAR or container.
- [ ] Archive old artifacts, dependency reports, and rollback plan.

Upgrading Spring Framework, Spring Boot, and Java in sync starts by choosing a compatible version tuple. The Boot BOM manages the Framework; Spring Shell is chosen per the compatibility matrix; Java and build tools must satisfy Boot's system requirements. When moving from Spring Shell 3.4/Boot 3.5 to Shell 4/Boot 4, upgrade generation by generation, handle breaking changes, and verify the dependency tree and final artifact before release.

## References

- [Spring Shell – Spring Boot compatibility matrix](https://github.com/spring-projects/spring-shell/wiki/Spring-Boot-compatibility)
- [Spring Shell v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell releases](https://github.com/spring-projects/spring-shell/releases)
- [Spring Shell starters and build dependencies](https://docs.spring.io/spring-shell/reference/building.html)
- [Spring Boot 3.4 system requirements](https://docs.spring.io/spring-boot/3.4/system-requirements.html)
- [Spring Boot 3.5 system requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 4.0 system requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html)
- [Spring Boot 4.2 system requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot dependency management and build systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
- [Spring Boot Maven plugin and parent](https://docs.spring.io/spring-boot/maven-plugin/using.html)
- [Spring Boot Gradle dependency management](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html)
- [Spring Boot 4.0 migration guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)
- [Spring Boot 4.0 release notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Release-Notes)
- [Spring Framework reference documentation](https://docs.spring.io/spring-framework/reference/)
