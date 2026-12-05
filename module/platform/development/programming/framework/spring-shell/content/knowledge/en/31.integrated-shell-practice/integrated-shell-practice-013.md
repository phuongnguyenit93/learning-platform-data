# Capstone Exercise: From CLI Specification to a Documented and Tested Tool

This practice exercise brings the pieces of Spring Shell together into a small, runnable product that persists data, guides users, and is tested before release. You will build **Project CLI** to manage a list of projects: create projects, view details, list projects, and archive projects. The tool must work in the REPL, run single commands from the terminal, execute scripts, return structured output, distinguish errors by exit code, and include usage documentation.

The goal is to complete a reviewable development cycle:

1. Write the CLI specification and acceptance criteria.
2. Design the domain, service, and data persistence layer.
3. Declare commands, converters, and validation.
4. Implement interactive, non-interactive, and script modes.
5. Define output formats, exception handling, and exit codes.
6. Write unit tests, shell tests, and process tests.
7. Package an executable JAR and test it in a clean environment.
8. Write the README, example scripts, and release checklist.

The examples target Spring Shell 3.1.6, Spring Boot 3.1.6, and Java 17 as a baseline. If your project uses another version, verify the matching APIs and dependencies before copying code.

## 1. Problem Statement and Product Scope

A development team needs a small command-line tool to track internal projects. Users need to create projects, look them up by code, list them, and archive finished projects. The tool must work when an operator opens the REPL, when CI invokes a single command, and when a script executes multiple sequential operations.

Project CLI manages these fields:

| Field | Type | Rules |
|---|---|---|
| Code | Formatted string | Required, format `OPS-1024` |
| Name | String | Required, up to 60 characters |
| Owner | String | Required, up to 40 characters |
| Priority | Integer | Between 1 and 5 |
| Status | Enum | `ACTIVE` or `ARCHIVED` |

Project codes are unique. Creating a duplicate code must report an error. Archiving a project does not delete data; the command transitions its status to `ARCHIVED`. Calling archive again on an already-archived project leaves the result unchanged.

So the capstone can run across multiple processes, data is persisted in a JSON file. A file adapter fits a personal tool or single process operating at a time. If multiple users or concurrent processes update data simultaneously, replace the adapter with a database providing transactions and proper concurrency control.

## 2. Writing the CLI Specification Before Writing Code

The specification must describe the syntax users type, not just Java method names.

### 2.1. Command Contract

| Command | Purpose | Input | Success Output |
|---|---|---|---|
| `project create` | Create a project | `--code`, `--name`, `--owner`, `--priority` | Project code and status |
| `project show` | View one project | `--code` | A single project record |
| `project list` | List projects | `--limit`, `--format` | Table or JSON |
| `project archive` | Archive a project | `--code` | Status `ARCHIVED` |

Invocation examples:

~~~text
project create --code OPS-1024 --name "Inventory API" --owner platform --priority 3
project show --code OPS-1024
project list --limit 20 --format TABLE
project list --limit 20 --format JSON
project archive --code OPS-1024
~~~

Command keys and option names form the public interface. When refactoring implementation details, preserve these names unless an explicit breaking change is decided.

### 2.2. Input Rules

- `--code`, `--name`, and `--owner` are required when creating a project.
- `--priority` defaults to `3`, bounded from `1` to `5`.
- `--limit` defaults to `20`, bounded from `1` to `100`.
- `--format` defaults to `TABLE`, accepting `TABLE` or `JSON`.
- Codes are normalized to uppercase before saving.
- Names and owners are trimmed of leading and trailing whitespace.
- Missing codes must be distinguished from existing codes.
- Invalid input must never write data.

### 2.3. Output and Exit Code Rules

| Scenario | Message | Non-Interactive Exit Code |
|---|---|---:|
| Success | Command output | 0 |
| Invalid syntax or conversion | Input error message | 2 by parser default |
| Project not found | `Project not found` | 3 |
| Project code already exists | `Project already exists` | 4 |
| Store read/write failure | `Project store error` | 5 |
| Unexpected error | Safe error message | 1 |

Exit codes `3`, `4`, and `5` are this exercise's contract. Spring Shell 3.1.x defaults to `2` for option parsing errors and `1` for general errors; we add domain error codes via an exception resolver.

Exit codes are meaningful only in non-interactive processes. In the REPL, failing commands display a message while letting the user continue working.

### 2.4. Acceptance Criteria

The exercise is complete only when:

- You can create a project and read it back after starting a new process.
- Duplicate codes do not overwrite existing projects.
- Malformed codes are rejected before writing data.
- Blank names and out-of-range priorities are rejected by validation.
- List returns a stable sort order and enforces the row limit.
- JSON output parses cleanly with standard JSON tools.
- Archive transitions status and is idempotent.
- REPL, non-interactive, and script modes all work.
- Domain errors return the expected exit codes in real processes.
- Tests cover converters, service, repository, commands, and processes.
- The JAR runs from another working directory when the store path is configured as an absolute path.
- README covers build, run, configuration, scripting, and error handling instructions.

## 3. Architectural Design

Separate the command adapter from business logic and data storage:

~~~mermaid
flowchart TD
    U["User / Script / CI"] --> R["Spring Shell runners"]
    R --> P["Parser and argument binding"]
    P --> C["ProjectCommands"]
    C --> CV["Converter and Bean Validation"]
    CV --> S["ProjectService"]
    S --> D["Domain model and business rules"]
    S --> RP["ProjectRepository"]
    RP --> J["JsonProjectRepository"]
    J --> F["projects.json"]
    C --> EH["CommandExceptionResolver"]
    EH --> O["Message and exit code"]
    C --> OUT["Table / JSON output"]
