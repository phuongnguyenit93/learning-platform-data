# Restriction on Using `var` for Fields in Java

*Java 10 Context — "Where `var` Can Be Used". This content focuses on rules that remain applicable in modern Java versions (Java 17+ and newer).*

## 1. Key Conclusion

**You cannot use `var` as the type of a field in Java**, whether it is an instance field, a `static` field, `private`, `public`, or `final`. This rule has existed since local-variable type inference was introduced in Java 10 (JEP 286) and remains in effect.

`var` is a **type name with special meaning in certain declaration contexts**, enabling the compiler to infer the **static** type of a local variable from its initializer expression. It does not represent a data type that "changes on its own" at runtime, is not a type stored by the JVM in a field, and is not a shorthand you can place wherever a type name normally goes.

Distinguishing example:

~~~java
class Example {
    private String name = "Java"; // Valid: instance field of type String
    private static final int LEVEL = 10; // Valid: static field of type int

    void print() {
        var message = name + " " + LEVEL; // Valid: local variable of the method
        System.out.println(message);
    }
}
~~~

In the example above, `message` is inferred as `String` at compile time. Both `name` and `LEVEL` fields must have explicit types.

## 2. How Does a Field Differ from a Local Variable?

A **field** is a variable declared directly inside the body of a class or interface; instance fields belong to individual instances, while `static` fields belong to the class. Field declarations are part of the structural type description of the class. A field's type is recorded in the class file and participates in the linkage contract when other code accesses the field.

A **local variable** is declared inside a block of statements, such as a method body, constructor, or `static`/instance initializer block. Local variables have scope limited to that code block and can let the compiler determine their type via `var` where syntax permits.

| Location | Example | Can `var` Be Used as the Declared Type? |
| --- | --- | --- |
| Instance field, even `private` | `private var title = "A";` | **No** |
| `static` field | `static var counter = 0;` | **No** |
| `final` field | `private final var id = 1;` | **No** |
| Field in an interface, interface constant | `var LIMIT = 3;` | **No** |
| `record` component declaration | `record Person(var name) {}` | **No** |
| Local variable in a method | `var count = 3;` | **Yes** |
| Local variable in a constructor | `var normalized = input.trim();` | **Yes** |
| Local variable in a `static { ... }` or `{ ... }` block | `var limit = 3;` | **Yes** |
| Loop control variable | `for (var i = 0; i < 3; i++)` | **Yes** |
| Element variable of enhanced `for` | `for (var item : items)` | **Yes** |

Note on the word "parameter": `var` **cannot** be used to declare method or constructor parameters. Starting in Java 11, the `var` syntax is supported specifically for inferred-type lambda parameters, such as `(var s) -> s.trim()`. This exception does **not** extend `var` to fields or regular method parameters.

## 3. Why Doesn't Java Infer Field Types?

JEP 286 designed type inference to make local source code shorter while preserving the static type system. Removing explicit types from fields would affect the **class's contract**, not just a single implementation line:

1. **Class file descriptor:** a field has a specific name and type recorded in the class file. Bytecode accessing the field links based on those type descriptors.
2. **Contract stability:** if a field's type were inferred from its initializer, changing a detail on the right-hand side could accidentally change the field's type, breaking calling code or binary compatibility.
3. **Readability and maintainability:** when reading a class definition, the state's types are explicitly stated without needing to trace initializer expressions. This is especially helpful for `public`/`protected` fields or long-lived data structures.
4. **Uniform rule:** even `private` fields must state explicit types; Java does not maintain two separate rule sets for public and private fields.

API design example:

~~~java
class Store {
    // Publicly declared contract of the state is List<String>;
    // the implementer can swap ArrayList for another suitable class.
    private final java.util.List<String> items = new java.util.ArrayList<>();
}
~~~

Changing `new ArrayList<>()` to another suitable implementation still preserves the declared `List<String>` type. If field types were inferred from initializers, that stability would no longer be explicit at the declaration site. Thus, for fields, proactively choose the type that expresses the intended contract.

## 4. Complete Example: Explicitly Typed Fields, Local Variables Using `var`

The following program is valid Java from Java 10 onward and runs on Java 17+. It includes instance fields, a `static final` field, and local variables inside a `static` initializer, constructor, method, and `main`.

~~~java
// File: VarFieldDemo.java
import java.util.ArrayList;
import java.util.List;

public class VarFieldDemo {
    private static final int MAX_NOTES;
    private final List<String> notes = new ArrayList<>();
    private final String owner;

    static {
        var configuredLimit = 3;  // Local variable in static initializer: valid
        MAX_NOTES = configuredLimit; // Assign value to static field of type int
    }

    public VarFieldDemo(String owner) {
        this.owner = owner; // Assign to field already declared with type String
        var initialNotes = List.of("Java", "SE"); // Local variable: valid
        notes.addAll(initialNotes);
    }

    public void addNote(String note) {
        var cleaned = note.trim(); // Local variable of type String
        if (notes.size() < MAX_NOTES) {
            notes.add(cleaned);
        }
    }

