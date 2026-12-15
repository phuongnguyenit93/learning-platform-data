# Declaring Methods, Fields, and Member Types in Compact Source Files

**Compact source files** are an **official language feature of Java 25**, finalized by **JEP 512 – Compact Source Files and Instance Main Methods**. With it, a small program can declare **methods**, **data fields**, and **member types** directly inside a `.java` file without writing an enclosing class via `class Program { ... }`. Java still compiles the program into **an implicitly declared class**: the code does not become a script detached from Java's object model.

This lesson belongs to the **Compact Source Files** chapter of the **Java 25** learning path. The goal is to properly declare members of the implicit class, distinguish instance and `static` members, understand access scope, use member records/enums/interfaces/classes, and recognize when to transition to a named class. Content prioritizes knowledge **that remains applicable in modern Java**, avoiding examples built on older previews or obsolete mechanisms.

## 1. Nature: file-level declarations are members of an implicit class

Consider `Greeting.java`:

```java
// Greeting.java — Java 25
String greeting = "Hello";

String message(String name) {
    return greeting + ", " + name + "!";
}

void main() {
    IO.println(message("Mai"));
}
```

Run with **JDK 25**:

```bash
java --version
java Greeting.java
```

Expected output:

```text
Hello, Mai!
```

We do not write `class Greeting`, yet semantically `greeting`, `message(...)`, and `main()` are still **members of a class** implicitly declared by the compiler. Here, all three are **instance** members because there is no `static` modifier. The Java launcher creates an instance of the implicit class and invokes `main()` on that instance.

Mental diagram:

```mermaid
flowchart TD
    F["Greeting.java (compact source file)"]
    F --> C["Implicit top-level class, final"]
    C --> A["field: greeting"]
    C --> B["method: message(String)"]
    C --> M["instance method: void main()"]
    M --> B
    B --> A
```

**Do not interpret the diagram as a mandatory source-to-source transformation.** The name and representation of the implicit class are determined by the implementation tool; the programmer **cannot call this class's name directly in source code**.

### Key properties of the implicit class

According to the Java 25 Java Language Specification, a class implicitly declared via a compact source file:

| Property | Practical consequence |
| --- | --- |
| Is a `final` top-level class | Cannot use the implicit class as a base class for inheritance |
| Belongs to the **unnamed package** and **unnamed module** | Has no package name to import as an API from another application |
| Extends `java.lang.Object`, declares no superinterfaces | Cannot use `extends`/`implements` on the implicit enclosing class |
| Has a no-argument default constructor | Launcher can create an instance for instance `main` |
| Cannot declare an explicit constructor | Cannot define `Greeting(...) { ... }` as in a named class |
| Must have at least one `main` method matching launch rules | A file containing only fields or helper types without `main` is invalid |
| Can declare fields, methods, member classes, and member interfaces | Still uses Java's familiar member model |

This distinguishes a compact source file from an **ordinary source file in the unnamed package**. A `class Hello { ... }` file is still a named class declaration, even without `package`; it **does not automatically become a compact source file**.

## 2. Syntax and what is allowed at file level

A compact source file can contain `import` statements at the top, followed by **class member declarations**. Among them there must be at least one method declaration, and the implicit class must have an eligible launchable `main`.

| Declaration outside explicit class braces | Valid? | Example |
| --- | --- | --- |
| Instance method | Yes | `int doubleOf(int x) { return x * 2; }` |
| `static` method | Yes | `static int triple(int x) { return x * 3; }` |
| Instance field | Yes | `private int total = 0;` |
| `static` field | Yes | `private static final int LIMIT = 10;` |
| Member class | Yes | `class Counter { ... }` |
| Member interface | Yes | `interface Formatter { ... }` |
| Member record/enum | Yes | `record Item(String name) {}` |
| Imports before declarations | Yes | `import java.time.LocalDate;` |
| `package com.example;` | **No** | The implicit class belongs to the unnamed package |
| Constructor of the implicit class | **No** | `Greeting() { ... }` |
| Standalone initializer block | **No** | `{ total++; }` or `static { ... }` |

