# Identifying Removed or Repackaged APIs When Reading Older Examples

When searching for Spring Shell examples on blogs, forums, or source repositories, you may encounter imports and annotations that no longer exist in your current project. One example uses `@CliCommand`, another uses `@ShellMethod`, and newer documentation uses `@Command`. In some cases a class still exists under a different package; in other cases an API name changed; and in still others the old API was completely removed.

To evaluate whether an example is usable, first determine which Spring Shell version the example was written for and which version your project actually loads. Only then classify each difference as a legacy API, deprecated API, renamed API, moved package, or removed API. This approach avoids guessing imports or adding outdated dependencies just to make an example compile.

## 1. Distinguishing Types of API Changes

Error messages when reading older code often look alike, yet their causes and fixes differ:

| Change Type | Meaning | How to Identify |
|---|---|---|
| Deprecated | The API still exists in the current version but is marked as discouraged and may be removed in a future release | Javadoc or the compiler shows `@Deprecated` and usually suggests a replacement |
| Removed | The API has been removed from the version in use | The class or method cannot be found in the Javadoc or JAR for that version |
| Renamed | The API has been replaced with a different name | Migration documentation explicitly lists old and new names |
| Moved package | The API retains a similar role, but its package changed | The old class name fails to resolve; the newer Javadoc shows a different package |
| Moved module | The API or feature moved into another artifact | The class may exist in documentation, yet your current dependencies lack the artifact providing it |
| Changed behavior or contract | The API name remains, but its attributes, signature, registration mechanism, or behavior changed | Code may compile yet behave differently or fail to register commands as expected |

Do not conclude an API was removed simply because the IDE reports `cannot find symbol`. That error can also stem from a missing dependency declaration, an excluded classpath dependency, a version conflict, or a wrong import. Conversely, updating a package name successfully does not guarantee everything works if the API contract itself changed.

## 2. Recognizing Command Declaration Generations

Spring Shell has changed its command declaration model across multiple generations. Looking at annotations and package imports usually reveals an example's age quickly.

### Spring Shell 1.x: CommandMarker and the Cli Annotation Family

Examples from the 1.x generation typically exhibit these signs:

- The command class implements `CommandMarker`.
- Uses `@CliCommand` to declare a command.
- Uses `@CliOption` on parameters to describe options, mandatory flags, and default values.
- Uses `@CliAvailabilityIndicator` to control whether a command is available.
- Imports typically live under `org.springframework.shell.core` and `org.springframework.shell.core.annotation`.

Example following Spring Shell 1.2:

```java
import org.springframework.shell.core.CommandMarker;
import org.springframework.shell.core.annotation.CliAvailabilityIndicator;
import org.springframework.shell.core.annotation.CliCommand;
import org.springframework.shell.core.annotation.CliOption;
import org.springframework.stereotype.Component;

@Component
public class StockCommands implements CommandMarker {

    @CliAvailabilityIndicator("stock show")
    public boolean isStockShowAvailable() {
        return true;
    }

    @CliCommand(value = "stock show", help = "Show stock for a product")
    public String show(
            @CliOption(key = { "sku" }, mandatory = true,
                    help = "Product SKU") String sku) {
        return "Stock for " + sku;
    }
}
```

When encountering `CommandMarker`, `@CliCommand`, `@CliOption`, or `@CliAvailabilityIndicator`, check whether the example actually targets Spring Shell 1.x. This is a legacy model; you cannot keep those imports and merely bump the dependency version to 2.x, 3.x, or 4.x.

### Spring Shell 2.x: Standard API with ShellComponent and ShellMethod

Spring Shell 2 was a major rewrite using JLine 3, a new module organization, and tighter Spring Boot integration. The recommended command model shifted to annotations in the `org.springframework.shell.standard` package:

- `@ShellComponent` marks a class containing commands.
- `@ShellMethod` marks a command method and provides description, command name, or aliases.
- `@ShellOption` describes options and parameter default values.
- `@ShellMethodAvailability` pairs with `Availability` to represent availability state.

