# Building a Command-Line Tool with Compact Source Files, IO, and Instance Main

## 1. Lab Objectives

A small command-line tool often needs to accept arguments from the shell, prompt the user for input, display output, and persist state to a file. Before Java 25, even a single-file program typically started with a class declaration and a `public static void main(String[] args)` method. That style is still valid, but for a small utility, the boilerplate can obscure the main processing flow.

Java 25 finalizes **Compact Source Files and Instance Main Methods** via **JEP 512**. This feature lets you write fields and methods at the top level of a file without explicitly declaring a class. The launcher can also invoke an instance `main` method, without requiring `public static`, and can omit `String[]` if the program does not need arguments.

This lab builds a to-do list management utility named **TaskCli**. The program can:

- Add a new task.
- List saved tasks and their completion status.
- Mark a task as done.
- Remove a task by its index.
- Run in interactive mode using `java.lang.IO`.
- Store data in a UTF-8 file using `Path` and `Files`.

Through this exercise, learners practice combining three parts of Java 25:

1. **Compact source file:** write fields, records, and methods without enclosing them in an explicit class.
2. **Instance main:** use instance state and instance methods directly in the program entry point.
3. **Console and file I/O:** use `IO.readln`/`IO.println` for the terminal and `Files`/`Path` for persisted data.

## 2. Learning Outcomes

After completing this lab, you can:

- Recognize a compact source file and its implicitly declared class.
- Explain how the launcher finds and invokes an instance `main`.
- Use `String[] args` to build a CLI with subcommands.
- Use `java.lang.IO` to read lines and display prompts.
- Distinguish console I/O from file I/O.
- Read and write files with explicit UTF-8 encoding.
- Design a multi-line data storage format and handle malformed data.
- Run a source file directly or pre-compile it with `javac`.
- Recognize when a utility has grown large enough to migrate to regular classes and packages.

## 3. JEP 512 Is a Final Feature in Java 25

**Compact Source Files and Instance Main Methods** went through preview rounds before becoming an official feature:

| JDK | JEP | Status |
| --- | --- | --- |
| JDK 21 | JEP 445 | First Preview |
| JDK 22 | JEP 463 | Second Preview |
| JDK 23 | JEP 477 | Third Preview |
| JDK 24 | JEP 495 | Fourth Preview |
| **JDK 25** | **JEP 512** | **Final, no longer preview** |

Therefore, the examples in this lab run on JDK 25 without `--enable-preview`. This differs from older Java 21–24 guides: those examples may use names or syntax from earlier preview rounds and should not be used as templates for Java 25.

## 4. What Is a Compact Source File?

A compact source file is a Java file whose declarations—such as fields, methods, or member types—are not enclosed within an explicit class declaration. The compiler treats these declarations as members of an **implicitly declared class**.

Minimal program example:

~~~java
void main() {
    IO.println("Xin chào Java 25!");
}
~~~

Save the content above in a file named `Hello.java` and run:

~~~bash
java Hello.java
~~~

There is no `class` declaration, no `static` keyword, no `public`, and no `String[] args`. The compiler still generates a class for the JVM to execute; the compact syntax simply saves the author from having to declare that class manually.

### Characteristics of the Implicitly Declared Class

According to Java 25 rules, this class:

- Is a `final` top-level class.
- Resides in the unnamed package and unnamed module.
- Extends `java.lang.Object` and implements no interfaces.
- Has a no-arg default constructor.
- Contains the fields, methods, and member types declared in the compact source file.
- Must have at least one launchable `main` method.
- Cannot be referenced by class name from source code; the class file name chosen by the compiler is an implementation detail.

A compact source file is not a separate Java language. Rules for data types, expressions, loops, exceptions, records, collections, and methods remain Java.

## 5. How Are Top-Level Fields and Methods Interpreted?

In a compact source file, fields and methods without an enclosing class are still members of the implicit class:

~~~java
String greeting = "Chào bạn";

String message(String name) {
    return greeting + ", " + name + "!";
}

void main(String[] args) {
    IO.println(message(args.length == 0 ? "Java" : args[0]));
}
~~~