~~~

Classes have dedicated responsibilities:

| Component | Responsibility |
|---|---|
| `ProjectCode` | Normalizes and validates code format |
| `Project` | Represents project state |
| `ProjectRepository` | Contract for reading and saving projects |
| `JsonProjectRepository` | Persists data into a JSON file |
| `ProjectService` | Rules for creating, finding, listing, and archiving |
| `StringToProjectCodeConverter` | Converts tokens into `ProjectCode` |
| `ProjectCommands` | Accepts input and formats output |
| `ProjectCommandExceptionResolver` | Maps domain errors to messages and exit codes |

Commands never read or write files directly. The repository knows nothing about terminals. The service has no dependency on Spring Shell. This separation allows testing business logic without starting a terminal.

## 4. Creating the Project and Declaring Dependencies

You can create a Gradle project with Java 17 and Spring Boot 3.1.6. Example `build.gradle`:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.1.6'
    id 'io.spring.dependency-management' version '1.1.3'
}

group = 'com.example'
version = '0.1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.shell:spring-shell-starter:3.1.6'
    implementation 'org.springframework.boot:spring-boot-starter-validation'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.shell:spring-shell-test:3.1.6'
    testImplementation 'org.springframework.shell:spring-shell-test-autoconfigure:3.1.6'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

The Spring Shell starter supplies the parser, runners, terminal integration, and command infrastructure. The validation starter supplies a Jakarta Bean Validation provider. Test dependencies provide JUnit, Spring test, and shell test support.

Recommended source layout:

~~~text
project-cli/
├── build.gradle
├── settings.gradle
├── README.md
├── scripts/
│   └── bootstrap.shell
└── src/
    ├── main/
    │   ├── java/com/example/projectcli/
    │   │   ├── ProjectCliApplication.java
    │   │   ├── command/
    │   │   │   ├── ProjectCommands.java
    │   │   │   └── ProjectCommandExceptionResolver.java
    │   │   ├── domain/
    │   │   │   ├── Project.java
    │   │   │   ├── ProjectCode.java
    │   │   │   └── ProjectStatus.java
    │   │   ├── service/
    │   │   │   ├── ProjectService.java
    │   │   │   ├── ProjectNotFoundException.java
    │   │   │   ├── ProjectAlreadyExistsException.java
    │   │   │   └── ProjectStoreException.java
    │   │   └── store/
    │   │       ├── ProjectRepository.java
    │   │       └── JsonProjectRepository.java
    │   └── resources/
    │       └── application.yml
    └── test/
        └── java/com/example/projectcli/
            ├── domain/
            ├── service/
            ├── store/
            ├── command/
            └── process/
~~~

Keep packages within the application class's component scan scope. Placing the application class in the root package `com.example.projectcli` allows Spring Boot to scan all subpackages.

## 5. Configuring the Application

Create `ProjectCliApplication`:

~~~java
package com.example.projectcli;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProjectCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(ProjectCliApplication.class, args);
    }
}
~~~

Configure `application.yml`:

~~~yaml
spring:
  main:
    banner-mode: "off"
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true

project:
  store:
    path: ./data/projects.json
~~~

In Spring Shell 3.1.x, interactive, non-interactive, and script runners are enabled by default; declaring them explicitly in the file helps maintainers see which modes the product supports. The runners pick the execution mode matching the incoming arguments.

The store path is configured via `project.store.path`. On a local workstation, a user data directory works well; in CI or schedulers, pass an absolute path via environment variable or command-line property to avoid depending on the working directory. The example uses a relative path for convenient first-time execution.

Do not place project data inside build directories because clean tasks or artifact replacements can wipe data. In production, establish backup, file permissions, and retention policies.

## 6. Building the Domain Model

### 6.1. ProjectCode

Code is a value object. Its constructor normalizes to uppercase and rejects invalid formats:

~~~java
package com.example.projectcli.domain;

import java.util.Locale;

public record ProjectCode(String value) {

    public ProjectCode {
        if (value == null) {
            throw new IllegalArgumentException("Project code is required");
        }

        value = value.trim().toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z]{3}-[0-9]{4}")) {
            throw new IllegalArgumentException(
                    "Project code must match AAA-1234");
        }
    }
}
~~~

The format is three letters, a hyphen, and four digits. Normalization lives in the domain type so every caller obeys the same rule, including calls from tests or other adapters.

### 6.2. Project and ProjectStatus

~~~java
package com.example.projectcli.domain;

public enum ProjectStatus {
    ACTIVE,
    ARCHIVED
}
~~~

~~~java
package com.example.projectcli.domain;

public record Project(
        String code,
        String name,
        String owner,
        int priority,
        ProjectStatus status) {
}
~~~

The repository stores the code as a canonical string. That keeps JSON human-readable and independent of how Jackson serializes value objects.

## 7. Creating the Repository for Persistent Storage

### 7.1. Repository Contract

~~~java
package com.example.projectcli.store;

import java.util.List;
import java.util.Optional;

import com.example.projectcli.domain.Project;

public interface ProjectRepository {

    List<Project> findAll();

    Optional<Project> findByCode(String code);

    Project save(Project project);
}
~~~

The service depends only on this interface. Later you can swap the JSON file for JDBC or an API without changing commands.

### 7.2. Storage Exception

