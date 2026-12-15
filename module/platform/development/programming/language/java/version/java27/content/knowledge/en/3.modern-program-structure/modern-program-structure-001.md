# Java Program Structure and JDK-Supported `main` Method Forms

In Java, source code is typically organized into `.java` files, each containing package and import declarations along with one or more top-level types such as a class, interface, enum, or record. When launching an application with the `java` command, the JDK locates a suitable `main` method in the specified class or interface and invokes it to begin execution.

With JDK 27, `public static void main(String[] args)` remains the familiar and broadly compatible form. However, since Java 25, the launch rules have also supported parameterless `main` methods, instance `main` methods, and compact source files. These capabilities are official language features in JDK 27 and do not require enabling preview.

## 1. Basic Structure of a Java File

A typical compilation unit can consist of three parts in order:

1. A package declaration, if the file belongs to a named package.
2. Import declarations to use types or members from other packages.
3. One or more top-level type declarations, such as a class, interface, enum, or record.

Example:

```java
package com.example;

import java.util.Arrays;

public class HelloApp {
    private final String greeting;

    public HelloApp(String greeting) {
        this.greeting = greeting;
    }

    public void run(String[] args) {
        System.out.println(greeting);
        System.out.println("Arguments: " + Arrays.toString(args));
    }

    public static void main(String[] args) {
        HelloApp app = new HelloApp("Hello, Java 27!");
        app.run(args);
    }
}
```

In this example:

- `package com.example;` places the class in the `com.example` package. If no package is declared, the class belongs to the unnamed package.
- `import java.util.Arrays;` allows using the short name `Arrays` instead of the fully qualified name.
- `public class HelloApp` declares a top-level class.
- `greeting` is a field storing the object's state.
- `HelloApp(String greeting)` is a constructor initializing the object.
- `run(String[] args)` is an instance method containing the application's processing logic.
- `main(String[] args)` is the entry point that the Java launcher can invoke.

With standard compilation using `javac`, a file containing a top-level public class is typically given the same name as the class, for example `HelloApp.java`. The package declaration must precede import declarations; imports must precede type declarations.

### Members Inside a Type

A Java class can contain:

| Member | Role |
|---|---|
| Field | Stores the state of an object or of the class |
| Constructor | Creates and initializes an object |
| Method | Defines behavior or operations |
| Initializer | Executes static or instance initialization logic at the corresponding initialization time |
| Nested class/interface/enum/record | Organizes types that only make sense within the scope of the enclosing type |

Not every class needs all of these members. A utility class may contain only constant fields and static methods; a model class typically has fields, constructors, and instance methods.

## 2. Role of the `main` Method

`main` is the method name recognized by the Java launcher under Java's launch rules. It is not a language keyword. A method named `main` becomes a valid entry point only when its signature and access privileges satisfy the rules in the Java Language Specification (JLS), section 12.1.4.

In JDK 27, a candidate `main` method must satisfy the following conditions:

- The method name is `main`.
- The return type is `void`.
- The method has a single parameter of type `String[]`, or no parameters.
- The method has `public`, `protected`, or package-private (no access modifier written) access.
- The method can be either `static` or an instance method.
- It may optionally declare a `throws` clause if needed.

A `private` method is not a candidate `main` method. The parameter type `String...` is equivalent to `String[]`; these are two ways of writing the same parameter type, not two different signatures.
The JLS considers both methods declared directly in the launched type and inherited methods, provided the method satisfies the conditions above.

The options can be viewed along three axes:

| Axis | Valid Options |
|---|---|
| Access level | `public`, `protected`, package-private |
| Method kind | `static`, instance |
| Parameters | One `String[]`, or no parameters |

Three access options, two method-kind options, and two parameter options form 12 combinations. The `String...` form is the varargs notation equivalent to `String[]`.

### 2.1. Static Form with a Parameter Array

The traditional form remains fully supported:

```java
public class Main {
    public static void main(String[] args) {
        System.out.println("Hello, Java 27!");
    }
}
```

