# Using the Right Annotation Name with the Wrong Package or Generation

Spring Shell has multiple annotation generations coexisting in certain versions. As a result, an import with a familiar name can still point to a different API. For example, Spring Shell 3.3 includes `@Command` in `org.springframework.shell.command.annotation`, alongside the older `@ShellComponent`, `@ShellMethod`, and `@ShellOption` annotations in `org.springframework.shell.standard`. Spring Shell 4 moved the newer annotation model to `org.springframework.shell.core.command.annotation` and removed the legacy `@Shell...` annotations.

Errors usually surface in two ways: code fails to compile because an annotation or attribute does not exist; or code compiles, yet the command does not appear in `help` because the annotation belongs to a different registration model. The proper way to diagnose is to identify the actual Spring Shell version, check the annotation's fully qualified name, and then inspect the command registration mechanism.

This guide focuses on Spring Shell 3.3.x and 4.0.x. Each example must be used with its corresponding library generation.

## 1. Identify the Spring Shell Version Before Fixing Imports

Do not infer the version from starter names or the Spring Boot version in the build file. Versions can be overridden by a BOM, dependency management, or a transitive dependency. Inspect the actual version resolved by your build tool.

With Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell
```

On Windows:

```powershell
.\mvnw.cmd dependency:tree -Dincludes=org.springframework.shell
```

With Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-shell-core \
  --configuration runtimeClasspath
```

On Windows:

```powershell
.\gradlew.bat dependencyInsight --dependency spring-shell-core --configuration runtimeClasspath
```

Check every resolved Spring Shell module. All Spring Shell modules should belong to the same version line; avoid ending up with `spring-shell-core` at 4.x while another module remains on 3.x.

Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4+ when using Spring Boot integration. If your project is still on Spring Boot 3, use a compatible Spring Shell 3.x line or plan a platform upgrade before migrating annotations to 4.x.

## 2. Package and Annotation Map by Generation

Two distinct annotation models exist in Spring Shell 3.3. In Spring Shell 4, the newer annotation model is retained with updated packages and attributes.

| Generation | Command Annotation | Parameter Annotation | Main Package | Status |
|---|---|---|---|---|
| Spring Shell 3.3 — legacy | `@ShellComponent`, `@ShellMethod` | `@ShellOption` | `org.springframework.shell.standard` | Usable in 3.x, deprecated during transition |
| Spring Shell 3.3 — new model | `@Command` | `@Option` | `org.springframework.shell.command.annotation` | Newer model, requires explicit command registration |
| Spring Shell 4.x | `@Command`, `@CommandGroup` | `@Option`, `@Argument`, `@Arguments` | `org.springframework.shell.core.command.annotation` | Current annotation model |

The following names are not interchangeable merely because they convey similar concepts:

- `@ShellMethod` and `@Command` are two different annotations.
- `@ShellOption` and `@Option` are two different annotations.
- `org.springframework.shell.command.annotation.Command` is the package of the new model in Spring Shell 3.3.
- `org.springframework.shell.core.command.annotation.Command` is the package of the new model in Spring Shell 4.

When the IDE auto-imports an annotation, read the full package rather than looking only at the short name on the code line.

## 3. Spring Shell 3.3 Has Two Annotation Models

### 3.1. Legacy Model: ShellComponent, ShellMethod, and ShellOption

This model uses annotations in `org.springframework.shell.standard`.

Example:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class LegacyCatalogCommands {

    @ShellMethod(
        key = "catalog-show",
        value = "Display details of a catalog item."
    )
    public String show(
            @ShellOption(value = "--id") String id) {
        return "Catalog item: " + id;
    }
}
```

Registration rules for the legacy model:

- The class must carry `@ShellComponent`.
- The command method must carry `@ShellMethod`.
- Parameters customize binding using `@ShellOption`.
- `@ShellComponent` is a stereotype meta-annotated with `@Component`, which also restricts which beans are evaluated as command targets.

Simply adding `@ShellMethod` to a plain `@Component` class may fail to register it, because the legacy registrar looks for beans marked with `@ShellComponent`.

### 3.2. New Model: Command and Option

Spring Shell 3.3 also includes the new annotation model. Its package is `org.springframework.shell.command.annotation`.

Example using a class-level command prefix:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@Command(command = "catalog")
public class CatalogCommands {

    @Command(command = "show")
    public String show(
            @Option(longNames = "id", required = true) String id) {
        return "Catalog item: " + id;
    }
}
```

