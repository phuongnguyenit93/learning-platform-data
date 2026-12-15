# Supported Forms of the main Method and Entry-Point Selection Rules

Starting from JDK 25, Java supports multiple forms of the `main` method as a program's starting point. This method is not required to be `public static void main(String[] args)`: it can be an instance method, can take no parameters, and can use `protected` or package-private access. The new rules also apply to ordinary classes, not just compact source files.

JEP 512 — Compact Source Files and Instance Main Methods — has been an official feature since JDK 25. At the time of writing, JDK 27 is the latest feature release and JDK 25 is the latest LTS. Therefore, the examples below use the stable syntax of JDK 25 and later; enabling preview is not needed. The preview rounds from JDK 21 through JDK 24 are solely part of the feature's development history.

## 1. Forms of `main` Accepted by the Launcher

A `main` candidate must have return type `void` and one of two parameter lists:

- No parameters.
- A single parameter of type `String[]`. The varargs syntax `String...` is equivalent because it has the same `String` array type.

The method may be `static` or an instance method. Its access level may be `public`, `protected`, or package-private (no modifier written). A `private` method is not a candidate. A `throws` clause may be declared just as with a normal Java method.

| Declaration Form | Selected as Entry Point? | Notes |
| --- | --- | --- |
| `public static void main(String[] args)` | Yes | Traditional form, still supported. |
| `static void main(String... args)` | Yes | Varargs equivalent to `String[]`. |
| `protected static void main(String[] args)` | Yes | `public` is not required when launching a class under the new launch protocol. |
| `void main(String[] args)` | Yes | Instance main, package-private. |
| `protected void main()` | Yes | Instance main taking no parameters. |
| `static void main()` | Yes | Static main taking no parameters. |
| `private static void main(String[] args)` | No | `private` is not selected by the launcher. |
| `public int main(String[] args)` | No | Return type must be `void`. |
| `public static void main(int code)` | No | Parameter must be `String[]` or no parameters. |
| `public static void main(String name, String[] args)` | No | Two parameters are not supported. |

Thus, there are 12 basic combinations: three access levels (`public`, `protected`, package-private), two member kinds (`static`, instance), and two parameter forms (a single `String[]` or no parameters). `String...` is an alternate way of writing `String[]` and does not create a separate signature.

## 2. Rules for Selecting `main` When Multiple Candidates Exist

The launcher prioritizes the method that accepts a `String` array first. Only when no `main(String[])` or `main(String...)` candidate exists does it consider the no-argument `main()`. Whether a method is static or an instance method does not change this priority order.

Selection order:

1. An accessible `void main(String[] args)` or `void main(String... args)` candidate.
2. If none of the above exists, an accessible `void main()` candidate.
3. If no candidate exists, launching fails.

Only after selecting the method does the launcher decide how to invoke it:

- If the method is `static`, invoke it directly on the class.
- If the method is an instance method, create an instance of the class using an accessible no-argument constructor, and then invoke the method on that instance.

The following example has both a parameterless static main and a parameterized instance main:

```java
class LaunchChoice {
    static void main() {
        System.out.println("static main()");
    }

    void main(String[] args) {
        System.out.println("instance main(String[])");
        System.out.println("Number of arguments: " + args.length);
    }
}
```

Compile and run with JDK 25 or later:

```bash
javac --release 25 LaunchChoice.java
java LaunchChoice one two
```

Output:

```text
instance main(String[])
Number of arguments: 2
```

The launcher selects `main(String[])` even though it is an instance method and the class also has `static main()`. After selecting it, the launcher creates a `LaunchChoice` object using the default no-argument constructor and passes the argument array into the instance main.

If you change the example to have `static main(String[])` and instance `main()`, the parameterized static method will be chosen. Because `String[]` takes priority over parameterless `main()`, there is no rule preferring static over instance.

## 3. Constructor Required When Using Instance Main

When the selected candidate is an instance method, the launcher must instantiate the launched class. Therefore, the class needs a no-argument constructor that the launcher can use. On JDK 27, this constructor must not be `private`.

```java
class InstanceEntry {
    private final String message;

    InstanceEntry() {
        message = "Initialized from constructor";
    }

    void main() {
        System.out.println(message);
    }
}
```

Run the class:

```bash
javac --release 25 InstanceEntry.java
java InstanceEntry
```

