# `var` in Method Bodies, Constructors, and Initializer Blocks (Java 10+)

## Goal

In Java, `var` enables the compiler to **infer the type of a local variable from its initializer expression**. Local-Variable Type Inference was introduced in Java 10 and remains supported in modern Java versions. It reduces repetitive type declarations, yet it **does not turn Java into a dynamically typed language**.

This lesson focuses on three valid locations for local variable declaration statements:

1. **Inside method bodies**: instance methods, `static` methods, `main`, and nested blocks within them.
2. **Inside constructor bodies**: temporary variables used to validate, normalize, and convert inputs before assigning them to fields.
3. **Inside class initializer blocks**: instance initializer blocks `{ ... }` and static initializer blocks `static { ... }`.

Common ground: `var` appears **inside an executable block**, declaring a **local variable**. You cannot replace the declared type of a field, a method/constructor parameter, or a return type with `var`.

## 1. Understanding Precisely What `var` Infers

Compare these two type-equivalent statements:

```java
String greeting = "Hello";
var message = "Hello"; // compiler infers String
```

`message` has a **fixed `String` type at compile time**. Subsequently, `message = "Hi";` is valid, whereas `message = 42;` is a compile-time error. The compiler relies on **the type of the initializer expression right at the declaration**, without looking at assignments on later lines.

Several examples:

```java
var attempts = 3;                  // int (primitive type)
var ratio = 0.5;                   // double
var title = "Java";                // String
var tags = java.util.List.of("a", "b"); // List<String>
var sample = new int[] {1, 2, 3}; // int[]
final var timeoutSeconds = 30;    // final int
```

`var` **does not automatically imply `final`** and does not alter the mutability of an object's contents. `final var timeoutSeconds` only prevents reassigning the variable; for a variable referencing a mutable object, `final` still does not freeze that object's state.

Key takeaway: this is a **language and compiler** feature; no runtime type named `var` is created for the variable. When reading code, you can mentally substitute `var` with the inferred type to determine whether assignments and method calls are valid.

## 2. Inside Method Bodies: Concise Data Processing with Static Type Checking Intact

`var` is valid for local variables with an initializer expression inside instance or `static` method bodies:

```java
import java.util.Locale;

public class LabelFormatter {
    public String format(String input) {
        var trimmed = input.trim();                    // String
        var normalized = trimmed.toLowerCase(Locale.ROOT); // String
        var length = normalized.length();              // int

        return normalized + " (" + length + ")";
    }
}
```

Here, `String` and `int` are determined at compile time. The variables `trimmed`, `normalized`, and `length` are scoped strictly to the `format` method, from their declaration to the end of the enclosing block. They are **not fields** and do not become properties of the `LabelFormatter` object after the method returns.

You can also declare `var` inside nested blocks within a method:

```java
void printUppercase(java.util.List<String> words) {
    for (var word : words) { // element type: String
        var upper = word.toUpperCase(java.util.Locale.ROOT);
        System.out.println(upper);
    }

    for (var index = 0; index < words.size(); index++) { // int
        System.out.println(words.get(index));
    }

    if (!words.isEmpty()) {
        var first = words.get(0); // String; only inside the if block
        System.out.println("First: " + first);
    }
}
```

This is an **illustrative method snippet meant to be placed inside a class**, not a standalone runnable Java file. `var word` in the `for-each` loop infers its type from the element type of `words`; it has no separate `= initializer` in the declaration because the iteration source supplies the type. `var index = 0` in a standard `for` loop infers `int` from `0`. The variable `first` is no longer in scope after the closing `}` of the `if` block.

Additionally, inside a method, the `try (var resource = ...)` resource declaration syntax also uses local type inference (for instance, a reader variable created by `Files.newBufferedReader(...)`); the resource must still satisfy `try-with-resources` rules. These are **additional locations for local variables inside method bodies**, not a new capability for declaring fields.

## 3. Inside Constructor Bodies: Temporary Variables to Normalize Input

Constructor parameters must have explicit types, whereas variables created **inside the constructor body** can use `var`:

```java
import java.util.List;
import java.util.Locale;

public final class LessonConfig {
    private final String name;
    private final List<String> topics;

    public LessonConfig(String rawName) {
        var cleaned = rawName.trim();                  // String
        var normalized = cleaned.toLowerCase(Locale.ROOT); // String
        var selectedTopics = List.of(normalized, "java");  // List<String>

        this.name = normalized;
        this.topics = selectedTopics;
    }

    public String name() {
        return name;
    }

    public List<String> topics() {
        return topics;
    }
}
```

This is a standalone compilable class, though it lacks `main` so it cannot be executed directly via `java LessonConfig`. The key lies in the distinction between:

- **Fields** `name`, `topics`: must be declared with explicit types and persist as object state.
- **Parameter** `String rawName`: must have an explicit type in the constructor declaration.
- **Local variables** `cleaned`, `normalized`, `selectedTopics`: have their types inferred by `var` inside the constructor body and serve only the initialization process.

`this.name = normalized;` is an assignment from a local variable to a field; it does not turn `normalized` into a field. Once the constructor finishes, the fields `name` and `topics` remain part of the object, while the local variables go out of scope.

In practice, constructors are often a good place to use `var` for results with obvious types such as `trim()`, `toLowerCase(...)`, parsing operations, and collection creation. For expressions returning hard-to-guess types or carrying significant API meaning, consider writing the explicit type for readability.

## 4. Inside Initializer Blocks: Distinguishing `static { }` and `{ }`

Inside a class body, Java supports **two kinds of initializer blocks**. Both contain executable statements and can declare local variables using `var`.

### 4.1. Static Block `static { ... }`

```java
public class Limits {
    private static final int MAX_ITEMS;

    static {
        var base = 2;   // int, local variable of the static block
        var extra = 1;  // int
        MAX_ITEMS = base + extra;
    }
}
```

A `static` block runs when the class is initialized according to JVM rules, typically before the class is first actively used. It does not run again each time a new object is created. `base` and `extra` are used only inside the static block; `MAX_ITEMS` is the **`static` field** that persists for other methods to use.

Because this is a `static` context, code inside this block cannot use `this` or directly access instance fields without an object reference. `var` does not change that rule.

### 4.2. Instance Initializer Block `{ ... }`

```java
public class DisplaySettings {
    private String prefix;

    {
        var fallback = "Course"; // String, local variable
        prefix = fallback;       // assign to instance field
    }

    public DisplaySettings() {
        // The instance initializer block runs before this constructor body.
    }

    public String prefix() {
        return prefix;
    }
}
```

A block without the `static` keyword is an **instance initializer**. It executes whenever an object is created, during instance initialization prior to the corresponding constructor body. It is typically used to share initialization logic across multiple constructors, though in simple cases assigning directly at the field declaration or initializing inside constructors is usually easier to understand.

Important ordering points:

1. Class initialization (including the corresponding `static` fields/blocks) occurs according to class initialization rules, independent of each constructor call.
2. When creating an instance, superclass initialization is handled before this class's own field initializers and instance initializers.
3. Field initializers and instance initializers of the class execute in **source order**, before the class's constructor body.
4. The variable `var fallback` is scoped only to the instance initializer; the field `prefix` is what persists after the block finishes.

Do not confuse them:

```java
class Example {
    // var count = 1;    // WRONG: field declaration using var
    int count = 1;       // RIGHT: explicit field type

    static {
        var local = 1;   // RIGHT: local variable in static block
    }

    {
        var local = 2;   // RIGHT: local variable in instance block
    }
}
```

## 5. Complete Example: All Three Locations in One Program

Create a file named **`VarScopeDemo.java`** with the following content; the code uses APIs and syntax valid since Java 10 and runs on Java 17+ as well:

```java
import java.util.List;
import java.util.Locale;

public final class VarScopeDemo {
    private static final int MAX_ITEMS;

    // Static initializer block: local var, runs when the class is initialized.
    static {
        var base = 2;
        var extra = 1;
        MAX_ITEMS = base + extra;
    }

    private String prefix;
    private final List<String> tags;

    // Instance initializer block: local var, runs when each object is created.
    {
        var defaultPrefix = "Course";
        prefix = defaultPrefix;
    }

    // Constructor body: local var to normalize input data.
    public VarScopeDemo(String raw) {
        var normalized = raw.trim().toLowerCase(Locale.ROOT);
        tags = List.of(normalized, "java");
    }

    // Method body: local var storing intermediate results.
    public String describe() {
        var joined = String.join(", ", tags);
        var description = prefix + ": " + joined + " | max=" + MAX_ITEMS;
        return description;
    }

    public static void main(String[] args) {
        var example = new VarScopeDemo("  VAR  ");
        System.out.println(example.describe());

        var count = 2;
        count++;
        System.out.println("count=" + count);
    }
}
```

Compile and run:

```bash
javac --release 10 VarScopeDemo.java
java VarScopeDemo
```

Exact output:

```text
Course: var, java | max=3
count=3
```

Step-by-step explanation:

- When the `VarScopeDemo` class initializes, the `static` block uses two local `int` variables to compute `MAX_ITEMS = 3`. The field `MAX_ITEMS` has the explicit type `int`.
- When `new VarScopeDemo("  VAR  ")` creates an instance, the instance initializer sets `prefix = "Course"`. Then the constructor normalizes the argument to `"var"` and assigns the `tags` field to `["var", "java"]`.
- Inside `describe()`, `joined` and `description` are inferred as `String`, and the message is returned.
- Inside `main()`, `example` is inferred as `VarScopeDemo`, and `count` as `int`. The line `count++` is valid because `var` does not make a variable `final` by default.

