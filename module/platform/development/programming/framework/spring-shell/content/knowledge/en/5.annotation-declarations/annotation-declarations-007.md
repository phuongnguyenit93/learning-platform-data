# Differences Between the 3.x command Attribute and the 4.x name Attribute

Spring Shell 3.x and 4.x both provide an annotation-based command declaration model using `@Command`, but the attribute used to specify the command path changed. In Spring Shell 3.x, the attribute is `command`; starting in Spring Shell 4.x, the corresponding attribute is `name`.

This is an API change you must address when upgrading source code. For example, `@Command(command = "project list")` in 3.x must become `@Command(name = "project list")` in 4.x. Renaming the attribute alone is not sufficient for every project: the annotation package changed, class-level prefix declaration changed, and several 3.x legacy annotations were removed.

This lesson focuses on the `@Command` annotation in the new declarative model across Spring Shell 3.x and 4.x. Do not confuse it with the legacy `@ShellMethod` annotation, which uses `key` to declare the command name.

## 1. Comparing the Two APIs by Version

| Aspect | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Command declaration annotation | `@Command` | `@Command` |
| Package | `org.springframework.shell.command.annotation` | `org.springframework.shell.core.command.annotation` |
| Command name attribute | `command` | `name` |
| Attribute data type | `String[]` | `String[]` |
| Used on methods | Yes | Yes |
| Used on classes for a shared prefix | Yes | No |
| Class-level group and prefix | `@Command(command = "...", group = "...")` | `@CommandGroup(prefix = "...", name = "...")` |
| Command alias | `alias` | `alias` |

In 3.x, `command` can be declared at both the class and method levels. The class-level value serves as a prefix for method-level commands. In 4.x, `@Command` only marks methods; grouping commands with a shared prefix and group name at the class level moved to `@CommandGroup`.

These APIs belong to two different version lines. Do not put both attribute names on a single annotation expecting them to be aliases: the compiler only accepts attributes present in the API provided by the current dependency.

## 2. Spring Shell 3.x: Using the command Attribute

In Spring Shell 3.x, the declarative annotation lives in the package:

```java
import org.springframework.shell.command.annotation.Command;
```

Example of a full command declaration:

```java
import org.springframework.shell.command.annotation.Command;

public class ProjectCommands {

    @Command(
        command = "project list",
        description = "List projects"
    )
    public String listProjects() {
        return "Project list";
    }
}
```

Here:

- `command = "project list"` defines the command path users enter.
- `description` describes the functionality in help output.
- The Java method `listProjects()` is the execution target when the command is invoked.

The `command` attribute has type `String[]`. You can pass the entire path in one string or split it into segments:

```java
@Command(command = "project list")
public String listProjects() {
    return "Project list";
}
```

Equivalent declaration:

```java
@Command(command = {"project", "list"})
public String listProjects() {
    return "Project list";
}
```

Spring Shell combines the segments into the `project list` command. The array style is helpful when you want to highlight path hierarchy clearly; the single-string style is convenient when the command name is already written in full.

### 2.1. Setting a Class-Level Prefix in 3.x

An important feature of the 3.x API is that `@Command` can be placed on a class to declare a shared prefix:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
@Command(
    command = "project",
    group = "Project Commands"
)
public class ProjectCommands {

    @Command(
        command = "list",
        description = "List projects"
    )
    public String listProjects() {
        return "Project list";
    }

    @Command(
        command = "show",
        description = "Display project details"
    )
    public String showProject() {
        return "Project details";
    }
}
```

The class-level `project` prefix combines with the method-level command names. The resulting commands are:

```text
project list
project show
```

The `Project Commands` group is also inherited by commands in the class. This is how 3.x organizes related commands into one class and reuses shared metadata.

In 3.x's annotation registration model, command targets still need to be registered. With Spring Boot, you can use `@CommandScan`; for explicit configuration, use `@EnableCommand` to list command classes. Declaring `@Command` by itself does not automatically register every class.

## 3. Spring Shell 4.x: Using the name Attribute

In Spring Shell 4.x, the new annotation lives in the package:

```java
import org.springframework.shell.core.command.annotation.Command;
```

The `command` attribute was renamed to `name`. The 3.x example:

```java
@Command(
    command = "project list",
    description = "List projects"
)
public String listProjects() {
    return "Project list";
}
```

becomes in 4.x:

```java
@Command(
    name = "project list",
    description = "List projects"
)
public String listProjects() {
    return "Project list";
}
```

The value's meaning is unchanged: `name` defines the command path. Its data type remains `String[]`, so you can write:

```java
@Command(name = "project list")
public String listProjects() {
    return "Project list";
}
```

or:

```java
@Command(name = {"project", "list"})
public String listProjects() {
    return "Project list";
}
```

In 4.x, if `name` is omitted, the method name may be used as the command name. When a command is part of a public interface or called by scripts, declare `name` explicitly so renaming a method does not inadvertently change the CLI name.

## 4. Moving Class-Level Prefixes to CommandGroup in 4.x

Spring Shell 4.x no longer permits placing `@Command` on a class. The annotation applies only to methods. Thus, a 3.x example like:

```java
@Component
@Command(command = "project", group = "Project Commands")
public class ProjectCommands {

