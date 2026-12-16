# Resolving Overloads, Generics, and Polymorphic Calls

## 1. Why Must a Static Analyzer Know Which Method Is Called?

In Java, a single method name can appear in many different declarations. **Overloading** allows multiple methods with the same name but different parameter lists; **generics** add type parameters and bounds; **polymorphism** allows a subclass object to execute a different implementation than its superclass. Therefore, when reading `service.process(value)`, a static analysis tool cannot simply search for the text `process` and treat every method with that name as identical.

This lesson belongs to the **Types and Semantics** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. To detect `null` accesses, taint flows, API misuse, or security issues, a Java analyzer must determine or approximate the **set of call targets**. This connects type resolution to the **call graph**, control flow, data flow, and abstract interpretation, while explaining why some warnings are **false positives**.

Opening example:

```java
class Parent {
    String process(Object input) { return "Parent:Object"; }
    String process(String input) { return "Parent:String"; }
}

class Child extends Parent {
    @Override
    String process(Object input) { return "Child:Object"; }
}

Parent service = new Child();
Object data = "hello";

System.out.println(service.process(data));     // Child:Object
System.out.println(service.process("hello"));  // Parent:String
```

Why do both calls take a string-holding argument yet produce different results? The answer consists of **two separate decisions**:

1. **At compile time:** Java selects an *overload declaration* based on types known at the call site. `data` has declared type `Object`, whereas literal `"hello"` has type `String`.
2. **At runtime:** if the selected method can be overridden, the JVM selects the *override implementation* matching the actual class of the receiver object (`Child`). `Child` overrides only `process(Object)`; `process(String)` is still inherited from `Parent`.

After this lesson, you should clearly distinguish **static overload selection**, **generic type inference**, and **dynamic dispatch**; and know how they appear in source code, bytecode, and static analysis models.

## 2. Three Easily Confused Mechanisms

| Mechanism | Main question | When determined | Example |
| --- | --- | --- | --- |
| **Overloading** | Among declarations with the same name, which signature matches the arguments? | Primarily at compile time, by static types and applicability rules | `print(int)` vs. `print(String)` |
| **Generics** | What type does type parameter `T` represent, and how is it constrained? | Checked/inferred primarily at compile time; many type arguments are erased in bytecode | `<T> T identity(T x)` |
| **Overriding / dynamic dispatch** | Once the called method is known, which implementation runs for the actual object? | At execution time for virtual calls; static analysis must approximate possible classes | `Animal.speak()` → `Dog.speak()` |

A few terms to distinguish:

- **Method signature** in Java is tied to name, type parameters (if any), and formal parameter types; differing only in **return type** does not form a valid overload.
- **Static/compile-time type:** the type the compiler knows for an expression at the call site.
- **Runtime class:** the actual class of the receiver object; it may be a subclass of the declared type.
- **Override:** a subclass provides an implementation matching a superclass or interface method per Java rules.
- **Static method hiding:** a `static` method with the same name/signature in a subclass hides the superclass method and does **not** participate in dynamic dispatch like instance methods.

The difference between overloading and overriding is central: **overloading chooses among methods with different parameter lists**, while **overriding replaces the implementation of a corresponding method when the actual object belongs to a subclass**.

## 3. Compile-Time Overload Resolution

### 3.1. The Argument's Declared Type Governs Selection

```java
class Reporter {
    static String report(Object value) { return "Object"; }
    static String report(String value) { return "String"; }
}

Object a = "abc";
String b = "abc";

System.out.println(Reporter.report(a)); // Object
System.out.println(Reporter.report(b)); // String
System.out.println(Reporter.report((Object) b)); // Object
```

Even though `a` actually references a `String`, the expression `a` **has static type `Object`**. Java does not wait until runtime to re-select `report(String)`. An explicit cast `(Object) b` also changes which overload is chosen without changing the underlying object.

**Keywords:** the set of *candidate methods* consists of accessible declarations with the appropriate name, while an *applicable* method fits the argument count/types under Java rules. The compiler selects the *most specific* applicable method in the appropriate phase; if no unique winner exists, the call may be rejected as *ambiguous*.

### 3.2. Three Phases of Applicability Checking

For a normal method call, Java checks roughly in the following order (as specified in the Java Language Specification on method invocation):

