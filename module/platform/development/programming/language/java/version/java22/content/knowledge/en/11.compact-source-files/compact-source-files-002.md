# Writing Small Programs with Instance Main and Reducing Boilerplate Declarations

Starting from Java 25, you can write a small Java program without an explicit @@BT@@class@@BT@@ declaration, without writing @@BT@@public static void main(String[] args)@@BT@@, and without having to declare @@BT@@static@@BT@@ for every helper method. The two capabilities that work together are the *compact source file* and the *instance main method*.

This is an official language feature under JEP 512, finalized in JDK 25. JDK 27 continues to support this syntax as a stable feature; @@BT@@--enable-preview@@BT@@ is not required. This article uses the current API state of JDK 27 and is compatible with JDK 25 LTS.

At the time of writing (November 25, 2026), JDK 27 was released GA on September 15, 2026 and JDK 25 is the latest LTS release. The examples in this article use the final syntax of Java 25 and can be compiled and run on JDK 27.

## 1. From Traditional Java Programs to Compact Source Files

A traditional Hello World program usually requires declaring a class and a main method:

@@BT@@@@BT@@@@BT@@java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
@@BT@@@@BT@@@@BT@@

For a program that has only a few lines, declaring a class, @@BT@@public@@BT@@, @@BT@@static@@BT@@, and @@BT@@String[] args@@BT@@ can force beginners to confront many concepts before writing their first piece of logic.

A compact source file lets you write fields and methods directly at the top level of the file:

@@BT@@@@BT@@@@BT@@java
void main() {
    IO.println("Hello, Java!");
}
@@BT@@@@BT@@@@BT@@

This file can be saved as @@BT@@HelloWorld.java@@BT@@ and run with:

@@BT@@@@BT@@@@BT@@bash
java HelloWorld.java
@@BT@@@@BT@@@@BT@@

The @@BT@@java@@BT@@ command in source-file mode compiles and then runs the program automatically. There is no need to generate class files manually or run @@BT@@javac@@BT@@ beforehand.

## 2. What Is a Compact Source File Really?

Even without writing @@BT@@class@@BT@@, Java still creates a class for the program. When the compiler encounters fields or methods that are not inside an explicit class declaration, it places those members into an *implicitly declared class*.

An implicitly declared class has several important characteristics:

- It is a top-level @@BT@@final@@BT@@ class in the unnamed package.
- It extends @@BT@@java.lang.Object@@BT@@ and implements no interfaces.
- It has a default no-argument constructor; no additional constructor can be declared in a compact source file.
- Fields, methods, and classes written at the top level become members of this class.
- It must have a @@BT@@main@@BT@@ method that the Java launcher can invoke.

The implicit class cannot be referenced by name in source code. Therefore, a compact source file is suitable for standalone programs or small entry points; it is not a way to declare a class for other packages to import and use as a regular API.

## 3. Instance Main Method

An instance main is a @@BT@@main@@BT@@ method without the @@BT@@static@@BT@@ keyword. In a compact source file, you can write:

@@BT@@@@BT@@@@BT@@java
void main() {
    IO.println("Hello from an instance main method");
}
@@BT@@@@BT@@@@BT@@

When the Java launcher selects an instance main, the launcher creates an instance of the implicitly declared class using the default constructor and then invokes the method on that instance.

The selected main method must have return type @@BT@@void@@BT@@ and match one of two forms:

- @@BT@@main(String[] args)@@BT@@: accepts command-line arguments.
- @@BT@@main()@@BT@@: takes no parameters.

The method may be either @@BT@@static@@BT@@ or an instance method. It does not have to be declared @@BT@@public@@BT@@; for example, @@BT@@void main()@@BT@@ above is valid.

If both main methods are eligible and accessible, the launcher prioritizes the method that takes @@BT@@String[]@@BT@@. If no suitable main exists, the program cannot be launched under this protocol.

Example accepting command-line arguments:

@@BT@@@@BT@@@@BT@@java
void main(String[] args) {
    if (args.length == 0) {
        IO.println("No name was provided");
        return;
    }

    IO.println("Hello, " + args[0]);
}
@@BT@@@@BT@@@@BT@@

Running the program:

@@BT@@@@BT@@@@BT@@bash
java HelloWorld.java Linh
@@BT@@@@BT@@@@BT@@

Output:

@@BT@@@@BT@@@@BT@@text
Hello, Linh
@@BT@@@@BT@@@@BT@@

## 4. Using Instance Fields and Methods Without Declaring Static

A major benefit of instance main is that top-level fields and methods are instance members by default. The main method can call helper methods directly and read fields without having to declare all of them @@BT@@static@@BT@@.

Example:

@@BT@@@@BT@@@@BT@@java
String applicationName = "Task Tracker";
int completedTasks = 3;

String statusMessage() {
    return applicationName + ": " + completedTasks + " tasks completed";
}

void main() {
    IO.println(statusMessage());
}
@@BT@@@@BT@@@@BT@@

Here:

- @@BT@@applicationName@@BT@@ and @@BT@@completedTasks@@BT@@ are fields of the implicit class.
- @@BT@@statusMessage()@@BT@@ is an instance method.
- @@BT@@main()@@BT@@ calls @@BT@@statusMessage()@@BT@@ directly on the same instance.

This style allows a small program to share state and methods following the familiar object-oriented model. As the program grows, you can move the appropriate pieces of logic into explicitly named classes.

## 5. Reading Input and Writing Output with java.lang.IO

JDK 25 adds the @@BT@@java.lang.IO@@BT@@ class to support line-oriented console input and output. Some commonly used methods:

| Method | Purpose |
|---|---|
| @@BT@@IO.print(value)@@BT@@ | Writes content to standard output |
| @@BT@@IO.println(value)@@BT@@ | Writes content and a newline |
| @@BT@@IO.readln()@@BT@@ | Reads a line from standard input |
| @@BT@@IO.readln(prompt)@@BT@@ | Displays a prompt and then reads a line |

@@BT@@IO@@BT@@ belongs to the @@BT@@java.lang@@BT@@ package, so the class name is automatically available without an import. However, the methods of @@BT@@IO@@BT@@ are static and are not automatically static-imported in a compact source file. Call them via the class name, such as @@BT@@IO.println(...)@@BT@@.

Example program asking for the user's name:

@@BT@@@@BT@@@@BT@@java
void main() {
    String name = IO.readln("Your name: ");

    if (name == null) {
        IO.println("No input was received.");
        return;
    }

    IO.println("Welcome, " + name + "!");
}
@@BT@@@@BT@@@@BT@@

@@BT@@readln@@BT@@ returns @@BT@@null@@BT@@ if the end of the input stream has been reached without reading any characters. The read methods of @@BT@@IO@@BT@@ may throw @@BT@@IOError@@BT@@ if an I/O error occurs.

@@BT@@IO@@BT@@ is designed for simple line-oriented console I/O. After the first @@BT@@IO.readln@@BT@@ call, you should not mix this way of reading with @@BT@@Scanner@@BT@@ or another reader reading the same @@BT@@System.in@@BT@@, because the decoder may have buffered additional data.

@@BT@@System.out.println@@BT@@ remains a valid API. @@BT@@IO@@BT@@ is simply a concise shorthand for small console programs; you are not required to replace all existing I/O code.

## 6. Automatic Import of java.base Types

A compact source file automatically imports on demand all public top-level classes and interfaces in packages exported by the @@BT@@java.base@@BT@@ module. This rule is equivalent to having @@BT@@import module java.base;@@BT@@ at the top of the compact source file.

Therefore, common types such as @@BT@@List@@BT@@, @@BT@@Map@@BT@@, @@BT@@Stream@@BT@@, or @@BT@@Collectors@@BT@@ can be used without writing separate imports.

Example:

@@BT@@@@BT@@@@BT@@java
void main() {
    List<String> languages = List.of("Java", "Kotlin", "Scala");

    Map<Integer, List<String>> groupedByLength =
        languages.stream()
            .collect(Collectors.groupingBy(String::length));

    groupedByLength.forEach((length, names) ->
        IO.println(length + ": " + names)
    );
}
@@BT@@@@BT@@@@BT@@

Not every package in the JDK belongs to @@BT@@java.base@@BT@@. If you use types from another module, such as @@BT@@java.sql@@BT@@, you still need to declare the appropriate imports and ensure that the module is present in the runtime environment.

This automatic import rule applies only to compact source files. For an explicitly declared Java class, continue writing imports according to the standard rules.

## 7. Running Directly or Compiling Ahead of Time

There are two common ways to run a compact source file.

**Running directly in source-file mode:**

@@BT@@@@BT@@@@BT@@bash
java HelloWorld.java
@@BT@@@@BT@@@@BT@@

The Java launcher compiles the source file and then runs the program. This is a quick way to test an idea, do exercises, or write small utilities.

**Compiling to a class file and then running:**

@@BT@@@@BT@@@@BT@@bash
javac HelloWorld.java
java HelloWorld
@@BT@@@@BT@@@@BT@@

If you use JDK 27 to compile but want to restrict the language and APIs to Java 25, you can use:

@@BT@@@@BT@@@@BT@@bash
javac --release 25 HelloWorld.java
java HelloWorld
@@BT@@@@BT@@@@BT@@

The runtime used to execute the class file must support the generated bytecode version. A class file targeting Java 25 can be run on JDK 25 or newer.

A compact source file is still standard Java code and compiles into a class file. The difference lies in the implicit class declaration and the main method lookup protocol, not in a separate language.

## 8. Limitations of Compact Source Files

Compact source files reduce initial boilerplate declarations, but they do not replace ordinary classes in every scenario.