The launcher creates `InstanceEntry` using the no-argument constructor and then invokes `main()`. If the constructor is declared `private` or the class only has constructors that take parameters, it will not satisfy the instantiation requirement of instance main on JDK 27.

If a class only has a static main, the launcher does not need to create an instance and does not require a no-argument constructor to invoke that entry point:

```java
class StaticEntry {
    private StaticEntry(int value) {
        // Private constructor for another purpose.
    }

    static void main(String[] args) {
        System.out.println("Application started");
    }
}
```

In this example, `main(String[])` is static, so the launcher invokes it directly. The private parameterized constructor does not affect selecting static main.

## 4. `String[]` and `String...` Are the Same Signature

Java allows declaring an array parameter using varargs syntax:

```java
class ArgumentEntry {
    static void main(String... args) {
        for (int i = 0; i < args.length; i++) {
            System.out.println(i + ": " + args[i]);
        }
    }
}
```

When launched:

```bash
javac --release 25 ArgumentEntry.java
java ArgumentEntry red blue
```

The launcher passes a `String` array containing `red` and `blue`. In a method signature, `String...` and `String[]` have the same parameter type, so both cannot be declared as two separate overloads in the same class.

## 5. How Are Command-Line Arguments Passed?

If the launcher selects the form with a single `String[]` parameter, all arguments after the class name or source file name are passed as elements of the array:

```java
void main(String[] args) {
    System.out.println("Number of arguments: " + args.length);
    for (String arg : args) {
        System.out.println(arg);
    }
}
```

Run:

```bash
java ArgumentDemo.java hello 22 "Modern Java"
```

The `args` array has three elements. If the launcher selects the parameterless `main()`, the method receives no argument array; command-line values are not passed to that method.

## 6. Rules Apply to Ordinary Classes

Instance main does not require using a compact source file. An ordinary class can still declare an instance main and use fields, constructors, and instance members as usual.

```java
public class GreeterApp {
    private final String greeting = "Hello";

    public GreeterApp() {
        // Initialize object state.
    }

    void main(String[] args) {
        String name = args.length == 0 ? "Java" : args[0];
        System.out.println(greeting + ", " + name + "!");
    }
}
```

Run:

```bash
javac --release 25 GreeterApp.java
java GreeterApp Phuong
```

Output:

```text
Hello, Phuong!
```

Here `main` has package-private access and is an instance method. The launcher can still select it, instantiate `GreeterApp` using its no-argument constructor, and invoke the method. This approach is useful when a program needs to initialize instance state before starting processing.

## 7. `main` Candidates Can Be Inherited

A `main` candidate may be declared in the launched class or inherited from a superclass or superinterface. For example, an interface default method is an instance method; if the launched class inherits a suitable `main` method, it can become a candidate.

This means that when reading a class to determine its entry point, you need to examine both declared members and inherited members. A `private` `main` method is not inherited and is not a candidate. For classes with multiple superclasses/interfaces and multiple `main` overloads, check the actual signatures visible to the launched class rather than merely searching for the string `main` in the current file.

## 8. Compact Source Files Create an Implicit Class

A compact source file lets you declare fields and methods without wrapping them in a `class` declaration. The compiler treats those members as members of an implicitly declared top-level class.

Example file `Hello.java`:

```java
String greeting = "Hello";

void main() {
    System.out.println(greeting + ", Java!");
}
```

Run directly in source-file mode:

```bash
java Hello.java
```

Or compile and then run:

```bash
javac --release 25 Hello.java
java Hello
```

The compiler creates an implicit class and places the `greeting` field and `main()` method into that class. Because `main()` is an instance method, the launcher creates an instance of the implicit class using the default constructor and then invokes the method.

An implicitly declared class has several important characteristics:

- It is a top-level `final` class in the unnamed package.
- It extends `java.lang.Object` and implements no interfaces.
- It has a default no-argument constructor; you cannot declare custom constructors in a compact source file.
- It contains the fields, methods, member classes, and member interfaces declared in the file.
- You cannot reference the implicit class by name in source code; the file is used as a standalone program or entry point.
- It must have at least one valid `main` candidate.

Because it has a default no-argument constructor, a compact source file can use instance `main()` without declaring a constructor yourself. Methods and fields without `static` are instance members, so they can be accessed directly from an instance main.

## 9. How Do Compact Source Files and Ordinary Classes Differ?

