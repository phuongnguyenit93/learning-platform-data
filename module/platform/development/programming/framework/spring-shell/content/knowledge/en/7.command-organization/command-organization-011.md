# Rules for Handling Duplicate Names or Ambiguous Prefixes

When a Spring Shell application has many commands, naming must be managed as part of CLI design. Two commands using the same name, an alias colliding with another command's name, or a parent command acting simultaneously as the path to a subcommand can leave users unsure which command will execute. Overly similar names also hurt command discoverability through help and auto-completion.

Spring Shell represents a command as a path of one or more words. For example, `user create` is a command with a two-part name; `user delete` is a different command sharing the same leading word. Two commands sharing an initial word do not automatically collide. What must be controlled is the entire command path, aliases, parent-child relationships, and how users distinguish choices.

This lesson covers common naming conflicts, how Spring Shell structures command paths, version-specific limitations to watch for, naming and alias design rules, and a pre-release verification workflow.

## 1. Distinguishing command names, aliases, groups, and prefixes

Before resolving conflicts, distinguish the elements that can appear together in configuration.

| Element | Meaning | Example |
|---|---|---|
| Command name | Primary path to invoke the command | `user create` |
| Alias | Alternative name for the same command | `user new` |
| Leading word of command path | First segment in a multi-word path | `user` in `user create` |
| Subcommand | Subsequent segment in the command path | `create` in `user create` |
| Group | Display group in help | `User Management` |
| Option | Named parameter after the command | `--email`, `-e` |

For example, the following two commands share a leading word yet have distinct paths:

~~~text
user create
user delete
~~~

They are two separate commands. The word `user` helps users recognize the functional group, while the next word specifies the exact action.

Conversely, two declarations that both produce the path `user create` represent a primary-name conflict. A similar conflict arises if the first command declares alias `user new` while the second uses `user new` as its primary name.

A group used only to categorize commands in help is not necessarily part of the command name. Check the API in use to know whether an attribute changes the command path or only changes display formatting.

## 2. How Spring Shell interprets command paths

Spring Shell treats a command name as a space-separated sequence of words. In Spring Shell 3.x's programmatic registration model, separate name tokens can be passed to the builder:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("user", "create")
        .build();
~~~

This describes the command path `user create`. In Spring Shell 3.1.x's new annotation model, `@Command` can be placed at the class level to declare a shared prefix, while methods declare the remainder:

~~~java
import org.springframework.shell.command.annotation.Command;

@Command(command = "user")
class UserCommands {

    @Command(command = "create")
    String create() {
        return "User created";
    }

    @Command(command = "delete")
    String delete() {
        return "User deleted";
    }
}
~~~

The two methods produce the commands `user create` and `user delete`.

In a Spring Boot application, enable command target registration with `@CommandScan` on the configuration/startup class or use `@EnableCommand` to list command classes. Example:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.command.annotation.CommandScan;

@SpringBootApplication
@CommandScan
public class CliApplication {
    public static void main(String[] args) {
        SpringApplication.run(CliApplication.class, args);
    }
}
~~~

In the legacy annotation model, `@ShellMethod(key = ...)` specifies the command name directly. The `key` attribute accepts multiple values to register aliases for the same method:

~~~java
@ShellComponent
public class UserCommands {

    @ShellMethod(
        value = "Create a user.",
        key = {"user create", "user new"}
    )
    public String createUser() {
        return "User created";
    }
}
~~~

In this example, `user create` is the application's canonical primary name and `user new` is an alias. Both invoke the same method.

### 2.1. How the parser processes paths and parameters

Syntactically, a command line follows the general structure:

~~~text
CommandName [SubCommandName]* [Option | Argument]*
~~~

Example:

~~~text
user create --email linh@example.com --active true
~~~

The `user create` portion identifies the command path. The remaining tokens are parsed as options or arguments according to the command's metadata.

Do not rely on users typing a partial name like `user cr` and expecting the shell to infer `user create`. Command design should rely on full paths; completion can help users discover and pick the remaining tokens. Suggestion mechanisms should not be mistaken for alternative name-resolution rules.

### 2.2. Identical prefixes do not mean duplicate names

The following examples share an initial word yet represent distinct paths:

~~~text
project list
project lock
project log
~~~

Users can still tell them apart by the second word. However, when many commands have similar names, write clear descriptions and keep naming conventions consistent.

The following cases are much more error-prone:

~~~text
project user
project users
project user-group
~~~