| Limitation | Meaning |
|---|---|
| Class resides in the unnamed package | You cannot declare a named package for the implicit class; classes in a named package cannot reference this class by name |
| Cannot reference the implicit class | You cannot call its constructor or use the implicit class's name in source code |
| Only has a default no-argument constructor | You cannot declare custom constructors in a compact source file |
| Must have a launchable main | The file must have a main method that the Java launcher can invoke |
| Not a reusable API | Suitable for standalone programs or entry points, not suitable as a public class for other modules |
| Limitations with Javadoc | @@BT@@javadoc@@BT@@ cannot generate API documentation for the implicit class itself because the class is not accessible from other classes |

When you need an explicit package, parameterized constructors, multiple collaborating classes, access control, or an API shared across modules, transition to an explicitly declared class.

## 9. Expanding into an Explicit Class and Flexible Constructor Bodies

A compact source file helps you start with minimal syntax. When the program needs a named class, you can move the fields and methods inside a @@BT@@class@@BT@@ declaration:

@@BT@@@@BT@@@@BT@@java
public class TaskTracker {
    private String applicationName = "Task Tracker";
    private int completedTasks = 3;

    private String statusMessage() {
        return applicationName + ": " + completedTasks + " tasks completed";
    }

    public static void main(String[] args) {
        TaskTracker tracker = new TaskTracker();
        System.out.println(tracker.statusMessage());
    }
}
@@BT@@@@BT@@@@BT@@

Starting in Java 25, JEP 513 also finalized *Flexible Constructor Bodies*. This is a separate language change that is useful when an explicit class needs to validate data or compute arguments before calling a superclass constructor.

For example, you can validate parameters before calling @@BT@@super(...)@@BT@@:

@@BT@@@@BT@@@@BT@@java
import java.math.BigInteger;

public class PositiveBigInteger extends BigInteger {

    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }

        super(Long.toString(value));
    }
}
@@BT@@@@BT@@@@BT@@

Before JEP 513, a @@BT@@super(...)@@BT@@ or @@BT@@this(...)@@BT@@ call had to precede ordinary statements in a constructor. Starting in Java 25, the prologue before an explicit constructor invocation can contain statements to validate data, compute arguments, or assign fields of the instance being created.

An important restriction still applies: in an *early construction context*, you must not read the instance being created, invoke instance methods, or access members of @@BT@@super@@BT@@. Only after the @@BT@@super(...)@@BT@@ or @@BT@@this(...)@@BT@@ call can @@BT@@this@@BT@@ be used in the normal way.

A compact source file cannot declare its own constructors, so Flexible Constructor Bodies apply only once you have transitioned to a class or record with an explicit constructor. The two features complement program growth: start with compact syntax, then add class structure and constructors when needed.

## 10. Version Status and Previews on Current JDKs

Compact source files and instance main methods went through several preview rounds before stabilizing:

| Version | Status |
|---|---|
| Java 21 | JEP 445 — Unnamed Classes and Instance Main Methods (first preview) |
| Java 22 | JEP 463 — Implicitly Declared Classes and Instance Main Methods (second preview) |
| Java 23 | JEP 477 — Implicitly Declared Classes and Instance Main Methods (third preview) |
| Java 24 | JEP 495 — Simple Source Files and Instance Main Methods (fourth preview) |
| Java 25 | JEP 512 — Compact Source Files and Instance Main Methods (final) |
| Java 27 | Final feature, no preview flag required |

Flexible Constructor Bodies was also finalized in Java 25 under JEP 513. JEP 447, JEP 482, and JEP 492 describe the earlier preview stages respectively.

JDK 27 still has some other preview features unrelated to this article. For example, Primitive Types in Patterns, @@BT@@instanceof@@BT@@ and @@BT@@switch@@BT@@ is in its fifth preview under JEP 532. If you try that preview feature on JDK 27, you must enable preview when compiling and running:

@@BT@@@@BT@@@@BT@@bash
javac --enable-preview --release 27 Example.java
java --enable-preview Example
@@BT@@@@BT@@@@BT@@

These commands are only for code that actually uses a JDK 27 preview feature. Compact source files, instance main methods, and Flexible Constructor Bodies in this article are all final features from Java 25, so they do not use @@BT@@--enable-preview@@BT@@.

## Conclusion

A compact source file lets you write fields and methods directly in the source file, while an instance main method lets the Java launcher invoke @@BT@@void main()@@BT@@ without @@BT@@static@@BT@@ or a @@BT@@String[]@@BT@@ parameter. Combined with @@BT@@java.lang.IO@@BT@@ and automatic imports of @@BT@@java.base@@BT@@ types, this syntax makes small programs more concise.

The feature has been stable since Java 25 and runs on JDK 27 without preview flags. When a program grows into an application with multiple classes, packages, or custom constructors, move to an explicit class structure; Flexible Constructor Bodies from Java 25 make validating and preparing arguments before a superclass constructor call clearer.

## References

- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [Oracle JDK 27 Release Notes — GA 15 September 2026](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Oracle Java Downloads — JDK 25 LTS and JDK 27](https://www.oracle.com/java/technologies/downloads/)
- [Oracle Java 27 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html)
- [Oracle Java 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java SE 27 API — java.lang.IO](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IO.html)
- [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [Oracle Java 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
