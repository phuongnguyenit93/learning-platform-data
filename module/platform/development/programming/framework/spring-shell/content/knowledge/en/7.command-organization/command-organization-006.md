# Grouping with `@CommandGroup` in the 4.x Model

When a Spring Shell application has many commands, the help listing quickly becomes long and difficult to search. Commands serving the same business area share an obvious relationship: `customer list`, `customer show`, and `customer disable` all belong to customer management; `order list` and `order cancel` belong to order processing. Organizing commands into groups makes it easier for users to understand application capabilities and locate the command they need.

In Spring Shell 4.x, the `@Command` annotation can only be placed on methods. To group command methods within the same class, Spring Shell provides `@CommandGroup`. This annotation lets you define a group name, a group description, and a shared prefix for command names. As a result, each method only needs to declare its own specific name part.

`@CommandGroup` has been available since Spring Shell 4.0.2. This article uses the annotation model of Spring Shell 4.0.2 and later; if your project is on 4.0.0 or 4.0.1, declare full names and groups directly on each `@Command` as shown in the version compatibility section below.

## Role of `@CommandGroup`

`@CommandGroup` marks a class as a command group. At the annotation level, it has the following characteristics:

- `@Target(TYPE)`: placed on classes.
- `@Retention(RUNTIME)`: metadata remains available at runtime so Spring Shell can discover it.
- `@Component`: the annotation itself is a Spring stereotype, so an annotated class can be discovered by component scanning as a bean.

All three attributes of the annotation default to empty strings:

| Attribute | Role | Example |
| --- | --- | --- |
| `name` | Group name used to categorize commands in help | `name = "Customer Management"` |
| `description` | Description of the command group's purpose | `description = "Operations for customer profiles"` |
| `prefix` | Shared prefix prepended to each command name in the group | `prefix = "customer"` |

`name` and `prefix` solve two different problems. `name` helps users recognize the group in help; `prefix` becomes part of the command name users type. For example, if the group has `name = "Customer Management"` and `prefix = "customer"`, and a method has `@Command(name = "list")`, the full command is `customer list`.

If `prefix` is omitted, commands use the name declared on the method. If `name` is omitted, the group has no explicit label; you should set a clear group name for features with multiple commands so help remains easy to read. `description` explains the group's scope and may be rendered by help output depending on the version's layout.

## Example: grouping customer commands

Suppose a customer management CLI has three operations: listing, viewing details, and disabling an account. We group them in a `CustomerCommands` class:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
        name = "Customer Management",
        description = "Operations for looking up and managing customer profiles",
        prefix = "customer")
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(name = "list", description = "List customers")
    public String list() {
        return customerService.listSummary();
    }

    @Command(name = "show", description = "View customer details")
    public String show(
            @Argument(index = 0, description = "Customer code") String code) {
        return customerService.describe(code);
    }

    @Command(name = "disable", description = "Disable customer account")
    public String disable(
            @Argument(index = 0, description = "Customer code") String code) {
        customerService.disable(code);
        return "Disabled account " + code;
    }
}
```

The class above does not need `@Component` because `@CommandGroup` is already a component stereotype. Spring creates a bean for the class, injects `CustomerService` via the constructor, and Spring Shell discovers methods annotated with `@Command`.

Users invoke the commands using the prefix-qualified names:

```text
customer list
customer show CUS-123456
customer disable CUS-123456
```

In help output, these commands appear under the `Customer Management` group. Each method declares only its specific part such as `list`, `show`, or `disable`; the `customer` prefix is applied from the class. This organization keeps command names consistent as new operations are added.

## Distinguishing group name, prefix, and command name

These three parts are frequently confused when organizing commands:

| Component | Example | What the user sees or uses |
| --- | --- | --- |
| Group name (`name`) | `Customer Management` | Group label in help |
| Prefix (`prefix`) | `customer` | Leading part of the command name |
| Method name (`@Command(name = ...)`) | `show` | Specific name part after the prefix |
| Full command name | `customer show` | Syntax the user types in the terminal |

Another example with a multi-word prefix:

```java
@CommandGroup(
        name = "GitHub Authentication",
        description = "Sign in and sign out of GitHub",
        prefix = "github auth")
public class GitHubAuthenticationCommands {

    @Command(name = "login", description = "Log in to GitHub")
    public String login() {
        return "Logged in to GitHub";
    }