Example following Spring Shell 2.x's standard API:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class StockCommands {

    @ShellMethod(value = "Show stock for a product", key = "stock show")
    public String show(
            @ShellOption(value = "--sku") String sku) {
        return "Stock for " + sku;
    }
}
```

In this generation, the command class does not implement `CommandMarker` as in the 1.x example. `@CliCommand`, `@CliOption`, and `@CliAvailabilityIndicator` are no longer the standard command declaration model either. Read 1.x examples as historical reference or conceptual inspiration, and rewrite commands using the standard API if your project uses 2.x.

Spring Shell 2.1 further refactored internals and introduced `CommandRegistration` as a Java API for declaring commands. The 2.1 release blog noted that the existing annotation model remained compatible through that change. Thus, when reading 2.1 code, you may encounter both the standard annotation API and builder-based command registration.

### Spring Shell 3.x: Transition Period Toward the New Annotation Model

In 3.x, you must distinguish two annotation models. The 3.1.x documentation refers to `@ShellComponent`, `@ShellMethod`, and `@ShellOption` as the *legacy annotation model*. The new model uses `@Command` and `@Option`, while also supporting programmatic registration with `CommandRegistration`.

In 3.1.x releases, the new model's packages look like:

```java
org.springframework.shell.command.annotation.Command
org.springframework.shell.command.annotation.Option
org.springframework.shell.command.annotation.EnableCommand
org.springframework.shell.command.annotation.CommandScan
org.springframework.shell.command.CommandRegistration
```

Example declaring a command with the new model in Spring Shell 3.1.x:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

public class StockCommands {

    @Command(command = "stock show", description = "Show stock for a product")
    public String show(@Option(longNames = "sku") String sku) {
        return "Stock for " + sku;
    }
}
```

The command class must also be registered via an appropriate mechanism, such as `@EnableCommand` or `@CommandScan`. When reading 3.x documentation, check the *Reading Docs* or *Registration* section to verify whether an example uses the legacy annotation model, the new annotation model, or the programmatic model. Two snippets running on the same version line do not necessarily use the same set of annotations.

### Spring Shell 4.x: New Model and Core Package

Spring Shell 4 removes the legacy annotation model that was deprecated in 3.x. `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related annotations are no longer provided. The new model uses annotations in the `org.springframework.shell.core.command.annotation` package of the `spring-shell-core` module:

- `@Command` marks a command method.
- `@Option` describes a named option parameter.
- `@Argument` describes a positional parameter; `@Arguments` accepts a collection of arguments.
- `@CommandGroup` groups commands sharing a common prefix.
- `@EnableCommand` enables command registration in configurations not using Spring Boot.

Spring Shell 4 is built on Spring Framework 7; when used with Spring Boot, it requires Spring Boot 4 or higher. Check platform requirements before bumping dependencies, because changing only the Spring Shell version may not be enough for the project to start.

Example using Spring Shell 4's new model:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class StockCommands {

    @Command(name = "stock show", description = "Show stock for a product")
    public String show(
            @Argument(index = 0, description = "Product SKU") String sku,
            @Option(longName = "warehouse", description = "Warehouse code") String warehouse) {
        return "Stock for " + sku + " at " + warehouse;
    }
}
```

In Spring Boot applications, command scanning is enabled automatically under Spring Shell 4's configuration; adding `@CommandScan` is unnecessary. When not using Spring Boot, use `@EnableCommand` to enable command registration. This is an important difference when an older example compiles yet commands do not appear in `help`.

Several attributes and grouping mechanisms also changed between 3.x and 4.x. The `command` attribute of `@Command` in 3.x was renamed to `name` in 4.x. Whereas 3.x placed `@Command` at the class level to set a command prefix or group, 4.x uses `@CommandGroup` at the class level and keeps `@Command` on individual methods.

## 3. Quick Annotation and Package Identification Table

