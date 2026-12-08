# Distinguishing Build-Time Configuration from Runtime Application Configuration in Maven

## 1. Two Different Stages in a Java Application

When using Maven to build a Java application, we encounter two groups of settings that are easily confused: **build-time configuration** and **runtime configuration**.

- **Build time:** Maven reads `pom.xml`, parent POMs, profiles, `settings.xml`, CLI parameters, and the build environment; it then runs plugins to compile, test, process resources, package JAR/WAR files, and produce artifacts.
- **Runtime:** A JVM process executes the built Java code. The application can read JVM system properties, environment variables, command-line arguments, files external to the JAR, configuration services, or secret managers.

These two activities are related but not identical: **`mvn -Pprod package` does not automatically make any Java program run in `prod` runtime mode**, and **`java -Dapp.mode=qa ...` does not invoke Maven or recompile the JAR**.

This lesson belongs to the Maven Profiles module. We will use Maven 3.x, JDK 17+, and a plain Java application to distinguish the two stages with verifiable commands and outputs. After completing it, you will be able to tell whether a value lives **inside the artifact** or comes from the **runtime environment**, know when to rebuild vs. restart, and avoid embedding secrets into JARs.

## 2. Comparison Table: Build Configuration vs. Runtime Configuration

| Criterion | Build Configuration | Runtime Configuration |
| --- | --- | --- |
| Who consumes it? | Maven Core, Maven plugins, compiler, test plugins, CI. | JVM, Java code, and application frameworks. |
| Common sources | `pom.xml`, `<profiles>`, `mvn -P...`, Maven user properties `-D...`, `settings.xml`, build environment. | JVM `java -D...`, environment variables, arguments, external config files outside JAR, config/secret services. |
| Typical effects | Java release, dependencies, plugin executions, filtered resource files, packaged classes/outputs. | Service URLs, timeouts, log levels, ports, feature flags, business environments, credentials. |
| When changed | May require regenerating the artifact if build output changes. | Often allows reusing the same artifact on the next launch with new settings. |
| How to verify | Maven logs, active profiles, effective POM, `target/classes`, JAR. | JVM launch command, startup validation, safe logs, process environment/config sources. |
| Notable risks | Different artifacts under the same version, hard-coded environment config, secrets baked into JARs. | Missing values, wrong precedence order, file/secret permission errors, stale running processes. |

The same property name can exist in both places with no automatic link. For example, `app.mode` in a Maven POM and `app.mode` in `System.getProperty("app.mode")` are two separate data sources, even though they share the exact same character string.

### Mechanism Diagram

~~~text
pom.xml + Maven profile + source/resource
                    │
                    ▼
           mvn -Pdev package
                    │
       compile / filter / package
                    │
                    ▼
   build-runtime-demo-1.0-SNAPSHOT.jar
                    │
           ┌────────┴─────────┐
           ▼                  ▼
java -Dapp.mode=local   java -Dapp.mode=cloud
           │                  │
           ▼                  ▼
  runtime mode=local   runtime mode=cloud
       same JAR            same JAR
~~~

To understand the output, ask: was the value **written as bytes into the build artifact**, or does the application **read it when the JVM starts**?

## 3. A Maven Profile Is a Build Mechanism, Not a Runtime Profile

In `pom.xml`, a Maven profile can define properties or adjust how Maven resolves dependencies, plugins, and resources. Example **XML snippet placed under `<project>`**:

~~~xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <build.channel>dev</build.channel>
        </properties>
    </profile>
    <profile>
        <id>prod</id>
        <properties>
            <build.channel>prod</build.channel>
        </properties>
    </profile>
</profiles>
~~~

When selecting:

~~~bash
mvn -Pdev clean package
mvn -Pprod clean package
~~~

Maven builds the effective model matching the activated profile. **However, defining a property does not guarantee the artifact changes:** a plugin, filtering step, or build configuration must actually consume `build.channel`.