~~~java
package com.example.projectcli.service;

public class ProjectStoreException extends RuntimeException {

    public ProjectStoreException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Never return an empty list when the JSON file is corrupted. An empty list is a valid business result; a corrupted file is a storage failure. Distinguish the two cases so users do not mistakenly think their data vanished.

### 7.3. JSON Repository

~~~java
package com.example.projectcli.store;

import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import com.example.projectcli.domain.Project;
import com.example.projectcli.service.ProjectStoreException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Repository;

@Repository
public class JsonProjectRepository implements ProjectRepository {

    private final ObjectMapper objectMapper;
    private final Path file;

    public JsonProjectRepository(
            ObjectMapper objectMapper,
            @Value("${project.store.path}") String filePath) {
        this.objectMapper = objectMapper;
        this.file = Paths.get(filePath).toAbsolutePath().normalize();
    }

    @Override
    public synchronized List<Project> findAll() {
        return List.copyOf(readAll());
    }

    @Override
    public synchronized Optional<Project> findByCode(String code) {
        return readAll().stream()
                .filter(project -> project.code().equals(code))
                .findFirst();
    }

    @Override
    public synchronized Project save(Project project) {
        List<Project> projects = readAll();
        projects.removeIf(existing ->
                existing.code().equals(project.code()));
        projects.add(project);
        writeAll(projects);
        return project;
    }

    private List<Project> readAll() {
        if (!Files.exists(file)) {
            return new ArrayList<>();
        }

        try {
            List<Project> projects = objectMapper.readValue(
                    file.toFile(),
                    new TypeReference<List<Project>>() {});
            return projects == null
                    ? new ArrayList<>()
                    : new ArrayList<>(projects);
        }
        catch (IOException ex) {
            throw new ProjectStoreException(
                    "Cannot read project store: " + file, ex);
        }
    }

    private void writeAll(List<Project> projects) {
        Path parent = file.getParent();

        try {
            Files.createDirectories(parent);
            Path temporary = Files.createTempFile(
                    parent, "projects-", ".tmp");

            try {
                objectMapper.writerWithDefaultPrettyPrinter()
                        .writeValue(temporary.toFile(), projects);

                try {
                    Files.move(
                            temporary,
                            file,
                            StandardCopyOption.ATOMIC_MOVE,
                            StandardCopyOption.REPLACE_EXISTING);
                }
                catch (AtomicMoveNotSupportedException ex) {
                    Files.move(
                            temporary,
                            file,
                            StandardCopyOption.REPLACE_EXISTING);
                }
            }
            finally {
                Files.deleteIfExists(temporary);
            }
        }
        catch (IOException ex) {
            throw new ProjectStoreException(
                    "Cannot write project store: " + file, ex);
        }
    }
}
~~~

The repository creates parent directories when needed. When writing, it writes to a temporary file in the same directory and then swaps the main file via move. If the filesystem does not support atomic moves, the adapter falls back to a standard replace.

Methods are synchronized within an instance to prevent two threads in the same process from writing concurrently. This mechanism does not lock across separate OS processes. Therefore, this exercise assumes a single Project CLI process updates the file at a time. Never use this adapter as a concurrent multi-user database.

## 8. Writing the Service and Business Rules

### 8.1. Domain Exceptions

~~~java
package com.example.projectcli.service;

public class ProjectNotFoundException extends RuntimeException {

    public ProjectNotFoundException(String code) {
        super("Project not found: " + code);
    }
}
~~~

~~~java
package com.example.projectcli.service;

public class ProjectAlreadyExistsException extends RuntimeException {

    public ProjectAlreadyExistsException(String code) {
        super("Project already exists: " + code);
    }
}
~~~

### 8.2. ProjectService

~~~java
package com.example.projectcli.service;

import java.util.Comparator;
import java.util.List;

import com.example.projectcli.domain.Project;
import com.example.projectcli.domain.ProjectCode;
import com.example.projectcli.domain.ProjectStatus;
import com.example.projectcli.store.ProjectRepository;

import org.springframework.stereotype.Service;

@Service
public class ProjectService {

    private final ProjectRepository repository;

    public ProjectService(ProjectRepository repository) {
        this.repository = repository;
    }

    public Project create(
            ProjectCode code,
            String name,
            String owner,
            int priority) {

        if (repository.findByCode(code.value()).isPresent()) {
            throw new ProjectAlreadyExistsException(code.value());
        }

        Project project = new Project(
                code.value(),
                name.trim(),
                owner.trim(),
                priority,
                ProjectStatus.ACTIVE);

        return repository.save(project);
    }

    public Project find(ProjectCode code) {
        return repository.findByCode(code.value())
                .orElseThrow(() ->
                        new ProjectNotFoundException(code.value()));
    }

    public List<Project> list(int limit) {
        return repository.findAll().stream()
                .sorted(Comparator.comparing(Project::code))
                .limit(limit)
                .toList();
    }