1. **Strict invocation, fixed arity:** considers methods callable **without boxing/unboxing**; allows compatible conversions such as primitive widening (`int` → `long`) or reference widening (`String` → `Object`).
2. **Loose invocation, fixed arity:** if phase 1 finds no applicable method, additionally considers conversions such as **boxing** (`int` → `Integer`) or **unboxing** (`Integer` → `int`) combined with allowed widening conversions.
3. **Variable arity (varargs):** if neither previous phase finds a match, considers calls grouping trailing arguments into a varargs parameter `T...`.

Once the **first phase containing applicable methods** is found, the compiler selects the most specific method within that phase. This is the basic mental model; generics, lambdas, method references, and context-dependent expressions involve additional inference rules.

```java
class Conversions {
    static String choose(long x) { return "long"; }
    static String choose(Integer x) { return "Integer"; }

    static String accept(Integer x) { return "Integer"; }
    static String accept(int... values) { return "varargs"; }
}

System.out.println(Conversions.choose(5)); // long: widens int → long
System.out.println(Conversions.accept(5)); // Integer: boxing beats varargs
```

In `choose(5)`, `choose(long)` applies immediately in the *strict* phase; `choose(Integer)` requires boxing and does not compete with a selection from an earlier phase. In `accept(5)`, `accept(Integer)` applies in the *loose* phase; `accept(int...)` is only considered via varargs packing in the last phase. Note that if a call passes an existing `int[]` argument directly, an `int...` method can also be checked as a fixed-arity array parameter, so do not misunderstand that **every** call to a varargs declaration is only checked in phase 3.

### 3.3. `null`, Specificity, and Ambiguous Calls

```java
class Printer {
    static void print(Object x) { System.out.println("Object"); }
    static void print(String x) { System.out.println("String"); }
}

Printer.print(null); // String: String is more specific than Object
```

`null` can convert to reference types, but **cannot** be passed directly to primitive parameters such as `int`. When two reference-parameter overloads are unrelated in specificity, the call can become ambiguous:

```java
class Ambiguous {
    static void put(String x) {}
    static void put(Integer x) {}
}

// Ambiguous.put(null);          // Compilation error: ambiguous
Ambiguous.put((String) null);   // Selects put(String)
Ambiguous.put((Integer) null);  // Selects put(Integer)
```

Casting in the example above clarifies **which overload to call**; it does not turn `null` into a valid object. If the method body accesses members without checking, `NullPointerException` can still occur.

### 3.4. Return Type Is Not an Overload Selector

```java
// Invalid: two methods differing only in return type.
// int lookup(String key) { return 1; }
// String lookup(String key) { return "x"; }
```

A generic declaration can use its **target type** to infer type arguments, but that does not mean you can declare two overloads differing only in return type. Distinguishing *contextual type inference* from *method signature overloading rules* is critical when reading compilation errors.

## 4. Generics: Type Parameters and Call-Site Inference

### 4.1. What Is a Generic Method?

```java
class GenericMethods {
    static <T> T identity(T value) {
        return value;
    }

    static <T extends Number> double twice(T value) {
        return value.doubleValue() * 2;
    }
}

String text = GenericMethods.identity("Java"); // T inferred as String
Integer number = GenericMethods.identity(42);   // int boxed to Integer
double result = GenericMethods.twice(3);         // T satisfies Number bound
```

`<T>` placed **before the return type** marks a generic method. Type `T` links multiple positions in the signature: parameter types and return type. With `<T extends Number>`, the compiler only permits types satisfying the `Number` bound (or a valid subtype), while allowing use of `Number` members such as `doubleValue()`.

Generic types can be determined from **arguments**, **target type**, or a combination of constraints. For example:

```java
import java.util.Collections;
import java.util.List;

List<String> names = Collections.emptyList();
List<Integer> ids = Collections.emptyList();
```

The same `emptyList()` method is used with different target types. This is **type argument inference**; there are not two separate `emptyList()` overloads for `String` and `Integer`.

For lambdas and method references, parameter types and return types can depend on the **target functional interface**. Modern Java overload resolution therefore must account for *target typing* rather than just AST node names and argument counts.

### 4.2. Generics Combined with Overloading

