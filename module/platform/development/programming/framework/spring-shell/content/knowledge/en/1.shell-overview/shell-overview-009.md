# Features Provided by the Framework vs. What the Application Must Design

Spring Shell provides the infrastructure for building a command-line interface for a Spring application. The framework handles many repetitive CLI tasks: initializing the shell, receiving and parsing commands, mapping arguments to parameters, converting data types, displaying help, providing command suggestions, and interacting with the terminal. The application still must decide what users are allowed to do, what each command means in the business domain, how data is persisted, and what outcomes count as success.

Understanding this boundary keeps command handlers concise, makes business rules reusable, and ensures the CLI operates reliably in both interactive sessions and automated workflows.

## 1. Responsibility boundaries from the execution flow perspective

A command typically flows through the following layers:

```text
User or script
        |
        v
Terminal and shell runtime            Spring Shell
        |
        v
Syntax parsing, command lookup,
parameter conversion                  Spring Shell
        |
        v
Command handler / CLI adapter         Application code
        |
        v
Application service / use case        Application code
        |
        v
Domain, repository, external systems  Application code
        |
        v
Output and exit code                  Application + runtime config
```

Spring Shell handles how a CLI request is received and dispatched to a command. The application defines what that request means. The command handler is the bridge between the two sides: it receives data parsed by the framework, invokes the appropriate use case, and formats the result into something CLI users can understand.

| Concern | Provided by Spring Shell | Designed by the application |
|---|---|---|
| Shell startup | Integration with the Spring ecosystem, bean management, and shell runtime | Application configuration, profiles, dependencies, and deployment model |
| Command declaration | Registration, routing, and command metadata mechanisms | Command names, groups, descriptions, and specific behaviors |
| Arguments and options | Syntax parsing, parameter binding, default values, and built-in type conversion | Input contracts, custom domain types, and the semantics of each parameter |
| Validation | Integration hooks for parameter checks and validation frameworks | Business rules, cross-field checks, and clear error messages |
| Help and completion | Metadata-driven help and extensible suggestion mechanisms | Helpful guidance text and domain-meaningful suggested values |
| Terminal interaction | APIs for terminal I/O, prompts, and UI components | Question-and-answer flows, confirmations, cancellation, and automated fallbacks |
| Output | Result-return mechanisms and presentation utilities | Content, formatting, output contracts, and stability guarantees |
| Errors and exit codes | Execution pipeline, error reporting, and result-handling extension points | Business error classification, messaging, exit codes, and retry policies |
| Data and security | Spring integration for connecting required components | Authorization, authentication, transactions, persistence, and data protection |

The boundary in the table is one of responsibility. An application can configure or customize many Spring Shell mechanisms, yet having an extension point does not mean the framework decides business policy on behalf of the application.

## 2. What Spring Shell provides

### 2.1. Shell runtime and Spring integration

Spring Shell provides the environment for the application to accept commands and work with the terminal. When used alongside Spring Boot, the application can leverage Spring's dependency injection, externalized configuration, profiles, and bean lifecycle.

As a result, command handlers can receive services via constructor injection. Handlers do not need to open database connections manually or re-initialize shared components.

The framework provides the shell execution engine; the application still decides which configuration is loaded, which services are registered, and which environments are allowed to run an operation.

### 2.2. Command registration and routing

Spring Shell supports declaring commands via annotations or programmatic registration APIs depending on the version in use. Metadata can describe command names, descriptions, parameters, and how users invoke the command. Some versions also offer a programmatic command registration API.

The example below illustrates the annotation style common in modern Spring Shell versions:

```java
@ShellComponent
class ProjectCommands {

    private final ProjectService projectService;

    ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @Command(
        command = "project create",
        description = "Create a new project"
    )
    String create(@Option(longNames = "name") String name) {
        Project project = projectService.create(name);
        return "Created project: " + project.name();
    }
}
```

When the user invokes `project create --name demo`, the shell locates the matching command and passes the option value into the `name` parameter. The handler is then invoked.

