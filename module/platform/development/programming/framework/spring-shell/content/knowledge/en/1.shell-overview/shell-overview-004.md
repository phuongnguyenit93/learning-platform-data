# Commands, Subcommands, Options, Arguments, and Session Context

A Spring Shell application typically provides many operations that users invoke from the command prompt: creating data, searching, viewing details, changing configuration, or executing a workflow. To make the interface easy to learn and easy to automate, each operation needs a stable name, clear parameters, and rules that determine when the command is allowed to run.

Spring Shell turns Spring methods into commands that can be invoked from a terminal. The framework parses the command line, binds values to method parameters, converts data types, and then calls the corresponding method. In an interactive session, the application continues accepting commands until the user exits; application state can be used to decide which commands are currently available.

After this lesson, you will be able to:

- Declare commands using `@ShellComponent` and `@ShellMethod`.
- Organize a group of operations into a command family with a shared prefix such as `project create` and `project list`.
- Distinguish positional arguments from named options, and configure aliases, default values, and boolean flags.
- Understand how Spring Shell maps terminal input to Java parameters.
- Maintain state while the shell application is running and control command availability based on that state.

> The Java examples in this lesson use the `org.springframework.shell.standard` annotation API (`@ShellComponent`, `@ShellMethod`, `@ShellOption`) commonly found in Spring Shell 2.x and 3.x. Newer versions also provide the `@Command`, `@Argument`, and `@Option` annotation model; consistently use the API that matches your project's dependency version.

## 1. From a command line to a Java method

An input line entered into the shell can contain a command name, positional arguments, and options. The general flow is as follows:

```mermaid
flowchart LR
    A[User enters command] --> B[Parse command name and tokens]
    B --> C[Look up registered command]
    C --> D[Map arguments and options]
    D --> E[Convert types and validate]
    E --> F[Invoke Java method]
    F --> G[Display result]
```

For example, given the command line:

```text
project create --name "Learning Platform" --code learn
```

Spring Shell locates the `project create` command, captures `"Learning Platform"` for the `name` option, captures `learn` for the `code` option, converts them to the corresponding parameter types, and invokes the handler method. The method does not need to split the terminal string itself or manually locate `--name`.

## 2. Declaring and naming commands

Annotate a class with `@ShellComponent` so Spring Shell discovers command methods inside it. Each method is annotated with `@ShellMethod`:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class GreetingCommands {

    @ShellMethod(key = "hello", value = "Greet the user.")
    public String hello() {
        return "Hello!";
    }
}
```

- `@ShellComponent` registers the class as a container for command methods.
- `key` is the name the user types to invoke the command. If omitted, Spring Shell infers the name from the method name, usually converting camelCase to kebab-case.
- `value` provides a brief description of what the command does and is used in help output.
- The method's return value is passed by Spring Shell to the result display mechanism.

Command names should be short, consistent, and action-oriented. Operations on the same resource usually share a prefix, such as `project create`, `project list`, `project show`, and `project delete`.

### Command groups and subcommands

Spring Shell supports multi-word command names. Thus, you can use a shared prefix to give users a sense of hierarchy:

```java
@ShellMethod(key = "project create", value = "Create a new project.")
public String createProject(String name) {
    return "Received request to create project: " + name;
}

@ShellMethod(key = "project list", value = "List projects.")
public String listProjects() {
    return "Project list.";
}

@ShellMethod(key = "project show", value = "View project details.")
public String showProject(long id) {
    return "Details for project #" + id;
}
```

Users invoke each operation by its full name, such as `project create`. These are separate commands sharing the `project` prefix; the prefix does not automatically create a parent method that dispatches subcommands.

You can group related commands in the help screen using `@ShellCommandGroup`:

```java
import org.springframework.shell.standard.ShellCommandGroup;