```java
class Selection {
    static <T> String pick(T value) { return "generic"; }
    static String pick(String value) { return "String"; }
}

System.out.println(Selection.pick("abc"));          // String
System.out.println(Selection.pick((Object) "abc")); // generic
```

At runtime, `<T> pick(T)` does not become a separate code specialization for each `T`. When resolving the first call, `pick(String)` is more specific than `pick(T)` whose bound is `Object`; the second call supplies an argument of static type `Object`, so only the generic method matches there.

**Do not think of generics as "a new overload per type argument."** Generics enrich compile-time type checking, but method generation and selection still obey specific Java rules.

### 4.3. Type Erasure: Type Arguments Rarely Remain as Runtime Types

Java implements generics primarily via **type erasure**. Compilation replaces type parameters with their *erasure* (usually `Object` or the appropriate upper bound), inserts casts where needed, and sometimes generates **bridge methods** to preserve overriding compatibility.

```java
class Store<T> {
    T keep(T value) { return value; }
}

Store<String> strings = new Store<>();
String saved = strings.keep("ok");
```

In bytecode, `Store.keep`'s descriptor essentially uses `Object` for both parameter and return type—equivalent to `keep(Object): Object` from the JVM's perspective. The compiler may insert `checkcast String` where the result is received. The classfile may also retain a `Signature` attribute recording generic info for tools and reflection, but **the descriptor used for invocation** still follows erasure rules.

Notable consequences:

```java
// Cannot overload like this in the same class:
// void send(List<String> values) {}
// void send(List<Integer> values) {}
// Both declarations have the same erasure: send(List).

List<String> strings = List.of("a");
boolean isList = strings instanceof List<?>; // Valid
// boolean check = strings instanceof List<String>; // Invalid
```

`List<String>` and `List<Integer>` are distinct types during source checking, yet **are not two separate runtime classes**. A static analysis warning needs to distinguish type-safety errors prevented by the compiler from residual risks caused by raw types, unchecked casts, or heap pollution.

### 4.4. Wildcards, Bounds, and Common Pitfalls

```java
import java.util.List;

static double total(List<? extends Number> numbers) {
    double sum = 0;
    for (Number number : numbers) {
        sum += number.doubleValue();
    }
    return sum;
}
```

`List<? extends Number>` allows **reading** elements as `Number`, but forbids arbitrarily adding an `Integer` because the actual list could be a `List<Double>`. Conversely, with `List<? super Integer>`, you can add an `Integer`, while reading elements is generally only safe as `Object`. This is often summarized as **PECS: Producer Extends, Consumer Super**.

To a static analyzer, type parameters are **semantic constraints**, not just text inside `<` and `>`. A missing classpath or inability to resolve bounds can make method modeling inaccurate, yielding false warnings or missed calls.

## 5. Overriding and Dynamic Dispatch: A Step After Overloading

### 5.1. Instance Methods Are Selected by the Receiver Object

```java
interface Notifier {
    void send(String message);
}

class EmailNotifier implements Notifier {
    @Override
    public void send(String message) {
        System.out.println("Email: " + message);
    }
}

class SmsNotifier implements Notifier {
    @Override
    public void send(String message) {
        System.out.println("SMS: " + message);
    }
}

static void notifyUser(Notifier notifier) {
    notifier.send("Hello");
}
```

In `notifyUser`, `notifier` has static type `Notifier`; however, the actual object may be an `EmailNotifier` or an `SmsNotifier`. Calling through the interface can run the corresponding implementation at runtime. When analyzing without knowing where `notifier` came from, a tool must **consider multiple possible call targets**.

The receiver object participates in virtual call dispatch. **The runtime classes of arguments do not cause Java to re-select an overload** already decided at compile time.

### 5.2. Overloading and Overriding in the Same Expression

Revisit the opening example, explicitly breaking down the two steps:

```java
class Parent {
    String process(Object input) { return "Parent:Object"; }
    String process(String input) { return "Parent:String"; }
}

class Child extends Parent {
    @Override
    String process(Object input) { return "Child:Object"; }
}

Parent service = new Child();
Object input = "hello";

service.process(input);       // Selects overload process(Object), dispatches to Child.process(Object)
service.process("hello");    // Selects overload process(String), runs Parent.process(String)
service.process(null);       // Selects overload process(String), runs Parent.process(String)
```

