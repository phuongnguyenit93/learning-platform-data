# Commands Not Discovered Due to Package, Bean, or Missing Registration Configuration

A Spring Shell command may be syntactically valid yet not appear in `help`, fail to resolve by name in the shell, or return a command-not-found error. The cause usually lies in one of three layers: the class containing the command is not created as a Spring bean, its package falls outside the scan scope, or the application has not enabled the proper command registration mechanism for the Spring Shell version in use.

When diagnosing, determine accurately whether the application uses the Spring Shell 3.x legacy annotation model, the 3.x new annotation model, or Spring Shell 4.x. These three models follow different discovery rules. In particular, `@Command` in the 3.x annotation model requires explicit registration configuration; Spring Shell 4 uses automatic scanning in Spring Boot but still requires the command class to be Spring-managed and not excluded from component scanning.

## 1. Identifying the Exact Symptom

Common symptoms:

- The command does not appear in `help` or `commands` output.
- Typing the command name produces a command-not-found message.
- The application starts normally, but only built-in commands such as `help`, `quit`, or `version` are available.
- A command class can inject services in another test, yet when running the shell, the command is missing.
- The command works on a developer's machine but disappears under a different profile, module, or packaging configuration.
- A programmatic command is written as a method, but no corresponding `Command`/`CommandRegistration` bean exists in the application context.

First, distinguish between two situations:

| Situation | What to Check |
|---|---|
| Command is completely absent from help/registry | Package scanning, Spring bean creation, and command registration |
| Command appears in help but cannot run or is unavailable | Command name, availability provider, arguments/options, permissions, and execution errors |

Do not start by debugging parsers or options if the command has not even been registered yet.

## 2. Determining Version and Command Model

Spring Shell supports multiple ways of declaring commands. Check the resolved dependencies and actual imports in source code before changing annotations.

| Model | Class/method annotation | Registration configuration |
|---|---|---|
| Spring Shell 3.x legacy | `@ShellComponent` on class, `@ShellMethod` on method | Spring component scanning detects `@ShellComponent` |
| Spring Shell 3.x new annotation model | `@Command` on method, optionally `@Command` at class level | `@EnableCommand` or `@CommandScan`, even when using Spring Boot |
| Spring Shell 4.x with Spring Boot | `@Component`/`@Service` on class, `@Command` on method | Spring Boot auto-configuration enables command scanning automatically |
| Spring Shell 4.x without Spring Boot | Spring-managed command class, `@Command` on method | `@EnableCommand` on a configuration class |
| Programmatic registration | `Command` bean in 4.x or corresponding registration API in 3.x | Command bean/registration must be created in the application context |

Imports also differ:

```java
// Spring Shell 3.x new annotation model
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.EnableCommand;

// Spring Shell 4.x
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.EnableCommand;
```

For Spring Shell 3.x legacy, imports live under `org.springframework.shell.standard`, such as `ShellComponent` and `ShellMethod`. Do not mix annotations from one model with the registration configuration of another.

## 3. Checking Whether the Command Class Is a Spring Bean

With Spring Shell 4's new annotation model, the class containing `@Command` methods must be a Spring-managed bean. Use `@Component`, `@Service`, or another appropriate stereotype:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

    @Command(name = "project list", description = "List projects")
    public String list() {
        return "Project list";
    }
}
```

If the class is just a plain Java object, Spring does not create a bean and Spring Shell cannot find the command method in the application context.

Incorrect example:

```java
// No stereotype and not declared via @Bean.
public class ProjectCommands {

    @Command(name = "project list")
    public String list() {
        return "Project list";
    }
}
```

If you want to declare a command using `@Bean`, use the programmatic model with the `Command` type in Spring Shell 4 as shown in section 10. Do not create an annotated command object and assume that merely declaring it as a bean will automatically apply annotation discovery.

### Legacy 3.x Case

With Spring Shell 3.3 legacy annotations, the class needs `@ShellComponent` and the method needs `@ShellMethod`:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectCommands {

    @ShellMethod(key = "project-list", value = "List projects")
    public String list() {
        return "Project list";
    }
}
```