The field `greeting` is an instance field by default. The method `message` is an instance method by default. The `main` method can call `message` directly and read `greeting` on the same object.

You can still declare `static` when there is a reason to, but you do not have to make every method static just because the program entry point used to be static.

### Limitations to Keep in Mind

A compact source file does not allow explicit declarations of:

- `package`.
- An enclosing class.
- Constructors of the implicit class.
- Instance initializers or static initializers of the implicit class.

The implicit class has only a no-arg default constructor. Fields may have initializers; this is different from declaring an initializer block explicitly.

Because the implicit class resides in the unnamed package and cannot be referenced by name from source code, a compact source file is suitable for standalone programs, small utilities, or labs. It is not the way to create a library API for other packages to import and use.

## 6. How Does an Instance Main Method Work?

In Java 25, the launcher recognizes a `main` method that has:

- The name `main`.
- A `void` return type.
- One of two parameter forms: no parameters or a single `String[]` parameter.
- Access level allowing the launcher to invoke it: `public`, `protected`, or package access.
- Either an instance method or a static method.

Valid examples:

~~~java
void main() {
    IO.println("Không nhận command-line arguments");
}
~~~

~~~java
void main(String[] args) {
    IO.println("Có " + args.length + " đối số");
}
~~~

~~~java
public static void main(String[] args) {
    IO.println("Dạng static truyền thống vẫn hợp lệ");
}
~~~

For an instance `main`, the launcher creates an instance of the entry-point class using the default constructor and then invokes that method. In a compact source file, the compiler provides the default constructor for the implicit class.

If the file has multiple `main` candidates, the launcher prefers the `String[]` form over the no-parameter form. For CLI programs, use `void main(String[] args)` to receive subcommands and arguments from the shell.

**Instance main is not limited to compact source files.** A normally declared class can also have an instance `main`, provided it satisfies the launchable main rules and has a suitable no-arg constructor for the launcher to instantiate it.

## 7. `java.lang.IO` for Console I/O

Java 25 adds `java.lang.IO` for line-oriented console operations:

| Method | Purpose |
| --- | --- |
| `IO.print(Object)` | Prints a value without automatically adding a newline. |
| `IO.println(Object)` | Prints a value followed by a newline. |
| `IO.println()` | Prints a blank line. |
| `IO.readln()` | Reads one line from standard input. |
| `IO.readln(String prompt)` | Prints a prompt and then reads one line. |

Example:

~~~java
void main() {
    String name = IO.readln("Tên của bạn: ");
    if (name == null) {
        IO.println("Không có dữ liệu đầu vào.");
        return;
    }
    IO.println("Xin chào, " + name + "!");
}
~~~

`readln` returns `null` when it reaches end-of-stream with no remaining characters to return. Therefore, interactive programs should check for `null` instead of assuming input is always present.

### IO Is Not a File API

`java.lang.IO` reads from standard input and writes to standard output. It does not open files, create directories, or persist data long-term.

Do not mix `IO.readln()` with other ways of reading from `System.in` in the same program. The API may buffer additional bytes beyond the returned text; the Java 25 documentation states that continuing to use `System.in` after calling `IO.readln` has unspecified behavior.

In this lab, the console uses only `IO.readln` and `IO.println`; files use `Files`.

## 8. `java.base` Is Automatically Imported in Compact Source Files

A compact source file automatically imports on-demand the public top-level classes and interfaces in the packages exported by the `java.base` module. You can think of it as if the file had:

~~~java
import module java.base;
~~~

added implicitly.

Thus, a compact source file can directly use common types such as:

- `String`, `Integer`, `System`.
- `List`, `ArrayList`, `Map`.
- `Path`, `Files`, `StandardCharsets`.
- `IOException`, `Base64`.

In `TaskCli` below, the types above are used without importing individual packages.

Limitation: automatic import applies only to the `java.base` module, not all JDK modules. For example, `java.sql` or external library modules are not automatically present. When using packages outside `java.base`, you need to import the type/package or use an appropriate module import declaration and ensure that module is present at runtime.

`IO` is in `java.lang`, so the class name can be referenced directly. However, the static methods of `IO` **are not automatically static-imported**; call `IO.println(...)` and `IO.readln(...)`, not bare `println(...)` or `readln(...)`.

