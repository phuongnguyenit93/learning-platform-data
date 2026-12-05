# Collecting the Package Tree, Configuration, and Versions for Reproduction

When a Spring Modulith issue appears only in a specific project, descriptions such as "module is not recognized," "verify reports wrong dependency," or "Named Interface is not working" are usually not enough to reproduce it. A maintainer or helper needs to know which packages exist, how module metadata is declared, which dependency versions are actually resolved, and in what environment the error occurs.

A good reproduction bundle consists of three main groups:

1. **Package tree and metadata:** shows module scope, API packages, internal packages, named interfaces, and where relevant classes live.
2. **Build/config:** shows Spring Boot, Spring Modulith, plugins, BOMs, module detection configuration, and settings affecting behavior.
3. **Versions and environment:** shows actual resolved versions along with the JDK, build tool, operating system, and command executed.

The goal is to provide enough evidence for someone else to re-run the exact same scenario while keeping the bundle small and avoiding leaking project secrets.

## 1. Start from a verifiable symptom

Before collecting files, rewrite the issue as a concrete observed outcome. For example:

- `ApplicationModules.of(ShopApplication.class)` does not detect the `inventory` module.
- `ApplicationModules.verify()` reports a dependency from `order` to an internal package of `inventory`.
- `@NamedInterface("events")` is not recognized in the `inventory::events` dependency.
- A listener or Spring bean is not created in the application context.
- The same commit passes on this machine yet fails in CI.

State both the expected behavior and the actual behavior. "It doesn't work" does not indicate which step failed; point out the API call, test, command, or action that produced the error.

A clear description looks like this:

> Expected `ApplicationModules.of(ShopApplication.class)` to recognize `inventory` and `order` as two modules. Actually, the `verifiesModuleStructure` test fails with a message about a dependency on `com.acme.shop.inventory.internal`. The error occurs on commit `abc1234` when running with JDK 21 and the project's Gradle Wrapper.

## 2. Collect the source code package tree

The package tree helps determine the root package, child modules, and locations of relevant classes. Collect only the source sets relevant to the error, typically `src/main/java`, `src/main/kotlin`, and `src/test/java`.

On Windows PowerShell, you can export the directory tree:

~~~powershell
tree /F src\main\java\com\acme\shop
tree /F src\test\java\com\acme\shop
~~~

If the project uses Kotlin or has multiple source sets, include the right directories as well:

~~~powershell
tree /F src\main\kotlin\com\acme\shop
~~~

On macOS or Linux:

~~~bash
find src/main/java/com/acme/shop -type f | sort
find src/test/java/com/acme/shop -type f | sort
~~~

If `tree` or `find` produces too long a list, restrict it to the root package relevant to the error. There is no need to include all of `build`, `target`, `.gradle`, `.git`, downloaded libraries, or IDE directories.

Beyond file paths, provide package declarations and metadata. You can locate key lines using `rg`:

~~~bash
rg -n "^(package |.*@ApplicationModule|.*@NamedInterface|.*@Modulithic)" src/main/java src/main/kotlin
~~~

Search commands may return many matches. Include in the report only files within the reproduction scope, especially:

- The application class with `@SpringBootApplication` or the class passed to `ApplicationModules.of(...)`.
- `package-info.java` of module base packages.
- `package-info.java` declaring `@NamedInterface`.
- Relevant API classes and implementation classes.
- Classes importing or injecting types from other modules.
- Publishers, event types, and listeners if the error involves application events.
- Architecture tests or context tests reproducing the error.

The `package` declaration in source code is the authoritative source for package names. Directory paths normally mirror packages, yet may differ in custom source sets or build configurations.

## 3. Collect module metadata and package boundaries

For each relevant module, record the following information:

| Field | Example | Why it is needed |
| --- | --- | --- |
| Base package | `com.acme.shop.inventory` | Identifies which package the module is detected from |
| Module identifier | `inventory` | Cross-checks dependencies and `allowedDependencies` |
| Display name | `Inventory` | Distinguishes display names from identifiers |
| Public API | `InventoryManagement` | Identifies the contract exposed by the module |
| Named interface | `inventory::events` | Identifies exposed additional APIs |
| Internal package | `inventory.internal` | Analyzes access to implementations |
| Allowed dependencies | `catalog::api` | Identifies the allowlist declared by the consuming module |

Example metadata at the base package:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory",
    allowedDependencies = "catalog::api"
)
package com.acme.shop.inventory;
~~~

Example metadata in a subpackage:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.inventory.events;
~~~

