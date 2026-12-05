# Keeping Commands Thin and Moving Business Logic to Services

Spring Shell provides a command-line interface layer for Spring applications. A command receives user input, forwards that data to an application feature, and presents the result. When a command also contains business rules, repository queries, transaction control, and terminal formatting, the interface layer becomes difficult to test and hard to reuse.

The proper organization is to keep commands thin and place business logic in services. Commands are responsible for understanding CLI syntax, invoking the right use case, and turning the result into readable output. Services are responsible for executing use cases, enforcing business rules, and coordinating data components or external systems.

This lesson uses Spring Shell 3.x with the legacy annotation model **@ShellComponent** and **@ShellMethod**. The layering principles still apply when registering commands with **CommandRegistration**.

## 1. Why should commands be thin?

Suppose an application has a command to create a project:

~~~text
project create --name inventory-api --owner platform
~~~

The command needs to accept two options, invoke the project creation feature, and display the result. If you write all the work inside the command method, the code can quickly become:

~~~java
@ShellComponent
public class ProjectCommands {

    @Autowired
    private ProjectRepository projectRepository;

    @ShellMethod("Create a project.")
    public String create(String name, String owner) {
        if (name == null || name.isBlank()) {
            return "Project name is required";
        }

        if (projectRepository.existsByName(name)) {
            return "Project already exists";
        }

        Project project = new Project();
        project.setName(name.trim());
        project.setOwner(owner);
        project.setStatus("ACTIVE");

        projectRepository.save(project);

        return "Created project " + project.getName();
    }
}
~~~

This example runs, but the command is doing too many things:

- Receiving and validating CLI input.
- Applying project naming rules.
- Checking uniqueness.
- Creating the entity and assigning business status.
- Calling the repository.
- Deciding the response text.

When you need to create a project from a REST API, scheduler, or message consumer, these rules cannot be reused directly if they live inside the command. When writing tests, testing business rules also forces you to instantiate or mock the shell interface layer.

Extracting a service gives each class a clear responsibility. The command does not need to know where data is stored; the service does not need to know the syntax the user used to enter options.

## 2. Dividing responsibilities between commands and services

| Component | Main responsibility | Example |
|---|---|---|
| Spring Shell command | Receive input, convert types, invoke use case, format output | project create --name inventory-api |
| Application service | Coordinate use case and transactions | ProjectService.createProject(...) |
| Domain model | Hold core domain state and rules | Project.rename(...) |
| Repository / gateway | Read/write data or call external systems | ProjectRepository.save(...) |
| DTO / view model | Carry needed data across layer boundaries | ProjectSummary |

The call flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["User enters command"] --> B["ProjectCommands"]
    B --> C["Parse options and validate syntax"]
    C --> D["ProjectService"]
    D --> E["Apply business rules"]
    E --> F["ProjectRepository"]
    F --> G["Database"]
    G --> H["ProjectSummary"]
    H --> B
    B --> I["Format output for terminal"]
    I --> J["User sees result"]
~~~

The command is the CLI adapter. The service is the entry point for an application use case. Repositories and gateways are infrastructure details used by the service via dependency injection.

## 3. What should a command do?

In Spring Shell 3.x, **@ShellComponent** marks a bean that can contain command methods. **@ShellMethod** marks a method invocable from the shell. Both annotations belong to the legacy annotation model.

A command typically performs the following tasks:

1. Declare the command name, description, and aliases.
2. Declare the arguments or options to accept.
3. Receive values already parsed and converted by Spring Shell.
4. Call the corresponding service.
5. Convert the result into a string, table, or suitable output.
6. Translate business exceptions into CLI messages if needed.

Example:

~~~java
@ShellComponent
public class ProjectCommands {

    private final ProjectService projectService;

    public ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @ShellMethod(
            value = "Create a project.",
            key = "project create")
    public String create(
            @ShellOption("--name") String name,
            @ShellOption("--owner") String owner) {

        ProjectSummary project =
                projectService.createProject(
                        new CreateProjectRequest(name, owner));

        return "Created project %d: %s"
                .formatted(project.id(), project.name());
    }
}
~~~