## 9. Designing the TaskCli Tool

We will build a simple to-do list. Each task has two properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `done` | `boolean` | Whether the task is completed. |
| `description` | `String` | The task description. |

Data is stored in `.java25-tasks.txt` in the user's home directory. Each task occupies one line with the structure:

~~~text
0:<URL-safe Base64 of UTF-8 description>
1:<URL-safe Base64 of UTF-8 description>
~~~

`0` means not done, `1` means done. The description is encoded in URL-safe Base64 so that Vietnamese accents, colons, or newline characters do not break the one-task-per-line structure.

This is a small storage format for the exercise. It does not encrypt secrets and does not replace a database. Any user with read permission on the file can Base64-decode its contents.

## 10. Completing TaskCli.java

Create the file `TaskCli.java` with the full contents below. This is a **compact source file**: there is no `package`, no enclosing class, and no import declarations. Top-level methods and fields become members of the implicitly declared class.

~~~java
record Task(boolean done, String description) {}

private final Path dataFile =
        Path.of(System.getProperty("user.home"), ".java25-tasks.txt");

void main(String[] args) {
    try {
        run(args);
    } catch (IOException | IllegalArgumentException e) {
        IO.println("Lỗi: " + e.getMessage());
        showHelp();
    }
}

void run(String[] args) throws IOException {
    if (args.length == 0) {
        interactive();
        return;
    }

    switch (args[0]) {
        case "add" -> {
            requireArgCount(args, 2);
            addTask(args[1]);
        }
        case "list" -> {
            requireArgCount(args, 1);
            listTasks();
        }
        case "done" -> {
            requireArgCount(args, 2);
            markDone(parseIndex(args[1]));
        }
        case "remove" -> {
            requireArgCount(args, 2);
            removeTask(parseIndex(args[1]));
        }
        case "path" -> {
            requireArgCount(args, 1);
            IO.println(dataFile.toAbsolutePath());
        }
        case "help" -> showHelp();
        default -> throw new IllegalArgumentException(
                "Lệnh không hợp lệ: " + args[0]);
    }
}

void interactive() throws IOException {
    IO.println("TaskCli - gõ help để xem lệnh, quit để thoát.");

    while (true) {
        String line = IO.readln("tasks> ");
        if (line == null) {
            IO.println();
            return;
        }

        String trimmed = line.strip();
        if (trimmed.isEmpty()) {
            continue;
        }

        String[] parts = trimmed.split("\\s+", 2);
        String command = parts[0].toLowerCase(Locale.ROOT);

        try {
            switch (command) {
                case "add" -> {
                    requirePartCount(parts, 2);
                    addTask(parts[1]);
                }
                case "list" -> {
                    requirePartCount(parts, 1);
                    listTasks();
                }
                case "done" -> {
                    requirePartCount(parts, 2);
                    markDone(parseIndex(parts[1]));
                }
                case "remove" -> {
                    requirePartCount(parts, 2);
                    removeTask(parseIndex(parts[1]));
                }
                case "path" -> IO.println(dataFile.toAbsolutePath());
                case "help" -> showHelp();
                case "quit", "exit" -> {
                    return;
                }
                default -> IO.println("Không hiểu lệnh. Gõ help để xem trợ giúp.");
            }
        } catch (IllegalArgumentException e) {
            IO.println("Lỗi: " + e.getMessage());
        }
    }
}

void addTask(String description) throws IOException {
    String text = description.strip();
    if (text.isEmpty()) {
        throw new IllegalArgumentException("Nội dung task không được để trống.");
    }

    List<Task> tasks = loadTasks();
    tasks.add(new Task(false, text));
    saveTasks(tasks);
    IO.println("Đã thêm: " + text);
}

void listTasks() throws IOException {
    List<Task> tasks = loadTasks();
    if (tasks.isEmpty()) {
        IO.println("Danh sách đang trống.");
        return;
    }

    for (int i = 0; i < tasks.size(); i++) {
        Task task = tasks.get(i);
        String mark = task.done() ? "[x]" : "[ ]";
        IO.println((i + 1) + ". " + mark + " " + task.description());
    }
}