In Spring Shell 3.3:

- `@Command` can be placed on a class or a method.
- The command name attribute is `command`.
- `@Command` at the class level can provide a prefix and shared settings for method commands.
- `@Option` is placed on parameters and uses `longNames` or `shortNames`.
- Placing `@Command` alone does not automatically register command targets.

Registration must be enabled via `@EnableCommand` or `@CommandScan`. Example registering a specific class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.EnableCommand;

@Configuration
@EnableCommand(CatalogCommands.class)
public class ShellCommandConfiguration {
}
```

Or scanning a package:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.CommandScan;

@Configuration
@CommandScan(basePackages = "com.example.catalog.shell")
public class ShellCommandConfiguration {
}
```

`@ComponentScan` and `@CommandScan` solve two different tasks. `@ComponentScan` finds Spring beans; `@CommandScan` discovers command targets for the new annotation model. Do not assume one annotation replaces the other.

## 4. Spring Shell 4 Changes Packages and Declaration Rules

In Spring Shell 4, the new annotation model moved to `org.springframework.shell.core.command.annotation`.

Example:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class CatalogCommands {

    @Command(name = "catalog show")
    public String show(
            @Option(longName = "id", shortName = 'i', required = true)
            String id) {
        return "Catalog item: " + id;
    }
}
```

Differences from the new model in 3.3:

- The `Command` import moved from `org.springframework.shell.command.annotation` to `org.springframework.shell.core.command.annotation`.
- `@Command` is placed only on methods; do not place `@Command` on a class as a prefix.
- The `command` attribute changed to `name`.
- `@Option` uses singular `longName` and `shortName`; do not use `longNames` or `shortNames`.
- The class containing command methods must be a Spring bean, such as `@Component` or `@Service`.

If you need to group commands with a class-level prefix, Spring Shell 4.0.2+ provides `@CommandGroup`:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(
    prefix = "catalog",
    name = "Catalog commands"
)
public class CatalogCommands {

    @Command(name = "show", description = "Display a catalog item.")
    public String show(
            @Option(longName = "id", required = true) String id) {
        return "Catalog item: " + id;
    }
}
```

When running the command, its full name is `catalog show`. `@CommandGroup` takes over the command grouping and prefix role previously handled by class-level `@Command` in 3.x.

### 4.1. Command Registration in Spring Shell 4

When using Spring Boot, Spring Shell 4 enables command scanning automatically. The command class must still be a Spring bean and not excluded from component scanning.

When not using Spring Boot, enable registration with `@EnableCommand`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.annotation.EnableCommand;