    public Project archive(ProjectCode code) {
        Project current = find(code);

        if (current.status() == ProjectStatus.ARCHIVED) {
            return current;
        }

        Project archived = new Project(
                current.code(),
                current.name(),
                current.owner(),
                current.priority(),
                ProjectStatus.ARCHIVED);

        return repository.save(archived);
    }
}
~~~

The service is responsible for checking duplicate codes, looking up projects, and archiving. Syntax validation on commands gives early feedback; the service still enforces business rules because it can be invoked by other adapters.

Archive is idempotent: calling it again neither changes the project to another state nor creates a new record. This property is helpful for script retries.

## 9. Registering the Converter

Spring Shell receives tokens as text and needs to convert them to ProjectCode. Create a converter:

~~~java
package com.example.projectcli.command;

import com.example.projectcli.domain.ProjectCode;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class StringToProjectCodeConverter
        implements Converter<String, ProjectCode> {

    @Override
    public ProjectCode convert(String source) {
        return new ProjectCode(source);
    }
}
~~~

The converter is component-scanned as a bean. Spring's ConversionService uses the source/target type pair to locate the matching converter.

The converter only normalizes and validates format. It does not query the repository to check whether a code exists. Existence or non-existence is a business rule belonging to the service.

## 10. Writing Commands and Formatting Output

### 10.1. OutputFormat

~~~java
package com.example.projectcli.command;

public enum OutputFormat {
    TABLE,
    JSON
}
~~~

### 10.2. ProjectCommands

~~~java
package com.example.projectcli.command;

import java.util.List;
import java.util.Locale;

import com.example.projectcli.domain.Project;
import com.example.projectcli.domain.ProjectCode;
import com.example.projectcli.service.ProjectService;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ProjectCommands {

    private final ProjectService service;
    private final ObjectMapper objectMapper;

    public ProjectCommands(
            ProjectService service,
            ObjectMapper objectMapper) {
        this.service = service;
        this.objectMapper = objectMapper;
    }

    @ShellMethod(
            key = "project create",
            value = "Create a project.")
    public String create(
            @ShellOption("--code") ProjectCode code,
            @ShellOption("--name")
            @NotBlank
            @Size(max = 60) String name,
            @ShellOption("--owner")
            @NotBlank
            @Size(max = 40) String owner,
            @ShellOption(value = "--priority", defaultValue = "3")
            @Min(1)
            @Max(5) int priority) {

        Project project = service.create(
                code, name, owner, priority);

        return "Created project " + project.code()
                + " (" + project.status() + ")";
    }

    @ShellMethod(
            key = "project show",
            value = "Show a project.")
    public String show(
            @ShellOption("--code") ProjectCode code)
            throws JsonProcessingException {

        Project project = service.find(code);

        return objectMapper.writerWithDefaultPrettyPrinter()
                .writeValueAsString(project);
    }

    @ShellMethod(
            key = "project list",
            value = "List projects.")
    public String list(
            @ShellOption(value = "--limit", defaultValue = "20")
            @Min(1)
            @Max(100) int limit,
            @ShellOption(value = "--format", defaultValue = "TABLE")
            OutputFormat format)
            throws JsonProcessingException {

        List<Project> projects = service.list(limit);

        if (format == OutputFormat.JSON) {
            return objectMapper.writeValueAsString(projects);
        }

        return renderTable(projects);
    }

    @ShellMethod(
            key = "project archive",
            value = "Archive a project.")
    public String archive(
            @ShellOption("--code") ProjectCode code) {

        Project project = service.archive(code);
        return "Archived project " + project.code();
    }

    private String renderTable(List<Project> projects) {
        if (projects.isEmpty()) {
            return "No projects found.";
        }

        StringBuilder output = new StringBuilder();

        output.append(String.format(
                Locale.ROOT,
                "%-12s %-24s %-16s %-8s %-10s%n",
                "CODE", "NAME", "OWNER", "PRIORITY", "STATUS"));

        for (Project project : projects) {
            output.append(String.format(
                    Locale.ROOT,
                    "%-12s %-24s %-16s %-8d %-10s%n",
                    project.code(),
                    project.name(),
                    project.owner(),
                    project.priority(),
                    project.status()));
        }

        return output.toString();
    }
}
~~~

Commands only coordinate the service and format output. They do not know where the JSON file lives. If the repository is replaced by a database, the commands do not change.

Option names and defaults are declared directly in annotations. Bean Validation checks name, owner, and priority after inputs bind. The ProjectCode converter validates code format before the method runs.

If the format enum does not convert the way users type it, clearly document TABLE and JSON in help/README or add a custom converter. Never assume every parser normalizes enum casing by the same rules.

## 11. Mapping Errors to Messages and Exit Codes

Spring Shell 3.1.x supports CommandExceptionResolver. The resolver returns a CommandHandlingResult that can hold both a message and an exit code.

~~~java
package com.example.projectcli.command;

import com.example.projectcli.service.ProjectAlreadyExistsException;
import com.example.projectcli.service.ProjectNotFoundException;
import com.example.projectcli.service.ProjectStoreException;

import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommandExceptionResolver
        implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception exception) {
        if (exception instanceof ProjectNotFoundException) {
            return CommandHandlingResult.of(
                    exception.getMessage(), 3);
        }

        if (exception instanceof ProjectAlreadyExistsException) {
            return CommandHandlingResult.of(
                    exception.getMessage(), 4);
        }

        if (exception instanceof ProjectStoreException) {
            return CommandHandlingResult.of(
                    "Project store error: " + exception.getMessage(),
                    5);
        }

        return null;
    }
}
~~~

Return null when this resolver does not handle an exception so the next resolver can proceed. Never catch all exceptions and assign a single code when the application needs to distinguish parse errors, domain errors, and system failures.

In Spring Shell 3.1.x, CommandHandlingResult's exit code takes effect in non-interactive mode. When users run the REPL, the resolver prints the message so they can continue. Verify actual exit codes with process tests rather than inferring them from messages.

