# Reading Documentation, Javadoc, and Release Notes for the Right Version

Spring Shell provides a foundation for building command-line applications using the Spring programming model. An application can declare commands, accept arguments and options, validate input, display help, provide tab completion, and run in interactive or non-interactive mode. When developing these features, your reference documentation must match the Spring Shell version actually present in the application.

An example found online may use annotations, packages, or configuration approaches that changed in a newer version. If you copy that example into an older project, the IDE may fail to find classes, or the program may behave differently than expected. The reliable workflow is to identify the resolved version, open the matching documentation and Javadoc, read the release changes since that version, and verify the example against the project's actual dependencies.

## 1. Why Check the Version Before Reading Documentation?

Spring Shell version numbers typically follow the `MAJOR.MINOR.PATCH` format, such as `4.0.4`:

- **MAJOR** indicates an API generation; upgrading a major version may include incompatible changes.
- **MINOR** adds features and may change usage within the compatibility guarantees committed by the project.
- **PATCH** primarily fixes bugs and updates dependencies; you should still read release notes because a patch can fix behavior the application relies on.

The Spring Shell version must also be compatible with the application's Spring Boot, Spring Framework, and JDK versions. For example, Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4 or higher when integrated with Spring Boot. A project running Spring Boot 3 cannot simply bump the Spring Shell dependency to 4 on its own and assume everything will remain compatible.

Generations can also change API structure. In Spring Shell 4, core packages reside under `org.springframework.shell.core.*`; the annotation model uses `@Command`, `@Argument`, and `@Option`. Legacy annotations such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption`, which were deprecated in generation 3, were removed in generation 4. Therefore, documentation on the right topic for the wrong version can still produce code that fails to compile.

## 2. Identifying the Project's Actual Version

Do not look solely at a version number written in a single configuration file. A dependency may be managed by a BOM, plugin, or transitive dependency. Inspect the dependency tree after the build system resolves versions.

### With Maven

Run the following command in the directory containing `pom.xml`:

```bash
# Linux or macOS
./mvnw dependency:tree -Dincludes=org.springframework.shell

# Windows
mvnw.cmd dependency:tree -Dincludes=org.springframework.shell
```

The output shows which artifacts belong to the `org.springframework.shell` group and which versions Maven actually selected. Pay attention to both direct and transitive dependencies. If the project declares a property like the following, it centralizes version management, though it does not replace checking the dependency tree:

```xml
<properties>
    <spring-shell.version>4.0.4</spring-shell.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
        <version>${spring-shell.version}</version>
    </dependency>
</dependencies>
```

If the project uses a BOM or declares versions in a parent POM, trace dependency management to see where the version is decided. Do not conclude which version a dependency is running solely from an unverified property.

### With Gradle

To see why a particular version was chosen on `runtimeClasspath`, use `dependencyInsight`:

```bash
# Linux or macOS
./gradlew dependencyInsight \
    --dependency spring-shell-core \
    --configuration runtimeClasspath