@Configuration
@EnableCommand(CatalogCommands.class)
public class ShellCommandConfiguration {
}
```

`@CommandScan` from the 3.x model was removed in Spring Shell 4. Do not copy scan configuration verbatim from a 3.3 project into a 4 project without checking the API.

## 5. Converting Commonly Confused Attributes

The following table helps identify errors when the annotation name is right but an attribute no longer exists:

| Spring Shell 3.3 — new model | Spring Shell 4.x | Notes |
|---|---|---|
| `@Command(command = "catalog show")` | `@Command(name = "catalog show")` | Change `command` to `name` |
| `@Command` on class to set prefix | `@CommandGroup(prefix = "catalog")` | 4.x `@Command` is method-only |
| `@Option(longNames = "id")` | `@Option(longName = "id")` | 4.x takes a single long name |
| `@Option(shortNames = 'i')` | `@Option(shortName = 'i')` | 4.x takes a single short name |
| `@Option(longNames = {"id", "item"})` | Pick one `longName` | Each 4.x option has only one long name |
| `@CommandScan` | Not used in Boot 4 | Boot enables scanning automatically; non-Boot uses `@EnableCommand` |

The 3.3 legacy model has its own attribute table:

| Legacy Annotation | Common Attributes |
|---|---|
| `@ShellMethod` | `key`, `value`, `group`, `prefix` |
| `@ShellOption` | `value`, `defaultValue`, `arity`, `help` |
| `@ShellComponent` | `value` |

Do not rename attributes by intuition. For example, `key` on `@ShellMethod` is not `name` on `@Command`; they belong to two different APIs processed by two different registrars.

## 6. Why Correct Annotation Names Still Leave Commands Missing

Runtime failures are rarely due to Java syntax. Usually the class or method has not been discovered by the registrar of the active model.

### Case A: Using the 3.3 New Model Without EnableCommand or CommandScan

The code compiles, but `help` does not list the command. Check that configuration includes one of these annotations:

```java
@EnableCommand(CatalogCommands.class)
```

or:

```java
@CommandScan(basePackages = "com.example.catalog.shell")
```

If using Spring Boot 3.x with the 3.3 new model, declaring registration per the Spring Shell 3.3 documentation is still required.

### Case B: Using ShellMethod on a Class with Only Component

In the legacy model, the class needs `@ShellComponent`. Plain `@Component` does not satisfy legacy command target discovery.

### Case C: Using 4.x Command on a Non-Spring Bean Class

In Spring Shell 4, `@Command` methods must reside inside a class registered in the ApplicationContext. Check `@Component`, `@Service`, or an equivalent bean declaration, and confirm the class's package falls within component scanning.

### Case D: Component Scan Excludes the Wrong Package

If the project uses `@ComponentScan` with `excludeFilters`, check whether the package holding command classes is excluded. A class excluded from the ApplicationContext cannot become a command target in the 4.x model.

### Case E: Mixing Two Annotation Models

For example, do not combine `@ShellComponent` on the class with `@Command` on the method expecting two registrars to cooperate automatically. Pick one model for that command group:

- Legacy 3.3: `@ShellComponent` + `@ShellMethod` + `@ShellOption`.
- New model 3.3: `@Command` + `@Option` + `@EnableCommand` or `@CommandScan`.
- Spring Shell 4: `@Component` + `@Command` + `@Option`, using `@CommandGroup` when a class-level prefix is needed.

## 7. Diagnosing by Error Message

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `package ... does not exist` | Dependency does not contain the imported generation's package | Check resolved version and starter/module |
| `cannot find symbol: ShellComponent` | Using Spring Shell 4, where legacy annotations were removed | Migrate to `@Component` and `@Command` |
| `cannot find symbol: command()` | Imported 4.x `@Command` but used 3.3 attribute | Change to `name` |
| `cannot find symbol: name()` | Imported 3.3 `@Command` but wrote 4.x syntax | Use `command` or upgrade API/dependencies consistently |
| `cannot find symbol: longNames()` | Using 4.x `@Option` but wrote 3.3 attribute | Change to `longName` |
| `cannot find symbol: longName()` | Using 3.3 `@Option` but wrote 4.x attribute | Use `longNames` |
| `annotation type not applicable to this kind of declaration` | Annotation placed on a class or method unsupported by that API generation | Check `@Target` in Javadoc for the exact version |
| Build succeeds but `help` misses the command | Wrong registrar, class is not a bean, or package excluded from scan | Check the model-specific registration mechanism |
| Duplicate command names or wrong option binding | Two models or two registrars registering the same command | Find duplicate annotations and keep one consistent style |

Compiler messages usually point directly to a wrong attribute name or annotation type. For runtime failures, verify command registration and Spring beans before renaming methods.

## 8. IDE Import Verification Workflow

When the IDE inserts imports automatically, check in order:

1. Place the cursor on `@Command`, `@Option`, or `@ShellMethod`.
2. Trigger Go to Declaration/Go to Definition.
3. Read the full package of the opened annotation.
4. Confirm the Javadoc matches the resolved dependency version.
5. Compare annotation attributes against the Javadoc for that exact package.
6. Remove wrong imports and add explicit imports for the right generation.
7. Rebuild the project to catch any remaining compilation errors.

Do not rely on the class name shown in autocomplete. An IDE can suggest an annotation with the same name from another module on the classpath.

Avoid wildcard imports for annotation packages when a project includes multiple libraries defining `@Command`, `@Option`, or `@Argument`. Explicit imports let reviewers immediately see which API is in use.

## 9. Dependency and Classpath Verification Workflow

If the package matches the documentation yet the compiler still cannot find it, inspect the classpath.

With Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell
./mvnw -q -DskipTests compile
```