If store errors should not expose file paths or internal details, log the cause on the application side and return only a safe message to users. The example prints the path for convenience during this practice exercise; production applications should adjust detail levels accordingly.

## 12. Checking Runner Configuration and Execution Modes

Spring Shell 3.1.x provides three runners:

- InteractiveShellRunner opens the REPL.
- NonInteractiveShellRunner runs a command passed via arguments.
- ScriptShellRunner executes commands from a script file.

Spring Shell 3.1.x runners are enabled by default; they can be toggled via properties:

- `spring.shell.interactive.enabled`
- `spring.shell.noninteractive.enabled`
- `spring.shell.script.enabled`

### 12.1. Interactive REPL

Run the application without command arguments in a terminal:

~~~bash
java -jar build/libs/project-cli-0.1.0.jar
~~~

Then type:

~~~text
shell:> help
shell:> project create --code OPS-1024 --name "Inventory API" --owner platform --priority 3
shell:> project list
shell:> project show --code OPS-1024
shell:> project archive --code OPS-1024
shell:> exit
~~~

The REPL keeps the same ApplicationContext throughout the session. Users can run multiple commands without restarting the JVM.

### 12.2. Non-Interactive Command

Pass the command and options after the JAR filename:

~~~bash
java -jar build/libs/project-cli-0.1.0.jar project list --limit 20 --format JSON
~~~

One process runs one command and exits. This mode fits shell scripts and CI. Because data is persisted to a file, the next command in a new process can still read previously created projects.

### 12.3. Script Mode

Create `scripts/bootstrap.shell`:

~~~text
// Create sample projects
project create --code OPS-1001 --name "Inventory API" --owner platform --priority 3
project create --code OPS-1002 --name "Billing Worker" --owner finance --priority 4
project list --limit 50 --format TABLE
~~~

In Spring Shell 3.1.6, ScriptShellRunner intercepts process arguments starting with `@` and treats the remainder as the script path:

~~~bash
java -jar build/libs/project-cli-0.1.0.jar @scripts/bootstrap.shell
~~~

The script runner executes commands in order from the file and then exits the process. Ensure the script path resolves against the current working directory; when running from a scheduler, use an absolute path or set an explicit working directory.

Verify how errors inside a script behave using process tests. Never assume a script will stop or continue as desired without verifying your exact Spring Shell version and runner behavior.

### 12.4. Distinguishing Runners from Commands

A command can be invoked across multiple modes, though certain interactive commands make sense only in the REPL. For example, a shell exit command makes no business sense non-interactively.

Document applicable modes per command if necessary. For Project CLI, all four business commands must work in REPL, non-interactive, and script modes.

## 13. Testing Layer by Layer

Do not rely on a single test to verify the entire product. Each layer needs appropriate tests.

| Layer | Target | Tools |
|---|---|---|
| Value object | Format and normalization of ProjectCode | JUnit |
| Converter | String to ProjectCode | JUnit |
| Service | Duplicate, not found, idempotent archive | JUnit/Mockito |
| Repository | JSON read/write and file errors | JUnit, @TempDir |
| Shell command | Registration, parsing, validation, output | @ShellTest, ShellTestClient |
| Process | stdout, stderr, exit code, and shutdown | ProcessBuilder |

