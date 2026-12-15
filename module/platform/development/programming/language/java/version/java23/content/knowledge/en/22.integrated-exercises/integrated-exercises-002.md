# Building a Small Program and Refactoring It into Clear Classes and Packages

This exercise starts with a Task Tracker program in a single Java file. Once it runs, we split the program into classes and packages with clear responsibilities: domain model, use-case service, storage interface, storage implementation, and CLI entry point.

The goal is not to create as many files as possible. The goal is to know **when a data type should become its own class, which package owns which responsibility, which components are allowed to call which, and how constructors must protect invariants**.

The examples use stable Java syntax available since Java 17: records, compact constructors, List.copyOf, Objects.requireNonNull, and String.strip. No preview features, incubator APIs, or external libraries are used. JDK 17 or later can be used; the javac --release 17 commands below also run on JDK 27.

## 1. Environment Setup

Check the JDK and compiler:

```bash
java --version
javac --version
```

The compiler must support --release 17. Any machine with JDK 17, 21, 25, or 27 can complete this exercise. Setting --release 17 keeps source syntax, Java SE APIs, and class-file target at Java 17; it does not change which JDK runs the compiler.

Create a dedicated working directory:

```text
task-tracker/
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force task-tracker
Set-Location task-tracker
```

On Linux/macOS:

```bash
mkdir -p task-tracker
cd task-tracker
```

## 2. Initial Step: Writing the Program in One File

Create TaskApp.java in the root directory:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class TaskApp {

    private record Task(long id, String title, boolean completed) {
        Task {
            if (id <= 0) {
                throw new IllegalArgumentException("id must be positive");
            }

            title = Objects.requireNonNull(title, "title").strip();
            if (title.isEmpty()) {
                throw new IllegalArgumentException("title must not be blank");
            }
        }

        Task complete() {
            return completed ? this : new Task(id, title, true);
        }
    }

    public static void main(String[] args) {
        List<Task> tasks = new ArrayList<>();

        tasks.add(new Task(1, "Read Java 27 release notes", false));
        tasks.add(new Task(2, "Split application into packages", false));

        Task first = tasks.get(0);
        tasks.set(0, first.complete());

        for (Task task : tasks) {
            String marker = task.completed() ? "[x]" : "[ ]";
            System.out.printf("%s #%d %s%n",
                marker, task.id(), task.title());
        }
    }
}
```

Compile and run:

```bash
javac --release 17 TaskApp.java
java TaskApp
```

Expected output:

```text
[x] #1 Read Java 27 release notes
[ ] #2 Split application into packages
```

On JDK 17 and later, you can also run the source file directly without explicitly generating class files:

```bash
java TaskApp.java
```

Source-file mode is a convenient way to run small programs. During refactoring, we still use javac -d to see the output and package structure clearly.

### Observations on the Single-File Version

The initial version has the advantage of minimal setup, easy execution, and sufficiency for a small example. As functionality grows, a single file quickly accumulates multiple responsibilities:

- Task represents task data and rules.
- ArrayList acts as storage.
- main creates data, orchestrates business logic, and prints output.
- There is no clear boundary between business logic and data storage.

If in-memory storage is later replaced by a database or file, business code would need to know storage details. When testing the service independently, it is also hard to swap out the storage layer.

## 3. Identifying Responsibilities Before Creating Packages

Split the program by reasons to change, not by line count:

| Component | Responsibility | Should it be usable from other packages? |
| --- | --- | --- |
| domain.Task | Task data and its invariants | Yes; this is the domain type used across layers. |
| application.TaskRepository | Contract for saving and finding tasks | Yes; application needs the contract without knowing the implementation. |
| application.TaskService | Use cases to add, complete, and list tasks | Yes; this is the API called by the CLI. |
| infrastructure.InMemoryTaskRepository | Stores data in memory | No; the implementation is an internal detail of the package. |
| infrastructure.TaskRepositories | Factory creating the default repository | Yes; this is the public point for the composition root to obtain an implementation. |
| cli.Main | Wires dependencies and interacts via console | Yes; this is the application entry point. |

We will use four packages:

- com.example.tasks.domain: domain model and business rules.
- com.example.tasks.application: use cases and repository interface.
- com.example.tasks.infrastructure: technical implementations.
- com.example.tasks.cli: program entry point.

This level of separation is right-sized for the exercise. A tiny application may not need all four packages; only create boundaries when responsibilities or reasons to change differ.

## 4. Directory Structure After Refactoring

Create the following layout:

```text
task-tracker/
└── src/
    └── com/
        └── example/
            └── tasks/
                ├── domain/
                │   └── Task.java
                ├── application/
                │   ├── TaskRepository.java
                │   └── TaskService.java
                ├── infrastructure/
                │   ├── InMemoryTaskRepository.java
                │   └── TaskRepositories.java
                └── cli/
                    └── Main.java