    public String summary() {
        var count = notes.size(); // Local variable of type int
        return owner + " (" + count + "): " + notes;
    }

    public static void main(String[] args) {
        var demo = new VarFieldDemo("team"); // Local variable of type VarFieldDemo
        demo.addNote("  var  ");
        System.out.println(demo.summary());
    }
}
~~~

Compile and run from the directory containing `VarFieldDemo.java`:

~~~bash
javac VarFieldDemo.java
java VarFieldDemo
~~~

Exact output:

~~~text
team (3): [Java, SE, var]
~~~

Points to observe:

- `MAX_NOTES` is a **field** with declared type `int`; `configuredLimit` is only a **local variable** inside the `static` block, even though both sit close together.
- `notes` is a **field** of type `List<String>`. The expression `new ArrayList<>()` is validly assigned thanks to the explicit target type; there is no `var` in the field declaration.
- `owner` is a **field** of type `String`, and `owner` in the constructor signature is a **parameter** of type `String`. Neither location can have its type replaced by `var`.
- `initialNotes`, `cleaned`, `count`, and `demo` are valid **local variables** using `var`. The compiler infers each variable's type from its initializer expression.
- Even though `var demo` is declared inside the `static` method `main`, `demo` **does not become a `static` field**. Being declared inside a statement block determines that it is "local".

## 5. Invalid Declarations and How to Fix Them

Example that **intentionally does not compile**, used solely for error recognition:

~~~java
// All declaration lines below are INVALID.
class InvalidFields {
    var title = "Java";              // Wrong: instance field
    private var owner = "team";       // Wrong: private field
    static var release = 10;         // Wrong: static field
    private final var enabled = true; // Wrong: final instance field
}
~~~

The fix is to write **explicit type names**, without needing to change the field's meaning:

~~~java
class ValidFields {
    String title = "Java";
    private String owner = "team";
    static int release = 10;
    private final boolean enabled = true;
}
~~~

Running `javac` on `InvalidFields` reports a compile-time error because `var` cannot be used in field declarations. Do not rely on the exact wording of the error message; phrasing and pointer locations may vary across compiler versions.

**Mistake to avoid:** seeing a declaration with an initializer `= ...` and concluding `var` is always valid. Having an initializer is only **a requirement for certain local variable declarations**; it does not enable fields to use `var`.

## 6. Contexts That Are Easy to Confuse

### 6.1. A Field Assigned from a Local Variable Using `var`

Completely allowed:

~~~java
class Configuration {
    private final String key;

    Configuration(String raw) {
        var normalized = raw.trim().toLowerCase();
        this.key = normalized;
    }
}
~~~

`normalized` uses `var` because it is a local variable inside the constructor; `key` still declares type `String`. The statement `this.key = normalized;` is an **assignment to an existing field**, not a new field declaration.

### 6.2. `static` and Instance Initializer Blocks Do Not Turn Local Variables into Fields

~~~java
class Defaults {
    private static final int MAX;
    private final String label;

    static {
        var base = 2; // Local variable, exists inside the static block
        MAX = base + 1;
    }

    {
        var prefix = "Java"; // Local variable, exists inside the instance initializer
        label = prefix + " SE";
    }
}
~~~

`base` and `prefix` are allowed to use `var`. The fields `MAX` and `label` must have explicit types. Just because code appears inside the class body or an initializer block does not automatically make a variable into a field.

### 6.3. `final var` Is Still Valid Only for Local Variables

~~~java
void demo() {
    final var message = "Java"; // Valid: local variable inferred as String
    // message = "Other";      // Wrong if uncommented: cannot reassign final
}
~~~

`final` restricts **reassigning the variable**; it does not alter where `var` is allowed to appear. Hence `private final var message = "Java";` at the field level remains invalid. Also, `final` on a reference variable does not automatically make the object it points to immutable.

### 6.4. A Local Variable Receiving a Field's Value Remains Statically Typed

~~~java
class Service {
    private final java.util.List<String> data = new java.util.ArrayList<>();

    void inspect() {
        var alias = this.data; // Infers List<String>, matching the field's declared type
        System.out.println(alias.size());
    }
}
~~~

`alias` takes the static type `List<String>` of the expression `this.data`. It does not automatically become `ArrayList<String>` just because the runtime object was created with `new ArrayList<>()`. The choice of field type affects the type seen by calling code.

If you write `var local = new ArrayList<String>();`, the local type will be inferred as `ArrayList<String>`. That is static type inference of a local variable, **not** type inference for a field.

### 6.5. Variable Name `var` vs. `var` as a Type Are Two Different Things

`var` is a *restricted type identifier* in the relevant syntactic contexts; Java does not prohibit using the word `var` as the name of a normal variable:

~~~java
class Naming {
    private String var = "field name"; // Valid, though confusing

    void print() {
        var text = var; // First var specifies local type inference; second var is the field name
        System.out.println(text);
    }
}
~~~

Although valid, you should choose a more meaningful name than `var` to avoid confusion with type inference syntax. This rule does not open the door to using `var` as a **field type**.

