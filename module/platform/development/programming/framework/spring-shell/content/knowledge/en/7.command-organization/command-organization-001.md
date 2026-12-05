# Naming Commands by Action and Resource

A command name is part of the interface that users see, remember, type in the terminal, and can save into scripts. A good name communicates **what action the user wants to perform on which resource**. In a Spring Shell application, you can express that meaning with a compound name like `list-products`, or with a resource group and subcommand like `product list`.

This article establishes consistent naming conventions for a CLI: choosing clear verbs, naming resources accurately, distinguishing a single object from a collection, using aliases deliberately, and organizing commands into groups. The examples use the Spring Shell 4.x annotation API, fitting the scope of building interactive CLIs, running scripts, help, and completion in the Spring Shell module.

## 1. What should a command name express?

A command usually has three semantic components:

1. **Action:** the operation the user wants to perform, for example `list`, `show`, `create`, `update`, `delete`, `export`.
2. **Resource:** the target object or dataset, for example `product`, `user`, `report`, `configuration`.
3. **Scope or variant:** information that distinguishes a specific case, for example `report export monthly` or `user disable`.

Examples:

| Command name | Action | Resource | Meaning |
|---|---|---|---|
| `list-products` | `list` | `products` | List multiple products |
| `show-product` | `show` | `product` | Display a single product |
| `create-user` | `create` | `user` | Create a new user |
| `update-user` | `update` | `user` | Edit an existing user's information |
| `delete-user` | `delete` | `user` | Delete a user |
| `export-report` | `export` | `report` | Export a report |

When reading the name, users can guess what the command does before opening the help section. This also serves as the foundation for grouping related commands and naming consistently as the CLI grows in functionality.

## 2. Choose verbs that accurately describe the action

The verb should clearly state the outcome the command produces. Avoid using one generic verb for many different operations.

| Verb | When to use | Example |
|---|---|---|
| `list` | Return a list of multiple resources | `list-users` |
| `show` | Display details of a single resource | `show-user` |
| `create` | Create a new resource | `create-user` |
| `update` | Modify an existing resource | `update-user` |
| `delete` | Delete a resource according to business logic | `delete-user` |
| `enable` / `disable` | Turn on or turn off a feature/state | `disable-user` |
| `start` / `stop` | Start or stop a process or service | `start-job` |
| `import` / `export` | Bring data in or export data out | `export-report` |
| `validate` | Check validity against rules | `validate-config` |
| `check` | Check a condition or status | `check-connection` |

Some verb pairs have similar meanings but should not be swapped arbitrarily:

- `show` usually returns details for one object; `list` returns a collection. Use `show-user --id=42` and `list-users` to distinguish them clearly.
- `create` describes creating a new object; `update` describes changing an existing object. If a command both creates and updates depending on state, a name like `save-user` may fit, provided the behavior is clearly documented in help.
- `delete` usually represents a business deletion operation. `remove` is better suited when detaching a member from a group or taking an item out of a list while the underlying resource still exists, such as `remove-user-from-group`.
- `validate` evaluates whether data satisfies rules; `fix` or `repair` implies making changes to resolve issues. Do not name a command `validate-config` if it actually modifies the configuration file itself.
- `run` should only be used when the domain concept is genuinely running a job or task, such as `run-migration`. Avoid generic names like `run-command` or `process-data` when a more specific action can be stated.

If a command has a destructive effect or cannot be easily undone, the name must clearly convey the action such as `delete`, `reset`, or `purge`. Do not use a mild word like `clean` if the command actually deletes data.

## 3. Name resources accurately and use singular/plural consistently

The resource in a command name should be a noun familiar to CLI users and match the application's domain terminology. If the system calls an entity `product`, do not use `item` in one place and `goods` in another for the same type of data.

An easy-to-follow convention is:

- Use a plural noun when the action targets a collection: `list-products`, `export-users`.
- Use a singular noun when the action targets a single object: `show-product`, `update-user`, `delete-report`.
- For subcommands under a resource group, use the singular noun for the group name and put the verb in the subcommand: `product list`, `product show`, `product delete`.

Example of a catalog management CLI:

```text
product list
product show --id=42
product create --name=Keyboard
product update --id=42 --name=Mechanical-Keyboard
product delete --id=42
```

The `product` group tells users that all commands underneath work with the product resource. Subcommands describe the action. Consistent resource names help users predict the next command without memorizing an unrelated set of names.

