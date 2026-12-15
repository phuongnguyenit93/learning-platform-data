# From JEP 463 in Java 22 to Official Compact Source Files Starting in JDK 25

## Feature Goals

A small Java program often has to start with quite a bit of structure that beginners do not need right away:

```java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
```

Just to print a line of text, learners already have to become familiar with a class declaration, the `public` access modifier, the `static` method, and the `String[]` parameter. These constructs are necessary in many real-world programs, but they can obscure foundational concepts such as variables, expressions, conditionals, loops, and methods.

**Compact Source Files** together with **Instance Main Methods** make it possible to write a small program using declarations at the top level of a file. The compiler still generates a Java class behind the scenes; the author simply does not have to declare that class up front. This is still Java, not a separate language or dialect.

The feature is designed for learning and for small, standalone programs. When a program needs a reusable API, packages, multiple classes, or an explicit object-oriented structure, you can transition to an explicit class declaration.

## Evolution from Preview to Official Feature

The name and several details of the feature changed across preview releases. The key milestones are:

| Version | JEP | Status and Notable Points |
|---|---|---|
| JDK 21 | [JEP 445](https://openjdk.org/jeps/445) | First preview, when the feature was still named *Unnamed Classes and Instance Main Methods*. |
| JDK 22 | [JEP 463](https://openjdk.org/jeps/463) | Second preview under the name *Implicitly Declared Classes and Instance Main Methods*. A source file can implicitly declare a class; the class name is chosen by the implementation environment. The `main` selection rules also prioritize a method with a `String[]` parameter if present. |
| JDK 23 | [JEP 477](https://openjdk.org/jeps/477) | Third preview. Added automatic import of public types belonging to packages exported by `java.base` and the static I/O methods of `java.io.IO`. |
| JDK 24 | [JEP 495](https://openjdk.org/jeps/495) | Fourth preview, renamed to *Simple Source Files and Instance Main Methods*. This was still a preview stage. |
| JDK 25 | [JEP 512](https://openjdk.org/jeps/512) | The feature was finalized and became an official part of Java. The final name is *Compact Source Files and Instance Main Methods*. The `IO` API was moved to `java.lang` and its static methods are no longer automatically imported. |

Therefore, JEP 463 is an important milestone in the development of the feature, but code used today should follow the stable specification from JDK 25. With JDK 25 and later, there is no need to enable preview to use compact source files or instance `main` methods.

## How Is a Compact Source File Understood?

A source file becomes a **compact source file** when it contains a method declared outside an explicit class declaration. Fields, methods, and member class declarations at the top level of the file are treated as members of an implicitly declared class.

For example, the file `HelloWorld.java` may contain only:

```java
void main() {
    System.out.println("Hello, Java!");
}
```

The compiler implicitly declares a top-level class to contain the `main` method. Some key characteristics to remember:

- The implicit class is `final`, has package access, and belongs to the unnamed package.
- The class extends `java.lang.Object` and does not directly implement any interface.
- The class has a default no-argument constructor; you cannot explicitly declare another constructor for the implicit class.
- Fields and methods written outside an explicit class become members of the implicit class. According to standard Java member rules, they have package access by default and are instance members unless marked `static`.
- The file must have a `main` method that can be invoked by the Java launcher.
- Source code cannot reference the implicit class by name. The generated class file name is an implementation detail, not a class name for other code to use.

`import` declarations are still placed at the top of the file. A compact source file does not declare a `package`; the implicit class belongs to the unnamed package. Classes in the unnamed package cannot be referenced directly from a named package.

## Instance Main Method and Launch Rules

In traditional Java, the familiar entry point is `public static void main(String[] args)`. Since JEP 463, the Java launcher additionally supports `main` forms that can be instance methods, are not required to be `public`, and may take no parameters.

In a compact source file in JDK 25, the following basic forms can all be selected as the entry point:

```java
// Instance main, taking no parameters
void main() {
    IO.println("Hello!");
}
```

```java
// Instance main, receiving command-line arguments
void main(String[] args) {
    if (args.length == 0) {
        IO.println("Please pass a user name as an argument.");
        return;
    }
    IO.println("Hello, " + args[0]);
}
```

The selected method must have return type `void` and an access level that the launcher can invoke: `public`, `protected`, or package access. The method may be `static` or an instance method.

When multiple candidates exist, the launcher applies the following order:

1. Select `main(String[] args)` if a suitable and accessible method exists.
2. Otherwise, select `main()` if a suitable and accessible method exists.
3. If no suitable method exists, the launch process reports an error.

If the selected method is `static`, the launcher invokes it directly. If it is an instance method, the launcher creates an instance using the class's no-argument constructor and then invokes `main` on that newly created instance. For an implicit class, this constructor is the default constructor provided by Java.

Because methods and fields in a compact source file are instance members by default, they can call and use each other without declaring `static`:

```java
String greeting() {
    return "Welcome to Java";
}

void main() {
    IO.println(greeting());
}
```

## Automatic Imports from the `java.base` Module

In a compact source file, Java automatically imports on demand all publicly accessible top-level classes and interfaces from the packages exported by the `java.base` module. The effect is equivalent to having an `import module java.base;` declaration at the top of the file.

As a result, you can use many common types such as `List`, `Map`, `ArrayList`, `Arrays`, `Stream`, and `LocalDate` without writing separate imports, provided those types belong to packages exported by `java.base`.

The following example uses `List` and `Map` without declaring imports:

```java
void main() {
    List<String> languages = List.of("Java", "Kotlin", "Scala");
    Map<String, Integer> lengths = new HashMap<>();

    for (String language : languages) {
        lengths.put(language, language.length());
    }

    lengths.forEach((language, length) ->
        IO.println(language + ": " + length));
}
```

This automatic import applies only to packages exported by `java.base`. It does not automatically import other modules such as `java.sql` or `java.desktop`; types belonging to other modules/packages still require appropriate import declarations and corresponding module configuration when needed.

## Simple I/O with `java.lang.IO` in JDK 25

JDK 25 provides the `java.lang.IO` class with static methods for line-oriented text input and output:

| Method | Purpose |
|---|---|
| `IO.print(value)` | Writes the string representation of the value to standard output without automatically appending a line terminator. |
| `IO.println(value)` | Writes the value and then appends a line separator. |
| `IO.println()` | Writes only a line separator. |
| `IO.readln()` | Reads a line from standard input. |
| `IO.readln(prompt)` | Displays a prompt and then reads a line from standard input. |

Example of reading a name and printing a greeting:

```java
void main() {
    String name = IO.readln("Your name: ");
    IO.println("Hello, " + name + "!");
}
```

`IO` belongs to the `java.lang` package, so the class name is automatically imported like other types in this package. However, the `static` methods of `IO` are **not** automatically static-imported in JDK 25. Therefore, call `IO.println(...)` and `IO.readln(...)`, or explicitly write `import static java.lang.IO.*;` if you want to call the methods without the class name.

This point differs from preview releases before JDK 25. JDK 23 and JDK 24 used `java.io.IO` and automatically static-imported that class's methods; preview code written as `println(...)` or `readln(...)` without a class prefix needs to be updated when migrating to JDK 25. The `java.lang.IO` API in JDK 25 is based on `System.in` and `System.out`.

`IO` is a utility for basic I/O in small examples. When you need file processing, data formatting, encodings, or complex I/O streams, choose the appropriate API in Java I/O rather than forcing these single-line read/write methods into every situation.

## Complete Example Running on JDK 25 or Later

Create a file `CourseIntro.java` with the following contents:

```java
String course = "Java 25";
List<String> topics = List.of(
    "Compact Source Files",
    "Instance Main Methods",
    "java.lang.IO"
);

void main() {
    IO.println("Topic: " + course);
    printTopics();

    String learner = IO.readln("Learner name: ");
    IO.println("Hello, " + learner + "!");
}

void printTopics() {
    for (String topic : topics) {
        IO.println("- " + topic);
    }
}
```

This example demonstrates the main points:

- No need to declare `class`, `package`, or `public static void main`.
- `List` and `String` can be used without separate imports.
- `course`, `topics`, `main`, and `printTopics` are members of the implicit class.
- `main` and `printTopics` are instance methods, so they can call each other directly.
- I/O uses `IO.println` and `IO.readln` according to the stable API from JDK 25.

Check the active JDK and run the file from the directory containing it:

```shell
java --version
java CourseIntro.java
```

The Java launcher compiles the source file and then runs the program. If you want to generate class files first, you can use:

```shell
javac CourseIntro.java
java CourseIntro
```

Use JDK 25 or later to compile compact source file syntax without enabling preview. The command `java CourseIntro.java` uses the Java launcher's source-file mode; source-file mode itself and compact source file syntax are two separate capabilities that can be used together.

## When to Use It and When to Transition to an Explicit Class?

A compact source file is suitable when a program has a clear entry point, few components, and no need to expose a class for code in other packages to reuse. Typical situations include:

- Initial exercises on variables, conditionals, loops, and methods.
- Examples demonstrating an API or a short algorithm.
- Small, standalone command-line programs.
- Quickly trying out a piece of Java without needing to design packages and class structure yet.

When a program needs to be organized into multiple reusable components, you should declare explicit classes. The implicit class belongs to the unnamed package, cannot be referenced by name from other source code, and cannot define its own constructors. The `javadoc` tool also cannot generate API documentation for the implicit class itself because it provides no API accessible from other classes.

You can turn the members of a compact source file into members of an ordinary class by placing them inside a `class` declaration. When converting, add the necessary imports: automatic import from `java.base` is a rule specific to compact source files and does not automatically apply to a source file with an explicit class.

For example, the small program above can evolve into:

```java
import java.util.List;

public class CourseIntro {
    private final String course = "Java 25";
    private final List<String> topics = List.of(
        "Compact Source Files",
        "Instance Main Methods",
        "java.lang.IO"
    );

    void main() {
        IO.println("Topic: " + course);
        for (String topic : topics) {
            IO.println("- " + topic);
        }
    }
}
```

This is an explicitly declared class, so it has the name `CourseIntro` and can be organized in packages like ordinary Java classes. The example still uses an instance `main`, a capability that became an official feature starting in JDK 25.

## References

- [JEP 463 — Implicitly Declared Classes and Instance Main Methods (JDK 22, Second Preview)](https://openjdk.org/jeps/463)
- [JEP 477 — Implicitly Declared Classes and Instance Main Methods (JDK 23, Third Preview)](https://openjdk.org/jeps/477)
- [JEP 495 — Simple Source Files and Instance Main Methods (JDK 24, Fourth Preview)](https://openjdk.org/jeps/495)
- [JEP 512 — Compact Source Files and Instance Main Methods (JDK 25)](https://openjdk.org/jeps/512)
- [Oracle Java 25 Language Guide: Compact Source Files and Instance `main` Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html)
- [Java SE 25 API: `java.lang.IO`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html)