void markDone(int oneBasedIndex) throws IOException {
    List<Task> tasks = loadTasks();
    int index = checkedIndex(oneBasedIndex, tasks);
    Task current = tasks.get(index);

    if (current.done()) {
        IO.println("Task đã được đánh dấu hoàn thành.");
        return;
    }

    tasks.set(index, new Task(true, current.description()));
    saveTasks(tasks);
    IO.println("Đã hoàn thành task " + oneBasedIndex + ".");
}

void removeTask(int oneBasedIndex) throws IOException {
    List<Task> tasks = loadTasks();
    int index = checkedIndex(oneBasedIndex, tasks);
    Task removed = tasks.remove(index);
    saveTasks(tasks);
    IO.println("Đã xóa: " + removed.description());
}

List<Task> loadTasks() throws IOException {
    if (Files.notExists(dataFile)) {
        return new ArrayList<>();
    }

    List<Task> tasks = new ArrayList<>();
    for (String line : Files.readAllLines(dataFile, StandardCharsets.UTF_8)) {
        tasks.add(decodeTask(line));
    }
    return tasks;
}

void saveTasks(List<Task> tasks) throws IOException {
    List<String> lines = new ArrayList<>();
    for (Task task : tasks) {
        lines.add(encodeTask(task));
    }

    Files.write(
            dataFile,
            lines,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);
}

String encodeTask(Task task) {
    String encoded = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(task.description().getBytes(StandardCharsets.UTF_8));
    return (task.done() ? "1:" : "0:") + encoded;
}

Task decodeTask(String line) throws IOException {
    if (line.length() < 2
            || line.charAt(1) != ':'
            || (line.charAt(0) != '0' && line.charAt(0) != '1')) {
        throw new IOException("Dòng dữ liệu task không đúng định dạng.");
    }

    byte[] bytes;
    try {
        bytes = Base64.getUrlDecoder().decode(line.substring(2));
    } catch (IllegalArgumentException e) {
        throw new IOException("Task có Base64 không hợp lệ.", e);
    }

    String description = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();

    if (description.isBlank()) {
        throw new IOException("Task có nội dung rỗng.");
    }

    return new Task(line.charAt(0) == '1', description);
}

int parseIndex(String value) {
    try {
        int index = Integer.parseInt(value);
        if (index < 1) {
            throw new IllegalArgumentException("Số thứ tự phải bắt đầu từ 1.");
        }
        return index;
    } catch (NumberFormatException e) {
        throw new IllegalArgumentException("Số thứ tự phải là số nguyên.", e);
    }
}

int checkedIndex(int oneBasedIndex, List<Task> tasks) {
    if (oneBasedIndex < 1 || oneBasedIndex > tasks.size()) {
        throw new IllegalArgumentException("Không có task số " + oneBasedIndex + ".");
    }
    return oneBasedIndex - 1;
}

void requireArgCount(String[] args, int expected) {
    if (args.length != expected) {
        throw new IllegalArgumentException("Số lượng đối số không đúng.");
    }
}

void requirePartCount(String[] parts, int expected) {
    if (parts.length != expected) {
        throw new IllegalArgumentException("Thiếu hoặc thừa tham số cho lệnh.");
    }
}

void showHelp() {
    IO.println("Cách dùng:");
    IO.println("  java TaskCli.java add \"Nội dung công việc\"");
    IO.println("  java TaskCli.java list");
    IO.println("  java TaskCli.java done <số-thứ-tự>");
    IO.println("  java TaskCli.java remove <số-thứ-tự>");
    IO.println("  java TaskCli.java path");
    IO.println("  java TaskCli.java");
}
~~~

### Reading the Program Structure

| Component | Role |
| --- | --- |
| `record Task(...)` | Data type storing task status and description. |
| `dataFile` | Instance field holding the data file location. |
| `void main(String[] args)` | Instance main receiving subcommands from the launcher. |
| `run(...)` | Dispatches commands run from the command line. |
| `interactive()` | Console loop using `IO.readln`. |
| `loadTasks()` / `saveTasks()` | Reads/writes the file using `Files`. |
| `encodeTask()` / `decodeTask()` | Converts tasks between objects and the single-line format. |
| `parseIndex()` / `checkedIndex()` | Validates input and task indices. |