The command method is short and clearly expresses the main flow: accept two options, call the service, present the result. Naming rules, initial status, and data persistence live in the service or domain.

### 3.1. What not to put in a command

Avoid placing the following inside a command method:

- Direct repository queries.
- Chaining multiple business steps into a workflow.
- Calculating pricing rules, permissions, statuses, or domain transition conditions.
- Opening and managing transactions for a use case.
- Calling multiple external systems directly.
- Constructing entities and mutating business state.
- Containing large data-processing loops or retry logic.
- Managing connections, files, or infrastructure clients directly.

A command can still contain presentation logic such as aligning columns, choosing a message when a list is empty, or converting a DTO into a table. This is CLI interface logic, not business rules.

## 4. What is a service responsible for?

A service represents an action meaningful to the application. For example:

- Creating a project.
- Changing project ownership.
- Finding a project by ID.
- Closing a project.
- Assigning tasks.
- Aggregating deployment status.

A service can coordinate multiple repositories or gateways, validate rules, manage transactions, and return results to the caller.

Example project creation service:

~~~java
public record CreateProjectRequest(String name, String owner) {
}
~~~

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProjectService {

    private final ProjectRepository projectRepository;

    public ProjectService(ProjectRepository projectRepository) {
        this.projectRepository = projectRepository;
    }

    @Transactional
    public ProjectSummary createProject(CreateProjectRequest request) {
        String normalizedName = normalizeName(request.name());

        if (projectRepository.existsByName(normalizedName)) {
            throw new ProjectAlreadyExistsException(normalizedName);
        }

        Project project = Project.create(normalizedName, request.owner());

        Project saved = projectRepository.save(project);

        return new ProjectSummary(
                saved.getId(),
                saved.getName(),
                saved.getOwner(),
                saved.getStatus());
    }

    private String normalizeName(String name) {
        if (name == null || name.isBlank()) {
            throw new InvalidProjectNameException(
                    "Project name is required");
        }

        return name.trim();
    }
}
~~~

The service does not accept **Terminal**, **ShellContext**, **CompletionContext**, or Spring Shell-specific types. Therefore, another component can call **createProject()** without creating a shell session.

### 4.1. Using @Service to register a bean

**@Service** is a Spring stereotype annotation used to mark a class in the service layer. It is detected during component scanning just like other stereotypes.

When the application class is placed in a root package suitable for **@SpringBootApplication**, Spring Boot can scan subpackages and register **@Service**, **@Repository**, **@Component**, and **@ShellComponent** beans.

There is no need to call **new ProjectService(...)** inside a command. Let Spring manage the bean lifecycle and inject dependencies via the constructor.

### 4.2. Do you need to create an interface for every service?

Not required. If there is only one implementation and no need to swap abstractions, you can inject the **ProjectService** class directly.

Create an interface when it provides concrete value, such as:

- Multiple implementations per environment.
- Other modules needing to depend on a stable contract.
- Isolating infrastructure adapters behind an abstraction.
- Module boundaries requiring dependency control.

Do not create interfaces just because every service class "must" have an interface. Unnecessary abstractions add code without improving flexibility.

## 5. Constructor injection makes command and service dependencies explicit

Spring Boot recommends constructor injection for required dependencies. With a single constructor, **@Autowired** is usually not needed.

Example:

~~~java
@Service
public class ProjectService {

    private final ProjectRepository projectRepository;
    private final AuditService auditService;

    public ProjectService(
            ProjectRepository projectRepository,
            AuditService auditService) {
        this.projectRepository = projectRepository;
        this.auditService = auditService;
    }
}
~~~

Benefits:

- Dependencies are explicitly declared.
- Fields can be **final**.
- Objects cannot exist in a state missing required dependencies.
- Unit tests can instantiate the service with mocks or fakes.
- No reflection or Spring context is required just to assign fields.

Commands use the same approach:

~~~java
@ShellComponent
public class ProjectCommands {

    private final ProjectService projectService;

    public ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }
}
~~~

