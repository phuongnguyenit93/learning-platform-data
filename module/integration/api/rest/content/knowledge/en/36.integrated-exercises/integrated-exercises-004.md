# Implementing POST, PUT, PATCH, and DELETE According to Chosen Semantics

A REST API can return `200` and still cause data loss if `PUT` is treated as "edit a few fields," `PATCH` replaces the whole resource, `POST` retries create duplicate records, or resources are deleted without version checks. This exercise requires learners to **choose and consistently enforce the semantics of each method**, covering URI contracts, requests/responses, concurrency, idempotency, and testing.

This exercise belongs to the **Integrated Exercises** chapter of module `INTEGRATION_API_REST`. We apply resource design, URIs, HTTP methods and status codes, JSON contracts, ETags, idempotency, Problem Details error handling, and testing with Java/Spring Boot. All decisions are explicitly stated so they can be verified with `curl` and translated into OpenAPI. If implementing in another framework, preserve the same HTTP behavioral commitments.

## 1. Problem Statement and Expected Outcomes

Build a task management API within a project. The chosen resource is `task`; the sample project's collection URIs are:

```text
/v1/projects/p-1/tasks
/v1/projects/p-1/tasks/{taskId}
```

To focus on HTTP, the demo server only has project `p-1`, stores data in memory, runs in a single JVM, and has authentication disabled. In production, every project must enforce access control; IDs, states, and idempotency records must be durably persisted.

A task has the following representation:

```json
{
  "id": "t-001",
  "title": "Viết hợp đồng API",
  "description": "Tài liệu hóa request và response",
  "done": false
}
```

`id` is server-assigned and **cannot be changed via PUT/PATCH**. `title` is a non-empty string after trimming, up to 120 characters; `done` is a required boolean in create/replace; `description` is an optional string that may be omitted. When `description` is absent, the response omits the field as well.

Learners must implement and verify:

- `POST` to **create a new item in the collection**, with server-generated ID; requires `Idempotency-Key` and returns `201 Created`, `Location`, and the representation.
- `PUT` on an **existing** task URI to **replace all writable fields**; creating via PUT is disallowed by this exercise's contract. Omitted optional fields are removed from the representation. Returns `200 OK` with the new representation.
- `PATCH` with `Content-Type: application/merge-patch+json` on supported fields for **partial updates**. A `null` value for `description` deletes that field. Returns `200 OK` with the new representation.
- `DELETE` to **delete incomplete tasks**; completed tasks are rejected with `409 Conflict` per this exercise's business rule. Successful deletion returns `204 No Content`.
- `PUT`, `PATCH`, and `DELETE` require a strong `ETag` via `If-Match`. A missing precondition returns `428 Precondition Required`, and a stale precondition returns `412 Precondition Failed`.

This exercise intentionally uses **conditional updates** to prevent overwriting another client's changes. All HTTP examples and Java code below form one unified contract; a real system needs authentication, a database, and operational safeguards.

## 2. Finalizing the Contract Before Writing the Controller

| Operation | Request and URI | Success | Notable failures |
| --- | --- | --- | --- |
| Read task | `GET /v1/projects/p-1/tasks/{id}` | `200`, JSON + ETag | `404` if not found |
| Create task | `POST /v1/projects/p-1/tasks` | `201`, `Location`, ETag + JSON | `400` invalid input/missing key; `409` same key with different payload |
| Replace | `PUT /v1/projects/p-1/tasks/{id}` | `200`, JSON + ETag | `400` invalid JSON; `404` not found; `428` missing `If-Match`; `412` stale ETag |
| Partial update | `PATCH /v1/projects/p-1/tasks/{id}` | `200`, JSON + ETag | `400` invalid patch; `415` wrong media type; `428`/`412` precondition |
| Delete task | `DELETE /v1/projects/p-1/tasks/{id}` | `204`, empty body | `404` not found; `409` task already `done`; `428`/`412` precondition |

**Decision on PUT:** HTTP permits PUT to create a resource at a client-specified URI under some contracts, but **this exercise chooses to update existing resources only**. If the URI does not exist, the server returns `404`. Do not assume every API must make PUT an upsert.

**Decision on DELETE:** `DELETE` is *idempotent with respect to intended effect*; the first call deletes the task and returns `204`, while a subsequent call when the task is already gone returns `404`. Response status codes may differ across calls while `DELETE` remains idempotent in terms of final resource state.