The framework handles command routing and parameter binding. The application must choose clear command names, decide which options are required, set default values, and enforce the rules for creating a project.

> Command declaration APIs vary across version lines. Some older projects use `@ShellMethod` and `@ShellOption`; newer projects may use `@Command`, `@Option`, and `@Argument`. Consistently use the API supported by your project's Spring Shell version and avoid mixing examples from different versions.

### 2.3. Syntax parsing and type conversion

Users enter data as text. The shell must distinguish command names, options, arguments, and associated values, then convert the data into the parameter types expected by the handler.

For example, a numeric parameter can be converted from a string to an integer; a value matching an enum can be mapped to an enum constant. Spring's conversion infrastructure reduces the need to manually call `parseInt`, split strings, or check types in every command.

When a data type belongs to the business domain, the application can register an appropriate converter. For example, a project code might need to be converted into a `ProjectId` object. A converter should only be responsible for converting the input representation into the target type. Whether that code exists, whether the user has access, or whether the project is in a state that permits the operation still belongs to the business layer.

Type conversion and validation are also two separate concerns:

- Conversion answers: "Can this text become the requested data type?"
- Validation answers: "Does the converted value satisfy the allowed constraints?"

For example, `"abc"` cannot be converted into an integer; whereas `-3` converts cleanly to an integer yet is invalid if the quantity must be greater than or equal to 0.

### 2.4. Parameter-level validation

Spring Shell provides mechanisms to declare constraints and can integrate with Spring validation or Jakarta Bean Validation when the application configures the corresponding dependencies and enables them.

Checks such as required parameters, data types, and numeric or string bounds can be performed at the command boundary. However, business rules should not be checked solely in the command handler. A rule such as "project names must be unique" must be enforced in the use case or domain service so every caller of the business logic obeys it, even when the operation does not originate from the CLI.

Validation can be divided into three layers:

1. **Input syntax:** whether the command received all required options and whether values can be converted.
2. **Data constraints:** non-empty strings, numbers within bounds, dates with valid format and range.
3. **Business rules:** whether the project already exists, whether the current state allows deletion, and whether the caller has permission to perform the action.

Spring Shell and integrated libraries assist with the first layer; the application declares and coordinates appropriate checks across all three layers.

### 2.5. Help and auto-completion

Command metadata enables Spring Shell to generate help and describe how to invoke commands. Users can discover commands and parameters instead of memorizing the entire syntax. The completion mechanism can suggest command names, options, or values through the corresponding providers and extension points.

The framework provides the display and suggestion-query mechanisms. The application must supply useful content: clear descriptions of command impact, usage examples, valid values, and data sources for suggesting domain-specific values.

For example, the shell can assist in completing the `--status` option name; the application must define the valid statuses such as `ACTIVE`, `ARCHIVED`, or `SUSPENDED`. If completion reads data from an external system, the application must also consider access permissions, latency, and how to behave when the data source is unavailable.

### 2.6. Terminal interaction

Spring Shell provides abstractions and components to support terminal interaction, such as prompting for input, displaying information, formatting tables, or showing progress. These utilities spare the application from handling every low-level terminal control detail manually.

The application still decides the experience for each use case:

- When should more information be requested?
- When should confirmation be required before a dangerous operation?
- At which step can the user cancel?
- When running in an environment without an interactive terminal, what is the fallback behavior?
- What information is displayed and what must be masked?

A confirmation prompt should not be the sole guard protecting a dangerous operation. The use case still needs to check permissions and data state on the business side.

### 2.7. Interactive and automated execution

Spring Shell is geared toward building interactive shells while also supporting ways to execute commands without a user typing each command at a prompt. Depending on the version and configuration, the application can be invoked with commands from startup arguments or integrate command/script streams.

Being able to execute commands does not automatically make a workflow safe to automate. The application must clearly define:

- Does the command require interactive prompts, or can it accept all inputs via options?
- Are default values safe when no human is supervising?
- Is output stable enough for scripts to parse?
- Can re-running the command repeatedly create duplicate data or unintended side effects?
- Are errors reflected via a non-zero exit code?