Avoid field injection in business classes unless there is a special reason. Field injection hides dependencies from the constructor and forces unit tests to take extra setup steps.

## 6. Keep Spring Shell types at the CLI boundary

Spring Shell is responsible for parsing options and converting values to Java types. Services should receive data types meaningful to the use case.

Example command accepting an ID:

~~~java
@ShellMethod("Show a project.")
public String show(@ShellOption("--id") Long id) {
    ProjectSummary project = projectService.getProject(id);
    return "%d %s".formatted(project.id(), project.name());
}
~~~

The service receives **Long** and handles finding the project:

~~~java
@Service
public class ProjectService {

    private final ProjectRepository projectRepository;

    public ProjectService(ProjectRepository projectRepository) {
        this.projectRepository = projectRepository;
    }

    @Transactional(readOnly = true)
    public ProjectSummary getProject(Long id) {
        Project project = projectRepository.findById(id)
                .orElseThrow(() -> new ProjectNotFoundException(id));

        return ProjectSummary.from(project);
    }
}
~~~

The service does not need to receive the raw command string or parser tokens. If a use case needs multiple values, create a request object with clear field names.

With the request object declared earlier, the command converts options into the request:

~~~java
@ShellMethod("Create a project.")
public String create(
        @ShellOption("--name") String name,
        @ShellOption("--owner") String owner) {

    ProjectSummary result = projectService.createProject(
            new CreateProjectRequest(name, owner));

    return "Created project " + result.id();
}
~~~

This approach is useful when a use case takes multiple fields or is called from multiple adapters. For a very simple action, individual parameters can still be easier to read.

## 7. Distinguish syntax validation from business validation

Validation can happen at multiple layers. Choosing the right layer keeps error messages meaningful and avoids duplicating rules.

| Check type | Appropriate place | Example |
|---|---|---|
| CLI syntax | Spring Shell parser | Option --id can be converted to Long |
| Required by interface | Command argument/option | Command requires --name |
| Use case constraints | Service or request validator | Project name must not be blank |
| Domain rules | Domain model | Cannot close an already closed project |
| Storage constraints | Database and repository | Project name is unique |

Example user input:

~~~text
project show --id abc
~~~

If the **id** option has type **Long**, Spring Shell cannot convert **abc** to a number. This is a parse/conversion error; the command method may not even be invoked.

Conversely:

~~~text
project create --name "   " --owner platform
~~~

The string can still be parsed as a **String**. The service must check the name after normalization and reject invalid data according to application rules.

Do not place business rules solely in command annotations. If a REST API or batch job calls the same use case, they must enforce those rules as well.

## 8. Transactions should sit at the use case boundary

Transactions typically belong on the service method coordinating a use case. For example, creating a project might require saving the project and recording an audit entry in the same transaction:

~~~java
@Service
public class ProjectService {

    private final ProjectRepository projectRepository;
    private final AuditRepository auditRepository;

