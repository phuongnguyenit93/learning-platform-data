# Migrating a Program to Named Classes and Project Structure as Scale Increases

## 1. Objectives and Version Scope

A compact source file is suitable for starting a small program. When a program has shared data, multiple business rules, or multiple contributors editing it, you need clearer class names and responsibility boundaries.

This lesson belongs to the **Compact Source Files** chapter of the Java 22 module, focusing on knowledge that remains useful in modern Java. Java 22 had a preview of the feature; **compact source files and instance `main` became an official feature in Java 25**. The examples below use JDK 25 or newer and do not need `--enable-preview`. This is the minimum baseline for the exercises, not an assertion that Java 25 is the latest version. See [language changes in Java SE 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html).

After this lesson, you will be able to:

- Move members of a compact source file into a named class while preserving behavior.
- Choose between instance `main` and `public static void main(String[] args)`.
- Separate data, business logic, and the launch entry point into files with clear responsibilities.
- Set up packages and organize a directory tree; compile, run, and package the program using JDK tools.

You should know methods, objects, `List`, `record`, and basic terminal operations. The illustrative commands use PowerShell on Windows.

## 2. When Should You Switch to Named Classes?

Line count is only a reference indicator. Look at how the program changes and how it is used:

| Sign in the Program | Helpful Organizational Step |
| --- | --- |
| A short operation with data right inside the file | Keep the compact source file if it stays readable |
| Need to create objects with different data | Use a named class and constructors |
| Need to call business logic from another program or tests | Extract business logic into a named class |
| Input handling, computation, and output printing often change independently | Separate responsibilities |
| Multiple data types and features start having name collisions | Move code into named packages |
| Frequently need to repeat compiling, testing, and packaging | Use a consistent project structure and build configuration |

The implicitly declared class of a compact file is not a type that other source code can call by name or instantiate directly with `new`. When you need a type with an API, constructors, or the ability to implement interfaces, named classes are the right next step. Rules for implicit classes are described in [JLS 8.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8).

A practical progression:

```text
Compact source file
    -> Named class in a single file
    -> Separate data and business logic classes
    -> Packages and project directory tree
    -> Build, testing, and packaging pipeline
```

Each step solves a specific need. A small utility can still stop at the first step.

## 3. Starting Point: A CLI in a Compact Source File

Suppose `TaskApp.java` displays unfinished tasks:

```java
List<Task> tasks = List.of(
        new Task("Đọc record", true),
        new Task("Tách lớp", false),
        new Task("Viết kiểm thử", false)
);

void main() {
    showOpenTasks();
}

void showOpenTasks() {
    long remaining = tasks.stream()
            .filter(task -> !task.done())
            .count();

    IO.println("Còn lại: " + remaining);

    for (Task task : tasks) {
        if (!task.done()) {
            IO.println("- " + task.title());
        }
    }
}

record Task(String title, boolean done) {}
```

Run in the directory containing the file, with JDK 25 or newer:

```powershell
java TaskApp.java
```

Expected output:

```text
Còn lại: 2
- Tách lớp
- Viết kiểm thử
```

At this stage, one place holds the sample data, task selection logic, and terminal printing. That organization suffices for testing an idea. If input from files or another interface is added later, the task-filtering logic will need to be usable independently of printing.

`List` works in a compact file thanks to automatic importing of public types from packages exported by `java.base`. `IO` belongs to `java.lang`; calling `IO.println(...)` is the stable usage in this lesson. See [Java 25 compact source files guide](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html).

## 4. First Step: Declaring an Enclosing Class

Replace the contents of `TaskApp.java` with:

```java
import java.util.List;

public class TaskApp {
    private final List<Task> tasks = List.of(
            new Task("Đọc record", true),
            new Task("Tách lớp", false),
            new Task("Viết kiểm thử", false)
    );

    void main() {
        showOpenTasks();
    }

    private void showOpenTasks() {
        long remaining = tasks.stream()
                .filter(task -> !task.done())
                .count();

        IO.println("Còn lại: " + remaining);

        for (Task task : tasks) {
            if (!task.done()) {
                IO.println("- " + task.title());
            }
        }
    }

    record Task(String title, boolean done) {}
}
```

Three changes to note:

1. Wrap the data, method, and `record` declarations inside `public class TaskApp`.
2. Place `import java.util.List;` before the class declaration.
3. Restrict internal members with `private` and keep `tasks` tied to each instance.