`service.process(null)` does not automatically cause a compilation error here: `String` is more specific than `Object`. But if a class has both `process(String)` and `process(Integer)`, `process(null)` can become ambiguous. Check overloading **before** reasoning about polymorphism's effects.

```mermaid
flowchart TD
    A["Call: service.process(input)"] --> B["Find overload declaration from static types"]
    B --> C["Select process(Object)"]
    C --> D["Determine receiver object class at runtime"]
    D --> E{"Child object?"}
    E -- "Yes" --> F["Child.process(Object)"]
    E -- "No" --> G["Parent.process(Object) or appropriate override"]
```

This diagram illustrates conceptual ordering only; it does not mean the JVM re-runs overload resolution at runtime. The selected method info is already encoded in bytecode at the call site; runtime simply performs the corresponding dispatch.

### 5.3. Cases That Do Not Use Normal Virtual Dispatch

| Call kind | Notable condition | Analysis implication |
| --- | --- | --- |
| `static` | Belongs to the class; can be *hidden*, not polymorphically overridden | Chosen by source declaration/type; does not follow receiver's runtime class. |
| `private` | Not overridden by subclasses per overriding rules | Target is usually determined directly from its declaration. |
| `final` instance method | Cannot be overridden in subclasses | Implementation target is more fixed, though `null` receiver must still be considered. |
| `super.method()` call | Specifies superclass method lookup per Java semantics | Bytecode usually uses special invocation rather than normal virtual dispatch. |
| Interface method | Can be implemented in many classes, including `default method`s | Must consider concrete classes and inheritance/default-method precedence rules. |

Example of **static hiding**:

```java
class Base {
    static String name() { return "Base"; }
}
class Derived extends Base {
    static String name() { return "Derived"; }
}

Base ref = new Derived();
System.out.println(ref.name()); // Base; prefer Base.name() for clarity
```

Calling `ref.name()` on a `static` method is legal but misleading; `Base.name()` states the intent clearly. Analyzers often recommend avoiding static method access through an instance reference.

## 6. Generics and Polymorphism Meet at Bridge Methods

Consider two classes:

```java
class Box<T> {
    public T get() { return null; }
}

class StringBox extends Box<String> {
    @Override
    public String get() { return "ready"; }
}

Box<String> box = new StringBox();
String value = box.get(); // "ready"
```

In source, `StringBox.get()` validly overrides `Box<String>.get()` and returns the more specific type `String`. After erasure, however, `Box.get()` has descriptor `()Ljava/lang/Object;`, while `StringBox.get()` returns `String` with descriptor `()Ljava/lang/String;`.

To preserve dispatch behavior for erased methods, `javac` typically generates an extra **bridge method** in `StringBox` matching the `Object` descriptor and forwarding to `StringBox.get()`:

```text
// JVM-level pseudocode, not valid Java source:
bridge get(): Object {
    return invoke StringBox.get(): String on this;
}
```

The key point is that **the forwarding call distinguishes the `String`-returning descriptor** in bytecode. This is **pseudocode describing the role**, not two Java source methods allowed side by side differing only in return type. If you save both classes into `Box.java` and `StringBox.java`, you can inspect the classfile with:

```bash
javac Box.java StringBox.java
javap -c -p -v StringBox
```

In the output, look for flags like `ACC_BRIDGE` and `ACC_SYNTHETIC`. If an analyzer only looks at method names in bytecode, it might accidentally double-count or mistake the bridge for a developer-written method. Tools should link bridges back to the original implementation to build meaningful call graphs and reports.

**Note:** compilers may generate bridges differently depending on generics, *covariant return* types, and class hierarchies. Not every generic method needs a bridge.

## 7. Source Resolution and JVM Bytecode Calls

During compilation, decisions about overloads, type parameters, and calls are encoded into JVM instructions. Common opcodes include:

| JVM Opcode | Common call form | Things to remember |
| --- | --- | --- |
| `invokestatic` | `static` methods | Does not perform virtual dispatch on a receiver's runtime class. |
| `invokevirtual` | Instance methods on classes | Method can be dispatched to an override based on runtime class. |
| `invokeinterface` | Interface calls | Actual implementation is usually chosen by runtime class. |
| `invokespecial` | Constructors, `super`, and certain special calls | Invocation semantics differ from standard virtual dispatch. |
| `invokedynamic` | Dynamic linkage site, commonly used for lambdas/method references and modern features | Cannot be equated to a standard instance call; requires considering bootstrap/linkage. |

