# Reading Upgrade Guides Across Intermediate Branches

When upgrading a Spring Shell application across multiple versions, reading only the target version's documentation is usually not enough. A change may appear in an intermediate branch, an API may be marked deprecated before being removed in the next major release, and the compatible Spring Boot version may change with each Spring Shell branch.

Treat the upgrade process as a sequence of verifiable stages. For each stage, identify the source version, target version, documentation to read, changes to address, and evidence that the application still works. If moving from Spring Shell 3.x to 4.x, the official guide requires upgrading the application to the latest Spring Shell 3.4.x first before moving to 4.x. Spring Boot also recommends upgrading to the latest 3.5.x before moving to 4.0.

This lesson helps you:

- Identify the exact current versions of Spring Boot, Spring Framework, and Spring Shell.
- Read the compatibility matrix to select valid version combinations.
- Locate migration guides and release notes for each intermediate branch.
- Distinguish upgrade guides, release notes, API documentation, and deprecation notices.
- Plan an upgrade roadmap in small stages.
- Identify changes that may affect commands, options, runners, dependencies, and tests.
- Record required fixes and verification steps after each stage.
- Know when to read the Spring Boot migration guide alongside Spring Shell's.

> Examples use Spring Shell 3.x and 4.x, and Spring Boot 3.x and 4.x. Released versions change over time; check the release page and compatibility matrix when executing your project.

## 1. Distinguish Version, Release Line, and Migration Guide

A full version usually has the form `major.minor.patch`, for example `3.3.4`:

| Component | Practical meaning during upgrade |
|---|---|
| Major (`3` or `4`) | May contain major changes to APIs, dependency baselines, or behavior |
| Minor (`3.2`, `3.3`, `3.4`) | A release line that may add features and change behavior; read release notes |
| Patch (`3.3.1`, `3.3.2`) | Usually focuses on bug fixes and dependency updates; still check release notes |

Do not assume every Spring project follows strict SemVer. Use branch names, the compatibility matrix, and each project's official documentation to determine how to upgrade.

Different types of documents serve different purposes:

| Document | Question to answer |
|---|---|
| Migration guide / upgrading guide | What needs to change to move from the source version to the target version? |
| Release notes | Which features, bug fixes, behavior changes, or dependency changes were added in this branch? |
| Compatibility matrix | Which Spring Shell version is supported with which Spring Boot version? |
| API/Javadoc | What are the signatures, parameters, and contracts of the new APIs? |
| Deprecation notice | Which APIs are recommended for replacement and may be removed in a later branch? |
| Dependency management/BOM | Which library versions are managed and compatible with one another? |

Migration guides usually describe the most critical changes. Release notes provide supplementary information per branch or release. Reading both helps avoid missing small changes that still impact the application.

## 2. Start from the Application's Actual Versions

Before opening a migration guide, record what the project is actually using. Do not just look at the version in the build file, because the effective version may come from a BOM, plugin, or parent-level dependency management.

With Maven:

~~~bash
mvn help:effective-pom
mvn dependency:tree
~~~

With Gradle:

~~~bash
./gradlew dependencies
./gradlew dependencyInsight --dependency spring-shell
./gradlew dependencyInsight --dependency spring-boot
~~~

Minimum checks:

- Spring Boot plugin or parent/BOM version.
- Spring Shell starter version and directly declared Spring Shell modules.
- Effective Spring Framework version.
- Java toolchain or source/target compatibility.
- Related libraries such as JLine, Reactor, Jackson, validation, and test support.
- Build plugins, packaging plugins, and testing plugins.
- Dependencies not managed by Spring Boot, such as Spring Cloud or third-party libraries.

Record both directly declared dependencies and transitive dependencies. A module may be pulled in by a starter; when modules are renamed or merged in a new version, changing a single dependency line may not be enough.

Template for recording source versions:

| Component | Effective version | Declaration source |
|---|---|---|
| Java | `17` | Maven toolchain / Gradle toolchain |
| Spring Boot | `3.3.x` | Parent or BOM |
| Spring Framework | Managed by Boot BOM | Dependency management |
| Spring Shell | `3.3.x` | Starter or BOM |
| JLine | Effective version in dependency tree | Transitive or directly declared dependency |