When transitioning to an ordinary compilation unit, the automatic import of all the `java.base` types mentioned above no longer comes along automatically. This lesson uses explicit imports for needed types. `IO` still works via `java.lang`. Import rules are specified in [JLS 7.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3).

You can continue running:

```powershell
java TaskApp.java
```

Or compile and then run:

```powershell
javac --release 25 -encoding UTF-8 TaskApp.java
java TaskApp
```

In this variant, `Task` is still a nested type inside `TaskApp`. Extracting it into a top-level type will be a separate change in the next step.

### A Named Class Can Still Keep Instance `main`

`void main()` remains valid in a named class on Java 25+. With this instance form, launching needs to instantiate the initial class using a no-argument constructor. `TaskApp` above declares no constructors, so it has a suitable default constructor. See [JLS 12.1.4 on invoking main](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4).

If `TaskApp(TaskService service)` is added later, the default constructor is no longer generated automatically. You will need to redesign the entry point accordingly; section 6 illustrates a `static main` responsible for creating and wiring objects together.

### Do Not Blindly Convert Everything to `static`

Changing only `void main()` to `public static void main(String[] args)` in the previous example will make the direct call `showOpenTasks()` invalid: `main` is now in a static context, whereas that method belongs to an instance.

A temporary bridge could be:

```java
public static void main(String[] args) {
    new TaskApp().showOpenTasks();
}
```

This snippet replaces `void main()` in the class above. Data and business methods remain instance members. The full separation below makes the relationships between objects clearer.

## 5. Choosing Responsibilities Before Splitting Files

For the CLI example, we have three responsibilities:

| Type | Responsibility | Reason It Might Change |
| --- | --- | --- |
| `Task` | Represents a task | Task data changes |
| `TaskService` | Selects and counts unfinished tasks | Business rules change |
| `TaskApp` | Creates data, wires objects, displays output | Launch method or CLI interface changes |

`TaskService` returns data to the caller. It does not need to know whether the output is a terminal, a web page, or a test. When you want to test the "which tasks are open" rule, you can call the service with a list you prepared.

At this scale, placing all three types in the same package `vn.example.tasks` keeps internal components in a small scope. This package name is only for the example; real projects should choose names based on the organization or product.

Intended dependency diagram:

```text
TaskApp -> TaskService -> Task
    \--------------------> Task
```

The arrow means "uses". `Task` does not need to know which class will launch the program.

## 6. Complete Version After Splitting Classes

The three files below completely replace the single-file version in the previous sections.

### `Task.java`: task data

Path from project root: `src/main/java/vn/example/tasks/Task.java`.

```java
package vn.example.tasks;

record Task(String title, boolean done) {}
```

In this example, `Task` only needs to be used by classes in the same package, so it does not need to be declared `public` yet.

### `TaskService.java`: task selection rules

Path: `src/main/java/vn/example/tasks/TaskService.java`.

```java
package vn.example.tasks;

import java.util.List;

final class TaskService {
    private final List<Task> tasks;

    TaskService(List<Task> tasks) {
        this.tasks = List.copyOf(tasks);
    }

    List<Task> openTasks() {
        return tasks.stream()
                .filter(task -> !task.done())
                .toList();
    }

    long countOpen() {
        return openTasks().size();
    }
}
```

This design has several intentional choices:

- Input data is passed through the constructor, so multiple services can be created with different lists.
- The service retains a snapshot of the list using `List.copyOf`.
- The `!task.done()` rule is centralized in `openTasks()`.
- `countOpen()` reuses the result of that rule.
- There are no print statements inside the service.

`countOpen()` here builds the result list and then takes its size. For a small example, this style clarifies rule reuse. If data volume grows, you can consider a direct `count()` operation and extract the selection predicate into a shared method.

### `TaskApp.java`: launch entry point

Path: `src/main/java/vn/example/tasks/TaskApp.java`.

```java
package vn.example.tasks;

import java.util.List;

public final class TaskApp {
    public static void main(String[] args) {
        var service = new TaskService(List.of(
                new Task("Đọc record", true),
                new Task("Tách lớp", false),
                new Task("Viết kiểm thử", false)
        ));

        IO.println("Còn lại: " + service.countOpen());

        for (Task task : service.openTasks()) {
            IO.println("- " + task.title());
        }
    }
}
```

`main` creates sample data, creates the service, and displays the results. Business logic can be called directly through the service without running the CLI.