```

Package names are lowercase and reflect the application namespace. Directory paths match the package declaration at the top of each file. Each top-level public class/interface/record resides in a file of the same name; a file may contain additional package-private top-level types if genuinely needed, but this exercise places each implementation in its own file for clarity.

## 5. Creating the Domain Model and Protecting Invariants

File src/com/example/tasks/domain/Task.java:

```java
package com.example.tasks.domain;

import java.util.Objects;

public record Task(long id, String title, boolean completed) {

    public Task {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        title = Objects.requireNonNull(title, "title").strip();
        if (title.isEmpty()) {
            throw new IllegalArgumentException("title must not be blank");
        }
    }

    public Task complete() {
        return completed ? this : new Task(id, title, true);
    }
}
```

Task is public because the application service and CLI need to use this type. Record components become private final fields with public accessor methods generated by the compiler. The compact canonical constructor validates and normalizes data before the record is initialized.

Invariants of Task:

1. id must be greater than 0.
2. title must not be null.
3. title after strip() must not be empty.
4. complete() returns a new completed Task; the existing object is unchanged.

Because the constructor protects invariants, any valid Task can be used without repeating title validation everywhere. No setters are provided so callers cannot create an invalid state after construction.

A record fits data carriers whose state is fixed upon creation. If the model later acquires a complex lifecycle, identity semantics, inheritance, or richer state transitions, it can be converted into a final class with private final fields and appropriate constructors.

## 6. Creating the Repository Interface in the Application Layer

File src/com/example/tasks/application/TaskRepository.java:

```java
package com.example.tasks.application;

import com.example.tasks.domain.Task;
import java.util.List;
import java.util.Optional;

public interface TaskRepository {
    void save(Task task);

    Optional<Task> findById(long id);

    List<Task> findAll();
}
```

TaskRepository is public because the application layer needs to declare a dependency on a contract that infrastructure can implement. The interface does not expose Map, TreeMap, SQL, JDBC, or any specific database name.

The contract of findById uses Optional to represent the not-found case. findAll returns a snapshot list; implementations should not leak internal mutable collections that callers could modify directly.

## 7. Creating the Application Service

File src/com/example/tasks/application/TaskService.java:

```java
package com.example.tasks.application;

import com.example.tasks.domain.Task;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;

public final class TaskService {

    private final TaskRepository repository;
    private final AtomicLong nextId = new AtomicLong(1);

    public TaskService(TaskRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Task addTask(String title) {
        Task task = new Task(nextId.getAndIncrement(), title, false);
        repository.save(task);
        return task;
    }

    public Task completeTask(long id) {
        Task current = repository.findById(id)
            .orElseThrow(() -> new NoSuchElementException("Task not found: " + id));

        Task completed = current.complete();
        repository.save(completed);
        return completed;
    }

    public List<Task> listTasks() {
        return List.copyOf(repository.findAll());
    }
}
```

TaskService is public because the CLI invokes use cases through the service. Its constructor takes TaskRepository rather than InMemoryTaskRepository; thus the service does not depend on a specific storage mechanism.

The constructor validates that repository is non-null. This is a service invariant: any successfully constructed service always has a valid repository.

AtomicLong only generates sequential IDs within a single service instance for this exercise. It is not a distributed ID generator and does not automatically synchronize persistence. In production systems, IDs typically come from a database sequence, UUID, or a suitable ID generation service.

List.copyOf produces an unmodifiable snapshot through the returned reference. Callers can iterate over the list but cannot add or remove elements in the snapshot to mutate the repository.

## 8. Creating a Package-Private Implementation

File src/com/example/tasks/infrastructure/InMemoryTaskRepository.java:

```java
package com.example.tasks.infrastructure;

import com.example.tasks.application.TaskRepository;
import com.example.tasks.domain.Task;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.TreeMap;

final class InMemoryTaskRepository implements TaskRepository {

    private final Map<Long, Task> tasks = new TreeMap<>();

    @Override
    public void save(Task task) {
        Objects.requireNonNull(task, "task");
        tasks.put(task.id(), task);
    }

    @Override
    public Optional<Task> findById(long id) {
        return Optional.ofNullable(tasks.get(id));
    }