`@ShellComponent` is a stereotype meta-annotated with `@Component`, so it both marks the bean and narrows down which beans are inspected for shell commands. Placing `@ShellMethod` alone on a class not discovered by Spring is not enough.

## 4. Checking Whether the Package Is Covered by Component Scanning

`@SpringBootApplication` includes component scanning starting from the application class's package and descending into subpackages. If commands live outside this package tree, beans might not be created.

Example structure:

```text
com.acme.catalog
  CatalogApplication.java
  service/
  repository/

com.acme.cli.commands
  ProjectCommands.java
```

If `CatalogApplication` is in `com.acme.catalog`, the package `com.acme.cli.commands` is not a subpackage and will not be scanned automatically.

### Option 1: Place the Application Class in a Common Root Package

```text
com.acme
  CatalogApplication.java
  catalog/
  cli/commands/
```

This is usually the simplest structure when modules belong to the same application.

### Option 2: Declare Base Packages Explicitly

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.FilterType;

@SpringBootApplication
@ComponentScan(basePackages = {
        "com.acme.catalog",
        "com.acme.cli.commands"
})
public class CatalogApplication {
}
```

To avoid breakage when renaming packages during refactoring, you can use `basePackageClasses`:

```java
@SpringBootApplication
@ComponentScan(basePackageClasses = {
        CatalogApplication.class,
        ProjectCommands.class
})
public class CatalogApplication {
}
```

`basePackageClasses` derives packages from marker classes, making it safer than package name strings during package renames.

### Option 3: Import a Specific Command Class

When only a few classes reside outside component scanning, you can use `@Import` to bring them into the application context:

```java
import org.springframework.context.annotation.Import;

@SpringBootApplication
@Import(ProjectCommands.class)
public class CatalogApplication {
}
```

`ProjectCommands` still needs to be a valid class for Spring bean creation, and its constructor dependencies must be satisfied.

## 5. Checking Whether Component Scan Excludes the Command Package

A `@ComponentScan` configuration may specify `excludeFilters`. If a filter excludes the command package or stereotype, Spring will not create the bean even when the class sits under the root package.

Example to inspect:

```java
@ComponentScan(
        basePackages = "com.acme",
        excludeFilters = @ComponentScan.Filter(
                type = FilterType.REGEX,
                pattern = "com\\.acme\\.cli\\.commands\\..*"))
class ApplicationComponentScan {
}
```

The filter above excludes the command package from scanning. Remove the filter or narrow the pattern so command classes are discovered.

Audit the following configurations:

- `@ComponentScan` on the application class or configuration classes.
- `excludeFilters` excluding `@Component`, `@Service`, or command packages.
- `useDefaultFilters = false` causing default stereotypes to no longer be scanned.
- Separate scan configurations across modules for test and production.
- `@Profile`, `@ConditionalOnProperty`, `@ConditionalOnClass`, or other conditions preventing bean creation in the current profile.

If a command bean only disappears in one environment, compare active profiles and bean conditions before changing command code.

## 6. For the 3.x Annotation Model, Do Not Forget EnableCommand or CommandScan

This is a very common cause when using the new annotation model in Spring Shell 3.x: `@Command` only marks candidate methods, but by itself does not register target classes.

### Registering Classes Explicitly with `@EnableCommand`

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.EnableCommand;

@Configuration(proxyBeanMethods = false)
@EnableCommand(ProjectCommands.class)
public class ShellCommandConfiguration {
}
```

You can pass multiple classes:

```java
@EnableCommand({
        ProjectCommands.class,
        UserCommands.class,
        ReportCommands.class
})
@Configuration(proxyBeanMethods = false)
public class ShellCommandConfiguration {
}
```

Verify whether the command class is in that list. If you just created `BillingCommands` and forgot to add it to `@EnableCommand`, existing commands still work while the new one will not appear.

### Scanning a Package with `@CommandScan`

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.CommandScan;