**Distinguish initializer blocks from field initializers:** writing `int total = 5;` is valid; writing a block `{ total = 5; }` at file level as an initializer for the implicit class is not. **Named** member classes inside the file still follow their own ordinary constructor and initializer rules.

### Declaration order

Fields, methods, and member types can be placed in various positions within the member declaration section (after `import`). The following example is still valid:

```java
// OrderIndependent.java
void main() {
    IO.println(buildMessage());
}

record Customer(String name) {}

String buildMessage() {
    return "Customer: " + new Customer("Lan").name();
}
```

However, **field initialization order** and *illegal forward reference* rules remain the same as in ordinary Java classes. Being able to place a method before a field **does not** mean arbitrary initializer expressions can freely reference fields declared later.

## 3. Declaring multiple methods and organizing small logic

A compact source file is not limited to `void main()`. Processing can be split into methods to make it easier to test, read, and reuse internally.

```java
// PriceTool.java
import java.math.BigDecimal;

BigDecimal subtotal(BigDecimal price, int quantity) {
    if (quantity < 0) {
        throw new IllegalArgumentException("Quantity must be non-negative");
    }
    return price.multiply(BigDecimal.valueOf(quantity));
}

BigDecimal applyDiscount(BigDecimal amount, int percent) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid percentage");
    }
    return amount.multiply(
        BigDecimal.valueOf(100 - percent)
                  .movePointLeft(2));
}

void printResult(BigDecimal amount) {
    IO.println("Total amount: " + amount.toPlainString());
}

void main() {
    var total = subtotal(new BigDecimal("125000"), 2);
    printResult(applyDiscount(total, 10));
}
```

Run:

```bash
java PriceTool.java
```

Expected output:

```text
Total amount: 225000.00
```

The methods `subtotal`, `applyDiscount`, and `printResult` are **instance methods** that can be called directly from instance `main()`. There is no need to add `static` everywhere just to "be callable from main."

Code organization notes:

- If business logic uses `BigDecimal`, prefer constructing from a **string** or APIs designed clearly for precision; avoid careless conversion from `double` when calculating money.
- Splitting helper methods within the same file makes a small program easier to read, but **does not automatically create a reusable API** across packages.
- When logic requires multiple responsibility groups, a test framework, dependency management, or API versioning, transition to named classes/records in a standard project structure.

### Methods receiving command-line arguments

In Java 25, instance `main` can accept `String[]`:

```java
// Echo.java
String prefix = "Argument";

void main(String[] args) {
    if (args.length == 0) {
        IO.println("Please pass at least one argument.");
        return;
    }
    for (int i = 0; i < args.length; i++) {
        IO.println(prefix + " " + i + ": " + args[i]);
    }
}
```

```bash
java Echo.java alpha beta
```

Declaring `public static void main(String[] args)` is **not required** for programs run with Java 25. `void main()` and `void main(String[] args)` are two common forms; `static` forms remain valid. A `private void main()` method is **not eligible** as a program entry point.

If both `main(String[])` and `main()` are eligible, the launcher prioritizes the form **with the `String[]` parameter**. Avoid intentionally defining multiple `main` methods in a small lesson if doing so makes the actual execution path unclear to readers.

## 4. Instance and `static` fields: avoiding state confusion

A field declared at file level is also a field of the implicit class. Without `static`, it is an **instance field**:

```java
// CounterDemo.java
private int count = 0;
private final String label = "Processed";

void increment() {
    count++;
}

void printCount() {
    IO.println(label + ": " + count);
}

void main() {
    increment();
    increment();
    printCount();
}
```

Output:

```text
Processed: 2
```

When the launcher creates the instance, fields are initialized according to normal Java rules before instance `main()` executes. They **are not global variables** and do not persist values across separate process runs.

### Constant fields and `static` helpers

```java
// Scale.java
private static final int FACTOR = 3;
private int base = 7;

static int scale(int value) {
    return value * FACTOR;
}

int result() {
    return scale(base);
}

void main() {
    IO.println(result()); // 21
}
```

Here, `scale` is a static method so it **cannot directly access** `base` (an instance field) without an object. Conversely, the instance method `result()` is allowed to call the static method.

**Invalid** example:

```java
// InvalidStaticAccess.java — intentionally invalid for learning, do not run directly.
int number = 5;

static void main() {
    IO.println(number); // ERROR: static context cannot reference an instance field.
}
```

**The fix** is to change it to `void main()` or redesign `number` to genuinely be static state if needed. Do not try to write `new InvalidStaticAccess()` in a compact source file: **the implicit class's name cannot be referenced in source code**, even when the compilation tool uses the filename in bytecode.

### Is mutable state really needed?

For a CLI program processing lists, local variables inside `main` are usually safer and easier to understand than mutable fields. Use fields when multiple methods genuinely need to share **state of the same instance**. Do not use `static` as an arbitrary data store if doing so hurts testability or introduces race conditions later when the application runs concurrently.

## 5. Declaring member types: classes, records, enums, and interfaces

An easily overlooked feature of compact source files is that in addition to fields and methods, you can declare **member types**. They are **types nested inside the implicit class**, not independent top-level types just because they appear at the file level.

The following example declares:

- `record Product`: immutable data of an item.
- `enum StockStatus`: finite inventory states.
- `interface StockPolicy`: classification contract.
- `class ThresholdPolicy`: implementation of the interface.

```java
// StockReport.java
record Product(String sku, int stock) {
    Product {
        if (sku == null || sku.isBlank() || stock < 0) {
            throw new IllegalArgumentException("Invalid product data");
        }
    }
}

enum StockStatus {
    OUT_OF_STOCK,
    LOW,
    AVAILABLE
}

interface StockPolicy {
    StockStatus classify(Product product);
}

class ThresholdPolicy implements StockPolicy {
    @Override
    public StockStatus classify(Product product) {
        if (product.stock() == 0) {
            return StockStatus.OUT_OF_STOCK;
        }
        return product.stock() <= 5
            ? StockStatus.LOW : StockStatus.AVAILABLE;
    }
}

void main() {
    StockPolicy policy = new ThresholdPolicy();
    var products = List.of(
        new Product("A01", 0),
        new Product("B02", 3),
        new Product("C03", 18)
    );

    for (Product product : products) {
        IO.println(product.sku() + " => " + policy.classify(product));
    }
}
```

Expected output:

```text
A01 => OUT_OF_STOCK
B02 => LOW
C03 => AVAILABLE
```

**Why are these types valid?** They are *member class* or *member interface* declarations inside the enclosing implicit class. Records and enums are specialized kinds of Java classes and can be used as member types. The `static`/instance rules of nested types **remain identical to those in ordinary Java classes**:

| Kind | Behavior when declared as a member |
| --- | --- |
| `record Product(...)` | Member record is **implicitly `static`**, holds no reference to enclosing instance |
| `enum StockStatus` | Member enum is **implicitly `static`** |
| `interface StockPolicy` | Member interface is **implicitly `static`** |
| `class ThresholdPolicy` | Ordinary member class, defaults to an **inner class** unless marked `static` |
| `static class Calculator` | Static nested class, needs no enclosing class instance |

In the example, `new ThresholdPolicy()` is valid inside instance `main()` because a current enclosing instance exists. A member class can read instance fields of the implicit class if the design requires it:

```java
// InnerClassDemo.java
private int messagesSent = 0;

class Messenger {
    void send(String text) {
        messagesSent++;
        IO.println(text);
    }
}

void main() {
    var messenger = new Messenger();
    messenger.send("First");
    messenger.send("Second");
    IO.println("Message count: " + messagesSent);
}
```

If access to the enclosing class's state is not needed, a `static class` or record can be used; this reduces unnecessary coupling. **Avoid trying to access nested types via the implicit class's name** (such as `StockReport.Product` in other source code): the implicit class cannot serve as a public namespace/API like a named class.

### Can member types be declared `private`?

Yes. Member types accept modifiers according to standard Java nested-type rules. The following example is valid in a compact source file:

```java
// InternalType.java
private record Reading(int value) {}

private Reading read() {
    return new Reading(42);
}

void main() {
    IO.println(read().value());
}
```

However, even if a member type has the `public` modifier, the enclosing implicit class **has no name referenceable in source code**. Therefore **do not use compact source files to publish library APIs**. When types need to be imported, reused, or versioned independently, move them into top-level named classes/records/interfaces in an appropriate package.