| Characteristic | Compact source file | Ordinary class |
| --- | --- | --- |
| Class declaration | The compiler declares the class implicitly | The programmer declares it explicitly |
| Package | The implicit class belongs to the unnamed package | Can belong to a named package or the unnamed package |
| Class modifier | The implicit class is `final` | Depends on class design |
| Constructor | Has a default no-argument constructor; cannot declare custom constructors in a compact file | Can declare constructors and overloads as needed |
| Fields/methods | Declared directly in the file and become members of the implicit class | Inside the class body |
| Entry point | Must have a `main` candidate | Needs a `main` candidate if the class is used for launching |
| Purpose | Scripts, examples, small programs | Structured applications, libraries, and large systems |

A compact source file is not a separate Java language. As a program grows, you can move the members into an explicitly declared class without changing the nature of those fields and methods.

## 10. Limitation When Packaging as an Executable JAR

The new launch protocol supports flexible `main` candidates when launching a class by class name or a compact source file program. However, the JDK 27 `java` command documentation still specifies the manifest entry of an executable JAR in the traditional form:

```java
public static void main(String[] args)
```

Example manifest:

```text
Main-Class: com.example.App
```

When running:

```bash
java -jar app.jar
```

make sure the class specified by `Main-Class` has `public static void main(String[] args)`. If you need to use an instance main or a parameterless `main()` as a class's entry point, launch the class by class name or configure a traditional static main as an adapter for the JAR-packaged application.

## 11. Common Mistakes

- **Using `private main`:** the launcher does not consider a private method a candidate.
- **Forgetting `void`:** a `main` returning `int`, `String`, or another type is not accepted.
- **Using the wrong parameter list:** only no parameters or a single `String[]`/`String...` parameter is accepted.
- **Assuming `static` is always prioritized:** the launcher prioritizes the form with `String[]` first; only then does it consider the parameterless form. Static vs. instance does not determine this order.
- **Instance main missing a suitable constructor:** an ordinary class must have a no-argument constructor that the launcher can use; a private constructor or having only parameterized constructors causes launching an instance main to fail on JDK 27.
- **Declaring both `String[]` and `String...` as two overloads:** these two forms have the same signature and cannot coexist as two separate methods in the same class.
- **Assuming a compact source file can declare constructors:** the implicit class already has a default constructor and a compact source file does not allow declaring custom constructors.
- **Using an instance main for a JAR's `Main-Class` manifest:** according to JDK 27 documentation, executable JARs still require the `public static void main(String[] args)` form.

## 12. Preview History and Current Status

Compact source files and instance main methods went through multiple preview rounds before being finalized:

| JDK | Proposal | Status |
| --- | --- | --- |
| 21 | JEP 445 — Unnamed Classes and Instance Main Methods | First preview |
| 22 | JEP 463 — Implicitly Declared Classes and Instance Main Methods | Second preview |
| 23 | JEP 477 — Implicitly Declared Classes and Instance Main Methods | Third preview |
| 24 | JEP 495 — Simple Source Files and Instance Main Methods | Fourth preview |
| 25 | JEP 512 — Compact Source Files and Instance Main Methods | Official (final) |
| 27 | JEP 512 | Still an official feature, no preview required |

When compiling programs using this feature on JDK 25 or later, do not add `--enable-preview`. For example:

```bash
javac --release 25 Hello.java
java Hello
```

Or with JDK 27, you can compile targeting release 27:

```bash
javac --release 27 Hello.java
java Hello
```

Do not use old preview names such as "Unnamed Classes" or "Implicitly Declared Classes" to describe the current status. The official name since JDK 25 is Compact Source Files and Instance Main Methods.

## 13. References

- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — official feature since JDK 25.
- [JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — confirms JEP 512 is a permanent feature since JDK 25 and not a preview feature of JDK 27.
- [Java Language Specification, JDK 27 — 12.1.4 Invoke a main Method](https://download.java.net/java/early_access/jdk27/docs/specs/jls/jls-12.html) — defines `main` candidates and method selection order.
- [Java Language Specification, JDK 27 — 8.1.8 Implicitly Declared Classes](https://download.java.net/java/early_access/jdk27/docs/specs/jls/jls-8.html) — rules for implicitly declared classes in compact source files.
- [JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — how to launch classes, source files, and executable JAR entry-point requirements.