Do not let overly generic nouns like `data`, `object`, `record`, or `thing` stand alone if the CLI can use a more specific term. For instance, `export-report` is clearer than `export-data` when the task only exports reports.

## 4. Choose one naming style: compound commands or resource groups

Spring Shell supports multi-token commands. You can define compound names with hyphens, or organize by prefix and subcommand. Both are valid; what matters is picking a suitable convention and applying it consistently across the same CLI.

### Style A: compound names by action and resource

With this style, the command name is a kebab-case string:

```text
list-products
show-product
create-product
update-product
delete-product
export-report
```

Declared with Spring Shell 4:

```java
@Component
public class ProductCommands {

    @Command(name = "list-products", description = "List products.")
    public String listProducts() {
        return "Product list";
    }

    @Command(name = "show-product", description = "Show one product.")
    public String showProduct(@Option(longName = "id") String id) {
        return "Product " + id;
    }
}
```

Users invoke `list-products` or `show-product --id=42`. This approach fits small CLIs where the number of resources and commands is not yet large.

### Style B: resource groups and subcommands

When there are multiple actions on the same resource, group them under a prefix:

```text
product list
product show --id=42
product create --name=Keyboard
product update --id=42 --name=Mechanical-Keyboard
product delete --id=42
```

Spring Shell 4 provides `@CommandGroup` to configure a shared group name and prefix:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(name = "Product commands", prefix = "product")
public class ProductCommands {

    @Command(name = "list", description = "List products.")
    public String list() {
        return "Product list";
    }

    @Command(name = "show", description = "Show one product.")
    public String show(@Option(longName = "id") String id) {
        return "Product " + id;
    }

    @Command(name = "create", description = "Create a product.")
    public String create(@Option(longName = "name") String name) {
        return "Created " + name;
    }

    @Command(name = "delete", description = "Delete a product.")
    public String delete(@Option(longName = "id") String id) {
        return "Deleted " + id;
    }
}
```

`prefix` specifies the leading part of the command, while `name` on the method specifies the subcommand. The group's `name` is the group label in the help screen; it is not the prefix used to invoke the command. When you need to override the display group for a specific command, you can set `group` directly on `@Command`.

### Which style to choose?

| Criterion | Compound names | Resource groups and subcommands |
|---|---|---|
| Invocation | `create-product` | `product create` |
| Best suited for | CLIs with few commands, standalone tasks | CLIs with many actions per resource |
| Scalability | Command count grows flatly with every action | Prefix creates a shared namespace per resource |
| Code organization | Can be grouped by business class | Usually grouped per resource class using `@CommandGroup` |
| Consistency rule | Verb-resource order | Resource prefix – action subcommand |

Avoid mixing both styles within the same group of actions. For example, if you chose `product list`, do not add `show-product` and `product delete` in the same group without a clear reason.

## 5. Use multi-token names directly in `@Command`

Besides `@CommandGroup`, Spring Shell 4 allows declaring multi-token command names in the `name` attribute. You can pass a space-separated string or a string array:

```java
@Command(name = "report export", description = "Export a report.")
public String exportReport(@Option(longName = "format") String format) {
    return "Export as " + format;
}
```

Or:

```java
@Command(name = {"report", "export"}, description = "Export a report.")
public String exportReport(@Option(longName = "format") String format) {
    return "Export as " + format;
}
```

Both representations create a multi-part command name such as `report export`. The `@Command` API also lets you configure aliases as one or more alternative names. When using multi-token names, verify invocation with `help` and command completion so users get the exact structure you intended.

## 6. Name aliases deliberately

An alias is an alternative name for invoking the same command. Aliases are useful when you need backward compatibility with old scripts, want to support a short form, or are gradually transitioning from an old term to a new one.

Example:

```java
@Component
public class ProductCommands {