## 6. Access scope and limitations of the implicit class

Several rules remain ordinary Java rules:

1. **Fields and methods** default to package-private access if no modifier is given; `private`, `protected`, and `public` may be used per member rules.
2. **Methods** default to instance methods unless declared `static`.
3. **Fields** default to instance fields; `static final` can be declared for constants.
4. **Member types** follow nested-type rules: inner classes differ from static nested classes, records, enums, or interfaces.
5. **`this`** can be used inside instance methods to refer to the implicit class's instance, but **the implicit class's name cannot be written** in source code.
6. **Imports** must appear before member declarations; there is no package declaration syntax for compact compilation units.

Example using `this` and a method reference:

```java
// Printer.java
private String decorate(String value) {
    return "[ " + value + " ]";
}

void main() {
    List.of("A", "B", "C")
        .stream()
        .map(this::decorate)
        .forEach(IO::println);
}
```

This is a **method reference to an instance method**, completely valid. Conversely, `Printer::decorate` is not a valid way to refer to the implicit class's method in source code.

### Do not declare constructors or initializer blocks on the enclosing class

**Intentionally invalid** example:

```java
// InvalidInitialization.java — invalid.
int count;

{                       // ERROR: instance initializer of the implicit class.
    count = 10;
}

static {                // ERROR: static initializer of the implicit class.
    IO.println("Start");
}

void main() {
    IO.println(count);
}
```

Fix using a **field initializer** or a clearly named initialization method:

```java
// ValidInitialization.java
private int count = 10;

private int calculateStart() {
    return count * 2;
}

void main() {
    IO.println(calculateStart());
}
```

If custom constructors, managing multiple object types, or dependency injection are required, that is a signal to **use a named class** rather than pushing a compact source file to awkward limits.

## 7. Automatic imports from `java.base` and explicit imports

In a compact source file, the compiler automatically imports on demand **public top-level types exported from packages of the `java.base` module**. You can use `List`, `Map`, `Stream`, `LocalDate`, `BigDecimal`, etc., without declaring corresponding imports, matching the idea of `import module java.base;`.

```java
// DailySummary.java
record Summary(LocalDate day, List<Integer> numbers) {}

void main() {
    var data = new Summary(LocalDate.of(2026, 11, 27),
        List.of(3, 5, 8));
    int sum = data.numbers()
                  .stream()
                  .mapToInt(Integer::intValue)
                  .sum();
    IO.println(data.day() + " — sum = " + sum);
}
```

**Auto-importing `java.base` does not mean auto-importing all of Java SE.** For example, `javax.swing.JFrame` belongs to `java.desktop`, not `java.base`; you must import the appropriate module/package and configure dependencies properly. Libraries outside Java SE must still be on the classpath/module-path.

Additionally, **the static methods of `java.lang.IO` are not auto-static-imported**. Writing `IO.println("...")` is valid; writing `println("...")` is only valid when `import static java.lang.IO.println;` is present or an appropriate `println` method is defined.

If you manually add multiple module imports or on-demand imports that contain **two types with the same simple name**, the compiler may report an ambiguous type error. In that case, use an explicit single-type import or a fully qualified name to disambiguate. The convenience of compact source files **does not eliminate** Java's resolution and accessibility rules.

## 8. A combined practical example: single-file inventory report

Create `InventoryCli.java` with these components:

- **Instance field** `private final List<Item> items` holding run data.
- **Member record** `Item` modeling item details.
- **Member enum** `Risk` classifying stock levels.
- **Instance methods** `add`, `risk`, `printReport` separating business logic.
- **Instance `main(String[] args)`** reading command-line data or using sample data.