    @Command(command = "list", description = "List projects")
    public String listProjects() {
        return "Project list";
    }
}
```

must migrate to `@CommandGroup`:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(
    prefix = "project",
    name = "Project Commands"
)
public class ProjectCommands {

    @Command(
        name = "list",
        description = "List projects"
    )
    public String listProjects() {
        return "Project list";
    }

    @Command(
        name = "show",
        description = "Display project details"
    )
    public String showProject() {
        return "Project details";
    }
}
```

`@CommandGroup` was added in Spring Shell 4.0.2. If a project is on 4.0.0 or 4.0.1, verify the specific release before using this annotation and pick a 4.x version that supports it.

The generated commands remain:

```text
project list
project show
```

The attributes of `@CommandGroup` have distinct roles:

- `prefix` is the leading segment of the command path applied to methods in the group.
- `name` is the group name displayed in help.
- `description` can describe the command group.

Consequently, `@CommandGroup(name = "Project Commands")` does not set the command name. Command names still live in `@Command(name = "...")` on each method. If you only want to group commands without a prefix, omit `prefix` and set only `name`.

If a single command belongs in a different group, declaring `group` directly on the method's `@Command` can override the group inherited from `@CommandGroup`.

## 5. Comparing Before and After the Upgrade

Suppose an application exposes `project list` and `project show`.

### 5.1. 3.x Source Code

```java
package com.example.projectcli.command;

import org.springframework.shell.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
@Command(command = "project", group = "Project Commands")
public class ProjectCommands {

    @Command(
        command = "list",
        description = "List projects"
    )
    public String listProjects() {
        return "Project list";
    }

    @Command(
        command = "show",
        description = "Display project details"
    )
    public String showProject() {
        return "Project details";
    }
}
```

### 5.2. 4.x Source Code

```java
package com.example.projectcli.command;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(
    prefix = "project",
    name = "Project Commands"
)
public class ProjectCommands {

    @Command(
        name = "list",
        description = "List projects"
    )
    public String listProjects() {
        return "Project list";
    }

    @Command(
        name = "show",
        description = "Display project details"
    )
    public String showProject() {
        return "Project details";
    }
}
```

### 5.3. Migration Mapping Table

| 3.x Source Code | 4.x Source Code | Meaning |
|---|---|---|
| Import `org.springframework.shell.command.annotation.Command` | Import `org.springframework.shell.core.command.annotation.Command` | New package |
| `@Command(command = "project list")` | `@Command(name = "project list")` | Renamed attribute |
| `@Command(command = "project")` on class | `@CommandGroup(prefix = "project", ...)` | Migrated class-level prefix |
| `group = "Project Commands"` on class-level `@Command` | `name = "Project Commands"` on `@CommandGroup` | Migrated group name |
| `@Command(command = "list")` on method | `@Command(name = "list")` on method | Renamed command name attribute |
| `alias = "..."` | `alias = "..."` | Alias remains a separate attribute |

Migration should preserve user-visible behavior: command paths, descriptions, groups, and aliases. After modifying source code, recheck help output and invoke every command to verify old invocations still work as expected.

## 6. Distinguishing name, alias, description, and group in 4.x

When moving to 4.x, do not merge different metadata fields into a single attribute. Each attribute has its own responsibility:

| Attribute | Role | Example |
|---|---|---|
| `name` | Primary command path | `project list` |
| `alias` | Alternative names to invoke the same command | `projects` |
| `description` | Short description shown in help | `List projects` |
| `help` | Detailed usage instructions | Syntax, examples, and notes |
| `group` | Help group for the command | `Project Commands` |

Example:

```java
@Command(
    name = "project list",
    alias = {"projects", "pl"},
    description = "List projects",
    help = "Display existing projects. Example: project list",
    group = "Project Commands"
)
public String listProjects() {
    return "Project list";
}
```

Users invoke the primary command with `project list`, or use the aliases `projects` and `pl`. Alternative names belong in `alias`; do not stuff aliases into `name` just to offer multiple ways to call the command, because the two attributes carry distinct meanings in the 4.x API.

For shared prefixes, use `@CommandGroup`. For command-specific aliases, use `alias` on the method. This keeps both the command structure and alternative names explicit.

In 3.x, `alias` could also be placed at the class level and combined with method-level aliases. In 4.x, `@Command` only sits on methods, so aliases are declared per command; `@CommandGroup` only manages the prefix and group metadata, not class-level alias prefixes.

## 7. Related Changes to Watch During an Upgrade

Changing `command` to `name` is the most visible edit, but upgrading from 3.x to 4.x brings several related changes to command declaration and registration.

### 7.1. Annotation Package Changes

The new 4.x annotations live in `org.springframework.shell.core.command.annotation`. Therefore, besides renaming attributes, you must update imports. Your IDE may mistakenly suggest an annotation with the same simple name from an older dependency if 3.x libraries are still on the classpath.

### 7.2. @Command Is No Longer Allowed on Classes