### 13.1. Testing ProjectCode and Converter

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class ProjectCodeTests {

    @Test
    void normalizesCodeToUppercase() {
        assertThat(new ProjectCode("ops-1024").value())
                .isEqualTo("OPS-1024");
    }

    @Test
    void rejectsInvalidFormat() {
        assertThatThrownBy(() -> new ProjectCode("bad-code"))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

Standalone converter test:

~~~java
class StringToProjectCodeConverterTests {

    private final StringToProjectCodeConverter converter =
            new StringToProjectCodeConverter();

    @Test
    void convertsValidCode() {
        assertThat(converter.convert("ops-1024").value())
                .isEqualTo("OPS-1024");
    }

    @Test
    void rejectsInvalidCode() {
        assertThatThrownBy(() -> converter.convert("invalid"))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

These two tests verify domain and converter logic. They do not yet prove Spring registered the converter or that the shell uses the right ConversionService.

### 13.2. Testing the Service

Use a simple fake repository or Mockito to verify business rules:

~~~java
@Test
void createRejectsDuplicateCode() {
    ProjectRepository repository = mock(ProjectRepository.class);
    ProjectService service = new ProjectService(repository);

    when(repository.findByCode("OPS-1024"))
            .thenReturn(Optional.of(existingProject()));

    assertThatThrownBy(() -> service.create(
            new ProjectCode("OPS-1024"),
            "Inventory API",
            "platform",
            3))
            .isInstanceOf(ProjectAlreadyExistsException.class);

    verify(repository, never()).save(any());
}
~~~

Idempotent archive test:

~~~java
@Test
void archivingArchivedProjectDoesNotWriteAgain() {
    Project archived = new Project(
            "OPS-1024",
            "Inventory API",
            "platform",
            3,
            ProjectStatus.ARCHIVED);

    ProjectRepository repository = mock(ProjectRepository.class);
    when(repository.findByCode("OPS-1024"))
            .thenReturn(Optional.of(archived));

    ProjectService service = new ProjectService(repository);

    assertThat(service.archive(new ProjectCode("OPS-1024")))
            .isEqualTo(archived);

    verify(repository, never()).save(any());
}
~~~

These examples assume helper methods for Project fixtures and Mockito/AssertJ static imports. In real tests, keep fixtures explicit so reviewers can clearly see initial state.

### 13.3. Testing the JSON Repository

Use a temporary directory so tests never write to the real home directory:

~~~java
@TempDir
Path tempDir;

@Test
void savesAndReadsProject() {
    ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
    Path file = tempDir.resolve("projects.json");

    JsonProjectRepository repository =
            new JsonProjectRepository(mapper, file.toString());

    Project project = new Project(
            "OPS-1024",
            "Inventory API",
            "platform",
            3,
            ProjectStatus.ACTIVE);

    repository.save(project);

    assertThat(repository.findByCode("OPS-1024"))
            .contains(project);
}
~~~

If using Spring Boot's configured ObjectMapper, the test context can inject that mapper instead of instantiating one manually. The goal is verifying persistence and confirming the file is written at the expected path.

Add tests for malformed or unreadable JSON files. The repository must throw ProjectStoreException rather than pretending to return an empty list.

## 14. Shell Tests with ShellTestClient

Spring Shell provides test support to simulate a user sending commands and inspecting the terminal screen.

In Spring Shell 3.1.x, the non-interactive method is spelled `nonInterative`. Use the exact API spelling of your project's dependency version.

Example:

~~~java
import static org.awaitility.Awaitility.await;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.concurrent.TimeUnit;

import com.example.projectcli.domain.Project;
import com.example.projectcli.domain.ProjectStatus;
import com.example.projectcli.service.ProjectService;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectCommandTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ProjectService projectService;

    @Test
    void listCommandDisplaysProjects() {
        when(projectService.list(20)).thenReturn(List.of(
                new Project("OPS-1024", "Inventory API",
                        "platform", 3, ProjectStatus.ACTIVE)));

        var session = client.nonInterative(
                "project", "list",
                "--limit", "20",
                "--format", "TABLE")
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("CODE")
                        .containsText("NAME"));
    }
}
~~~

Use Awaitility because the shell may update the screen asynchronously. Never inspect the screen immediately after run assuming output is already flushed.

### 14.1. Testing Validation

Send invalid input:

~~~java
import static org.awaitility.Awaitility.await;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.concurrent.TimeUnit;

import com.example.projectcli.service.ProjectService;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectValidationCommandTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ProjectService projectService;

    @Test
    void blankNameIsRejectedBeforeServiceCall() {
        var session = client.nonInterative(
                "project", "create",
                "--code", "OPS-1024",
                "--name", "",
                "--owner", "platform",
                "--priority", "3")
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("must not be blank"));

        verifyNoInteractions(projectService);
    }
}
~~~

This test verifies the validation message and confirms the service is never invoked. If the application customizes messages or locales, replace the asserted text with a stable application-defined message.

### 14.2. Testing the Converter

~~~java
import static org.awaitility.Awaitility.await;
import static org.mockito.Mockito.when;

import java.util.concurrent.TimeUnit;

import com.example.projectcli.domain.Project;
import com.example.projectcli.domain.ProjectCode;
import com.example.projectcli.domain.ProjectStatus;
import com.example.projectcli.service.ProjectService;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectCodeConversionCommandTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ProjectService projectService;

    @Test
    void convertsLowercaseCodeBeforeCallingService() {
        when(projectService.find(new ProjectCode("OPS-1024")))
                .thenReturn(new Project("OPS-1024", "Inventory API",
                        "platform", 3, ProjectStatus.ACTIVE));
        var session = client.nonInterative(
                "project", "show",
                "--code", "ops-1024")
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("OPS-1024"));
    }
}
~~~

This test stubs the service with the canonical ProjectCode and verifies that the shell converts `ops-1024` to `OPS-1024` before invoking the service. That verifies the converter through the actual command execution path.

### 14.3. Testing the Script Runner

You can verify the script runner with a process integration test using a temporary script file. Avoid only calling ScriptShellRunner directly if the goal is confirming the packaged executable is properly configured with the runner.

## 15. Process Tests for Exit Codes

ShellTestClient tests commands inside a simulated shell session. To verify operating system exit codes, run the executable in a separate process.

Not-found error test example:

~~~java
@Test
void missingProjectReturnsExitCodeThree() throws Exception {
    Path stdout = tempDir.resolve("stdout.txt");
    Path stderr = tempDir.resolve("stderr.txt");

    Process process = new ProcessBuilder(
            javaExecutable,
            "-jar",
            cliJar.toString(),
            "project", "show",
            "--code", "OPS-9999")
            .redirectOutput(stdout.toFile())
            .redirectError(stderr.toFile())
            .start();

    boolean finished = process.waitFor(15, TimeUnit.SECONDS);
    if (!finished) {
        process.destroyForcibly();
        process.waitFor(5, TimeUnit.SECONDS);
        fail("CLI process did not finish within timeout");
    }

    assertThat(process.exitValue()).isEqualTo(3);
    String output = Files.readString(stdout) + Files.readString(stderr);
    assertThat(output)
            .contains("Project not found: OPS-9999");
}
~~~

Tests must supply `javaExecutable`, `cliJar`, `tempDir`, and matching imports. Redirect to files to avoid pipe deadlocks if the process writes large output before the test reads it.

Add tests for success with exit code `0`, duplicate error with `4`, store error with `5`, and parser errors per framework mappings. Do not check messages alone: callers of the executable decide next steps based on exit codes.

## 16. Verifying Machine-Readable Output

Run:

~~~bash
java -jar build/libs/project-cli-0.1.0.jar project list --format JSON
~~~