**Decision on PATCH:** The body uses JSON Merge Patch (`application/merge-patch+json`, RFC 7396) over editable properties. Because `id` is read-only, a patch containing `id` or unknown fields returns `400`. `description: null` removes the field from the representation. `title: null` and `done: null` are rejected because they violate invariants.

**Decision on idempotency:** `POST` uses the header defined by the API contract. Same key + same payload returns the first creation result (in the demo: `201`, original body, and `Location`); same key + different payload returns `409`. The demo guarantees this only within **a single running process**.

### Idempotency Does Not Mean "Always Returning the Same Status"

- `POST` is not idempotent by default; to make creation retries safe, an idempotency key mechanism can be added.
- `PUT` replaces a resource and is therefore idempotent in intended effect. In the demo, resending the same body on the same version does not increment the version; however, using an old `If-Match` **after the resource has changed** causes the server to return `412`.
- `PATCH` is not guaranteed idempotent by method semantics; *merge patches with fixed values* generally yield the same final state absent intervening changes, but clients must not assume all PATCHes are safe to retry.
- `DELETE` is idempotent in intended effect, though retries are not guaranteed to return the exact same HTTP status.

## 3. Specific HTTP Contract per Method

### 3.1. POST to Create a Task in the Collection

```http
POST /v1/projects/p-1/tasks HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-task-a1

{
  "title": "Viết hợp đồng API",
  "description": "Tài liệu hóa request và response",
  "done": false
}
```

Response creating the first task on a freshly started server:

```http
HTTP/1.1 201 Created
Location: /v1/projects/p-1/tasks/t-001
ETag: "task-t-001-v1"
Content-Type: application/json

{
  "id": "t-001",
  "title": "Viết hợp đồng API",
  "description": "Tài liệu hóa request và response",
  "done": false
}
```

Clients can follow `Location` to read the resource. Do not extract `id` from the body to construct URIs ad hoc when the server publishes `Location`.

### 3.2. PUT to Replace All Writable Properties

```http
PUT /v1/projects/p-1/tasks/t-001 HTTP/1.1
Content-Type: application/json
If-Match: "task-t-001-v1"

{
  "title": "Hoàn thiện hợp đồng API",
  "done": false
}
```

Response:

```http
HTTP/1.1 200 OK
ETag: "task-t-001-v2"
Content-Type: application/json

{
  "id": "t-001",
  "title": "Hoàn thiện hợp đồng API",
  "done": false
}
```

Notice `description` has **disappeared** because PUT replaces all writable attributes rather than retaining omitted fields. If a client only wants to change `title` while keeping `description`, it must send the full existing value in PUT **or** use PATCH.

### 3.3. PATCH to Update Only Selected Fields

```http
PATCH /v1/projects/p-1/tasks/t-001 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "task-t-001-v2"

{"done": true}
```

Response:

```http
HTTP/1.1 200 OK
ETag: "task-t-001-v3"
Content-Type: application/json

{
  "id": "t-001",
  "title": "Hoàn thiện hợp đồng API",
  "done": true
}
```

A patch like `{"description":"Đã duyệt"}` adds `description` while preserving `title` and `done`; `{"description":null}` removes the `description` field. An empty patch `{}` is a no-op and does not increment ETag in the demo.

### 3.4. DELETE and Business Conflict

In this exercise, completed tasks cannot be deleted. Sending:

```http
DELETE /v1/projects/p-1/tasks/t-001 HTTP/1.1
If-Match: "task-t-001-v3"
```

The server returns:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Completed task cannot be deleted",
  "status": 409,
  "detail": "Reopen the task before deleting it"
}
```

To demonstrate successful deletion, create another incomplete task, obtain its ETag, and DELETE it. A successful response is `204 No Content` **with no body**; a repeated DELETE returns `404` because the resource no longer exists.

## 4. Setting Up the Spring Boot Project

Use Java 21, Maven 3.9+, `curl`, and an environment able to download Maven dependencies. Create two files:

```text
rest-methods-lab/
├── pom.xml
└── src/main/java/dev/example/lab/RestMethodsApplication.java
```

`pom.xml` uses Spring Boot 3.5.6 and the web starter:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.6</version>
    <relativePath/>
  </parent>
  <groupId>dev.example</groupId>
  <artifactId>rest-methods-lab</artifactId>
  <version>1.0.0</version>
  <properties>
    <java.version>21</java.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

Place the following code in `src/main/java/dev/example/lab/RestMethodsApplication.java`. A single file holds the application and controller to reduce setup steps. `ConcurrentHashMap` and `synchronized` are for illustration **within a single JVM only**; never treat them as transaction or idempotency guarantees in a distributed system.

```java
package dev.example.lab;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@SpringBootApplication
public class RestMethodsApplication {
    public static void main(String[] args) {
        SpringApplication.run(RestMethodsApplication.class, args);
    }
}

