# Building a Resource Management Command Group Sharing a Service

In this practice exercise, we build a small CLI to manage shared resources within a team. Operators can create resources, list them by status, view details, assign, release, retire, and delete resources. The commands are split across multiple Spring Shell classes while sharing a single business service.

The key goal of this exercise is not each individual command. We need to ensure that all commands read from and update the same data source, enforce the same business rules, and do not maintain duplicate copies of state inside individual command classes.

The application uses Spring Boot 4 and Spring Shell 4.0.4 with the annotation-based command registration model. Data is stored in memory to focus on how commands and services are organized; when the application restarts, sample data is lost. The final section shows how to replace the service's storage with a repository or database for real-world deployment.

## 1. Expected Outcome

The command group uses the prefix **resource**:

| Command | Purpose | Data Change |
|---|---|---|
| **resource add** | Create a new resource | Adds a resource with status AVAILABLE |
| **resource list** | List resources, optionally filtered by status | None |
| **resource show** | View details by ID | None |
| **resource assign** | Assign a resource | Transitions to IN_USE |
| **resource release** | Release a resource | Transitions back to AVAILABLE |
| **resource retire** | Retire a resource | Transitions to RETIRED |
| **resource delete** | Delete a resource | Removes from the catalog if not currently in use |

A resource has an auto-generated ID, name, category, status, and creation timestamp. The service enforces these rules:

- Name and category must not be blank.
- Resource name is at most 80 characters; category is at most 40 characters.
- Each resource has a unique ID.
- A resource that is IN_USE cannot be deleted.
- A resource that is IN_USE must be released before it can be retired.
- A resource that is already RETIRED cannot be assigned or released again.

Once completed, commands across three separate classes still operate on the same Spring-managed singleton ResourceCatalogService.

## 2. Organizing the Source Code

You can place the classes inside the application's base package:

~~~text
src/main/java/com/example/resourcecli/
├── ResourceCliApplication.java
├── domain/
│   ├── ResourceItem.java
│   └── ResourceStatus.java
├── service/
│   └── ResourceCatalogService.java
└── shell/
    ├── ResourceWriteCommands.java
    ├── ResourceQueryCommands.java
    ├── ResourceLifecycleCommands.java
    └── ResourceOutput.java
~~~

Commands only accept input, call the service, and format output. Data validation rules and state transitions reside in the service. The domain model describes a resource and its valid statuses.

Do not keep a separate Map inside each command class. If each command class stores its own data, the add command might write to one list while list reads from another. Injecting the same service via constructor ensures Spring provides the exact same bean to every command.

## 3. Creating the Domain Model

First, declare the statuses:

~~~java
package com.example.resourcecli.domain;

public enum ResourceStatus {
    AVAILABLE,
    IN_USE,
    RETIRED
}
~~~

A resource is represented as an immutable record:

~~~java
package com.example.resourcecli.domain;

import java.time.Instant;

public record ResourceItem(
        String id,
        String name,
        String category,
        ResourceStatus status,
        Instant createdAt) {

    public ResourceItem withStatus(ResourceStatus nextStatus) {
        return new ResourceItem(
                id,
                name,
                category,
                nextStatus,
                createdAt
        );
    }
}
~~~

Using a record prevents data from being mutated directly after creation. When changing status, the withStatus method creates a new record while preserving the ID, name, category, and creation timestamp.

Do not put terminal reading, table printing, or command-line parsing logic into the domain model. The domain only describes the data and transformations belonging to a resource.

## 4. Building the Shared ResourceCatalogService

The service is the sole owner of the resource catalog. In this example, ConcurrentHashMap stores data by ID; AtomicLong generates sequential IDs. State-changing operations use compute to check and update an entry atomically.

~~~java
package com.example.resourcecli.service;

import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Service;

import com.example.resourcecli.domain.ResourceItem;
import com.example.resourcecli.domain.ResourceStatus;

@Service
public class ResourceCatalogService {