@Configuration(proxyBeanMethods = false)
@CommandScan(basePackages = "com.acme.cli.commands")
public class ShellCommandConfiguration {
}
```

You can use `basePackageClasses` to avoid package name strings:

```java
@Configuration(proxyBeanMethods = false)
@CommandScan(basePackageClasses = ProjectCommands.class)
public class ShellCommandConfiguration {
}
```

If no package is declared explicitly, `@CommandScan` scans starting from the package of the annotated class. Placing the configuration class in too narrow a package can leave other command packages unscanned.

In the Spring Shell 3.x new annotation model, these configurations are still required even when the application uses Spring Boot. Do not confuse this with Spring Shell 4 behavior.

## 7. For Spring Shell 4, Check Configuration by Application Type

### Spring Boot Applications

Spring Shell 4 automatically enables command scanning via auto-configuration when using Spring Boot. You do not need to add `@EnableCommand` or `@CommandScan` solely to trigger scanning.

However, the command class must still be a Spring bean and covered by component scanning:

```java
@SpringBootApplication
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}

@Component
class ProjectCommands {
    @Command(name = "project list")
    public String list() {
        return "Project list";
    }
}
```

If the application only adds `spring-shell-core` without the corresponding auto-configuration module or starter, Boot auto-configuration might not load. Spring Shell 4 separates `spring-shell-core-autoconfigure` from core; inspect the dependency tree and ensure the Boot starter/module matches your version.

### Spring Framework Applications Without Spring Boot

For applications not using Boot, command discovery must be enabled explicitly:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.annotation.EnableCommand;

@Configuration(proxyBeanMethods = false)
@EnableCommand(ProjectCommands.class)
public class ShellCommandConfiguration {
}
```

Without `@EnableCommand`, `@Command` methods may exist on a valid class yet never be registered into the shell.

## 8. Do Not Mix Annotation Packages Across Versions

A project might compile thanks to leftover dependencies while using annotations from a package belonging to a different version than the runtime. Check imports in command classes and the dependency tree.

| Version | `@Command` Import |
|---|---|
| Spring Shell 3.x annotation model | `org.springframework.shell.command.annotation.Command` |
| Spring Shell 4.x | `org.springframework.shell.core.command.annotation.Command` |
| Spring Shell 3.x legacy | `org.springframework.shell.standard.ShellMethod` (does not use `@Command`) |

Spring Shell 4 removed the legacy annotations `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. When upgrading, migrate to the 4.x annotation model instead of keeping old imports and only swapping dependencies.

Inspect resolved dependencies:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell
```

Or with Gradle:

```bash
./gradlew dependencyInsight --dependency spring-shell --configuration runtimeClasspath
```

Make sure multiple Spring Shell major versions are not pulled in simultaneously via transitive dependencies or leftover module declarations.

## 9. Checking Whether the Bean Was Created Successfully

A command class can be within the scanned package yet still not appear if bean creation fails. Common causes:

- Constructor injection is missing a service/repository bean.
- A dependency is excluded from the active profile.
- `@ConditionalOnProperty` does not evaluate to true.
- The bean depends on a class absent from the runtime classpath.
- Two beans share the same name and conflict.
- A circular dependency prevents context initialization.

Look for startup errors such as `BeanCreationException`, `UnsatisfiedDependencyException`, `NoSuchBeanDefinitionException`, or condition failures. Do not ignore startup errors just because the application partially runs or shell logs appear.

You can verify the bean through `ApplicationContext` in a test:

```java
@SpringBootTest
class ProjectCommandBeanTests {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void commandClassIsRegisteredAsBean() {
        assertThat(applicationContext.getBeansOfType(ProjectCommands.class))
                .hasSize(1);
    }
}
```

If the assertion fails, focus on component scanning, stereotypes, profiles, and bean conditions. There is no need to investigate parsing or completion yet.

## 10. If Using Programmatic Registration, Verify Bean Registration

Not every application uses annotations. Spring Shell supports declaring commands programmatically.

In Spring Shell 4, declare a bean of type `Command`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration(proxyBeanMethods = false)
public class ProgrammaticCommands {

