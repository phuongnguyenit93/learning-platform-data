# Capstone Project on a Modern JDK Using Still-Applicable Java 8 Techniques

**Topic:** Java 8 → Practice → Capstone project on a modern JDK using still-applicable Java 8 techniques.

This lesson builds a small task management application (Task Board) combining Java 8 techniques into a well-structured program: an immutable data model, input validation, lookup repository, date handling, filtering and aggregation, multi-criteria sorting, possibly-absent searches, and running independent reports asynchronously.

The goal is to use Java 8 APIs that remain valuable in modern applications, then compile with a modern JDK targeting the Java 8 API level. This approach is useful when a system must run across multiple runtimes or is upgrading its JDK without yet raising the application's language/API baseline.

## 1. Choosing the Right JDK and Compatibility Level

As of **2026-11-06**, Oracle's JDK download page lists:

- **JDK 27** as the latest feature release.
- **JDK 25** as the latest Long-Term Support (LTS) release.

Feature releases receive new improvements on a regular release cadence; LTS releases fit organizations needing a long-term support baseline. Production runtime selection also depends on vendor support policies, operating systems, libraries, and organizational standards.

The application in this lesson uses only APIs available since Java 8, so it can:

- Compile directly with JDK 8.
- Or use a newer JDK with `javac --release 8` to verify Java 8 source, bytecode, and API surface compatibility.

**Actual test environment used for this lesson:** Azul OpenJDK 24.0.2. The program compiled cleanly with `javac --release 8`, ran on JDK 24.0.2, and `javap` confirmed bytecode `major version: 52` (Java 8). This lesson does not claim to have run the program on JDK 27 or a JDK 8 runtime.

Key distinctions:

| Concept | Meaning |
|---|---|
| JDK used to compile | The compiler and toolchain running, e.g., JDK 24 or 27 |
| `--release 8` | Constrains language, bytecode, and APIs to Java 8 |
| Bytecode major version 52 | Class file targeting Java 8 |
| Runtime running the program | Actual JVM loading class files; in this test run, JDK 24.0.2 |
| Current JDK | Latest version at lookup time; not synonymous with the JDK installed locally |

**Never use `-source 8 -target 8` alone instead of `--release 8` when compiling on a newer JDK.** Those two flags do not restrict the platform APIs visible to the compiler; you can accidentally call a method introduced in Java 9+ and produce a Java 8 class file that fails on Java 8. `--release` enforces API bounds as well.

On JDK 8, the compiler does not have `--release`; invoke the JDK 8 compiler directly to preserve the API baseline.

## 2. Practice Problem

Task Board manages engineering tasks. Each task has:

- Task ID.
- Title.
- Owning team: `PLATFORM`, `WEB`, `QA`.
- Status: `TODO`, `IN_PROGRESS`, `DONE`.
- Priority: `HIGH`, `MEDIUM`, `LOW`.
- Due date.
- Estimated duration in minutes.

The application must:

1. Validate required fields and non-negative estimates.
2. Reject duplicate task IDs.
3. Look up a task by ID and represent the not-found case.
4. Identify active, overdue, and upcoming tasks.
5. Count tasks by status.
6. Sum remaining estimated minutes by team.
7. Filter high-priority tasks that are not yet done.
8. Sort overdue tasks by priority, due date, and ID.
9. Run two independent reports with `CompletableFuture`.
10. Shut down the executor cleanly and verify results with assertions.

Demo data is pinned to **2025-03-10** so stdout is always reproducible. In a real application, today's date comes from `Clock.systemDefaultZone()` or a `Clock` configured to the business time zone.

## 3. Java 8 Techniques Combined

| Technique | Where Used | Value in Application |
|---|---|---|
| Lambdas and method references | `Predicate`, `Stream`, `Comparator` | Express filtering/transformation rules concisely |
| Functional interfaces | `Predicate<Task>` | Compose conditions with `and` |
| Interface default methods | `TaskView.isActive()` | Share default behavior |
| Interface static methods | `TaskView.hasText()` | Place helpers directly on the abstraction |
| Immutable class | `Task` | Safe to read concurrently across reports |
| `Map.putIfAbsent` | Repository | Detect duplicate IDs |
| `Optional` | `findById`, search outcomes | Represent absence explicitly |
| `java.time` | `LocalDate`, `Clock` | Handle due dates and deterministic time tests |
| Stream API | Filter, group, sort | Derive multiple reports from one source |
| Collectors | `groupingBy`, `counting`, `summingInt` | Aggregate metrics by group |
| `Comparator` | Multi-criteria ordering | Deterministic sorting with tie-breakers |
| `CompletableFuture` | Running independent reports | Combine asynchronous results |
| `ExecutorService` | Managing worker threads | Control executor lifecycle and resource cleanup |

All APIs used in the main program belong to Java 8. It avoids `record`, `var`, `List.of`, `Stream.toList`, `Optional.stream`, switch expressions, and `ExecutorService.close()`.

## 4. Overall Processing Flow

~~~text
Input tasks
    |
    v
Validate Task objects
    |
    v
TaskRepository
  - index by ID
  - reject duplicate IDs
  - expose Optional lookup
    |
    v
Immutable task snapshot
    |
    +------------------------------+
    |                              |
    v                              v
Count by status              Find overdue tasks
(groupingBy + counting)      (filter + sorted)
    |                              |
    +---------------+--------------+
                    |
                    v
             CompletableFuture
               allOf(...).join()
                    |
                    v
             Combine report output