Even though the strings differ, users can mistype or struggle to remember them. Pick consistent rules for singular/plural forms, hyphens, and action naming across the entire application.

## 3. Types of conflicts to detect

### 3.1. Full command name collision

Two components both registering `user create` is a direct collision:

~~~java
@ShellMethod(key = "user create")
public String createUser() {
    return "Created by UserCommands";
}
~~~

~~~java
@ShellMethod(key = "user create")
public String createUserFromAdmin() {
    return "Created by AdminCommands";
}
~~~

Users have no clear way to choose the desired implementation because both publish the exact same path. This can occur when commands are declared across multiple classes, multiple modules, or registered via both annotations and code.

Do not assume a later registration always overrides an earlier one, or that one registration source always wins. If your version's documentation does not guarantee conflict-resolution ordering, it is not a stable contract for the application to rely on.

**Rule:** each command path has a single owner within a running shell configuration.

### 3.2. Alias colliding with another command name

An alias is also a callable name. Therefore, aliases must undergo the same uniqueness checks as primary names.

Example:

| Command | Primary name | Alias |
|---|---|---|
| Create user | `user create` | `user new` |
| Create group | `group create` | `user new` |

Here, `user new` is both an alias of the first command and an alternative name declared for the second command. Users cannot tell which action will run.

When designing aliases, check for collisions against:

- Primary names of all commands.
- Aliases of other commands.
- Built-in Spring Shell commands.
- Commands added dynamically while the application runs.

Aliases should be short, memorable, and carry the same meaning as the primary name. Avoid creating an alias just to reuse a common word already claimed elsewhere.

### 3.3. Collision between parent and child commands

A path can be extended into multi-level commands. However, not every parent-child combination can be registered simultaneously.

Example of a conflict-prone structure:

~~~text
project user
project user detail
~~~

If `project user` is both a standalone executable command and a prefix for `project user detail`, the shell must distinguish whether the user wants to run the parent command or continue typing a subcommand.

Spring Shell 3.4's command registration documentation explicitly notes a limitation: registering both `command1 sub1` and `command1 sub1 subsub1` as two commands in the described structure is not supported simultaneously. Check the documentation for the exact Spring Shell version your project uses before designing nested parent-child paths.

A safe organization keeps executable actions on the leaf branches:

~~~text
project user list
project user show
project user create
project user delete
~~~

If you need a separate action at the parent level, pick an explicit action name:

~~~text
project user overview
project user list
project user show
~~~

Do not register an executable command at a node simultaneously used as a parent for deeper commands unless your running version explicitly supports that structure.

### 3.4. Collisions caused by class-level prefixes

A prefix declared at the class level applies to multiple methods. When multiple classes declare the same prefix, inspect all resulting paths after composition.

Example:

~~~java
@Command(command = "user")
class UserCommands {

    @Command(command = "create")
    String create() {
        return "User created";
    }
}
~~~

~~~java
@Command(command = "user")
class AdminUserCommands {

    @Command(command = "create")
    String createAsAdmin() {
        return "Admin user created";
    }
}
~~~

Both methods yield the path `user create`. Putting them in separate Java classes does not make their command names different.

Split prefixes by functional area or rename the branch:

~~~text
user create
admin user create
~~~

A class can house multiple related commands, yet its prefix must be treated as part of the command-name contract.

### 3.5. Option name collisions

Command names may not collide while options still make invocations confusing. For example, two options might share the short name `-f` with opposite or unrelated meanings across commands frequently run side by side.

Within a single command, every option needs a clear name and short aliases that do not collide with other options. Across commands, keep consistent meanings for shared options:

| Meaning | Suggested long name | Suggested short name |
|---|---|---|
| File path | `--file` | `-f` |
| Output format | `--format` | `-o` |
| Deployment environment | `--environment` | `-e` |
| Verbose output | `--verbose` | `-v` |

This is an application convention, not a mandatory global Spring Shell naming table. What matters is that a short option never carries conflicting meanings within the same command and stays documented consistently across related commands.

## 4. Distinguish command prefixes from groups and option prefixes

The word "prefix" can refer to several distinct concepts. Confusing them causes developers to think they changed a display group when the command name actually stayed fixed, or vice versa.

### 4.1. Command prefix

A command prefix is part of the invocation path—for example, `user` in `user create`.

In Spring Shell 3.1.x's new annotation model, `@Command(command = "user")` can be placed at the class level so child methods inherit the leading segment of the command name.