### Why Can `record Task` Be Placed Here?

A compact source file allows declaring member types at the top level. `Task` becomes a member type of the implicit class, not an independent top-level class in a package. A record automatically generates its constructor and accessors; the restriction on declaring constructors applies to the implicit class, not to the compiler-generated constructor of a record member.

## 11. Running the Program Directly in Source-File Mode

Open a terminal in the directory containing `TaskCli.java`, then run:

~~~bash
# Add a task
java --source 25 TaskCli.java add "Ôn tập compact source files"

# Add a task with Vietnamese accents
java --source 25 TaskCli.java add "Thực hành đọc ghi file UTF-8"

# List tasks
java --source 25 TaskCli.java list

# Mark task 1 as done
java --source 25 TaskCli.java done 1

# Remove task 2
java --source 25 TaskCli.java remove 2

# View the data file path
java --source 25 TaskCli.java path
~~~

If no command-line arguments are passed, the program enters interactive mode:

~~~bash
java --source 25 TaskCli.java
~~~

Then enter:

~~~text
tasks> add Chuẩn bị bài thuyết trình
tasks> add Kiểm tra ví dụ Java 25
tasks> list
tasks> done 1
tasks> list
tasks> quit
~~~

In source-file mode, the launcher compiles the source and then runs the program. Arguments appearing after the file name are passed to `main(String[] args)`. The `--source 25` option locks the source/API level of the program to Java 25; when running on JDK 25, you can omit this option if the `.java` file extension is enough for the launcher to select source-file mode.

No `--enable-preview` is needed, because JEP 512 is final in Java 25.

### Source-File Mode Is Not the Same as Compact Source File

- Source-file mode is how the `java` launcher compiles and runs a source file directly; that file may contain a regular class.
- Compact source file is the language syntax that lets you declare members without writing an enclosing class.

A traditional class file can also be run with `java SomeClass.java`. Conversely, a compact source file can be pre-compiled with `javac` and the resulting class file can be run.

## 12. Running with `javac` After Compilation

A compact source file can also be compiled beforehand like a regular Java file:

~~~bash
javac --release 25 -d out TaskCli.java
~~~

Then run the class generated by the compiler:

~~~bash
java -cp out TaskCli add "Viết báo cáo"
java -cp out TaskCli list
~~~

In this approach, the compiler typically uses the basename of the file as the entry-point class name. That class name is an implementation detail of the implicit class; do not use that name to reference the class from other source code.

When you need to package the application into a JAR, consider migrating to an explicit class with a package and a stable entry point. This gives the manifest, API, tests, and build tools a clear class name.

## 13. Analyzing the Command-Line Arguments Flow

The launcher passes all arguments after the source file or class name as elements of `String[] args`.

Example:

~~~bash
java TaskCli.java add "Hoàn thiện bài tập Java"
~~~

The `args` array contains:

| Index | Value |
| ---: | --- |
| `args[0]` | `add` |
| `args[1]` | `Hoàn thiện bài tập Java` |

The shell processes quotes before passing arguments to the JVM. If quotes are omitted, a phrase with spaces may be split into multiple arguments. That is why TaskCli requires the task description to be a single quoted argument.

`String[] args` is input from the caller, not a place to store application state. Each time a new command runs, the JVM initializes a fresh program; data across runs is persisted in the file.

## 14. Distinguishing Console I/O and File I/O

The two types of I/O in this lab have separate responsibilities:

| Need | API | Source/Destination |
| --- | --- | --- |
| Display prompt | `IO.readln(String)` | Standard output and standard input |
| Read interactive command | `IO.readln()` | Standard input |
| Display list | `IO.println(...)` | Standard output |
| Build file path | `Path.of(...)` | File location descriptor |
| Check file | `Files.notExists(...)` | File system |
| Read task data | `Files.readAllLines(...)` | File system |
| Write task data | `Files.write(...)` | File system |

