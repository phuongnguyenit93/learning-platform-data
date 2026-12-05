# Splitting Command Classes by Business Domain and Reusability

When a Spring Shell application has many commands, how you organize classes directly impacts the CLI's scalability and maintainability. Putting all commands in a single class may feel convenient at first, but it quickly becomes hard to read as the application gains more business domains, workflows, and contributors. Conversely, creating one class per command fragments the structure and multiplies the number of components to manage.

A balanced approach is grouping commands by business domain or cohesive use-case group, then placing shared business logic in application services. Command classes focus on the CLI interface: accepting parameters, invoking use cases, and formatting output. Application services hold business workflows so they can be reused across multiple commands or other interfaces.

## 1. Why split command classes?

In a small application, one command class might have only a few methods. As the CLI grows, commands typically expand in several directions:

- Multiple business domains such as project, user, billing, and system.
- Multiple operations per domain: create, view, search, update, delete, and export.
- Composite workflows that must coordinate multiple services.
- Multiple interfaces sharing the same business logic: CLI, REST APIs, background jobs, or admin tools.

If every command lives in one class, dependencies pile into a single constructor, methods become hard to find, and minor edits can ripple through a huge class. If commands directly embed repository queries and business rules, that same logic easily gets duplicated when adding a new interface.

Splitting classes by business domain creates intuitive boundaries: readers can look for project-related commands in `ProjectCommands`, user management commands in `UserCommands`, and aggregate commands in `DashboardCommands`.

## 2. Choose boundaries by business domain

A command class should represent a group of operations sharing the same business context and target audience. For example:

| Command class | Responsibilities |
|---|---|
| `ProjectCommands` | List, view, create, and archive projects |
| `UserCommands` | List, view, and change user status |
| `ReportCommands` | Generate and export reports |
| `DashboardCommands` | Display aggregated data across multiple domains |
| `SystemCommands` | Check status and display operational diagnostics |

Not every entity needs its own command class. Base your split on the groups of actions users need to perform. If two objects are usually manipulated within the same workflow and context, they can live in one class. If a class accumulates operations from unrelated domains with different security rules or lifecycles, that is a sign to split.

Criteria to guide the decision:

- **Cohesion:** do the commands operate on the same domain or serve the same group of use cases?
- **Reasons to change:** do these commands typically change together when business rules evolve?
- **Dependencies:** do the commands rely on the same set of services, or is the class pulling in unrelated dependencies?
- **Permissions:** do the commands share authentication and authorization requirements?
- **Discoverability:** can developers guess which class holds a command from its domain name and action?

Do not split a class merely because it reaches an arbitrary method count. Split when commands no longer share a clear single responsibility.

## 3. Organize packages by business domain

You can place command classes into domain-specific packages while organizing application services and domain types along the same structure:

```text
com.example.projectcli
├── ProjectCliApplication.java
├── command/
│   ├── project/
│   │   └── ProjectCommands.java
│   ├── user/
│   │   └── UserCommands.java
│   ├── report/
│   │   └── ReportCommands.java
│   ├── dashboard/
│   │   └── DashboardCommands.java
│   └── system/
│       └── SystemCommands.java
├── application/
│   ├── project/
│   │   └── ProjectApplicationService.java
│   ├── user/
│   │   └── UserApplicationService.java
│   ├── report/
│   │   └── ReportApplicationService.java
│   └── dashboard/
│       └── DashboardQueryService.java
├── domain/
│   ├── project/
│   └── user/
└── infrastructure/
    ├── persistence/
    └── integration/
```

This layout lets developers trace a request from command to use case to persistence component. Package names are merely a source organization device; packages alone do not enforce security boundaries or prevent classes from calling one another. Dependency rules still need to be upheld through design and project checks.

For small applications, starting with two packages—`command` and `service`—is fine. As the number of domains grows, split by business domain. Do not build out every architectural layer up front if the project does not need it yet.

## 4. Command classes are CLI adapters

A command class should focus on three main tasks:

1. Receive input from Spring Shell.
2. Call the corresponding application service.
3. Convert the result into terminal-friendly output.

The example below uses the Spring Shell 4.x annotation model from version 4.0.2 onward: `@Command` is placed on methods and `@CommandGroup` sets the shared prefix for the group. The imports shown belong to `org.springframework.shell.core.command.annotation`.