    @Command(name = "logout", description = "Log out of GitHub")
    public String logout() {
        return "Logged out of GitHub";
    }
}
```

The full command names are `github auth login` and `github auth logout`. A prefix can contain multiple words to represent a domain namespace. Once a prefix is chosen, method names should contain only the trailing part of the command.

A common mistake is repeating the prefix on both the class and the method. With `prefix = "customer"`, if a method declares `@Command(name = "customer list")`, the resulting name will contain a duplicated prefix instead of just `customer list`. Leave it as `@Command(name = "list")` when the class already provides the prefix.

## Organizing multiple groups by feature

As an application grows, split commands by business capability or functional area. Each group gets its own Spring bean class, a memorable prefix, and a group name that accurately describes its scope.

```text
com.example.cli
  SpringShellApplication.java
  customer
    CustomerCommands.java
  order
    OrderCommands.java
  inventory
    InventoryCommands.java
```

For example, `OrderCommands` can be declared as:

```java
@CommandGroup(
        name = "Order Management",
        description = "Look up and process orders",
        prefix = "order")
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @Command(name = "list", description = "List orders")
    public String list() {
        return orderService.listSummary();
    }

    @Command(name = "cancel", description = "Cancel an order")
    public String cancel(
            @Argument(index = 0, description = "Order code") String orderCode) {
        orderService.cancel(orderCode);
        return "Canceled order " + orderCode;
    }
}
```

The corresponding commands are `order list` and `order cancel`. When users run `help`, the listing can be split into groups like `Customer Management`, `Order Management`, and `Inventory Management`, instead of showing every command in one flat list.

A group should have a clear enough scope that readers can predict where to place a new command. Do not dump every command into a `GeneralCommands` class simply because they are all commands; over time, that class becomes hard to search, hard to test, and hard to assign ownership to.

## Overriding the group name for a single command

Normally, every command in a class inherits the group name from `@CommandGroup`. If one method belongs to a different category in help, you can declare `group` directly on `@Command`:

```java
@CommandGroup(
        name = "Customer Management",
        prefix = "customer")
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(name = "list", description = "List customers")
    public String list() {
        return customerService.listSummary();
    }

    @Command(
            name = "export",
            description = "Export customer data",
            group = "Reports")
    public String export() {
        return customerService.exportSummary();
    }
}
```

The `customer list` command belongs to `Customer Management`, while `customer export` is displayed under `Reports`. The `group` attribute on the method takes precedence over the group name set at the class level.

Overriding `group` changes only the categorization in help. The class prefix still applies to the command name. Therefore, `customer export` keeps its command name even though it appears under `Reports`.

Only override the group when there is a clear reason—for example, a reporting command placed alongside customer commands because it shares data yet belongs to a different operational category. If many methods repeatedly override the group, that can be a sign the class holds multiple responsibilities and should be split into separate groups.

## Registering command groups in the Spring ApplicationContext

`@CommandGroup` is meta-annotated with `@Component`, so group classes must lie within the application's component scan scope. With Spring Boot 4 and Spring Shell 4, command scanning is enabled automatically by auto-configuration. A common package layout places the startup class in the root package and command groups in subpackages:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SpringShellApplication {

    public static void main(String[] args) {
        SpringApplication.run(SpringShellApplication.class, args);
    }
}
```

For example, if this class resides in `com.example.cli`, classes in `com.example.cli.customer`, `com.example.cli.order`, and `com.example.cli.inventory` fall within default component scan scope. If the project configures `@ComponentScan` with restricted packages, include the packages containing your groups in the scan list.

For applications not using Spring Boot, enable command discovery with `@EnableCommand` and specify the candidate classes:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.annotation.EnableCommand;

@Configuration
@EnableCommand({CustomerCommands.class, OrderCommands.class})
public class ShellCommandConfiguration {
}
```

`@EnableCommand` registers command-bearing classes with the command discovery mechanism. Whenever you add a new group in a non-Boot application, add that class to the candidate list. With Spring Boot, you do not need to mechanically add `@EnableCommand` if auto-configuration already handles scanning.

Platform note: Spring Shell 4 is based on Spring Framework 7 and supports Spring Boot 4 and later. If the application uses Spring Boot, ensure the appropriate Spring Shell auto-configuration dependency or starter is on the classpath; placing annotations on classes alone does not supply missing dependencies.

## Migrating command grouping from Spring Shell 3 to 4

In Spring Shell 3, you could place `@Command` at the class level to supply a shared prefix and group for inner commands. That model is no longer supported in Spring Shell 4: `@Command` can only be used on methods. Spring Shell 4.0.2 added `@CommandGroup` to handle class-level grouping.

Old declaration style:

```java
// Spring Shell 3.x
@Command(command = "github auth", group = "GitHub Authentication Commands")
public class GitHubCommands {

    @Command(command = "login", description = "Log in to GitHub")
    public void login() {
        // Handle login
    }