@ShellComponent
@ShellCommandGroup("Project Management")
public class ProjectCommands {
    // @ShellMethod methods belonging to the Project Management group.
}
```

`@ShellCommandGroup` changes how commands are grouped when displaying help. It does not change command names, nor does it create a parent-child hierarchy in the command parser. You can set the group at the method level using the `group` attribute of `@ShellMethod` when one command belongs to a different group.

### Command aliases

A single method can be invoked by multiple names. Specify multiple entries in `key`:

```java
@ShellMethod(
    key = {"project create", "prj new"},
    value = "Create a new project."
)
public String createProject(String name) {
    return "Created project: " + name;
}
```

Both names invoke the same method. Aliases are useful when you need to preserve legacy invocations or provide a short name for a frequently used operation. Keep the number of aliases small so users can still easily remember the primary syntax.

## 3. Positional arguments and named options

Both arguments and options pass data into a command, but the way users specify them differs.

| Input style | Syntax example | Characteristics |
|---|---|---|
| Positional argument | `project show 42` | Values are mapped by the order of declared parameters. |
| Named option | `project show --id 42` | Values are mapped by option name; easier to read when a command has many parameters. |
| Short option | `project list -l 10` | Uses a short alias, typically a single character. |

In the `@ShellMethod` model, method parameters can be supplied positionally or by name. If no explicit name is declared with `@ShellOption`, the Java parameter name is used as the default option name. For example:

```java
@ShellMethod(key = "greet", value = "Greet someone.")
public String greet(String name, int repeat) {
    return "Hello " + name + "! Repeat count: " + repeat;
}
```

Example invocations:

```text
greet Lan 2
greet --name Lan --repeat 2
```

Positional arguments are concise when there are only one or two values and their order is obvious. Named options are easier to read when there are many parameters, when the command is used in scripts, or when a parameter has a default value. Both styles can be combined, though you should pick a consistent style per command to reduce confusion.

### Naming and aliasing options

`@ShellOption` allows specifying one or more names for a parameter:

```java
@ShellMethod(key = "project list", value = "List projects.")
public String listProjects(
        @ShellOption(value = {"-s", "--status"}) String status,
        @ShellOption(value = {"-l", "--limit"}) int limit) {
    return "status=" + status + ", limit=" + limit;
}
```

Example command invocations:

```text
project list --status ACTIVE --limit 20
project list -s ACTIVE -l 20
```

Long names like `--status` express meaning clearly; short names like `-s` allow fast typing. Names within the same `value` array are aliases for the same parameter, not independent parameters.

### Default values and optional parameters

If a parameter is commonly used with a standard value, set `defaultValue` so users can omit it:

```java
@ShellMethod(key = "project list", value = "List projects.")
public String listProjects(
        @ShellOption(value = {"-l", "--limit"}, defaultValue = "20") int limit) {
    return "Result limit: " + limit;
}
```

When the user runs `project list`, `limit` is `20`. When they run `project list --limit 5`, the value is `5`. Spring Shell converts the default value from a string to the parameter's Java type.

With the `@ShellOption` API, you can use `ShellOption.NULL` to indicate that a parameter is optional and has no default value:

```java
@ShellMethod(key = "project search", value = "Search projects by keyword.")
public String search(
        @ShellOption(defaultValue = ShellOption.NULL) String keyword) {
    if (keyword == null || keyword.trim().isEmpty()) {
        return "Please provide a keyword to search.";
    }
    return "Searching projects by: " + keyword;
}
```

In this case, the method must handle `null`. If a sensible fallback value exists, `defaultValue` usually keeps the code simpler.

### Boolean flags

Boolean parameters commonly represent an on/off toggle such as `--verbose` or `--force`:

```java
@ShellMethod(key = "project export", value = "Export project data.")
public String export(
        @ShellOption(value = {"-v", "--verbose"}) boolean verbose) {
    return verbose ? "Exporting data with detailed output." : "Started data export.";
}
```

For a primitive boolean parameter, the default value when the flag is omitted is `false`; when the user provides `--verbose`, the value becomes `true`. If finer control is needed, an explicit boolean value can be passed according to the syntax supported by your version's parser.

### Multi-value parameters

A parameter can accept multiple tokens, such as a list of IDs to process. Use an array or collection and configure `arity`:

```java
@ShellMethod(key = "project compare", value = "Compare three projects.")
public String compare(
        @ShellOption(value = "--ids", arity = 3) long[] ids) {
    return "Comparing projects: " + java.util.Arrays.toString(ids);
}
```

The command can be invoked as follows:

```text
project compare --ids 10 12 18
```

`arity` specifies the number of tokens the option accepts. For variable-length lists, check the arity configuration capabilities of your API and Spring Shell version; the legacy annotation model does not expose all ways of expressing arity ranges that the newer command registration model supports.

### Strings with spaces and input rules

A value containing spaces must be enclosed in quotes so the parser treats it as a single value:

```text
project create --name "Learning Platform" --code learn
```

If quotes are omitted, the parser may split the name into multiple tokens and map parameters incorrectly. For data containing quotes or special characters, test the quoting syntax on the actual terminal your application supports.

## 4. Example: building a project management command family

The following example combines multi-word command names, aliases, named options, default values, and state preserved across invocations. Data is stored in memory to illustrate the lifecycle of a shell session; when the application stops, this sample data is lost.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellCommandGroup;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellMethodAvailability;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
@ShellCommandGroup("Project Management")
public class ProjectCommands {

    private final Map<Long, Project> projects = new LinkedHashMap<>();
    private long nextId = 1L;
    private Long selectedProjectId;

    @ShellMethod(
            key = {"project create", "prj new"},
            value = "Create a new project.")
    public String create(
            @ShellOption(value = {"-n", "--name"}) String name,
            @ShellOption(value = {"-c", "--code"}) String code) {
        Project project = new Project(nextId++, code, name);
        projects.put(project.id(), project);
        selectedProjectId = project.id();
        return "Created project #" + project.id() + " (" + project.code()
                + ") and set it as the current project.";
    }

    @ShellMethod(key = "project list", value = "List created projects.")
    public String list(
            @ShellOption(value = {"-l", "--limit"}, defaultValue = "20") int limit) {
        if (limit < 1) {
            return "limit must be greater than or equal to 1.";
        }
        if (projects.isEmpty()) {
            return "No projects yet.";
        }
        return projects.values().stream()
                .limit(limit)
                .map(project -> "#" + project.id() + " | " + project.code()
                        + " | " + project.name())
                .collect(Collectors.joining(System.lineSeparator()));
    }

    @ShellMethod(key = "project select", value = "Select the current project by ID.")
    public String select(@ShellOption(value = {"-i", "--id"}) long id) {
        Project project = projects.get(id);
        if (project == null) {
            return "Project #" + id + " not found.";
        }
        selectedProjectId = id;
        return "Current project: " + project.name();
    }

    @ShellMethod(key = "project current", value = "Display the current project.")
    public String current() {
        if (selectedProjectId == null) {
            return "No project selected.";
        }
        Project project = projects.get(selectedProjectId);
        return "Current project: #" + project.id() + " - " + project.name();
    }

    @ShellMethod(key = "project deploy", value = "Deploy the current project.")
    @ShellMethodAvailability("deployAvailability")
    public String deploy() {
        Project project = projects.get(selectedProjectId);
        return "Starting deployment for project " + project.code() + ".";
    }

    public Availability deployAvailability() {
        return selectedProjectId == null
                ? Availability.unavailable("no project is selected")
                : Availability.available();
    }

    private static class Project {
        private final long id;
        private final String code;
        private final String name;

        private Project(long id, String code, String name) {
            this.id = id;
            this.code = code;
            this.name = name;
        }

        private long id() {
            return id;
        }

        private String code() {
            return code;
        }

        private String name() {
            return name;
        }
    }
}
```