@RestController
@RequestMapping("/v1/projects/{projectId}/tasks")
class TaskController {
    private static final String DEMO_PROJECT = "p-1";
    private static final Set<String> PATCHABLE =
            Set.of("title", "description", "done");

    record Task(String id, String projectId, String title,
                String description, boolean done, int version) {}

    record TaskInput(String title, String description, Boolean done) {}

    @JsonInclude(JsonInclude.Include.NON_NULL)
    record TaskView(String id, String title, String description, boolean done) {}

    record StoredRequest(TaskInput input, Task originalTask) {}

    private final Map<String, Task> tasks = new ConcurrentHashMap<>();
    private final Map<String, StoredRequest> requests = new ConcurrentHashMap<>();
    private final AtomicInteger ids = new AtomicInteger();

    @GetMapping("/{taskId}")
    ResponseEntity<?> get(@PathVariable String projectId,
                          @PathVariable String taskId) {
        Task current = find(projectId, taskId);
        return current == null
                ? problem(HttpStatus.NOT_FOUND, "Task not found",
                          "No visible task with this id")
                : ok(current);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    synchronized ResponseEntity<?> post(
            @PathVariable String projectId,
            @RequestHeader(value = "Idempotency-Key", required = false)
            String key,
            @RequestBody(required = false) TaskInput input) {
        if (!DEMO_PROJECT.equals(projectId)) {
            return problem(HttpStatus.NOT_FOUND, "Project not found",
                           "Unknown project");
        }
        if (key == null || key.isBlank() || key.length() > 120) {
            return problem(HttpStatus.BAD_REQUEST, "Invalid idempotency key",
                           "Idempotency-Key must be non-empty and <= 120 characters");
        }
        if (!valid(input)) {
            return problem(HttpStatus.BAD_REQUEST, "Invalid task",
                           "title must be 1..120 characters; done is required");
        }

        String scopedKey = projectId + ":" + key;
        StoredRequest old = requests.get(scopedKey);
        if (old != null) {
            if (!old.input().equals(input)) {
                return problem(HttpStatus.CONFLICT, "Key reused",
                               "Same key was used with a different payload");
            }
            return created(old.originalTask());
        }

        String id = String.format("t-%03d", ids.incrementAndGet());
        Task task = new Task(id, projectId,
                input.title().trim(), input.description(), input.done(), 1);
        tasks.put(id, task);
        requests.put(scopedKey, new StoredRequest(input, task));
        return created(task);
    }

    @PutMapping(path = "/{taskId}",
                consumes = MediaType.APPLICATION_JSON_VALUE)
    synchronized ResponseEntity<?> put(
            @PathVariable String projectId, @PathVariable String taskId,
            @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
            String ifMatch,
            @RequestBody(required = false) TaskInput input) {
        Task current = find(projectId, taskId);
        if (current == null) {
            return problem(HttpStatus.NOT_FOUND, "Task not found",
                           "PUT does not create tasks in this API");
        }
        ResponseEntity<?> precondition = checkMatch(current, ifMatch);
        if (precondition != null) {
            return precondition;
        }
        if (!valid(input)) {
            return problem(HttpStatus.BAD_REQUEST, "Invalid task",
                           "PUT requires title and done; description is optional");
        }

        String title = input.title().trim();
        String description = input.description(); // Omission -> null -> clear field
        boolean done = input.done();
        Task updated = replaceIfChanged(current, title, description, done);
        tasks.put(taskId, updated);
        return ok(updated);
    }

    @PatchMapping(path = "/{taskId}",
                  consumes = "application/merge-patch+json")
    synchronized ResponseEntity<?> patch(
            @PathVariable String projectId, @PathVariable String taskId,
            @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
            String ifMatch,
            @RequestBody(required = false) JsonNode changes) {
        Task current = find(projectId, taskId);
        if (current == null) {
            return problem(HttpStatus.NOT_FOUND, "Task not found",
                           "No visible task with this id");
        }
        ResponseEntity<?> precondition = checkMatch(current, ifMatch);
        if (precondition != null) {
            return precondition;
        }
        if (changes == null || !changes.isObject()) {
            return problem(HttpStatus.BAD_REQUEST, "Invalid merge patch",
                           "PATCH body must be a JSON object");
        }
        Iterator<String> fields = changes.fieldNames();
        while (fields.hasNext()) {
            String name = fields.next();
            if (!PATCHABLE.contains(name)) {
                return problem(HttpStatus.BAD_REQUEST, "Unknown patch field",
                               "Only title, description and done may be patched");
            }
        }

        String title = current.title();
        String description = current.description();
        boolean done = current.done();

        if (changes.has("title")) {
            JsonNode value = changes.get("title");
            if (!value.isTextual() || value.asText().isBlank()
                    || value.asText().trim().length() > 120) {
                return problem(HttpStatus.BAD_REQUEST, "Invalid title",
                               "title must be a non-empty string <= 120 characters");
            }
            title = value.asText().trim();
        }
        if (changes.has("description")) {
            JsonNode value = changes.get("description");
            if (!(value.isNull() || value.isTextual())) {
                return problem(HttpStatus.BAD_REQUEST, "Invalid description",
                               "description must be string or null");
            }
            description = value.isNull() ? null : value.asText();
        }
        if (changes.has("done")) {
            JsonNode value = changes.get("done");
            if (!value.isBoolean()) {
                return problem(HttpStatus.BAD_REQUEST, "Invalid done flag",
                               "done must be true or false");
            }
            done = value.booleanValue();
        }

        Task updated = replaceIfChanged(current, title, description, done);
        tasks.put(taskId, updated);
        return ok(updated);
    }

    @DeleteMapping("/{taskId}")
    synchronized ResponseEntity<?> delete(
            @PathVariable String projectId, @PathVariable String taskId,
            @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
            String ifMatch) {
        Task current = find(projectId, taskId);
        if (current == null) {
            return problem(HttpStatus.NOT_FOUND, "Task not found",
                           "No visible task with this id");
        }
        ResponseEntity<?> precondition = checkMatch(current, ifMatch);
        if (precondition != null) {
            return precondition;
        }
        if (current.done()) {
            return problem(HttpStatus.CONFLICT,
                           "Completed task cannot be deleted",
                           "Reopen the task before deleting it");
        }
        tasks.remove(taskId);
        return ResponseEntity.noContent().build();
    }

    private Task find(String projectId, String taskId) {
        Task task = tasks.get(taskId);
        return task != null && task.projectId().equals(projectId)
                && DEMO_PROJECT.equals(projectId) ? task : null;
    }

    private boolean valid(TaskInput input) {
        return input != null && input.title() != null
                && !input.title().isBlank()
                && input.title().trim().length() <= 120
                && input.done() != null;
    }

    private Task replaceIfChanged(Task old, String title,
                                  String description, boolean done) {
        if (old.title().equals(title)
                && Objects.equals(old.description(), description)
                && old.done() == done) {
            return old;
        }
        return new Task(old.id(), old.projectId(), title,
                description, done, old.version() + 1);
    }

    private ResponseEntity<?> checkMatch(Task task, String ifMatch) {
        if (ifMatch == null || ifMatch.isBlank()) {
            return problem(HttpStatus.PRECONDITION_REQUIRED,
                           "If-Match required",
                           "GET the task and send its strong ETag in If-Match");
        }
        // Demo accepts only a single exact strong ETag, not lists or *.
        if (!etag(task).equals(ifMatch)) {
            return problem(HttpStatus.PRECONDITION_FAILED, "Stale ETag",
                           "The task changed; fetch it and review the changes");
        }
        return null;
    }

    private String etag(Task task) {
        return "\"task-" + task.id() + "-v" + task.version() + "\"";
    }

    private TaskView view(Task task) {
        return new TaskView(task.id(), task.title(),
                            task.description(), task.done());
    }

    private ResponseEntity<TaskView> ok(Task task) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .eTag(etag(task))
                .body(view(task));
    }