```java
// InventoryCli.java — Java 25, no --enable-preview required
private final List<Item> items = new ArrayList<>();

private record Item(String name, int stock) {
    Item {
        if (name == null || name.isBlank() || stock < 0) {
            throw new IllegalArgumentException("Invalid item");
        }
    }
}

private enum Risk { EMPTY, LOW, OK }

private Risk risk(Item item) {
    if (item.stock() == 0) return Risk.EMPTY;
    return item.stock() <= 5 ? Risk.LOW : Risk.OK;
}

private void add(String name, int stock) {
    items.add(new Item(name, stock));
}

private void printReport() {
    IO.println("=== INVENTORY REPORT ===");
    for (Item item : items) {
        IO.println(item.name() + ": " + item.stock()
            + " (" + risk(item) + ")");
    }
    int total = items.stream().mapToInt(Item::stock).sum();
    IO.println("Total stock: " + total);
}

void main(String[] args) {
    if (args.length == 0) {
        add("Pen", 10);
        add("Notebook", 4);
        add("Ruler", 0);
    } else {
        for (String arg : args) {
            String[] parts = arg.split(":", 2);
            if (parts.length != 2) {
                IO.println("Syntax: name:quantity");
                return;
            }
            try {
                add(parts[0], Integer.parseInt(parts[1]));
            } catch (IllegalArgumentException ex) {
                IO.println("Invalid data: " + arg);
                return;
            }
        }
    }
    printReport();
}
```

**Why catch only one exception type?** `NumberFormatException` extends `IllegalArgumentException`, so `catch (NumberFormatException | IllegalArgumentException ex)` is an **invalid** multi-catch. Catching `IllegalArgumentException` here handles both malformed numbers and validation failures in `Item`. In a real application, syntax errors and business validation errors can be separated into distinct messages so users can fix them more easily.

Run:

```bash
java InventoryCli.java
java InventoryCli.java "Apple:8" "Orange:2" "Guava:0"
```

This example demonstrates declaring **methods + fields + member types** together in a compact source file. Neither `public class InventoryCli` nor preview flags are needed. However, for larger programs, `Item`, reporting logic, and the `main` class should be separated into distinct types/files with clear packages.

## 9. Assessing when to switch to a named class

Compact source files are an **applicable** choice in Java 25 for small programs. However, not every application component belongs in the same implicit file.

| Scenario | Keep compact source file | Move to ordinary class/package |
| --- | --- | --- |
| Demonstrating Java mechanisms or small calculations | Usually suitable | Not needed unless complexity increases |
| Small data-processing CLI running standalone | Suitable | When needing multiple commands, config, or persistence |
| Data with 1–2 small records and enums | Can be reasonable | When multiple places need to import/reuse them |
| Multiple services, dependency injection, or unit tests | Usually no longer advantageous | Choose a structure with clear responsibilities |
| Public library API | Not suitable | Use named top-level types and packages |
| Spring Boot or large modularized application | Consider only for demos/utilities | Use standard organization, build/test/versioning |

### Step-by-step conversion

Compact source:

```java
// SimpleTool.java (compact)
private int doubleOf(int x) {
    return x * 2;
}

void main() {
    IO.println(doubleOf(21));
}
```

Converted to an explicit class:

```java
// SimpleTool.java (ordinary source file)
public class SimpleTool {
    private int doubleOf(int x) {
        return x * 2;
    }

    void main() {
        IO.println(doubleOf(21));
    }
}
```

In **Java 25**, instance `main()` is not restricted to compact source files: a named class with a valid `main` candidate can also be launched directly. When moving to a project that must support older JDKs, adjust the entry point according to the **target JDK's** capabilities rather than assuming Java 25 syntax runs on Java 17/21.

To allow helper types to be imported from other packages, create separate **top-level classes/records/interfaces** with package names, rather than expecting member types of an implicit class to form an exportable API.

## 10. Common compilation errors and misconceptions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| "`void main()` is not understood by javac" | Toolchain/JDK older than 25, or compiling with older `--release` | Select Java 25 toolchain, configure `--release 25` if required by build |
| "`main` not found" | File lacks a valid `main` candidate | Add `void main()` or `void main(String[] args)` |
| "`List` not recognized without import" | File was converted to an ordinary class, or toolchain is not JDK 25 | Add explicit import or use valid compact source file syntax |
| "Cannot reference class by filename" | Enclosing class is **implicit**, has no usable name in source | Use `this`/instance methods; switch to a named class if an API is needed |
| "Illegal static reference" | Static method accesses an instance field/method | Make it an instance method or design appropriate static state |
| "Illegal modifier/initializer" | Placed constructor or initializer block at file level | Use field initializers/methods or an explicit class |
| "Ambiguous type" | Two types share a simple name from on-demand imports | Use an explicit import or fully qualified name |
| "Cannot import helper record from another project" | Helper is a **member** of the implicit class | Extract into a top-level record in a named package |
| "File runs, but tests/libraries cannot reuse it" | Compact source files are not designed as module/library APIs | Transition to a Java project with explicit classes and packages |