In Spring Shell 4.x, `@CommandGroup` provides a `prefix` attribute to supply a shared prefix for commands in the group. Exact configuration differs across API generations.

### 4.2. Groups only organize help

Groups cluster related commands when displaying help listings. For example, the `User Management` group can hold `user create`, `user list`, and `user delete`.

A group name does not automatically become a command path. In Spring Shell 3.1 legacy annotations, `@ShellCommandGroup` categorizes commands in help, whereas `@ShellMethod(key = ...)` defines the invocation name.

### 4.3. Option prefix

In the legacy model, `@ShellMethod`'s `prefix` attribute relates to prefixing named parameters. It is not a command group prefix.

For example, options typically use forms like `--email` or `-e`. Changing the option prefix does not change the `user create` command path.

| Configuration | Effect |
|---|---|
| Class-level command path / prefix | Changes command invocation name |
| Alias / additional keys | Adds alternative invocation names for the same command |
| Group | Changes grouping in help output |
| Option prefix | Changes how options are recognized |
| Short/long option name | Changes command parameter names |

## 5. Naming rules to prevent ambiguity

A simple rule set prevents most conflicts before commands are even registered.

### 5.1. Use a consistent verb-and-object structure

Prefer names that describe the action:

~~~text
user create
user list
user show
user update
user delete
~~~

Do not mix multiple naming styles within the same domain:

~~~text
user-create
list-users
user show
deleteUser
~~~

All of these may be syntactically valid, yet they force users to learn different conventions. Pick one style such as `resource action` or `action resource` and apply it consistently.

### 5.2. Use specific words in distinguishing positions

Overly vague words like `run`, `do`, `process`, and `manage` make commands unclear on their own. Add concrete context:

| Overly generic name | Clearer name |
|---|---|
| `data run` | `data import` |
| `user process` | `user deactivate` |
| `project manage` | `project archive` |
| `report do` | `report export` |

### 5.3. Avoid nearly identical names with minor differences

Pairs like `user show` and `user shows`, `config set` and `config setup`, or `service start` and `service status` invite typos.

If two actions differ in business meaning, pick clearly distinguishable verbs and describe them well in help.

### 5.4. Standardize singular, plural, and separators

Pick one rule for resource names:

- `user list`, `user show`, `user create` using singular resource names.
- Or `users list`, `users show`, `users create` if the application standardized on plural.

Do not mix `user list` with `users create` without a reason.

For multi-word names, choose a consistent notation such as `access-token rotate` or `access token rotate`. Consider typing comfort, completion, scripts, and documentation.

### 5.5. Avoid overly short or overly generic aliases

Aliases like `ls`, `rm`, `go`, or `new` may be easy to remember yet easily clash with built-in commands or commands from other modules. Add aliases only when they genuinely speed up common workflows.

If an alias is retained for compatibility with an older version, document which aliases are maintained and their planned removal schedule.

## 6. Example of a conflict-free command organization

Suppose a CLI manages users, groups, and access permissions. Command paths can be designed as follows:

~~~text
user list
user show
user create
user update
user delete

group list
group show
group create
group add-member
group remove-member

access grant
access revoke
access list
~~~

The commands share leading words yet branch cleanly. No command names collide, and no executable command serves as a prefix for a deeper command.

### 6.1. Legacy annotation example

~~~java
@ShellComponent
public class UserCommands {

    @ShellMethod(
        value = "Create a user.",
        key = {"user create", "user new"}
    )
    public String createUser(
            @ShellOption(value = "--name") String name) {
        return "Created user " + name;
    }

    @ShellMethod(
        value = "List users.",
        key = "user list"
    )
    public String listUsers() {
        return "User list";
    }

    @ShellMethod(
        value = "Delete a user.",
        key = "user delete"
    )
    public String deleteUser(
            @ShellOption(value = "--id") long id) {
        return "Deleted user " + id;
    }
}
~~~

Here, `user new` is an alias for `user create`. Do not declare `user new` as a different command in another class or module.

### 6.2. New annotation example in Spring Shell 3.1.x

~~~java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command(command = "user")
class UserCommands {

    @Command(command = "create")
    String create(
            @Option(longNames = "name") String name) {
        return "Created user " + name;
    }

    @Command(command = "list")
    String list() {
        return "User list";
    }

    @Command(command = "delete")
    String delete(
            @Option(longNames = "id") long id) {
        return "Deleted user " + id;
    }
}
~~~

The `user` prefix applies to the command methods in the class, creating paths `user create`, `user list`, and `user delete`.