    @Override
    public List<Task> findAll() {
        return List.copyOf(tasks.values());
    }
}
```

Key point: InMemoryTaskRepository does not have the public keyword. It is a top-level package-private class, so only code inside com.example.tasks.infrastructure can reference its class name directly.

Packages in Java do not have a parent-child relationship based on directory hierarchy. The package com.example.tasks.infrastructure.internal is a separate package and cannot access package-private types of com.example.tasks.infrastructure merely because their names share a prefix.

Methods implementing an interface must be public because they implement public methods of the interface. Package-private here applies to the implementation type, not to reducing the visibility of implemented methods.

TreeMap maintains ordering by ID so the example output stays deterministic. The tasks field is private so no one can directly access the internal collection.

## 9. Exposing a Public Factory for Infrastructure

File src/com/example/tasks/infrastructure/TaskRepositories.java:

```java
package com.example.tasks.infrastructure;

import com.example.tasks.application.TaskRepository;

public final class TaskRepositories {

    private TaskRepositories() {
    }

    public static TaskRepository inMemory() {
        return new InMemoryTaskRepository();
    }
}
```

TaskRepositories is public so the CLI package can request a TaskRepository. The factory returns the interface while the implementation class remains package-private.

This is an important API boundary:

```text
com.example.tasks.cli
        |
        | calls factory, receives interface
        v
TaskRepositories.inMemory()
        |
        | instantiates internal object
        v
InMemoryTaskRepository (package-private)
        |
        | implements
        v
TaskRepository (public interface)
```

If InMemoryTaskRepository is later replaced by a JDBC or file repository, the factory can be updated without exposing implementation class names to the CLI. In larger applications, a composition root may wire dependencies via a dependency injection container; the factory here keeps the example self-contained and easy to run.

## 10. Creating the CLI Entry Point

File src/com/example/tasks/cli/Main.java:

```java
package com.example.tasks.cli;

import com.example.tasks.application.TaskRepository;
import com.example.tasks.application.TaskService;
import com.example.tasks.domain.Task;
import com.example.tasks.infrastructure.TaskRepositories;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        TaskRepository repository = TaskRepositories.inMemory();
        TaskService service = new TaskService(repository);

        Task first = service.addTask("Read Java 27 release notes");
        service.addTask("Split application into packages");
        service.completeTask(first.id());

        for (Task task : service.listTasks()) {
            String marker = task.completed() ? "[x]" : "[ ]";
            System.out.printf("%s #%d %s%n",
                marker, task.id(), task.title());
        }
    }
}
```

Main only coordinates initialization and invokes the service. It does not know the repository uses TreeMap, does not validate titles itself, and does not directly mutate task state.

Main's constructor is private because it is a utility/entry class that only needs static main. There is no need to instantiate Main.

## 11. Compiling All Packages with javac

Run these commands from the task-tracker directory.

### Linux/macOS

Create an argfile listing the source files:

```bash
find src -name '*.java' -print > sources.txt
javac --release 17 -d out @sources.txt
```

Run:

```bash
java -cp out com.example.tasks.cli.Main
```

### Windows PowerShell

```powershell
$sourceFiles = Get-ChildItem -Path src -Filter *.java -Recurse |
    ForEach-Object { $_.FullName }

javac --release 17 -d out $sourceFiles
java -cp out com.example.tasks.cli.Main
```

-d out tells the compiler to place class files into the output directory and automatically create the matching package directory tree. For example:

```text
out/
└── com/
    └── example/
        └── tasks/
            ├── domain/
            │   └── Task.class
            ├── application/
            │   ├── TaskRepository.class
            │   └── TaskService.class
            ├── infrastructure/
            │   ├── InMemoryTaskRepository.class
            │   └── TaskRepositories.class
            └── cli/
                └── Main.class
```

Expected output:

```text
[x] #1 Read Java 27 release notes
[ ] #2 Split application into packages
```

No --enable-preview, --add-modules, or external dependencies are needed. All sources use stable Java SE APIs and Java 17 syntax.

## 12. Before and After Refactoring Comparison

| Criterion | Single file | After refactoring |
| --- | --- | --- |
| Entry point | TaskApp.main both wires and processes | cli.Main only wires dependencies and calls the service. |
| Domain model | Nested record inside TaskApp | Independent domain.Task with invariants. |
| Business logic | Inside main | application.TaskService. |
| Storage | ArrayList inside main | TaskRepository contract with implementation in infrastructure. |
| Swapping storage | Must edit core code | Swap implementation/factory; service keeps the same contract. |
| Visibility | Most logic bundled in one class | Only necessary APIs are public; implementation is package-private. |
| Testing | Hard to swap storage or call use cases independently | Can pass a fake/in-memory repository into the service. |

Packages do not automatically produce good architecture. If every class is public, every package calls across arbitrarily, and the domain depends directly on a database, we have only moved code from one file into many files. Boundaries are meaningful when dependencies follow the designed direction and implementations are hidden behind small APIs.

## 13. Verifying Invariants and API Boundaries

After running the program, try creating invalid Tasks in a small test or JShell:

```java
import com.example.tasks.domain.Task;

