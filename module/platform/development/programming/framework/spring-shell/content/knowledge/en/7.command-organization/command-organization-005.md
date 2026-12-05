# Grouping by Class or Package in the 3.x Model

When a Spring Shell application has many commands, the `help` listing can become long and hard to scan. The legacy annotation model of Spring Shell 3.x lets you organize related commands into display groups. You can rely on default grouping by Java class, declare a group explicitly on a class, or apply a shared group to an entire package using `@ShellCommandGroup`.

Remember that a group only organizes how commands are displayed in help and wherever the framework uses group metadata. It does not add a prefix to command names, does not alter how the parser reads commands, and does not create subcommands. Examples in this article use Spring Shell 3.1.3 with legacy annotations from the `org.springframework.shell.standard` package.

## 1. Why group commands?

A small CLI might only have a few commands like `help`, `version`, and `user show`. As the application grows, the command count can expand:

- `product show`, `product search`, `product create`;
- `stock show`, `stock adjust`, `stock import`;
- `report daily`, `report export`;
- `user show`, `user lock`, `user unlock`.

If all commands are shown in one long flat list, users must scan many entries to find the right feature. Grouping gathers commands by domain or purpose, such as **Product Management**, **Inventory Management**, **Reports**, and **User Administration**.

In the Spring Shell legacy annotation model, each `@ShellMethod` method can specify its own group name. In addition, `@ShellCommandGroup` can be placed at the class or package level to provide a default value for multiple commands.

## 2. Requirements for command discovery

Before organizing groups, ensure commands are actually registered. With the legacy annotation model, Spring Shell turns methods into commands when:

1. The class containing commands is annotated with `@ShellComponent`.
2. Each callable method is annotated with `@ShellMethod`.
3. The class is a Spring bean within component scan scope or registered via appropriate Spring configuration.

`@ShellComponent` is a stereotype annotation meta-annotated with `@Component`. It both marks the bean and helps Spring Shell narrow which beans to inspect for commands. `@ShellCommandGroup` only declares the group; placing the group annotation on a package or class does not replace `@ShellComponent` and `@ShellMethod`.

```java
package com.example.inventory.shell;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProductCommands {

    @ShellMethod(value = "Look up product details.", key = "product show")
    public String show() {
        return "Product details";
    }
}
```

In this example, `product show` is the registered command. Its display group will be determined by the default rule or by group configuration at the method, class, or package level.

## 3. Default group derived from the class name

If no group is declared at any level, Spring Shell derives the group from the name of the class containing the command methods. CamelCase names are split into words to produce a readable label.

| Class name | Default group |
|---|---|
| `UserCommands` | `User Commands` |
| `InventoryCommands` | `Inventory Commands` |
| `URLRelatedCommands` | `URL Related Commands` |
| `ReportExportCommands` | `Report Export Commands` |

Example:

```java
@ShellComponent
public class UserCommands {

    @ShellMethod(value = "View user details.", key = "user show")
    public String show() {
        return "User details";
    }

    @ShellMethod(value = "Lock user account.", key = "user lock")
    public String lock() {
        return "Account locked";
    }
}
```

Both `user show` and `user lock` are placed in the group derived from `UserCommands`. This is a convenient default when commands in the same class serve one domain and need to share services or state.

If the current class name does not yield a suitable group label, you can rename the class using a clearer convention or declare the group explicitly with `@ShellCommandGroup`.

## 4. Setting a class-level default group with @ShellCommandGroup

`@ShellCommandGroup` can be placed directly on a command class. The annotation's value becomes the default group for all `@ShellMethod` methods in that class, except methods that declare their own `group`.

```java
package com.example.inventory.shell;

import org.springframework.shell.standard.ShellCommandGroup;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
@ShellCommandGroup("Inventory Management")
public class InventoryCommands {

    @ShellMethod(value = "Look up stock levels.", key = "stock show")
    public String showStock() {
        return "Current stock";
    }

    @ShellMethod(value = "Adjust stock quantity.", key = "stock adjust")
    public String adjustStock() {
        return "Stock adjusted";
    }

    @ShellMethod(value = "Import stock data.", key = "stock import")
    public String importStock() {
        return "Import data accepted";
    }
}
```

All three commands are placed in the `Inventory Management` group. This is useful when a class represents a clear business domain, yet the technical class name is not ideal as a display label or the group name needs to align with domain terminology.

### Overriding the group for a single command

If one method in the class serves a different purpose from the rest, you can use the `group` attribute on `@ShellMethod` to set a separate group. This value takes higher precedence than `@ShellCommandGroup` on the class.

```java
@ShellComponent
@ShellCommandGroup("Inventory Management")
public class InventoryCommands {

    @ShellMethod(value = "Look up stock levels.", key = "stock show")
    public String showStock() {
        return "Current stock";
    }

    @ShellMethod(
        value = "Generate inventory report.",
        key = "stock report",
        group = "Reports"
    )
    public String reportStock() {
        return "Inventory report";
    }
}
```

