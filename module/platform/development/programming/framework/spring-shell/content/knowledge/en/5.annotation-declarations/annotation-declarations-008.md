# Automatic Command Discovery in Spring Boot 4.x Applications

Spring Shell 4 integrates with Spring Boot in a way familiar across the Spring ecosystem: the application declares commands inside Spring beans, while Spring Shell's auto-configuration automatically discovers and registers those commands. When using Spring Boot 4.x with Spring Shell 4.x, you do not need to add `@EnableCommand` or `@CommandScan` to a configuration class.

The key point to understand clearly is that **command discovery still depends on Spring creating the bean containing the commands**. Spring Shell automatically enables the command registration mechanism, but it does not turn every class in your project into a Spring bean. A class containing `@Command` methods must reside within component scan scope or be declared as a bean by another means. This article walks through each layer of the process, from dependencies and package layout to `CommandRegistry`, organizing commands, and troubleshooting when a command fails to appear.

## 1. What Steps Make Up Command Discovery?

In a Spring Boot 4.x application using Spring Shell 4.x, the process can be pictured as follows:

```text
SpringApplication starts
        |
        v
Spring Boot component scan locates Spring beans
        |
        v
Beans containing @Command methods are instantiated
        |
        v
Spring Shell auto-configuration enables command discovery
        |
        v
@Command methods are detected on beans in ApplicationContext
        |
        v
Commands are registered in CommandRegistry
        |
        v
ShellRunner receives commands, displays help, and executes commands
```

The two mechanisms involved perform distinct jobs:

1. **Spring Boot component scanning** searches for classes marked with stereotypes such as `@Component`, `@Service`, or `@Configuration` within the scanned package scope, then registers beans in the `ApplicationContext`.
2. **Spring Shell command discovery** inspects `@Command` methods on eligible beans in the context and registers those commands into `CommandRegistry`.

Therefore, merely adding `@Command` to a method in a plain Java class is not enough. If that class never becomes a Spring bean, Spring Shell has no bean on which to discover methods.

## 2. Foundation Requirements: Spring Boot and Spring Shell 4

Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4 or newer when integrating via Spring Boot. The `spring-shell-core` module no longer depends directly on Spring Boot. A Boot application needs a Spring Shell starter or the `spring-shell-core-autoconfigure` dependency to get automatic integration.

Basic Maven dependency example:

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

`spring-shell-starter` provides the core Spring Shell modules and Spring Boot integration. Spring Shell starters also bring `spring-boot-starter` into the dependency graph, so you do not need to declare `spring-boot-starter` separately just because you use a Spring Shell starter.

If the application requires a JLine-based terminal with a specific provider, choose the corresponding starter such as `spring-shell-starter-jansi`, `spring-shell-starter-jni`, or `spring-shell-starter-jna`. The `spring-shell-starter-ffm` starter requires JDK 22 or higher. Pick a starter suited to your terminal runtime; choosing a provider does not alter the bean-and-annotation command discovery principle.

## 3. Placing the Application Class in the Root Package

`@SpringBootApplication` includes component scanning. By default, the package of the annotated class acts as the root package for scanning components in that package and its subpackages.

Example project layout:

```text
com.example.catalog
├── CatalogApplication.java
├── command
│   ├── ProductCommands.java
│   └── ReportCommands.java
├── service
│   ├── ProductService.java
│   └── ReportService.java
└── config
    └── CatalogConfiguration.java
```

Startup class:

```java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

Because `CatalogApplication` sits in `com.example.catalog`, default component scanning covers subpackages such as `com.example.catalog.command` and `com.example.catalog.service`. When command classes are annotated with `@Component`, Spring creates beans for them.

Avoid placing the startup class in an overly deep package, such as `com.example.catalog.bootstrap`, if commands sit in a sibling package like `com.example.catalog.command`. The `command` package is not a subpackage of `bootstrap` and would fall outside the default scan scope.

### When Commands Live Outside the Root Package

If commands live in another package, expand component scanning deliberately:

```java
@SpringBootApplication(scanBasePackages = {
        "com.example.catalog",
        "com.example.shared.commands"
})
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

`scanBasePackages` adjusts component scanning scope for components in general, not exclusively for Spring Shell. Choose packages narrowly enough to avoid accidentally instantiating components from unrelated modules.

## 4. Declaring Commands with Annotations

In Spring Shell 4, `@Command` is placed on methods. The class declaring those methods must be a Spring bean, typically marked with `@Component` or an appropriate stereotype like `@Service`.

Example command class:

```java
package com.example.catalog.command;

import com.example.catalog.service.ProductService;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProductCommands {

    private final ProductService productService;

    public ProductCommands(ProductService productService) {
        this.productService = productService;
    }

    @Command(name = "product-list", description = "List products")
    public String list(
            @Option(longName = "category", description = "Product category")
            String category) {
        return productService.list(category).toString();
    }
}
```

There are two types of annotations here with two distinct roles:

- `@Component` tells Spring to manage `ProductCommands` as a bean.
- `@Command` marks the `list` method as a candidate command for Spring Shell to register.