    private ResponseEntity<TaskView> created(Task task) {
        String uri = "/v1/projects/" + task.projectId()
                + "/tasks/" + task.id();
        return ResponseEntity.created(URI.create(uri))
                .cacheControl(CacheControl.noStore())
                .eTag(etag(task))
                .body(view(task));
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String title, String detail) {
        ProblemDetail error = ProblemDetail.forStatusAndDetail(status, detail);
        error.setTitle(title);
        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(error);
    }
}
```

The sample code uses `synchronized`, which only protects the read-ETag-then-write sequence within **one instance**. With a DB, use transactions, `@Version`, or conditional SQL updates. Per RFC 9110, `If-Match` also supports lists of entity-tags and `*`; the demo **deliberately accepts only a single strong ETag**. Do not implement naive string equality for full protocol compliance in production.

`TaskInput` allows omitting `description`. For PUT, omitting this field replaces the representation with a version that lacks `description`; for PATCH, omitting `description` leaves it unchanged. `@JsonInclude(NON_NULL)` omits `description` when null so the response reflects this choice.

Start the application in the project directory:

```bash
mvn spring-boot:run -Dspring-boot.run.arguments=--server.address=127.0.0.1
```

Check the logs to confirm Tomcat is listening on `127.0.0.1:8080`. Keep the process running while practicing. Production requires TLS, auth, rate limiting, per-project authorization, and input controls. The demo app binds to loopback only because it has no access protection.

## 5. Running POST, PUT, PATCH, and DELETE Sequentially with curl

The commands use Bash (Linux/macOS, WSL, Git Bash). On Windows PowerShell, use `curl.exe` and adjust JSON quoting for your shell, or write JSON to a file and pass `--data-binary @body.json`. **Prerequisite:** restart the demo server so the ID counter starts at 1 and idempotency keys are unused.

```bash
BASE_URL=http://127.0.0.1:8080/v1/projects/p-1/tasks
```

### Step 1 — POST to Create a Task

```bash
curl -i -sS -X POST "$BASE_URL" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: lab-create-001' \
  --data-raw '{
    "title":"Viết hợp đồng API",
    "description":"Tài liệu hóa request và response",
    "done":false
  }'