A well-designed command separates input collection from the use case. That way, the same use case can be invoked from an interactive prompt, a non-interactive command, or another component inside the application.

### 2.8. Returning results and error handling

Spring Shell provides mechanisms for commands to return results and for the runtime to display or process them. Applications can use terminal-friendly presentation components and customize result handling as needed.

The framework cannot know on its own what an error means to the user. For example, a database connection failure, a nonexistent project, and missing user permissions are three distinct situations. The application needs to classify errors, pick appropriate messages, and determine exit codes for each outcome category.

## 3. What the application must design itself

### 3.1. Business model and use cases

This is the application's most important responsibility. Spring Shell does not define projects, orders, accounts, or product workflows. Nor does the framework decide the conditions under which an entity can be created, modified, deleted, or transitioned across states.

Keep command handlers acting as thin adapters:

1. Receive parameters from the shell.
2. Convert parameters to use-case input types if needed.
3. Call the application service.
4. Translate the result or error into a CLI response.

Business rules should reside in application services or domain models. That allows the same use case to be called from a REST API, background jobs, tests, or another interface without depending on Spring Shell.

### 3.2. Command contract and user experience

The application must design commands like a public interface. Command names, options, arguments, aliases, and default values should be consistent. High-impact operations should have clear naming and require appropriate confirmation.

For example, `project delete --id 42` needs to clarify which project will be deleted, whether deletion is recoverable, and whether confirmation is required. Adding only an interactive prompt is insufficient if the command also runs in scripts. The application must define an explicit confirmation flag or a safety policy for automated environments.

### 3.3. Business rules and error messages

The application needs to determine which errors can be fixed by re-entering input, which stem from data state, which stem from permissions, and which stem from infrastructure. Messages should clearly explain what happened and what the user can do next while avoiding exposure of sensitive information.

Do not let error messages rely entirely on exception names or stack traces. Stack traces are valuable for diagnostic logs; CLI users usually need a short, contextual, actionable message.

### 3.4. Data, transactions, and security

The application is responsible for connecting repositories, APIs, and external systems; managing transactions; enforcing permissions; protecting secrets; and defining behavior when an operation fails partway through.

Having a command registered does not mean every user is authorized to invoke it. Hiding a command from help or completion is also no substitute for authorization checks in the use case or security layer.

### 3.5. Output contract and exit codes

Output can serve two audiences: humans and other programs. For human users, tables, colors, and prose messages aid quick reading. For scripts, output must be predictable and avoid unexpected changes.

The application should decide:

- Which fields appear in a successful result?
- How are empty results represented?
- Should machine-readable formats such as JSON or CSV be supported?
- Where are errors written, and are they kept separate from output data?
- Which exit codes represent success, input errors, business errors, or system errors?

Do not use prose message wording as the sole protocol for scripts to determine success. Clearly designed exit codes and output formats are far more reliable.

## 4. Example: separating the command adapter from business logic

Suppose the application needs to create a new project. The service is responsible for validating rules and persisting data:

```java
@Service
class ProjectService {

    private final ProjectRepository repository;

    ProjectService(ProjectRepository repository) {
        this.repository = repository;
    }

    Project create(String rawName) {
        String name = rawName == null ? "" : rawName.trim();

        if (name.isBlank()) {
            throw new InvalidProjectNameException();
        }

        if (repository.existsByName(name)) {
            throw new ProjectAlreadyExistsException(name);
        }

        return repository.save(new Project(name));
    }
}
```

The command handler focuses on the CLI interface:

```java
@ShellComponent
class ProjectCommands {

    private final ProjectService projectService;

    ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @Command(
        command = "project create",
        description = "Create a new project"
    )
    String create(@Option(longNames = "name") String name) {
        Project project = projectService.create(name);
        return "Created project: " + project.name();
    }
}
```

In this example, Spring Shell receives the command and binds the `--name` option. The command handler forwards the request to the service. The service normalizes the name, checks for blank input, checks for duplicates, and saves the project. The illustrative exceptions must be defined by the application and mapped to appropriate messages.