`@Option` describes a named parameter of the command. Detailed argument and option declarations are covered in the command syntax lesson; here, remember that parameter annotations only take effect once the method itself is recognized as a command.

When a user invokes:

```text
product-list --category=books
```

Spring Shell locates the `product-list` command, binds `books` to the `category` parameter, and invokes the method on the `ProductCommands` bean created by Spring. The method's return value is written to the shell output.

### Default Command Name

The `name` attribute of `@Command` is optional. If omitted, Spring Shell uses the method name as the command name. For example:

```java
@Command(description = "Show the application version")
public String version() {
    return "Catalog CLI 1.0";
}
```

The command is named `version`. Whether using the default name or an explicit name, choose consistent, intuitive naming in the CLI. For commands invoked by scripts, explicit names reduce the risk of breaking callers when renaming Java methods.

## 5. Spring Boot 4 Enables Command Discovery Automatically

In a Spring Boot 4 application, Spring Shell auto-configuration automatically enables discovery for classes containing `@Command` methods. You only need to declare Spring beans and annotate their methods. You do not need configuration such as:

```java
@EnableCommand(ProductCommands.class)
```

You also do not need `@CommandScan`. The `@CommandScan` annotation belongs to the Spring Shell 3 registration model and was removed in Spring Shell 4. The project's migration guide confirms that command scanning is enabled automatically when using Spring Boot.

Minimal complete example:

```java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.core.command.annotation.Command;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @Command(name = "hello", description = "Print a greeting")
    public String hello() {
        return "Hello from Spring Shell";
    }
}
```

The `CatalogApplication` class is a configuration class and is registered by Spring Boot in the context. Therefore, the `hello` method is discoverable as a command. In larger applications, extract commands into dedicated `@Component` classes to keep code and dependencies cleanly organized.

## 6. Distinguishing Spring Boot Component Scan from Spring Shell Command Discovery

These two steps are often confused as one. The table below outlines each step's role:

| Question | Spring Boot Component Scan | Spring Shell Command Discovery |
|---|---|---|
| What does it look for? | Classes to register as Spring beans | `@Command` methods on eligible beans |
| What does it rely on? | Package scanning and stereotypes like `@Component`, `@Service`, `@Configuration` | Command annotations and Spring Shell auto-configuration |
| Result | Beans in `ApplicationContext` | Commands registered in `CommandRegistry` |
| Typical mistake | Command class sits outside the scanned package or is excluded | Bean exists, but method lacks the right annotation or command name collides |

For example, the following class has `@Command` but no stereotype and no `@Bean` definition:

```java
public class HiddenCommands {

    @Command(name = "hidden")
    public String hidden() {
        return "You cannot invoke this command yet";
    }
}
```

If nothing creates a `HiddenCommands` bean, the `hidden` method will not appear as a command in Spring Shell. Fix it by declaring the bean:

```java
@Component
public class HiddenCommands {
    // command methods
}
```

Or declare the bean explicitly in a configuration class:

```java
@Configuration
public class CommandConfiguration {

    @Bean
    HiddenCommands hiddenCommands() {
        return new HiddenCommands();
    }
}
```

When using `@Bean`, the instance still gets created in the context; Spring Shell can then discover command methods on that bean.

## 7. Organizing Commands into Groups

When a CLI grows to many commands, you can use `@CommandGroup` to assign a shared prefix and group name for commands in a class. `@CommandGroup` is a class-level annotation; methods inside continue using `@Command`.

```java
package com.example.catalog.command;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(
        name = "Product Commands",
        prefix = "product"
)
public class ProductCommands {

    @Command(name = "list", description = "List products")
    public String list() {
        return "Product list";
    }

    @Command(name = "count", description = "Count products")
    public int count() {
        return 42;
    }
}
```

Both commands can be invoked with:

```text
product list
product count
```

`name` in `@CommandGroup` sets the group name displayed in help; `prefix` adds a shared leading prefix to command names. If an individual method specifies its own `group` in `@Command`, the method's group takes precedence for that method. Grouping keeps `help` output readable as applications accumulate features.

## 8. Command Registry and Programmatic Registration

`CommandRegistry` holds the commands known to the shell. By default, Spring Shell populates the registry with commands defined in the application context. Commands can also be registered or unregistered dynamically via the registry when an application needs to adjust available commands based on runtime state or loaded modules.

In addition to annotations, Spring Shell 4 supports a direct programmatic model. A bean of type `Command` is also registered automatically in Spring Shell 4:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
public class ProgrammaticCommands {