    private final ConcurrentMap<String, ResourceItem> resources =
            new ConcurrentHashMap<>();
    private final AtomicLong sequence = new AtomicLong();

    public ResourceItem add(String name, String category) {
        String normalizedName = requireText(name, "Name", 80);
        String normalizedCategory = requireText(category, "Category", 40);
        String id = String.format(
                Locale.ROOT,
                "R-%04d",
                sequence.incrementAndGet()
        );

        ResourceItem item = new ResourceItem(
                id,
                normalizedName,
                normalizedCategory,
                ResourceStatus.AVAILABLE,
                Instant.now()
        );

        resources.put(id, item);
        return item;
    }

    public List<ResourceItem> list(ResourceStatus status) {
        return resources.values().stream()
                .filter(item -> status == null || item.status() == status)
                .sorted(Comparator.comparing(ResourceItem::id))
                .toList();
    }

    public Optional<ResourceItem> findById(String id) {
        String key = requireText(id, "Resource ID", 20);
        return Optional.ofNullable(resources.get(key));
    }

    public Optional<ResourceItem> changeStatus(
            String id,
            ResourceStatus nextStatus) {

        String key = requireText(id, "Resource ID", 20);
        if (nextStatus == null) {
            throw new IllegalArgumentException("New status must not be null.");
        }

        AtomicReference<ResourceItem> changed = new AtomicReference<>();
        resources.compute(key, (ignored, current) -> {
            if (current == null) {
                return null;
            }
            if (current.status() == ResourceStatus.RETIRED) {
                throw new IllegalStateException(
                        "Retired resource cannot change status."
                );
            }
            if (current.status() == ResourceStatus.IN_USE
                    && nextStatus == ResourceStatus.RETIRED) {
                throw new IllegalStateException(
                        "Please release the resource before retiring it."
                );
            }

            ResourceItem updated = current.withStatus(nextStatus);
            changed.set(updated);
            return updated;
        });

        return Optional.ofNullable(changed.get());
    }

    public boolean delete(String id) {
        String key = requireText(id, "Resource ID", 20);
        AtomicBoolean removed = new AtomicBoolean();

        resources.compute(key, (ignored, current) -> {
            if (current == null) {
                return null;
            }
            if (current.status() == ResourceStatus.IN_USE) {
                throw new IllegalStateException(
                        "Cannot delete a resource that is currently in use."
                );
            }

            removed.set(true);
            return null;
        });

        return removed.get();
    }

    private String requireText(String value, String label, int maxLength) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(label + " must not be blank.");
        }

        String normalized = value.trim();
        if (normalized.length() > maxLength) {
            throw new IllegalArgumentException(
                    label + " must not exceed " + maxLength + " characters."
            );
        }
        return normalized;
    }
}
~~~

The service methods have clear contracts:

| Method | Result |
|---|---|
| **add(name, category)** | Creates and returns a new ResourceItem |
| **list(status)** | Returns a sorted list; null status means return all |
| **findById(id)** | Returns Optional to distinguish found from not found |
| **changeStatus(id, nextStatus)** | Returns empty Optional if ID does not exist; rejects status transitions that violate rules |
| **delete(id)** | Returns false if ID does not exist; rejects deleting an IN_USE resource |

The service trims leading and trailing whitespace, validates lengths, and has no dependency on Spring Shell. As a result, the same rules can be reused from commands, REST APIs, schedulers, or tests.

ConcurrentHashMap and compute operations ensure that checks and updates for a given ID remain consistent under concurrent calls. This is still an in-memory store within a single process and does not provide persistence or synchronization across multiple instances.

## 5. Creating a Shared Output Formatter Class

Commands should not format the same resource differently across classes. Create a small helper for commands to share:

~~~java
package com.example.resourcecli.shell;

import com.example.resourcecli.domain.ResourceItem;

public final class ResourceOutput {

    private ResourceOutput() {
    }

    public static String line(ResourceItem item) {
        return "%s | %s | %s | %s".formatted(
                item.id(),
                item.name(),
                item.category(),
                item.status()
        );
    }
}
~~~