The parameter can be written using varargs:

```java
public class VarargsMain {
    public static void main(String... args) {
        System.out.println("Number of arguments: " + args.length);
    }
}
```

In both cases, inside the method, `args` has type `String[]`. Each argument passed from the command line becomes an element of the array.

### 2.2. Parameterless Static Form

If the program does not need to receive command-line arguments, the method can omit parameter declarations:

```java
class Main {
    static void main() {
        System.out.println("Application started");
    }
}
```

The method must still return `void`. Because there are no parameters, the program does not receive a command-line argument array through this method.

### 2.3. Instance Form with Parameters

The `main` method does not have to be static:

```java
class Main {
    void main(String[] args) {
        String name = args.length == 0 ? "developer" : args[0];
        System.out.println("Hello, " + name);
    }
}
```

When the launcher selects an instance `main` method, it first creates an instance of the class using a no-argument constructor, and then invokes the method on that object. Therefore, the class needs an accessible no-argument constructor. If you have declared a parameterized constructor yourself and no longer have the default constructor, add an appropriate no-argument constructor when you want to launch via an instance `main`.

### 2.4. Parameterless Instance Form

This is the most concise form when using an explicit class:

```java
class Main {
    void main() {
        System.out.println("Hello from an instance main method");
    }
}
```

The launcher creates an object and then calls `main()`. This allows the method to directly access fields and other instance methods of the object.

### 2.5. Which Method Does the Launcher Select?

If a class has both a candidate `main(String[] args)` and a candidate `main()`, the launcher prefers the form with the `String[]` parameter. This rule applies before checking whether the selected method is static or an instance method:

1. Search for a candidate `main` with a single `String[]` parameter.
2. If found, invoke that method and pass the array of command-line arguments.
3. Otherwise, search for a parameterless candidate `main` and invoke it.
4. If the selected method is an instance method, the launcher creates an object using a no-argument constructor before invoking the method.

The following example has two overloads:

```java
class Main {
    static void main(String[] args) {
        System.out.println("main(String[]) was selected");
    }

    void main() {
        System.out.println("main() was selected");
    }
}
```

When running this class, the launcher selects `main(String[] args)`. Giving priority to the parameterized method does not depend on whether it is static or an instance method.

## 3. Receiving Command-Line Arguments

When using the `main(String[] args)` form, the launcher passes the arguments following the class name or source file name into the `args` array.

Example:

```java
public class ArgumentDemo {
    public static void main(String[] args) {
        for (int i = 0; i < args.length; i++) {
            System.out.println(i + ": " + args[i]);
        }
    }
}
```

Compile and run:

```bash
javac ArgumentDemo.java
java ArgumentDemo dev 27
```

Output:

```text
0: dev
1: 27
```

The program name or class name is not included in `args`. If no arguments are passed, `args` is an empty array. If a parameterless `main()` is used, that method does not receive command-line arguments.

## 4. Compact Source Files in Java 27

JEP 512 — Compact Source Files and Instance Main Methods — became an official feature in Java 25. Therefore, JDK 27 supports writing single-file programs without an explicit class declaration.

For example, the file `HelloWorld.java` can contain only:

```java
void main() {
    IO.println("Hello, Java 27!");
}
```

This is a compact source file. The compiler treats top-level declarations such as fields and methods in the file as members of an implicitly declared class. This class:

- Is a top-level `final` class in the unnamed package.
- Extends `java.lang.Object` and implements no interfaces.
- Has a default no-argument constructor.
- Contains the fields, methods, and member types declared in the file.
- Must have at least one launchable candidate `main` method.

Because an implicitly declared class cannot be referenced by name in source code, compact source files are suitable for standalone programs or learning examples. When a program needs to become an API whose types are referenced by other classes, move to an explicit class.

Compact source files do not declare a named package. Import declarations can still be placed at the top of the file. In addition to types implicitly imported from `java.lang`, a compact source file also automatically imports on demand all public top-level classes and interfaces in packages exported by the `java.base` module.