| Generation | Clues in Code | Typical Packages | How to Handle on a Newer Generation Project |
|---|---|---|---|
| 1.x | `CommandMarker`, `@CliCommand`, `@CliOption`, `@CliAvailabilityIndicator` | `org.springframework.shell.core`, `org.springframework.shell.core.annotation` | Migrate to the command model of 2.x or newer |
| 2.x | `@ShellComponent`, `@ShellMethod`, `@ShellOption`, `@ShellMethodAvailability` | `org.springframework.shell.standard`; `Availability` is in `org.springframework.shell` | On 3.x, the legacy model works during transition; prefer the new model if your project adopted it |
| 3.1.x | `@Command(command = ...)`, `@Option(longNames = ...)`, `CommandRegistration` | `org.springframework.shell.command.annotation`, `org.springframework.shell.command` | Cross-check signatures and packages against 4.x APIs; do not just swap package prefixes |
| 4.x | `@Command(name = ...)`, `@Option`, `@Argument`, `@CommandGroup` | `org.springframework.shell.core.command.annotation` | Use 4.x APIs and matching modules; legacy annotations have been removed |

These are key identification landmarks, not a rule that every patch version in the same line shares identical APIs. Whenever you need certainty about a specific class or method, open the Javadoc for the exact version in use.

## 4. Notable Package and Module Changes in Spring Shell 4

Beyond the annotation model, Spring Shell 4 reorganized packages and artifacts. Some older examples may reference the right feature under the wrong package or miss a required module.

| Component in 3.x | Change in 4.x | What to Check |
|---|---|---|
| APIs in `org.springframework.shell` of `spring-shell-core` | Moved under `org.springframework.shell.core` | Verify the new package of specific core classes, such as `ShellRunner` |
| APIs in `org.springframework.shell.standard` of `spring-shell-standard` | Moved into `org.springframework.shell.core` inside `spring-shell-core` | Several legacy annotations were removed; do not assume a simple import change suffices |
| `org.springframework.shell.table` in `spring-shell-table` | Moved to `org.springframework.shell.jline.tui.table` in `spring-shell-jline` | Add the JLine module when using tables and JLine-dependent features |
| `spring-shell-autoconfigure` | Renamed to `spring-shell-core-autoconfigure` | Update dependencies if declaring this artifact directly |
| `spring-shell-standard`, `spring-shell-standard-commands` | Merged into `spring-shell-core` | Remove old dependencies per the migration guide and check the dependency tree |
| `spring-shell-table` | Merged into `spring-shell-jline` | Only include the JLine module when the application uses that feature |

In 4.x, `spring-shell-core` no longer depends on Spring Boot or JLine. If using Spring Boot, add `spring-shell-core-autoconfigure` or an appropriate starter. If you need a JLine-based console, declare `spring-shell-jline`. Do not re-add the `spring-shell-standard` module just to look for `@ShellMethod`, because that annotation was removed in 4.x.

Several APIs were also renamed or removed:

| Old API | Change in 4.x |
|---|---|
| `EnumValueProvider` | Renamed to `EnumCompletionProvider` |
| `FileValueProvider` | Renamed to `FileNameCompletionProvider` |
| `CommandExceptionResolver` | Replaced by `ExitStatusExceptionMapper`; the exception handling contract also changed |
| `CommandHandlingResult` and related 3.x exit-code APIs | Use `ExitStatus` under the new model |
| `CommandRegistration` and 3.x `CommandCatalog` registration | Programmatic model redesigned around `Command.Builder` and `CommandRegistry` |
| `InteractionMode` | Removed; interactive mode is decided when starting the shell |
| `@OptionValues` | Removed; completion is configured via `CompletionProvider` at the command level |
| Built-in `stacktrace` command | Removed; use debug mode to display stack traces |
| Built-in `completion` command | Removed; configure completion for shells such as Bash or Zsh |

