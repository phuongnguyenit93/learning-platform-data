# Package, Constructor, and Reference Limitations of the Implicit Class

Compact source files let you write small Java programs without declaring an enclosing class. The compiler automatically generates a top-level class to contain the fields, methods, and member types declared directly in the file. This class is called an *implicitly declared class*.

This mechanism suits single-file programs, exercises, and illustrative examples. However, an implicitly declared class has fixed characteristics: it belongs to the unnamed package, has no name usable in source code, disallows declaring constructors, and cannot choose a superclass or superinterface. Understanding these boundaries helps determine when to keep using a compact source file and when to move to an ordinary class.

The rules in this lesson reflect stable behavior starting in Java 25, retained in Java 26. Java 23 introduced compact source files in preview; the material below focuses on the finalized specification rather than relying on old preview behavior.

## 1. How Is the Implicitly Declared Class Created?

A compact source file can contain `import` declarations, fields, methods, member classes, and member interfaces. At least one method must be declared. Members outside an explicit `class` declaration are interpreted as members of the implicitly declared class.

Minimal example:

```java
String greeting = "Xin chào Java";

void main() {
    System.out.println(greeting);
}
```

The source code does not declare `class`, yet the compiler still creates a class to hold the `greeting` field and `main` method. The `main` method here is an instance main method; the launcher instantiates an object of the implicitly declared class using its default constructor and then invokes that method.

The implicitly declared class has these properties:

- It is a top-level class (`top-level class`) and has the `final` modifier.
- It has package access (`package access`), not `public`.
- It resides in the unnamed package and unnamed module.
- It directly extends `java.lang.Object` and implements no interfaces.
- It has a valid name chosen by the host system. In file-based source implementations, this name is typically based on the filename, though that is an implementation detail.
- It must have at least one `main` method satisfying Java's launch rules.

Fields, methods, classes, and interfaces declared directly in a compact source file become members of the implicitly declared class. They do not become independent top-level types alongside the implicitly declared class.

## 2. Package and Module Limitations

### Cannot Declare a Named Package

The syntax of a compact compilation unit allows `import` declarations at the top of the file, followed by class member declarations. There is no syntactic position for a `package` declaration.

Therefore, a compact source file always creates the implicitly declared class in the unnamed package. The following example is invalid:

```java
package com.example.report;

void main() {
    System.out.println("Daily report");
}
```

If the program needs to belong to package `com.example.report`, use an ordinary compilation unit and declare an explicit class:

```java
package com.example.report;

public class DailyReport {
    public static void main(String[] args) {
        System.out.println("Daily report");
    }
}
```

### Cannot Use the Implicit Class as a Package API

Classes in the unnamed package cannot be explicitly referenced from source code inside a named package. Likewise, code in a named module cannot depend on a package in the unnamed module as a normal dependency.

The implicitly declared class also has only package access. Consequently, a compact source file is unsuitable for creating a `public` class as an entry point for other modules or libraries. When publishing an API, place the class in a named package, declare suitable access modifiers, and organize modules according to the application's structure.

### Types Declared in the File Are Member Types

If you write a class or interface declaration directly in a compact source file, that type becomes a member class or member interface of the implicitly declared class. Example:

```java
void main() {
    Formatter formatter = new Formatter();
    System.out.println(formatter.format("Java"));
}

static class Formatter {
    String format(String topic) {
        return "Đang học: " + topic;
    }
}
```

`Formatter` is a nested member class inside the implicitly declared class, not an independent top-level class in the package. This is convenient for helpers serving only a single-file program. If multiple standalone types are needed for reuse across packages, move them into separate classes in named packages.

## 3. Constructor and Initialization Limitations

### Only a Default No-Argument Constructor

The implicitly declared class is provided with a default no-argument constructor. A compact source file cannot declare an explicit constructor, nor can it declare parameterized constructors or overload constructors.

The following is invalid:

```java
void main() {
    System.out.println("Inventory");
}

Inventory(String name) {
    // Cannot declare a constructor for the implicitly declared class.
}
```

The launcher uses this default constructor when it needs to create an object to invoke an instance main method. Programmers cannot write `new Inventory(...)` to instantiate the implicitly declared class themselves because the class name cannot be referenced in source code.

### No Instance Initializers or Static Initializers

A compact source file also cannot declare initializer blocks of the form:

```java
{
    // Instance initializer: disallowed at compact source file level.
}

static {
    // Static initializer: disallowed at compact source file level.
}
```

Field declarations with initializer expressions remain valid. For multi-step initialization logic, write a dedicated method and call it from `main`:

```java
String reportName = "Daily inventory";
List<String> products = new ArrayList<>();

void main() {
    loadSampleData();
    System.out.println(reportName + ": " + products);
}

void loadSampleData() {
    products.add("Keyboard");
    products.add("Mouse");
}
```

In this example, fields are initialized right at declaration; the `loadSampleData()` method handles setup requiring multiple statements. `List` and `ArrayList` can be used by simple name because their corresponding packages are exported by `java.base`.