Other synchronous views:
  - active minutes by team
  - next upcoming task
  - urgent active count
~~~

Reports only read the same immutable task list. No thread mutates the collection while a Stream traverses it, so no synchronization is needed for report data.

## 5. Data Model and Java 8 Interfaces

### 5.1. Default methods and static methods

Java 8 lets interfaces define `default` methods and `static` methods.

~~~java
interface TaskView {
    String getId();
    Status getStatus();

    default boolean isActive() {
        return getStatus() != Status.DONE;
    }

    static boolean hasText(String value) {
        return value != null && !value.trim().isEmpty();
    }
}
~~~

- `isActive()` is default behavior. Implementing classes can use it directly or override it for custom rules.
- `hasText()` is a static method on the interface, invoked as `TaskView.hasText(...)`; static methods are not inherited like default methods.
- The interface still declares abstract methods that implementations must provide.

Use default methods when behavior applies generally across implementations. Never turn an interface into a dumping ground for helpers unrelated to the abstraction.

### 5.2. Why is `Task` immutable?

`Task` has `private final` fields, a validating constructor, and no setters. Every field type is immutable or an enum: `String`, `LocalDate`, enums, and `int`.

Once created, a `Task` never changes state. To change status, the application constructs a new `Task` with the updated data. This helps:

- Make code easier to read and test.
- Reduce bugs when multiple reports read concurrently.
- Prevent mutating objects mid-Stream traversal.
- Share data safely across an executor.

Immutable objects alone do not make an entire program thread-safe; collections and other resources still need clear ownership and lifecycles.

### 5.3. Constructor validation

Validation checks:

- `id` and `title` must not be `null`, empty, or blank.
- `team`, `status`, `priority`, and `dueDate` must not be `null`.
- `estimateMinutes` must not be negative.

This enforces intrinsic invariants of the domain model. Cross-entity or policy rules like "cannot complete a task after release date" belong in an appropriate service/domain policy rather than crammed into the constructor.

## 6. Repository and `Optional`

The repository indexes tasks by ID:

~~~java
Map<String, Task> index = new LinkedHashMap<String, Task>();

for (Task task : tasks) {
    Task previous = index.putIfAbsent(task.getId(), task);
    if (previous != null) {
        throw new IllegalArgumentException("duplicate task id");
    }
}
~~~

`putIfAbsent` has been on `Map` since Java 8. It inserts the mapping only if the key has no existing value. For this repository, duplicate IDs are a data error, so construction fails immediately.

Lookup returns:

~~~java
Optional<Task> findById(String id) {
    return Optional.ofNullable(byId.get(id));
}
~~~

`Optional<Task>` signals explicitly that the result may be absent. Callers handle it with `map`, `orElse`, `orElseGet`, `ifPresent`, or `orElseThrow`.

~~~java
String title = repository.findById("T-999")
        .map(Task::getTitle)
        .orElse("not found");
~~~

Never return `null` from a method designed to return `Optional`. Never use `Optional` for every field in an entity; it fits best as the return type of lookup APIs.

## 7. Due Dates and `Clock`

Use `LocalDate` for due dates because the domain cares only about calendar dates, not an absolute instant with an offset.

~~~java
LocalDate dueDate = LocalDate.of(2025, 3, 10);
~~~

Do not scatter `LocalDate.now()` calls throughout business logic. Inject `Clock`:

~~~java
final class TaskReports {
    private final Clock clock;