    public ProjectService(
            ProjectRepository projectRepository,
            AuditRepository auditRepository) {
        this.projectRepository = projectRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public ProjectSummary createProject(CreateProjectRequest request) {
        Project project = Project.create(
                normalizeName(request.name()),
                request.owner());

        Project saved = projectRepository.save(project);

        auditRepository.save(
                AuditEntry.projectCreated(saved.getId()));

        return ProjectSummary.from(saved);
    }
}
~~~

If the transaction is placed in the command, transaction logic gets tied to one specific CLI adapter. Another adapter could accidentally call the service without the same transaction boundary.

Use **@Transactional(readOnly = true)** for read-only queries when appropriate for your data access approach. Do not mark methods read-only mechanically if the use case still updates state or needs to write audit logs.

For calls to external systems like email or message brokers, a database transaction does not automatically guarantee external side effects are rolled back. Choose an appropriate mechanism such as outbox, retry, or idempotent handling if the use case requires that consistency.

## 9. Return DTOs or application results instead of letting commands depend on entities

A service can return domain entities, but at the boundary between application and CLI, a DTO or projection ensures the command receives only the data needed for display.

Example:

~~~java
public record ProjectSummary(
        Long id,
        String name,
        String owner,
        ProjectStatus status) {

    public static ProjectSummary from(Project project) {
        return new ProjectSummary(
                project.getId(),
                project.getName(),
                project.getOwner(),
                project.getStatus());
    }
}
~~~

The command uses only the fields it needs to present:

~~~java
@ShellMethod("Show a project.")
public String show(@ShellOption("--id") Long id) {
    ProjectSummary project = projectService.getProject(id);

    return """
            ID: %d
            Name: %s
            Owner: %s
            Status: %s
            """.formatted(
            project.id(),
            project.name(),
            project.owner(),
            project.status());
}
~~~

Benefits:

- The command does not need to know persistence entity structure.
- Avoids accidentally triggering lazy loading while formatting output.
- Database schema can change without forcing CLI changes.
- The service controls which data is exposed by the use case.

A DTO does not need to be created for every method. For simple results like **boolean**, **long**, or **String**, use those types directly if they accurately express the result.

## 10. Translating business exceptions into CLI messages

Services should throw meaningful exceptions when a use case cannot complete according to application rules.

Example:

~~~java
public class ProjectNotFoundException extends RuntimeException {

    private final Long projectId;

    public ProjectNotFoundException(Long projectId) {
        super("Project not found: " + projectId);
        this.projectId = projectId;
    }

    public Long getProjectId() {
        return projectId;
    }
}
~~~

The service throws the exception:

~~~java
@Transactional(readOnly = true)
public ProjectSummary getProject(Long id) {
    Project project = projectRepository.findById(id)
            .orElseThrow(() -> new ProjectNotFoundException(id));

    return ProjectSummary.from(project);
}
~~~

The command class can use **@ExceptionResolver** to turn the exception into a friendly message:

~~~java
import org.springframework.shell.command.annotation.ExceptionResolver;

@ExceptionResolver
public String handleProjectNotFound(
        ProjectNotFoundException exception) {

    return "Cannot find project with ID "
            + exception.getProjectId();
}
~~~

The project lookup rule stays in the service. The resolver only decides how the error is represented in the shell interface.

If the same service is called from a REST API, the REST adapter can map the exception to an HTTP status. Do not bring **CommandHandlingResult**, **ShellMessageBuilder**, or **Terminal** into the service just to control output for one specific interface.

Do not catch **Exception** and return a generic string in every command. That approach easily hides programming bugs, loses the cause, and prevents callers from distinguishing business errors from system errors.

## 11. Output formatting belongs to the command layer

Services return structured data. Commands decide how to display that data appropriately for the terminal.

Example service returning a list:

~~~java
@Transactional(readOnly = true)
public List<ProjectSummary> listProjects() {
    return projectRepository.findAll().stream()
            .map(ProjectSummary::from)
            .toList();
}
~~~

The command decides what to show when the list is empty and how to join lines:

~~~java
@ShellMethod("List projects.")
public String list() {
    List<ProjectSummary> projects = projectService.listProjects();

    if (projects.isEmpty()) {
        return "No projects found";
    }

    return projects.stream()
            .map(project -> "%d  %s  %s".formatted(
                    project.id(),
                    project.name(),
                    project.status()))
            .collect(Collectors.joining("\n"));
}
~~~

If you want to use **TableBuilder**, the command can convert the DTO list into a **TableModel** and return a table. The service does not need to depend on **Table**, **TableBuilder**, or border styles.

Presentation rules such as alignment, colors, tables, spinners, prompts, and phrasing belong to the CLI interface. Data and business decisions remain the responsibility of the service.

## 12. Do not bring Spring Shell APIs into services

A service should be able to operate without a terminal. Therefore, avoid the following dependencies in service classes:

- **Terminal** or **TerminalUI**.
- **ShellContext**.
- **ComponentFlow**.
- **StringInputContext** or selector contexts.
- **CompletionContext**.
- **CommandContext** or parser tokens.
- **ShellMessageBuilder**.

Example to avoid:

~~~java
@Service
public class ProjectService {

