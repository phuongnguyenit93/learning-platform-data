# Compact Source Files and Instance Main Methods for Small Programs

In Java, a small program often only needs a few variables, some methods, and a starting point to run. Before Java 25, even an example that just printed a single line of text typically had to declare a class, write **public static void main(String[] args)**, and use **System.out.println**. Those declarations are useful when organizing large software, but they can force beginners to confront many concepts at once.

Java 25 standardized **Compact Source Files and Instance Main Methods** via JEP 512. Java 27 continues to support this feature as an official part of the language. As a result, a single-file program can focus on the logic being learned; as the program grows, you can still transition to standard classes, packages, and modules.

This article uses current Java 27 syntax. The examples do not require enabling preview features.

## 1. Objectives and Scope of Use

After this lesson, you will be able to:

- Explain compact source files and implicitly declared classes.
- Write small Java programs without an explicit class declaration.
- Use an instance **main** without **static**, without requiring **public**, and optionally without taking **String[]**.
- Understand how the Java Launcher finds and invokes the **main** method.
- Use types in the **java.base** module and the **java.lang.IO** class in compact source files.
- Run a **.java** file directly, or compile and then run the program.
- Recognize when to transition to standard classes and package structure.

This feature is suited for exercises, instructional examples, experimental programs, and single-file utilities. It does not eliminate Java's class model, nor does it replace organizing multi-class, multi-package, or multi-module applications.

## 2. From Traditional Programs to Compact Source Files

A Hello World program written in the familiar style:

~~~java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Hello, World!");
    }
}
~~~

To understand this example, a beginner immediately has to become familiar with many components:

- **class HelloWorld**: declares a class.
- **public**: specifies the access level.
- **static**: the method belongs to the class, requiring no object instantiation to call.
- **void**: the method returns no value.
- **String[] args**: an array containing command-line arguments.
- **System.out.println(...)**: calls the method to print to standard output.

The components above remain necessary in many real-world programs. However, a first exercise that merely prints a message does not have to introduce all of them at once.

With a compact source file, you can write:

~~~java
void main() {
    IO.println("Hello, World!");
}
~~~

Save the code to a file named **HelloWorld.java**, then run:

~~~bash
java HelloWorld.java
~~~

Output:

~~~text
Hello, World!
~~~

The code is still regular Java: it is syntax-checked, type-checked, and executed on the JVM. The difference lies in how the program is declared. The compiler treats members declared outside an explicit class as members of an implicitly declared class.

## 3. Compact Source Files and Implicitly Declared Classes

A **compact source file** is a Java source file that declares class members directly, without placing them inside an explicit top-level class declaration.

Example:

~~~java
String applicationName = "Expense Tracker";

int total(int... amounts) {
    int sum = 0;

    for (int amount : amounts) {
        sum += amount;
    }

    return sum;
}

void main() {
    IO.println(applicationName);
    IO.println("Total expense: " + total(120_000, 80_000, 150_000));
}
~~~

In this example:

- **applicationName** is a field.
- **total(...)** is a method.
- **main()** is the method that launches the program.

All three are treated as members of the same implicitly declared class. Therefore, **main()** can read the **applicationName** field and call the **total(...)** method just like ordinary instance members.

### 3.1. Characteristics of an Implicitly Declared Class

According to the Java Language Specification, an implicitly declared class in a compact source file has the following key characteristics:

| Characteristic | Meaning |
|---|---|
| Top-level **final** class | Cannot be subclassed. |
| Belongs to the unnamed package | The file does not create a named type in a user-declared package. |
| Extends **Object** | Declares no other direct superclass. |
| Implements no interfaces | No interface list is declared for the implicit class. |
| Has a default no-argument constructor | The compiler provides this constructor. |
| Contains the members in the file | Directly declared fields, methods, and member types become members of the implicit class. |
| Must have a launchable **main** | Without a valid **main** method to launch, the compact source file is invalid. |