    TaskReports(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    LocalDate today() {
        return LocalDate.now(clock);
    }
}
~~~

Production can pass:

~~~java
Clock.systemDefaultZone()
~~~

Tests can pass:

~~~java
Clock.fixed(
        LocalDate.of(2025, 3, 10)
                .atStartOfDay(ZoneOffset.UTC).toInstant(),
        ZoneOffset.UTC)
~~~

A fixed clock makes "overdue", "due today", and "upcoming" conditions deterministic. Tests no longer depend on the machine's system date.

**Timezone note:** `LocalDate` has no time zone. When business logic defines "today" in a specific region like `Asia/Ho_Chi_Minh`, pick the zone explicitly where `Instant` converts to `LocalDate`. Never let the server's default time zone choose the business date accidentally.

## 8. Lambdas, `Predicate`, and Method References

The active-urgent condition is expressed with `Predicate<Task>`:

~~~java
Predicate<Task> urgentActive = Task::isActive;
urgentActive = urgentActive.and(
        task -> task.getPriority() == Priority.HIGH);

long urgentCount = tasks.stream()
        .filter(urgentActive)
        .count();
~~~

- `Task::isActive` is a method reference.
- The lambda checks priority.
- `Predicate.and` combines both conditions with logical AND.
- `filter` keeps only tasks matching both conditions.

Other common functional interfaces:

| Interface | Input | Output | Use Case |
|---|---|---|---|
| `Predicate<T>` | `T` | `boolean` | Filter condition |
| `Function<T,R>` | `T` | `R` | Transformation |
| `Consumer<T>` | `T` | `void` | Side-effecting action |
| `Supplier<T>` | None | `T` | Value provider |
| `UnaryOperator<T>` | `T` | `T` | Same-type transformation |
| `BiFunction<T,U,R>` | `T`, `U` | `R` | Combine two inputs |

Prefer method references when they clarify intent; use lambdas when multi-step logic or multiple parameters are needed.

## 9. Streams and Collectors in Reports

### 9.1. Counting tasks by status

~~~java
Map<Status, Long> countByStatus =
        tasks.stream().collect(Collectors.groupingBy(
                Task::getStatus,
                () -> new EnumMap<Status, Long>(Status.class),
                Collectors.counting()));
~~~

- `groupingBy` groups by status.
- `EnumMap` fits enum keys and preserves enum declaration order.
- `counting` returns `Long`.

### 9.2. Total estimated minutes by team

~~~java
Map<Team, Integer> activeMinutesByTeam =
        tasks.stream()
                .filter(Task::isActive)
                .collect(Collectors.groupingBy(
                        Task::getTeam,
                        () -> new EnumMap<Team, Integer>(Team.class),
                        Collectors.summingInt(
                                Task::getEstimateMinutes)));
~~~

The report includes only tasks not yet `DONE`. If total minutes could exceed `int`, use `summingLong` and type `Long`.

### 9.3. Filtering overdue tasks

~~~java
LocalDate asOf = today();

List<Task> overdue = tasks.stream()
        .filter(task -> task.isOverdue(asOf))
        .sorted(order)
        .collect(Collectors.toList());
~~~

Capture `asOf` once before the pipeline so the entire report uses the same date. Querying the clock per element could apply two different dates if a pipeline runs across midnight.

### 9.4. Multi-criteria `Comparator`

Sorting rules for overdue tasks:

1. Priority `HIGH` before `MEDIUM`, `MEDIUM` before `LOW`.
2. Equal priority: earlier due date first.
3. Equal due date: ascending ID.

~~~java
Comparator<Task> order = Comparator
        .comparingInt((Task task) -> task.getPriority().getRank())
        .thenComparing(Task::getDueDate)
        .thenComparing(Task::getId);
~~~

`Priority` uses an explicit `rank` instead of `ordinal()`. Enum declaration order can change during edits; an explicit business rank makes intent clear.

Adding a tie-breaker stabilizes report ordering. Without it, tasks tied on priority and date would fall back to source encounter order.

### 9.5. Next upcoming task

~~~java
Optional<Task> nextUpcoming = tasks.stream()
        .filter(Task::isActive)
        .filter(task -> !task.getDueDate().isBefore(asOf))
        .min(Comparator.comparing(Task::getDueDate)
                .thenComparingInt(
                        task -> task.getPriority().getRank())
                .thenComparing(Task::getId));
~~~

The report excludes overdue tasks, then picks the earliest due date among active tasks. On equal dates, higher priority ranks first.

`min` returns `Optional<Task>` because no matching task may remain.

## 10. `CompletableFuture` and `ExecutorService`

Two independent reports—status counts and overdue tasks—can run concurrently.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

try {
    CompletableFuture<Map<Status, Long>> countsFuture =
            CompletableFuture.supplyAsync(
                    () -> reports.countByStatus(tasks),
                    executor);

    CompletableFuture<String> overdueFuture =
            CompletableFuture.supplyAsync(
                    () -> reports.overdue(tasks),
                    executor)
                    .thenApply(TaskBoardDemo::ids);

    CompletableFuture.allOf(
            countsFuture, overdueFuture).join();

    Map<Status, Long> counts = countsFuture.join();
    String overdueIds = overdueFuture.join();
} finally {
    shutdown(executor);
}
~~~

### 10.1. Why pass an `Executor` explicitly?

The `supplyAsync(supplier)` overload without an executor uses the default asynchronous execution facility, usually `ForkJoinPool.commonPool()`.

Using `supplyAsync(supplier, executor)` lets the application:

- Control thread counts.
- Isolate reporting workloads from the common pool.
- Manage executor lifecycle.
- Tune separate pools for I/O vs. CPU tasks as the application scales.

This example uses two threads for two independent reports. Production pool sizing must reflect actual workload, I/O wait, CPU, and resource limits.

### 10.2. `allOf` and `join`

`CompletableFuture.allOf(...)` creates a future that completes once all input futures complete. It does not return a typed list of results itself; after `allOf` finishes, read each future via `join()`.

`join()` declares no checked exceptions; if a stage fails, it throws `CompletionException`. If handling `InterruptedException`, `ExecutionException`, or timeouts via checked exceptions is required, use `get()` or `get(timeout, unit)`.

### 10.3. Non-async and async continuations

- `thenApply(...)` may run on the thread that completed the previous stage or the thread invoking composition.
- `thenApplyAsync(...)` uses the default asynchronous execution facility.
- `thenApplyAsync(..., executor)` runs on the supplied executor.

Never assume every callback runs on a separate thread. Choose async vs. non-async based on work cost and latency, not method name.

### 10.4. Shutting down the executor

`shutdown()` stops accepting new tasks while letting submitted tasks finish. `awaitTermination` waits for completion. If it times out, `shutdownNow()` requests cancellation of running tasks and returns queued ones; this is best effort and does not guarantee instant termination.

On interruption, call `shutdownNow()` and restore the interrupt flag via `Thread.currentThread().interrupt()`.

In Java 8 code, do not write `try (ExecutorService executor = ...)`: `ExecutorService` became `AutoCloseable` only in Java 19. Use explicit `shutdown`/`awaitTermination` to preserve Java 8 compatibility.

## 11. Complete Program: `TaskBoardDemo.java`

The program below is self-contained, uses Java 8 APIs, and compiles on modern JDKs with `--release 8`.

Save as **`TaskBoardDemo.java`**:

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class TaskBoardDemo {
    enum Status { TODO, IN_PROGRESS, DONE }
    enum Team { PLATFORM, WEB, QA }

    enum Priority {
        HIGH(1), MEDIUM(2), LOW(3);

        private final int rank;

        Priority(int rank) {
            this.rank = rank;
        }

        int getRank() {
            return rank;
        }
    }

    interface TaskView {
        String getId();
        Status getStatus();

        default boolean isActive() {
            return getStatus() != Status.DONE;
        }

        static boolean hasText(String value) {
            return value != null && !value.trim().isEmpty();
        }
    }

    static final class Task implements TaskView {
        private final String id;
        private final String title;
        private final Team team;
        private final Status status;
        private final Priority priority;
        private final LocalDate dueDate;
        private final int estimateMinutes;

        Task(String id, String title, Team team, Status status,
             Priority priority, LocalDate dueDate,
             int estimateMinutes) {

            if (!TaskView.hasText(id) || !TaskView.hasText(title)) {
                throw new IllegalArgumentException(
                        "id and title are required");
            }

            if (estimateMinutes < 0) {
                throw new IllegalArgumentException(
                        "estimateMinutes must not be negative");
            }

            this.id = id;
            this.title = title;
            this.team = Objects.requireNonNull(team, "team");
            this.status = Objects.requireNonNull(status, "status");
            this.priority = Objects.requireNonNull(priority, "priority");
            this.dueDate = Objects.requireNonNull(dueDate, "dueDate");
            this.estimateMinutes = estimateMinutes;
        }

        public String getId() {
            return id;
        }

        public String getTitle() {
            return title;
        }

        public Team getTeam() {
            return team;
        }

        public Status getStatus() {
            return status;
        }

        public Priority getPriority() {
            return priority;
        }

        public LocalDate getDueDate() {
            return dueDate;
        }

        public int getEstimateMinutes() {
            return estimateMinutes;
        }

        boolean isOverdue(LocalDate asOf) {
            return isActive() && dueDate.isBefore(asOf);
        }
    }

    static final class TaskRepository {
        private final Map<String, Task> byId;

        TaskRepository(List<Task> tasks) {
            Map<String, Task> index =
                    new java.util.LinkedHashMap<String, Task>();

            for (Task task : tasks) {
                Task previous = index.putIfAbsent(
                        task.getId(), task);

                if (previous != null) {
                    throw new IllegalArgumentException(
                            "duplicate task id: " + task.getId());
                }
            }

            this.byId = Collections.unmodifiableMap(index);
        }

        Optional<Task> findById(String id) {
            return Optional.ofNullable(byId.get(id));
        }

        List<Task> findAll() {
            return new ArrayList<Task>(byId.values());
        }
    }

    static final class TaskReports {
        private final Clock clock;

        TaskReports(Clock clock) {
            this.clock = Objects.requireNonNull(clock);
        }

        LocalDate today() {
            return LocalDate.now(clock);
        }

        Map<Status, Long> countByStatus(List<Task> tasks) {
            return tasks.stream().collect(Collectors.groupingBy(
                    Task::getStatus,
                    () -> new EnumMap<Status, Long>(Status.class),
                    Collectors.counting()));
        }

        Map<Team, Integer> activeMinutesByTeam(List<Task> tasks) {
            return tasks.stream()
                    .filter(Task::isActive)
                    .collect(Collectors.groupingBy(
                            Task::getTeam,
                            () -> new EnumMap<Team, Integer>(Team.class),
                            Collectors.summingInt(
                                    Task::getEstimateMinutes)));
        }

        List<Task> overdue(List<Task> tasks) {
            LocalDate asOf = today();

            Comparator<Task> order = Comparator
                    .comparingInt((Task task) ->
                            task.getPriority().getRank())
                    .thenComparing(Task::getDueDate)
                    .thenComparing(Task::getId);

            return tasks.stream()
                    .filter(task -> task.isOverdue(asOf))
                    .sorted(order)
                    .collect(Collectors.toList());
        }

        Optional<Task> nextUpcoming(List<Task> tasks) {
            LocalDate asOf = today();

            Comparator<Task> order = Comparator
                    .comparing(Task::getDueDate)
                    .thenComparingInt(task ->
                            task.getPriority().getRank())
                    .thenComparing(Task::getId);

            return tasks.stream()
                    .filter(Task::isActive)
                    .filter(task ->
                            !task.getDueDate().isBefore(asOf))
                    .min(order);
        }
    }

    private static String ids(List<Task> tasks) {
        return tasks.stream()
                .map(Task::getId)
                .collect(Collectors.joining(","));
    }

    private static void check(
            boolean condition, String message) {

        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(
                    5, TimeUnit.SECONDS)) {

                executor.shutdownNow();
                executor.awaitTermination(
                        5, TimeUnit.SECONDS);
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        LocalDate today = LocalDate.of(2025, 3, 10);

        List<Task> seed = Arrays.asList(
            new Task("T-101", "Add OAuth callback",
                Team.PLATFORM, Status.IN_PROGRESS, Priority.HIGH,
                LocalDate.of(2025, 3, 8), 90),

            new Task("T-102", "Refresh landing page",
                Team.WEB, Status.TODO, Priority.MEDIUM,
                LocalDate.of(2025, 3, 12), 120),

            new Task("T-103", "Write API contract tests",
                Team.QA, Status.TODO, Priority.HIGH,
                LocalDate.of(2025, 3, 9), 60),

            new Task("T-104", "Upgrade build plugin",
                Team.PLATFORM, Status.DONE, Priority.MEDIUM,
                LocalDate.of(2025, 3, 6), 45),

            new Task("T-105", "Review accessibility",
                Team.WEB, Status.IN_PROGRESS, Priority.LOW,
                LocalDate.of(2025, 3, 10), 30),

            new Task("T-106", "Document rollback",
                Team.PLATFORM, Status.TODO, Priority.MEDIUM,
                LocalDate.of(2025, 3, 15), 40),

            new Task("T-107", "Investigate flaky test",
                Team.QA, Status.TODO, Priority.HIGH,
                LocalDate.of(2025, 3, 10), 50)
        );

        TaskRepository repository = new TaskRepository(seed);

        List<Task> tasks = Collections.unmodifiableList(
                repository.findAll());

        TaskReports reports = new TaskReports(
                Clock.fixed(
                    today.atStartOfDay(ZoneOffset.UTC).toInstant(),
                    ZoneOffset.UTC));

        Predicate<Task> urgentActive = Task::isActive;

        urgentActive = urgentActive.and(
                task -> task.getPriority() == Priority.HIGH);

        long urgentCount = tasks.stream()
                .filter(urgentActive)
                .count();

        ExecutorService executor =
                Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Map<Status, Long>> countsFuture =
                    CompletableFuture.supplyAsync(
                            () -> reports.countByStatus(tasks),
                            executor);

            CompletableFuture<String> overdueFuture =
                    CompletableFuture.supplyAsync(
                            () -> reports.overdue(tasks),
                            executor)
                    .thenApply(TaskBoardDemo::ids);

            CompletableFuture.allOf(
                    countsFuture, overdueFuture).join();

            Optional<Task> nextUpcoming =
                    reports.nextUpcoming(tasks);

            Map<Status, Long> counts = countsFuture.join();

            Map<Team, Integer> minutes =
                    reports.activeMinutesByTeam(tasks);

            String overdueIds = overdueFuture.join();

            String nextId = nextUpcoming
                    .map(Task::getId)
                    .orElse("none");

            check(tasks.size() == 7, "task count");

            check(counts.get(Status.TODO) == 4L
                    && counts.get(Status.IN_PROGRESS) == 2L
                    && counts.get(Status.DONE) == 1L,
                    "status counts");

            check(minutes.get(Team.PLATFORM) == 130
                    && minutes.get(Team.WEB) == 150
                    && minutes.get(Team.QA) == 110,
                    "team estimates");

            check("T-101,T-103".equals(overdueIds),
                    "overdue order");

            check("T-107".equals(nextId),
                    "next upcoming task");

            check(urgentCount == 3L,
                    "urgent active count");

            check(!repository.findById("T-999").isPresent(),
                    "missing lookup");

            check(repository.findById("T-101").isPresent(),
                    "existing lookup");

            try {
                new TaskRepository(
                        Arrays.asList(seed.get(0), seed.get(0)));

                throw new AssertionError(
                        "duplicate ID was accepted");

            } catch (IllegalArgumentException expected) {
                // Duplicate IDs are rejected at the repository boundary.
            }

            System.out.println("asOf=" + reports.today());
            System.out.println("taskCount=" + tasks.size());
            System.out.println("countsByStatus=" + counts);
            System.out.println("activeMinutesByTeam=" + minutes);
            System.out.println("overdue=" + overdueIds);
            System.out.println("nextUpcoming=" + nextId);
            System.out.println("urgentActiveCount=" + urgentCount);
            System.out.println("findMissing="
                    + repository.findById("T-999")
                            .map(Task::getTitle)
                            .orElse("not found"));
            System.out.println("checks=PASS");

        } finally {
            shutdown(executor);
        }
    }
}
~~~