The values above are examples only. Replace them with your project's actual results before choosing a roadmap.

## 3. Read the Compatibility Matrix Before Choosing a Target Version

Spring Shell depends on the Spring Boot and Spring Framework platform. Do not pick a Spring Shell version just because it is the latest number on Maven Central. First, check the current Boot version and which Boot versions the target Shell branch supports.

For example, the official compatibility matrix lists supported version pairs as follows:

| Spring Boot | Spring Shell |
|---|---|
| `4.1.x` | `4.0.x` |
| `4.0.x` | `4.0.x` |
| `3.5.x` | `3.4.x` |
| `3.4.x` | `3.4.x` |
| `2.7.x` | `2.1.x` |

This is the list of supported versions at the time the documentation was checked, not a list of every pair that ever existed. An older branch no longer appearing in the table does not prove it was never compatible; it indicates it should not be treated as a currently supported pair.

At the time of writing on November 26, 2026, the release page listed Spring Shell `4.0.4` and the `3.4.3` branch. Re-check the release page when starting an upgrade project, as newer patches may be released afterward.

### Do Not Pair Versions by Guessing

For example, do not arbitrarily choose Spring Shell 4.x with Spring Boot 3.5.x just because both run on Java 17. The current compatibility matrix requires Spring Shell 4.0.x with Spring Boot 4.0.x or 4.1.x. Spring Shell 3.4.x is the branch compatible with Spring Boot 3.4.x and 3.5.x.

If the application uses Spring Boot, Spring Framework, or other integrated libraries, read their upgrade documentation as well. The Spring Shell migration guide does not cover all changes in Spring Boot, Spring Framework, JLine, or third-party libraries.

## 4. Map Out Intermediate Branches

After identifying the source and target versions, list the release lines between them. Each branch needs its own checkpoint. You do not necessarily have to deploy every patch to production, but you must read the notes of the branches passed through and verify compatibility at each stage.

For example, if an application uses Spring Boot 3.2.x and Spring Shell 3.2.x, targeting Spring Boot 4.0.x and Spring Shell 4.0.x:

~~~text
Boot 3.2 / Shell 3.2
        |
        v
Boot 3.3 / Shell 3.3
        |
        v
Boot 3.4 / Shell 3.4
        |
        v
Boot 3.5 / Shell 3.4
        |
        v
Boot 4.0 / Shell 4.0
~~~

The diagram illustrates the order of reading documentation and moving through release lines. For each specific version pair, check the corresponding compatibility matrix and release notes before changing versions. The Spring Shell 3.4.x branch can pair with Boot 3.4.x or 3.5.x; there is no need to invent a Spring Shell 3.5 version just because Spring Boot has a 3.5 branch.

If the project is on Boot 2.7.x and Spring Shell 2.1.x, the gap is larger. Read the Spring Boot upgrade guides from 2.x through each 3.x release line up to 3.5.x, while also reading the release notes of the Spring Shell branches the project passes through. Do not assume intermediate versions share the same compatibility pairings.

### Rules for Choosing Checkpoints

- Stop at the latest patch of the source release line before starting major changes.
- Complete all required migrations for the current release line.
- Upgrade to the next release line that has a supported dependency pair.
- Verify compilation, tests, and CLI behavior before moving to the next stage.
- Before a major release, upgrade to the final branch required by the migration guide.

The Spring Shell 4 guide requires upgrading the application to the latest Spring Shell 3.4.x before moving to 4.x. The Spring Boot 4 guide requires upgrading the application to the latest Spring Boot 3.5.x before moving to 4.0. These two requirements should be carried out in parallel within the upgrade plan.

## 5. Read Each Migration Guide in a Fixed Order

When opening the migration guide for a target branch, read in this order:

1. **Before you start:** identify the source version the guide assumes and the latest patch required before upgrading.
2. **System requirements:** check Java, Kotlin, Gradle/Maven, Spring Framework, and runtime requirements.
3. **Dependency upgrades:** compare BOMs, starters, and renamed or merged modules.
4. **Deprecations and removals:** find APIs deprecated in the previous branch and removed in the target branch.
5. **Configuration changes:** find renamed, re-defaulted, or removed properties.
6. **API and programming model:** check annotations, interfaces, packages, and method signatures.
7. **Runtime behavior:** check runners, command parsing, completion, history, exceptions, and exit codes.
8. **Testing changes:** check test annotations, test clients, mock support, and new runtime requirements.
9. **Release notes:** read supplementary changes for each relevant release line and patch.

For each item, record one of three statuses:

- **Not applicable:** the project does not use that feature/API; record why.
- **Needs change:** identify the files, classes, or configurations to modify.
- **Needs verification:** insufficient information; create a test or small spike to check.

Do not mark an item as "not applicable" just because a keyword was not found in one file. An API may be called from another module, a transitive dependency, or runtime configuration.

## 6. Example: Reading Spring Shell 3.2 to 3.3 Release Notes

The Spring Shell 3.3 release notes include an "Upgrading From Spring Shell 3.2" section. A notable change is runner defaults:

- Versions up to 3.2.x enabled all runners by default.
- Starting from 3.3.x, only `NonInteractiveShellRunner` is enabled by default.
- If an interactive shell or script runner is needed, it must be enabled explicitly.

Configuration example:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    script:
      enabled: true
~~~

If an application relied on the old defaults, after upgrading it may only execute non-interactive commands and exit, instead of opening a REPL or processing scripts as before. This is a behavior change even though command source code may not need modification.

When reading these release notes, find every place the application relies on them:

- Do operators need a REPL?
- Are scripts run from files?
- Do pipelines invoke commands via startup arguments?
- Do tests depend on the default runners?
- Do production and development profiles need different runner configurations?

Record the changes in the appropriate configuration files and create smoke tests for each mode. Do not merely verify that the application compiles.

## 7. Example: Reading the Spring Shell 3.x to 4.x Migration Guide

Spring Shell 4 is a major release with significant changes to dependency baselines, the command model, modules, and shell behavior. The official migration guide requires upgrading to the latest Spring Shell 3.4.x before performing this step.

### Dependencies and Modules

Some changes to cross-check:

| In Spring Shell 3 | In Spring Shell 4 |
|---|---|
| `spring-shell-core` depends on Spring Boot | `spring-shell-core` no longer depends on Spring Boot |
| Core depends on JLine | Core no longer depends on JLine; add `spring-shell-jline` if JLine is needed |
| `spring-shell-autoconfigure` | Renamed to `spring-shell-core-autoconfigure` |
| `spring-shell-standard` and `spring-shell-standard-commands` | Merged into `spring-shell-core` |
| `spring-shell-table` | Merged into `spring-shell-jline` |

If the application uses Spring Boot, check the starter or add the appropriate auto-configuration module. If the application needs JLine history, tab completion, or rich text, verify whether the JLine dependency is still provided via the starter or must be declared directly.

### Command Annotations