Things Maven **does not do automatically** just because you invoked `-Pprod`:

1. Automatically switch a Java application into production mode.
2. Automatically pass `-Dapp.mode=prod` or `-Dspring.profiles.active=prod` to a JVM launched later.
3. Automatically create or read runtime application config files.
4. Automatically grant access to production databases, repositories, or services.
5. Automatically guarantee JAR contents from the `prod` profile match the JAR from `dev`.

### POM Profiles and Settings Profiles Differ

| Profile Location | Typical Purpose | Configuration Scope |
| --- | --- | --- |
| `pom.xml` / parent POM | Shared project build adjustments: properties, plugins/dependencies, and allowed POM profile configs. | Per project, travels with source code. |
| `settings.xml` | Supplying properties/repositories/pluginRepositories for the user/CI Maven environment. | Per user, machine, or CI; does not replace full `build/plugins` in POM. |

`settings.xml` also has `activeProfiles` to select profiles to apply, or they can be selected via `-P`. Settings profiles have a narrower configuration scope than POM profiles. Both are **Maven build** mechanisms; do not equate them with Spring profiles or Java runtime environments.

## 4. Hands-On: One Value Embedded in the JAR and One Read from the JVM

We create a `build-runtime-demo` project with two independent values:

- **`build.channel`** determined by a Maven profile and written via **resource filtering** into `build-info.properties` inside the JAR.
- **`app.mode`** provided at runtime via a JVM system property or the `APP_MODE` environment variable. If both are absent, the program chooses `local`.

Directory tree:

~~~text
build-runtime-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/
        │       └── example/
        │           └── App.java
        └── resources/
            └── build-info.properties
~~~

Create the directories using your IDE or terminal. Bash example:

~~~bash
mkdir -p build-runtime-demo/src/main/java/com/example
mkdir -p build-runtime-demo/src/main/resources
cd build-runtime-demo
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path "build-runtime-demo\src\main\java\com\example" | Out-Null
New-Item -ItemType Directory -Force -Path "build-runtime-demo\src\main\resources" | Out-Null
Set-Location build-runtime-demo
~~~

Save the contents of the three files below as UTF-8. Directory-creation commands do not create file contents automatically.

### 4.1. Complete POM for Java 17