## 7. How Should You Design Fields?

When you find yourself wanting to write `private var field = expression;`, identify the data type that clearly expresses the field's meaning and constraints. Then keep `var` for local variables whose type is already obvious:

~~~java
import java.util.ArrayList;
import java.util.List;

class TaskBoard {
    // Field: declares the abstract List<String> type internally for the class.
    private final List<String> tasks = new ArrayList<>();

    void add(String raw) {
        var normalized = raw.strip(); // Local: String type is very clear
        tasks.add(normalized);
    }

    List<String> snapshot() {
        return List.copyOf(tasks);
    }
}
~~~

The code above compiles on Java 17+. `tasks` is declared via the `List<String>` interface, reducing coupling to the `ArrayList` detail. `normalized` uses `var` because `String` is easily inferred from `strip()`; `snapshot()` exposes an explicit return type. `List.copyOf` returns an unmodifiable list containing the elements at the time of the call (elements inside can still mutate themselves if they are mutable types).

**When choosing a field type, consider:**

- Prefer explicit types that express the contract: `List<String>`, `Map<String, Integer>`, `Duration`, `String`, `long`, etc.
- If you need to call APIs specific to a concrete class, you may deliberately choose that concrete class type; `var` is not a tool to decide this for you.
- Use `final` when the field's reference or value should not be reassigned after initialization; do not mistake `final` for deep object immutability.
- Do not use `Object` or an overly broad type just to mimic the "flexible field" idea of `var`; Java remains statically type-checked, and doing so usually sacrifices type safety.
- For fields mutated in multithreaded environments, `var` has nothing to do with visibility or synchronization. Choose the right Java Memory Model mechanisms, `volatile`, locks, or thread-safe structures based on actual requirements.

## 8. Common Misconceptions When Learning `var`

| Misconception | Reality |
| --- | --- |
| "Since there is an initializer, a field can use `var`." | **False:** fields always require an explicit type. |
| "A `private` field isn't in the public API, so it can use `var`." | **False:** the prohibition applies to `private` fields too. |
| "A `static` initializer sits in the class, so variables inside it are fields." | **False:** `var` declarations inside `static { ... }` are still local variables. |
| "`final var` is how you declare constant fields." | **False:** `final var` is only valid in contexts where `var` is allowed, such as local variables. |
| "`var` is dynamic typing, so the type changes on later assignments." | **False:** the compiler determines one static type from the initializer. |
| "Java 11 allows `var` in lambdas, so method parameters or fields work too." | **False:** that is a rule specific to lambda parameters; field restrictions are unchanged. |
| "`var` is a universal replacement for any type name." | **False:** it is recognized only in designated syntactic positions. |
| "Every declaration using `var` must have an `= ...` initializer." | For standard local declarations, a type-inferable expression is required; enhanced `for` and lambdas have their own syntax and inference sources. |

## 9. Self-Check Exercises

**Question 1.** Which snippet declares a valid field?

~~~java
class A {
    private var id = 1;       // (a)
    private final long id = 1; // (b)
}
~~~

**Answer:** (b) is a valid field declaration; (a) is invalid. Treat these as two **separate** options—do not put both in the same class when compiling because of the duplicate field name `id`.

**Question 2.** In the following snippet, which variable is allowed to use `var`?

~~~java
class B {
    private int total;

    B(int initial) {
        var copied = initial;
        total = copied;
    }
}
~~~

**Answer:** `copied` is allowed because it is a local variable in the constructor. `total` is a field and `initial` is a constructor parameter; both require explicit type declarations.

**Question 3.** Is changing `private final List<String> values = new ArrayList<>();` to `private final var values = new ArrayList<String>();` valid?

**Answer:** No. Replacing `<>` with `<String>` does not overcome the location restriction: `values` is still a field.

**Question 4.** In `static { var x = 5; }`, is `x` a `static` field?

**Answer:** No. `x` is a local variable living inside the `static` block; a `static` field must be declared at the class member level with an explicit type.

**Question 5.** Why should you prefer `List<String>` over `ArrayList<String>` for a field?

**Answer:** When only the `List` contract is needed, the interface type expresses the appropriate level of abstraction and allows swapping the implementation class without changing the declared type. This is a deliberate design choice, not a mandatory rule in every situation.

## 10. Reference Documentation

- [dev.java — Using the Var Type Identifier](https://dev.java/learn/language-basics/using-var/): confirms using `var` only for local variables in allowed locations, **never for fields**.
- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): scope of the feature introduced in Java 10 and why it is restricted to local variables.
- [OpenJDK — Local Variable Type Inference FAQ](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md): explains that fields and method return types are part of the type contract, and distinguishes static type inference from dynamic typing.
- [Java Language Specification — Field Declarations (§8.3)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.3): syntax and semantics of fields.
- [Java Language Specification — Local Variable Declarations (§14.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): syntax and restrictions of local variables with `var`.

**Remember:** "At the class member level → declare fields with **explicit types**. Inside statement blocks → consider `var` for **local variables** when the compiler can infer the type and code stays readable."