Legacy test APIs such as `ShellWriteSequence`, `ShellTypeExcludeFilter`, `SpringShellTestProperties`, `@AutoConfigureShell`, and `@AutoConfigureShellTestClient` were also removed per the 4.x migration guide. When encountering them in test examples, consult the current test API rather than merely adjusting imports.

## 5. Example: Migrating the Same Command Across Generations

Suppose you need to declare a command that displays stock. The following four snippets illustrate how to think about the same capability across API generations; they are version-specific examples and cannot have imports or annotations mixed across snippets.

**1.x Generation**

```java
@Component
public class StockCommands implements CommandMarker {

    @CliCommand(value = "stock show", help = "Show stock")
    public String show(
            @CliOption(key = { "sku" }, mandatory = true) String sku) {
        return "Stock for " + sku;
    }
}
```

**2.x Generation**

```java
@ShellComponent
public class StockCommands {

    @ShellMethod(value = "Show stock", key = "stock show")
    public String show(@ShellOption(value = "--sku") String sku) {
        return "Stock for " + sku;
    }
}
```

**3.1.x New Annotation Model**

```java
@Command(command = "stock show", description = "Show stock")
public String show(@Option(longNames = "sku") String sku) {
    return "Stock for " + sku;
}
```

**4.x Annotation Model**

```java
@Command(name = "stock show", description = "Show stock")
public String show(@Argument(index = 0, description = "Product SKU") String sku) {
    return "Stock for " + sku;
}
```

Key differences to note are that `CommandMarker` disappears once you leave the 1.x model; `@ShellComponent` and `@ShellMethod` belong to the standard/legacy model; the new 3.x model uses `command` and `longNames`; and 4.x uses `name`, `longName`/`shortName` for options, and a dedicated annotation for arguments. In 4.x, programmatic command registration also shifts from `CommandRegistration`/`CommandCatalog` to `Command.Builder`/`CommandRegistry`. During an actual migration, verify command registration setup, validation, default values, completion, and return values as well.

## 6. Determining the Actual Version Used by Your Project

Do not pick documentation based on a Spring Boot version remembered from a blog post. Spring Boot and Spring Shell are compatibility-paired, yet the two projects do not share identical version numbers. Inspect the dependencies resolved by your build tool.

### With Maven

Look up starter, BOM, and version declarations in `pom.xml`. Then run:

```bash
mvn dependency:tree -Dincludes=org.springframework.shell
```

This command reveals which Spring Shell artifacts are actually present in the dependency graph, including transitive dependencies. If the project uses a BOM, check the version managed by the BOM instead of looking only at unversioned dependency entries.

### With Gradle

Inspect `dependencies`, version catalogs, and dependency management in your build files. Then run:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

You can narrow the output by checking a specific dependency or using `dependencyInsight` to learn which component chose the final version and why.

### Inspecting JAR Contents

Once you know the resolved JAR, you can list the classes inside it to confirm the actual package. For example, in an environment with a JDK:

```bash
jar tf path/to/spring-shell-core.jar
```

Find the class you want to inspect in the output, then use `javap` to examine public signatures if needed:

```bash
javap -classpath path/to/spring-shell-core.jar \
  org.springframework.shell.core.ShellRunner
```

The JAR path and class name must come from your project's resolved dependencies. The example above only illustrates the verification technique; the `ShellRunner` package must be cross-checked against your exact Spring Shell branch.

## 7. Troubleshooting Workflow When an Old Example Fails to Compile

Follow these steps in order to isolate the cause:

1. **Record the target version.** Identify the Spring Shell version in the dependency graph, not just a version written in a single file or tutorial.
2. **Identify the API generation.** Inspect imports and annotations: `@CliCommand` usually points to 1.x; `@ShellMethod` points to the standard/legacy model; for `@Command`, check package and attributes to distinguish 3.x from 4.x.
3. **Open version-matched documentation.** Use the reference documentation, Javadoc, and migration guide for the exact branch. Do not copy an example from `current` or `SNAPSHOT` into a project using an older release.
4. **Classify the error.** Determine whether the type was deprecated, removed, renamed, moved to another package, moved to another module, or changed contract.
5. **Pick a migration path.** Use the official replacement API when available. For removed APIs, move to the new model; do not re-add old artifacts if they are incompatible with the platform baseline.
6. **Verify command registration.** If the code compiles yet commands do not appear, check `@EnableCommand` or `@CommandScan` in 3.x, or Spring Boot auto-scanning rules in 4.x.
7. **Build and test behavior.** Confirm the command appears in `help`, parameters bind properly, validation and completion work, and output and exit codes fit interactive or script execution.