```

Expect `201 Created`, `Location: /v1/projects/p-1/tasks/t-001`, `ETag: "task-t-001-v1"`, and a body containing the new task. In other environments or after previous creations, **do not hardcode the ID**: use the URI returned in `Location`.

### Step 2 — Replay POST

```bash
curl -i -sS -X POST "$BASE_URL" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: lab-create-001' \
  --data-raw '{"title":"Viết hợp đồng API","description":"Tài liệu hóa request và response","done":false}'
```

Expect `201` again, the same `Location` and initial snapshot of task `t-001`, **without generating `t-002`**. Reusing the key with a different body must return `409 Conflict`. In the demo, an idempotency replay returns the snapshot saved at creation time, even if the task was later modified; this is a contract decision. Production systems must persist keys and results safely across instances/restarts.

### Step 3 — GET the Task and Obtain Its ETag

```bash
curl -i -sS "$BASE_URL/t-001"
```

Expect `200 OK`, ETag v1, and a representation including `description`. `Cache-Control: no-store` does not prevent the API from emitting an ETag for update version checks; it does not mean caching sensitive content is allowed.

### Step 4 — PUT to Replace All Writable Data

```bash
curl -i -sS -X PUT "$BASE_URL/t-001" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "task-t-001-v1"' \
  --data-raw '{"title":"Hoàn thiện hợp đồng API","done":false}'
```

Expect `200`, ETag v2, and `description` **no longer in the JSON**. With PUT, omitted fields are absent from the new representation per the exercise contract.

Resend the same body with **ETag v2**:

```bash
curl -i -sS -X PUT "$BASE_URL/t-001" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "task-t-001-v2"' \
  --data-raw '{"title":"Hoàn thiện hợp đồng API","done":false}'
```

Expect `200` and ETag **still v2** because the state did not change. If you keep `If-Match: "task-t-001-v1"`, the server returns `412`: PUT remains idempotent with respect to intended effect, but the stale HTTP precondition is no longer satisfied.

### Step 5 — PATCH to Update a Single Field

```bash
curl -i -sS -X PATCH "$BASE_URL/t-001" \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Match: "task-t-001-v2"' \
  --data-raw '{"done":true}'
```

Expect `200`, ETag v3, `done:true`, and `title` still "Hoàn thiện hợp đồng API". With PATCH, omitted fields retain their values. `{"description":null}` removes description; `{}` is a no-op and does not increment version in the demo.

### Step 6 — DELETE Blocked by Business Rule

```bash
curl -i -sS -X DELETE "$BASE_URL/t-001" \
  -H 'If-Match: "task-t-001-v3"'