This helper only formats data for the terminal. It does not access the catalog or modify state.

## 6. Creating Commands to Add and Assign Resources

The write command group uses the prefix **resource**. Spring Shell 4 provides **@CommandGroup** to set the prefix and group name for command methods in a class. This annotation also registers the class as a Spring component.

~~~java
package com.example.resourcecli.shell;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;

import com.example.resourcecli.domain.ResourceItem;
import com.example.resourcecli.domain.ResourceStatus;
import com.example.resourcecli.service.ResourceCatalogService;

@CommandGroup(
        prefix = "resource",
        name = "Resource Management"
)
public class ResourceWriteCommands {

    private final ResourceCatalogService catalog;

    public ResourceWriteCommands(ResourceCatalogService catalog) {
        this.catalog = catalog;
    }

    @Command(name = "add", description = "Create a new resource.")
    public String add(
            @Option(longName = "name", required = true) String name,
            @Option(longName = "category", required = true) String category) {

        ResourceItem item = catalog.add(name, category);
        return "Created resource: " + ResourceOutput.line(item);
    }

    @Command(name = "assign", description = "Assign a resource.")
    public String assign(
            @Option(longName = "id", required = true) String id) {

        return catalog.changeStatus(id, ResourceStatus.IN_USE)
                .map(item -> "Assigned resource " + item.id())
                .orElse("Resource " + id + " not found.");
    }
}
~~~

Key points to note:

- The class does not instantiate ResourceCatalogService with new. The constructor receives the Spring-managed bean.
- The add method only validates input at the syntax level via required; length rules and normalization live in the service.
- The assign method does not access the Map directly. It calls changeStatus and handles the Optional.
- The full command name is built from the resource prefix and the method-level name add or assign.

## 7. Creating Query Commands Using the Same Service

The query class also receives the same ResourceCatalogService via constructor:

~~~java
package com.example.resourcecli.shell;

import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;

import com.example.resourcecli.domain.ResourceItem;
import com.example.resourcecli.domain.ResourceStatus;
import com.example.resourcecli.service.ResourceCatalogService;

@CommandGroup(
        prefix = "resource",
        name = "Resource Management"
)
public class ResourceQueryCommands {

    private final ResourceCatalogService catalog;

    public ResourceQueryCommands(ResourceCatalogService catalog) {
        this.catalog = catalog;
    }

    @Command(name = "list", description = "List resources.")
    public String list(
            @Option(longName = "status") ResourceStatus status) {

        List<ResourceItem> items = catalog.list(status);
        if (items.isEmpty()) {
            return "No matching resources.";
        }

        return Stream.concat(
                Stream.of("ID | NAME | CATEGORY | STATUS"),
                items.stream().map(ResourceOutput::line)
        ).collect(Collectors.joining(System.lineSeparator()));
    }

    @Command(name = "show", description = "Show resource details.")
    public String show(
            @Option(longName = "id", required = true) String id) {

        return catalog.findById(id)
                .map(ResourceOutput::line)
                .orElse("Resource " + id + " not found.");
    }
}
~~~

The status option is optional. When the user omits it, Spring binds null and the service returns all resources. When a valid enum value is passed, the service filters by that status.

Example invocations:

~~~text
resource list
resource list --status=AVAILABLE
resource list --status IN_USE
resource show --id=R-0001
~~~

If the status value cannot be converted to ResourceStatus, the parser/conversion layer reports an error before the command invokes the service. There is no need to split command-line strings manually inside the method.

## 8. Creating Release, Retire, and Delete Commands

The lifecycle group is responsible for ending a resource's lifecycle:

~~~java
package com.example.resourcecli.shell;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;

import com.example.resourcecli.domain.ResourceStatus;
import com.example.resourcecli.service.ResourceCatalogService;

@CommandGroup(
        prefix = "resource",
        name = "Resource Management"
)
public class ResourceLifecycleCommands {

    private final ResourceCatalogService catalog;

    public ResourceLifecycleCommands(ResourceCatalogService catalog) {
        this.catalog = catalog;
    }