Try these commands in order:

```text
project list
project deploy
project create --name "Learning Platform" --code learn
prj new -n "Admin Portal" -c admin
project list --limit 5
project select --id 1
project current
project deploy
```

The `project deploy` command exists from the start, yet it is unavailable because no project has been selected. After creating or selecting a project, `deployAvailability()` returns `Availability.available()` and the command can run. When a command is unavailable, Spring Shell can inform the user of the reason and reflect that status in help output.

The example stores state in fields of `ProjectCommands` because Spring component classes default to singleton scope within an application context. Command invocations within the same process share this instance. In a real application, move business logic and state into dedicated services for easier testing, and persist data that must survive after exiting the shell in a database or appropriate storage.

## 5. Shell session context

An interactive shell session is a loop that receives multiple command lines within the same application process. Because the Spring context stays alive between invocations, singleton beans remain alive as well; state held in those beans can be used by subsequent commands. When the user exits and the application terminates, in-memory state is lost.

Spring Shell provides `ShellContext` so components can access certain shared shell information, especially the interaction mode. You can inject `ShellContext` as a Spring dependency:

```java
import org.springframework.shell.context.ShellContext;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ShellModeCommands {

    private final ShellContext shellContext;

    public ShellModeCommands(ShellContext shellContext) {
        this.shellContext = shellContext;
    }

    @ShellMethod(key = "shell mode", value = "Display the shell execution mode.")
    public String mode() {
        return "Current mode: " + shellContext.getInteractionMode();
    }
}
```

`ShellContext` is a shell-level context, not an arbitrary map for storing every business variable. Distinguish three categories of data:

| Data category | Example | Appropriate management location |
|---|---|---|
| Single-invocation input | `--id 42`, `--limit 20` | Command method parameters. |
| State during shell runtime | Selected project, connection status | Session-management service or bean. |
| Data that must persist after exit | Saved projects, accounts, configurations | Database, file, or storage service. |