```

Expect `409 Conflict` with Problem Details containing `title: "Completed task cannot be deleted"`. ETag v3 is **valid**, but `done:true` disallows deletion. This is a business conflict, distinct from `412` caused by a stale ETag.

### Step 7 — Delete an Incomplete Task

```bash
curl -i -sS -X POST "$BASE_URL" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: lab-create-002' \
  --data-raw '{"title":"Dọn dữ liệu mẫu","done":false}'
```

On a freshly started instance, the new task is `t-002` with ETag `"task-t-002-v1"`. Next:

```bash
curl -i -sS -X DELETE "$BASE_URL/t-002" \
  -H 'If-Match: "task-t-002-v1"'
curl -i -sS "$BASE_URL/t-002"
```

Expect DELETE to return `204 No Content` with an empty body; the subsequent GET returns `404 Not Found`. Sending DELETE again to the same URI returns `404`: the intended effect remains "resource no longer exists," so it does not violate DELETE idempotency.

## 6. Recognizing Errors and How to Fix Them

| Case | Expected code | Analysis |
| --- | --- | --- |
| POST missing `Idempotency-Key` | `400` | API requires a key for safe creation retries |
| POST retried with same key, different body | `409` | One key represents one creation intent |
| PUT/PATCH/DELETE missing `If-Match` | `428` | API requires precondition before writing |
| PUT/PATCH/DELETE with stale ETag | `412` | Current resource version has changed |
| PUT to non-existent task | `404` | Exercise chooses PUT to replace existing resources only |
| PATCH using `Content-Type: application/json` | `415` | Endpoint requires `application/merge-patch+json` |
| PATCH containing `id` or unknown field | `400` | Rejects read-only/unsupported fields |
| PATCH sending `{"done":null}` | `400` | `done` field is required boolean |
| DELETE completed task with valid ETag | `409` | Business rule prohibits deletion |
| Repeated DELETE after successful deletion | `404` | Final state unchanged; nothing else deleted |
| Project other than `p-1` or invisible task | `404` | Demo has one project; production must enforce authorization |

Two error requests you can try while task `t-001` is at v3:

```bash
# Missing If-Match -> 428
curl -i -sS -X PUT "$BASE_URL/t-001" \
  -H 'Content-Type: application/json' \
  --data-raw '{"title":"Thử thiếu điều kiện","done":false}'

# Valid ETag but invalid patch payload -> 400
curl -i -sS -X PATCH "$BASE_URL/t-001" \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Match: "task-t-001-v3"' \
  --data-raw '{"done":null}'
```

For malformed JSON, Spring may produce `400` **before the controller runs**. Default error bodies generated by Spring may differ from manual Problem Details; a production API needs `@RestControllerAdvice` and a shared error contract for consistency. For wrong media types, Spring usually returns `415` automatically. Do not rely on a rigid evaluation order among input errors, preconditions, and resource lookup unless specified in the contract.

## 7. Testing Two Clients Editing the Same Resource

This scenario proves the value of ETags. A and B both GET the task at ETag v1. A replaces title via PUT and receives ETag v2; B uses v1 to PATCH done. If the server checks preconditions properly, B is rejected:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Task API
    A->>API: GET t-001
    API-->>A: 200, ETag v1
    B->>API: GET t-001
    API-->>B: 200, ETag v1
    A->>API: PUT title A, If-Match v1
    API-->>A: 200, ETag v2
    B->>API: PATCH done, If-Match v1
    API-->>B: 412 Precondition Failed
    B->>API: GET t-001
    API-->>B: 200, ETag v2
```

In the demo, `synchronized` protects the read-ETag-check-then-update sequence **within a single JVM**. In multi-instance applications, use transactions and optimistic locking (`@Version` in JPA) or SQL compare-and-swap:

```sql
UPDATE tasks
   SET title = :title,
       description = :description,
       done = :done,
       version = version + 1
 WHERE project_id = :project_id
   AND id = :task_id
   AND version = :expected_version;
```

Only one request can update a row with the same version. `affected_rows = 0` must distinguish non-existence, stale version, or business rules; map to `412` when the HTTP `If-Match` precondition is no longer valid. Never separate `SELECT version` and an unconditional `UPDATE`, as that risks lost updates. ETag is an opaque token; clients must never increment versions themselves, strip quotes, or send weak ETags `W/"..."` in `If-Match`.

## 8. OpenAPI Contract and Structured Errors