An implicit class cannot be referenced by name in source code. The class name that the compiler uses to generate the class file is an implementation detail; you should not rely on that name for API design or for other classes to reference.

You can still use the **this** keyword inside an instance method because that method belongs to an object. However, you cannot write **new** yourself to instantiate the implicit class, because there is no valid class name to reference.

### 3.2. Members Behave Like Regular Class Members

Fields and methods in a compact source file follow Java class member rules:

~~~java
private final String greeting = "Hello";

private String createMessage(String name) {
    return greeting + ", " + name + "!";
}

void main() {
    IO.println(createMessage("Lan"));
}
~~~

Fields and methods have package access by default and are instance members unless marked with the **static** modifier. You can still use valid modifiers such as **private**, **protected**, **public**, **static**, or **final** depending on the member kind and intent.

A compact source file is not the place to declare constructors for the implicit class. This class already has a compiler-provided default no-argument constructor; its structure is designed to serve as an entry point for a standalone program.

### 3.3. Packages and Reusability

The implicit class belongs to the unnamed package and unnamed module. This suits standalone examples, but does not fit when a type needs to be referenced by named packages as a regular API.

Therefore, a compact source file does not have a **package** declaration to place the implicit class into a named package. When a program needs packages, modules, public types, or multiple classes that reference one another, move to explicit class declarations.

## 4. Instance Main Methods

In traditional Java launching, the entry point is usually written as follows:

~~~java
public static void main(String[] args)
~~~

Since Java 25, the launch protocol allows additional valid forms of **main**. A **main** method can be an instance method, can take no parameters, and does not have to be declared **public**.

The main accepted forms:

~~~java
void main() {
    IO.println("Program started.");
}
~~~

~~~java
void main(String[] args) {
    IO.println("Number of arguments: " + args.length);
}
~~~

~~~java
static void main() {
    IO.println("This is a parameterless static main.");
}
~~~

~~~java
public static void main(String[] args) {
    IO.println("The traditional main form is still valid.");
}
~~~

A candidate **main** must be named **main**, have return type **void**, and have one of two parameter forms:

- No parameters.
- A single parameter of type **String[]**; the varargs form **String...** represents the same array type.

The method must be accessible: **public**, **protected**, or package-private are all allowed. A **private** method is not a candidate for the launcher to call.

### 4.1. How Does an Instance Main Work?

With a **static main**, the launcher invokes the method directly on the class.

With an instance **main**, the launcher must first instantiate an object of the class, and then invoke the method on that object. The object is created using an accessible, non-**private** no-argument constructor.

In a compact source file, the implicitly declared class already has a default no-argument constructor, so an instance **main** can run without the author declaring a constructor.

An instance main can also access fields and call instance methods without needing to create another object:

~~~java
private final String studentName = "Minh";

private String greeting() {
    return "Hello " + studentName;
}

void main() {
    IO.println(greeting());
}
~~~

### 4.2. Which Main Method Does Java Select?

When multiple **main** methods exist, the launcher applies the following order:

1. Search for a candidate **main** with one **String[]** parameter and return type **void**.
2. If no such candidate exists, search for a candidate **main()** with no parameters and return type **void**.
3. If no suitable candidate exists, the launcher reports an error and terminates.

At each step, the selected method can be either **static** or an instance method. If it is an instance method, the launcher must create an object using an accessible, non-**private** no-argument constructor.

For example, if a class has both methods below, the launcher selects the one taking **String[]**:

~~~java
void main() {
    IO.println("No arguments.");
}

void main(String[] args) {
    IO.println("There are " + args.length + " arguments.");
}
~~~

Selection flow diagram:

~~~mermaid
flowchart TD
    A["Java Launcher starts"] --> B{"Candidate main(String[]) returning void exists?"}
    B -- "Yes" --> C{"Static method?"}
    B -- "No" --> D{"Candidate main() returning void exists?"}
    D -- "No" --> E["Report launch error"]
    D -- "Yes" --> F{"Static method?"}
    C -- "Yes" --> G["Invoke method directly"]
    C -- "No" --> H["Create object via non-private 0-arg constructor"]
    F -- "Yes" --> G
    F -- "No" --> H
    H --> I["Invoke main on object"]
~~~

Note: **String[]** takes priority over parameterless **main()**. This order does not mean **static** is always preferred over instance.

### 4.3. How Constructors Affect Instance Main

For an explicit class, an instance **main** can only run if the launcher can instantiate an object using an accessible no-argument constructor.

The following example has a compiler-provided default constructor, so it can be launched with an instance **main**:

~~~java
class Greeter {
    private final String name = "Lan";

    void main() {
        IO.println("Hello, " + name + "!");
    }
}
~~~

If the class explicitly declares a parameterized constructor, the compiler no longer provides a default constructor automatically. In that case, explicitly add an appropriate no-argument constructor if you want to use an instance **main**:

~~~java
class Greeter {
    private final String name;

    Greeter() {
        this.name = "Lan";
    }

    Greeter(String name) {
        this.name = name;
    }

    void main() {
        IO.println("Hello, " + name + "!");
    }
}
~~~

A **private** constructor does not satisfy the object instantiation requirement of the launch protocol. With a compact source file, you do not declare constructors for the implicit class yourself; a default no-argument constructor is already provided.

## 5. Automatic Import of Types in the java.base Module

A compact source file automatically imports on demand all accessible top-level classes and interfaces in packages exported by the **java.base** module. You can think of this rule as equivalent to the compact source file having an added module import declaration for **java.base**.

Consequently, you can use many foundational Java types without writing individual imports:

~~~java
void main() {
    List<String> languages = List.of("Java", "Kotlin", "Scala");

    Set<String> sortedLanguages = new TreeSet<>(languages);

    Map<Integer, String> byLength = languages.stream()
        .collect(Collectors.toMap(
            String::length,
            Function.identity()
        ));

    IO.println(sortedLanguages);
    IO.println(byLength);
}
~~~

Types such as **List**, **Set**, **Map**, **TreeSet**, **Stream**, **Collectors**, and **Function** belong to packages exported by **java.base**, so the example above requires no import declarations.

This rule has a limited scope:

- Applies only to compact source files.
- Applies only to public classes and interfaces exported by **java.base**.
- Does not automatically import every JDK module.
- Does not automatically import types provided by your application or external libraries.
- Does not automatically import static methods.

If you need types belonging to another module, such as the JDBC API in **java.sql**, you still need to declare the appropriate import and ensure the required module is present in the runtime configuration.

## 6. Console I/O with java.lang.IO

Java 25 added the **java.lang.IO** class to simplify line-based text input and output. This class continues to be available in Java 27.

Commonly used methods:

| Method | Purpose |
|---|---|
| **IO.print(value)** | Prints a value to standard output without automatically adding a newline. |
| **IO.println(value)** | Prints a value followed by a newline character. |
| **IO.println()** | Prints only a newline character. |
| **IO.readln()** | Reads a line from standard input. |
| **IO.readln(prompt)** | Prints a prompt, then reads a line. |

Because **IO** belongs to the **java.lang** package, you can use the **IO** class name without an import. However, its methods are static methods and are not automatically static-imported. Call **IO.println(...)**, **IO.print(...)**, or **IO.readln(...)**.

### 6.1. Reading and Printing a Line

~~~java
void main() {
    String name = IO.readln("Your name: ");

    if (name == null) {
        IO.println("Input stream ended.");
        return;
    }

    IO.println("Hello, " + name + "!");
}
~~~

Example run:

~~~text
Your name: An
Hello, An!
~~~

**IO.readln(prompt)** prints the prompt without automatically adding a newline, then reads a line from standard input. **IO.readln()** reads a line without printing a prompt.