    @Command(command = "logout", description = "Log out of GitHub")
    public void logout() {
        // Handle logout
    }
}
```

Equivalent declaration in Spring Shell 4.0.2 and later:

```java
// Spring Shell 4.0.2+
@CommandGroup(
        prefix = "github auth",
        name = "GitHub Authentication Commands")
public class GitHubCommands {

    @Command(name = "login", description = "Log in to GitHub")
    public void login() {
        // Handle login
    }

    @Command(name = "logout", description = "Log out of GitHub")
    public void logout() {
        // Handle logout
    }
}
```

After migration, the command names remain `github auth login` and `github auth logout`. What changed is that the prefix and group name move to `@CommandGroup`, while each method uses `@Command(name = ...)` for its specific name part.

If the application uses Spring Shell 4.0.0 or 4.0.1, `@CommandGroup` is not yet available. You can declare the full name on each method and repeat `group` accordingly:

```java
@Component
public class GitHubCommands {

    @Command(
            name = {"github", "auth", "login"},
            group = "GitHub Authentication Commands",
            description = "Log in to GitHub")
    public void login() {
        // Handle login
    }

    @Command(
            name = {"github", "auth", "logout"},
            group = "GitHub Authentication Commands",
            description = "Log out of GitHub")
    public void logout() {
        // Handle logout
    }
}
```

When upgrading to 4.0.2 or later, you can move the repeated prefix and group into `@CommandGroup` to reduce duplication.

## Testing command group organization

Testing command groups needs to verify both metadata and the resulting invocation names. Seeing a class created as a bean does not prove prefixes were composed properly or commands appear in help.

| What to test | How to verify |
| --- | --- |
| Bean discovery | Start the Spring ApplicationContext and confirm the group class is registered |
| Prefix | Invoke full names, such as `customer list`, `customer show` |
| No duplicated prefix | Confirm no malformed names such as `customer customer list` appear |
| Group name | Run `help` and verify commands appear under the expected group |
| Description | Verify command descriptions and group information are clear |
| Group override | Check that commands with `@Command(group = ...)` appear in their own group |
| Name collisions | Ensure no two commands share the same full name or conflicting aliases |
| Delegation | Confirm methods call the expected application service |

Include at least one integration test per group that boots the application with realistic configuration and invokes commands by their full names. If the project uses Spring Boot, verify component scanning; if not using Boot, verify the class list in `@EnableCommand`. When package scan settings change, this test catches omitted command groups.

## Common mistakes when using `@CommandGroup`

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Using `@Command` on a class in 4.x | Incompatible because `@Command` applies only to methods | Use `@CommandGroup` from 4.0.2 onward |
| Using `@CommandGroup` in 4.0.0 or 4.0.1 | Annotation cannot be found at compile time | Upgrade to 4.0.2+ or declare name and group on each method |
| Repeating prefix in method names | Command names get a duplicated leading segment | Declare only the specific name part on `@Command(name = ...)` |
| Confusing `name` with `prefix` | Group names and command names are wired incorrectly | Use `name` for help groups, `prefix` for command names |
| Placing class outside component scan | Group is not discovered, commands do not appear | Adjust package scan or `@EnableCommand` |
| Unintended `group` overrides | A command gets split from its shared group in help | Use `@Command(group = ...)` only when separate categorization is needed |
| Cramming unrelated commands into one group | Group name no longer reflects functionality | Split classes by business capability |
| Treating prefix as an authorization mechanism | Users can still invoke commands if they have execution access | Enforce authorization in application services or security layers |

`@CommandGroup` is a tool for organizing and describing the CLI surface. It helps group commands and create readable namespaces; it does not enforce access control and does not replace validation or business rules.

## Workflow for creating a new command group

1. Identify the group around a specific business capability or functional area.
2. Choose a readable `name` for help and a short, stable `prefix` for command syntax.
3. Place the group class in a package within component scan scope and annotate it with `@CommandGroup`.
4. Declare each operation with `@Command(name = "...")`, specifying only the part after the prefix.
5. Inject application services via constructor and keep command methods as thin adapters.
6. Override `group` at the method level only when a command genuinely belongs in another help group.
7. Test full command names, help output, component discovery, and business delegation behavior.

When grouping commands with `@CommandGroup`, source code structure clearly mirrors the capabilities the CLI offers. Users can browse commands by group in help and invoke them using consistent prefixes; the development team also gains a clear place to extend commands without letting the help listing become unmanageable.

## References

- [Organizing Commands – Spring Shell 4.0.2](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [API `@CommandGroup` – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [API `@Command` – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [API `@EnableCommand` – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/EnableCommand.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