Common errors can be interpreted as follows:

| Symptom | Possibilities to Check |
|---|---|
| `package org.springframework.shell.core.annotation does not exist` | The example uses the 1.x API while the project uses a newer branch |
| `cannot find symbol: ShellMethod` in a 4.x project | Legacy annotations were removed; migrate to `@Command` and 4.x parameter annotations |
| `package org.springframework.shell.standard does not exist` | May be missing a module in 3.x or reading 3.x code in a 4.x project; check package moves and API removals separately |
| `NoClassDefFoundError` at runtime | Check for missing artifacts, version conflicts, or module/dependency changes |
| App starts yet commands do not appear | Check the annotation model and version-specific registration/scanning mechanism |
| `stacktrace` or `completion` not found | Both built-in commands were removed in 4.x |

## 8. Mistakes to Avoid

- **Only fixing import lines.** An API might have moved packages, or it might have been removed or changed contract. Always verify class names, signatures, and migration guides.
- **Mixing two annotation models.** In 3.x, legacy annotations and the new annotation model coexist. Choose one consistent model per command and register it appropriately.
- **Adding old dependencies to fix compile errors.** Pulling 1.x or 2.x modules into a 4.x project can create conflicts and will not restore removed APIs.
- **Using `current` docs for older projects.** `current` changes over time; open Javadoc and reference documentation pinned to your specific version.
- **Equating Spring Boot and Spring Shell versions.** Check the compatibility matrix and platform requirements in Spring Shell's release documentation.
- **Testing only compilation.** A command may still fail to be scanned, fail to appear in `help`, bind parameters incorrectly, or behave differently when run in scripts.

## 9. Conclusion

When reading older Spring Shell examples, annotations and packages are clues for identifying the API generation, while the dependency graph reveals the actual version your project uses. Spring Shell 1.x used `CommandMarker` and the `@Cli*` family; 2.x moved to the standard API with `@ShellComponent` and `@ShellMethod`; 3.x added the `@Command` model while keeping the legacy model; 4.x removed the legacy model, moved core packages, and reorganized modules.

Clearly distinguish deprecated, removed, renamed, moved-package, and moved-module APIs. Once you identify the exact type of change, use the version-matched migration guide and Javadoc to migrate, and verify both command registration and runtime behavior.

## References

- [Spring Shell 1.2.0 Reference Documentation](https://docs.spring.io/spring-shell/docs/1.2.0.RELEASE/reference/pdf/spring-shell-reference.pdf) — `CommandMarker`, `@CliCommand`, `@CliOption`, and `@CliAvailabilityIndicator` model.
- [Spring Shell 2.0 Reference Documentation](https://docs.spring.io/spring-shell/docs/2.0.0.RELEASE/reference/htmlsingle/) — standard API with `@ShellComponent`, `@ShellMethod`, and `@ShellOption`.
- [Spring Shell 2.1.0 release announcement](https://spring.io/blog/2022/07/25/spring-shell-2-1-0-is-now-available/) — `CommandRegistration`, internal refactoring, and existing annotation compatibility.
- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — distinguishing the legacy annotation model, new annotation model, and programmatic model.
- [Spring Shell 4.x Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — removed APIs, moved packages/modules, renamed APIs, and behavior changes.
- [Spring Shell 4.x command annotation package](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/package-summary.html) — list of new annotations such as `@Command`, `@Option`, `@Argument`, `@Arguments`, and `@CommandGroup`.