Both **readln** methods return **null** if the input stream has ended before any characters were read. Therefore, the program can check for **null** before processing the string.

### 6.2. Reading Command-Line Arguments

If the program needs to receive data from the launch command, use **main(String[] args)**:

~~~java
void main(String[] args) {
    String name = args.length > 0 ? args[0] : "friend";
    IO.println("Hello, " + name + "!");
}
~~~

Run:

~~~bash
java Greeting.java Phuong
~~~

Output:

~~~text
Hello, Phuong!
~~~

Values appearing after the source file name are passed by the launcher into the **args** array. If command-line arguments are not needed, you can use **void main()**.

### 6.3. Notes When Using IO.readln

**IO.readln** reads data from **System.in** and may buffer part of the input ahead. After the first call to **IO.readln**, continuing to read directly from **System.in** using another technique has unspecified behavior.

Therefore, within the same program, choose one input-reading approach and use it consistently. For line-based input exercises, **IO.readln** is usually simple enough. For applications needing complex stream processing, choose the appropriate I/O API and manage data reading explicitly.

## 7. Running Compact Source Files on Java 27

To use compact source file syntax, use JDK 25 or later. The examples in this article target JDK 27.

Check tool versions:

~~~bash
java --version
javac --version
~~~

### 7.1. Running a Source File Directly

With the file **HelloWorld.java**:

~~~java
void main() {
    IO.println("Hello from Java 27");
}
~~~

Run using source-file mode:

~~~bash
java HelloWorld.java
~~~

The launcher compiles the source file and runs the program in a single step. You do not need to invoke **javac** first.

### 7.2. Compiling and Then Running

You can also compile explicitly:

~~~bash
javac HelloWorld.java
java HelloWorld
~~~

This approach is useful when you want to separate compilation and execution steps, or when you need to check compilation errors before running.

### 7.3. Distinguishing Compact Source Files and Source-File Mode

These two concepts are related but not synonymous:

| Concept | Meaning |
|---|---|
| Compact source file | A way of writing source code without an explicit class declaration; the compiler generates an implicitly declared class. |
| Source-file mode | A mode of the **java** command allowing direct execution of a **.java** file, such as **java HelloWorld.java**. |

Source-file mode can also run a **.java** file containing an explicitly declared class. Conversely, a compact source file can still be compiled with **javac** and then run using the class name generated by the compiler according to the launcher's rules.

Do not confuse directly running a **.java** file with skipping compilation: the source code is still compiled before execution.

### 7.4. No Need to Enable Preview Features

Compact source files and instance **main** methods have been official features since Java 25. When using JDK 25 or JDK 27, you do not need to enable **--enable-preview** to use the examples in this article.

Names and behaviors that appeared in preview releases prior to Java 25 may differ from the official release. In particular, in current syntax, call **IO.println(...)** instead of writing bare **println(...)**. The **IO** class is now in **java.lang**, and its static methods are not automatically imported.

## 8. Instance Main in an Explicit Class

Instance **main** is not limited to compact source files. You can also declare it in a regular Java class:

~~~java
class Welcome {
    private final String message = "Welcome to Java 27";

    void main() {
        IO.println(message);
    }
}
~~~

Save the code to **Welcome.java** and run:

~~~bash
java Welcome.java
~~~

In this example:

- **Welcome** is an explicitly declared class.
- **message** is an instance field.
- **main()** is an instance method, without **static**.
- The launcher creates a **Welcome** object using the default no-argument constructor, then calls **main()** on that object.

Instance main is useful when the entry point needs to work with initialized instance state. Nevertheless, consider compatibility requirements of frameworks, packaging tools, and deployment environments before using it as the entry point of a large application.

## 9. When Should You Use a Compact Source File?