    @Bean
    Command pingCommand() {
        return Command.builder()
                .name("system ping")
                .execute(context ->
                        context.outputWriter().println("PONG"));
    }
}
```

Spring Shell 4 automatically loads `Command` beans from the application context into `CommandRegistry`. If the command does not appear, check whether the configuration class is imported/scanned and whether the factory method actually creates the bean.

In Spring Shell 3.x, the programmatic model uses the `CommandRegistration` and `CommandCatalog` APIs. Do not copy 4.x `Command.builder()` code into a 3.3 project; check the exact API for your 3.x version and make sure the registration/catalog customizer is declared as a bean.

## 11. Confirming the Command Exists in the Registry After Context Initialization

In Spring Shell 4, `CommandRegistry` holds all known commands. You can verify directly with an integration test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.shell.core.command.CommandRegistry;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ProjectCommandRegistrationTests {

    @Autowired
    CommandRegistry commandRegistry;

    @Test
    void projectListIsRegistered() {
        assertThat(commandRegistry.getCommandByName("project list"))
                .isNotNull();
    }
}
```

`CommandRegistry` also provides `getCommands()` and `getCommandsByPrefix(...)` to inspect the command list. Use registry tests to distinguish bean discovery failures from command execution errors.

If the bean class exists but `getCommandByName(...)` returns `null`, inspect method annotations, package imports, command scanning, and command registration creation errors. If the registry has the command but `help` does not display it as expected, check hidden/availability status and group/help customization.

In Spring Shell 3.x, registry/catalog APIs differ from 4.x. Use `CommandCatalog` and `CommandRegistration` APIs matching your version instead of importing `CommandRegistry` from 4.x packages.

## 12. Checking Command Names and Availability State

After confirming the command is registered, verify the actual registered name:

- With legacy `@ShellMethod`, the command key can be inferred from the method name if `key` is omitted.
- With the 3.x annotation model, check the `command` attribute and aliases.
- With Spring Shell 4, check `@Command(name = ...)` and `alias`.
- With programmatic commands, check the name in the builder/registration.

A command named `project-list` cannot be invoked as `project list` unless a matching name or alias is declared. Check `help` output to see the exact name registered by the shell.

If the command exists in the registry but cannot be invoked, check availability:

- Spring Shell 3.x can use `@CommandAvailability` or the corresponding availability mechanism.
- Spring Shell 4 uses `availabilityProvider` on `@Command`.

Availability often marks a command unavailable based on current application state. Inspect the availability reason and any dependencies the provider needs before concluding that the command was not discovered.

## 13. Ordered Diagnostic Checklist

Follow these steps in order to pinpoint the failing layer:

1. **Identify the version.** Check whether you are on Spring Shell 3.x or 4.x and choose the matching annotation model.
2. **Check imports.** Legacy 3.x, 3.x annotation model, and 4.x annotations use different packages.
3. **Check method annotations.** Does the method have `@ShellMethod` or `@Command` for the right version?
4. **Check bean status.** Does the class have `@ShellComponent`, `@Component`, `@Service`, or a `@Bean` declaration?
5. **Check package scanning.** Is the command package included in component scanning?
6. **Check exclude filters.** Is there a filter, profile, or condition excluding the bean?
7. **Check registration config.** The 3.x annotation model needs `@EnableCommand`/`@CommandScan`; Spring Shell 4 Boot auto-configures; Spring Shell 4 non-Boot needs `@EnableCommand`.
8. **Check dependencies.** Are the required starter/autoconfigure modules present?
9. **Check startup logs.** Was the bean created cleanly and were its dependencies injected?
10. **Check registry/help.** Is the command in the registry and what is its registered name?
11. **Check availability.** If registered, is an availability provider marking it unavailable?
12. **Check programmatic path.** If not using annotations, is the registration/catalog bean being created?