If the application runs only one interactive shell for a single user, a state-management bean can meet simple requirements. If a single process serves multiple terminals or multiple concurrent users, do not store user-specific state in fields of a shared singleton; isolate state per session or per user identity.

### Interactive mode and non-interactive mode

Spring Shell can run in interactive mode or non-interactive mode. In interactive mode, the user enters multiple commands within a session. In non-interactive mode, the application typically receives commands from startup arguments or an automation stream and exits after processing. Commands that only make sense with an interactive terminal—such as displaying a menu or prompting for follow-up input—should be carefully considered when the application supports both modes.

The `interactionMode` attribute of `@ShellMethod` can restrict the mode in which a command is designed to run. If a command depends on keyboard interaction or terminal state, check the execution mode before designing its behavior and provide an appropriate message when unsupported.

### State-based command availability

Not every registered command can run at every moment. For example, `download` only makes sense after connecting to a server. `@ShellMethodAvailability` links a method returning `Availability` to a command:

```java
private boolean connected;

@ShellMethod(key = "server connect", value = "Connect to the server.")
public String connect() {
    // Perform connection and set connected = true only upon success.
    connected = true;
    return "Connected to server.";
}

@ShellMethod(key = "server download", value = "Download data from the server.")
@ShellMethodAvailability("downloadAvailability")
public String download() {
    return "Downloading data.";
}

public Availability downloadAvailability() {
    return connected
            ? Availability.available()
            : Availability.unavailable("not connected to the server");
}
```

The availability check method must reflect the application's actual state. Do not mark it as connected before the connection operation succeeds. For commands sharing a single condition, you can place `@ShellMethodAvailability` on the check method and list the command names it controls.

## 6. Designing user-friendly command syntax

A good command set should follow a few consistent rules:

1. **Use verbs for actions.** `project create`, `project list`, and `project delete` are easier to predict than vague names like `project action1`.
2. **Keep prefixes stable.** Commands operating on the same resource should share a prefix so users can discover them easily.
3. **Name options meaningfully.** Prefer `--output`, `--status`, `--limit`; add short aliases when beneficial.
4. **Choose safe and intuitive defaults.** Default values should match the common case; avoid defaults that mutate data or have high impact.
5. **Limit the number of required parameters.** If a command takes too many values, consider structuring the input or splitting the operation into clearer commands.
6. **Return actionable messages.** When a parameter is missing or a command is unavailable, state clearly what the user must supply or which step to perform first.
7. **Maintain aliases deliberately.** When renaming a command, you can keep the old name as an alias during a transition period.

## 7. Common errors and how to handle them

| Symptom | Common cause | How to check |
|---|---|---|
| Shell reports command not found | Wrong `key`, class not scanned by Spring, or multi-word name typed partially | Check `@ShellComponent`, `@ShellMethod`, and the full command name in `help`. |
| Missing required parameter | User omitted an option without a default value | Check the method signature and invoke with `--option value` or a positional argument. |
| Value split into multiple parts | String containing spaces was not quoted | Enclose the entire value in quotes. |
| Value cannot be converted to Java type | Invalid token for target type, e.g., `abc` for `int` | Check the parameter type and input content; add clearer error messages if needed. |
| Command appears in list but cannot run | Availability provider returns `unavailable` | Check the condition and reason returned by the availability method. |
| State disappears after restart | State was only held in process memory | Save data that must persist into durable storage. |
| Two sessions see the same state | Session-specific state was placed in a shared singleton | Isolate state by session or user. |

## 8. Practice exercise

Build a `task` command group for managing tasks. Requirements:

1. Provide the commands `task add`, `task list`, `task select`, and `task current`.
2. `task add` accepts a required `--title` and a `--priority` with a default value of `NORMAL`.
3. `task list` accepts `--limit` defaulting to `10` with a short alias `-l`.
4. `task select` stores the current task in a state-management bean.
5. `task current` clearly informs the user when no task is selected.
6. Add `task complete` and allow it to run only when a task has been selected.
7. Test the commands in both interactive mode and via script if the application supports it.

Once complete, verify for yourself: are command names consistent, can users understand the syntax from `help` alone, are default values sensible, does state follow the right lifecycle, and do error messages indicate how to recover?

## References

- [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): declaring `@ShellComponent`, `@ShellMethod`, and your first command.
- [Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html): grouping and organizing related commands.
- [Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html): controlling availability based on state.
- [Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): argument and option syntax in the newer annotation model.
- [ShellContext API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/context/ShellContext.html): shared shell context and interaction modes.