Include the relevant `package-info.java` files intact, including package-level Javadoc if it helps explain the design. Do not copy only the annotation name out of context, because the annotation's package location matters to the model.

If the application uses `@Modulithic`, provide the declaration on the application class, especially attributes such as `additionalPackages`, `sharedModules`, or `useFullyQualifiedModuleNames`. These attributes can affect module detection scope or naming in the model.

## 4. Collect relevant build configuration

Anyone reproducing the issue needs to know how the project manages dependencies and plugins. With Gradle, files commonly needed include:

- `settings.gradle` or `settings.gradle.kts` to see included modules/projects.
- `build.gradle` or `build.gradle.kts` of the application module.
- `gradle/libs.versions.toml` if a version catalog is used.
- `gradle/wrapper/gradle-wrapper.properties` to identify the Gradle Wrapper.
- `dependencyManagement`, platform/BOM, and Java toolchain configuration blocks if declared in other files.

With Maven, commonly needed files include:

- `pom.xml` of the application module.
- Parent POM or relevant `dependencyManagement` sections.
- Spring Boot and Spring Modulith BOM imports.
- Compiler/plugin configuration affecting Java version or tests.
- `mvnw` and `.mvn/wrapper/maven-wrapper.properties` if the project uses Maven Wrapper.

There is no need to send every configuration file in the repository. Pick the parts that affect dependencies, plugins, source sets, component scanning, or tests reproducing the issue.

Gradle example:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "3.x.y"
    id("io.spring.dependency-management") version "1.x.y"
}