Legacy annotations `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related annotations deprecated in v3 are removed in v4. Migrate to the new package's `@Command`, `@Option`, `@Argument` model.

v3 example using legacy annotations:

~~~java
@ShellComponent
public class GreetingCommands {

    @ShellMethod(key = "greet", value = "Greet a person.")
    public String greet(
            @ShellOption("--name") String name) {
        return "Hello " + name;
    }
}
~~~

v4 example:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "greet", description = "Greet a person.")
    public String greet(
            @Option(longName = "name") String name) {
        return "Hello " + name;
    }
}
~~~

This is a basic structural conversion example. During a real migration, thoroughly check how required/default values, short names, long names, arity, validation, and completion are declared in the v4 API. Do not just rename annotations and assume every option keeps its old behavior.

### Command Grouping and Registration

In v3, `@Command` could be used on a class to group commands. In v4, `@Command` is used on methods; use `@CommandGroup` to set the prefix and group name for commands in a class.

In addition, Spring Boot enables command scanning automatically in Spring Shell 4. `@CommandScan` has been removed. Non-Spring Boot applications still need the `@EnableCommand` mechanism according to the guide.

### Completion and Options

Spring Shell 4 moves completion to a command-level `CompletionProvider`, allowing completion to depend on other options. `@OptionValues` is removed. Options in v4 only have one short name and one long name; option labels are no longer supported.

If the application uses per-option completers, redesign them into command-level providers and test cross-option scenarios. Check both help text and tab completion behavior after migration.

### Runners and Interactivity

In v4, the application selects a single `ShellRunner` at startup rather than running multiple runners simultaneously like in v3. Available choices include:

- `SystemShellRunner`: interactive shell using Java Console, without JLine.
- `JLineShellRunner`: interactive shell using JLine.
- `NonInteractiveShellRunner`: runs commands in script/automation style.

Spring Shell 4 defaults to interactive. To run non-interactively, set `spring.shell.interactive.enabled=false`. Commands are no longer marked individually as interactive or non-interactive via `InteractionMode`; the mode is chosen when the shell starts.

This also differs from the Spring Shell 3.3 default, where only the non-interactive runner was enabled by default. Therefore, read the release notes for each branch so you do not apply one version's configuration to another.

### Exceptions, Exit Status, and Built-in Commands

Spring Shell 4 changes the exception handling and exit status APIs:

| In v3 | In v4 |
|---|---|
| `CommandExceptionResolver` and `CommandHandlingResult` | `ExitStatusExceptionMapper` and `ExitStatus` |
| Customizing command availability via separate annotations | `availabilityProvider` attribute in `@Command` |
| Built-in `stacktrace` command | Debug mode prints stack traces when errors occur |
| Built-in `completion` command | Completion configuration for the user's chosen shell |

If scripts or CI systems rely on exit codes, verify the exception mapping and actual exit codes. If operations docs instruct users to run `stacktrace` or `completion`, update the corresponding procedures.

### Native Image and Test APIs

The v4 migration guide explicitly states that declarative annotation-based command registration is not yet supported for GraalVM native compilation in v4.0.0; programmatic command definition is the supported approach as of that guide. If the application ships a native image, verify this item before upgrading.

Several v3 test APIs and annotations are also removed, including `@AutoConfigureShell`, `@AutoConfigureShellTestClient`, and related helper types. Check the migration guide and testing documentation of the exact target version to migrate tests to the new APIs.

## 8. Read the Spring Boot Migration Guide Alongside Spring Shell

Spring Shell uses Spring Boot to manage dependencies, auto-configuration, profiles, and many properties. Therefore, upgrading Spring Shell may require upgrading Spring Boot, and upgrading Spring Boot can affect the entire application.

When moving to Spring Boot 4.0, the migration guide requires:

- Upgrading to the latest Spring Boot 3.5.x first.
- Addressing APIs deprecated in Spring Boot 3.x since they are removed in 4.0.
- Checking dependency management between Boot 3.5 and 4.0.
- Using Spring Framework 7.x when managing dependencies directly.
- Checking Java and build tool baselines.

Spring Boot 4.0 requires Java 17 or higher. If using Kotlin, check Boot 4's Kotlin baseline; if using GraalVM native image, check the required GraalVM version. If the application has a web server, check the corresponding Jakarta EE/Servlet requirements; a pure CLI application should not add Servlet dependencies when it does not use a web stack.

Boot 4 also changes several configuration properties. `spring-boot-properties-migrator` can help detect and temporarily translate some properties during the upgrade. If you use this tool, keep it only during the migration phase and remove the dependency once the official configuration is updated.

Do not use the Spring Boot migration guide as a substitute for the Spring Shell migration guide. Create two separate change lists, then merge them by dependency and execution order.

## 9. Create a Change Tracking Table for Each Stage

Each migration guide should be converted into concrete action items. A simple tracking table:

| Source → Target branch | Docs read | Changes to address | Verification | Status |
|---|---|---|---|---|
| Shell 3.2 → 3.3 | Shell 3.3 release notes | Default runners | REPL, script, non-interactive | Pending |
| Shell 3.3 → 3.4 | 3.4 release notes and compatibility matrix | Check dependencies and deprecations | Compile, command tests | Pending |
| Shell 3.4 → 4.0 | v4 migration guide | Annotations, modules, runners, completion, exit status | Integration and smoke tests | Pending |
| Boot 3.5 → 4.0 | Boot 4 migration guide | Framework baseline, dependencies, properties, deprecated APIs | Full test suite, startup | Pending |

For each row, also record:

- Links to the exact docs and versions.
- Affected files or classes.
- Owner and commit containing the change.
- Build/test commands executed.
- Manual test results for critical commands.
- Remaining issues and risk acceptance decisions.

Do not mark an item complete just because you read the documentation. An item is complete only when code/config has been updated and properly verified.

## 10. Execute Stage by Stage and Keep Rollback Checkpoints

A safe upgrade cycle can be organized as follows:

1. Create a dedicated branch or worktree for the upgrade stage.
2. Record the baseline: versions, build results, test results, and several command smoke tests.
3. Upgrade dependencies to the latest patch of the current release line.
4. Address relevant warnings/deprecations and ensure tests pass.
5. Read the migration guide and release notes for the next release line.
6. Update BOM/plugins/dependencies according to a supported version pair.
7. Fix compile errors, configurations, and changed APIs.
8. Run unit tests, integration tests, command tests, and smoke tests.
9. Verify interactive, non-interactive, script, help, completion, and exit code behavior if the application uses them.
10. Commit a restorable checkpoint.
11. Move to the next branch only after the current stage is verified.

If errors occur, compare against the baseline and determine whether the error comes from code, dependency, or configuration changes. Small stages make isolating root causes much easier than changing multiple major dependencies simultaneously.

## 11. Verify After Every Upgrade Stage

Do not just run compilation. Spring Shell is a user interface, so real CLI behavior must be confirmed.

| Area | Verification question |
|---|---|
| Build | Does the dependency tree have conflicting versions or duplicate modules? |
| Startup | Does the application context start with the right profiles? |
| Registration | Are all required commands registered? |
| Parsing | Are command names, arguments, options, defaults, and arity still right? |
| Validation | Are invalid values rejected with appropriate messages? |
| Availability | Do state-gated commands still behave properly? |
| Completion | Does tab completion suggest values matching current input? |
| Help | Are synopses, options, and descriptions still accurate? |
| Output | Are tables, ANSI colors, and encoding still right? |
| Execution mode | Do interactive, non-interactive, and script modes run in the right mode? |
| Exit status | Do scripts/CI receive the right exit codes on success and failure? |
| Packaging | Does the JAR or native image contain the right runtime dependencies? |

For an administrative application, select several high-risk commands for real smoke testing: reading data, updating data, file operations, and commands invoked by scripts. If commands modify data, use a test environment or restorable data.

## 12. Common Mistakes When Reading Upgrade Documentation

| Mistake | Consequence | Fix |
|---|---|---|
| Reading only the target version guide | Missing changes in intermediate branches | List release lines and read release notes for each branch |
| Picking latest Shell version without checking Boot | Incompatible dependencies | Check the compatibility matrix before changing versions |
| Skipping patch releases | Missing important bug fixes or dependency updates | Upgrade to the latest patch of the source branch first |
| Ignoring deprecations in earlier branches | APIs removed in major release cause many errors at once | Address warnings and deprecated APIs before major upgrade |
| Updating only Spring Shell | Spring Boot/Framework or BOM remains on old baseline | Read migration guides for both Spring Boot and Shell |
| Fixing only compile errors | Commands may parse, run, or exit incorrectly at runtime | Add command integration and smoke tests |
| Keeping old module dependencies after merge | Redundant dependencies or duplicate classes | Cross-check module migration and dependency tree |
| Changing annotations without checking option semantics | Help, defaults, validation, or completion break | Test each option and read the target version API |
| Leaving migration tool in production permanently | Temporary config masks old properties | Update official properties and remove the migrator |
| Not recording docs read | Others cannot see the basis of decisions | Save links, versions, changes, and test evidence in a migration log |

## 13. Migration Guide Reading Checklist

- Record effective versions of Java, Boot, Framework, Shell, and related dependencies.
- Identify source and target release lines.
- Read the compatibility matrix before choosing dependency pairs.
- Locate "Upgrading from" or "Migration guide" documentation for each branch.
- Read release notes for intermediate branches, not just major releases.
- Check system requirements and build tools.
- Check BOM, starters, renamed modules, merged modules, or removed modules.
- Identify deprecated APIs and removed APIs.
- Identify renamed, re-defaulted, or removed properties.
- Check command annotations, options, arguments, completion, and registration.
- Check runners, interactive mode, exception mapping, and exit codes.
- Check test APIs, native image, and packaging if used by the application.
- Break each change into tasks with affected files and verification methods.
- Upgrade stage by stage, run tests, and create checkpoints before advancing.
- Remove temporary migration tools/dependencies once complete.

## 14. Practice Exercise

Suppose an application currently uses Spring Boot 3.2.x and Spring Shell 3.2.x, targeting Spring Boot 4.0.x and Spring Shell 4.0.x:

1. Record Java, Boot, Framework, Shell versions, and all Shell modules in the dependency tree.
2. Read the compatibility matrix and identify intermediate release line pairs.
3. Read the Spring Shell 3.3 release notes; record the default runner change.
4. Create tests or smoke tests for interactive, script, and non-interactive modes.
5. Upgrade to the Shell 3.3 branch with compatible Boot 3.3; verify runner behavior.
6. Read documentation and release notes for Boot 3.4/3.5 and Shell 3.4; identify the latest patch of the intermediate target branch.
7. Address deprecated APIs and verify build/tests before moving to Boot 4.
8. Read the entire Spring Shell v4 migration guide; list annotation, module, runner, completion, and exit-status changes needed.
9. Read the Spring Boot 4 migration guide; check Java, Spring Framework, BOM, and properties.
10. Switch dependencies to the supported Boot 4.0.x/Shell 4.0.x pair.
11. Migrate a command from `@ShellComponent`/`@ShellMethod`/`@ShellOption` to `@Command`/`@Option`; check help and parsing.
12. Check command grouping, completion providers, and exception-to-exit-status mapping.
13. Run the full test suite and smoke-test commands in a non-interactive terminal environment.
14. Document docs read, checkpoint commits, and remaining issues.

Once done, explain why the step from Shell 3.4.x to 4.x must be prepared separately, and why the runner default change in 3.3 must be addressed before upgrading further.

## References

- [Spring Shell – Upgrading](https://docs.spring.io/spring-shell/reference/upgrading.html): official page linking to upgrade guides and release notes.
- [Spring Shell – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): changes from Spring Shell 3.x to 4.x, dependencies, command model, runners, and APIs.
- [Spring Shell – 3.3 Release Notes](https://github.com/spring-projects/spring-shell/wiki/Spring-Shell-3.3-Release-Notes): changes when upgrading from 3.2 to 3.3, including runner defaults.
- [Spring Shell – Spring Boot Compatibility](https://github.com/spring-projects/spring-shell/wiki/Spring-Boot-compatibility): supported Boot and Shell version pairs.
- [Spring Shell – Releases](https://github.com/spring-projects/spring-shell/releases): release notes, patch updates, and dependency upgrades for each release.
- [Spring Boot – Upgrading](https://docs.spring.io/spring-boot/upgrading.html): upgrade guides and links to version-specific migration guides.
- [Spring Boot – 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): prerequisites before upgrading, dependency baselines, deprecations, and configuration changes.
- [Spring Boot – Older Release Notes](https://github.com/spring-boot/wiki/Spring-Boot-Older-Release-Notes): locate release notes for older Boot branches to read intermediate changes.