```java
package com.example.projectcli.command.project;

import java.util.stream.Collectors;

import com.example.projectcli.application.project.ProjectApplicationService;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(prefix = "project", name = "Project")
public class ProjectCommands {

    private final ProjectApplicationService projects;

    public ProjectCommands(ProjectApplicationService projects) {
        this.projects = projects;
    }

    @Command(name = "list", description = "List projects")
    public String list() {
        var items = projects.listProjects();

        if (items.isEmpty()) {
            return "No projects found.";
        }

        return items.stream()
            .map(item -> item.id() + " - " + item.name())
            .collect(Collectors.joining(System.lineSeparator()));
    }

    @Command(name = "count", description = "Count projects")
    public String count() {
        return "Project count: " + projects.countProjects();
    }
}
```

The command group has prefix `project`, so users invoke:

```text
project list
project count
```

This class does not access repositories directly, does not enforce all business rules on its own, and does not manage transactions. It forwards requests to `ProjectApplicationService` and formats responses for the CLI.

If you are using the Spring Shell 3.x declarative API, adapt to that line's API: `@Command` uses the `command` attribute, lives in a different package, and can specify prefix/group at the class level. Do not mix 3.x and 4.x imports or attributes in the same project.

## 5. Place shared logic in application services

Suppose listing projects is needed by both project management commands and dashboard commands. You should not directly call a command method on another class. Instead, move the query into an application service so both commands invoke the same use case.

Example service:

```java
package com.example.projectcli.application.project;

import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class ProjectApplicationService {

    private final ProjectRepository repository;

    public ProjectApplicationService(ProjectRepository repository) {
        this.repository = repository;
    }

    public List<ProjectSummary> listProjects() {
        return repository.findAllSummaries();
    }

    public long countProjects() {
        return repository.count();
    }
}
```

`ProjectRepository` and `ProjectSummary` represent application components. Query implementation details depend on the project's persistence technology.

The dashboard command can reuse the same service:

```java
package com.example.projectcli.command.dashboard;

import com.example.projectcli.application.project.ProjectApplicationService;
import com.example.projectcli.application.user.UserApplicationService;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(prefix = "dashboard", name = "Dashboard")
public class DashboardCommands {

    private final ProjectApplicationService projects;
    private final UserApplicationService users;

    public DashboardCommands(
            ProjectApplicationService projects,
            UserApplicationService users) {
        this.projects = projects;
        this.users = users;
    }

    @Command(name = "summary", description = "Display overview metrics")
    public String summary() {
        return """
            Projects: %d
            Active users: %d
            """.formatted(
                projects.countProjects(),
                users.countActiveUsers()
            );
    }
}
```

Both command classes rely on the same application service. The rules and query for counting projects are implemented in one place, while each command decides how to present the result for its own purpose.

## 6. Reuse business logic across multiple interfaces

An application service should not depend on Spring Shell. When a service accepts only use-case input data and returns domain results, it can be called from multiple adapters:

```text
                   CLI
                    |
             ProjectCommands
                    |
                    v
              ProjectApplicationService
                    ^
                    |
             ProjectController
                    ^
                    |
                REST API

                    ^
                    |
             ScheduledJob
```

For example, creating a project can be triggered from both the CLI and a REST API. The two adapters may accept input and format errors differently, yet both invoke one use case to guarantee consistent business rules.

Do not pass Spring Shell-specific types such as `CommandContext`, `CommandOption`, or terminal objects into application services. Those types belong to the CLI interface layer. If a service accepts them, it becomes coupled to Spring Shell and hard to reuse outside the CLI.

Instead, pass domain types or request objects:

```java
public record CreateProjectRequest(String name) {
}

public record ProjectSummary(String id, String name) {
}
```

The command converts CLI input into a `CreateProjectRequest`, calls the service, and receives a `ProjectSummary`. A controller can build the exact same request object from REST API JSON.

## 7. When a command must coordinate multiple domains

Some commands do not belong solely to a single domain, instead aggregating data or executing a workflow spanning multiple domains. For instance, `dashboard summary` needs both the project count and the active user count.

In such cases, create an application service dedicated to the composite use case:

```java
@Service
public class DashboardQueryService {

    private final ProjectApplicationService projects;
    private final UserApplicationService users;

    public DashboardQueryService(
            ProjectApplicationService projects,
            UserApplicationService users) {
        this.projects = projects;
        this.users = users;
    }

    public DashboardSummary loadSummary() {
        return new DashboardSummary(
            projects.countProjects(),
            users.countActiveUsers()
        );
    }
}
```

The `DashboardCommands` class simply calls `DashboardQueryService` and formats `DashboardSummary`. Because the aggregation workflow lives in the application layer, it can also be reused from a web dashboard or background task.

Do not let `DashboardCommands` invoke `ProjectCommands.list()` or `UserCommands.list()`. Command methods are UI adapters; calling one command from another couples business workflows to presentation logic and can introduce circular dependencies between classes.

## 8. Distinguish command groups from Java class organization

Spring Shell uses metadata to group commands in help. With the 4.x API, `@CommandGroup` can set a prefix and group name for commands in a class:

```java
@Component
@CommandGroup(prefix = "user", name = "User management")
public class UserCommands {

    @Command(name = "list", description = "List users")
    public String list() {
        // Call UserApplicationService
        return "User list";
    }
}
```

This group helps users discover commands like `user list`. However, group metadata and package/class structure are two separate decisions:

- `@CommandGroup` controls prefixes and group metadata in the CLI.
- Packages and class names organize source code for developers.
- Application services organize use cases and business workflows.
- Domain models express business rules and state.

A class can sit in package `command/project` and carry `@CommandGroup(prefix = "project")`, yet Spring Shell does not automatically guarantee that every command in that package belongs to the same group. You must declare metadata according to the API of your Spring Shell version.

With Spring Shell 3.x, declarative `@Command` can be placed at the class level to specify a prefix and group. With 4.x, that responsibility moves to `@CommandGroup`; `@Command` goes only on methods. Verify the exact API before applying examples.

## 9. Place validation and error handling in the right layer

Organizing command classes by domain does not mean every check belongs inside command classes. Distinguish the following:

| Check type | Appropriate layer | Example |
|---|---|---|
| Syntax and binding | CLI boundary / Spring Shell | Was an option provided? Can a string parse into a number? |
| Early input validation | Command adapter or shared validator | Is the name non-empty? Does the code match the expected format? |
| Business rules | Application service or domain | Is the project name duplicated? Does the current state allow archiving? |
| Authorization | Security layer and use case | Is the user permitted to delete the project? |
| Error presentation | Command adapter | Translate errors into concise, readable terminal messages |

A business rule must be enforced regardless of whether the use case is invoked from the CLI, a REST API, or a job. Therefore, never keep a business rule solely inside a command method.

Command adapters can catch categorized exceptions to translate them into user-friendly messages. Avoid copying identical error-handling blocks into every command class. When error translation repeats frequently, extract a shared presenter or common error-handling mechanism suited to your application.

## 10. Share presentation components selectively

Some formatting logic repeats across commands, such as formatting tables, dates, or lists. You can extract dedicated formatters:

```java
import java.util.List;
import java.util.stream.Collectors;

import com.example.projectcli.application.project.ProjectSummary;
import org.springframework.stereotype.Component;

@Component
public class ProjectTableFormatter {

    public String format(List<ProjectSummary> projects) {
        if (projects.isEmpty()) {
            return "No projects found.";
        }

        return projects.stream()
            .map(project -> "%s | %s".formatted(
                project.id(),
                project.name()
            ))
            .collect(Collectors.joining(System.lineSeparator()));
    }
}
```

`ProjectCommands` can inject this formatter to keep output consistent. Formatters belong to the interface layer and should never become a home for data queries or business rules.

Do not create a giant `CommonCommands` or `Utils` class containing unrelated utility methods. Place shared components according to their actual responsibility: formatters for output, validators for reusable input checks, application services for use cases, and adapters for external integrations.

## 11. Signs that classes should be split or merged

| Sign | Recommended action |
|---|---|
| One command class has many project and user methods depending on unrelated services | Split into classes by domain |
| Multiple commands in the same domain share services and change together | Keep in the same command class |
| One command coordinates multiple domains and has its own workflow | Create an application service for the composite use case |
| Multiple command classes repeat the same table formatting logic | Extract a shared formatter |
| A class has only one tiny command with no related group | Keep it separate or merge with a class sharing the same responsibility |
| Commands in the same domain have vastly different permission or lifecycle requirements | Consider splitting by responsibility group or operational scope |