Publish the chosen operations with OpenAPI 3.1, specifying PATCH media type, `If-Match`, `Idempotency-Key`, response codes, Location, and ETag. Illustrative excerpt:

```yaml
openapi: 3.1.0
info:
  title: Task REST Lab
  version: 1.0.0
servers:
  - url: http://127.0.0.1:8080
paths:
  /v1/projects/{projectId}/tasks:
    post:
      summary: Create task
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string, minLength: 1, maxLength: 120 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/TaskInput'
      responses:
        '201':
          description: Created or replayed previous creation result
          headers:
            Location:
              schema: { type: string }
            ETag:
              schema: { type: string }
        '400': { description: Invalid request }
        '409': { description: Idempotency key conflict }
  /v1/projects/{projectId}/tasks/{taskId}:
    put:
      summary: Replace all editable fields
      parameters:
        - in: header
          name: If-Match
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/TaskInput'
      responses:
        '200': { description: Replaced; new ETag returned }
        '404': { description: Task not found }
        '412': { description: Stale ETag }
        '428': { description: Missing If-Match }
    patch:
      summary: JSON Merge Patch allowed fields
      parameters:
        - in: header
          name: If-Match
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              additionalProperties: false
              properties:
                title: { type: string, minLength: 1, maxLength: 120 }
                description: { type: [string, 'null'] }
                done: { type: boolean }
      responses:
        '200': { description: Patched; new ETag returned }
        '400': { description: Invalid patch data }
        '412': { description: Stale ETag }
        '415': { description: Unsupported media type }
        '428': { description: Missing If-Match }
    delete:
      summary: Delete incomplete task
      parameters:
        - in: header
          name: If-Match
          required: true
          schema: { type: string }
      responses:
        '204': { description: Deleted }
        '404': { description: Not found }
        '409': { description: Completed, cannot be deleted }
        '412': { description: Stale ETag }
        '428': { description: Missing If-Match }
components:
  schemas:
    TaskInput:
      type: object
      required: [title, done]
      properties:
        title: { type: string, minLength: 1, maxLength: 120 }
        description: { type: [string, 'null'] }
        done: { type: boolean }
```

This snippet is a **specification skeleton**, not a replacement for a complete OpenAPI spec: add `GET`, the two required path parameters, the `Task` response schema, Problem Details, ETag/Location headers on each response, examples, and auth. Before release, run an OpenAPI validator and contract tests. Code contracts must be consistent: Spring/Jackson by default may ignore unknown fields in POST/PUT DTOs while PATCH explicitly rejects unknown fields; if requiring `additionalProperties: false`, configure or validate so that policy is actually enforced.

For errors, standardize `application/problem+json` (RFC 9457):

```json
{
  "type": "https://api.example.com/problems/stale-task",
  "title": "Task has changed",
  "status": 412,
  "detail": "Reload the task and review changes before updating."
}
```

In the demo, default `ProblemDetail` uses `type: "about:blank"`; the URI example above is a production extension suggestion. UIs should branch on status + stable `type` rather than parsing `detail` text. Never expose stack traces, tokens, other users' project info, or database errors publicly.

## 9. Acceptance Test Matrix

A meaningful test suite must verify **final effects, ETags, and statuses**, not just HTTP 2xx codes.

| Case | Precondition | Action | Expected |
| --- | --- | --- | --- |
| Create | Key A unused | POST body X, key A | `201`, Location, ETag v1, GET shows task |
| Replay | Key A/body X already POSTed | POST key A/body X | Still one task; returns original snapshot |
| Key conflict | Key A/body X already POSTed | POST key A/body Y | `409`, no extra task created |
| PUT replaces | Task has description, ETag v1 | PUT without description, ETag v1 | `200`, description removed, ETag v2 |
| PUT replay | Task has new body, ETag v2 | PUT identical body, ETag v2 | `200`, ETag unchanged |
| PUT stale | Task currently at v2 | PUT with ETag v1 | `412`, resource unchanged |
| PUT missing | URI does not exist | PUT valid payload | `404`, no upsert |
| PATCH partial | Task at v2 | PATCH done=true, ETag v2 | `200`, ETag v3, title preserved |
| PATCH remove | Has description | PATCH description=null | description field removed |
| PATCH empty | Task at ETag v3 | PATCH `{}` with v3 | `200`, ETag v3 |
| PATCH bad type | Task at current ETag | PATCH Content-Type application/json | `415` |
| Missing precondition | Task exists | PUT/PATCH/DELETE without If-Match | `428` |
| Delete allowed | Task done=false | DELETE with matching If-Match | `204`, GET `404` |
| Delete blocked | Task done=true | DELETE with matching If-Match | `409`, still retrievable via GET |
| Two writers | Both read ETag v1 | Two concurrent updates | One succeeds; one `412`; no lost update |