    @Command(name = "release", description = "Release an assigned resource.")
    public String release(
            @Option(longName = "id", required = true) String id) {

        return catalog.changeStatus(id, ResourceStatus.AVAILABLE)
                .map(item -> "Released resource " + item.id())
                .orElse("Resource " + id + " not found.");
    }

    @Command(name = "retire", description = "Retire a resource.")
    public String retire(
            @Option(longName = "id", required = true) String id) {

        return catalog.changeStatus(id, ResourceStatus.RETIRED)
                .map(item -> "Retired resource " + item.id())
                .orElse("Resource " + id + " not found.");
    }

    @Command(name = "delete", description = "Delete a resource from the catalog.")
    public String delete(
            @Option(longName = "id", required = true) String id) {

        return catalog.delete(id)
                ? "Deleted resource " + id + "."
                : "Resource " + id + " not found.";
    }
}
~~~

All three command classes inject the same service type. In a Spring application context, a @Service bean is a singleton by default. Therefore, all commands operate on the same catalog.

The service enforces the final rules. If another command in the future also calls changeStatus or delete, the rules still apply. Do not place checks only inside retire or delete methods because other callers could bypass them.

## 9. Starting the Application and Registering Commands

With Spring Boot, command annotations are automatically scanned when the application uses the appropriate Spring Shell Boot configuration. Classes containing commands must reside within the application class's component scan scope.

~~~java
package com.example.resourcecli;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ResourceCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(ResourceCliApplication.class, args);
    }
}
~~~

Place the application class in the parent package of domain, service, and shell. Component scan can then locate ResourceCatalogService and classes annotated with @CommandGroup.

In a Spring Boot application, you do not need to add @EnableCommand just to register annotated commands. If using Spring Framework without Spring Boot auto-configuration, configure command registration according to that application setup.

## 10. Running the Full Business Flow

Start the application in interactive mode and run the commands in sequence:

~~~text
help
resource add --name="Meeting Room Laptop" --category=IT
resource add --name="Floor 2 Projector" --category=AV
resource list
resource show --id=R-0001
resource assign --id=R-0001
resource list --status=IN_USE
resource release --id=R-0001
resource retire --id=R-0002
resource list
resource delete --id=R-0001
resource show --id=R-0001
~~~

Expected outcome:

1. Two resources are created with IDs R-0001 and R-0002.
2. resource list displays both resources in AVAILABLE status.
3. resource show locates resource R-0001.
4. resource assign transitions R-0001 to IN_USE.
5. resource list --status=IN_USE displays only R-0001.
6. resource release transitions R-0001 back to AVAILABLE.
7. resource retire transitions R-0002 to RETIRED.
8. resource delete removes R-0001.
9. resource show --id=R-0001 reports not found.

This flow proves that data is shared across command classes. If a new service were created in each command, list or show would not see data created by add.

## 11. Verifying Business Rules

Try invalid operations:

~~~text
resource add --name=" " --category=IT
resource add --name="Resource name exceeding limit..." --category=IT
resource delete --id=R-0001
resource retire --id=R-0001
resource assign --id=R-9999
~~~

What to verify:

- Empty or whitespace-only names are rejected by the service.
- Names exceeding 80 characters are rejected.
- An IN_USE resource cannot be deleted.
- An IN_USE resource cannot be retired before being released.
- A non-existent ID does not cause an unexpected application crash.

After releasing a resource, it can be retired or deleted depending on policy. A RETIRED resource cannot be assigned again.

## 12. Testing the Service Independently

The service has no dependency on the parser or terminal, so it can be unit-tested with JUnit:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.example.resourcecli.domain.ResourceStatus;
import com.example.resourcecli.service.ResourceCatalogService;

class ResourceCatalogServiceTests {

    private ResourceCatalogService catalog;

    @BeforeEach
    void setUp() {
        catalog = new ResourceCatalogService();
    }