Note: this example intentionally uses all three locations for illustration. In real applications, `static` or instance initializer blocks should only exist when there is a clear design reason; `var` itself **does not create a need for initializer blocks**.

## 6. Syntax Boundaries: What Is Valid vs. Rejected by the Compiler?

| Declaration Location | Use `var`? | Reason |
| --- | --- | --- |
| Variable in instance/`static`/`main` method | Yes | Local variable with data available to infer its type. |
| Variable in constructor | Yes | Local variable inside the constructor body. |
| Variable in `static { ... }` | Yes | Local variable of the static initializer. |
| Variable in instance `{ ... }` | Yes | Local variable of the instance initializer. |
| Counter in `for`, element in `for-each` | Yes | Both are local variables with a suitable type inference context. |
| Resource variable declared in `try-with-resources` | Yes | Type is inferred from the resource-creation expression. |
| Instance field or `static` field | No | Fields are class members and require declared types. |
| Method parameters and constructor parameters | No | Method/constructor signatures require explicit types. |
| Method return type | No | Method return types cannot be inferred with `var`. |

The following snippet **intentionally demonstrates invalid syntax and is not a compilable file**:

```java
class InvalidLocations {
    // var name = "Java";                   // WRONG: var is not for fields
    // InvalidLocations(var input) {}        // WRONG: constructor parameter
    // void setName(var input) {}            // WRONG: method parameter
    // var getName() { return "Java"; }      // WRONG: return type

    InvalidLocations(String input) {
        var name = input.trim();            // RIGHT: variable in constructor
    }

    void run() {
        var count = 1;                      // RIGHT: variable in method
    }
}
```

**Cross-version exception:** starting in Java 11, `var` is also allowed in **inferred-type lambda parameters** per JEP 323, such as `(var left, var right) -> left + right` when a suitable target functional interface exists. This does **not** make `var` valid in method or constructor parameter lists, and it is not part of the original Java 10 feature. The core focus of this lesson remains local variables inside executable blocks.

## 7. Initialization Rules and Common Syntax Errors

In a standard local variable declaration statement, `var` needs an initializer expression sufficient for the compiler to determine the type **on the spot**:

```java
var score = 10;                     // RIGHT: int
var words = new String[] {"a", "b"}; // RIGHT: String[]
var label = (String) null;          // TYPE-VALID, though rarely necessary

// All lines below are WRONG if uncommented:
// var pending;                      // No initializer to infer type from.
// var unknown = null;               // Plain null cannot determine a type.
// var values = {"a", "b"};           // Array initializer requires a target type.
// var a = 1, b = 2;                 // var cannot declare multiple variables in one statement.
// var transform = x -> x + 1;       // Lambda lacks a target functional interface.
// var ref = String::valueOf;        // Method reference also requires a target type.
```

If you need a lambda or method reference, declare an explicitly typed functional interface:

```java
java.util.function.Function<String, Integer> length = String::length;
```

If a value can be `null`, choose the type explicitly and handle null according to the API contract. `var label = (String) null` compiles, but it is not a good initialization strategy for a temporary variable; when you need an uninitialized or nullable variable, an explicit type declaration communicates intent more clearly.

**Note the distinction with `for-each`:** `for (var element : elements)` is valid syntax even without `=`, because the iterable/array on the right-hand side of `:` supplies the element type. It is not a standalone `var element;`.

## 8. Type Inference from Initializers: Pitfalls Affecting Code Design

### 8.1. A Variable's Type Does Not Change on Later Assignments

```java
var total = 1; // int
total = 2;     // RIGHT

// total = 2.5;  // WRONG: double cannot be assigned directly to int.
// total = "2";  // WRONG: String is not an int.
```

The compiler infers `int` as soon as it sees the literal `1`. If the problem actually requires `double`, write `var total = 1.0;` or `double total = 1;`. Do not expect the compiler to change the type based on subsequent assignments.

### 8.2. `var` Can Infer a Concrete Implementation Instead of an Interface

```java
var names = new java.util.ArrayList<String>(); // ArrayList<String>
java.util.List<String> otherNames = new java.util.ArrayList<>();
```

In the first statement, the declared type is `ArrayList<String>`; it is **not automatically widened to `List<String>`**. When you want to clearly express an interface contract in code, declaring `List<String>` or `Collection<String>` is sometimes better, even if it is longer.

### 8.3. Combining `var` with Diamond `<>` Can Lose the Desired Element Type

```java
var mixed = new java.util.ArrayList<>(); // ArrayList<Object>
mixed.add("java");
mixed.add(42);                            // Valid: Object

var names = new java.util.ArrayList<String>(); // ArrayList<String>
names.add("java");
// names.add(42);                         // WRONG: not a String
```