## 12. Compile and Run

### 12.1. On JDK 8

Place the file in your working directory and run:

~~~bash
javac -encoding UTF-8 TaskBoardDemo.java
java TaskBoardDemo
~~~

### 12.2. On a newer JDK while preserving Java 8 APIs

~~~bash
javac --release 8 -Xlint:all,-options -encoding UTF-8 TaskBoardDemo.java
java TaskBoardDemo
~~~

`--release 8` is used on JDK 9 and later. On JDK 8, omit `--release` and `-Xlint:all,-options`.

Inspect the class file:

~~~bash
javap -verbose TaskBoardDemo
~~~

Look for the line:

~~~text
major version: 52
~~~

Major version 52 confirms class files targeting Java 8. When running on a newer JDK, the newer JVM supports older class files under backward compatibility.

## 13. Verified Execution Output

Stdout from JDK 24.0.2 after compiling with `--release 8`:

~~~text
asOf=2025-03-10
taskCount=7
countsByStatus={TODO=4, IN_PROGRESS=2, DONE=1}
activeMinutesByTeam={PLATFORM=130, WEB=150, QA=110}
overdue=T-101,T-103
nextUpcoming=T-107
urgentActiveCount=3
findMissing=not found
checks=PASS
~~~

Explanation:

- There are 7 tasks in the repository.
- Statuses: 4 `TODO`, 2 `IN_PROGRESS`, 1 `DONE`.
- Active task estimates: `PLATFORM` 130 minutes, `WEB` 150 minutes, `QA` 110 minutes.
- `T-101` and `T-103` are overdue, both `HIGH` priority; `T-101` has an earlier due date so it comes first.
- The next upcoming task is `T-107`; among two tasks due today, priority compares first, so `HIGH` precedes `LOW`.
- There are 3 tasks that are both active and `HIGH`.
- Looking up `T-999` returns absent and renders as `"not found"`.
- The repository rejects duplicate IDs; all assertions pass.