An example:

```java
class Example {
    static void log(Object value) {}
    static void log(String value) {}

    static void run() {
        Object value = "hi";
        log(value);
        log("hi");
    }
}
```

Java compilation typically emits two `invokestatic` sites pointing to **two different descriptors**, corresponding to `log(Object)` and `log(String)`. The runtime class of `value` does not change the descriptor at the first call site.

In the JVM, call identification relies on **method name and descriptor**, plus the referenced class/interface, not merely the name. Descriptors include parameter types and return type at bytecode level; this differs from Java source overload signature rules (where differing return types are insufficient to overload).

When only `.class` files are available, tools like **SpotBugs** can read call instructions and class structures to analyze. A source analyzer starting from an AST needs a **symbol solver** and classpath to bind each invocation to a method declaration. Both tool categories face different limitations from source locations/annotations, generic info, synthetic bridges, and missing dependencies.

## 8. Polymorphic Resolution and Call Graphs in Static Analysis

Suppose:

```java
interface Validator {
    boolean valid(String input);
}

class NonEmptyValidator implements Validator {
    public boolean valid(String input) { return input != null && !input.isEmpty(); }
}

class AlwaysTrueValidator implements Validator {
    public boolean valid(String input) { return true; }
}

static boolean check(Validator validator, String input) {
    return validator.valid(input);
}
```

When analyzing `check`'s body in isolation, a tool knows the declaration `Validator.valid(String)` but does not yet know exactly what kind of object `validator` holds. If it analyzes only `NonEmptyValidator.valid` and ignores `AlwaysTrueValidator.valid`, return-value conclusions may be wrong. If it treats **every** class implementing `Validator` as a callable target, warnings may be noisy when the real program only ever instantiates one validator.

Several techniques build or narrow the set of call targets:

| Method | Idea | Common limitation |
| --- | --- | --- |
| **Class Hierarchy Analysis (CHA)** | Uses inheritance/implementation relations to list implementations that might be called. | May include classes never instantiated or unreachable at the call site. |
| **Rapid Type Analysis (RTA)** | Additionally restricts to classes discovered to be instantiated in the analyzed program. | Depends on visible program scope; struggles with reflection, plugins, or dynamic dependencies. |
| **Points-to / alias analysis** | Estimates which objects or allocation sites the receiver might hold. | Precision depends on context, heap, and dataflow abstractions; higher cost. |
| **Context-sensitive analysis** | Distinguishes different calling contexts of the same method. | Reduces conflation across calls at increased analysis resource cost. |

A **call graph** can have multiple outgoing edges from a polymorphic call site:

```mermaid
flowchart TD
    A["check(Validator, String)"] --> B["validator.valid(input)"]
    B -. "possible target" .-> C["NonEmptyValidator.valid"]
    B -. "possible target" .-> D["AlwaysTrueValidator.valid"]
```

These edges represent **possibilities** under the tool's model; both implementations do not run in a single call. If an analysis prioritizes soundness against missed bugs, it may keep targets it cannot rule out, causing false positives. If the model misses reflection or dynamically loaded code, it may miss real targets, causing false negatives.

### Hard Cases: Reflection, Proxies, Lambdas, and Dependencies

```java
Class<?> type = Class.forName(className);
Object service = type.getDeclaredConstructor().newInstance();
```

A class name coming from a string may only be known at runtime. Likewise, dynamic proxies, dependency injection, plugins, lambdas, and method references can create call edges invisible to a simple scan of `new`/`invokevirtual`. Analyzers may use library summaries, framework configurations, `invokedynamic` models, or conservative assumptions; however, they must **state their limitations** rather than claiming to have proven all call targets.

## 9. Impact on Bug Detection and Security Risks

Consider a query interface and two implementations:

```java
import java.sql.*;

interface UserSearch {
    void find(String name) throws SQLException;
}

class UnsafeSearch implements UserSearch {
    private final Statement statement;

    UnsafeSearch(Statement statement) { this.statement = statement; }

    @Override
    public void find(String name) throws SQLException {
        statement.executeQuery("SELECT id FROM users WHERE name = '" + name + "'");
    }
}

class ParameterizedSearch implements UserSearch {
    private final Connection connection;

    ParameterizedSearch(Connection connection) { this.connection = connection; }

    @Override
    public void find(String name) throws SQLException {
        try (PreparedStatement query = connection.prepareStatement(
                "SELECT id FROM users WHERE name = ?")) {
            query.setString(1, name);
            try (ResultSet rows = query.executeQuery()) {
                while (rows.next()) {
                    // Process results.
                }
            }
        }
    }
}

static void search(UserSearch repository, String userInput) throws SQLException {
    repository.find(userInput);
}
```

When `userInput` is untrusted, `UnsafeSearch.find` concatenates data directly into SQL and risks **SQL injection**. `ParameterizedSearch.find` uses `PreparedStatement` parameterization for the input value. If an analysis of `search(...)` fails to resolve the polymorphic call, the tool struggles to know which **sink** the data reaches and whether a risk exists.

An interprocedural taint analysis pipeline can:

1. Mark `userInput` as an **untrusted source** per the application's input contract.
2. Track data through the parameter of `repository.find(userInput)`.
3. Build possible call targets of `UserSearch.find(String)` based on the actual class set.
4. In `UnsafeSearch.find`, recognize string concatenation followed by `Statement.executeQuery(...)` as a sensitive **sink**.
5. In `ParameterizedSearch.find`, recognize that the value is passed via `setString(...)` into a placeholder statement; SQL injection models normally handle this differently from dynamic SQL concatenation.
6. Emit a warning with the possible path, **without** claiming both implementations execute.

Accurate warning triage requires checking **input source, call targets, sanitizer/parameterization status, and path conditions**. Wrong overload resolution can send a tool to a different overload that handles data differently; a call graph missing an override can miss a sink; an overly broad call graph can report infeasible paths.

### Things Tools Cannot Always Infer

- An overridden method can **mutate object state**, invalidating assumptions about fields or non-`null` status after the call.
- Generic info in source helps catch type errors but does not replace nullness checks or string-content safety.
- When dependencies are missing from the classpath, the simple name `executeQuery` is insufficient to prove it is `java.sql.Statement.executeQuery`.
- Analysis results depend on enabled rules and library models; compiling cleanly does not guarantee safety, and a warning does not guarantee a real bug.

## 10. Workflow for Reading Method-Invocation Warnings

Suppose the IDE or CI flags a call `handler.execute(data)`. When investigating, ask in this order:

| Step | What to verify | Evidence to look for |
| --- | --- | --- |
| 1. Receiver | What is `handler`'s static type, and can it be `null`? | Variable declaration, assignments, null checks, nullability annotations. |
| 2. Arguments | What static type does `data` have right at the call site? | Expression types, casts, boxing/unboxing, generic inference. |
| 3. Overload | Which method is chosen at compile time? | Resolved signature, parameter counts and types, varargs, *most specific* result. |
| 4. Generics | How do type `T`, bounds, wildcards, and erasure affect it? | Type substitutions, unchecked/raw conversions, bridge methods. |
| 5. Dispatch | Which overrides can run? | Possible runtime classes, dependency injection, call graph, points-to. |
| 6. Data flow | Where can data or state propagate? | Def-use, path conditions, source/sink, side-effect summaries. |
| 7. Conclusion | Does the warning have a feasible execution path? | Minimal input example, build/IDE/CI config, and analyzer limitations. |

When verifying, prioritize **evidence of resolved types and declarations** over guessing from matching text. For warnings that differ between local machines and CI, check the JDK, `source`/`release` level, dependencies/classpath, annotation processors, and analyzer config: incomplete type data can cause different tools to infer different call target sets.

If a warning is a false positive, document **why the path is excluded** (for example, the receiver is always one concrete implementation guaranteed by initialization config) before considering rule tweaks, annotations/models, or narrowly scoped suppression. A comment like "didn't see an error when testing manually" is not enough to rule out all possibilities.

## 11. Reasoning Exercises Without Running the Program

Identify the **selected overload**, **executed implementation**, and **what additional analysis might be needed**.

### Exercise 1 — Static Types and Overloading