With Gradle:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew compileJava
```

Points to verify:

- The Spring Shell starter or module is in the dependency graph.
- All Spring Shell modules share the same version.
- No BOM/parent overrides versions unexpectedly.
- The IDE has refreshed Maven/Gradle after editing build files.
- No manually added legacy dependency introduces packages from two generations at once.
- Spring Boot and Spring Shell belong to compatible release lines.

If `dependency:tree` or `dependencyInsight` shows multiple versions, fix dependency management first before changing imports. Changing imports while the classpath still mixes versions usually just surfaces a different error.

## 10. Migrating a Legacy 3.3 Command to the New Model

Legacy example:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class LegacyCatalogCommands {

    @ShellMethod(
        key = "catalog-show",
        value = "Display a catalog item."
    )
    public String show(
            @ShellOption(value = "--id") String id) {
        return "Catalog item: " + id;
    }
}
```

Migrated to the new annotation model in Spring Shell 3.3:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@Command(command = "catalog")
public class CatalogCommands {

    @Command(command = "show")
    public String show(
            @Option(longNames = "id", required = true) String id) {
        return "Catalog item: " + id;
    }
}
```

After migrating, add `@EnableCommand(CatalogCommands.class)` or `@CommandScan(...)` to your 3.3 configuration. The new command is named `catalog show`; update scripts, documentation, and tests if the previous command key was `catalog-show`.

Migrated to Spring Shell 4:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(prefix = "catalog", name = "Catalog commands")
public class CatalogCommands {

    @Command(name = "show", description = "Display a catalog item.")
    public String show(
            @Option(longName = "id", required = true) String id) {
        return "Catalog item: " + id;
    }
}
```

When migrating to 4.x, also upgrade Spring Boot to 4+ and review dependencies/modules per the migration guide. Do not merely swap imports while keeping the entire 3.3 configuration intact.

## 11. Post-Fix Verification

After a successful build, confirm the command is actually registered:

1. Start the application with the target configuration.
2. Run `help` and locate the new command.
3. Run the command with valid arguments.
4. Run the command missing required arguments to verify validation messages.
5. Run the command with both long and short options if declared.
6. Check aliases or prefixes if the command is grouped.
7. Run existing command registration tests.

Example using the command from the previous section:

```text
help
catalog show --id=42
catalog show -i 42
```

If the command does not appear in `help`, revisit the registrar and bean discovery. If the command appears in `help` but option parsing fails, inspect parameter annotations and option names.

## 12. Key Changes to Watch When Upgrading to Spring Shell 4

Beyond annotation packages, migrating from 3.x to 4.x introduces other changes affecting command registration:

- Spring Shell 4 is based on Spring Framework 7 and Spring Boot 4+.
- `spring-shell-standard` and `spring-shell-standard-commands` were merged into `spring-shell-core`.
- Legacy annotations `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related annotations were removed.
- The new annotation model package moved to `org.springframework.shell.core.command.annotation`.
- `@Command` applies only to methods; use `@CommandGroup` to group commands under a prefix starting in Spring Shell 4.0.2+.
- `@Command(command = ...)` changed to `@Command(name = ...)`.
- `@Option(longNames = ..., shortNames = ...)` changed to `@Option(longName = ..., shortName = ...)`.
- When using Spring Boot, command scanning is enabled automatically; `@CommandScan` was removed. For non-Boot applications, `@EnableCommand` is still used.
- Legacy test APIs such as `ShellWriteSequence` and several test annotations also changed or were removed; update tests to the corresponding APIs.

Read the migration guide for your exact target version before converting an entire project. Never mix 3.x dependencies with 4.x APIs in the same source set.

## 13. Common Mistakes and How to Avoid Them

**Looking only at the annotation name while ignoring the package.** `@Command` lives in different packages in 3.3 and 4.x. Always inspect full imports.

**Assuming Spring Shell 3.3 has only one annotation set.** 3.3 includes both the legacy `@Shell...` model and the new `@Command`/`@Option` model. Choose one model explicitly.

**Using `@Component` instead of `@ShellComponent` in the legacy model.** The legacy registrar looks for beans annotated with `@ShellComponent`. If moving to `@Component`, migrate fully to the new model and appropriate registration configuration.

**Forgetting `@EnableCommand` or `@CommandScan` in 3.3.** The new model does not self-register simply because a method has `@Command`.

**Keeping class-level `@Command` when upgrading to 4.x.** 4.x `@Command` is method-only. Use `@CommandGroup` for prefixes and group names.

**Keeping plural attributes on `@Option`.** `longNames` and `shortNames` are 3.3 APIs; Spring Shell 4 uses `longName` and `shortName`.

**Changing `command` to `name` while forgetting to change the package.** Both must move together: 4.x dependencies and 4.x imports.

**Using `@CommandScan` in Spring Shell 4.** This annotation was removed. Spring Boot scans automatically; non-Boot uses `@EnableCommand`.

**Assuming a green build means the command is registered.** Compilation only verifies types and annotations exist. Run `help` and invoke the actual command.

**Running the IDE with a stale classpath.** After changing BOMs or dependencies, refresh the build model and run compilation from the command line to compare.

## 14. Diagnostic Checklist

- [ ] Identified the actual Spring Shell version from the dependency graph.
- [ ] Confirmed the Spring Boot version is compatible with the Spring Shell line.
- [ ] Checked the fully qualified name of every annotation.
- [ ] Distinguished between the legacy model and the new annotation model in Spring Shell 3.3.
- [ ] Avoided mixing `@ShellComponent/@ShellMethod/@ShellOption` with `@Command/@Option`.
- [ ] Enabled `@EnableCommand` or `@CommandScan` in the 3.3 modern model.
- [ ] Placed command methods inside Spring beans in 4.x.
- [ ] Used `@CommandGroup` instead of class-level prefix when needed on 4.0.2+.
- [ ] Changed `command` to `name` when migrating `@Command` from 3.3 to 4.x.
- [ ] Changed `longNames/shortNames` to `longName/shortName` when migrating `@Option`.
- [ ] Removed all legacy annotations eliminated in 4.x.
- [ ] Refreshed the dependency model after editing build files.
- [ ] Rebuilt and verified `help`.
- [ ] Invoked the command with both valid and invalid inputs.
- [ ] Updated tests, scripts, and docs after changing command keys or prefixes.

## 15. Official References

- [Spring Shell 3.3 — Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html): rules for using `@ShellComponent`, `@ShellMethod`, and legacy command registration.
- [Spring Shell 3.3 — Annotation Model](https://docs.spring.io/spring-shell/reference/3.3-SNAPSHOT/commands/registration/annotation.html): the `@Command` model, class-level prefixes, and registration via `@EnableCommand` or `@CommandScan`.
- [Spring Shell 3.3 API — Package org.springframework.shell.standard](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/package-summary.html): list of legacy annotations.
- [Spring Shell 3.3 API — Command](https://docs.spring.io/spring-shell/docs/3.3.x/api/org/springframework/shell/command/annotation/Command.html) and [Option](https://docs.spring.io/spring-shell/docs/3.3.x/api/org/springframework/shell/command/annotation/Option.html): package and attributes of the new annotation model in 3.3.
- [Spring Shell 3.3 API — CommandScan](https://docs.spring.io/spring-shell/docs/3.3.x/api/org/springframework/shell/command/annotation/CommandScan.html) and [EnableCommand](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/annotation/EnableCommand.html): how to enable command registration.
- [Spring Shell 4 — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): removed legacy annotations, new packages, attribute changes, command grouping, and command scanning.
- [Spring Shell 4 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html), [Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html), and [CommandGroup](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html): annotation API in Spring Shell 4.

When an annotation has the right name yet the compiler or shell still reports errors, verify the dependency version, full package, annotation attributes, and active registrar. Only once all four align with the same API generation should you move on to debugging command logic.