If the application later adds a REST API to create projects, the API can call the same `ProjectService`. Project creation rules remain enforced without duplicating them in controllers or command handlers.

## 5. Tracing a single execution

Given the command:

```bash
project create --name "Learning Platform"
```

the processing flow can be read step by step:

1. The shell runtime receives the command line from the terminal.
2. The parser identifies the `project create` command and the `--name` option.
3. The framework passes the option value into the handler parameter.
4. The command handler calls `ProjectService.create(...)`.
5. The service validates business rules and calls the repository.
6. The handler receives the result and produces the CLI response.
7. The runtime displays the result; the application determines how errors and exit codes are reflected if any occur.

The key distinction is that the parser does not check whether the project already exists; the repository does not decide how messages are displayed; and the terminal does not decide whether the user is allowed to create a project. Each layer has a single responsibility and communicates through clear contracts.

## 6. Common design mistakes

**Putting all business logic in the command handler.** This may seem fast initially, yet the logic becomes hard to reuse and test once the application gains another interface. Keep handlers thin and move rules into use cases.

**Validating only at CLI input.** A command's logic may be invoked from multiple entry points. Critical rules must be protected inside the business layer; CLI-level validation primarily gives early feedback and improves the input experience.

**Assuming help text makes users understand business rules.** Help only presents metadata and guidance provided by the application. Descriptions must state impacts, preconditions, and examples clearly.

**Requiring interactive prompts in every situation.** Prompts can hang scripted workflows or prevent automation. Separate input data from interactive prompting and define behavior when no interactive terminal is present.

**Using displayed messages as machine-readable signals.** Wording can change across languages or versions. Scripts should rely on documented exit codes and published output formats.

**Treating hidden commands as security.** Help and completion are discovery conveniences. Authorization must be enforced in the business layer or an appropriate security layer.

**Letting command handlers hold long-lived state.** Spring beans typically have long lifetimes. State from a single command execution should not accidentally be stored in shared fields of a command bean; pass data per invocation or use an intentional state-management component.

## 7. How to decide where logic belongs

When adding a feature, ask the following questions:

| Question | Appropriate location |
|---|---|
| How is the command string parsed and how are parameters bound? | Spring Shell mechanisms |
| What are the command name, options, and user invocation syntax? | The application's command adapter |
| How is a text value converted into a domain type? | Converter at the CLI boundary or mapping layer |
| Is the value valid according to product rules? | Validation and domain/application service |
| Is the user authorized to perform the operation? | Security layer and use case |
| How is data read, written, and transacted? | Repository and application service |
| How should results be displayed to the terminal? | Command adapter or presentation layer |
| How do scripts distinguish success and failure? | Application output and exit-code contract |

A practical rule of thumb: if the logic must still hold when invoking the use case from another interface, it should not live solely in the command handler. If the logic only concerns command syntax or terminal interaction, it usually belongs in the CLI adapter layer or Spring Shell mechanisms.

## 8. Checklist when building a command

- [ ] The command has a clear name, description, and examples.
- [ ] Options and arguments have appropriate types, requiredness, and default values.
- [ ] Syntax errors and conversion errors return understandable feedback.
- [ ] Business rules are enforced inside the use case or domain.
- [ ] The command handler does not contain lengthy business workflows.
- [ ] Completion only suggests valid values and does not leak data the user is not authorized to see.
- [ ] Dangerous operations have a confirmation policy and authorization checks.
- [ ] The command behaves deterministically when run non-interactively or in scripts.
- [ ] Output and exit codes are stable enough for automation.
- [ ] Tests cover the use case, command adapter, and critical failure scenarios.

Spring Shell helps an application focus on designing a consistent command-line interface by providing the runtime, parser, command registration, help, completion, and terminal utilities. The quality of the CLI still depends on how the application organizes use cases, protects business rules, handles errors, and publishes input/output contracts. Keeping clear boundaries makes the CLI easier to extend, test, and serve both interactive users and automated systems.