### An invalid file declaring only types

```java
// JustTypes.java — not a compact program with main.
record Item(String code) {}
enum State { NEW, DONE }
```

A file containing only **top-level record/enum** declarations is parsed as an ordinary compilation unit, not a valid self-running compact program. If you want those types to be **member types** of the implicit class, add a file-level method:

```java
// WithMain.java
record Item(String code) {}
enum State { NEW, DONE }

void main() {
    IO.println(new Item("A01") + " / " + State.NEW);
}
```

Once `void main()` exists at the file level, those types become **member types of the implicit class**, no longer independent top-level classes.

### An invalid file due to `package` in a compact compilation unit

```java
// InvalidPackage.java — invalid under compact source file syntax.
package com.example;

void main() {
    IO.println("Hello");
}
```

If `package com.example;` is needed, declare a **named class** and place `main` inside it, instead of mixing a `package declaration` with file-level members of an implicit class.

## 11. Self-check practice exercises

### Exercise 1 — Instance methods and data fields

Create `Wallet.java` using only `private int balance = 0;`, methods `deposit(int)`, `withdraw(int)`, and `void main()`. Run a sequence of valid and invalid transactions. Requirements: clear validation, non-negative balance, and do not use `static` just to call helpers.

**Questions to answer:** Do `deposit`/`withdraw` calls inside one `main()` share the same instance state? What happens when running `java Wallet.java` again from scratch?

### Exercise 2 — Member records and enums

Create `GradeReport.java` with member record `Student(String name, int score)` and enum `Level { PASS, FAIL }`. Write `Level classify(Student)`, iterate over a `List<Student>`, and print the results. Then add an inner class that counts passing students.

**Questions to answer:** Why do member records and enums not need an instance of the implicit class to reference the type, whereas a non-`static` inner class is tied to the enclosing instance?

### Exercise 3 — Splitting files as responsibilities grow

Take `InventoryCli.java`, extract `Item` into a top-level record with an explicit package, and move reporting into a service class. Keep the Java 25 entry point simple, and add one unit test for validation and one test for total inventory.

**Questions to answer:** At what point do compact source files stop making a program **easier to understand**? Where do the benefits of top-level named types, packages/imports, and testability emerge?

### Assessment checklist

| Criterion | How to demonstrate |
| --- | --- |
| Runs on Java 25 without preview flags | `java --version` and running the file directly |
| Distinguishes instance/static | Explains which fields and helpers require an instance |
| Declares member types | Working examples of record, enum, interface, or inner class |
| Understands syntax constraints | Does not declare constructors or initializer blocks on the implicit class |
| Understands package/API limits | Does not attempt to reference the implicit class name from other source files |
| Validates input data | Meaningful validation and error messages |
| Knows how to move to ordinary classes | Conversion preserves program semantics |

## 12. Standard references

The following documents describe the **official Java 25 behavior**:

- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): goals, limitations, and finalization process.
- [Oracle Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): guide to creating/running compact source files, members, auto-imports, and `IO`.
- [Java Language Specification SE 25 — §7.3 Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3): rules for compact compilation units and placement of member declarations.
- [Java Language Specification SE 25 — §8.1.8 Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8): implicit classes, member types, prohibition of constructors/initializer blocks.
- [Java Language Specification SE 25 — §12.1.4 Invoke the Main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): eligible `main` forms and selection priority.

**Conclusion:** Java 25 allows declaring **methods, fields, and member types** directly inside a compact source file, yet those declarations remain **members of an implicitly declared class**, obeying Java's rules for `static`, instance, access modifiers, and nested types. This feature reduces ceremony for examples, small tools, and CLIs; when public APIs, explicit packages, or complex dependencies/tests are needed, switch to named classes and ordinary Java structure. That is how to use modern Java 25 without mistaking conciseness for skipping software design.