In Spring, `MockMvc` or `WebTestClient` can be used depending on stack to assert statuses/headers/bodies. For concurrency, tests must issue **two genuinely overlapping requests** and verify final version/state; two sequential requests only test stale updates, not atomicity.

Production testing should also cover: unauthenticated requests (`401`), unauthorized users (`403` or `404` per policy), oversized bodies (`413`), rate limiting (`429`), Unicode inputs, unknown fields, malformed JSON, cache validators, and DB failure rollbacks. If a single request violates multiple conditions, do not assume a fixed error precedence unless guaranteed by the contract.

## 10. Turning the Practice Lab into an Operable API

| Limitation in demo | Required in a real system |
| --- | --- |
| `ConcurrentHashMap` for tasks/idempotency | Persistent database; unique constraint for idempotency keys per actor/operation; TTL and fingerprint |
| `synchronized` protects a single JVM | Transactions, `@Version` optimistic locking, or SQL conditional UPDATE |
| No authentication | Authentication, resource/tenant authorization on GET/POST/PUT/PATCH/DELETE |
| PUT/POST use plain Java records | Bean Validation, full DTO/schemas, unknown/read-only field enforcement |
| Merge patch supports top-level fields | Clearly define supported set; if promising full RFC 7396, properly handle nested structures, arrays, and nulls |
| DELETE immediately removes from Map | Choose hard delete, soft delete, or `202` for long-running deletion workflows; update contract |
| Simple version-based ETag | Strong validator matching the representation and content variants returned |
| Framework errors differ from controller errors | `@RestControllerAdvice`, stable Problem Details `type`, and correlation ID |
| No rate limiting/timeouts | Rate limiting, body size caps, timeouts, retry policies, 4xx/5xx and latency observability |

For multi-instance setups, idempotency keys must be scoped by user/tenant + endpoint and verified against payload; two concurrent requests with the same key must not create two tasks. A timed-out `POST` may still have committed: retries are safe only when the server has durable deduplication. For PUT/PATCH/DELETE, if a client receives `412`, it must GET the latest representation and reconcile—never automatically swap in the new ETag to overwrite blindly.

When executing `DELETE` on data requiring history retention, a system may use soft deletion or a business status instead of physical removal. Whichever is chosen, document what `GET` returns after `DELETE`, restoration rules, and how side effects behave on retry.

## 11. Extension Exercises and Deliverables

**Exercise A — Contrast PUT and PATCH.** Create a task with `description`. Send a PUT with only title/done; observe `description` removed. Create a new task, PATCH title, and compare representations. Explain the cause of the difference.

**Exercise B — Verify real idempotency.** Have two clients send POST with the same key/same payload concurrently; add a request with the same key/different payload. Move storage to a DB and test across restarts to ensure no duplicate tasks are created.

**Exercise C — Atomic update.** Add `@Version` to the entity and execute PUT/PATCH/DELETE inside transactions. Write an integration test with two writers sharing an ETag and confirm only one succeeds.

**Exercise D — Media types.** Compare `application/merge-patch+json` with `application/json-patch+json` (RFC 6902). Explain why their syntax and patch semantics differ; choose one and test it properly.

**Exercise E — Documentation and security.** Write a complete OpenAPI spec and add authorization: only project members can edit tasks; only admins can delete completed tasks. Distinguish business conflict `409` from missing permission `403`.

### Suggested Grading Rubric

- **25%:** proper choice of URIs, methods, statuses, and response headers.
- **25%:** PUT replacement, PATCH partial update, and business-correct DELETE.
- **20%:** idempotency, ETag/`If-Match`, zero lost updates.
- **20%:** tests for happy paths, errors, retries, and race conditions.
- **10%:** reproducible documentation, OpenAPI, and security requirements.

**Deliverables:** API source code, OpenAPI specification, integration tests with isolated fixtures, and an HTTP script reproducing the POST → PUT → PATCH → DELETE sequence. Learners pass when they demonstrate via requests, responses, and final state that **each method produces the exact effect defined by the chosen contract**, even under retries, stale ETags, and business conflicts.