new Task(0, "Invalid id", false);
new Task(1, "   ", false);
new Task(1, null, false);
```

Each expression must throw IllegalArgumentException or NullPointerException accordingly. No Task object violating invariants is created.

Verify package-private access by trying to import InMemoryTaskRepository from com.example.tasks.cli. The compiler must report an error because the class is not public and cannot be accessed from another package. The CLI may only use TaskRepositories.inMemory() and TaskRepository.

Verify the service contract:

```java
TaskRepository repository = TaskRepositories.inMemory();
TaskService service = new TaskService(repository);

Task created = service.addTask("Check API boundary");
Task completed = service.completeTask(created.id());

if (!completed.completed()) {
    throw new AssertionError("Task should be completed");
}

if (service.listTasks().size() != 1) {
    throw new AssertionError("Expected exactly one task");
}
```

This check can temporarily live in Main or be moved into a unit test in the next learning step. Once verified, keep the entry point clean and move tests into a test source set.

## 14. Common Errors

| Error | Cause | Fix |
| --- | --- | --- |
| public class does not match filename | Filename does not match the public top-level type. | Name Task.java for Task, Main.java for Main. |
| package does not exist | Incorrect package declaration or source path, or missing files in compilation. | Check the package line, directory tree, and source list passed to javac. |
| cannot find symbol | Missing import, uncompiled source, or wrong API call. | Check imports and compile all sources together. |
| class is not public and cannot be accessed | Referencing a package-private implementation from another package. | Use the public interface/factory instead of making the implementation public. |
| Could not find or load main class | Wrong class name or classpath root. | Use -cp out and the fully qualified name com.example.tasks.cli.Main. |
| Task accepts blank or null title | Constructor does not validate invariants. | Place validation in the canonical constructor, not scattered in the CLI. |
| Service depends on InMemoryTaskRepository | Application knows infrastructure details. | Accept the TaskRepository interface in the constructor. |
| Returned list modified by caller | Repository returns internal collection directly. | Return a snapshot via List.copyOf. |

## 15. Extension Exercises

1. Add deleteTask(long id) to TaskRepository and TaskService; clearly define behavior when the ID does not exist.
2. Add findTask(long id) to the service, returning Optional<Task> instead of null.
3. Write FileTaskRepository in infrastructure. Do not modify TaskService; only update the factory or wire the new implementation in Main.
4. Write a fake repository in tests to test the service without a filesystem or database.
5. Add CLI arguments add, complete, and list, keeping command-line parsing inside the cli package.
6. Create a Java module once package boundaries stabilize; export only packages that form the necessary public API.

After each step, re-run compilation and the program. If a change forces the application service to import an implementation class, re-examine the dependency direction.

## 16. Completion Criteria

- [ ] Single-file program runs and prints the two tasks correctly.
- [ ] Task rejects invalid IDs and null or blank titles.
- [ ] Refactoring creates the four packages domain, application, infrastructure, and cli.
- [ ] TaskService depends only on TaskRepository.
- [ ] InMemoryTaskRepository is package-private.
- [ ] TaskRepositories exposes a public factory returning TaskRepository.
- [ ] All fields are private; the model has no setters that break invariants.
- [ ] Compiles cleanly with javac --release 17.
- [ ] Running java -cp out com.example.tasks.cli.Main produces the expected output.
- [ ] No preview/incubator flags or external dependencies are used.

The outcome of this exercise is a small runnable program with clear API boundaries and a structure explicit enough to swap storage or add use cases without bloating main.

## References

- [Java SE 27 – javac command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): compiling sources, --release, class output, and source files.
- [Java SE 27 – java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): classpath and launcher.
- [Java Language Specification – Packages](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html): package declarations, compilation units, and package membership.
- [Java Language Specification – Classes and Objects](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html): class declarations, constructors, and access control.
- [Java Language Specification – Records](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10): record declarations and canonical constructors.
- [Java SE 27 API – List.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): immutable list snapshot.
- [Dev.java – Java source-file launch](https://dev.java/learn/launching-java-programs/): running a single source file directly with the launcher.