If another class also declares prefix `user`, inspect that class's methods to guarantee it does not recreate already existing paths.

### 6.3. Programmatic registration example

~~~java
CommandRegistration createUser = CommandRegistration.builder()
        .command("user", "create")
        .description("Create a user")
        .withTarget()
            .function(context -> "User created")
            .and()
        .build();

CommandRegistration listUsers = CommandRegistration.builder()
        .command("user", "list")
        .description("List users")
        .withTarget()
            .function(context -> "User list")
            .and()
        .build();
~~~

When registering commands in code, verify registration names before adding them to the catalog. If commands originate from multiple modules, centralize naming and registration in a dedicated configuration class or catalog manager.

## 7. How to resolve conflicts once detected

When two commands have colliding names or aliases, resolve them in order:

1. Identify the registration source of each entry: annotation, programmatic bean, customizer, resolver, or dynamic registration.
2. Determine the full primary name, aliases, and prefixes after composition.
3. Decide which command owns the business action.
4. Choose a single unique primary name.
5. Rename the remaining command or move it to another functional branch.
6. If compatibility is required, keep an alias only if that alias is unused elsewhere.
7. Update help, completion, scripts, and user documentation.
8. Test both the primary name and aliases after the change.

Do not attempt to resolve conflicts merely by renaming Java classes. Class names do not determine command paths when annotations or builders declare an explicit name.

### 7.1. Example renaming a duplicate command

Before fixing:

~~~text
user create
user create
~~~

After separating responsibilities:

~~~text
user create
admin user create
~~~

The first command serves regular users. The second serves administrative operations. Services must still enforce admin permissions on execution.

### 7.2. Example resolving a duplicate alias

Before fixing:

~~~text
user create  alias: user new
group create alias: user new
~~~

After fixing:

~~~text
user create   alias: user new
group create  alias: group new
~~~

The new alias should reflect the same business domain as its primary command.

### 7.3. When keeping an old name is necessary

If a command is renamed while users already have scripts calling the old name, keep the old name as an alias during a transition window:

~~~text
Primary name: user create
Compatibility alias: user add
~~~

Communicate how long the old alias will be maintained. Before removing the alias, audit scripts, docs, and internal automation using that name.

## 8. Reducing ambiguity between commands and parameters

Not every parsing ambiguity comes from command paths. Some conflicts stem from options and positional arguments.

Example:

~~~text
report export json
~~~

The `json` token might be interpreted as a positional argument. If a command takes several positional parameters, users struggle to tell whether that token represents a format, filename, or another value.

Prefer named options:

~~~text
report export --format json --file report.json
~~~

Spring Shell supports long options like `--format=json` or `--format json`, along with short options as configured. Using named options makes calls self-explanatory and avoids relying on token position.

With multi-level commands, it is even more important to avoid undocumented positional arguments. Declare appropriate arity, data types, and default values.

### 8.1. Quote values containing spaces

Command tokens are separated by whitespace. If an option or argument value contains spaces, wrap it in quotes according to your Spring Shell version's parser rules:

~~~text
user create --display-name "Nguyen Van An"
~~~

Do not arbitrarily place spaces inside a command token. Spaces inside command paths signify separators between name segments.

## 9. Checking conflicts with help and completion

After registering commands, inspect them from the user's point of view.

### 9.1. Use help to inspect all command names

~~~text
shell:> help
~~~

Check:

- Are there two lines with duplicate command names?
- Do aliases appear on the intended commands?
- Are related commands grouped sensibly?
- Are descriptions distinct enough for users to choose accurately?
- Are there old or experimental commands that should not be exposed?

You can run `help user create` to inspect detailed information for a command:

~~~text
shell:> help user create
~~~

For multi-word commands, supply the full command path when requesting help.

### 9.2. Use tab completion to explore branches

Completion shows users the choices available at the current cursor position. Test completion at every level:

~~~text
shell:> user <TAB>
shell:> user cr<TAB>
~~~

Suggestions may vary by configuration and version. When multiple commands have similar names, check whether completion gives users enough context to distinguish them.

Completion is only an input aid. Never rely on completion to mask duplicate or confusing command names.

### 9.3. Check built-in commands

Spring Shell includes built-in commands such as `help`, `history`, `clear`, `quit`, `exit`, `version`, and `script` depending on configuration. Before naming application commands, review the existing command list to avoid overriding or altering the experience of built-in commands.

