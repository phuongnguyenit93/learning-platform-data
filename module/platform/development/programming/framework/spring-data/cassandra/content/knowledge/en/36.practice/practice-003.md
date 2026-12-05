# Building CRUD with Repository and CassandraTemplate

In this practice, you will build a **Task** management API using **Spring Data Cassandra** and **Apache Cassandra**. The same table will be accessed in two ways: **`CassandraRepository`** for common CRUD operations and **`CassandraTemplate`** when finer-grained control over data access is required. By the end, you will have endpoints to create, read, update, and delete tasks, be able to inspect real data via CQL, and write repeatable integration tests without leftover records.

This exercise belongs to the **Practice** chapter of the `SPRING_DATA_CASSANDRA` module. Because Cassandra is a distributed database, you also need to practice query-driven table design, choosing a **partition key**, understanding **upsert** semantics, controlling **consistency**, and recognizing why pagination must use **paging state** instead of relational database `OFFSET` thinking.

## 1. Problem Requirements and Completion Criteria

The application manages tasks within a project. Each task has:

| Attribute | Data Type | Meaning |
| --- | --- | --- |
| `projectId` | `UUID` | Project containing the task; used as the partition key |
| `taskId` | `UUID` | Task identifier within the project |
| `title` | `String` | Task name |
| `status` | `String` | One of `TODO`, `DOING`, `DONE` |
| `createdAt` | `Instant` | Creation timestamp |
| `updatedAt` | `Instant` | Update timestamp |

The API must handle these requirements:

- Create a task in a project.
- Read task details by `projectId` and `taskId`.
- Change a task's status.
- Delete a task without affecting other tasks.
- Query a small set of tasks in a project to observe how Cassandra uses the partition key.

**Completion criteria:** operations run against real Cassandra; the same primary key reads the same record via Repository or Template; updates modify data; deletes make the record unretrievable; tests can be re-run without calling `TRUNCATE` on the whole table.

## 2. Architecture Overview

```mermaid
flowchart LR
    A[HTTP client] --> B[TaskController]
    B --> C[RepositoryTaskService]
    B -. Can swap with .-> D[TemplateTaskService]
    C --> E[CassandraRepository]
    D --> F[CassandraTemplate]
    E --> G[(Cassandra: tasks_by_project)]
    F --> G
```

The two services illustrate **two ways to implement the same business logic**. The controller in the example uses `RepositoryTaskService`; once verified, you can swap the service in the controller with the Template version or exercise it directly via integration tests. Do not create two separate tables just to compare the two APIs.

### Tools

- JDK 17 or later, Maven, and a Spring Boot project matching your Spring Data Cassandra version.
- Local Cassandra or a cluster **dedicated to development/testing**; Docker or Testcontainers may be used.
- `cqlsh` or an equivalent CQL execution tool.
- An HTTP client such as `curl`/Postman.