### 4.1. Console I/O in Compact Source Files

The JDK provides the `java.lang.IO` class with basic methods such as `IO.print(...)`, `IO.println(...)`, and `IO.readln(...)`. Because the `IO` class is in `java.lang`, it can be called using the name `IO` without an import.

Call the methods with the class name, for example `IO.println(...)`. Static methods of `IO` are not automatically static-imported into compact source files.

Example reading a line:

```java
void main() {
    String name = IO.readln("Your name: ");
    IO.println("Hello, " + name + "!");
}
```

Helper fields and methods can be declared at the top level of the file:

```java
String greeting = "Hello, Java 27!";

String createMessage(String name) {
    return greeting + " Welcome, " + name + ".";
}

void main(String[] args) {
    String name = args.length == 0 ? "developer" : args[0];
    IO.println(createMessage(name));
}
```

The declarations above are treated as members of the implicit class. Because `main` is an instance method, it can use the `greeting` field and directly call `createMessage(...)`.

### 4.2. Running a Compact Source File

You can run the source file directly using the Java launcher:

```bash
java HelloWorld.java
```

This uses source-file mode: the launcher compiles the source file and executes the program without requiring the user to run `javac` first.

You can also compile explicitly and then run the compiled class:

```bash
javac HelloWorld.java
java HelloWorld
```

The class name generated by the compiler for a compact source file is an implementation detail based on the source file. You cannot use that implicit class name to reference the class from other source code.

## 5. Choosing the Right Program Form

| Need | Suitable Approach |
|---|---|
| Application needing compatibility across many JDK versions | Explicit class with `public static void main(String[] args)` |
| Application needing command-line parameters | Candidate `main(String[] args)` or `main(String... args)` |
| Program needing to use instance state directly at the entry point | Instance `main` in an explicit class |
| Small example or single-file standalone program on JDK 25+ | Compact source file with `void main()` or `void main(String[] args)` |
| Program needing to be referenced by other classes as an API | Explicitly declared class, interface, record, or enum in a named package |

The `public static void main(String[] args)` form remains the practical choice when needing to run across multiple JDK generations or when the project, build tools, and deployment environment standardize on this entry point. The new forms in Java 25+ make small programs more concise and allow the entry point to use instance state. Choose based on your target JDK version and application structure.

## 6. Common Mistakes

- **Wrong return type:** `int main(...)` or `String main(...)` is not a candidate; the return type must be `void`.
- **Wrong parameter type:** `main(String arg)` is invalid; the parameter must be a single `String[]` array (or varargs `String...`) or no parameters.
- **Using private:** `private` is not among the access levels accepted by the launcher for a candidate `main`.
- **Forgetting a no-argument constructor:** an instance `main` requires the launcher to be able to instantiate the object via a no-argument constructor.
- **Misunderstanding `args`:** `args` contains only the arguments passed to the program, not the class name or file name.
- **Using syntax from older preview releases:** compact source files in JDK 27 are an official feature. For console output, use `IO.println(...)` or `System.out.println(...)`; do not rely on static methods of `IO` being automatically imported.

## 7. Summary

A Java program can be organized with an explicit class or a compact source file. With an explicit class, package, import, and type declarations form the structure of the compilation unit; fields, constructors, and methods reside in the type body. The Java launcher starts the program using a candidate `main` method that returns `void`, may take `String[]` or no parameters, may be static or an instance method, and has one of the three supported access levels.

In JDK 27, compact source files and instance `main` methods are official capabilities available since Java 25. They are useful for single-file programs, while explicit classes and packages remain the appropriate foundation for multi-component applications and reusable APIs.

## References

- [Java Language Specification, Java SE 27 — §12.1.4 Invoke a main Method](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html#jls-12.1.4)
- [Oracle Java Language Updates, Release 27 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html)
- [Oracle Java Language Changes Summary, Release 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