| Situation | Appropriate Approach |
|---|---|
| Initial exercises on variables, conditionals, loops, and methods | Compact source files help focus on the logic being learned. |
| Short examples in documentation or demonstrations | Unnecessary class declarations can be omitted. |
| Testing an idea in a single file | Can be run directly with **java File.java**. |
| Programs needing multiple named classes referencing each other | Use explicit classes and named packages. |
| Libraries providing APIs for other modules or applications | Use named types, packages, and clear modules. |
| Applications relying on frameworks or tools requiring specific entry point conventions | Check framework support; usually an explicit entry point matching tool requirements is preferable. |

Compact source files still have structural limitations: the implicit class belongs to the unnamed package, cannot be referenced by name from source code, and does not represent a reusable public API. The **javadoc** tool also cannot generate API documentation for the implicitly declared class itself the way it does for a standard named class.

A program started as a compact source file can still evolve into a structured program. When you need a named class, move the fields and methods into the body of an explicit class and place imports at the top of the file:

~~~java
import java.util.List;

public class GreetingApp {
    private final String greeting = "Hello";
    private final List<String> supportedLanguages = List.of("Java", "Kotlin");

    public static void main(String[] args) {
        GreetingApp app = new GreetingApp();
        app.run(args);
    }

    private void run(String[] args) {
        String name = args.length > 0 ? args[0] : "friend";
        System.out.println(greeting + ", " + name + "!");
        System.out.println("Supported languages: " + supportedLanguages);
    }
}
~~~

This structure is more suitable when the program needs a named type, needs to be instantiated from elsewhere, or needs to be integrated into a multi-component application. The **public static void main(String[] args)** form remains completely valid and is a familiar choice for many applications.

## 10. Common Mistakes

| Mistake or Misconception | How to Handle |
|---|---|
| Thinking every Java program must have **public static void main(String[] args)** | The traditional form remains valid; Java 25+ also accepts other candidate **main** forms under the launch protocol. |
| Declaring **private void main()** and expecting the launcher to invoke it | Use **public**, **protected**, or package-private. |
| Declaring **int main()** or **String main()** | A candidate **main** must return **void**. |
| Using instance **main** in a class that only has parameterized constructors | Add an accessible no-argument constructor, or use a static main. |
| Declaring a **private** constructor for a class with an instance main | The launcher cannot instantiate the object using that constructor; a non-private no-argument constructor is required. |
| Writing **println("Hello")** in a compact source file | Use **IO.println("Hello")**, or declare an explicit static import. |
| Thinking compact source files auto-import all JDK libraries | Only public types exported by **java.base** are automatically imported. |
| Thinking instance main only works without a class declaration | Instance main also works in explicit classes. |
| Trying to reference the implicit class by file name or add it to a named package | The implicit class belongs to the unnamed package and cannot be referenced by name in source code. |
| Using **--enable-preview** from older guides | With JDK 25 or later, JEP 512 is an official feature and does not need preview enabled. |

## 11. Takeaways

- **Compact source files** allow declaring fields and methods directly without writing an explicit class.
- The compiler generates an implicitly declared top-level class; this class is **final**, belongs to the unnamed package, and has a default no-argument constructor.
- An **instance main** is a launch method without **static**; it may take no parameters and does not have to be **public**.
- A candidate **main** must return **void**, have **public**, **protected**, or package-private access, and take either **String[]** or no parameters.
- The launcher prefers **main(String[])** over **main()**. For an instance main, the launcher must be able to instantiate the object via a non-private no-argument constructor.
- Compact source files automatically import public types exported by **java.base**; static methods are not automatically imported.
- Use **IO.print**, **IO.println**, and **IO.readln** for simple line-based console operations.
- JEP 512 is an official feature since Java 25 and is supported in Java 27; no preview flag is required.
- When you need packages, reusable APIs, or multi-component application structure, use explicit classes.

## References

- [Oracle Java SE 27 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html)
- [Oracle Java SE 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [Oracle Java SE 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [Oracle Java SE 27 API — java.lang.IO](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IO.html)
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