With `new ArrayList<>()` and no specific target type on the left, the compiler may infer the type argument as `Object`. If you need a `List<String>`, specify the element type in the constructor as shown, or keep an explicit type on the left-hand side:

```java
java.util.List<String> names = new java.util.ArrayList<>();
```

This is one of the cases where **writing the extra type makes the internal API safer and clearer**. Do not treat `var` as mandatory for every local variable.

### 8.4. Input Data and Clarity Matter More Than Saving Keystrokes

```java
var result = service.fetch(id); // Hard to read if you do not know what fetch returns.
UserProfile profile = service.fetch(id); // States the contract more clearly.
```

The two lines above merely illustrate code presentation within an application **assuming `service`, `id`, and `UserProfile` are already defined**; they are not a standalone Java program. You can use `var` when the initializer makes the type self-evident, such as `var user = new UserProfile(...);`; when knowing the type requires digging into another API, an explicit declaration generally helps maintainers more.

## 9. Scope, Lifetime, and Initialization Flow

Despite using the same `var` keyword, a variable's lifetime still follows **its declaration location**:

- **In a method:** the variable is in scope within its enclosing block and exists only while the method is executing. After returning, the caller cannot access that variable.
- **In a constructor:** the variable is used during object creation; values that must persist have to be assigned to fields or stored in a retained object.
- **In a `static` initializer:** the variable is scoped only to the `static { }` block. The block executes when the class initializes; only static fields assigned inside the block can be used elsewhere.
- **In an instance initializer:** the variable is scoped only to the `{ }` block. The block runs for each instance before the constructor body; instance fields updated in the block form the object's state.
- **In nested `if`/`for`/`try`:** local variables follow their respective block, loop, and try-resource scopes and cannot be accessed outside those scopes.

Do not try to turn `var` into a field just to share a local variable across methods. If state needs to be retained, design a field with an explicit type; if only a short-lived computed value is needed, use a local variable in the appropriate location.

## 10. Choosing `var` or an Explicit Type?

A practical rule of thumb:

1. Use `var` when **the initializer clearly indicates the type**: `var list = new ArrayList<String>();`, `var count = 0;`, `var normalized = text.trim();`.
2. Keep **explicit declared types on APIs and fields** because Java requires them and because they define the contract between parts of a program.
3. Inside methods or constructors, keep explicit types when the type carries domain significance, when a call's return type is unclear, or when you want to widen from an implementation to an interface.
4. For `static`/instance initializers, prefer short, easy-to-verify initialization code; use initializer blocks only when there is a real benefit, never creating a block just to write `var`.
5. To improve readability, choose descriptive variable names like `normalizedName`, `totalCount`, and `customerIds`. Since `var` omits the type name, variable names and initializer expressions become even more important.

In modern production code, `var` is neither obsolete nor deprecated. It remains a widely used tool for **local variable type inference**; its value lies in keeping code concise while preserving type clarity and compile-time checking.

## 11. Self-Check Questions

**Question 1.** In `public Order(String code) { var normalized = code.trim(); }`, is `var` valid? Does `normalized` exist as a field after the constructor completes?

**Answer:** Valid, because it is a local variable inside the constructor body; the compiler infers `String`. It is not a field. To retain the value, you must assign it to a field or store it inside another object.

**Question 2.** Does `static { var threshold = 10; }` run every time a new object is created, or when the class is initialized?

**Answer:** When the class is initialized according to JVM rules, not on every instance creation. The variable `threshold` is scoped only to the static block.

**Question 3.** Is `{ var fallback = "N/A"; }` directly inside a class valid? Can `fallback` be accessed from another method?

**Answer:** Valid: it is a local variable of an **instance initializer**. `fallback` cannot be accessed from another method; only a field assigned inside the block retains state.

**Question 4.** Why does `var labels = new ArrayList<>();` risk inferring `ArrayList<Object>`?

**Answer:** There is no explicit element type information on the constructor or a target type on the left-hand side. Use `new ArrayList<String>()` or declare `List<String> labels = new ArrayList<>();` to ensure the list only accepts `String`.

**Question 5.** Is `var answer = 1; answer = "one";` valid?

**Answer:** No. `answer` is inferred as `int` from `1`, and assigning a `String` will be rejected by the compiler.

## Official, Still-Valid References

- [Dev.java — Using the Var Type Identifier](https://dev.java/learn/language-basics/using-var/): scope of use, type inference, and limitations of `var`.
- [OpenJDK — JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286): specification of the feature introduced in Java 10.
- [OpenJDK — Local Variable Type Inference: Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): principles for preserving code readability when using `var`.
- [Oracle — Java Language Changes](https://docs.oracle.com/en/java/javase/11/language/java-language-changes-release.html): distinguishing Java 10 local inference from Java 11 lambda parameter syntax.