    private final Terminal terminal;

    public ProjectService(Terminal terminal) {
        this.terminal = terminal;
    }

    public Project createProject() {
        // Ask for project name directly via terminal.
        // ...
    }
}
~~~

This service only works when an interactive terminal is present and is hard to use in tests or batch jobs.

Instead, let the command gather input and then call the service:

~~~java
@ShellMethod("Create a project.")
public String create(
        @ShellOption("--name") String name,
        @ShellOption("--owner") String owner) {
    ProjectSummary project = projectService.createProject(
            new CreateProjectRequest(name, owner));
    return "Created " + project.name();
}
~~~

If a use case needs additional input from the user, the command can use **ComponentFlow** or input components to collect it. Then, convert those values into a request object and call the service. The service does not need to know whether the data came from a prompt, option, file, or API.

## 13. One service can serve multiple commands

Do not create a separate service for every command if the commands operate on the same use case or the same business area.

Example:

| Command | Service method |
|---|---|
| project create | createProject(...) |
| project show | getProject(...) |
| project list | listProjects(...) |
| project close | closeProject(...) |
| project rename | renameProject(...) |

A single **ProjectService** can provide related use cases. When a service grows too large, split it by capability or meaningful use-case group, such as **ProjectQueryService** and **ProjectCommandService**.

Do not split services solely by method name or command count. Look at whether the behaviors share rules, transactions, and dependencies.

## 14. Organizing packages by role

A simple structure for a Spring Shell application:

~~~text
com.example.projectcli
├── ProjectCliApplication.java
├── shell
│   ├── ProjectCommands.java
│   └── ProjectExceptionResolver.java
├── application
│   ├── ProjectService.java
│   ├── CreateProjectRequest.java
│   └── ProjectSummary.java
├── domain
│   ├── Project.java
│   ├── ProjectStatus.java
│   └── ProjectAlreadyExistsException.java
└── infrastructure
    └── persistence
        └── ProjectRepository.java
~~~

Meaning:

- **shell**: commands, options, prompts, formatters, and CLI error messages.
- **application**: use case orchestration and transactions.
- **domain**: business rules and state.
- **infrastructure**: database, repository implementations, and external integrations.

For small applications, you do not need to create every package from the start. You can begin with **shell**, **service**, and **repository**, then extract domain or application packages as logic grows.

What matters is the dependency direction: the shell layer calls the service; the service uses abstractions needed for business logic; the service never depends on the shell layer.

## 15. Testing services independently of Spring Shell

Because services do not depend on the terminal or parser, they can be tested directly with JUnit and Mockito.

Example:

~~~java
@ExtendWith(MockitoExtension.class)
class ProjectServiceTests {

    @Mock
    ProjectRepository projectRepository;

    @InjectMocks
    ProjectService projectService;

    @Test
    void createsProjectAndReturnsSummary() {
        when(projectRepository.existsByName("inventory-api"))
                .thenReturn(false);

        when(projectRepository.save(any(Project.class)))
                .thenAnswer(invocation -> {
                    Project project = invocation.getArgument(0);
                    project.assignId(101L);
                    return project;
                });

        ProjectSummary result = projectService.createProject(
                new CreateProjectRequest("inventory-api", "platform"));

        assertThat(result.id()).isEqualTo(101L);
        assertThat(result.name()).isEqualTo("inventory-api");
        verify(projectRepository).save(any(Project.class));
    }

    @Test
    void rejectsDuplicateProjectName() {
        when(projectRepository.existsByName("inventory-api"))
                .thenReturn(true);

        assertThatThrownBy(() ->
                projectService.createProject(
                        new CreateProjectRequest("inventory-api", "platform")))
                .isInstanceOf(ProjectAlreadyExistsException.class);

        verify(projectRepository, never()).save(any());
    }
}
~~~

This test focuses on use case rules: successful creation and rejecting duplicate names. There is no need to initialize Spring Shell or a terminal.

When testing services, verify important behaviors such as:

- Input normalization rules.
- Business rejection conditions.
- Proper invocation of repositories or gateways.
- Returned results containing expected data.
- Appropriate exception types.

Do not assert internal details that do not affect behavior, such as the call order of private helper methods.

## 16. Testing commands as a CLI adapter

Commands can be tested separately using Spring Shell test support. The goal is to verify that options are bound, the service is called, and the result is displayed.

Illustrative example:

~~~java
import static org.awaitility.Awaitility.await;
import static org.mockito.Mockito.when;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.shell.test.ShellTestClient;

@ShellTest
class ProjectCommandsTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ProjectService projectService;