## 14. Why Does This Design Suit Real-World Applications?

### 14.1. Separating domain, repository, and reports

- `Task` holds data and invariants.
- `TaskRepository` owns lookups and ID uniqueness.
- `TaskReports` owns read queries and aggregations.
- `main` only wires dependencies and renders output.

This separation lets you swap the data source without rewriting report logic. For example, the repository can later read from a database while `TaskReports` continues taking `List<Task>` or an equivalent abstraction.

### 14.2. Avoiding mutable shared state in pipelines

Reports do not modify `tasks`, `Task` is immutable, and collectors allocate their own output containers. When running two reports on an executor, they never concurrently write into a shared `HashMap` or `ArrayList`.

If a shared cache is added later, define explicit ownership, concurrency policy, and invalidation rules.

### 14.3. Using `Clock` to test date logic

Instead of static-mocking `LocalDate.now()`, inject `Clock`. That is the idiomatic `java.time` way to test and lets the same test suite run across multiple dates.

### 14.4. Using `Comparator` with tie-breakers

Sort order is part of a report's contract. Sorting solely by priority without a tie-breaker leaves tied tasks in source order. For top-N APIs or snapshot reports, define a complete ordering.

### 14.5. Scoping `CompletableFuture` properly

The two reports are independent read operations suited to parallel execution. When a task depends on an earlier result, use `thenCompose` or `thenApply`. Never spawn a new thread pool per task or per request without lifecycle management.