If an application intentionally replaces a built-in command, define the expected behavior explicitly and test it separately. Avoid using common names like `help` or `exit` for ordinary business operations.

## 10. Testing command naming rules

Testing should cover both configuration validation and real invocation checks. Visual inspection of a name list is not enough when commands arrive from multiple modules.

### 10.1. Inspect the catalog after startup

With the programmatic model, you can inspect registrations from `CommandCatalog` to verify registered primary names. If aliases exist, place aliases into the same name set used for duplicate detection.

You can structure a check along these lines:

~~~java
import java.util.HashSet;
import java.util.Set;
import org.springframework.shell.command.CommandAlias;
import org.springframework.shell.command.CommandRegistration;

Set<String> registeredNames = new HashSet<>();

for (CommandRegistration registration : commandCatalog.getRegistrations().values()) {
    String commandName = registration.getCommand();

    if (!registeredNames.add(commandName)) {
        throw new IllegalStateException(
                "Duplicate command name: " + commandName);
    }

    for (CommandAlias alias : registration.getAliases()) {
        String aliasName = alias.getCommand();
        if (!registeredNames.add(aliasName)) {
            throw new IllegalStateException(
                    "Duplicate command name or alias: " + aliasName);
        }
    }
}
~~~

This snippet checks primary names and aliases in the current catalog snapshot. Because the snapshot reflects only active registrations, to catch both colliding registrations before one can replace or shadow the other, validate the incoming registration list at a central point before calling `register(...)`. You may also apply project-specific normalization rules, though do not assume Spring Shell handles case sensitivity or whitespace according to custom application rules.

### 10.2. Test command paths and aliases

For every command, include test cases for:

- Primary name invokes the right target.
- Aliases invoke the exact same target.
- Similar unregistered names do not accidentally invoke another command.
- Commands sharing a prefix remain distinguishable by the next token.
- Parent and child commands do not form structures unsupported by the Spring Shell version.
- Built-in commands continue functioning properly.
- Help displays accurate names and descriptions.

### 10.3. Test when multiple registration sources exist

If the application uses annotations, `CommandRegistration` beans, `CommandCatalogCustomizer`, `CommandResolver`, or dynamic registration, verify the catalog after all sources have been applied.

Pay special attention when:

- A new module is enabled.
- Plugins are loaded or unloaded.
- A legacy alias is added for compatibility.
- A command moves from annotations to programmatic registration.
- Environment configuration alters the active command set.

Do not test command classes only in isolation, because conflicts may appear only when all modules boot together.

## 11. Command naming design checklist

- [ ] Every command has a unique primary path.
- [ ] Aliases do not collide with primary names or aliases of other commands.
- [ ] Class-level prefixes have been composed into full command paths before checking.
- [ ] Parent and child commands are not registered in a structure unsupported by the current version.
- [ ] Commands sharing an initial word have sufficiently clear subsequent tokens.
- [ ] Command names follow consistent rules for verbs, resources, singular/plural forms, and separators.
- [ ] Help groups are clearly distinguished from command prefixes.
- [ ] Options have clear names; ambiguous positional arguments are minimized.
- [ ] Legacy aliases have a compatibility purpose and a retirement plan.
- [ ] Built-in command names are not accidentally shadowed.
- [ ] Help and completion help users find the right command.
- [ ] All registrations are verified after all modules are loaded.

## 12. Conclusion

Command collisions in Spring Shell must be evaluated across the full invocation path, including primary names, aliases, and prefixes added via classes or configuration. Two commands sharing a leading word do not necessarily collide, yet identical full paths or colliding aliases make the CLI unpredictable.

A stable design requires a single owner per command path, meaningful and unique aliases, parent-child structures compatible with version limits, and consistent conventions for options and arguments. Use `help`, completion, and post-startup catalog checks to verify the real user experience.

## References

- [Spring Shell 3.1 Reference: Commands and Registration](https://docs.spring.io/spring-shell/docs/3.1.0/docs/index.html)
- [Spring Shell 3.1 Reference: Organizing Commands](https://docs.spring.io/spring-shell/docs/3.1.0/docs/index.html)
- [Spring Shell 3.1 API: `@Command`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/annotation/Command.html)
- [Spring Shell 3.1 API: `CommandCatalog`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandCatalog.html)
- [Spring Shell 3.1 API: `CommandAlias`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandAlias.html)
- [Spring Shell 3.4 Reference: Command Registration](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [Spring Shell 4.0.3 Reference: Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.0.2 Reference: Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