    @Bean
    Command healthCommand() {
        return Command.builder()
                .name("health-check")
                .execute(context -> {
                    context.outputWriter().println("Application is healthy");
                });
    }
}
```

The annotation model suits commands built around Java methods, dependency injection, and annotation-bound parameters. The programmatic model is useful when commands are generated from configuration or require dynamically assembled execution logic. Both models converge in `CommandRegistry`.

## 9. When Not Using Spring Boot

Automatic command discovery is part of Spring Boot integration. In a plain Spring Framework application without Boot auto-configuration, you must enable command registration via `@EnableCommand` on a configuration class and list the classes containing `@Command` methods.

Example:

```java
@Configuration
@EnableCommand(ProductCommands.class)
public class ShellConfiguration {
}
```

In a non-Boot application, you still need to wire the required Spring Shell dependencies and beans, then retrieve `ShellRunner` from the context to run the shell. `@EnableCommand` tells Spring Shell which classes require annotation processing. Do not copy this configuration into a Spring Boot 4 application simply because you saw it in an older online example; in Boot, auto-configuration already handles this step.

## 10. Differences When Upgrading from Spring Shell 3 to 4

When migrating an application from Spring Shell 3 to 4, review both annotations and registration configuration:

| Spring Shell 3 | Spring Shell 4 with Spring Boot |
|---|---|
| May require `@EnableCommand` or `@CommandScan` to enable command discovery | Command scanning is enabled automatically by Spring Boot integration |
| `@CommandScan` could specify scanned packages | `@CommandScan` has been removed |
| `@Command` could be placed at class level for prefix/defaults in some 3.x APIs | `@Command` is method-only; use `@CommandGroup` to organize commands at class level |
| Older annotations like `@ShellComponent`, `@ShellMethod`, `@ShellOption` existed in the legacy API | Legacy annotations were removed; use the new `@Command`, `@Option`, `@Argument` |

Spring Shell 4 moves the new annotations into `org.springframework.shell.core.command.annotation`. When migrating, update imports and command class structure according to the v4 documentation. At the same time, Spring Shell 4 requires Spring Boot 4+ when using Boot integration; you cannot upgrade Spring Shell 4 alone inside an application still running Spring Boot 3.x.

## 11. Diagnosing Undiscovered Commands

When a command fails to appear in help or reports command not found, trace from the Spring container down to Spring Shell:

1. **Check dependencies:** does the application include the Spring Shell starter or `spring-shell-core-autoconfigure` matching Boot 4? Having only `spring-shell-core` omits Boot integration.
2. **Check component scanning:** is the command class's package under `@SpringBootApplication`'s root package or included in `scanBasePackages`?
3. **Check bean creation:** does the command class have `@Component`, `@Service`, or a `@Bean` factory? Was the bean excluded by `@Profile`, `@Conditional`, or another condition?
4. **Check filters:** was the command class excluded by `excludeFilters` on `@ComponentScan`?
5. **Check annotations:** does the method use `org.springframework.shell.core.command.annotation.Command` from Spring Shell 4's package? In v4, `@Command` must be on the method.
6. **Check names and groups:** does the command have an unambiguous name, any name or alias collision with another command, and the intended `@CommandGroup` prefix?
7. **Check registry and shell mode:** is the command registered in the context and is the shell running the expected `ShellRunner`/mode? Use `help` or `help <command>` to inspect the command list and description.

You can enable debug logging at startup to inspect auto-configuration and condition evaluations:

```bash
java -jar catalog-cli.jar --debug
```

Or set in `application.yml`:

```yaml
debug: true
```

Read the condition evaluation report to see whether auto-configuration applied or why it was skipped. Note that `--debug` is a Spring Boot configuration flag; if your application defines a command or option with a similar name, distinguish it from Spring Shell's own syntax.

## 12. Pre-Completion Checklist for Command Declarations

- [ ] Using compatible Spring Boot 4.x and Spring Shell 4.x versions.
- [ ] Added the Spring Shell starter or auto-configuration module for Boot applications.
- [ ] Startup class sits in a root package covering all command packages.
- [ ] Each command class is a Spring bean, typically annotated with `@Component` or `@Service`.
- [ ] Each command method is annotated with `@Command`.
- [ ] Not using `@CommandScan` or unnecessary `@EnableCommand` in Boot 4 applications.
- [ ] Using `@CommandGroup` when a shared prefix and help group are needed.
- [ ] Command classes are not excluded from component scanning by filters or conditions.
- [ ] Command names and aliases do not collide with other commands.
- [ ] Ran the application, checked `help`, and tested invoking each command.

## References

1. [Spring Shell 4 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) – both registration models, annotation-based registration, and `CommandRegistry`.
2. [Spring Shell 4 – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) – automatic command scanning in Spring Boot 4, removed annotations, and module changes.
3. [Spring Boot – Structuring Your Code](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html) – root package and `@SpringBootApplication` component scan scope.
4. [Spring Shell 4 – Building](https://docs.spring.io/spring-shell/reference/building.html) – starters, terminal providers, and dependencies for Spring Shell applications.
5. [Spring Shell 4 – Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html) – `@CommandGroup`, groups, and prefixes.
6. [Spring Shell 4 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) – annotations for command arguments and options.

When tracking down why a command does not appear, first confirm whether the command class is actually a bean in `ApplicationContext`. Once the bean exists, proceed to inspect annotations and registration into `CommandRegistry`. Checking in this order isolates the exact layer responsible in Spring Shell 4's automatic discovery mechanism.