If an application performs only a few tiny calculations, sequential execution can be simpler and faster due to zero scheduling overhead.

## 15. Distinguishing Java 8 APIs from Later Additions

The modern features below are useful on newer JDKs yet **not part of the Java 8 baseline**:

| API / Feature | Since | Alternative / Meaning |
|---|---:|---|
| `var` for local variables | Java 10 | Local variable type inference |
| `List.of`, `Map.of`, `Set.of` | Java 9 | Unmodifiable collection factories |
| `Optional.stream()` | Java 9 | Convert `Optional` to a 0/1-element Stream |
| `Stream.takeWhile`/`dropWhile` | Java 9 | Slice/drop prefix by `Predicate` |
| `Collectors.filtering`/`flatMapping` | Java 9 | Downstream collectors |
| `Collectors.toUnmodifiableList` | Java 10 | Collector producing an unmodifiable `List` |
| `record` | Java 16 | Concise data carrier classes |
| `Stream.toList()` | Java 16 | Unmodifiable `List` result |
| `mapMulti` | Java 16 | Alternative way to flatten elements in a Stream |
| `ExecutorService` implements `AutoCloseable` | Java 19 | Enables `try-with-resources` |
| Pattern matching for `instanceof` | Java 16 | Simplifies type checks and casts |
| Switch expressions | Java 14 | Switch returning a value |
| Text blocks | Java 15 | Multi-line string literals |

There is no reason to avoid newer APIs once a project raises its baseline. Simply **avoid calling APIs newer than the baseline** while the program must run on Java 8. When upgrading runtimes, adopt batches of beneficial APIs deliberately and verify dependencies and tests.

For example, on Java 16+ you can write:

~~~java
List<String> ids = tasks.stream()
        .map(Task::getId)
        .toList();
~~~

Whereas on Java 8 you must write:

~~~java
List<String> ids = tasks.stream()
        .map(Task::getId)
        .collect(Collectors.toList());
~~~

`Stream.toList()` and `Collectors.toList()` do not provide identical mutability guarantees. Never change method names blindly while ignoring the returned collection's contract.

## 16. Common Mistakes When Combining Java 8 Techniques

1. **Scattering `LocalDate.now()` in business logic.** Hard to test and can shift dates mid-pipeline; inject `Clock` and capture one date per report.
2. **Using `Date`/`Calendar` for new date logic.** Prefer `java.time`; convert with legacy APIs only at interop boundaries.
3. **Returning `null` from repositories.** Use `Optional` when "not found" is a valid outcome.
4. **Calling `Optional.get()` unchecked.** Use `orElse`, `orElseGet`, `orElseThrow`, `ifPresent`, or `map`.
5. **Using `Optional` as a field for every property.** Usually keep `Optional` on lookup return types where absence is possible.
6. **Using `ordinal()` as a business priority code.** Enum order can change during edits; explicit ranks express policy clearly.
7. **`Comparator` missing a tie-breaker.** Top-N results can become irreproducible.
8. **`Comparator` subtracting numbers.** Can overflow; use `comparingInt`, `comparingLong`, or `comparing`.
9. **Treating `Stream` like a `Collection`.** Streams are single-use pipelines consumed by terminal operations.
10. **Reusing the same `Stream`.** Create a fresh stream from the source for each report.
11. **Mutating the source collection inside `filter` or `map`.** Avoid structural modification while a pipeline traverses it.
12. **Using side effects in `forEach` to populate a `Map`/`List`.** Prefer collectors.
13. **Assuming `groupingBy` returns a specific ordered `Map`.** Supply a map factory when order is part of the contract.
14. **Using `toMap` without handling duplicate keys.** Choose a merge function or reject duplicates per business rules.
15. **Running parallel by default assuming it is always faster.** Measure workloads; split/combine cost can outweigh gains.
16. **Sharing mutable lists/maps across `CompletableFuture`s.** Use immutable inputs or appropriate concurrent structures.
17. **Calling `supplyAsync` without considering the executor.** The default overload uses the common pool; blocking work can starve other tasks.
18. **Forgetting to shut down `ExecutorService`.** Use `shutdown`, `awaitTermination`, and `shutdownNow` per policy.
19. **Mistaking `shutdownNow()` for an instant stop guarantee.** It only attempts interruption; tasks must cooperate with interruption.
20. **Using `Stream.toList()` in a Java 8 baseline.** Added in Java 16.
21. **Using `record` in Java 8.** `record` was finalized in Java 16.
22. **Using `var` in Java 8 source.** Local variable type inference arrived in Java 10.
23. **Using `try-with-resources` on `ExecutorService` in Java 8.** It implemented `AutoCloseable` starting in Java 19.
24. **Running parallel streams by default.** Measure workloads and evaluate split/combine costs first.
25. **Using `ordinal()` as business priority rank.** Enum declaration order can shift; explicit rank expresses policy clearly.