Create `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>build-runtime-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <build.channel>dev</build.channel>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <includes>
                    <include>**/*.properties</include>
                </includes>
                <filtering>true</filtering>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>dev</id>
            <properties>
                <build.channel>dev</build.channel>
            </properties>
        </profile>
        <profile>
            <id>prod</id>
            <properties>
                <build.channel>prod</build.channel>
            </properties>
        </profile>
    </profiles>
</project>
~~~

Notable details in this POM:

- `maven.compiler.release=17` fixes the Java target, avoiding reliance on default compiler plugin behavior.
- `build.channel=dev` supplies a **fallback value in the base model**. Profile `prod` replaces it when active.
- Resource filtering is enabled **only for `.properties` files**. With a customized `<resources>` block, other resource types must be explicitly included if they need to be copied into the artifact.
- Plugins specify concrete versions for easy reproducibility, without implying they are the latest versions.
- `mvn -Pprod` alters the input data for the Maven Resources Plugin; the profile itself does not edit Java files directly.

### 4.2. Resource File Filtered at Build Time

Create `src/main/resources/build-info.properties`:

~~~properties
build.channel=@build.channel@
~~~

`@build.channel@` is a placeholder the Maven Resources Plugin can replace with the `build.channel` property. After building with the `dev` profile, `target/classes/build-info.properties` is expected to contain:

~~~properties
build.channel=dev
~~~

After building with the `prod` profile:

~~~properties
build.channel=prod
~~~

**The source file remains** `build.channel=@build.channel@`. Maven replaces the placeholder **in the output copy**, and that copy is packaged into the JAR.

### 4.3. Java 17 Reading Both Data Sources

Create `src/main/java/com/example/App.java`:

~~~java
package com.example;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        Properties info = new Properties();

        try (InputStream input =
                     App.class.getResourceAsStream("/build-info.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing build-info.properties on classpath");
            }
            info.load(new InputStreamReader(input, StandardCharsets.UTF_8));
        }

        String mode = System.getProperty("app.mode");
        if (mode == null || mode.isBlank()) {
            mode = System.getenv("APP_MODE");
        }
        if (mode == null || mode.isBlank()) {
            mode = "local";
        }

        System.out.println("Build channel: "
                + info.getProperty("build.channel"));
        System.out.println("Runtime mode: " + mode);
    }
}
~~~

The program is valid Java 17 and needs no dependencies outside the JDK.

- `getResourceAsStream("/build-info.properties")` reads the classpath resource whether running from `target/classes` or a JAR. If missing, it throws a clear error.
- `InputStreamReader(..., UTF_8)` reads the resource with an explicit charset. This avoids mistaking `Properties.load(InputStream)` for an API that auto-detects arbitrary UTF-8 files.
- `System.getProperty("app.mode")` reads the JVM system property at runtime.
- `System.getenv("APP_MODE")` reads the environment variable supplied to the Java process.
- `isBlank()` skips empty or whitespace-only values.
- **The precedence order is defined by our application code:** JVM property > environment variable > `local`. This is **not** a universal default across all Java libraries or Spring.

There are no calls to `mvn`, `settings.xml`, or `-P` in `App`. Build info comes from the packaged resource, while runtime mode comes from the current JVM/process.

## 5. Experiment A: Build `dev`, Change Runtime Mode Without Rebuilding

In the project directory, check tools and build:

~~~bash
mvn --version
java -version
mvn -Pdev clean package
~~~

Once Maven finishes, `target/` typically contains:

~~~text
target/
├── classes/
│   ├── com/example/App.class
│   └── build-info.properties
└── build-runtime-demo-1.0-SNAPSHOT.jar
~~~

This is an abbreviated tree. Inspect `target/classes/build-info.properties` to verify `build.channel=dev`.

Run first with an explicit system property:

~~~bash
java -Dapp.mode=local -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact stdout:**

~~~text
Build channel: dev
Runtime mode: local
~~~

Because the JVM property was passed explicitly, the result does not depend on whether `APP_MODE` exists in your shell. The POM does not declare a `Main-Class` manifest entry, so the command uses `-cp` instead of assuming `java -jar` works.

Now **keep the exact same JAR** and change the JVM property:

~~~bash
java -Dapp.mode=staging -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact stdout:**

~~~text
Build channel: dev
Runtime mode: staging
~~~

`Build channel` does not change because it was written into the JAR at build time. `Runtime mode` changes because a new Java process received `staging`.

### Using an Environment Variable

On Bash (Linux/macOS), without passing `java -Dapp.mode`:

~~~bash
APP_MODE=cloud java -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Stdout:**

~~~text
Build channel: dev
Runtime mode: cloud
~~~

On Windows PowerShell:

~~~powershell
$env:APP_MODE = "cloud"
java -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
Remove-Item Env:APP_MODE
~~~

If `APP_MODE` already had a value before testing, save and restore it instead of deleting it. Note the example's behavior: when passing **both** `java -Dapp.mode=local` and `APP_MODE=cloud`, runtime mode becomes `local` because the Java code checks the system property first.

### Exact Placement of `-D` with the Java Launcher

Valid syntax:

~~~bash
java -Dapp.mode=qa -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
~~~

If written as:

~~~bash
java -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App -Dapp.mode=qa
~~~

`-Dapp.mode=qa` after the main class name becomes **an argument in `String[] args`**; it **does not set a JVM system property**. `App` does not inspect `args`, so the mode comes from another source or the default.

## 6. Experiment B: Build `prod`, Keep Runtime `local`

Run Maven again with a different profile:

~~~bash
mvn -Pprod clean package
~~~

Now `target/classes/build-info.properties` contains:

~~~properties
build.channel=prod
~~~

Run:

~~~bash
java -Dapp.mode=local -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact stdout:**

~~~text
Build channel: prod
Runtime mode: local
~~~

The build profile changed the data embedded in the JAR, while runtime mode remains `local`. If you next run:

~~~bash
java -Dapp.mode=production -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Stdout:**

~~~text
Build channel: prod
Runtime mode: production
~~~

Both builds can produce a file at the **same path** `target/build-runtime-demo-1.0-SNAPSHOT.jar` with different bytes. The later build replaces the earlier artifact in the workspace. When publishing real artifacts, never let the **same release coordinates** point to different environment-dependent contents: standardize the build process, store provenance/checksums, and manage versions consistently.

## 7. `mvn -D...` and `java -D...` Are Not the Same Property

Both tools accept arguments prefixed with `-D`, but their purposes differ:

| Command | Who Processes `-D`? | Result |
| --- | --- | --- |
| `mvn -Dbuild.channel=test clean package` | Maven CLI/user property during the build. | Can be used by Maven plugins/resource filtering when building the artifact. |
| `mvn -Pprod clean package` | Maven selects profile and constructs the model. | Profile can alter build properties and plugin executions. |
| `java -Dapp.mode=qa -cp ... com.example.App` | Java launcher/JVM. | `System.getProperty("app.mode")` in Java reads `qa`. |
| `APP_MODE=qa java -cp ... com.example.App` | Shell supplies environment variable to the Java process. | `System.getenv("APP_MODE")` reads `qa`. |

Example of a mistaken expectation:

~~~bash
mvn -Dapp.mode=qa package
java -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
~~~

There is no mechanism in the sample program converting a Maven `app.mode` property into a JVM system property. The `mvn` command running earlier and the Java process launched afterward are **two separate invocations**.

Plugins like Surefire or Exec can be configured to forward properties when running tests/programs via Maven, or filtering can bake properties into artifacts. However, that is an **explicitly designed and configured bridge**, not an automatic rule across all Maven and Java commands.

A Maven property baked in via resource filtering also **cannot be changed automatically** by passing `java -Dbuild.channel=prod`, unless Java code explicitly checks a system property of the same name to override the resource.

## 8. Maven Profile `prod` and Spring Profile `prod` Are Different

In Spring Boot applications, there is a separate application configuration mechanism, usually involving `spring.profiles.active`, `SPRING_PROFILES_ACTIVE`, and Spring Environment property sources. It primarily serves Spring's **runtime configuration**.

Compare their meanings:

~~~bash
mvn -Pprod clean package
~~~

This command activates the **Maven POM profile** `prod` if the project defines it. Meanwhile:

~~~bash
java -Dspring.profiles.active=prod -jar spring-app.jar
~~~

is an illustrative command launching a **properly packaged Spring Boot executable JAR** and supplying a JVM system property to Spring. `spring-app.jar` here is just an example filename, not an artifact of the `build-runtime-demo` project.

**No mandatory mapping exists:** Maven `-Pprod` does not automatically become Spring `spring.profiles.active=prod`. A team can design a bridge connecting the two, but plugins, resources, precedence, and tests must be explicitly specified. Sharing the name `dev`/`prod` carries no technical effect without an explicit bridge.

Similarly, other frameworks have their own profile/environment conventions. Always consult the exact framework and version docs rather than assuming Maven's mechanism carries over to runtime.

## 9. Which Configurations Should Be Decided at Build Time vs. Runtime?

A useful rule of thumb is: **settings that define the artifact's structure belong at build time; settings that depend on the deployment target should default to runtime**.

| Parameter | Usually Suitable Stage | Reason |
| --- | --- | --- |
| Java target release, compiler flags | Build | Determines bytecode/compatibility. |
| Dependency versions, plugin versions | Build | Affects contents and reproducibility. |
| Tests/reports/annotation processing | Build | Runs inside the artifact-producing pipeline. |
| Commit SHA, build version | Build | Artifact traceability metadata. |
| Maven dependency repository/proxy | Build | Serves dependency/plugin downloads. |
| Database URL or downstream API URL | Runtime | Varies across dev/staging/prod. |
| Timeouts, pool size, log level | Runtime if supported by app | Can be tuned per environment. |
| Deployment feature flags | Runtime if designed safely | Avoids building a different JAR per environment. |
| Passwords, API tokens, private keys | Runtime via secret management | Never embed in artifacts or build logs. |

**Common recommendation:** build once, promote **the exact same artifact** through staging and production, supplying environment-specific runtime configuration at deployment. This reduces the risk of "tested one JAR, deployed a different JAR". If a system genuinely needs separate artifacts by platform or build flavor, manage distinct versions, classifiers, or provenance clearly.

Do not confuse "runtime configuration" with "live updates inside a running process": many applications read configuration **once at startup**. Changing an environment variable in another shell will not necessarily update values inside an already-running JVM. A restart or a well-designed hot-reload mechanism may be required.

## 10. Resource Filtering and the Risk of Hard-Coding Environment Config

In the example, the Maven Resources Plugin performs:

~~~text
src/main/resources/build-info.properties
    build.channel=@build.channel@
                 │
                 │ mvn -Pprod process-resources
                 ▼
target/classes/build-info.properties
    build.channel=prod
                 │
                 │ mvn package
                 ▼
JAR entry: build-info.properties
~~~

This is a **build-time transformation**. A JVM on another machine does not go back to the POM or source resource to recompute the property.

Common mistakes:

- Forgetting `<filtering>true</filtering>`, leaving placeholders intact inside the JAR.
- Profile not active or property misspelled, leaving the placeholder unsubstituted.
- Forgetting to rebuild after changing a property.
- File not matched by `<includes>` or excluded.
- Enabling filtering on binary files, corrupting images, archives, fonts, or PDFs.
- Mismatched charsets between the source file, Maven Resources Plugin, and Java reader.
- Embedding staging-only values into a JAR and later promoting that same JAR to production.

**Secrets are an especially serious case.** Never write:

~~~properties
database.password=@database.password@
~~~

if Maven could substitute the real password. A JAR can be unpacked, copied, cached, and archived in artifact repositories; secrets can persist there long after the build. Use a secret manager, runtime environment, secure file permissions, or an approved secret-injection mechanism.

Never put tokens in `pom.xml`, Git-committed `settings.xml`, stdout, public reports, or `mvn -X` logs.

## 11. External Config Files Outside the JAR: Real Runtime Config

Many systems supply YAML/JSON/properties on the deployment host instead of baking everything into the JAR. Plain Java does not automatically read an `application.properties` file sitting next to the JAR; you or a framework must implement/configure the loading logic.

Example **illustrative code snippet, not a standalone program**, placed inside a method handling `IOException`:

~~~java
String path = System.getProperty("app.config");
if (path != null && !path.isBlank()) {
    java.nio.file.Path configFile = java.nio.file.Path.of(path);
    String text = java.nio.file.Files.readString(
            configFile, java.nio.charset.StandardCharsets.UTF_8);
    // Parse text according to the format supported by the application.
}
~~~

Once the application actually integrates corresponding logic, operators can run a command such as:

~~~bash
java -Dapp.config=/etc/example/app.properties -cp app.jar com.example.App
~~~

The path and JAR in this command are illustrative. **The complete `App` class in Section 4 has no `app.config` loading feature**, so passing `-Dapp.config` to the initial demo has no effect. You would need parser code, missing-file handling, data validation, and access controls to support that feature.

A runtime configuration policy might choose an order such as: **JVM property > environment variable > external config file > safe default**. However, this order is **not identical by default** across all frameworks; document it in project docs and verify with tests.

### Is Configuration Read at Startup or Updated Continuously?

The sample program reads `System.getenv` and `System.getProperty` in `main` when the process starts. To change configuration of a running Java process, editing a file or environment variable in another terminal does not automatically update the JVM. The application must explicitly support reloading, polling, file watching, or a dynamic configuration service. "No rebuild required" **does not mean** "no restart required".

## 12. CI/CD: One Artifact and Multiple Environments

A widely preferred deployment model:

~~~text
Git commit
    │
    ▼
CI: mvn clean verify
    │ verifies compiler/dependencies/tests
    ▼
Artifact JAR + provenance metadata/checksum
    │
    ├─ deploy staging: APP_MODE=staging + staging endpoints/secrets
    │
    └─ deploy production: APP_MODE=production + prod endpoints/secrets
~~~

In this diagram, **the exact same tested artifact** is promoted across environments. A Maven profile like `ci` can tailor tests/reports for the pipeline, yet does not become a runtime profile without an explicit bridge.

To prevent drift:

1. Record the commit, JDK, Maven, dependency, and plugin versions for the build.
2. Record active Maven profiles used in CI; avoid switching profiles between testing and release creation unless designed intentionally.
3. Verify artifacts, checksums, and provenance metadata.
4. Keep environment-specific endpoints, ports, log levels, and secrets at runtime where appropriate.
5. Test startup validation: missing mandatory config should fail clearly without leaking sensitive values.
6. Write tests for runtime config loading and precedence order.
7. Plan safe restart/reload procedures when updating runtime settings.

If the same release version can produce two different JARs simply because CI ran `-Pdev` then `-Pprod`, immutability and release traceability break down. Establish a consistent artifact workflow before deploying.

## 13. Tools to Inspect Configuration at Both Stages

### 13.1. Inspecting Maven Profiles, Properties, and Effective POM

~~~bash
mvn -Pprod help:active-profiles
mvn -Pprod help:evaluate -Dexpression=build.channel -q -DforceStdout
mvn -Pprod help:effective-pom -Doutput=effective-pom.xml
~~~

The middle `help:evaluate` command on the sample POM is expected to output:

~~~text
prod
~~~

`help:active-profiles` lists profiles actually active. `help:effective-pom` displays the model merged from POM, parent, and profiles. These are separate commands; outputs may differ in Maven logging. The Maven Help Plugin may need to be downloaded on first run if not cached.

If Maven uses a corporate `settings.xml`, repository mirrors, active profiles, or properties from settings can also affect results. Inspect environment-specific settings without posting credentials or sensitive logs publicly.

### 13.2. Inspecting the Actual Artifact

~~~bash
mvn -Pdev clean package
jar tf target/build-runtime-demo-1.0-SNAPSHOT.jar
~~~

`jar tf` lists entries; it **does not show resource contents**. Inspect `target/classes/build-info.properties` to verify filtering. To inspect contents inside the JAR, extract carefully into a separate temporary directory rather than running `jar xf` where it might overwrite matching source files.

### 13.3. Inspecting the Runtime Process

After building the artifact with profile `prod`:

~~~bash
java -Dapp.mode=qa -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App
~~~

Exact output:

~~~text
Build channel: prod
Runtime mode: qa
~~~

If neither the JVM property nor `APP_MODE` is passed, the sample code falls back to `local`. That default is **defined by our code**, not by Maven, Java, or the operating system.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `mvn -Pprod package` yet `Runtime mode: local` | Maven profile does not set JVM runtime properties. | Pass `java -Dapp.mode=production` or `APP_MODE` per app design. |
| Set `APP_MODE=cloud` yet Java prints `local` | System property `-Dapp.mode=local` takes precedence, or a different process/JAR is running. | Check exact command, config sources, and running process. |
| `build.channel=@build.channel@` stays unsubstituted | Filtering disabled, missing property, inactive profile, or file excluded. | Check `<resources>`, `help:evaluate`, `target/classes`. |
| `-Pdev` and `-Pprod` produce identical outputs | Property not consumed by plugin or running a stale JAR. | Inspect filtered resource output and artifact path after clean build. |
| Maven reports unrecognized profile | ID in `-P` does not exist or is unreadable. | Check `pom.xml`, settings, `help:active-profiles`. |
| `java -D...` placed after main class name | Treated as an application argument, not a JVM option. | Place `-D` before the main class name. |
| `mvn -Dapp.mode=qa` does not alter JVM mode | Both commands run in two separate processes. | Build an explicit bridge if needed or pass runtime settings separately. |
| Source resource file still shows placeholder | Filtering writes the output copy, never modifying source files. | Inspect `target/classes` and JAR contents. |
| Secret leaked inside JAR | Build baked the secret into a resource. | Revoke/rotate the secret and update the pipeline to supply it at runtime. |
| JARs differ despite identical coordinates | Different build profiles, dependencies, or build environments. | Standardize release pipeline and verify provenance/checksums. |
| Runtime config file edited yet JVM ignores it | Program reads config once at startup without hot reload. | Restart or implement a verified refresh mechanism. |
| Java fails to find resource at runtime | Resource was not packaged or code used source filesystem path. | Check `jar tf` and load via classpath stream. |

When an error occurs, do not randomly tweak both the POM and JVM flags. Trace along the split:

~~~text
Wrong value
     │
     ├─ Embedded in the artifact?
     │    └─ Check Maven profile, filtering, plugins, target/classes, JAR.
     │
     └─ Read when the application runs?
          └─ Check JVM -D, env vars, external files, precedence, process.
~~~

This locates the right **configuration stage** and prevents fixing the wrong layer.

## 15. Self-Assessment Exercises

1. Create `build-runtime-demo` with the exact POM, `App.java`, and `build-info.properties` from the example.
2. Run `mvn -Pdev clean package` and verify `target/classes/build-info.properties` contains `build.channel=dev`.
3. Run `java -Dapp.mode=local -cp target/build-runtime-demo-1.0-SNAPSHOT.jar com.example.App`; check both lines of stdout.
4. Without rebuilding, switch to `-Dapp.mode=staging` when running Java. Explain why Build channel stays unchanged.
5. Run `mvn -Pprod clean package`, then run Java with `-Dapp.mode=local`. Explain why Build channel changed to prod while Runtime mode stayed local.
6. Set `APP_MODE=cloud` without passing JVM `-Dapp.mode`; demonstrate the precedence defined by the Java code.
7. Run `mvn -Pprod help:evaluate -Dexpression=build.channel -q -DforceStdout` and inspect the filtered resource.
8. Try `java -cp ... com.example.App -Dapp.mode=qa` and explain why placing it after the main class does not set a system property.
9. Classify these parameters into build-time vs. runtime and explain why: JDK target, dependency version, database host, API password, timeout, and build commit.

**Summary questions:** Does `mvn -Pprod` automatically select Spring's `prod` profile? Does `mvn -Dfoo=bar` automatically pass `-Dfoo=bar` to a JVM run later? When is a rebuild required? Why keep secrets out of the JAR? Does changing runtime config automatically update a running process?

### Key Takeaway

**Build time determines how an artifact is produced; runtime determines how that artifact behaves in its deployment environment.** Maven profiles and user properties serve the build process; system properties, environment variables, and external files affect the application only when the program or framework explicitly reads them.

For every parameter, document its **value source, precedence order, time of evaluation, sensitivity level, and rebuild/restart requirements**. Clarifying these details matters far more than giving both a Maven profile and a runtime mode the same name.

## Official Documentation

- Apache Maven — Introduction to Build Profiles: https://maven.apache.org/guides/introduction/introduction-to-profiles.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Maven Resources Plugin — Filtering: https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html
- Maven Help Plugin — Active Profiles: https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html
- Java SE 17 — System properties and environment: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html