## 14. Common Issues Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Only built-in commands appear | Command class not scanned or registration not enabled | Check bean status and version-specific registration mechanism |
| `@Command` is present but command missing in 3.x | Missing `@EnableCommand` or `@CommandScan` | Register the target class or enable package scanning |
| 4.x command missing in Spring Boot | Class is not a bean or excluded from component scan | Add `@Component`, fix scan base packages/filters |
| Spring Shell 4 non-Boot cannot find command | Missing `@EnableCommand` | Add the annotation to a configuration class |
| Command class outside application package | Boot component scan does not reach that package | Use a common root package, `basePackageClasses`, or `@Import` |
| Bean is not created | Dependency injection or condition failed | Read `BeanCreationException`, check profile and dependencies |
| New command not detected after refactor | `excludeFilters` or `useDefaultFilters=false` | Fix component scan filters |
| Command fails to compile after upgrade | Annotation imported from wrong major version | Use imports matching the active Spring Shell version |
| Works only on dev machine | Different active profiles or runtime dependencies | Compare active profiles and runtime dependency trees |
| Bean exists but command missing from registry | Annotation/registration model mismatch | Check `@Command`, `@EnableCommand`, auto-config, or programmatic beans |
| In registry but missing from `help` | Hidden/availability/group/help customization | Check metadata and availability provider |
| Command invoked with wrong name | Method name, command name, and alias differ | Use the name shown in `help` or declare an alias |
| Only some commands in the same package appear | `@EnableCommand` omits classes or bean conditions differ | Check the target list and each bean's conditions |
| Programmatic command missing | Factory method not scanned/imported or wrong API version | Check `Command` bean (4.x) or registration/catalog (3.x) |
| Spring Boot 4 does not auto-discover | Only `spring-shell-core` present, missing Boot integration | Add the starter or `spring-shell-core-autoconfigure` |

## 15. Final Verification Checklist

- [ ] Verified Spring Shell version and command model.
- [ ] Used the correct annotation package for that version.
- [ ] Command class is created as a Spring bean.
- [ ] Method has the version-appropriate command annotation.
- [ ] Command package is within component scan or explicitly imported.
- [ ] No `excludeFilters` exclude the command package or stereotype.
- [ ] Profiles and conditions allow bean creation.
- [ ] 3.x annotation model includes `@EnableCommand` or `@CommandScan`.
- [ ] Spring Shell 4 Boot includes required auto-configuration/starter.
- [ ] Spring Shell 4 non-Boot includes `@EnableCommand`.
- [ ] Programmatic commands are declared as beans using the version-appropriate API.
- [ ] No bean creation or dependency injection errors appear in startup logs.
- [ ] Command appears in registry/`help` under the expected name.
- [ ] Availability provider does not unexpectedly block the command.
- [ ] Integration test confirms the command is registered in the real context.

## References

1. [Spring Shell 4.0.4 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) – component scan, annotation registration, `@EnableCommand`, programmatic command beans, and `CommandRegistry`.
2. [Spring Shell 3.3.4 – Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html) – `@ShellComponent` and `@ShellMethod` requirements for legacy commands.
3. [Spring Shell 3.3 – Annotation Model](https://docs.spring.io/spring-shell/reference/3.3-SNAPSHOT/commands/registration/annotation.html) – `@Command` requiring `@EnableCommand` or `@CommandScan` to register targets.
4. [Spring Shell 4 – `@EnableCommand` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/EnableCommand.html) – declaring candidate classes for command discovery outside Boot.
5. [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) – registration differences between 3.x and 4.x, auto-configuration modules, and component beans.
6. [Spring Boot – Using the `@SpringBootApplication` Annotation](https://docs.spring.io/spring-boot/reference/using/using-the-springbootapplication-annotation.html) – default component scanning starting from the application class's package.
7. [Spring Framework – Classpath Scanning and Managed Components](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html) – stereotypes, component scan filters, and bean declarations.

When a command is not discovered, trace the chain in order: correct annotations and package, class present in the application context, registration enabled for the right version, and finally confirm the command appears in the registry. Inspecting layer by layer pinpoints whether the fault lies in source code, component scanning, bean creation, or Spring Shell configuration.