## 17. Recommended Test Matrix

| Case | Data | Expected Outcome |
|---|---|---|
| Valid ID | `"T-200"` | `Task` created |
| Null/blank ID | `null`, `""`, `"   "` | Constructor rejects |
| Blank title | `" "` | Constructor rejects |
| Negative estimate | `-1` | Constructor rejects |
| Due today | `dueDate = today` | Not overdue |
| Due before today | `dueDate < today`, active task | Overdue |
| `DONE` task past due date | `status DONE` | Not counted as overdue |
| Missing task ID | `T-999` | `Optional` empty |
| Present task ID | `T-101` | `Optional` present |
| Duplicate ID | Two tasks with same ID | Repository rejects |
| No tasks | Empty list | Count 0, `Optional` empty |
| No active tasks | All `DONE` | Active minutes sum to 0 |
| Two tasks with same priority | Different `dueDate` | Earlier date comes first |
| Two tasks with same `dueDate` | Different priority | Lower priority rank comes first |
| Two tasks with same date/priority | Different ID | Ascending ID comes first |
| `CompletableFuture` failure | Supplier throws exception | `allOf`/`join` completes exceptionally |
| Executor shutdown | No queued tasks | Executor terminates |
| Interrupted shutdown | Waiting thread interrupted | Shutdown requested and interrupt flag preserved |

In real applications, split unit tests across `Task`, repository, and `TaskReports`; test `CompletableFuture` separately with a small executor and bounded timeouts. Never use `Thread.sleep` to synchronize tests when latches or futures work.

## 18. Ways to Extend the Lab

Once the baseline runs cleanly, you can extend it incrementally:

1. Add a `TaskService` grouping create, status transition, and lookup use cases.
2. Extract a `TaskRepository` interface with file- or database-backed implementations.
3. Add filters by team, status, priority, and date range.
4. Add completion-percentage metrics using `LongSummaryStatistics` or appropriate calculations.
5. Add status history with `Instant` to record absolute timestamps.
6. Add per-user time zones when displaying deadlines.
7. Add CSV export using `Files.newBufferedWriter` with proper CSV encoding and escaping.
8. Add pagination for large datasets rather than collecting everything into memory.
9. Add separate executors for I/O and CPU if distinct workloads arise.
10. Add timeouts, retries, and error recovery at external service boundaries; never retry all errors blindly.
11. Add logging/metrics at service boundaries without logging sensitive payloads.
12. Raise the baseline to Java 25 LTS when dependencies and deployment are ready; consider newer feature releases if the organization maintains a regular upgrade cadence.

Do not bolt a database, HTTP client, framework, or message broker onto the basic lab just to increase API count. Keep every extension tied to a concrete business requirement and a way to test it.

## 19. Completion Checklist

- [ ] Target JDK runtime and Java API baseline chosen explicitly.
- [ ] `--release 8` used when compiling with JDK 9+.
- [ ] Bytecode major version 52 verified.
- [ ] Domain model enforces invariants with immutable fields.
- [ ] Repository rejects duplicate keys.
- [ ] Absent lookups return `Optional`.
- [ ] Dates use `java.time`.
- [ ] `Clock` injected for deterministic date tests.
- [ ] Lambdas/`Predicate`s express business rules.
- [ ] Streams never modify the source collection.
- [ ] Collectors match result types.
- [ ] `Comparator`s include tie-breakers.
- [ ] `CompletableFuture` uses an appropriate executor.
- [ ] Exceptional completions handled at boundaries.
- [ ] Executor shut down and awaited cleanly.
- [ ] Empty inputs, duplicate IDs, and boundary dates tested.
- [ ] No post-Java 8 APIs in baseline code.
- [ ] Actual JDK used to compile and run is documented.

## 20. Self-Practice Exercises

### Exercise 1 — Add a team filter

Write a method accepting a `Team` and returning active tasks for that team. Use `filter` and method references/lambdas.

### Exercise 2 — Priority breakdown report

Use `groupingBy(Task::getPriority, counting())`. Choose `EnumMap` for enum ordering.

### Exercise 3 — Top 3 upcoming tasks