dependencies {
    implementation(platform("org.springframework.modulith:spring-modulith-bom:1.x.y"))
    implementation("org.springframework.modulith:spring-modulith-starter-core")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
~~~

This is only a structural example. When reporting an issue, supply actual project values rather than substituting placeholder example versions.

Maven example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>1.x.y</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

If using a Spring Boot parent or BOM, include that declaration as well. Do not share only a single dependency if versions are managed by another parent or platform.

## 5. Identify the actual resolved versions

The version written in a build file is not always the final version used. BOMs, constraints, dependency substitutions, plugins, or transitive dependencies can determine the effective version.

### Gradle

First, record the Java and Gradle versions:

~~~bash
java -version
./gradlew --version
~~~

Then inspect specific dependencies:

~~~bash
./gradlew dependencyInsight --dependency spring-modulith-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-modulith-events-api --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-boot --configuration runtimeClasspath
~~~

If the error occurs only in tests, check test runtime as well:

~~~bash
./gradlew dependencyInsight --dependency spring-modulith-core --configuration testRuntimeClasspath
~~~

In a multi-project build, run the task against the right application subproject, such as `./gradlew :shop-app:dependencyInsight ...`. Take the project name directly from the project's `settings.gradle`.

### Maven

Record the Maven and JDK versions:

~~~bash
java -version
./mvnw -version
~~~

Inspect resolved Spring Modulith and Spring Boot dependencies:

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.modulith:*
./mvnw dependency:tree -Dincludes=org.springframework.boot:*
~~~

If you need to verify versions inherited or managed through a parent/BOM, inspect the corresponding section of the effective POM. There is no need to send the entire effective POM when only one dependency group is involved in the incident.

When reporting, clearly distinguish:

- Versions declared directly in build files.
- Versions managed by a BOM or version catalog.
- Actual resolved versions on `compileClasspath`, `runtimeClasspath`, or test classpaths.
- Build plugin versions, such as the Spring Boot Gradle plugin.

Do not assume the Spring Boot plugin version always matches the version of every Spring Boot library on the classpath.

## 6. Collect Spring configuration affecting the error

If the issue relates to module discovery, bean registration, events, or verification, provide the exact relevant configuration:

| Group | What to collect |
| --- | --- |
| Application class | `@SpringBootApplication`, `@Modulithic`, package declaration |
| Module metadata | `@ApplicationModule`, `allowedDependencies`, `id`, `displayName` |
| Named interface | `@NamedInterface` and package declaration |
| Component scan | `scanBasePackages`, `@ComponentScan`, include/exclude filters |
| Bean registration | `@Bean`, `@Import`, relevant configuration classes |
| Event | Event type, publisher, `@ApplicationModuleListener`, transaction listener if any |
| Verification | Test calling `verify()`, `detectViolations()`, or `VerificationOptions` configuration |
| Runtime profile | Active profiles and properties related to the failing behavior |

If the error depends on `application.yml`, `application.properties`, or a specific profile, share only the relevant keys. Keep property names and structure intact, while replacing sensitive values with clear placeholders.

Example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://<host>:<port>/<database>
    username: <redacted>
    password: <redacted>
  profiles:
    active: <profile-name>
~~~

Never share passwords, tokens, API keys, private keys, certificates, cookies, connection strings containing credentials, or secret environment variable values. Do not share entire `.env` files, secret manifests, or full production configurations.

## 7. Record the runtime environment

Two machines running the same source code can still produce different results due to JDK, build tool, profile, or operating system differences.

At a minimum, record:

| Field | Example |
| --- | --- |
| OS | Windows 11, Ubuntu 24.04, macOS |
| JDK vendor/version | Eclipse Temurin 21.0.x |
| Java runtime | Output of `java -version` |
| Build tool | Gradle Wrapper 8.x or Maven Wrapper 3.x |
| Spring Boot | Actual resolved version |
| Spring Modulith | Actual resolved version |
| Build profile | Gradle project/task or Maven profile in use |
| Active Spring profile | `local`, `test`, `ci`, or corresponding name |
| Git revision | Commit hash of the source being reproduced |

You can capture the revision with:

~~~bash
git rev-parse --short HEAD
git status --short
~~~

If the working tree has uncommitted changes, state clearly which files were modified and whether they relate to the error. Do not share diffs containing sensitive data; include only the minimum needed to reproduce.

## 8. Collect the exact command and error output

Record the exact command that triggers the error, including tasks, test selectors, profiles, and key flags.

Gradle example:

~~~bash
./gradlew test --tests "com.acme.shop.ModularityTests" --stacktrace
~~~

Maven example:

~~~bash
./mvnw -Dtest=ModularityTests test
~~~

When sharing logs:

- Preserve the first error message and relevant root exceptions (`Caused by`).
- Include enough of the stack trace to show the involved classes and packages.
- Do not share only a screenshot of a single error line when text can be provided.
- Note the exit code the command finished with and whether the failure occurred at compile, test discovery, application context, or verification.
- If the error is intermittent, record pass/fail counts across runs and conditions triggering the failure.

If the log is too long, trim unrelated sections while preserving the first exception, the relevant `Caused by` chain, and frames pointing to project source code. Replace tokens or personal data with placeholders without stripping exception structure.

## 9. Build a minimal reproduction

After gathering the package tree and versions, reduce the scenario to the files necessary to demonstrate the error. A reproduction for a module verification error typically needs only:

~~~text
src/main/java/com/acme/shop
├── ShopApplication.java
├── order
│   ├── package-info.java
│   └── OrderService.java
└── inventory
    ├── package-info.java
    ├── InventoryManagement.java
    └── internal
        └── InventoryManagementImpl.java
src/test/java/com/acme/shop
└── ModularityTests.java
~~~

Keep:

1. The application class used to build `ApplicationModules`.
2. `package-info.java` files of the relevant modules.
3. API and implementation types needed to establish the dependency.
4. The smallest test reproducing the failure.
5. Enough build config to resolve the right versions.

Strip out business logic unrelated to the error, real data, external integrations, and unrelated modules. If you cannot create a standalone minimal project, provide a patch or list of trimmed files so someone else can recreate it on a clean checkout.

A useful reproduction satisfies both conditions:

- It can be executed with a single clear command.
- It produces the same error or observable outcome as the original report.

If removing a piece of code makes the error vanish, note which part was removed. That can be a clue about a missing dependency or configuration.

## 10. Select evidence by incident type

Not every error requires the entire dataset. Use the following table to pick the right pieces:

| Symptom | Priority evidence |
| --- | --- |
| Application module not detected | Application class, base package, package tree, `additionalPackages`, module metadata |
| Named interface not recognized | Package tree, `package-info.java`, `@NamedInterface`, `allowedDependencies`, Modulith version |
| `verify()` reports wrong dependency | Both involved modules, class creating the dependency, package metadata, full message |
| Cycle detected | Dependencies in both directions, event listeners, API calls, graph/verification output |
| Spring fails to create bean | Component scan, stereotypes, `@Bean`/`@Import`, active profile, context exception |
| Fails only on CI | Git revision, JDK, build tool, resolved dependencies, OS, profile, and command |
| Results differ between two versions | Dependency trees from both environments, BOM/plugins, Java version, and reproduction test |
| Event listener does not run | Event class, publisher, listener annotation, transaction semantics, event publication config, and integration test |

Collecting data based on the symptom keeps reports concise and sharpens the hypothesis to test.

## 11. Check the safety and reproducibility of the bundle

Before sharing, verify:

- Credentials, tokens, keys, cookies, and sensitive connection details have been removed.
- The package tree does not expose customer names, internal project names, or personal machine paths unnecessarily.
- Logs contain no business payloads or real personal data.
- Build files contain no embedded repository credentials or secrets.
- Recorded versions are actual resolved versions, not just intended ones.
- Commit hash and working tree state are clearly recorded.
- Commands can be re-run from the project root directory.
- The reproduction retains relevant `package` declarations and `package-info.java` files.
- Cache directories, build outputs, or entire home directories are not attached.

If sharing in a public issue, build a sanitized reproduction. Do not upload proprietary source code or production configuration to public services without authorization.

## 12. Copyable incident report template

You can use the following template when sending details to a maintainer or helper:

~~~markdown
# Spring Modulith reproduction report

## 1. Symptom
- Expected:
- Actual:
- First failing test/operation:

## 2. Reproduction
- Repository/revision:
- Command:
- Exit code:
- Reproduction files:

## 3. Package tree
- Application base package:
- Related modules:
- Relevant package-info.java files:
- Public API / named interfaces:
- Internal packages involved:

## 4. Configuration
- Spring Boot configuration:
- @Modulithic:
- @ApplicationModule:
- @NamedInterface:
- allowedDependencies:
- Relevant component/event configuration:

## 5. Resolved versions
- JDK:
- Spring Boot:
- Spring Modulith:
- Gradle/Maven:
- Relevant resolved dependencies:

## 6. Environment
- OS:
- Active profile:
- Git revision and working tree state:

## 7. Error output
Paste the relevant complete exception and stack trace.

## 8. Sanitization
- Secrets redacted:
- Production/customer data removed:
- Other omissions:
~~~

Fill in each section with real project values. If an item does not apply, write `N/A`; if unknown, write `Unknown` instead of guessing.

## 13. Common mistakes when collecting a reproduction

**Sending only the package tree without package metadata.** Two packages with identical names yet different `@ApplicationModule` or `@NamedInterface` annotations can produce different models. Include the relevant `package-info.java` files.

**Sending only versions from build files.** Actual versions may be adjusted by a BOM or dependency constraint. Include dependency resolution output from the exact classpath.

**Merging plugin and library versions into one value.** The Spring Boot plugin, Spring Boot runtime, and Spring Modulith are separate components. Record each version individually.

**Sending the entire `application.yml`.** The file may contain credentials or production configuration. Extract only relevant snippets and redact secrets.

**Sending only a screenshot of logs.** Text logs make searching for root exceptions, packages, and classes far easier. Send sanitized text messages and stack traces.

**Omitting the command that ran.** The same test can produce different results under different tasks, profiles, or classpaths. Record the exact command that caused the failure.

**Collecting too many files.** A bloated reproduction makes it harder to locate the offending piece. Start from the involved modules and classes, and expand only when needed.

**Removing metadata files to shrink the reproduction.** If the bug involves module boundaries, deleting `package-info.java` can eliminate the very condition causing the failure.

**Not distinguishing architecture errors from Spring context errors.** `ApplicationModules.verify()` checks the module model; `@SpringBootTest` checks context initialization. State clearly which step failed.

## 14. Checklist before submitting a report

- [ ] Described expected and actual behavior with concrete outcomes.
- [ ] Provided the package tree of relevant source sets.
- [ ] Included the application class and `package-info.java` of relevant modules.
- [ ] Provided public APIs, named interfaces, and classes creating dependencies.
- [ ] Included relevant build configuration, BOMs, and version catalogs.
- [ ] Recorded JDK, build tool, Spring Boot, and Spring Modulith actual versions.
- [ ] Included dependency insight/tree for the exact classpath.
- [ ] Recorded OS, profile, commit hash, and working tree state.
- [ ] Recorded the reproduction command and exit code.
- [ ] Included sanitized exceptions and stack traces.
- [ ] Built the smallest runnable reproduction possible.
- [ ] Verified no secrets or production data remain in the artifacts.

## 15. Conclusion

A reproducible Spring Modulith report must describe the package structure, module metadata, build configuration, actual resolved versions, and the command triggering the error. The package tree shows where modules and classes sit; `package-info.java` explains boundaries and APIs; dependency reports show which libraries are actually resolved; logs and environment details let someone else re-run the exact same situation.

Collect evidence according to the symptom, retain the exact files that trigger the failure, and sanitize sensitive data before sharing. When a bundle can be re-run with one clear command and yields the same outcome, helpers can focus on analyzing the root cause instead of guessing the project layout or versions in use.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Boot — Dependency Versions](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Maven — Dependency Plugin: Tree Goal](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
