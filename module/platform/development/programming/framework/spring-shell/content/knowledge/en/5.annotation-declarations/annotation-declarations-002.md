# Command Names, Descriptions, Groups, and Aliases in the Legacy Model

In Spring Shell's legacy annotation model, a Java method annotated with `@ShellMethod` becomes a command. This annotation lets you declare three key pieces of metadata: the command description via `value`, the invocation name via `key`, and the display group via `group`.

The class containing commands is typically annotated with `@ShellComponent` so Spring detects the bean and Spring Shell registers the annotated methods. The Java method name can be used to infer the command name when `key` is omitted. When you need an explicit name or multiple equivalent names, declare `key` explicitly.

This lesson focuses on the legacy `@ShellMethod` and `@ShellComponent` API. The examples follow the Spring Shell 2.x style; check the documentation for your exact release before applying them to a project on a different version line.

## 1. Structure of a Legacy Command Declaration

Minimal example:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class GreetingCommands {

    @ShellMethod("Display a greeting")
    public String hello() {
        return "Hello!";
    }
}
```

There are two annotations with distinct roles:

- `@ShellComponent` marks the class as a place where Spring Shell can look for commands.
- `@ShellMethod` marks a method as a command and supplies metadata for that command.

In the example above, the command is inferred from the method name `hello`. Users can enter `hello` in the shell. The description "Display a greeting" is used in the help output.

A method annotated with `@ShellMethod` remains a regular Java method. It can call services, accept parameters, and return results. The annotation adds the way Spring Shell exposes that method as a command-line interface.

## 2. Command Names: Inferred from the Method Name or Declared with key

The command name is the string a user types in the shell. In the legacy model, there are two ways to determine this name.

### 2.1. Letting Spring Shell Infer the Name from the Method

When `key` is not declared, Spring Shell infers the command key from the method name. CamelCase names are typically converted to kebab-case:

| Java Method Name | Inferred Command Name |
|---|---|
| `hello` | `hello` |
| `listProjects` | `list-projects` |
| `showProjectDetails` | `show-project-details` |
| `createUserAccount` | `create-user-account` |

Example:

```java
@ShellComponent
public class ProjectCommands {

    @ShellMethod("List projects")
    public String listProjects() {
        return "Project list";
    }
}
```

The user invokes the command with:

```text
list-projects
```

Name inference works well for simple commands where the Java method name already describes the action clearly. However, the method name is part of the source code; renaming the method can alter the command name users rely on. For commands exposed to users or scripts, consider declaring `key` explicitly to keep the CLI contract stable.

### 2.2. Declaring the Command Name with key

The `key` attribute lets you specify the command name. Example:

```java
@ShellComponent
public class ProjectCommands {

    @ShellMethod(
        value = "List projects",
        key = "project list"
    )
    public String listProjects() {
        return "Project list";
    }
}
```

The user invokes:

```text
project list
```

The command name is now determined by `key` rather than the `listProjects` method name. This allows the CLI name to reflect domain language while the Java method name continues to follow Java naming conventions.

In a class with multiple commands, choose consistent names by action and resource, such as `project list`, `project show`, `project create`, and `project delete`. A shared leading word helps users discover operations within the same domain.

## 3. Describing Commands with value

The `value` attribute of `@ShellMethod` is the command description. The description is used in help output so users understand what the command does.

You can write the shorthand form:

```java
@ShellMethod("Display project information")
public String showProject() {
    return "Project information";
}
```

Or specify the attribute name explicitly:

```java
@ShellMethod(
    value = "Display information for a project",
    key = "project show"
)
public String showProject() {
    return "Project information";
}
```

Both forms mean the same thing: the string passed to `value` is the description, not the command name. The command name in the second example comes from `key`.

A good description should briefly answer the question "what does this command do?". For example:

| Unclear Description | More Helpful Description |
|---|---|
| `Project` | `List existing projects` |
| `Run` | `Run the data synchronization job` |
| `Delete data` | `Delete a project by identifier` |
| `Update` | `Update the status of a project` |

Descriptions should use concrete verbs and avoid repeating the command name without explaining the action. For high-impact operations, the description should help users recognize the primary effect; detailed conditions and parameters can be explained further in the application's help documentation.

## 4. Organizing Commands with group

The `group` attribute assigns a command to a group. Groups help the help output categorize commands by function or business domain, especially when an application has many commands.

Example:

```java
@ShellComponent
public class ProjectCommands {