Output must be valid JSON. Verify with a JSON tool:

~~~bash
java -jar build/libs/project-cli-0.1.0.jar project list --format JSON > projects.json
jq . projects.json
~~~

If stdout contains a banner or logs, the parser will fail. Disable the banner as configured above and configure logging appropriately. If diagnostic logs are needed, route logs to a file or separate stream according to verified configuration.

An output contract should document:

- JSON schema and field names.
- Enum representation.
- Nulls and missing fields.
- Encoding.
- Trailing newline.
- Diagnostics on stderr.
- Presence or absence of ANSI colors.

Do not snapshot raw full-screen output for JSON when you can parse JSON and assert structure directly.

## 17. Writing Operational Scripts

Example `scripts/bootstrap.shell`:

~~~text
// Initial data for a new environment
project create --code OPS-1001 --name "Inventory API" --owner platform --priority 3
project create --code OPS-1002 --name "Billing Worker" --owner finance --priority 4
project list --limit 100 --format TABLE
~~~

Run:

~~~bash
java -jar build/libs/project-cli-0.1.0.jar @scripts/bootstrap.shell
~~~

Scripts may be re-run and encounter duplicate errors. If a script should be idempotent, explicitly design how duplicates are handled: skip existing items, add an upsert command, or check before creating. Never silently treat every duplicate as success when callers need to detect misconfiguration.

When running in CI:

- Use a known working directory.
- Use absolute paths for scripts and the store when needed.
- Log commands and exit codes.
- Never pass secrets on the command line where process lists can expose arguments.
- Set job timeouts.
- Save artifacts or backups when commands mutate critical data.

## 18. Packaging the Executable JAR

Build and test:

~~~bash
./gradlew clean test bootJar
~~~

The artifact typically lands at:

~~~text
build/libs/project-cli-0.1.0.jar
~~~

Run from the terminal:

~~~bash
java -jar build/libs/project-cli-0.1.0.jar help
java -jar build/libs/project-cli-0.1.0.jar project list
~~~

Test the executable JAR in a clean environment with Java 17, without an IDE, without Gradle's classpath, and without unexpected development config files.

If distributing a ZIP archive, a layout could be:

~~~text
project-cli-0.1.0/
├── project-cli.jar
├── README.md
├── config/
│   └── application-example.yml
├── scripts/
│   ├── bootstrap.shell
│   ├── project-list.sh
│   └── project-list.ps1
└── LICENSE
~~~

Do not bundle personal data files or development JSON stores into release artifacts.

### 18.1. Wrapper Script for Linux/macOS

Example `project-cli.sh`:

~~~bash
#!/usr/bin/env sh
set -eu

APP_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec java -jar "$APP_DIR/project-cli.jar" "$@"
~~~

The wrapper locates the JAR directory and forwards arguments intact. After packaging, grant execute permission on the shell script.

### 18.2. Wrapper Script for Windows PowerShell

~~~powershell
$AppDir = Split-Path -Parent $MyInvocation.MyCommand.Path
& java -jar (Join-Path $AppDir "project-cli.jar") @args
exit $LASTEXITCODE
~~~

The wrapper must preserve the Java process's exit code. If a PowerShell script always exits `0`, CI can mark a failed command as successful.

## 19. Writing a User-Facing README

The README should enable a user unfamiliar with the source code to install and run the tool.

Suggested structure:

~~~markdown
# Project CLI

Project CLI manages projects from the terminal.

## Requirements

- Java 17 or compatible with the build runtime.
- Read/write permissions for the data storage directory.

## Build

./gradlew clean test bootJar

## Start interactive shell

java -jar project-cli.jar

## Commands

project create --code OPS-1024 --name "Inventory API" --owner platform
project show --code OPS-1024
project list --format TABLE
project list --format JSON
project archive --code OPS-1024

## Data location

Default: ./data/projects.json

Override with project.store.path.

## Script mode

java -jar project-cli.jar @scripts/bootstrap.shell

## Exit codes

0 success
2 command parsing error
3 project not found
4 duplicate project code
5 project store error

## Troubleshooting

Check Java version, store path permissions, command help and exit code.
~~~

The README must match actual command keys, defaults, and exit codes. Whenever options or output schemas change, update the README alongside contract tests.

## 20. Writing Help and Usage Examples

Spring Shell provides built-in help. After launching the REPL:

~~~text
shell:> help
shell:> help project create
shell:> help project list
~~~

Every command needs a concise description and intuitive option names. The README supplies complete workflows; help explains syntax directly inside the application.

Verify:

- Does the command appear in help?
- Do options display accurate names and types?
- Are required vs. optional flags clear?
- Are defaults explained?
- Do examples work against the newly built artifact?
- Are aliases documented if any exist?

Do not treat help as the sole documentation. Automation authors often consult the README or runbooks without opening the REPL.

## 21. Workflow for Completing the Capstone

Work sequentially so each stage yields a reviewable deliverable:

| Stage | Deliverable | Gate to Advance |
|---|---|---|
| Specification | Command contract and acceptance criteria | Clear syntax, errors, and outputs |
| Design | Class diagram and repository contract | Commands hold no persistence logic |
| Project setup | Build file and application config | Dependencies and runtime aligned |
| Domain | ProjectCode, Project, status | Format and invariants tested |
| Persistence | JSON repository | Data survives process restarts |
| Service | Create/show/list/archive | Business rules covered by unit tests |
| Shell adapter | Commands, converter, validation | Commands run through the parser |
| Error policy | Exception resolver and exit codes | Process returns right exit codes |
| Execution | REPL, non-interactive, script | All three modes verified |
| Tests | Unit, shell, repository, process | Critical regressions guarded |
| Packaging | Executable JAR and wrappers | Runs in a clean environment |
| Documentation | README, scripts, help | Users can run independently |