`public static void main(String[] args)` remains a valid entry point in modern Java. This lesson chooses it as a clear entry point for the packaging example. You can still choose instance `main` when the object instantiation pattern fits.

Both `main()` and `main(String[] args)` can be candidates on Java 25+. If a class has both valid forms, the form taking `String[]` takes priority at launch. In a project, keep a single intentional entry point so readers can follow easily. See [`main` selection rules in JLS 12.1.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4).

## 7. Placing Files into a Project Structure

Directory tree for the example:

```text
task-cli/
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── vn/example/tasks/
│   │   │       ├── TaskApp.java
│   │   │       ├── Task.java
│   │   │       └── TaskService.java
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── out/                         # compilation output from the commands in this lesson
```

Here, the `resources` and `test` directories are merely placeholders for subsequent development steps. The three Java files in section 6 are all the source code needed to run the example.

The `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources` layout follows [Maven's standard directory layout convention](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html). You can use that layout even when compiling directly with the JDK.

| Component | Role |
| --- | --- |
| `src/main/java` | Application source root |
| `vn/example/tasks` | Path corresponding to package `vn.example.tasks` |
| `src/main/resources` | Application resources when needed |
| `src/test/java` | Test code, separated from application code |
| `src/test/resources` | Data and resources for tests |
| `out` | Output directory chosen for the `javac` commands in this lesson |

The **source root** of the example is `src/main/java`. The path segment beneath it corresponds to the package name. Therefore, the same `package vn.example.tasks;` declaration appears in all three files.

`src/main/java` is a build-tool convention, not a Java keyword. Meanwhile, the package is part of the type's identity, such as `vn.example.tasks.TaskApp`.

Moving to a named package must be done after you have explicit class declarations. You cannot simply insert `package vn.example.tasks;` at the top of a compact file and leave methods outside a class. See [JLS 7.3–7.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3).

### Keep Access Scopes Sufficiently Narrow

In the example, `Task` and `TaskService` have package access; classes in `vn.example.tasks` can use them. If you move the CLI to `vn.example.tasks.cli`, that is a different package. In that case, design the API with appropriate access scopes for the types, constructors, and methods being called. Adding `import` does not expand access permissions. See [JLS 6.6.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.6.1).

There is no reason yet to split a small example into multiple packages. You can organize by feature first, and split further when individual parts have distinct responsibilities and change lifecycles.

A named package also does not force you to create `module-info.java`. This example runs on the classpath without configuring a separate JPMS module.

## 8. Compiling and Running from the Root Directory

All commands in this section are run in the `task-cli` directory containing `src`. If the path contains spaces, PowerShell can change directories as follows; replace with your project location:

```powershell
Set-Location -LiteralPath 'H:\Hoc Java\task-cli'
```

Verify the two JDK tools used in this lesson:

```powershell
java --version
javac --version
```

Both need to support Java 25. Using the same JDK avoids compiling with one version and unexpectedly running with another.

### Compiling All Three Files

```powershell
New-Item -ItemType Directory -Path 'out' -Force | Out-Null

$taskSources = @(
    'src/main/java/vn/example/tasks/Task.java'
    'src/main/java/vn/example/tasks/TaskService.java'
    'src/main/java/vn/example/tasks/TaskApp.java'
)

javac --release 25 -encoding UTF-8 -d out $taskSources

if ($LASTEXITCODE -ne 0) {
    throw 'Bien dich that bai. Hay sua loi truoc khi chay.'
}

java -cp out vn.example.tasks.TaskApp
```

`--release 25` sets the language level, platform APIs, and bytecode target for Java 25. `-encoding UTF-8` matches how the example files containing Vietnamese strings are saved. `-d out` chooses the output directory; the compiler places classes into the package tree beneath it. See [javac documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html).

The output has the structure:

```text
out/
└── vn/example/tasks/
    ├── TaskApp.class
    ├── Task.class
    └── TaskService.class
```

The run command uses `out` as the classpath root and uses the **fully qualified class name**:

```powershell
java -cp out vn.example.tasks.TaskApp
```

`out/vn/example/tasks` is where `TaskApp.class` resides, but the classpath root must be `out`. The class name in the run command already includes `vn.example.tasks`.

### Can Still Run Directly from Source Code

Place the files in the proper directory tree and run:

```powershell
java --source 25 src/main/java/vn/example/tasks/TaskApp.java
```

Modern Java's source-file mode can locate required source files in the same source tree. Therefore, splitting classes and adding packages does not force you to use a build tool immediately. The execution mechanism and source root determination are described in [the java launcher documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs).

The two ways of running serve different needs: running from source is convenient when trying out a program; the `javac` step produces clean output for subsequent packaging.

## 9. Packaging as a JAR and Preparing for a Build Tool

After compiling successfully, run from the project root directory:

```powershell
jar --create --file task-cli.jar --main-class vn.example.tasks.TaskApp -C out .

if ($LASTEXITCODE -ne 0) {
    throw 'Dong goi that bai.'
}

java -jar task-cli.jar
```

`--main-class` writes the launch class into the manifest. `-C out .` takes the contents inside `out`, so class paths inside the JAR start with `vn/example/tasks`. See [jar documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html).

For an example using only JDK APIs, this JAR contains all required application classes. When external libraries are added, the build pipeline must manage both dependencies and how they are placed into the runtime environment.

When a project has many files or needs an automated workflow, put the following decisions into the build configuration:

- Target Java level and JDK used for building.
- Roots for source code, test code, and resources.
- Dependencies with their corresponding versions.
- Entry point and packaging rules.
- Unified commands for the development team and CI to use together.

If choosing Maven, a `pom.xml` with appropriate compiler and packaging configuration is required. The directory tree in section 7 serves as preparation for that configuration; the JDK commands in this lesson are sufficient to run the example standalone.

## 10. Common Mistakes During Migration

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `List` not found after adding an enclosing class | Ordinary file is missing an import | Add `import java.util.List;` before the class |
| Compiler reports an error with `package` in a compact file | Members have not been placed inside an explicit class | Create a named class first, then declare the package |
| Error calling an instance member from `static main` | Only changed the `main` signature without instantiating an object | Create an object or move the call to a service as in section 6 |
| Instance `main` fails to launch after adding a parameterized constructor | No longer able to instantiate using a no-argument constructor | Design appropriate constructors or use `static main` to wire dependencies |
| `Could not find or load main class` | Classpath or launched class name is incorrect | Use `java -cp out vn.example.tasks.TaskApp` |
| Cannot access `TaskService` from a new package | Type or member still has package access | Identify the API to expose and adjust the relevant access modifiers |
| `UnsupportedClassVersionError` | Runtime is older than the built bytecode level | Use a runtime supporting the chosen `--release` level |
| Output still matches old code after a failed build | Running leftover `.class` files from an earlier run | Run only after compilation succeeds; package from a clean build output |

One point to note specifically is that **type identity changes when extracting nested types**. In the enclosing-class version, the type is `TaskApp.Task`; in the final project, the type is `vn.example.tasks.Task`. If other code references the old type, update those references. Do not keep both definitions simultaneously and mix them in the same data flow.

To make migration easy to follow, you can proceed in order:

1. Record the output of the initial example.
2. Create the enclosing class and add imports.
3. Extract `Task` into a separate type.
4. Move filtering rules into `TaskService`.
5. Place the files into the same package and proper directory tree.
6. Update run commands, then package from a successful compilation output.

## 11. Practice Exercises

### Exercise 1: Change Data While Preserving Business Logic

Replace the sample data list in `TaskApp.main` and predict the output:

| Input | Expected Remaining Tasks |
| --- | --- |
| Empty list | `0` |
| Two tasks both with `done = true` | `0` |
| Two tasks both with `done = false` | `2` |
| One completed task, two incomplete tasks | `2` |

These cases can become tests for `TaskService` in `src/test/java/vn/example/tasks`. Tests in the same package can directly use the package-access components in the example.

### Exercise 2: Add Another Display Format

Write a class named `TaskSummary` in the same package that receives results from `TaskService` and produces a string of the form `"2 open tasks"` (or `"2 công việc đang mở"`). Keep the task selection rule inside the service.

The goal is to add another way to present results without duplicating the `!task.done()` condition in multiple places.

### Exercise 3: Choose an Appropriate Entry Point

Compare two options for the same program:

- An instance `main` in a class with a no-argument constructor.
- A `static main` that creates `TaskService` and passes it to a CLI-handling class via its constructor.

Explain which object is created where and why. The completion criterion is that you clearly trace the path from the launch entry point to the business logic while still being able to use the service with custom data without running the entire CLI.