    @Test
    void createCommandCallsServiceAndDisplaysResult() {
        when(projectService.createProject(
                new CreateProjectRequest("inventory-api", "platform")))
                .thenReturn(new ProjectSummary(
                        101L,
                        "inventory-api",
                        "platform",
                        ProjectStatus.ACTIVE));

        var session = client.nonInterative(
                "project", "create",
                "--name", "inventory-api",
                "--owner", "platform")
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Created project 101"));
    }
}
~~~

In Spring Shell 3.1.6, the API method name is `nonInterative` (there is a typo in the method name). Use the exact name provided by your installed version. The test waits for asynchronous output with Awaitility instead of assuming the screen has updated immediately after `run()`. The testing goal remains separating two questions:

- Does the service enforce the business rules properly?
- Does the command accept input and present the result properly?

If a command is just a thin adapter, command tests do not need to repeat all the business tests of the service.

## 17. Integration testing for transactions and persistence

Unit tests with mocks do not prove that repositories and transactions work properly against a real database. Include integration tests focused on the persistence boundary:

- Creating a project and reading it back.
- Duplicate names rejected by real database constraints.
- If writing audit records fails in the same transaction, primary data is rolled back as designed.
- List queries return the expected projections.
- Read queries do not mutate data state.

You can use **@DataJpaTest** for repositories and **@SpringBootTest** for integrated use cases. Only use full-context tests when you need to verify wiring, transactions, or multi-component integration.

There is no need to spin up a real terminal for every persistence test. The terminal is a detail of the CLI adapter.

## 18. Handling errors and exit codes at the right boundary

A business error like **ProjectNotFoundException** can be converted by a command resolver into an understandable message. In non-interactive mode, the application also needs to return a non-**0** exit code when a use case fails so scripts or CI pipelines recognize the failure.

Services should not call **System.exit()** themselves. Services simply return results or throw exceptions. The shell layer and exit code configuration are responsible for translating errors into CLI responses.

Example convention:

| Scenario | Service | Command / shell |
|---|---|---|
| Created successfully | Returns ProjectSummary | Prints ID and name |
| Not found | Throws ProjectNotFoundException | Displays message and exit code |
| Duplicate name | Throws ProjectAlreadyExistsException | Reports name already exists |
| Invalid option type | Service not called | Parser reports error |
| Database error | Throws or propagates exception | Shows generic message, logs details |

Do not turn every exception into a success message. If a command fails but the resolver returns exit code **0**, a pipeline may mistakenly assume the task succeeded.

## 19. Common anti-patterns

| Anti-pattern | Consequence | Better organization |
|---|---|---|
| Injecting repositories into @ShellComponent | Command tightly coupled to persistence | Inject a service |
| Writing all rules in @ShellMethod | Hard to reuse and test | Move use case into a service |
| Service calling System.out.println() | Service depends on console UI | Return data for the command to format |
| Service accepting Terminal or ShellContext | Cannot run independently of CLI | Accept a request object or Java parameters |
| Command opening transactions for business logic | Transaction tied to adapter | Place transactions on the service |
| Service returning terminal-formatted strings | Service API locked to one UI | Return a DTO or structured result |
| Repeating validation across commands | Inconsistent rules | Put use case rules in service/domain |
| Catching all exceptions in commands | Hides errors and loses cause | Catch intentionally or use a resolver |
| Creating one service per command | Unnecessary fragmentation | Group use cases by business capability |
| Testing everything with @SpringBootTest | Slow tests and hard-to-isolate failures | Unit test services, test shell, and integration test separately |