Filter active non-overdue tasks, sort by ascending `dueDate`, ascending priority rank, ascending ID, then `limit(3)`.

### Exercise 4 — Find task by ID

Return `Optional<Task>`. Test both present and missing IDs without returning `null`.

### Exercise 5 — `Clock` test

Run the same task list against two different `Clock.fixed` instances. Observe a task move from upcoming to overdue without modifying the task data.

### Exercise 6 — Duplicate IDs

Try building a repository from two tasks with the same ID. Verify the constructor throws `IllegalArgumentException`.

### Exercise 7 — `CompletableFuture` compose

Write a method that looks up a task and then calls an async service for task details. Use `thenCompose` to avoid `CompletableFuture<CompletableFuture<T>>`.

### Exercise 8 — Error recovery

Add a report that can fail. Try `exceptionally` to supply a meaningful fallback while recording the failure; never use fallbacks to hide critical data corruption.

### Exercise 9 — Executor policy

Test a 1-thread pool and a 2-thread pool. Measure duration and confirm results remain identical. Never conclude a larger pool is always faster from a tiny dataset.

### Exercise 10 — Runtime upgrade

Compile the program on a modern JDK with `--release 8`, then remove `--release` and deliberately raise the API baseline. Document which APIs were added and how the minimum runtime changed.

## 21. Review Questions and Answers

**1. Why use Java 8 APIs on a modern JDK?** — To leverage modern compilers/runtimes while keeping compatibility with a Java 8 API baseline.

**2. What roles do JDK 27 and JDK 25 have at the time of writing?** — JDK 27 is the latest feature release; JDK 25 is the latest LTS per Oracle's JDK downloads page on 2026-11-06.

**3. How does `--release 8` differ from `-source 8 -target 8`?** — It also restricts the platform APIs the compiler allows.

**4. Which Java version corresponds to class file major version 52?** — Java 8.

**5. Why is `Task` immutable?** — Makes sharing across reports safe and prevents mid-processing state mutation.

**6. What are interface default methods for?** — Providing default implementations for instance methods.

**7. How are interface static methods called?** — Using the interface name, e.g. `TaskView.hasText`.

**8. What does `Predicate.and` do?** — Combines two conditions; both must be `true`.

**9. Where does `Optional` fit best?** — Return types of operations that may find no value.

**10. Why use `Clock`?** — Allows injecting time and testing dates/times deterministically.

**11. Does `LocalDate` carry a time zone?** — No; it represents only a calendar date.

**12. What does `groupingBy` do?** — Groups elements by a classifier.

**13. Why use `EnumMap`?** — For enum keys, giving an efficient structure ordered by enum declaration.

**14. Why give a `Comparator` a tie-breaker?** — Produces a total order and stable results.

**15. Does `CompletableFuture.allOf` return the futures' results?** — No; it returns a future that completes when all input futures complete.

**16. Why pass an executor to `supplyAsync`?** — Controls the thread pool and isolates workloads from the default executor.

**17. How does `join()` report asynchronous failures?** — Throws `CompletionException` if the stage completed exceptionally.

**18. Does `shutdown()` wait for tasks to finish?** — No; call `awaitTermination` when waiting is needed.

**19. Does `shutdownNow()` guarantee running tasks stop immediately?** — No; it is best effort, and tasks must cooperate with interruption.

**20. Should `Stream.toList()` be used in a Java 8 baseline?** — No; that method was added in Java 16.

**21. Did `record` exist in Java 8?** — No; `record` was finalized in Java 16.

**22. Can `var` be used in Java 8 source?** — No; local variable type inference arrived in Java 10.

**23. Can `ExecutorService` use `try-with-resources` in Java 8?** — No; the interface became `AutoCloseable` in Java 19.

**24. Should parallel streams be enabled by default?** — No; measure workloads and evaluate split/combine costs.

**25. Why avoid `ordinal()` as a business priority rank?** — Enum declaration order can shift during edits; explicit rank expresses policy clearly.

## 22. Summary

This capstone shows that Java 8 techniques remain capable of building a well-structured small application on a modern JDK:

- Interface default/static methods share behavior within a clean scope.
- Lambdas and functional interfaces express filtering rules.
- Immutable objects and repositories keep data controlled.
- `Optional` clarifies absent-result lookups.
- `java.time` with `Clock` handles deadlines and enables deterministic tests.
- Streams, Collectors, and Comparators produce readable, verifiable reports.
- `CompletableFuture` coordinates independent tasks; `ExecutorService` manages thread lifecycles.

Newer JDKs add convenient syntax and APIs, yet an application need not chase every new feature immediately. Choose an appropriate baseline, use `--release` to enforce API boundaries, upgrade deliberately, and verify on your real deployment runtime.

### Maintained Official Documentation

- [Oracle Java Downloads — JDK 27 latest feature release and JDK 25 latest LTS](https://www.oracle.com/java/technologies/downloads/)
- [Oracle Java SE 27 — API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/)
- [Oracle Java SE 27 — Stream API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 27 — Collectors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java SE 27 — Comparator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html)
- [Oracle Java SE 27 — Optional](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Optional.html)
- [Oracle Java SE 27 — Clock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html)
- [Oracle Java SE 27 — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 27 — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Oracle Java SE 27 — Functional Interfaces package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/package-summary.html)
- [Oracle Java SE 27 — javac command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Oracle Java SE 27 — Java Language Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/index.html)