    @Test
    void createsAndFindsResource() {
        var created = catalog.add("Laptop", "IT");

        assertThat(catalog.findById(created.id()))
                .contains(created);
        assertThat(created.status()).isEqualTo(ResourceStatus.AVAILABLE);
    }

    @Test
    void doesNotDeleteResourceInUse() {
        var created = catalog.add("Projector", "AV");
        catalog.changeStatus(created.id(), ResourceStatus.IN_USE);

        assertThatThrownBy(() -> catalog.delete(created.id()))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("in use");
    }

    @Test
    void filtersByStatus() {
        catalog.add("Laptop", "IT");
        var projector = catalog.add("Projector", "AV");
        catalog.changeStatus(projector.id(), ResourceStatus.IN_USE);

        assertThat(catalog.list(ResourceStatus.IN_USE))
                .extracting(item -> item.id())
                .containsExactly(projector.id());
    }
}
~~~

Each test creates a fresh service instance so it does not depend on the execution order of other tests. The tests focus on validation, initial status, list filtering, and the rule preventing deletion of an in-use resource.

## 13. Testing Across Multiple Commands with ShellTestClient

Service tests alone do not prove that command annotations are scanned properly or that all commands inject the same service. Use **@ShellTest** and **ShellTestClient** to send multiple commands within the same test context:

~~~java
package com.example.resourcecli;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = ResourceCliApplication.class)
class ResourceCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void commandsShareTheSameResourceCatalog() throws Exception {
        var created = client.sendCommand(
                "resource add --name=\"Meeting Room Laptop\" --category=IT"
        );
        ShellAssertions.assertThat(created)
                .containsText("R-0001");

        var listed = client.sendCommand("resource list");
        ShellAssertions.assertThat(listed)
                .containsText("Meeting Room Laptop");

        var assigned = client.sendCommand(
                "resource assign --id=R-0001"
        );
        ShellAssertions.assertThat(assigned)
                .containsText("Assigned");

        var filtered = client.sendCommand(
                "resource list --status=IN_USE"
        );
        ShellAssertions.assertThat(filtered)
                .containsText("R-0001")
                .containsText("IN_USE");

        var released = client.sendCommand(
                "resource release --id=R-0001"
        );
        ShellAssertions.assertThat(released)
                .containsText("Released");
    }
}
~~~

The test sends the add command through one command class, list through another command class, assign through the write class, and release through the lifecycle class. The fact that later commands observe changes made by earlier commands proves that all classes use the same ResourceCatalogService in the context.

When using Spring Shell test support, add the test module matching the Spring Shell 4 version in use to the test runtime. @ShellTest sets up the test environment for the shell; @ContextConfiguration provides the application class and component scan.

## 14. What Belongs in the Service vs. Commands

A command is an adapter between CLI syntax and business logic. It should remain concise, readable, and free of duplicated data rules.

| Responsibility | Appropriate Place |
|---|---|
| Command name, aliases, description, and options | Command annotations |
| Translating CLI input into business calls | Command method |
| Validating name, category, and length | ResourceCatalogService |
| Generating resource IDs | ResourceCatalogService |
| Status transition and deletion rules | ResourceCatalogService |
| Searching, filtering, and sorting data | ResourceCatalogService |
| Formatting a single display line | ResourceOutput |
| Persistent storage | Repository/database in the persistence layer |

If you later add a REST controller, scheduler, or web UI, those adapters will also call ResourceCatalogService. Do not copy validation or status rules into each adapter.

## 15. Replacing the In-Memory Store with a Repository

The current example loses data when the process exits. When persistence is required, keep the commands and service contract intact while replacing the storage structure with a repository:

~~~java
public interface ResourceRepository {

    ResourceItem save(ResourceItem item);

    List<ResourceItem> findAll();

    Optional<ResourceItem> findById(String id);

    void deleteById(String id);
}
~~~

The service will inject ResourceRepository instead of owning a ConcurrentHashMap directly. Validation rules, status transitions, and checks preventing deletion of in-use resources remain in the service. The repository handles storing and reading data.