Do not start packaging while the repository only works with in-memory test data. Verify that data persists across process termination and restart.

## 22. Common Integration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Converter does not run | Converter is not a bean or target type mismatches | Test ConversionService and shell command |
| Validation does not run | Missing provider or constraint on wrong type | Check validation starter and Jakarta imports |
| Data vanishes after each invocation | Repository is in-memory only | Test process restart and file store |
| Store file cannot be created | Parent directory lacks write permissions | Inspect path and filesystem permissions |
| JSON fails to parse | Banner/logs injected into stdout | Redirect stdout/stderr and inspect output |
| Exit code is always 0 | Exception resolver not returning proper CommandHandlingResult | ProcessBuilder test |
| Script does not run | Script runner disabled or argument lacks `@` prefix | Check runner settings and file path |
| Script uses wrong store | Different environment variable or working directory | Print resolved path in a diagnostic profile |
| Process does not exit | Background thread or wrong runner mode | Inspect context lifecycle and process timeout |
| Shell test reads screen too early | Output arrives asynchronously | Use Awaitility |
| Repository test writes to real home dir | Missing `@TempDir` | Use temporary path per test |
| Two processes overwrite data | File adapter lacks inter-process locking | Restrict to one writer or migrate to a database |

## 23. Final Verification in a Clean Environment

After building, create a fresh working directory and run these scenarios:

1. Run help and confirm all four commands appear.
2. Create project OPS-1024.
3. Run a new process to show OPS-1024.
4. Run list with both TABLE and JSON.
5. Verify JSON output using a JSON parser.
6. Attempt to create OPS-1024 again and check exit code `4`.
7. Show a nonexistent code and check exit code `3`.
8. Try a malformed code and check the conversion error.
9. Try a blank name and priority `0`.
10. Archive the project and run archive a second time.
11. Run the bootstrap script.
12. Point project.store.path to a temporary directory and verify data writes there.
13. Run the Linux/macOS or PowerShell wrapper and verify exit codes propagate.
14. Re-run the full unit, shell, and process test suites.

Record the test environment: Java version, OS, artifact version, store path, commands, and exit codes. This makes release issues reproducible.

## 24. Definition of Done Checklist

- [ ] Command specification and acceptance criteria are documented.
- [ ] All four commands create/show/list/archive are registered.
- [ ] ProjectCode normalizes inputs and converter works.
- [ ] Validation checks name, owner, priority, and limit.
- [ ] Service enforces duplicates, not-found, and archive idempotency.
- [ ] JSON repository persists data reliably.
- [ ] File writes go through a temporary file and move/replace.
- [ ] Both TABLE and JSON outputs are usable.
- [ ] Exception resolver returns accurate messages and exit codes.
- [ ] REPL runs in a terminal.
- [ ] Non-interactive commands run from fresh processes.
- [ ] Script runner executes script files.
- [ ] Unit tests cover domain, converter, and service.
- [ ] Repository tests use temporary directories.
- [ ] Shell tests verify parser, validation, and output.
- [ ] Process tests verify exit codes and timeouts.
- [ ] Executable JAR is built with bootJar.
- [ ] Wrappers preserve arguments and exit codes.
- [ ] README and sample scripts match the artifact.
- [ ] Verified in a clean environment.
- [ ] Single-writer limitation of the file store is documented.

## 25. Extending Beyond the Capstone

Once the initial version is complete, extend as needed:

- Replace the JSON repository with Spring Data JDBC or JPA.
- Add filtering by owner, status, and priority.
- Add pagination and sorting.
- Add CSV export and import.
- Add shell completion for project codes and statuses.
- Add availability checks to block commands when no store is configured.
- Add audit logging for create/archive operations.
- Add backup and restore commands.
- Add native image builds if startup time or footprint requires it.
- Add process-level compatibility tests to CI.

Every new feature must update the command contract, help, README, and tests. Avoid adding options just because you can; add them only when backed by a clear use case and rule.

## 26. Conclusion

The Project CLI capstone completes a full Spring Shell development cycle from specification to a distributable tool. The specification defines command keys, options, defaults, outputs, and errors. The domain and service enforce business rules. Converters and validation sanitize inputs at the shell boundary. The repository persists data across runs. Runners support the REPL, single non-interactive commands, and scripts.

Unit tests guard fine-grained logic; shell tests verify parsing, registration, and rendered screens; process tests verify exit codes, streams, and executable lifecycle. Finally, the executable JAR, wrappers, and README turn the project into a tool others can install and operate.

Treat the README, help, command syntax, output schemas, and exit codes as part of the product. Whenever any of those contracts change, update tests and documentation in the same change.

## References

- [Spring Shell 3.1.6 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: ScriptShellRunner](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/jline/ScriptShellRunner.html)
- [Spring Shell 3.1 API: CommandHandlingResult](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandHandlingResult.html)
- [Spring Shell 3.1 API: CommandExceptionResolver](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandExceptionResolver.html)
- [Spring Shell 3.1 API: ShellTestClient](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Boot 3.1 Reference Documentation](https://docs.spring.io/spring-boot/docs/3.1.x/reference/html/)
- [Spring Framework: Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)
- [Spring Framework: Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