Do not use `IO.readln()` to read files, and do not use `Files.readAllLines()` to read keyboard input. Choosing the right API for the data source/destination keeps code clear and easy to test.

## 15. Why Specify UTF-8 for Files?

Tasks may contain Vietnamese characters, emojis, or non-ASCII characters. Therefore, when converting Strings to bytes and back, the program must use the same charset.

In the code:

~~~java
task.description().getBytes(StandardCharsets.UTF_8);
Files.readAllLines(dataFile, StandardCharsets.UTF_8);
Files.write(dataFile, lines, StandardCharsets.UTF_8, options);
~~~

JDK 18 and later already use UTF-8 as the default charset across platforms, but specifying the charset explicitly remains good practice for file formats and protocols. It documents the data contract clearly and does not depend on the runtime environment or configuration changes.

For the console, `IO.readln` uses the charset specified by the `stdin.encoding` system property; if the property is missing or the charset cannot be loaded, UTF-8 is used. This is separate from the charset that TaskCli chooses for files.

## 16. Why Use URL-Safe Base64 for Task Content?

If each task were stored directly on one line:

~~~text
Học Java
Đọc tài liệu
Hoàn thành bài tập
~~~

then content with newline characters would break the structure. If a status prefix like `[x]` were added at the start of the line, task content could cause ambiguity during parsing.

TaskCli encodes the UTF-8 bytes with URL-safe Base64 and prepends a character status byte:

~~~text
0:SG9jIEphdmE
1:SG9hbiB0aGFuaCBiYWk
~~~

Advantages:

- Every task always stays on a single line.
- Vietnamese content is preserved via UTF-8.
- The `:` delimiter appears only at the status position.
- URL-safe Base64 uses neither newlines nor the file's delimiter character.

Base64 is only encoding, not encryption. Do not use this file to store passwords, tokens, or private keys.

## 17. Data Validation and Error Handling

A good CLI needs to handle invalid inputs:

| Situation | Check in TaskCli |
| --- | --- |
| Missing/empty task content | `description.isBlank()` |
| Non-integer index entered | `Integer.parseInt` catching `NumberFormatException` |
| Index less than 1 entered | `parseIndex` |
| Non-existent task index entered | `checkedIndex` |
| File does not exist yet | `Files.notExists` returns true, uses an empty list |
| File has invalid status or delimiter | `decodeTask` throws `IOException` |
| Corrupted Base64 | `Base64.getUrlDecoder()` throws `IllegalArgumentException`, converted to `IOException` |
| Invalid UTF-8 bytes | `CharsetDecoder` uses `CodingErrorAction.REPORT` |

Do not silently skip corrupted data lines. If an application skips bad data and writes the file back out, the user can lose data without knowing. TaskCli fails with an error so the user can inspect the file.

### Why Decode UTF-8 with `REPORT`?

`new String(bytes, UTF_8)` can replace invalid UTF-8 bytes with a replacement character. For a structured data file, that can hide data corruption. `CharsetDecoder` combined with `CodingErrorAction.REPORT` turns the error into a `CharacterCodingException`, which is then handled as an I/O error.

## 18. Limitations of This TaskCli Version

This is a small practice tool with several intentional limitations:

- `Files.readAllLines` loads the entire file into memory; suitable for small lists, not for millions of records.
- Every change rewrites the entire file; suitable for small data, not for concurrent updates from multiple processes.
- No file locking or atomic replacement is used; two commands running simultaneously may overwrite each other's changes.
- The file is stored in the home directory unencrypted.
- The program has no database, transactions, or backups.
- A compact source file resides in the unnamed package, which is not ideal for multi-module applications or reusable APIs.

When expanding, you can move storage to SQLite/JDBC, add file locking, or write via a temporary file followed by an atomic move. When an application grows to have multiple domain types, packages, and modules, migrate to explicit classes and separate responsibilities into service/repository layers.

## 19. When Should You Migrate a Compact Source File to a Regular Class?

A compact source file is useful when a program is small, standalone, and does not yet need a public API. As the program grows, several signs indicate it is time to migrate:

- Needing multiple source files and named packages.
- Needing to expose types for other modules to use.
- Needing dependency injection, plugins, or service providers.
- Needing multiple constructors or explicit object lifecycle management.
- Needing a stable public API and Javadoc.
- Needing to separate CLI, domain, persistence, and configuration responsibilities.

The migration is straightforward: keep the imports, wrap the remaining members in an explicit class, and name the class according to project conventions. Example regular class structure:

~~~java
package com.example.tasks;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class TaskCli {
    public static void main(String[] args) throws IOException {
        // Call the application service.
    }
}
~~~

When migrating to a regular class, the entire `java.base` module is no longer automatically imported as in a compact source file; add the needed imports. You may keep an instance `main` if desired, but explicit classes commonly use `public static void main(String[] args)` for packaged application entry points and broad tooling compatibility.

## 20. Extension Exercises

### Exercise A — Add the `clear` Command

Add a `clear` command to remove all tasks. Require confirmation before writing an empty file.

**Pass criteria:** use `IO.readln` to read confirmation, handle EOF, and call `saveTasks` only after the user agrees.

### Exercise B — Add the `find` Command

Add `find <keyword>` to filter tasks by keyword case-insensitively.

**Pass criteria:** use `String.contains` after normalizing with `toLowerCase(Locale.ROOT)`, while preserving the original text when displaying.

### Exercise C — Add Creation Timestamp

Extend the record to `Task(boolean done, String description, Instant createdAt)`. Update the storage format and validate old data.

**Pass criteria:** use `Instant` for absolute timestamps, without parsing date strings using the machine locale.

### Exercise D — Add Completion Filters

Add `list --done` and `list --open`.

**Pass criteria:** separate command-line argument parsing from display logic to avoid duplicate code.

### Exercise E — Migrate to Explicit Classes

Create a `TaskCli` class in a named package. Move the record and persistence code into appropriate types.

**Pass criteria:** explain the differences between unnamed and named packages, implicit and explicit classes, and implicit `java.base` imports vs. regular imports.

### Exercise F — Test Corrupted Files

Manually edit a line in the data file to create an invalid status, invalid Base64, or invalid UTF-8. Run `list` and observe the error.

**Pass criteria:** the program does not silently discard corrupted data or overwrite the file unhandled.

## 21. Self-Assessment Checklist

- [ ] `TaskCli.java` has no package declaration or enclosing class.
- [ ] Has an instance `void main(String[] args)` and the launcher can invoke it.
- [ ] The program uses `IO.readln`/`IO.println` for terminal interaction.
- [ ] Does not mix `IO.readln` with another reader on `System.in`.
- [ ] Uses `Path` and `Files` for file I/O.
- [ ] Specifies UTF-8 when reading and writing files.
- [ ] Can add, list, complete, and remove tasks.
- [ ] Data persists after the JVM exits and restarts.
- [ ] Invalid input and corrupted data files are reported clearly.
- [ ] Understands the limits of compact source files and knows when to migrate to regular classes/packages.

## 22. Official References

- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): specification and goals of the final feature in Java 25.
- [Compact Source Files and Instance Main Methods — Java SE 25 Language Guide](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): implicitly declared classes, `main`, IO, automatic `java.base` import, and how to evolve programs.
- [The java Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): source-file mode, `--source`, and argument passing.
- [Class IO — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): `readln`, `print`, and `println`.
- [Files — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): reading/writing files, `readAllLines`, and `write`.
- [Path — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html): creating and manipulating paths.
- [StandardCharsets — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard UTF-8 charset.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): module import declarations also finalized in Java 25; compact source files automatically import public types from `java.base`.

**Currency note:** Compact source files and instance main methods are a final feature as of Java 25 under JEP 512, requiring no preview flag. `java.lang.IO`, `Path`, and `Files` are current Java SE APIs. This lab uses explicit UTF-8 for file data and limits compact source files to a standalone utility; when you need packages, reusable APIs, or modularization, migrate to regular classes.

**Deliverables:** a runnable `TaskCli.java` file on JDK 25, screenshots or logs of add/list/done/remove commands, the UTF-8 data file after execution, and an explanation of how the launcher instantiates `main` and how file I/O preserves data across runs.