In 3.x, `@Command` could annotate both classes and methods. In 4.x, the annotation target is methods only. Leaving `@Command` on a class causes a compilation error. Move shared prefixes and group names to `@CommandGroup`.

### 7.3. Command Registration in Spring Boot Changed

In 3.x, the annotation model required `@EnableCommand` or `@CommandScan` to register command targets; with Spring Boot, `@CommandScan` scanned for targets. In 4.x, Spring Boot automatically enables command scanning, so `@CommandScan` is unnecessary. If you do not use Spring Boot, `@EnableCommand` is still used to turn on command discovery.

### 7.4. Legacy Annotations Were Removed

Spring Shell 4.x removes legacy annotations such as `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related annotations that were deprecated in 3.x. Projects still using the legacy model must migrate to the new annotations: `@Component`, `@Command`, `@Option`, and `@Argument`.

In particular, do not confuse the following attribute pairs:

| Legacy Annotation | New Declarative Annotation |
|---|---|
| `@ShellMethod(key = "project list")` | 3.x `@Command(command = "project list")` |
|  | 4.x `@Command(name = "project list")` |

`key` belongs to `@ShellMethod`; `command` and `name` belong to `@Command` across the two versions. They are not interchangeable attribute names on the same annotation.

### 7.5. Check Platform Compatibility

Spring Shell 4 builds on Spring Framework 7 and supports Spring Boot 4 and above. Consequently, an upgrade requires checking JDK, Spring Framework, Spring Boot, starters, and Spring Shell modules together. Updating only source code while keeping the 3.x dependency set can prevent the project from resolving or starting.

## 8. Step-by-Step Command Migration from 3.x to 4.x

You can follow this sequence:

1. Confirm the project has upgraded underlying dependencies to a version stack compatible with Spring Shell 4.
2. Replace `org.springframework.shell.command.annotation.Command` imports with `org.springframework.shell.core.command.annotation.Command`.
3. Rename the `command` attribute to `name` on each method.
4. Locate every class-level `@Command` and move its prefix and group to `@CommandGroup`.
5. Review `alias`, `description`, `help`, and `group` on each command.
6. Migrate legacy `@ShellComponent`, `@ShellMethod`, and `@ShellOption` annotations to the new model if still present.
7. Update command registration to match how the application boots: Spring Boot 4 scans automatically; non-Boot applications configure `@EnableCommand`.
8. Rebuild and fix any import, annotation target, or dependency errors.
9. Run `help`, verify command groups, and invoke the primary command plus every alias in a terminal or test script.

A migration checklist you can use during code review:

- [ ] No remaining `org.springframework.shell.command.annotation.Command` imports in 4.x source code.
- [ ] Every command uses `name` instead of `command`.
- [ ] No `@Command` annotations remain on classes.
- [ ] Shared prefixes and group names have moved to `@CommandGroup`.
- [ ] Aliases remain in `alias`.
- [ ] Descriptions and usage instructions remain in `description` and `help`.
- [ ] Legacy annotations have been migrated.
- [ ] Command scanning is configured appropriately for Spring Boot or standalone Spring Framework.
- [ ] Existing commands remain invocable under their expected names after the upgrade.

## 9. Common Mistakes

**Updating the package but forgetting the attribute.** Importing the 4.x annotation while still writing `@Command(command = "...")` will fail to compile because the 4.x annotation has no `command` attribute. Rename it to `name`.

**Updating the attribute but forgetting the package.** Importing the 3.x annotation in a 4.x project can cause missing-class errors or accidentally pull in old dependencies. Verify imports come from `core.command.annotation`.

**Keeping @Command at the class level.** The 4.x annotation only targets METHOD. Move shared prefixes and groups to `@CommandGroup`.

**Using CommandGroup's name to set the command name.** `@CommandGroup(name = "...")` sets the group label; `@Command(name = "...")` sets the command path.

**Putting aliases inside name.** `name` is the primary name; `alias` holds alternative names. Keep these two concepts separate so help and routing stay clear.

**Keeping @CommandScan after moving to Spring Boot 4.** Spring Boot enables command scanning automatically in the 4.x model. Inspect and remove unsupported legacy scan configuration while keeping `@EnableCommand` if not using Boot.

**Assuming changing command to name is the entire upgrade.** Spring Shell 4 also alters packages, command grouping, command registration, modules, and other APIs. Follow the migration guide and address every change your application relies on.

## 10. Official References

- [Spring Shell 3.4 — Command annotation API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html): `command`, `alias`, `group`, and class/method-level declaration support.
- [Spring Shell 4 — Command annotation API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): `name`, `alias`, `description`, `group`, and method-only scope.
- [Spring Shell 4 — CommandGroup API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html): command group `prefix`, `name`, and `description`.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): breaking changes when upgrading from 3.x to 4.x.

Key takeaway when reading or editing code: `command` on `@Command` in Spring Shell 3.x becomes `name` on `@Command` in 4.x. During an upgrade, simultaneously update package imports and move class-level prefix declarations to `@CommandGroup`, then re-verify commands, aliases, and help on the 4.x runtime.