    @Command(
            name = "list-products",
            alias = {"products"},
            description = "List products."
    )
    public String listProducts() {
        return "Product list";
    }
}
```

Users can invoke `list-products` or `products`; both run the same command.

You should apply the following principles:

- Choose a single canonical name for documentation, examples, and new scripts.
- Only add an alias for a concrete reason: backward compatibility, a well-known abbreviation, or an old name needing a transition period.
- Aliases must be memorable, must not collide with other commands, and must not confuse users with a different action.
- Document aliases in help or upgrade guides; if an alias is temporary, plan for its removal.
- Do not create multiple aliases that are merely spelling variants with no practical value.

Before renaming a command already used in scripts, treat that name as part of an interface contract. You can keep the old name as an alias during a transition period, update documentation, and announce when support for the alias will end.

## 7. Command names and option names must complement each other

The command name describes the primary action. Options describe how to execute it or the specific scope of that action. Avoid baking every detail into the command name.

Examples:

```text
report export --period=monthly --format=csv
user list --status=active --page-size=50
backup create --target=database --compress=true
```

Each part plays a different role:

- `report export` identifies the action of exporting a report.
- `--period` specifies the reporting period.
- `--format` specifies the output format.
- `user list` identifies the action of listing users.
- `--status` and `--page-size` tune the result set.

Spring Shell distinguishes named options from positional arguments. When a command has multiple parameters or subcommands, prefer named options like `--id`, `--format`, `--page-size` so invocations are readable and avoid relying on argument order. Name options in a consistent kebab-case style, such as `--created-after`, `--include-disabled`.

Do not create multiple commands that differ only by an option value. For example, `export-report-csv` and `export-report-json` can be replaced by `export-report --format=csv` and `export-report --format=json`, unless the two operations genuinely have different workflows or permissions.

## 8. Write descriptions that help users understand the command

Concise names should be paired with clear descriptions. Spring Shell displays descriptions in help output, so a description should state what the command does and which resource it affects.

Example:

```java
@Command(
        name = "delete-user",
        description = "Delete a user by identifier.",
        help = "Deletes the selected user. This operation cannot be undone."
)
public String deleteUser(@Option(longName = "id") String id) {
    return "Deleted user " + id;
}
```

Write descriptions as short sentences starting with a verb and using terminology consistent with the command name. For sensitive or destructive operations, the help text should explain the impact, preconditions, and usage examples. Together, the command name and help answer two questions: which operation is being invoked, and what does that operation affect.

## 9. Naming patterns to avoid

| Unclear name | Issue | Suggested name |
|---|---|---|
| `process` | Does not clarify what is being processed | `process-payment`, `import-orders` |
| `manage-user` | Encompasses too many actions | `user list`, `user create`, `user update` |
| `data` | Indicates neither action nor data type | `export-report`, `validate-config` |
| `user-update` and `user delete` in the same group | Mixes two naming conventions | Choose `update-user`/`delete-user` or `user update`/`user delete` |
| `remove-user` when it actually deletes the account permanently | Verb understates the impact | `delete-user` |
| `do-export` | The word `do` adds no meaning | `export-report` |
| `product-list-all-active` | Stuffs query filters into the command name | `product list --status=active` |

Command names should also not depend on internal implementation details such as Java class names, repository names, SQL table names, or HTTP endpoint paths. Users need to know the business operation, not which class executes it.

## 10. Command naming review checklist

- [ ] Every command has a verb that clearly describes the action.
- [ ] Resources are named using terminology consistent with the domain.
- [ ] Singular/plural nouns accurately reflect whether the operation acts on one object or a collection.
- [ ] Compound names follow a consistent pattern, such as `verb-resource` in kebab-case.
- [ ] If using prefixes and subcommands, resource groups and verbs are ordered consistently.
- [ ] There are no vague commands like `process`, `manage`, or `do` when a specific verb can be used.
- [ ] Aliases have a clear justification, do not conflict, and point to a single command.
- [ ] Options express conditions or execution modes rather than bloating the command name.
- [ ] Descriptions and help clearly explain the impact, with examples for important commands.
- [ ] Verified `help`, direct command invocation, and command-name completion in the shell.
- [ ] Command names are treated as a stable interface whenever scripts or automation users depend on them.

## References

1. [Spring Shell 4 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) – command structure, subcommands, arguments, and options.
2. [Spring Shell 4 – Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html) – command groups, `@CommandGroup`, prefix, and group.
3. [Spring Shell 4 – `@Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html) – `name`, `alias`, `description`, `group`, and `help` attributes.
4. [Command Line Interface Guidelines](https://clig.dev/) – CLI design principles, structuring commands, and reducing usage ambiguity.

Start from how users describe their work: what they want to do and on which resource. Then choose either compound names or resource groups, apply that convention consistently to new commands, and keep aliases deliberate so the CLI stays easy to learn, well-documented in help, and stable when invoked from scripts.