    @ShellMethod(
        value = "List projects",
        key = "project list",
        group = "Project"
    )
    public String listProjects() {
        return "Project list";
    }

    @ShellMethod(
        value = "Create a new project",
        key = "project create",
        group = "Project"
    )
    public String createProject() {
        return "Project created";
    }
}
```

Both commands are assigned to the `Project` group. When users view the general help, groups help them recognize commands on the same topic.

You can organize groups by business domain:

| Group | Example Commands |
|---|---|
| `Project` | `project list`, `project show`, `project create` |
| `User` | `user list`, `user disable` |
| `System` | `system status`, `system version` |
| `Maintenance` | `cache clear`, `data export` |

Use short, consistent group names broad enough to hold related commands. Avoid creating a separate group for every single command, as groups then stop helping users discover functionality.

`group` is purely organizational and help metadata. It does not create a namespace for commands, does not restrict access permissions, and does not replace authorization mechanisms. If two commands share the same name, placing them in different groups should not be treated as a way to resolve naming conflicts. Design unique command keys and enforce permissions in the appropriate business or security layer.

## 5. Aliases and Multiple Command Keys

In the legacy model, the `key` attribute accepts an array of strings. Therefore, a single method can be invoked using multiple command keys. This is how you provide aliases for the same operation.

Example:

```java
@ShellComponent
public class ProjectCommands {

    @ShellMethod(
        value = "List projects",
        key = {"project list", "projects", "pl"},
        group = "Project"
    )
    public String listProjects() {
        return "Project list";
    }
}
```

The following invocations all execute the same method:

```text
project list
projects
pl
```

Every key in the array is an accepted name for the command. They do not create separate methods or separate business flows. When a user invokes any of the keys, Spring Shell routes to the same `listProjects` method.

### 5.1. When Should You Use Aliases?

Aliases are useful in several situations:

- **Short names:** provide a shorthand form for frequently used commands, such as `pl` for `project list`.
- **Familiar names:** support users accustomed to an older command name.
- **Script compatibility:** keep an old name during a transition period so existing scripts continue to work.
- **Intentional synonyms:** allow a more memorable alternative name without duplicating logic.

Example keeping compatibility with an old name:

```java
@ShellMethod(
    value = "Export project data",
    key = {"project export", "export-projects"},
    group = "Project"
)
public String exportProjects() {
    return "Project data exported";
}
```

During the transition period, documentation can guide new users toward `project export`, while legacy scripts still invoke `export-projects`. Before removing an old alias, check which scripts and users still depend on it.

### 5.2. Alias Design Guidelines

Avoid creating too many aliases for one command. A long list of nearly identical spellings makes help harder to read and increases the cost of maintaining the CLI contract.

Follow these guidelines:

1. Keep one easy-to-understand name as the primary invocation in documentation.
2. Only add an alias when there is a clear usage need.
3. Use short aliases for popular commands, but avoid cryptic abbreviations.
4. Never use the same key for multiple commands.
5. When keeping a legacy alias, document the reason and the plan for maintaining or removing it.
6. Test both multi-word names and abbreviated names in the actual shell.

One point to remember: when declaring `key`, list all the names you want to support. Do not assume the method-derived name automatically remains available as an extra alias. If you want to keep both the inferred name and a new name, include both in the key list and verify the behavior on your exact Spring Shell version.

## 6. Combining Name, Description, Group, and Aliases

A complete declaration can set all three attributes on `@ShellMethod`:

```java
package com.example.projectcli.command;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectCommands {

    @ShellMethod(
        value = "Display project information",
        key = {"project show", "pshow"},
        group = "Project"
    )
    public String showProject() {
        return "Project information";
    }

    @ShellMethod(
        value = "List projects",
        key = {"project list", "projects", "pl"},
        group = "Project"
    )
    public String listProjects() {
        return "Project list";
    }

    @ShellMethod(
        value = "Create a new project",
        key = "project create",
        group = "Project"
    )
    public String createProject() {
        return "Project created";
    }
}
```

You can read each command's metadata as follows:

| Java Method | Declared key | value (description) | group |
|---|---|---|---|
| `showProject` | `project show`, `pshow` | Display project information | `Project` |
| `listProjects` | `project list`, `projects`, `pl` | List projects | `Project` |
| `createProject` | `project create` | Create a new project | `Project` |

Looking at the metadata, developers can clearly distinguish:

- The method name is the identifier in Java code.
- `key` is the name users enter to invoke the command.
- `value` is the description displayed in help.
- `group` is the label categorizing the command in help.
- Multiple elements in `key` allow multiple ways to invoke the same command.

Separating these roles lets you rename a method internally while preserving the CLI name whenever `key` is declared explicitly.

## 7. How Spring Shell Uses Metadata

When the application starts, Spring discovers `@ShellComponent` classes. Spring Shell inspects methods annotated with `@ShellMethod`, reads their metadata, and registers the corresponding commands.

The processing flow can be illustrated as follows:

```text
ApplicationContext starts
          |
          v