### Cannot Choose a Superclass or Interface for the Implicit Class

The implicitly declared class always extends `Object`, has no superinterfaces, and is declared `final`. Therefore, a compact source file provides no place to write `extends BaseClass` or `implements Runnable` for the implicit class itself.

This does not prevent member classes declared inside the file from extending other classes or implementing interfaces. The restriction applies to the implicitly declared class enclosing the members. If the program class itself must participate in an inheritance hierarchy, declare an explicit class.

## 4. Limitations When Referencing the Implicit Class

The name of the implicitly declared class is determined by the host system and is not in the name scope usable within source code. Hence, you cannot rely on the filename to reference this class, even if the compiler emits a `.class` file with a matching name.

For instance, inside `Inventory.java`, you must not assume you can write:

```java
Inventory app = new Inventory(); // Error: cannot reference the implicit class by name.
Function<String, String> normalizer = Inventory::normalize; // Assuming normalize is a static method.
```

Both expressions require an accessible class name `Inventory`. The implicitly declared class provides no such name, so it cannot be used to instantiate objects directly or as a qualifier for a method reference to a static method of that same class.

Within the implicitly declared class, members can still be invoked by simple name. Inside an instance method or instance main method, `this` and method references to instance methods can be used:

```java
import java.util.function.Supplier;

String applicationName = "Inventory";

void main() {
    Supplier<String> nameProvider = this::currentName;
    System.out.println(nameProvider.get());
    System.out.println(applicationName);
}

String currentName() {
    return applicationName;
}
```

`this::currentName` refers to the instance method on the object created by the launcher. `this` cannot be used inside a static method. To call a static method within the same class, call it by method name within class scope; however, you cannot write a method reference like `Inventory::normalize` because the implicit class name cannot be referenced.

## 5. Comprehensive Example and How to Move to an Explicit Class

The following example shows an organization suited to a compact source file: fields and methods belong to the implicitly declared class, the helper is a member class, and instance main is the program entry point.

```java
String reportName = "Daily inventory";
List<String> products = new ArrayList<>();

void main() {
    products.add("Keyboard");
    products.add("Mouse");

    Formatter formatter = new Formatter();
    System.out.println(formatter.title(reportName));
    products.forEach(System.out::println);
}

static class Formatter {
    String title(String value) {
        return "Report: " + value;
    }
}
```

This is a concise style for standalone programs. When the program needs a named package, parameterized constructors, the ability to be referenced from other classes, or inheritance/interface implementation on the main class, convert to an ordinary class:

```java
package com.example.inventory;

import java.util.ArrayList;
import java.util.List;

public class InventoryReport {
    private final String reportName;
    private final List<String> products = new ArrayList<>();

    public InventoryReport(String reportName) {
        this.reportName = reportName;
    }

    public void print() {
        products.add("Keyboard");
        products.add("Mouse");
        System.out.println("Report: " + reportName);
        products.forEach(System.out::println);
    }

    public static void main(String[] args) {
        new InventoryReport("Daily inventory").print();
    }
}
```

An explicit class has a stable name for other classes to reference, belongs to a specified package, and can declare constructors, initializers, superclasses, and interfaces as needed. This is the right choice once the program starts gaining multiple components or needs to become part of a library or large application.

## 6. Choosing the Appropriate Structure

| Requirement | Compact Source File | Ordinary Class |
| --- | --- | --- |
| Short example, exercise, single-file utility | Suitable | Usable, though requires more declarations |
| Use a named package | Not supported for implicit class | Supported |
| Provide a `public` class for other packages | Not suitable | Supported |
| Parameterized or multiple constructors | Not supported for implicit class | Supported |
| Inheritance or implementing interfaces on main class | Not supported for implicit class | Supported |
| Helper used only within one program | Can declare member class/interface | Can declare separate class |
| Referenced directly by name from other classes | Cannot reference implicit class | Referenceable per access rules |

If a program only needs an entry point to demonstrate syntax or handle a small task, a compact source file helps keep focus on the logic. When needing namespaces, reusable APIs, custom constructors, or inheritance hierarchies, switch to an explicit class rather than trying to turn the implicit class into an architectural component.

Compact source files are a stable feature starting in Java 25. On JDK 25 or later, they can be used directly without enabling preview. When authoring docs or examples for JDK 23, state clearly that the feature was in preview at that time; do not take preview details that have changed as rules for current JDKs.

## References

- [Java Language Specification 26, §7.3 — Compilation Units](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.3): compact compilation unit syntax, package scope, and automatic type imports.
- [Java Language Specification 26, §8.1.8 — Implicitly Declared Classes](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.1.8): implicitly declared class properties, default constructor, and allowed members.
- [Oracle Java 26 Language Guide — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/26/language/compact-source-files-instance-main-methods.html): examples, package/constructor/class-reference limitations, and growing a program.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): design rationale and official status of the feature in Java 25.