# Windows
gradlew.bat dependencyInsight --dependency spring-shell-core --configuration runtimeClasspath
```

Even if the project only declares the starter, Gradle can still show `spring-shell-core` as a transitive dependency. You can replace the module name in `--dependency` with whichever Spring Shell artifact your project uses.

### Recording the Relevant Version Set

Before looking up references, record at least the following:

| Component | Information to Determine | Why It Matters |
|---|---|---|
| Spring Shell | Resolved version, e.g., `4.0.4` | Choose the matching reference documentation, Javadoc, and release notes |
| Spring Boot | Version in use, or no Boot | Check compatibility and auto-configuration |
| Spring Framework | Version managed in the dependency graph | Identify the appropriate framework baseline |
| JDK | Compiler and runtime versions | Verify language requirements, JDK APIs, and build tools |

When there are multiple modules or build configurations, inspect the exact module and classpath corresponding to the running application. Versions on `testRuntimeClasspath` may differ from the runtime configuration of another module.

## 3. Selecting the Right Reference Documentation

Reference Documentation explains concepts, configuration options, and usage examples. It is usually the best starting point when you need to understand a feature such as command registration, argument parsing, validation, completion, output handling, or execution modes.

Official documentation site: [Spring Shell Reference Documentation](https://docs.spring.io/spring-shell/reference/).

When opening the page, check the version shown in the header and version selector. Do not rely solely on the page title or search engine results. The documentation portal may display the latest stable branch while your project still uses an older branch. For released branches, Spring Shell provides versioned documentation paths, such as [the 3.3 branch documentation](https://docs.spring.io/spring-shell/reference/3.3/). Select the branch matching your project's dependency and verify the exact version number shown on the page.

Points to verify when reading a guide page:

1. Does the version stated on the page match the version your project uses?
2. Does the example use the right command-declaration model for that version: annotations or programmatic API?
3. Do the configuration properties still exist and retain the same meaning?
4. Does the example assume Spring Boot, JLine, or a specific starter?
5. Does the page note whether the feature is experimental, deprecated, or available only starting from a certain version?

Do not use `SNAPSHOT`, milestone (`M`), or release candidate (`RC`) documentation as the default baseline for production applications. Those documents describe in-development source code or pre-release builds; APIs and behavior can still change before a stable release.

## 4. Using Javadoc to Verify APIs

Reference Documentation shows how to use features conceptually. Javadoc lets you verify the exact classes, packages, constructors, methods, parameters, return types, and annotation attributes that code can call.

You can open Javadoc from these official pages:

- [Spring Shell 4.0.4 API](https://docs.spring.io/spring-shell/reference/api/): API for the 4.0.4 line at the time of writing.
- [Spring Shell 3.3.4 API](https://docs.spring.io/spring-shell/docs/3.3.4/api/): Versioned Javadoc for the 3.3.4 line.

When using Javadoc, search by the full class or package name appearing in source code. For example, Spring Shell 4's annotation package lives under `org.springframework.shell.core.command.annotation`, whereas Spring Shell 3.3.4 Javadoc organizes APIs under `org.springframework.shell.*` packages. Package differences are a clear sign that a snippet may belong to a different API generation.

Workflow for looking up an API:

1. Find the package or class name from imports in source code or from a compiler error.
2. Open the Javadoc for the exact version and confirm that the class exists in the corresponding package.
3. Check method signatures, parameter types, return types, and overloads. Do not infer signatures solely from an example snippet.
4. Read descriptions of annotation attributes, default values, and applicability conditions.
5. Check `Since`, `Deprecated` tags, and links to replacements if present.
6. If the API depends on a specific module, verify the project includes the artifact containing that module.

For example, a simple command using Spring Shell 4's annotation model can be declared as follows:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class GreetingCommands {

    @Command(name = "hello", description = "Greet a user")
    String hello(
            @Argument(index = 0, description = "User name") String name) {
        return "Hello, " + name + "!";
    }
}
```

The imports and annotations in this example belong to the Spring Shell 4 API. When a project uses Spring Shell 3, open the Javadoc and Reference Documentation for branch 3 to choose the corresponding API; do not mechanically change imports to match this example. After cross-checking, run the project's build so the compiler confirms the classes and signatures actually exist in your dependencies.

## 5. Reading Release Notes and Migration Guides

Javadoc shows what APIs exist; release notes explain what changed between releases. These two sources complement each other. A method may still exist while its behavior, default dependencies, or related configuration has changed.