Discover @ShellComponent classes
          |
          v
Inspect @ShellMethod methods
          |
          v
Collect key, value, and group
          |
          v
Register commands and accepted keys
          |
          v
Display metadata in help
          |
          v
User invokes a key
          |
          v
Spring Shell executes the corresponding Java method
```

Metadata has two main effects:

- **Command discovery:** names, descriptions, and groups help users see which commands are available and what purpose they serve.
- **Command routing:** keys tell Spring Shell which method to invoke when a user enters a command.

The description and group do not dictate execution logic. Aliases also do not change business outcomes; they simply provide additional routes to the same command.

## 8. Common Declaration Mistakes

**Confusing value with the command name.** In `@ShellMethod`, `value` is for the description. If you need to specify an explicit CLI name, use `key`.

**Assuming the command name always equals the method name.** When `key` is present, the declared keys determine how the command is invoked. Only when `key` is absent does Spring Shell infer the name from the method according to the version's rules.

**Renaming a method and unintentionally changing the CLI.** If the command name is inferred, renaming the method can change the user-facing interface. For commands that must remain stable, declare `key` explicitly and test the invocations.

**Using duplicate aliases.** A single key should route to a single command. Avoid declaring the same key on multiple methods or using overly generic aliases like `list` or `show` when the application spans multiple business domains.

**Treating group as if it were a namespace.** Groups only assist categorization and help display. Command names must still be designed clearly and without collisions.

**Overly generic descriptions.** Strings like `Run command` or `Project` do not tell the user the effect. Use concrete verbs and describe the target object.

**Declaring too many aliases.** Excess aliases make the interface harder to learn and harder to maintain. Keep only alternative names that users or external systems genuinely need.

**Mixing legacy APIs with the newer line's APIs.** `@ShellMethod` belongs to the legacy annotation model; newer Spring Shell lines may use the `@Command` model with different attributes. Do not copy `value`, `key`, and `group` verbatim onto the new annotation by guesswork. Check the documentation and packages of the dependency you are using.

## 9. Checklist for Declaring Command Metadata

- [ ] The command class is annotated with `@ShellComponent`.
- [ ] Each command method is annotated with `@ShellMethod`.
- [ ] The command name is deliberately inferred or explicitly declared with `key`.
- [ ] `value` accurately describes the action and primary effect.
- [ ] `group` is used consistently so users can easily discover commands.
- [ ] Every alias has a clear usage purpose.
- [ ] There are no duplicate keys across commands.
- [ ] Names used in documentation or scripts have been tested in the shell.
- [ ] Annotation APIs and packages match the project's Spring Shell version.

In the legacy model, `@ShellMethod` is where a command's basic contract is published: what name users invoke it by, what help describes, and which group it belongs to. Treat keys as the public interface of your CLI. With stable names, clear descriptions, and intentional groups and aliases, your application stays easy to learn, easy to automate, and easy to maintain as the codebase evolves.