Basic Maven dependencies (versions managed by your project's Spring Boot BOM):

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-cassandra</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is the `dependencies` block to insert into a `pom.xml` **that already uses the Spring Boot parent/BOM**, not a complete Maven file. The Java examples in later steps assume classes live in the same package `com.example.cassandralab` or are imported properly when split across packages.

## 3. Designing the Table from How the Application Reads Data

The primary access path is **reading one task by `(projectId, taskId)`**. Additionally, a project screen may need to view a small list of tasks in the same project. A suitable table for this practice:

```sql
CREATE KEYSPACE IF NOT EXISTS spring_data_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

USE spring_data_lab;

CREATE TABLE IF NOT EXISTS tasks_by_project (
    project_id uuid,
    task_id uuid,
    title text,
    status text,
    created_at timestamp,
    updated_at timestamp,
    PRIMARY KEY ((project_id), task_id)
);
```

**Design explanation:**

- `project_id` is the **partition key**, used to locate the partition and distribute data across the cluster.
- `task_id` is the **clustering column**. The pair `(project_id, task_id)` uniquely identifies one row.
- Cassandra sorts rows within each partition by `task_id` (ascending by default), **not by `created_at`**. Hence you cannot treat the returned list as "newest tasks."
- There are no foreign keys or joins with a `projects` table. If you later need to list tasks by assignee or creation time, design an appropriate query/projection table instead of using `ALLOW FILTERING`.

`SimpleStrategy` with replication factor 1 here is **only for running single-node Cassandra in a practice lab**. For multi-datacenter environments, choose `NetworkTopologyStrategy` and a replication factor suited to the actual topology; do not copy lab settings into production.

**Design limits:** partitioning by `project_id` works while the task count per project remains bounded. If one project accumulates millions of tasks, the partition can grow too large; measure partition sizes and consider bucketing/sharding by access path. Choosing a partition key must begin with **real queries**, not merely Java object relationships.

## 4. Connecting Spring Boot to Cassandra

Example `application.yml` for local Cassandra:

```yaml
spring:
  cassandra:
    contact-points: localhost:9042
    local-datacenter: datacenter1
    keyspace-name: spring_data_lab
    schema-action: NONE
```

The datacenter name `datacenter1` is a common **example** in local Cassandra setups; replace it with your cluster's actual datacenter. `schema-action: NONE` reflects the choice to initialize tables via the CQL script in step 3. Mixing Spring auto-schema management with independent migrations can cause unexpected schema changes.

Check before running the API:

```sql
DESCRIBE KEYSPACE spring_data_lab;

SELECT project_id, task_id, title, status
FROM spring_data_lab.tasks_by_project
WHERE project_id = 11111111-1111-1111-1111-111111111111;
```

The query above only confirms the schema and access path; it may return zero rows. No fixed sample data is needed because the API in subsequent steps generates its own IDs per task.

If the application fails to connect, check in order: CQL host and port `9042`, firewall, local datacenter, keyspace existence, and credentials/TLS if authentication is enabled. Property names can vary across Spring Boot versions; this example uses the standard Spring Boot 3.x structure.

## 5. Mapping the Composite Primary Key to a Java Entity

Because the table has a **partition key + clustering key**, create `TaskKey` using `@PrimaryKeyClass` and `@PrimaryKeyColumn`. Do not use JPA `@Id` because this is a **Spring Data Cassandra** application, not Hibernate/JPA.

### `TaskKey.java`

```java
package com.example.cassandralab;

import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class TaskKey implements Serializable {

    @PrimaryKeyColumn(
        name = "project_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID projectId;

    @PrimaryKeyColumn(
        name = "task_id",
        ordinal = 1,
        type = PrimaryKeyType.CLUSTERED
    )
    private UUID taskId;

    public TaskKey() { }

    public TaskKey(UUID projectId, UUID taskId) {
        this.projectId = projectId;
        this.taskId = taskId;
    }

    public UUID getProjectId() {
        return projectId;
    }

    public void setProjectId(UUID projectId) {
        this.projectId = projectId;
    }

    public UUID getTaskId() {
        return taskId;
    }

    public void setTaskId(UUID taskId) {
        this.taskId = taskId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TaskKey that)) return false;
        return Objects.equals(projectId, that.projectId)
            && Objects.equals(taskId, that.taskId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(projectId, taskId);
    }
}
```

`equals`/`hashCode` enable Java value-based key comparison and ensure Repository operations recognize IDs consistently. The key must be complete before writing; Cassandra does not allow `null` values in primary key components.

### `ProjectTask.java`

```java
package com.example.cassandralab;

import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("tasks_by_project")
public class ProjectTask {

    @PrimaryKey
    private TaskKey key;

    @Column("title")
    private String title;

    @Column("status")
    private String status;

    @Column("created_at")
    private Instant createdAt;

    @Column("updated_at")
    private Instant updatedAt;

    public ProjectTask() { }

    public ProjectTask(
            TaskKey key, String title, String status,
            Instant createdAt, Instant updatedAt) {
        this.key = key;
        this.title = title;
        this.status = status;
        this.createdAt = createdAt;
        this.updatedAt = updatedAt;
    }

    public TaskKey getKey() {
        return key;
    }
    public void setKey(TaskKey key) {
        this.key = key;
    }
    public String getTitle() {
        return title;
    }
    public void setTitle(String title) {
        this.title = title;
    }
    public String getStatus() {
        return status;
    }
    public void setStatus(String status) {
        this.status = status;
    }
    public Instant getCreatedAt() {
        return createdAt;
    }
    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }
    public Instant getUpdatedAt() {
        return updatedAt;
    }
    public void setUpdatedAt(Instant updatedAt) {
        this.updatedAt = updatedAt;
    }
}
```

Mapping annotations specify CQL table and column names. `Instant` corresponds to Cassandra's `timestamp` type; timestamp values should be consistently UTC at the API layer. In this example, the entity is mutable to demonstrate updates easily; if using immutable entities/records, follow the object instantiation mechanism of your Spring Data version.

## 6. CRUD Approach 1: `CassandraRepository`

### `TaskRepository.java`

```java
package com.example.cassandralab;

import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TaskRepository
        extends CassandraRepository<ProjectTask, TaskKey> {

    // Serves a small list within one partition for the lab exercise.
    @Query("""
        SELECT project_id, task_id, title, status, created_at, updated_at
        FROM tasks_by_project
        WHERE project_id = ?0
        LIMIT 20
        """)
    List<ProjectTask> findFirst20ByProject(UUID projectId);
}
```

Extending `CassandraRepository<ProjectTask, TaskKey>` provides common operations like `save`, `findById`, `existsById`, and `deleteById`. In `@Query`, the query filters by `project_id`, the partition key, so `ALLOW FILTERING` is not needed. `LIMIT 20` is only suitable for a lab needing a few rows; a real list API needs proper Cassandra paging and ordering defined by clustering keys.

### `RepositoryTaskService.java`

```java
package com.example.cassandralab;

import java.time.Instant;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class RepositoryTaskService {
    private final TaskRepository repository;

    public RepositoryTaskService(TaskRepository repository) {
        this.repository = repository;
    }

    public ProjectTask create(UUID projectId, String title) {
        Instant now = Instant.now();
        TaskKey key = new TaskKey(projectId, UUID.randomUUID());
        ProjectTask task = new ProjectTask(
            key, title, "TODO", now, now);
        return repository.save(task);
    }

    public ProjectTask get(UUID projectId, UUID taskId) {
        TaskKey key = new TaskKey(projectId, taskId);
        return repository.findById(key).orElseThrow(() ->
            new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Task not found"));
    }

    public ProjectTask changeStatus(
            UUID projectId, UUID taskId, String nextStatus) {
        ProjectTask existing = get(projectId, taskId);
        existing.setStatus(nextStatus);
        existing.setUpdatedAt(Instant.now());
        return repository.save(existing);
    }

    public void delete(UUID projectId, UUID taskId) {
        repository.deleteById(new TaskKey(projectId, taskId));
    }
}
```

Here, `create` generates a new key and calls `save`, `get` uses the composite key, `changeStatus` reads and updates fields, and `delete` issues a delete by key. When a key already exists, `save` typically performs an **upsert**: the write command does not inherently guarantee that "create" succeeds only once or that "update" affects only an existing row.

**Concurrency limit:** the `get -> setStatus -> save` sequence is not an atomic read-modify-write transaction. If two clients update the same row concurrently, a lost update can occur. For state transitions requiring strict preconditions, consider CQL `UPDATE ... IF status = ?` with a lightweight transaction (LWT), or an appropriate versioning mechanism; do not assume row locking from `@Service` or Repository usage.

## 7. CRUD Approach 2: `CassandraTemplate`

`CassandraTemplate` lets the service work directly with mapped entities while making it convenient to build queries with `Query`/`Criteria` or invoke specialized CQL methods. The following basic operations target the **same table and same `TaskKey`** as the Repository.

### `TemplateTaskService.java`

```java
package com.example.cassandralab;

import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class TemplateTaskService {

    private final CassandraTemplate template;

    public TemplateTaskService(CassandraTemplate template) {
        this.template = template;
    }

    public ProjectTask create(UUID projectId, String title) {
        Instant now = Instant.now();
        ProjectTask task = new ProjectTask(
            new TaskKey(projectId, UUID.randomUUID()),
            title, "TODO", now, now);
        template.insert(task);
        return task;
    }

    public Optional<ProjectTask> find(UUID projectId, UUID taskId) {
        TaskKey key = new TaskKey(projectId, taskId);
        return Optional.ofNullable(
            template.selectOneById(key, ProjectTask.class));
    }

    public ProjectTask changeStatus(
            UUID projectId, UUID taskId, String nextStatus) {
        ProjectTask current = find(projectId, taskId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Task not found"));
        current.setStatus(nextStatus);
        current.setUpdatedAt(Instant.now());
        template.update(current);
        return current;
    }

    public void delete(UUID projectId, UUID taskId) {
        find(projectId, taskId).ifPresent(current -> {
            template.delete(current);
        });
    }
}
```

The `delete` snippet reads the entity first to clearly show the ID being used, incurring an extra read. In high-load applications, consider a key/`Query`-based delete API appropriate to your Spring Data version to avoid the unnecessary read; still restrict by the exact primary key.

Comparing the two approaches:

| Task | Repository | CassandraTemplate |
| --- | --- | --- |
| Create | `repository.save(task)` | `template.insert(task)` |
| Read by key | `repository.findById(key)` | `template.selectOneById(key, ProjectTask.class)` |
| Update | `repository.save(task)` | `template.update(task)` |
| Delete | `repository.deleteById(key)` | `template.delete(task)` |
| Custom queries | Derived methods / `@Query` on interface | `Query`, `Criteria`, template/CQL methods |

**Important note:** neither `insert`/`update` via template nor `save` via repository **replaces a uniqueness constraint via LWT**. Cassandra does not support SQL transactions with unique constraints on business columns. When creating orders or actions that must not duplicate, design stable deduplication IDs/keys and appropriate conditional writes.

## 8. Exposing CRUD over HTTP REST

We will use `RepositoryTaskService` to implement a controller. DTOs are kept separate from the entity so clients cannot directly supply `projectId`, `taskId`, or `createdAt` in the request body.

### `TaskController.java`

```java
package com.example.cassandralab;

import java.net.URI;
import java.time.Instant;
import java.util.UUID;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record CreateTaskRequest(
    @NotBlank @Size(max = 200) String title
) {}

record ChangeStatusRequest(
    @NotBlank
    @Pattern(regexp = "TODO|DOING|DONE") String status
) {}

record TaskResponse(
    UUID projectId,
    UUID taskId,
    String title,
    String status,
    Instant createdAt,
    Instant updatedAt
) {
    static TaskResponse from(ProjectTask task) {
        return new TaskResponse(
            task.getKey().getProjectId(),
            task.getKey().getTaskId(),
            task.getTitle(),
            task.getStatus(),
            task.getCreatedAt(),
            task.getUpdatedAt());
    }
}

@RestController
@RequestMapping("/api/projects/{projectId}/tasks")
public class TaskController {
    private final RepositoryTaskService tasks;

    public TaskController(RepositoryTaskService tasks) {
        this.tasks = tasks;
    }

    @PostMapping
    public ResponseEntity<TaskResponse> create(
            @PathVariable UUID projectId,
            @Valid @RequestBody CreateTaskRequest request) {
        ProjectTask created = tasks.create(projectId, request.title());
        UUID taskId = created.getKey().getTaskId();
        URI location = URI.create(
            "/api/projects/" + projectId + "/tasks/" + taskId);
        return ResponseEntity.created(location)
            .body(TaskResponse.from(created));
    }

    @GetMapping("/{taskId}")
    public TaskResponse get(
            @PathVariable UUID projectId,
            @PathVariable UUID taskId) {
        return TaskResponse.from(tasks.get(projectId, taskId));
    }

    @PutMapping("/{taskId}/status")
    public TaskResponse changeStatus(
            @PathVariable UUID projectId,
            @PathVariable UUID taskId,
            @Valid @RequestBody ChangeStatusRequest request) {
        return TaskResponse.from(
            tasks.changeStatus(projectId, taskId, request.status()));
    }

    @DeleteMapping("/{taskId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(
            @PathVariable UUID projectId,
            @PathVariable UUID taskId) {
        tasks.delete(projectId, taskId);
    }
}
```

In this example, `POST` returns `201 Created` with a `Location` header and the created resource; `GET` returns `200` or `404`; `PUT` updates status; `DELETE` returns `204 No Content`. Deletion is idempotent with respect to final state: deleting the same key again does not introduce a new record.

To test `TemplateTaskService`, create a separate test controller or replace the `tasks` calls in this controller with the corresponding methods from the template service. There is no need to maintain two parallel CRUD paths in production without a clear reason.

**Security for real applications:** having `projectId` in the URL does not mean the caller is authorized to read or modify that project. Add authentication and per-operation authorization checks, including DELETE and list reads. The lab omits authentication/authorization to focus on Cassandra.

## 9. Manual Execution and CQL Verification

Assume the Spring Boot application is running on `http://localhost:8080`. Use a sample `projectId`:

```bash
# 1. Create a task. Keep the taskId from the response.
curl -i -X POST \
  "http://localhost:8080/api/projects/11111111-1111-1111-1111-111111111111/tasks" \
  -H "Content-Type: application/json" \
  -d '{"title":"Complete Cassandra CRUD"}'

# 2. Read. Replace <TASK_ID> with the taskId just received.
curl -i \
  "http://localhost:8080/api/projects/11111111-1111-1111-1111-111111111111/tasks/<TASK_ID>"

# 3. Update status.
curl -i -X PUT \
  "http://localhost:8080/api/projects/11111111-1111-1111-1111-111111111111/tasks/<TASK_ID>/status" \
  -H "Content-Type: application/json" \
  -d '{"status":"DOING"}'

# 4. Delete.
curl -i -X DELETE \
  "http://localhost:8080/api/projects/11111111-1111-1111-1111-111111111111/tasks/<TASK_ID>"

# 5. Read again after deletion: expect 404.
curl -i \
  "http://localhost:8080/api/projects/11111111-1111-1111-1111-111111111111/tasks/<TASK_ID>"
```

When running PowerShell on Windows, `curl` may be an alias for `Invoke-WebRequest` in some environments; use `curl.exe` or an equivalent HTTP client when executing the syntax above.

To inspect directly before deletion:

```sql
SELECT project_id, task_id, title, status, created_at, updated_at
FROM spring_data_lab.tasks_by_project
WHERE project_id = 11111111-1111-1111-1111-111111111111
  AND task_id = <TASK_UUID>;
```

`<TASK_UUID>` is a lesson placeholder; in `cqlsh`, replace it with the actual UUID value without angle brackets. After DELETE, the same query should return zero rows. To inspect a small batch of rows in the partition:

```sql
SELECT project_id, task_id, title, status
FROM spring_data_lab.tasks_by_project
WHERE project_id = 11111111-1111-1111-1111-111111111111
LIMIT 20;
```

Do not run `SELECT * FROM tasks_by_project` on large datasets or use `ALLOW FILTERING` merely for admin convenience. Start from queries the schema supports efficiently.

### Expected Results

| Step | HTTP | Cassandra Data |
| --- | --- | --- |
| POST | `201 Created`, with `taskId` | One `TODO` row appears under the new key |
| GET | `200 OK` | Exact record is read |
| PUT status | `200 OK`, `DOING` | `status` and `updated_at` columns change |
| DELETE | `204 No Content` | Row by key no longer appears in normal queries |
| GET after DELETE | `404 Not Found` | Row cannot be read |

**Do not confuse logical deletion with immediate physical removal.** Cassandra uses tombstones for DELETE operations; deleted data may remain in SSTables until compaction and safety conditions allow reclamation.

## 10. Writing Repeatable Integration Tests

Unit tests can mock Repository or Template, but to verify `@Table`, `@PrimaryKeyClass`, CQL mapping, and schema presence, you need an **integration test against real Cassandra**. The example below assumes your Spring Boot test configuration connects to a **dedicated test keyspace**; Testcontainers can spin up an ephemeral Cassandra instance.

### `CrudIntegrationTest.java`

```java
package com.example.cassandralab;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CrudIntegrationTest {

    @Autowired
    RepositoryTaskService repositoryTasks;

    @Autowired
    TemplateTaskService templateTasks;

    @Autowired
    TaskRepository repository;

    @Test
    void repositoryAndTemplateSeeTheSameData() {
        UUID projectId = UUID.randomUUID(); // Isolate partition.
        UUID taskId = null;

        try {
            ProjectTask created = repositoryTasks.create(
                projectId, "Test Repository and Template");
            taskId = created.getKey().getTaskId();

            var fromTemplate = templateTasks.find(projectId, taskId);
            assertTrue(fromTemplate.isPresent());
            assertEquals("TODO", fromTemplate.get().getStatus());

            ProjectTask updated = templateTasks.changeStatus(
                projectId, taskId, "DONE");
            assertEquals("DONE", updated.getStatus());

            ProjectTask fromRepository =
                repositoryTasks.get(projectId, taskId);
            assertEquals("DONE", fromRepository.getStatus());

            repositoryTasks.delete(projectId, taskId);
            assertTrue(templateTasks.find(projectId, taskId).isEmpty());
        } finally {
            if (taskId != null) {
                // Delete only the test fixture, do not TRUNCATE the table.
                repository.deleteById(new TaskKey(projectId, taskId));
            }
        }
    }
}
```

Because `projectId` is generated uniquely, the test does not collide with another test's partition. The `finally` block cleans up by exact key even if an assertion fails (while the JVM keeps running). For advanced tests tolerant to write timeouts, **generate and register the ID before issuing the write** so you can still clean up if the write succeeded without the client receiving a response.

When running tests in parallel or across CI workers, never run `repository.deleteAll()`, `TRUNCATE`, or `DROP KEYSPACE` on shared resources. If an entire keyspace belongs exclusively to one test suite, the suite can tear down the keyspace/container after tests stop; do not grant shared-resource destruction to individual tests.

Additional assertions to try:

1. `findById` with a different `taskId` returns `Optional.empty()`.
2. `GET` with the wrong `projectId` returns `404`, even if `taskId` exists in another project.
3. `PUT` with a status outside `TODO|DOING|DONE` is rejected by API validation.
4. Two consecutive reads with the same key return identical data without concurrent writes.
5. Re-deleting the same key does not throw a duplicate-write error or delete records belonging to another project.

## 11. Differences from RDBMS to Understand in Practice

### 11.1. `save` and `update` Are Not Conditional Updates by Default

Cassandra normally performs an **upsert** when writing by primary key. If the application generates two different UUIDs for a retried logical request, both rows will exist. To create **only if absent**, consider:

```sql
INSERT INTO tasks_by_project (
    project_id, task_id, title, status, created_at, updated_at
) VALUES (?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
```

This is a **lightweight transaction (LWT)**, which requires checking the `[applied]` result. LWT has higher coordination overhead than regular writes and enforces conditions only within the affected data scope; it does not turn arbitrary multi-step application operations into an ACID transaction. The main CRUD example uses upsert so learners observe default behavior.

### 11.2. No Automatic Joins or Fan-Out Across Tables

If the API needs "all tasks of one user across all projects," `tasks_by_project` does not support that access path efficiently. A projection such as `tasks_by_assignee` fits better, though writing to multiple tables requires synchronization and reconciliation design. Do not create extra tables before knowing the queries to serve.

### 11.3. Consistency Must Match Business Requirements

The single-node workshop example with replication factor 1 verifies CRUD but does not prove multi-replica behavior. In a cluster, `LOCAL_ONE`, `LOCAL_QUORUM`, and other consistency levels affect latency and acknowledgment guarantees. Read-after-write flows need read/write consistency levels aligned with replication topology and failure tolerance. Do not lower consistency on timeouts just to make tests pass.

When per-statement consistency is needed, configure it via the DataStax Java Driver and `CqlSession`, or the driver request profiles used by your application. Avoid assuming all Repository and Template operations always share the same consistency if the project configures them differently.

### 11.4. Pagination Using Paging State

`LIMIT 20` in `@Query` is only for demos. A production list API should use **Cassandra paging state** (directly via the driver or Spring Data's paging support), bound page sizes, and protect tokens returned to clients. Do not build `OFFSET n` and skip `n` rows like relational SQL: that does not fit Cassandra's distributed data retrieval.

Paging state must be bound to the **query, bind values, and access permissions** that produced it. If obtained from the driver and exposed over HTTP, protect the token with HMAC/AEAD and re-verify tenant/filters on subsequent pages. Paging state does not provide an immutable snapshot if underlying data changes between pages.

### 11.5. Prevent Unbounded Partition Growth

When a `project_id` accumulates too many tasks, the partition can grow large and hot. Before scaling, monitor rows/partition, estimated size, read latency, and tombstones. If large-scale listing by date or status is required, design query-driven tables/buckets; adding `WHERE status = ? ALLOW FILTERING` does not fix the data model.

## 12. Common Troubleshooting Table

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `AllNodesFailedException` on startup | Wrong contact point, port, DC, auth/TLS, or network | Check `9042`, `local-datacenter`, Cassandra logs, and connection credentials |
| `InvalidQueryException: unconfigured table` | Table not created or schema in wrong keyspace | Run `DESCRIBE KEYSPACE` and verify `keyspace-name` |
| `NoHostAvailable` or timeout | Cluster unready or unresponsive | Check nodes, bounded retries, and timeouts per request budget |
| Repository fails to map key | Missing `@PrimaryKeyClass` or mismatched repository ID type | Inspect `TaskKey`, `@PrimaryKey`, and column names |
| `findById` misses just-written row | Wrong `projectId` or `taskId`, failed write, or inappropriate consistency | Print/compare both key components and write response status |
| `save` does not report "ID already exists" | Cassandra uses key-based upsert | Use LWT `IF NOT EXISTS` if conditional creation is required |
| `deleteAll()` breaks other tests | Test deletes beyond what it owns | Use `deleteById` on fixture keys or isolated keyspace |
| `ALLOW FILTERING` rejected or slow | Query does not match primary key and clustering | Redesign table for the query instead of forcing scans |
| "Latest 20" list out of order | `task_id` is clustering key, `created_at` is not used for sorting | Choose clustering keys/table aligned with "latest" access path |
| Reads/deletes very slow after many test runs | Accumulated tombstones, large partitions, or overloaded cluster | Monitor metrics, clean test scope properly, avoid full-table scans |

## 13. Extension Exercises

After finishing basic CRUD, work through these steps:

1. **Compare Repository and Template:** write a test that creates via Template and reads/updates/deletes via Repository, and vice versa; compare results. The aim is proving both share the same mapping and key semantics.
2. **Add a query for a new access path:** build a task list by assignee. Design a new table keyed by `assignee_id` and the required query pattern without `ALLOW FILTERING`. Note the projection update cost when reassigning a task.
3. **Add conditional creation:** execute `INSERT ... IF NOT EXISTS` via CQL/driver, explain `[applied] = true/false`, and handle timeouts with unknown outcome.
4. **Add secure pagination:** query by `project_id` with a small page size; save/restore paging state and verify tokens cannot be replayed against another project.
5. **Load test and observe:** create many tasks across multiple projects, measure p95 latency, request count, partition size, and tombstone warnings. Compare against concentrating all tasks into one project.
6. **Secure the API:** authenticate callers and enforce authorization on `projectId` across all endpoints; prove a token/user for Project A cannot read Project B's data.

## 14. Self-Assessment Checklist

- [ ] Local/test Cassandra and keyspace/table exist; Spring Boot connects successfully.
- [ ] `TaskKey` correctly maps `project_id` as partition key and `task_id` as clustering key.
- [ ] `ProjectTask` uses Spring Data Cassandra annotations, without mixing JPA annotations.
- [ ] Repository CRUD works for the exact `(projectId, taskId)` pair.
- [ ] Template CRUD operates on the same entity and data.
- [ ] Controller exposes POST, GET, PUT status, and DELETE with proper validation and HTTP codes.
- [ ] Following POST -> GET -> PUT -> GET -> DELETE -> GET, data transitions as expected.
- [ ] Integration tests generate isolated IDs, clean up by exact key, and are repeatable.
- [ ] Understand that `save`/`update` are neither uniqueness constraints nor atomic read-modify-write transactions.
- [ ] Can explain when LWT, appropriate consistency, paging state, or a new query-driven table is required.
- [ ] Recognize signs of large partitions, tombstones, and broad scans before scaling up.

**Conclusion:** With Spring Data Cassandra, `CassandraRepository` enables rapid CRUD around entities and primary keys, while `CassandraTemplate` offers a more flexible data access API when finer query control is needed. Both rely on the same Cassandra model: **query-driven table design, exact understanding of partition/clustering keys, upsert and consistency handling**, plus pagination and performance discipline. Once CRUD runs against real Cassandra and is verified with tests, you have the foundation to expand into custom queries, LWTs, idempotent retries, and large-scale operations.