```java
class Show {
    static String f(Object x) { return "Object"; }
    static String f(String x) { return "String"; }
}

Object x = "hi";
System.out.println(Show.f(x));
System.out.println(Show.f((String) x));
```

What do the two lines print? If the cast is `(String) x` yet `x` holds a non-`String` object, what happens before the method is called?

### Exercise 2 — Widening, Boxing, and Varargs

```java
class Pick {
    static String f(long x) { return "long"; }
    static String f(Integer x) { return "Integer"; }
    static String g(Integer x) { return "Integer"; }
    static String g(int... x) { return "varargs"; }
}

System.out.println(Pick.f(3));
System.out.println(Pick.g(3));
```

Explain using the three-phase overload resolution order.

### Exercise 3 — Overload or Override?

```java
class Base {
    String run(Object x) { return "Base:Object"; }
    String run(String x) { return "Base:String"; }
}
class Sub extends Base {
    @Override String run(Object x) { return "Sub:Object"; }
}

Base b = new Sub();
Object o = "text";
System.out.println(b.run(o));
System.out.println(b.run("text"));
```

What do the two lines print? Would changing `Base b` to `Sub b` alter the output in this example?

### Exercise 4 — Erasure and Invalid Overloads

```java
// void add(List<String> names) {}
// void add(List<Integer> ids) {}
```

Why cannot these two declarations coexist with the same name in one class? Why can `List<String>` and `List<Integer>` still be declared as two differently typed variables?

### Exercise 5 — `null` and Ambiguity

```java
class Accept {
    static void take(String s) {}
    static void take(Integer i) {}
}

// Accept.take(null);
```

Is the commented-out call valid? Does changing it to `Accept.take((String) null)` fix the compile-time error? Does it guarantee no runtime error?

### Exercise 6 — Path Safety and Polymorphism

```java
interface Reader { String read(); }

static int length(Reader reader) {
    String text = reader.read();
    if (text == null) return 0;
    return text.length();
}
```

Analyzing `length` requires checking implementations of `Reader.read()` for side effects or issues inside their bodies. At `text.length()` specifically, what can be concluded from the `if` condition? What other `NullPointerException` risk remains in `length`?

<details>
<summary>Answers and explanations</summary>

1. The results are `Object` and `String`, respectively. In the first call, `x` has static type `Object`. In the second call, the cast succeeds if the actual object is `String` (or `null`); if incompatible, `ClassCastException` is thrown before calling `f(String)`.
2. `f(3)` returns `long` because primitive widening `int` → `long` is checked in the strict phase, before boxing. `g(3)` returns `Integer` because boxing applies in the loose phase; varargs packing is in the final phase.
3. The outputs are `Sub:Object`, then `Base:String`. Changing the receiver variable type to `Sub` does not change the output here because `Sub` still has the same two available overloads and overrides only the `Object` version.
4. Both declarations have the same erasure `add(List)`, causing a *name clash*. However, generics still distinguish `List<String>` and `List<Integer>` during source type checking, preventing insertion of wrong-typed elements.
5. `take(null)` is ambiguous between two reference-parameter overloads where neither is more specific. Casting `(String) null` selects `take(String)` and makes the call valid for overload resolution; inside the method, `null` still needs handling if dereferenced.
6. On the path to `text.length()`, `text != null` due to the `return 0` branch, so that read is guarded. However, `reader` can be `null` before `reader.read()`, and executing `read()` can throw exceptions or have side effects. Analyzing the bodies of `read()` overrides requires building possible call targets.

</details>

## 12. Core Takeaways

When Java encounters `receiver.method(arg)`, split it into three questions: **(1) which overload does compile time choose from argument types? (2) how are generic parameters inferred/erased? (3) which override on the receiver object does runtime dispatch to?** For `static`, `private`, `super`, and `final`, invocation mechanics or overriding capability have specific constraints. When inspecting bytecode, pay attention to names plus **descriptors**, call opcodes, and compiler-generated bridge methods.

In static analysis, **the target declaration by source type** does not always mean **only one implementation can execute**. Call-graph quality and library models determine the reliability of nullability, dataflow, and taint-flow reasoning. From these principles, learners can read Java tool warnings more accurately, explain false positives, and configure analyses appropriately in IDEs, builds, and CI.