`stock show` remains in the `Inventory Management` group, while `stock report` is placed in the `Reports` group. There is no need to split the class just to change one command's group label.

## 5. Setting a package-level default group with package-info.java

When multiple command classes in the same package belong to one domain, you can declare `@ShellCommandGroup` at the package level. Java stores package annotations in `package-info.java`. Every command in that package receives its default group from this annotation unless overridden at the class or method level.

Example source layout:

```text
src/main/java/
└── com/example/inventory/shell/
    ├── package-info.java
    ├── ProductCommands.java
    ├── StockCommands.java
    └── WarehouseCommands.java
```

Contents of `package-info.java`:

```java
@org.springframework.shell.standard.ShellCommandGroup("Inventory Management")
package com.example.inventory.shell;
```

You do not define a regular Java class in this file. Package annotations must precede the `package` declaration; using the fully qualified annotation name avoids needing an `import` statement in the file.

`ProductCommands.java`:

```java
package com.example.inventory.shell;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProductCommands {

    @ShellMethod(value = "Look up product.", key = "product show")
    public String show() {
        return "Product details";
    }
}
```

`StockCommands.java`:

```java
package com.example.inventory.shell;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class StockCommands {

    @ShellMethod(value = "Look up stock.", key = "stock show")
    public String show() {
        return "Stock details";
    }
}
```

Because both classes reside in package `com.example.inventory.shell`, both commands are placed in the `Inventory Management` group. Package-level grouping is useful when a package is already organized around a functional domain and the classes inside should share one group label.

### Overriding the package group at the class or method level

A class may sit inside `com.example.inventory.shell` yet contain commands that need their own group. Placing `@ShellCommandGroup` on the class overrides the package group for commands in that class. If only one command belongs elsewhere, set `group` on `@ShellMethod`.

```java
package com.example.inventory.shell;

import org.springframework.shell.standard.ShellCommandGroup;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
@ShellCommandGroup("Inventory Reports")
public class InventoryReportCommands {

    @ShellMethod(value = "Generate summary report.", key = "stock report summary")
    public String summary() {
        return "Summary report";
    }

    @ShellMethod(
        value = "Export audit report.",
        key = "stock report export",
        group = "Data Export"
    )
    public String export() {
        return "Report exported";
    }
}
```

In this case, `stock report summary` belongs to the `Inventory Reports` group, while `stock report export` belongs to the `Data Export` group. The package group `Inventory Management` no longer applies to these two commands because the class-level group overrides it.

## 6. Precedence order when resolving groups

Spring Shell 3.1.3 determines groups in the following precedence order:

| Priority | Where declared | Scope |
|---|---|---|
| Highest | `group` in `@ShellMethod` | Only that command method |
| 2 | `@ShellCommandGroup` on the class | Commands in the class, except methods with their own `group` |
| 3 | `@ShellCommandGroup` on the package | Commands in the package, except classes or methods with their own group |
| Default | Name of the class containing the command | Used when no explicit group applies |

You can visualize group selection as follows:

```mermaid
flowchart TD
    A[@ShellMethod method] --> B{Method has group?}
    B -- Yes --> M[Select method group]
    B -- No --> C{Class has @ShellCommandGroup?}
    C -- Yes --> K[Select class group]
    C -- No --> D{Package has @ShellCommandGroup?}
    D -- Yes --> P[Select package group]
    D -- No --> I[Derive group from class name]
```

Important point: declaring a group at a lower level overrides only its own scope. A method-level override does not change the group of other methods in the class; a class-level override does not affect the remaining classes in the package.

## 7. Group by class or by package?

Both approaches are valid, but they fit different source code structures.

| Criterion | Group by class | Group by package |
|---|---|---|
| Scope | One command class | Multiple classes in the same package |
| When to use | One class represents a specific business group | One package holds multiple command classes for the same domain |
| Advantages | Explicit, close to command declarations; easy to group by class | Reduces repeated annotations when multiple classes share a group |
| Risks | May repeat the same label across several classes | Package can grow too broad and sweep in unrelated commands |
| Example | `InventoryCommands` → `Inventory Management` | `com.example.inventory.shell` → `Inventory Management` |

Prefer class-level grouping when a package contains different kinds of commands. Use package-level grouping when the package is structured around a cohesive business domain, such as `user.shell`, `inventory.shell`, or `report.shell`.

Do not create one catch-all package such as `commands` and assign every command in the application to a single group if they serve multiple domains. In that situation, split packages by feature or use class-level groups to keep help easy to navigate.

## 8. Display groups are not prefixes or command structure

Group names and command names are two independent pieces of metadata.

- `group = "Inventory Management"` determines which group the command appears under in help.
- `key = "stock show"` determines the string users type to invoke the command.
- Java packages and class names determine how source code is organized and how Spring discovers beans.