The goal is reducing unrelated reasons to change within a single class while keeping operations that are discovered and developed together close to one another.

## 12. Test along responsibility boundaries

When commands and application services are separated, each layer can be tested at the appropriate level:

- **Application service:** test business rules, repository coordination, and behavior on invalid data.
- **Command adapter:** verify the command invokes the right use case, maps input, and produces the expected CLI output.
- **Formatter:** test output for empty lists, normal records, and edge-case values.
- **Spring Shell integration:** boot the application context, verify commands are registered, and confirm they can be invoked by their expected names.

There is no need to re-test the same business rule at every layer. Service tests verify business rules; command tests verify the adapter connecting CLI to service; integration tests verify command registration configuration.

For example, if you rename a command from `project list` to `project ls`, tests at the command or integration layer should verify the new name is registered and any compatibility aliases still work. Application service tests do not need to care about command names.

## 13. Common organization pitfalls

**One class holding every command.** The class quickly accumulates too many dependencies and too many reasons to change. Split by business domain or cohesive use-case group.

**One class per method.** Over-fragmentation multiplies bean counts and scatters commands that belong together in context. Group commands with shared responsibilities.

**Commands calling other commands.** This creates coupling to CLI adapters and drags presentation logic along. Move shared use cases into application services.

**Duplicating business logic across commands.** When rules change, copies drift out of sync. Place rules in services or the domain.

**Commands accessing repositories directly.** The CLI layer becomes tied to persistence and risks bypassing use cases, transactions, or business rules. Call application services instead.

**Using CommandGroup as a substitute for class design.** Help display groups do not establish code boundaries. You still need packages and classes with clear responsibilities.

**Creating a catch-all CommonService.** A shared component without a single clear responsibility becomes a dependency magnet. Split services by use case and domain.

**Passing CommandContext into application services.** This couples business logic to Spring Shell and prevents reuse. Map required data into request objects or domain types.

**Exposing domain entities directly.** Entities may contain internal fields or complex relationships. Use DTOs or projections tailored to CLI output.

## 14. Workflow for organizing commands for a new domain

When adding a new business domain, follow this sequence:

1. Identify the operations users need to perform within that domain.
2. Group related operations into a command class.
3. Pick a prefix and help group name matching the CLI conventions.
4. Define application services for each required use case.
5. Place business rules and data access in their proper layers.
6. Inject services into the command class via constructor injection.
7. Format results in the CLI adapter or a shared formatter.
8. Verify commands register properly without name or alias collisions.
9. Test services and command adapters at their respective boundaries.

When a new command must coordinate multiple domains, treat it as a composite use case and place orchestration in the application layer. This keeps command classes independent and makes the workflow reusable.

## 15. Design checklist

- [ ] Commands are grouped by business domain or cohesive use-case group.
- [ ] Class and package names make commands easy for developers to locate.
- [ ] Every command class has clear responsibilities and a focused set of dependencies.
- [ ] Command adapters only handle input, invoke use cases, and format output.
- [ ] Business rules reside in application services or the domain.
- [ ] Multiple commands can share the same application service.
- [ ] Commands never directly invoke command methods on other classes.
- [ ] Composite use cases are structured in the application layer.
- [ ] `CommandContext` and terminal types do not leak into domain or application services.
- [ ] Shared formatters and validators each have a single, concrete responsibility.
- [ ] `@CommandGroup` and `@Command` metadata match the Spring Shell version in use.
- [ ] Services and command adapters are tested across their own boundaries.

## 16. References

- [Spring Shell 4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html): command registration model and how Spring Shell discovers commands.
- [Spring Shell 4 — Command annotation API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): metadata declared on command methods.
- [Spring Shell 4 — CommandGroup API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html): command group prefixes and metadata.

Splitting commands by business domain keeps the CLI understandable as features grow. Reusability comes from placing use cases and business rules inside application services independent of Spring Shell. When command classes act as thin adapters, the same business logic can serve multiple commands and multiple interfaces without duplicating code.