With a real database, status-changing and deletion operations need transactions to ensure checks and updates do not suffer race conditions across concurrent requests. You can add a unique constraint on the ID, optimistic locking, or appropriate locking depending on concurrency levels.

Do not let commands call JdbcTemplate or a JPA repository directly. Doing so scatters business rules and makes consistency hard to guarantee across commands.

## 16. Extending the Command Group

Once the basic flow works, you can add:

- **resource search:** search by name or category.
- **resource history:** view assignment and release history.
- **resource import:** import a list from CSV.
- **resource export:** export the catalog to CSV or JSON.
- **resource stats:** summarize counts by status and category.
- **resource assign --to:** record the assignee of the resource.

When adding commands, continue injecting the same ResourceCatalogService or dedicated services extracted from business logic. If a new command needs a shared rule, add a method to the service rather than duplicating code.

If the command group grows large, split classes by use case: write, query, lifecycle, import/export. Use the same **@CommandGroup(prefix = "resource", name = "Resource Management")** so commands appear under the same prefix and help group.

## 17. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Command does not appear in help | Class is outside component scan or annotation is wrong | Check package and @CommandGroup |
| resource prefix is not added | Command method declared incorrectly or group prefix missing | Check @CommandGroup(prefix = "resource") |
| add creates data but list does not see it | Each command creates its own service or Map | Inject the same singleton ResourceCatalogService |
| Spring reports multiple service beans | Multiple @Service or @Bean of the same type declared | Keep one catalog bean or use explicit qualifiers |
| Values with spaces are truncated | Option value is not quoted | Use --name="Meeting Room Laptop" |
| status fails to convert | Value does not match enum | Use AVAILABLE, IN_USE, or RETIRED |
| Newly created ID cannot be found | Typo in ID or process restarted | Verify ID; remember example storage is in memory only |
| In-use resource can be deleted | Check placed in another command instead of the service | Put invariant inside service delete method |
| Tests depend on execution order | State shared across tests | Create a fresh context/service or reset fixtures |
| Output differs across commands | Each command formats independently | Use shared ResourceOutput |
| Data lost on application exit | Using in-memory ConcurrentHashMap | Replace with a repository/database |

## 18. Completion Checklist

- [ ] Domain model includes ResourceItem and ResourceStatus.
- [ ] A single Spring-managed ResourceCatalogService exists.
- [ ] Service validates name and category, generates IDs, and manages status.
- [ ] Commands add, list, show, assign, release, retire, and delete exist.
- [ ] Commands are grouped under the resource prefix.
- [ ] Multiple command classes inject the same ResourceCatalogService.
- [ ] No separate Map or catalog exists inside command classes.
- [ ] The rule forbidding deletion of IN_USE resources resides in the service.
- [ ] Output is formatted consistently.
- [ ] Tested the full flow: create, view, assign, release, retire, and delete.
- [ ] Tested the service independently.
- [ ] Tested across commands using ShellTestClient.
- [ ] Understood that example data exists only for the lifetime of the process.
- [ ] Planned how to replace the in-memory store with a repository if persistence is needed.

## References

- [Spring Shell 4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — annotation-based registration, Spring-managed command beans, and CommandRegistry.
- [Spring Shell 4 — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html) — grouping commands with the group attribute.
- [Spring Shell 4 API — CommandGroup](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/api/org/springframework/shell/core/command/annotation/CommandGroup.html) — command prefix and group name.
- [Spring Shell 4 API — Command](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/api/org/springframework/shell/core/command/annotation/Command.html) — declaring commands, aliases, group, and description.
- [Spring Shell 4 API — Option](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/api/org/springframework/shell/core/command/annotation/Option.html) — shortName, longName, required, and defaultValue.
- [Spring Shell 4 — Testing](https://docs.spring.io/spring-shell/reference/testing.html) — ShellTest, ShellTestClient, and testing multiple commands in the same test context.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — changes to command annotations, command groups, and command registration from v3 to v4.
- [Spring Framework — Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html) — default singleton scope and lifecycle of shared injected beans in an application context.