## 20. Hands-on exercise: extracting a project command into a service

Start with a **project create** command that currently accesses **ProjectRepository** directly.

Requirements:

1. Create **ProjectService** annotated with **@Service**.
2. Move blank-name and duplicate-name checks into the service.
3. Create **CreateProjectRequest** if the use case takes multiple fields.
4. Create **ProjectSummary** as the return result.
5. Use constructor injection in both the command and the service.
6. Place **@Transactional** on the service method that writes data.
7. Keep the command focused only on accepting options, calling the service, and formatting output.
8. Create dedicated business exceptions for duplicate names and not-found errors.
9. Write unit tests for the service using a mock repository.
10. Write shell tests to verify options and output.
11. Write integration tests for the repository or transactions if the use case requires them.
12. Run the command in both REPL and non-interactive mode to verify the same use case works in both invocation modes.

Expected flow:

~~~text
shell:> project create --name inventory-api --owner platform
Created project 101: inventory-api

shell:> project list
ID   Name           Owner      Status
101  inventory-api  platform   ACTIVE

shell:> project create --name inventory-api --owner platform
Project already exists: inventory-api
~~~

After completing this, try calling **ProjectService** from a test or another adapter. If the service still works without creating a **Terminal** or running Spring Shell, the responsibility boundaries have been cleanly separated.

## 21. Pre-completion checklist

- [ ] @ShellComponent only contains command methods and related presentation logic.
- [ ] @ShellMethod clearly declares name, description, and options.
- [ ] Commands do not access repositories directly.
- [ ] Services are registered with @Service or an appropriate stereotype.
- [ ] Required dependencies are injected via constructor.
- [ ] Services do not depend on Terminal, ShellContext, or Spring Shell-specific APIs.
- [ ] Business rules are validated in the service/domain.
- [ ] Transactions sit at the appropriate use case boundary.
- [ ] Services return DTOs or structured result types.
- [ ] Commands format strings, tables, and messages for the terminal.
- [ ] Business exceptions are strongly typed and preserve causes when needed.
- [ ] Exception resolvers only translate errors into CLI responses.
- [ ] System.exit() is not called in services or command methods.
- [ ] Independent unit tests exist for services.
- [ ] Tests exist for command input/output.
- [ ] Integration tests exist for critical persistence or transactions.

## 22. Conclusion

A Spring Shell command should be a thin coordination layer between the user and the application. It receives options, invokes a service, and presents the result. Services execute use cases, enforce business rules, coordinate repositories or gateways, and manage transactions.

Using **@ShellComponent** and **@ShellMethod** to declare commands, **@Service** to register services, along with constructor injection to make dependencies explicit, keeps Spring Shell types at the CLI boundary and lets services return structured results so the same business logic can be invoked from the shell, REST APIs, schedulers, or batch jobs.

When responsibilities are properly separated, testing services requires no terminal; testing commands only needs to verify input and output. As a result, the application becomes easier to change, easier to test, and is not locked into a single interaction style.

## References

- [Spring Shell 3.1 API: ShellComponent](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellComponent.html)
- [Spring Shell 3.1 API: ShellMethod](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellMethod.html)
- [Spring Shell 3.1 API: ShellOption](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellOption.html)
- [Spring Shell 3.1 API: ExceptionResolver](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/annotation/ExceptionResolver.html)
- [Spring Shell 3.1 API: ShellTestClient](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 3.1 API: ShellTest](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/autoconfigure/ShellTest.html)
- [Spring Shell 3.3 Reference: Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html)
- [Spring Shell 3.1.6 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1.6 Reference: Testing](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Boot: Spring Beans and Dependency Injection](https://docs.spring.io/spring-boot/reference/using/spring-beans-and-dependency-injection.html)
- [Spring Framework: Using @Autowired](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired.html)
- [Spring Framework: Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Shell 3.1 API: CommandExceptionResolver](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandExceptionResolver.html)
- [Spring Shell 3.1 API: CommandHandlingResult](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandHandlingResult.html)