For example, the following command is still invoked with `stock show` even though it is categorized under the `Operations` group:

```java
@ShellMethod(
    value = "Look up stock levels.",
    key = "stock show",
    group = "Operations"
)
public String showStock() {
    return "Current stock";
}
```

A group does not create a `stock` command, does not turn `show` into a subcommand, and does not change aliases. If you need a multi-word command structure, design the command's `key` separately. If you need to cluster entries in help, use groups.

## 9. Verifying groups in the shell

After starting the application, run `help` to view the commands organized by group. Test several cases:

```text
shell:>help
shell:>help stock show
shell:>help stock report summary
```

With the package-level grouping example, the expected `help` output contains display groups such as:

```text
AVAILABLE COMMANDS

Inventory Management
  product show: Look up product.
  stock show: Look up stock.

Inventory Reports
  stock report summary: Generate summary report.

Data Export
  stock report export: Export audit report.
```

This is an illustrative example of how groups are presented; exact whitespace formatting and ordering depend on the version and help configuration. Changing a group does not alter the command string users must enter.

You should verify commands using the default group, commands inheriting a class group, commands inheriting a package group, and commands overriding the group with `@ShellMethod(group = ...)`.

## 10. Common grouping mistakes

| Symptom | Possible cause | How to check |
|---|---|---|
| Command does not appear in `help` | Class is not a Spring bean, missing `@ShellComponent`, missing `@ShellMethod`, or package is outside component scan | Verify bean discovery and command annotations |
| Package-level group has no effect | `package-info.java` is in the wrong directory or declares the wrong package name | Match the path against command classes' package and check the package annotation |
| One command is not in the expected group | `group` on `@ShellMethod` or `@ShellCommandGroup` on the class takes higher precedence than the package | Inspect method, class, and package in order |
| Default group has a confusing name | Technical class name is unsuitable as a help label | Add an explicit `@ShellCommandGroup` or rename the class |
| Users mistake the group for a prefix | Help metadata confused with command name | Check `key` in `@ShellMethod`; groups do not alter invocation syntax |
| Two classes in the same package fall into an overly broad group | Package-level annotation applies to every command in the package | Move grouping down to classes or split packages by feature |

When using package annotations, make sure `package-info.java` sits in the correct source directory and its package declaration matches the command classes. For example, `com.example.inventory.shell` corresponds to `src/main/java/com/example/inventory/shell/package-info.java` in a standard Maven/Gradle layout.

## 11. Version boundary: legacy 3.x vs. Spring Shell 4.x

`@ShellCommandGroup`, `@ShellComponent`, and `@ShellMethod` belong to the legacy annotation model of Spring Shell 3.x. The 3.1.3 documentation clearly describes grouping by class and package with `@ShellCommandGroup`.

When upgrading to Spring Shell 4.x, legacy annotations such as `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related annotations were removed. The new model uses `@Command`, `@Option`, `@Argument`, and `@CommandGroup` in the `spring-shell-core` module. `@CommandGroup` is a new annotation with a different way of declaring groups and prefixes; you cannot simply swap the import from `@ShellCommandGroup` to `@CommandGroup` and keep 3.x code unchanged.

If maintaining a 3.x application, use the legacy API appropriate for the running version. If preparing to upgrade to 4.x, redesign command metadata according to the migration guide and 4.x API.

## 12. Workflow for organizing commands into groups

1. List commands by business domain, such as products, inventory, reports, and users.
2. Choose classes to hold commands that share services, state, or responsibilities.
3. If classes in the same package belong to one domain, declare `@ShellCommandGroup` in `package-info.java`.
4. If a class needs its own group label, place `@ShellCommandGroup` on the class.
5. If only a single command belongs in another group, set `group` on `@ShellMethod`.
6. Run `help` to confirm groups and commands display properly.
7. Recheck `key` names to make sure command invocation stays clear and consistent.

## 13. Summary

In the Spring Shell 3.x legacy annotation model, commands are grouped across four levels: default class name, package, class, and method. `@ShellCommandGroup` can be placed at the package level via `package-info.java` or at the class level; the `group` attribute on `@ShellMethod` has the highest precedence.

Group by package when multiple command classes belong to the same functional domain, group by class when one class has a distinct responsibility, and override at the method level only when truly needed. Always remember that groups serve help and discoverability; `key` is the command name users actually type.

## References

- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — sections 4.1.3 Legacy Annotation and 4.2 Organizing Commands.
- [ShellCommandGroup API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellCommandGroup.html) — PACKAGE/TYPE target scope and role of the group annotation.
- [ShellComponent API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellComponent.html) — role in discovering classes containing shell methods.
- [ShellMethod API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellMethod.html) — command metadata and the `group` attribute.
- [Spring Shell 4.x Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — removal of legacy annotations and transition to the `@CommandGroup` model.