The official release source is [Spring Shell Releases on GitHub](https://github.com/spring-projects/spring-shell/releases). For a project currently on `3.3.4` planning to upgrade to `4.0.4`, read the releases across that version span, then read the [migration guide from Spring Shell 3 to 4](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide).

When reading release notes, focus on these categories of information:

- **New features:** new capabilities and the first version supporting them.
- **Enhancements:** changes or improvements to how an existing feature works.
- **Bug fixes:** resolved bugs; check whether the application happens to rely on the previous buggy behavior.
- **Deprecations and breaking changes:** APIs marked deprecated, removed, or requiring replacement.
- **Dependency updates:** version changes for Spring Boot, Spring Framework, JLine, or related libraries.
- **Full Changelog:** the list of commits or changes between two tags when brief summaries lack detail.

For example, release `4.0.4` was published on 2026-11-19. Its release notes mention adding a global command prefix feature, extending the `script` command to accept classpath references, and bug fixes related to the parser, help, and command handling. If an application is using `4.0.3`, these notes help determine which changes affect how users invoke commands or run scripts.

For major changes, read the Migration Guide before modifying code. The Spring Shell 4 guide specifies the Spring Framework 7 and Spring Boot 4+ baseline, module structure changes, API package moves, and the removal of legacy annotations such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. These changes simultaneously affect dependencies, imports, and command declarations; reading only a single feature guide page will not show the full impact of upgrading.

Do not read only the target version's release notes. When upgrading across multiple versions, read changes from your current version through the intended target version. This helps catch a property renamed in an intermediate release or an API deprecated before being removed in a newer release.

## 6. A Repeatable Lookup Workflow

When encountering an issue in a Spring Shell application, you can follow this sequence:

```text
Source code and build file
          |
          v
Identify resolved dependencies
          |
          v
Check Spring Boot / Framework / JDK
          |
          v
Open matching Reference Documentation branch
          |
          v
Verify packages and signatures in Javadoc
          |
          v
Read relevant Release Notes / Migration Guide
          |
          v
Test example with project dependencies
          |
          v
Record version, sources, and conclusion
```

For example: a project currently resolves Spring Shell `3.3.4`, while an online tutorial uses `org.springframework.shell.core.command.annotation.Command`. First, inspect the dependency tree to confirm the project indeed uses 3.3.4. Next, open the 3.3.4 documentation and Javadoc; the `org.springframework.shell.core.*` package belongs to the generation 4 API, so you cannot copy those imports into the current project. If the goal is to upgrade to 4.0.4, check whether Spring Boot and Spring Framework satisfy the new baseline, read the Migration Guide, update dependencies, and update code to the new API. Finally, build and re-run the command to verify.

After your lookup, save a short structured note:

```text
Resolved Spring Shell: 3.3.4
Spring Boot / Framework / JDK: <project versions>
Reference Documentation: <URL and version branch>
Javadoc: <URL and checked packages/classes>
Release notes read: <tags or version range>
Conclusion: <API or configuration suitable for the project>
Verification: <build/test commands and results>
```

Recording explicit URLs and versions helps teammates re-verify conclusions, especially when a default documentation page updates to a newer release.

## 7. Verifying Examples Before Applying Them

Code that looks reasonable in documentation still needs to be checked against the actual classpath. After selecting the right documentation and Javadoc:

1. Check the imports and the artifact containing the API.
2. Run a compile to detect non-existent classes or methods.
3. Run tests related to commands, arguments, options, and validation.
4. Run the application in the mode users will actually use. Spring Shell can behave differently between interactive and non-interactive modes; do not test solely by calling a method directly.
5. Verify help, completion, output, and exit codes if the change affects those behaviors.

With Maven, a basic compile step can be run with:

```bash
# Linux or macOS
./mvnw -DskipTests compile

# Windows
mvnw.cmd -DskipTests compile
```

This command only confirms that the code compiles; it does not replace command-behavior tests or integration tests. If an example requires an additional starter or module, add the proper dependency according to the guide for the version in use, then re-check the dependency tree.

## 8. Practice Exercise

Suppose a CLI application uses Spring Shell `3.3.4`. You find an example on the internet using `@Command`, `@Argument`, and imports from `org.springframework.shell.core.command.annotation`, and you also want to evaluate upgrading to `4.0.4`.

Perform the following tasks:

1. Use Maven or Gradle to determine the resolved Spring Shell version and record the Spring Boot, Spring Framework, and JDK versions.
2. Open the Reference Documentation and Javadoc for Spring Shell `3.3.4`. Identify the annotation package provided by that version.
3. Open the `4.0.4` Javadoc and compare the packages for `Command`, `Argument`, and `Option`.
4. Read the release notes and Migration Guide from v3 to v4. List at least three changes that could affect dependencies or source code.
5. Propose an upgrade roadmap. Explicitly state the compatibility conditions that must be met before changing dependencies.
6. If creating an experimental branch, update the example command and run compile/tests. Record any errors or verification results.

**Expected deliverable:** a version comparison table, links to the documentation/Javadoc used, a list of relevant release changes, and code verification results. Do not just write "read the documentation"; point out which exact information in the documentation determined the implementation.

## 9. Checklist Before Trusting an Example

- [ ] Determined the actual resolved Spring Shell version.
- [ ] Checked the associated Spring Boot, Spring Framework, and JDK versions.
- [ ] Reference Documentation is open on the right branch and displays the right version.
- [ ] Javadoc confirms packages, classes, methods, and annotation attributes.
- [ ] Checked `Since`, `Deprecated`, and replacement APIs.
- [ ] Read release notes from the current version through the target version.
- [ ] Read the Migration Guide if there are major or breaking changes.
- [ ] The example has been compiled and tested against the project's dependencies.

## References

- [Spring Shell Reference Documentation](https://docs.spring.io/spring-shell/reference/)
- [Spring Shell 3.3 Reference Documentation](https://docs.spring.io/spring-shell/reference/3.3/)
- [Spring Shell 4.0.4 Javadoc](https://docs.spring.io/spring-shell/reference/api/)
- [Spring Shell 3.3.4 Javadoc](https://docs.spring.io/spring-shell/docs/3.3.4/api/)
- [Spring Shell Releases](https://github.com/spring-projects/spring-shell/releases)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
