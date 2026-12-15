# Package, Class Name, and Scalability Limitations of Compact Source Files

A compact source file makes it easy to write small programs with minimal surrounding boilerplate. When a program needs a shared API, multiple packages, or complex object lifecycles, understanding the limits of this form will help you choose when to switch to explicitly declared classes.

Within the scope of learning Java 22 features that remain useful in modern Java, two milestones should be distinguished: Java 22 provided **Implicitly Declared Classes and Instance Main Methods** as a preview under JEP 463; Java 25 standardized this direction with **Compact Source Files and Instance main Methods** under JEP 512. The practical examples below use **JDK 25 or later** as the baseline and do not require enabling preview for this feature. See [Oracle's summary of Java language changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html).

## 1. Compact Source Files Still Have an Enclosing Class

Save the following example in `StudyReport.java`:

```java
import java.util.List;

void main() {
    var durations = List.of(45, 30);
    System.out.println("Tong phut hoc: " + totalMinutes(durations));
}

int totalMinutes(List<Integer> durations) {
    return durations.stream().mapToInt(Integer::intValue).sum();
}
```

Run with JDK 25 or later:

```shell
java StudyReport.java
```

Expected output:

```text
Tong phut hoc: 75
```

`main` and `totalMinutes` are members of an implicitly declared top-level class. `import` lines are still allowed. Methods do not become global functions that can be called directly from any other file. This is the structure of a *compact compilation unit*, per [JLS §7.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3).

You can extract a calculation out of `main` as shown above for readability. However, having extra helper methods does not create an API with a well-defined type name for other components to use.

## 2. Package Limitations

### Cannot Add a Package While Keeping the Compact Form

The following example is **invalid**:

```java
package com.example.learning;

void main() {
    System.out.println("Bao cao hoc tap");
}
```

Compact source file syntax has no place for a `package` declaration. The implicit class belongs to the **unnamed package**, often called the default package. To use `com.example.learning`, you must explicitly declare an enclosing class.

Moving the file into a `com/example/learning` directory also does not automatically create a package declaration for it. The unnamed package has no subpackages. Under the standard classpath execution model, this is also not the way to build packages for inclusion in a JPMS named module. See [JLS §7.4.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.4.2).

### Libraries with Packages Can Still Be Used

The dependency direction to distinguish is:

```text
Compact source file  ── uses ────────>  public types in named packages
Packaged code        ── calls API ───>  named classes with explicit packages
```

The first example uses `java.util.List` normally. For external libraries, the class must still be accessible and the dependency must be present in the appropriate runtime/compile configuration; an `import` statement does not download libraries automatically.

In the opposite direction, code in a named package cannot explicitly reference a class in the unnamed package. Adding `public` before a method in a compact file does not bridge this boundary. This restriction is explained in [Oracle's guide on implicitly declared classes](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html).

**Design consequence:** if the formula for total study time must be called by both a web application and a command-line tool, place the formula in a service class with a package. The compact file can serve as the launcher that calls that class.

## 3. Class Name Limitations

### The File Name Serves the Launch Tool

With typical JDK implementations, `StudyReport.java` is compiled into a class named `StudyReport`. You can use two steps:

```shell
javac StudyReport.java
java StudyReport
```

The second command selects the initial class to launch. Do not write the `.class` extension in this command. The convention of using the file name without its extension to select the implicit class is described in [JLS §12.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1).

You should name the file with a readable Java identifier, such as `StudyReport.java`. When renaming the file, update launch commands, IDE configurations, and related documentation.

### That Name Does Not Become a Type for Self-Reference

A common point of confusion is that the implicit class has a name at the system level, but its implicit declaration has an **empty name scope** in source code. Do not use the file name as the type name of the enclosing class. This rule is in [JLS §6.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3).

The following example is **invalid** if `NameDemo.java` is a compact source file and no other `NameDemo` type exists:

```java
void main() {
    var another = new NameDemo();
}
```

Similarly, do not design code such as `StudyReport report`, `StudyReport.class`, or `StudyReport::someStaticMethod` to reference the implicit class. The name recognized by the launcher does not create an explicit type declaration in the program.

If you only need the currently running object, you can still use `this` inside an instance method. This is a valid example, also saved separately in `NameDemo.java`:

```java
void main() {
    Runnable action = this::printMessage;
    action.run();
    System.out.println(this.getClass().getSimpleName());
}

void printMessage() {
    System.out.println("Dang tao bao cao");
}
```

With the JDK and file name above, the expected output is:

```text
Dang tao bao cao
NameDemo
```

`this::printMessage` binds to an existing object. `getClass()` inspects the class at runtime; it does not create a type name usable in variable declarations. Oracle's documentation confirms the ability to use `this` and method references to instance methods in [the section on creating compact source files](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html).

In a development team, treat the need to pass the enclosing class's object across an API as a signal to switch to a named class. This makes calls, parameter types, and object responsibilities explicit in the code.

## 4. Limitations When Trying to Extend the Enclosing Class

The following constraints apply to the **implicit class**, per [JLS §8.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8):

| Need | Limitation of the Implicit Class |
| --- | --- |
| Allow other classes to subclass it | The class is `final` |
| Extend a custom superclass | Its direct superclass is `Object` |
| Have the enclosing class implement an interface | It has no direct superinterfaces |
| Expose the class as an API | The class has package access |
| Define custom constructors | Only has the compiler-generated default constructor |
| Write `{ ... }` or `static { ... }` blocks directly outside methods | Cannot declare instance/static initializers for the implicit class |
| Contain only utility functions | Must declare at least one `main` candidate |

Field initializers are still allowed, for example `int defaultMinutes = 25;`. This is initialization directly inside a field declaration, which differs from a standalone initializer block.

A `private void main()` method is not a `main` candidate. The `void main()` form used in this lesson meets the requirement; the familiar `public static void main(String[] args)` form can also still be used. Candidate conditions are specified in [JLS §12.1.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4).

### Nested Classes Still Have Their Own Capabilities

The restrictions above do not forbid declaring a named member class to perform work. The following standalone example is saved in `TaskDemo.java`:

```java
void main() {
    Runnable task = new StudyTask("On tap record");
    task.run();
}

static final class StudyTask implements Runnable {
    private final String title;

    StudyTask(String title) {
        this.title = title;
    }

    @Override
    public void run() {
        System.out.println(title);
    }
}
```

The constructor and `implements Runnable` belong to `StudyTask`, an explicitly declared class. They do not change the constructor or interfaces of the enclosing class. See member class rules in [JLS §8.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.5).

This example is suitable for grouping an internal task. If `StudyTask` becomes a concept used by multiple components, consider extracting it into a file with a clear package instead of continuing to nest more responsibilities inside the entry point.

## 5. Scalability Is Not Determined by Line Count

There is no threshold such as "over 100 lines makes a compact file invalid." You can still add fields, methods, and member types; type declarations placed in a compact file are members of the implicit class and do not automatically become independent top-level classes. See [compilation unit structure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3).

In terms of design, look at the **relationships between components**:

| Situation | Appropriate Organization |
| --- | --- |
| Computation exercises, small illustrative programs | Keep the compact file, give helper functions clear names |
| Personal tool with a few processing steps | Can keep the entry point compact and call helper classes |
| Formula called by multiple applications | Extract a named service class with a package |
| Need to create multiple objects with different configurations | Declare explicit classes and constructors |
| Need to organize APIs, packages, or named modules | Move relevant parts into explicit class/package structure |
| Want to unit test business logic independently of running the program | Put business logic into a class that can be instantiated and called directly |

These are architectural selection criteria, not performance limits or file-count caps imposed by the feature. A program with a compact entry point can still call many other classes. Conversely, simply wrapping hundreds of lines in `class App` does not by itself improve separation of responsibilities.

In the study report example, the signal to split out classes is when total duration must be calculated for both a CLI report and another screen, or when data/configuration needs to be passed via a constructor. Simply adding another line to print output usually does not create that need.

## 6. Converting the Example to Named Classes and a Package

The goal is to move the calculation into a reusable component while keeping the entry point easy to read. The code snippets below show the contents of the two new files for learners practicing.

Directory structure:

```text
src/
└── com/
    └── example/
        └── learning/
            ├── StudyReport.java
            └── StudySummary.java
```

Contents of `src/com/example/learning/StudySummary.java`:

```java
package com.example.learning;

import java.util.List;

public final class StudySummary {
    public int totalMinutes(List<Integer> durations) {
        return durations.stream().mapToInt(Integer::intValue).sum();
    }
}
```

Contents of `src/com/example/learning/StudyReport.java`:

```java
package com.example.learning;

import java.util.List;

public class StudyReport {
    void main() {
        var summary = new StudySummary();
        var durations = List.of(45, 30);
        System.out.println("Tong phut hoc: " + summary.totalMinutes(durations));
    }
}
```

The example assumes the list and its elements are non-`null`, and values are small, non-negative numbers of minutes. Input validation rules can be added inside `StudySummary` depending on real requirements.

In the directory containing `src`, run with JDK 25 or later:

```shell
javac -d out src/com/example/learning/StudySummary.java src/com/example/learning/StudyReport.java
java -cp out com.example.learning.StudyReport
```

The expected output remains:

```text
Tong phut hoc: 75
```

After the conversion, the program has three structural differences:

1. `StudyReport` is an explicitly declared class belonging to `com.example.learning`.
2. `StudySummary` has a type name usable in parameter declarations, variables, and constructor calls; code in other packages can use this `public` API when dependencies and access rights allow.
3. The calculation can be called directly in tests or from another entry point without having to run `main` to get the result.

`void main()` remains valid inside a **named class** on JDK 25 and later. Instance main does not depend on omitting the class declaration; the launch rules are described in [JLS §12.1.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4). For a named class using instance main, ensure object creation at launch satisfies the launcher's rules; the example above uses the default constructor.

The compilation example explicitly selects the initial class by its fully qualified name in the `java -cp` command. This is the classpath launch approach described in [the java command documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).

### You Can Keep a Compact File as the Entry Point

If you only want to reuse business logic, you do not have to convert the entire program at once. After compiling `StudySummary` into `out`, a separate `QuickReport.java` can still be written as:

```java
import com.example.learning.StudySummary;
import java.util.List;

void main() {
    var summary = new StudySummary();
    System.out.println(summary.totalMinutes(List.of(45, 30)));
}
```

Run in the directory containing `QuickReport.java` and `out`:

```shell
java --class-path out QuickReport.java
```

Expected output is `75`. In source-file mode, the classpath provides the compiled helper class; see [source-file mode of the java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).

This option is useful when multiple small tools call a shared library: each tool keeps its orchestration short, while business logic has its own place for definition and testing.

## 7. Misconceptions to Avoid

- **"If you don't write class, the program has no class."** Members still belong to an implicitly declared class; this is not a global function model.
- **"You can add package at the top and keep the bare functions."** To declare a package, add an enclosing class and switch to an ordinary compilation unit.
- **"If `java StudyReport` runs, you can call `new StudyReport()`."** The launcher's class selection name and type name scope in source code are two separate mechanisms.
- **"Adding `public` to `main` turns the class into a public API."** A method's access level does not change the structure and package of the enclosing class.
- **"Switching to a named class requires removing instance `main`."** On the Java 25 baseline, you can continue using instance `main` with named classes.

## 8. Applying This to the Study Report

For an exercise that simply reads a list of durations and prints a total, the compact `StudyReport.java` is sufficient. When the same calculation is used in multiple places, putting it into a packaged `StudySummary` tells callers which object to instantiate and which method to call. When an object needs its own constructors, interfaces, or inheritance relationships, declare an explicit class for that component.

This growth path retains the simple starting benefits of the feature previewed in Java 22 while using the standardized form to continue developing on modern Java.