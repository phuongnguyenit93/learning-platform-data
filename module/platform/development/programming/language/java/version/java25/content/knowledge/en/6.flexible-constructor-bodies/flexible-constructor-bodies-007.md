# Execution Order of Field Initializers, Initializer Blocks, and Constructor Chains

## 1. Objectives and Java 25 Context

When creating a Java object, several components can participate in initialization: default field values, *instance field initializers*, *instance initializer blocks*, superclass constructors, subclass constructors, and `this(...)` delegation calls. Misunderstanding even one link in this chain can cause a program to read unready state, overwrite values, or invoke the wrong logic inside a constructor.

**Java 25 finalizes Flexible Constructor Bodies (JEP 513)**, allowing certain statements to be placed before an explicit `super(...)` or `this(...)` constructor invocation. This enables argument validation, value preparation, and—when permitted by language rules—**directly assigning fields of the object under construction before calling the parent constructor**. Yet the new feature **does not** invert Java's fundamental initialization order. <https://openjdk.org/jeps/513>

This lesson belongs to the **Flexible Constructor Bodies** chapter of `JAVA_VERSION_JAVA25` and focuses squarely on the topic: **"Execution Order of Field Initializers, Initializer Blocks, and Constructor Chains"**. Only mechanisms still applicable in modern Java are covered; legacy techniques such as `finalize()` or internal-access workarounds to control object lifecycles are not used.

### After This Lesson, You Will Be Able To

1. Describe object creation order according to the Java Language Specification (JLS), Section 12.5.
2. Accurately predict output when superclass/subclass constructors, field initializers, instance blocks, and constructor prologues/epilogues are combined.
3. Distinguish `super(...)` from `this(...)` flows, avoiding the misconception that initializer blocks run multiple times.
4. Explain why assigning a field in the prologue can be observed by a parent constructor, and why a field initializer can overwrite an early-assigned value.
5. Identify operations prohibited in an *early construction context*.
6. Design tests that guard execution order and object invariants during a JDK upgrade.

## 2. Official Status: JEP 513 Is Final in Java 25

| Milestone | Meaning |
| --- | --- |
| Java 22–24 | Preview iterations of flexible constructor bodies |
| **Java 25 / JEP 513** | **Final**, syntax and rules integrated into the official language |
| Newer JDKs | Must check the documentation for the exact JDK in use, without treating Java 25's JEP 513 as a preview feature |

Valid Java 25 example:

~~~java
class Base {
    Base(int value) {
        System.out.println("Base: " + value);
    }
}

class Child extends Base {
    Child(String text) {
        String value = text.strip();              // prologue
        if (value.isEmpty()) {
            throw new IllegalArgumentException("empty");
        }
        super(Integer.parseInt(value));           // parent constructor
        System.out.println("Child constructed"); // epilogue
    }
}
~~~

The part before `super(...)` is the **prologue**; the part after it is the **epilogue**. The `text` argument is processed using local variables without reading `this` state while the superclass is still uninitialized.

Compile the example with the JDK 25 compiler and matching release level:

~~~bash
javac --release 25 Child.java
~~~

The snippet above illustrates the class, and the command assumes the contents have been saved to `Child.java` alongside the non-public `Base` class. With JEP 513, **`--enable-preview` is not required** on Java 25. If a project still uses `--release 21`, a prologue before `super(...)` cannot be written in level-21 source code.

## 3. Distinguishing Commonly Confused "Initialization" Mechanisms

| Component | When It Runs | Typical Frequency |
| --- | --- | --- |
| Instance field default values | Right after allocating object memory, before any constructor runs | Once per object creation |
| `static` field initializer / static block | When the **class** is initialized by the JVM, per §12.4 rules | Usually once per corresponding class loader |
| Constructor prologue of `C` | Before the explicit `super(...)` or `this(...)` call in constructor `C` | Whenever that constructor executes |
| Superclass constructor | Along the superclass chain, after the calling constructor's prologue | Once along the path up to `Object` |
| Instance field initializer of `C` | After the superclass constructor returns normally, in source declaration order | Once per `C` object on the `super` path |
| Instance initializer block of `C` | Interleaved with field initializers in source appearance order | Once on `C`'s initialization path |
| Constructor epilogue of `C` | After `C`'s instance initializers (if via `super`), or after the delegated constructor (if via `this`) | When that constructor completes the prior stage |

**Note:** *class initialization* (`static`) differs from *instance initialization*. A `static` field does not become an instance initializer. A field without a source initializer (e.g., `int count;`) still receives its default value before any constructor runs.

### Default Values Before Any Instance Initialization Code

| Field Type | Default Value |
| --- | --- |
| `boolean` | `false` |
| `byte`, `short`, `int`, `long` | `0` of the respective type |
| `float`, `double` | `0.0` of the respective type |
| `char` | `'\u0000'` |
| Any reference type | `null` |

These values already exist **before the first prologue executes**. However, they are not the final values if a constructor, instance block, or field initializer subsequently reassigns them.

## 4. Instance Initialization Algorithm per JLS Java SE 25, Section 12.5

JLS Section 12.5 defines the constructor processing sequence. You can remember the logical steps below, assuming each step completes normally:

1. The JVM allocates memory for the object, and fields of **every class in the inheritance tree** receive default values. If a class has not been statically initialized yet, the JVM performs class initialization under its own rules.
2. Parameter variables of the invoked constructor are created.
3. If the constructor has an explicit `super(...)` or `this(...)` call, execute its **prologue** first.
4. Evaluate arguments and execute the explicit constructor invocation.
5. If the constructor calls `this(...)`, process the target constructor first and then **proceed straight to the delegating constructor's epilogue**; do not re-run field initializers/instance blocks of the same class.
6. If the constructor calls `super(...)` (or omits an invocation and gets an implicit `super()`), execute the superclass constructor first; once it returns, run **instance field initializers and instance blocks** of the current class in **source appearance order**.
7. Execute the **epilogue** of the current constructor.

Steps 3–7 repeat recursively across the constructor chain. Crucially, **a subclass prologue can run before the superclass constructor**, yet **subclass instance initializers only run after the superclass constructor completes**. Grasping this distinction prevents misreading outputs.

~~~mermaid
flowchart TD
    A["Allocate object and set default values"] --> P["Current constructor: prologue if present"]
    P --> Q{"Constructor invocation?"}
    Q -->|super or implicit super| S["Run superclass constructor"]
    S --> I["Field initializers + instance blocks of current class in source order"]
    I --> E["Current constructor epilogue"]
    Q -->|this| T["Run another constructor in the same class"]
    T --> E
    E --> D["Current constructor completes"]
~~~

This simplified diagram omits exception branches; if a step throws an exception, the remaining steps along that path do not execute.

Specification source: [JLS Java SE 25 — Section 12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5).

## 5. Canonical Example: Superclass, Field Initializers, and Instance Blocks

Save the full example into `ConstructorOrderDemo.java`:

~~~java
public class ConstructorOrderDemo {

    static void mark(String event) {
        System.out.println(event);
    }

    static int mark(String event, int value) {
        mark(event);
        return value;
    }

    static class Parent {
        int parentValue = mark("P1 field", 10);

        {
            mark("P2 instance block");
        }

        Parent(String name) {
            mark("P3 constructor: " + name);
        }
    }

    static class Child extends Parent {
        int childValue1 = mark("C1 field #1", 20);

        {
            mark("C2 instance block");
        }

        int childValue2 = mark("C3 field #2", 30);

        Child(String raw) {
            String normalized = raw.strip();
            mark("C0 prologue");
            super(normalized);
            mark("C4 epilogue");
        }
    }

    public static void main(String[] args) {
        new Child(" demo ");
    }
}
~~~

Run with JDK 25:

~~~bash
javac --release 25 ConstructorOrderDemo.java
java ConstructorOrderDemo
~~~

**Deterministic output:**

~~~text
C0 prologue
P1 field
P2 instance block
P3 constructor: demo
C1 field #1
C2 instance block
C3 field #2
C4 epilogue
~~~

### Reading the Output Step by Step

1. `Child` has a constructor prologue, so `C0` prints **before** the `super(normalized)` call.
2. `Parent` has no explicit `super(...)` call; the JVM processes implicit `Object()`, then initializes `parentValue`, runs the instance block, and executes `Parent`'s constructor body.
3. When `Parent` completes, `Child`'s instance initializers execute **in exact source order**: `childValue1` → block → `childValue2`.
4. Finally, `Child`'s constructor epilogue prints `C4`.

**There is no rule saying "all field initializers first, then all instance blocks."** Field initializers and instance blocks are **interleaved** in declaration order.

### What If Positions in Source Are Changed?

If you move block `C2` above the declaration of `childValue1`, `C2` will run before `C1` in the output, though both still occur after `Parent` completes. Conversely, moving the constructor's declaration position within the class while keeping the order of fields/blocks unchanged does not change their execution order.

## 6. Field Initializers vs. Instance Blocks: Similarities and Differences

A field initializer is an expression attached directly to a declaration:

~~~java
int retryLimit = computeDefault();
~~~

An instance initializer block is a standalone block of statements inside the class body:

~~~java
{
    auditInitialization();
    retryLimit = Math.max(retryLimit, 1);
}
~~~

Both kinds of initializers share common properties:

- Execute during the class's **instance initialization**, after the superclass constructor.
- Execute in **textual order** when interleaved in the class body.
- Can cause side effects or throw exceptions; avoid unnecessary external I/O dependencies.
- Never execute a second time merely because of delegating `this(...)` constructors.
- Not a safe place to publish `this` to external threads or registries before the object is finished.

Yet they differ in expressiveness. Field initializers suit simple default values; instance blocks can contain multiple statements. In modern enterprise code, when complex initialization depends on parameters, a **constructor or factory** is usually clearer than an instance block because blocks cannot directly accept constructor parameters.

### Experiment: Changing Declaration Order

~~~java
class Interleaved {
    int a = log("field a", 1);

    {
        log("block 1");
    }

    int b = log("field b", 2);

    {
        log("block 2");
    }

    Interleaved() {
        System.out.println("constructor epilogue");
    }

    static int log(String event, int value) {
        System.out.println(event);
        return value;
    }

    static void log(String event) {
        System.out.println(event);
    }
}
~~~

With `new Interleaved()`, the output is:

~~~text
field a
block 1
field b
block 2
constructor epilogue
~~~

There is no explicit prologue here; the implicit `super()` call to `Object` happens before `field a` and prints nothing.

## 7. Multi-Level Inheritance Chains: Prologues Can Precede Parent and Grandparent

When `Leaf extends Middle extends Root`, **constructor prologue** logic differs from **instance initialization**. Example:

~~~java
class Root {
    int rootField = log("R1 Root field", 1);

    Root() {
        log("R2 Root constructor");
    }

    static int log(String s, int v) {
        System.out.println(s);
        return v;
    }

    static void log(String s) {
        System.out.println(s);
    }
}

class Middle extends Root {
    int middleField = log("M1 Middle field", 2);

    Middle() {
        log("M0 Middle prologue");
        super();
        log("M2 Middle epilogue");
    }
}

class Leaf extends Middle {
    int leafField = log("L1 Leaf field", 3);

    Leaf() {
        log("L0 Leaf prologue");
        super();
        log("L2 Leaf epilogue");
    }
}

class ThreeLevelsDemo {
    public static void main(String[] args) {
        new Leaf();
    }
}
~~~

Output:

~~~text
L0 Leaf prologue
M0 Middle prologue
R1 Root field
R2 Root constructor
M1 Middle field
M2 Middle epilogue
L1 Leaf field
L2 Leaf epilogue
~~~

Inference:

- **Prologues** run down/inward toward the superclass constructor: Leaf → Middle → Root.
- **Field/block initializers and epilogues** finish unwinding outward: Root → Middle → Leaf.
- There is no "initialize all fields of `Leaf` step" before `Root`, except for **valid direct assignments** that `Leaf` explicitly performs in its prologue; this special case is covered later.

Any constructor in the chain can also throw an exception. When a parent constructor fails, the instance initializers and epilogues of subclasses that have not yet executed will not run.

## 8. `this(...)`: Constructor Delegation Does Not Duplicate Instance Initializers

A class with multiple constructors often uses `this(...)` to funnel initialization into one primary constructor. In Java 25, a delegating constructor can also have a **prologue before `this(...)`**.

Save `ConstructorDelegationDemo.java`:

~~~java
public class ConstructorDelegationDemo {

    String label = note("F field initializer", "default");

    {
        System.out.println("I instance block");
    }

    ConstructorDelegationDemo() {
        System.out.println("A prologue before this");
        this("chosen");
        System.out.println("A epilogue after this");
    }

    ConstructorDelegationDemo(String value) {
        System.out.println("B prologue before super");
        super();
        System.out.println("B epilogue after super: " + value);
    }

    static String note(String event, String value) {
        System.out.println(event);
        return value;
    }

    public static void main(String[] args) {
        new ConstructorDelegationDemo();
    }
}
~~~

Output:

~~~text
A prologue before this
B prologue before super
F field initializer
I instance block
B epilogue after super: chosen
A epilogue after this
~~~

Why do `F` and `I` print only once?

1. The no-arg constructor runs prologue `A`.
2. `this("chosen")` invokes the `String` constructor, which runs prologue `B`.
3. The `String` constructor calls `super()`; only after the superclass finishes do the current class's field initializer `F` and instance block `I` run.
4. The `String` constructor finishes epilogue `B`.
5. Control returns to the no-arg constructor, running only epilogue `A`. **It does not re-run `F` or `I`**.

Common pitfall: the "once per object" rule applies to the **class's** instance initializers within a successful constructor chain; it does not mean every invoked constructor runs those initializers on its own.

## 9. Deeper `this(...)` Chains and Termination Conditions

A constructor chain within the same class can span multiple hops:

~~~java
class Chained {
    int version = log("initializer", 1);

    Chained() {
        System.out.println("A prologue");
        this(5);
        System.out.println("A epilogue");
    }

    Chained(int input) {
        int prepared = Math.max(input, 1);
        System.out.println("B prologue");
        this(prepared, "source");
        System.out.println("B epilogue");
    }

    Chained(int value, String origin) {
        System.out.println("C prologue");
        super();
        System.out.println("C epilogue: " + value + ", " + origin);
    }

    static int log(String name, int value) {
        System.out.println(name);
        return value;
    }
}
~~~

For `new Chained()`, the sequence is:

~~~text
A prologue
B prologue
C prologue
initializer
C epilogue: 5, source
B epilogue
A epilogue
~~~

A `this(...)` chain **must eventually reach a constructor that initializes the superclass**, explicitly or implicitly. Java prohibits direct or indirect recursive constructor delegation cycles:

~~~java
// INVALID, does not compile: this(...) chain loops back to itself.
class Loop {
    Loop() {
        this(1);
    }

    Loop(int number) {
        this();
    }
}
~~~

Nor can you write two constructor invocations in the same constructor body (such as both `this(...)` and `super(...)`). Java 25 syntax still permits **at most one** explicit constructor invocation, structured at constructor body level rather than placed arbitrarily in two `if` branches.

## 10. Assigning Fields in the Prologue Before `super(...)`: Benefits and Limits

Java 25 permits **directly assigning an instance field of the class under construction** before a `super(...)` call under early construction rules. Beyond parameter checking, this lets selected subclass state be ready before the superclass constructor executes.

~~~java
class Parent {
    Parent() {
        show(); // Poor design: calling an overridable method.
    }

    void show() {
        System.out.println("Parent");
    }
}

class PreparedChild extends Parent {
    private final int number;

    PreparedChild(int number) {
        this.number = number; // Assign blank final field of the current class.
        super();
    }

    @Override
    void show() {
        System.out.println("number = " + number);
    }
}

class EarlyWriteDemo {
    public static void main(String[] args) {
        PreparedChild result = new PreparedChild(42);
        result.show();
    }
}
~~~

Output:

~~~text
number = 42
number = 42
~~~

**Explanation:** before calling `Parent()`, `PreparedChild(int)`'s prologue assigns the `number` field. `Parent`'s constructor calls `show()`; Java uses dynamic dispatch, running `PreparedChild.show()` and observing `42`.

Distinguish the **simple assignment** `this.number = number;` from reading `this.number` or `this.number++`, which remain restricted in early construction contexts.

**Design warning:** a superclass calling an overridable method from its constructor still risks bugs because other subclass fields may not yet be initialized. Do not abuse early assignment to justify sending `this` to threads, callbacks, or registries during object creation. A safer approach is not calling overridable methods in parent constructors unless the architecture is tightly controlled.

Source: [JLS Java SE 25 — Section 12.5 Example 12.5-3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5).

## 11. Pitfall: A Field Initializer Can Overwrite a Prologue Value

Question: if a prologue assigns `counter=7` before `super()`, yet the class also has `int counter=100;`, what is the final value?

~~~java
class BaseCounter {
    BaseCounter() {
        System.out.println("Base sees: " + readCounter());
    }

    int readCounter() {
        return -1;
    }
}

class CounterChild extends BaseCounter {
    int counter = 100;

    CounterChild() {
        counter = 7; // Prologue, before BaseCounter().
        super();
        System.out.println("Child sees: " + counter);
    }

    @Override
    int readCounter() {
        return counter;
    }
}

class OverwriteDemo {
    public static void main(String[] args) {
        new CounterChild();
    }
}
~~~

Output:

~~~text
Base sees: 7
Child sees: 100
~~~

Sequence: default `counter=0` → prologue assigns `7` → `Base` reads `7` → `Base` finishes → **Child's field initializer assigns `100`** → Child epilogue reads `100`.

This is a core example: **an assignment in the prologue does not remove or move up a source-level field initializer**. If you want the field to retain its early-assigned value, do not declare an initializer that overwrites it. For a blank `final` field, do not declare another source initializer if the constructor intends to assign it in the prologue.

## 12. Early Construction Context: Permitted vs. Prohibited Operations

The early construction context includes the prologue and argument expressions in `super(...)` / `this(...)`. Java 25 permits:

- Reading constructor parameters and already-initialized local variables.
- Calling static methods and using static constants under standard access rules.
- Computing, normalizing data, and validating/throwing exceptions before the superclass constructor.
- **Simple** assignment to instance fields declared in the current class, obeying definite assignment.
- Making a single explicit constructor invocation outside conditional branches, per constructor body structure.

Example:

~~~java
class CheckedParent {
    CheckedParent(int capacity) {
        System.out.println("capacity = " + capacity);
    }
}

class CheckedChild extends CheckedParent {
    final int capacity;

    CheckedChild(String raw) {
        int value = Integer.parseInt(raw.strip());
        if (value <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        this.capacity = value;
        super(value);
    }
}
~~~

With `new CheckedChild(" 16 ")`, the parent constructor sees `16`. If the input is invalid, an exception occurs before calling the parent.

Operations that are **invalid** when referencing an instance that has not finished the required stage:

~~~java
// INTENTIONALLY INVALID SNIPPET: do not compile.
class InvalidChild extends CheckedParent {
    int points;

    InvalidChild(int value) {
        System.out.println(this);        // Cannot use this.
        System.out.println(this.points); // Cannot read field.
        this.points++;                   // ++ must read the old value.
        inspect();                       // Cannot call instance method.
        super(value);
    }

    void inspect() { }
}
~~~

This prohibition also applies to syntax that reads instance fields **without explicitly writing `this`**. Conversely, if the name refers to a local variable or parameter, reading it is valid.

| Expression in the prologue | Status | Why |
| --- | --- | --- |
| `int n = Math.max(input, 1);` | Valid | Uses only parameter and static method |
| `this.points = input;` | Valid when rules hold | Simple assignment to field of current class |
| `System.out.println(this.points);` | Invalid | Field read not yet allowed |
| `this.points += 1;` | Invalid | Compound assignment needs to read the old value |
| `this.points++;` | Invalid | Increment needs to read the old value |
| `this.inspect();` | Invalid | Calls instance method |
| `System.out.println(this);` | Invalid | References object under creation |
| `super.toString();` | Invalid | Accesses superclass instance before constructor |

Cases involving nested classes or field hiding have additional rules; when in doubt, compile a minimal standalone test with `javac --release 25`.

## 13. Blank `final` Fields and Definite Assignment

A blank `final` instance field has no initialization expression at its declaration:

~~~java
final int capacity;
~~~

Java requires the field to be assigned properly according to *definite assignment* rules, and an assignment is valid only when the field is *definitely unassigned* at that point.

A valid case:

~~~java
class ValidFinalChild extends CheckedParent {
    final int capacity;

    ValidFinalChild(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("invalid capacity");
        }

        this.capacity = value;
        super(value);
    }
}
~~~

An **invalid** case:

~~~java
// DOES NOT COMPILE: final field assigned twice.
class InvalidFinalChild extends CheckedParent {
    final int capacity = 10;

    InvalidFinalChild(int value) {
        this.capacity = value;
        super(value);
    }
}
~~~

For `this(...)` chains, centralize blank `final` field assignment in the target constructor that ends the chain and calls `super(...)`, rather than scattering early assignments across multiple delegating constructors. The compiler checks definite assignment along every path, including exception branches.

Example with clear responsibilities:

~~~java
class ConfigValue {
    final String key;

    ConfigValue() {
        this("default");
    }

    ConfigValue(String raw) {
        String normalized = raw.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("blank key");
        }

        this.key = normalized;
        super();
    }
}
~~~

## 14. Omitting `super(...)` Still Inserts an Implicit Call

If an ordinary constructor **does not contain** an explicit `super(...)` or `this(...)`, Java inserts an implicit `super()` **before the constructor body**. In that case, the statements in the body belong to the epilogue, not the prologue.

~~~java
class DefaultBase {
    DefaultBase() {
        System.out.println("Base constructor");
    }
}

class DefaultChild extends DefaultBase {
    int x = log("Child field", 10);

    DefaultChild() {
        System.out.println("Child constructor body");
    }

    static int log(String label, int value) {
        System.out.println(label);
        return value;
    }
}
~~~

With `new DefaultChild()`:

~~~text
Base constructor
Child field
Child constructor body
~~~

**Do not conclude:** that because Java 25 permits statements before `super()`, any statement at the top of a constructor automatically runs before the parent constructor. Without an explicit invocation, the constructor body runs **after** the implicit `super()` and instance initializers.

Moving validation logic from the epilogue into a prologue by adding an explicit `super()` can **change the timing of side effects and exceptions**. This is a behavioral change, not merely a code-style adjustment.

## 15. When an Exception Occurs, Where Does Execution Stop?

The JLS requires initialization to halt when a step completes abnormally:

| Where the error occurs | Subsequent steps skipped |
| --- | --- |
| Subclass constructor prologue | The `super(...)`/`this(...)` call and everything after |
| `super(...)` argument expression | Parent constructor never starts if argument evaluation fails |
| Superclass constructor or delegated constructor | Subclass field/block initializers and epilogue not yet reached |
| A field initializer | Later initializers and the epilogue do not run |
| An instance initializer block | Later initializers and the epilogue do not run |
| Target constructor of `this(...)` | The delegating constructor's epilogue does not run |
| Constructor epilogue | Object creation does not return normally |

Example:

~~~java
class ValidatingParent {
    ValidatingParent() {
        System.out.println("parent");
    }
}

class ValidatingChild extends ValidatingParent {
    int field = trace("child field", 1);

    ValidatingChild(int input) {
        if (input < 0) {
            throw new IllegalArgumentException("negative");
        }

        System.out.println("child prologue");
        super();
        System.out.println("child epilogue");
    }

    static int trace(String message, int value) {
        System.out.println(message);
        return value;
    }
}
~~~

With `new ValidatingChild(-1)`, the prologue exception means `ValidatingParent()` prints nothing, and `Child`'s field initializer and epilogue never run. With valid input, the output is: `child prologue` → `parent` → `child field` → `child epilogue`.

**Exceptions do not roll back side effects that already occurred.** If a prologue writes a file, makes a network call, or updates a static variable and then throws, that effect persists even though object creation failed. Therefore, prologues should prefer side-effect-free validation and computation.

## 16. Static Initialization Is Not Instance Initialization

Static field initializers and static blocks belong to **class initialization** (JLS Section 12.4), typically running once per class identity in a class loader. Instance initializers and constructors run each time an object is created.

~~~java
public class StaticAndInstanceDemo {
    static class Parent {
        static { System.out.println("Parent static"); }

        { System.out.println("Parent instance block"); }

        Parent() { System.out.println("Parent constructor"); }
    }

    static class Child extends Parent {
        static { System.out.println("Child static"); }

        { System.out.println("Child instance block"); }

        Child() { System.out.println("Child constructor"); }
    }

    public static void main(String[] args) {
        new Child();
        System.out.println("--- another object ---");
        new Child();
    }
}
~~~

Output when the classes have not been proactively initialized beforehand:

~~~text
Parent static
Child static
Parent instance block
Parent constructor
Child instance block
Child constructor
--- another object ---
Parent instance block
Parent constructor
Child instance block
Child constructor
~~~

Static blocks run once; instance blocks and constructors run for each `new`. Do not assume a class in a real application is statically initialized strictly once across all class loader/reload scenarios. Avoid using static initializers to replace per-entity construction logic.

## 17. Special Cases: Records and Delegating Constructors

### 17.1. Records Have No Programmer-Declared `super(...)`

Records inherit directly from `java.lang.Record`. For records, Java applies distinct constructor rules:

- The **canonical constructor** (or compact canonical constructor) is responsible for initializing record components. Never write an explicit `super(...)` call inside a record constructor.
- A **non-canonical constructor** must delegate to another constructor of the same record via `this(...)` under record rules, and Java 25 permits prologue statements before that call.
- Record components are immutable data under the record model; do not use normal-class early field assignment tricks before `super(...)` to alter record contracts.

Java 25 example:

~~~java
record Size(int width, int height) {
    Size(int side) {
        if (side <= 0) {
            throw new IllegalArgumentException("side must be positive");
        }

        this(side, side);
    }
}

class SizeDemo {
    public static void main(String[] args) {
        System.out.println(new Size(4));
    }
}
~~~

Output:

~~~text
Size[width=4, height=4]
~~~

`Size(int side)` validates before `this(side, side)`, and then the **canonical constructor** completes component assignment. Records are a modern supported mechanism; this example uses no preview syntax.

### 17.2. Do Not Confuse Constructor Chains with Framework Lifecycles

Some libraries use reflection, dependency injection, proxies, or serialization when creating objects. The order of field initializers, blocks, and Java constructors described here applies to **Java-language constructor invocation**; do not assume every framework instantiates objects the same way.

For example, in Spring, a constructor running does not mean a bean has completed dependency injection, `@PostConstruct`, or lifecycle callbacks. In JPA, proxies and entity loading follow framework rules. When diagnosing framework behavior, consult the framework's official lifecycle rather than expecting every configuration step to happen in the Java constructor.

## 18. Automated Testing of Initialization Order with an Event Log

Use a single program with JDK 25; it requires no external framework. Rather than eyeing `System.out` and guessing, record an **event sequence** and assert it against expectations.

Create `ConstructorOrderAssertions.java`:

~~~java
import java.util.ArrayList;
import java.util.List;

public class ConstructorOrderAssertions {
    private static final List<String> EVENTS = new ArrayList<>();

    static void mark(String value) {
        EVENTS.add(value);
    }

    static int mark(String label, int value) {
        mark(label);
        return value;
    }

    static class Parent {
        int value = mark("parent.field", 1);

        {
            mark("parent.block");
        }

        Parent(String name) {
            mark("parent.constructor");
        }
    }

    static class Child extends Parent {
        int left = mark("child.field.left", 2);

        {
            mark("child.block");
        }

        int right = mark("child.field.right", 3);

        Child(String input) {
            String normalized = input.strip();
            mark("child.prologue");
            super(normalized);
            mark("child.epilogue");
        }
    }

    public static void main(String[] args) {
        Child child = new Child(" example ");

        List<String> expected = List.of(
            "child.prologue",
            "parent.field",
            "parent.block",
            "parent.constructor",
            "child.field.left",
            "child.block",
            "child.field.right",
            "child.epilogue"
        );

        if (!EVENTS.equals(expected)) {
            throw new AssertionError(
                "Expected: " + expected + ", actual: " + EVENTS);
        }

        if (child.value != 1 || child.left != 2 || child.right != 3) {
            throw new AssertionError("Unexpected field values");
        }

        System.out.println("PASS: " + EVENTS);
    }
}
~~~

Run:

~~~bash
javac --release 25 ConstructorOrderAssertions.java
java ConstructorOrderAssertions
~~~

Expected output:

~~~text
PASS: [child.prologue, parent.field, parent.block, parent.constructor, child.field.left, child.block, child.field.right, child.epilogue]
~~~

The strength of this check is verifying **two independent things**: the order of side effects and the field values after object creation completes. You can reorder fields/blocks or switch `Child` to a `this(...)` chain to test other initialization paths.

Do not record significant side effects with a global event log in production code solely to "trace constructors." In this example, the event log is only for single-threaded testing; concurrent tests would need an appropriate per-test recorder.

### Negative Tests (Must Be Rejected by the Compiler)

Create a separate test file and introduce each invalid behavior one at a time in the prologue:

- Reading `this.field`.
- Calling an instance method without an explicit receiver.
- Using `this` to create a callback.
- Compound assignment `this.field += 1`.
- Assigning a blank final field twice.
- Creating a `this(...)` constructor loop.

Invoke `javac --release 25` and record the error messages. **Do not place intentionally uncompilable snippets in the same file** as passing tests, as they will break the entire lab.

## 19. Common Conceptual Mistakes and Fixes

| Misconception | Correct Understanding |
| --- | --- |
| "Java 25 lets anything run before `super()`." | Only statements valid in the early construction context; no unrestricted instance access |
| "`super()` is always the first statement to execute." | With an explicit call, **the prologue can run beforehand** |
| "Subclass field initializers run before the superclass constructor." | No, they run **after the superclass constructor**, even though the subclass prologue can run before |
| "All field initializers run before all instance blocks." | No, field initializers and instance blocks **interleave in source order** |
| "A constructor using `this(...)` initializes fields a second time." | No; the delegated constructor runs instance initialization along the path down to `super(...)` |
| "An early assignment in the prologue is always the final value." | No; a subsequent field initializer can overwrite it |
| "Calling overrides in a parent constructor is now safe." | Still risky because the subclass may lack full invariants |
| "Omitting `super()` means no parent constructor runs." | Java inserts an implicit `super()` when applicable |
| "Static initializers run on every `new`." | Static initialization is per class identity; instance initialization is per object |
| "An exception in the prologue rolls back side effects." | An exception stops later steps from running but does not roll back prior I/O |
| "JEP 513 is still preview in Java 25." | It is final in Java 25; `--enable-preview` is not needed |

### A Specific Constructor Refactoring Error

Suppose existing code looks like:

~~~java
class Service extends BaseService {
    Service(String name) {
        super();
        validate(name); // Instance method call after super.
    }

    void validate(String name) { }
}
~~~

If rewritten as:

~~~java
// DOES NOT COMPILE if validate is an instance method.
Service(String name) {
    validate(name);
    super();
}
~~~

the error is not that Java 25 lacks flexible bodies, but that `validate(name)` references the instance in an early construction context. To validate before the parent constructor, use a static method or object-independent logic, while checking for any change in side-effect timing.

## 20. Practical Design Rules for Java 25

1. **Identify invariants first:** which fields must be populated when the superclass constructor runs, and which must be ready once the entire object is constructed.
2. **Keep prologues short:** validation, argument normalization, local variable prep, and early-assigning fields only with a solid reason.
3. **Avoid silent initializer overwrites:** for any field assigned before `super()`, audit its field initializer and related instance blocks.
4. **Keep source order readable:** since instance blocks interleave with field initializers, avoid scattering complex side effects among fields.
5. **Centralize constructor delegation:** let one primary constructor call the superclass and initialize state, with overloads merely preparing arguments.
6. **Avoid virtual dispatch from parent constructors:** do not rely on all subclass fields being ready.
7. **Do not publish `this` early:** avoid registering listeners/callbacks or spawning threads from constructors before the object is finished.
8. **Test both order and failure paths:** unit or integration tests can verify event order and post-construction invariants.
9. **Separate Java semantics from framework lifecycles:** when using DI, persistence, or proxies, check the framework's contract.
10. **Do not adopt new syntax solely for formatting:** when there is no pre-`super` validation or early assignment need, the traditional constructor form remains clear and valid in Java 25.

Flexible constructor bodies **give explicit control over when** validation and state assignment occur, yet do not automatically optimize performance, reduce allocations, or alter class loading. Adopt them based on correctness and maintainability.

## 21. Self-Assessment Exercises

### Exercise 1 — Predict Output Before Running

Use `ConstructorOrderDemo` from Section 5. Before compiling, write out the order of `C0` through `C4` and `P1` through `P3`. Explain why `C0` precedes `P1` while `C1` follows `P3`.

### Exercise 2 — Reordering an Instance Block

Move block `C2` above field `C1`. Keep the constructor logic unchanged and rerun. Identify what changed in the output. Why do `P1`, `P2`, and `P3` stay unchanged?

### Exercise 3 — `this(...)` Chain

Predict the output of `new Chained()` in Section 9. Try moving a `System.out.println` statement from the prologue to the epilogue of the `int` constructor; explain why the order changes while the field initializer still executes only once.

### Exercise 4 — Early Field Assignment

Run `PreparedChild` and `CounterChild`, comparing:

- `PreparedChild.number` is blank `final`, not overwritten by an initializer.
- `CounterChild.counter` is a mutable field with a source initializer, reassigned after the parent constructor.

Propose a fix that avoids having the superclass call overridable methods from its constructor.

### Exercise 5 — Exceptions and Invariants

Invoke `new ValidatingChild(-1)` and `new ValidatingChild(1)`. Predict which lines are printed. Indicate whether the field initializer ran on each path.

### Exercise 6 — Explaining When Not to Use the Feature

Given a class with only `MyConfig(String name) { this.name = name; }`, requiring no pre-superclass validation, argue why adding an explicit prologue/`super()` is unnecessary.

### Self-Check Questions

1. Do default values of instance fields appear before or after the prologue?
2. When `super()` is written explicitly after validation, at which step does the parent constructor run?
3. What determines the relative order of two instance blocks and two field initializers?
4. Why does `new Chained()` not execute the field initializer three times?
5. If `counter=7` is assigned before `super()` and `int counter=100;` is declared, what is the final value?
6. When a parent constructor calls an overridden method, what subclass state can it observe?
7. In an early construction context, how does `this.field = value` differ from `this.field++`?
8. When does Java insert an implicit `super()`?
9. Should blank final fields be assigned across multiple delegating constructors? Why?
10. If a field initializer throws an exception, does the epilogue execute?
11. How do static initialization and instance initialization differ in execution frequency?
12. Does JEP 513 in Java 25 still require `--enable-preview`?

## 22. Constructor Reading and Review Checklist

- [ ] Identify the superclass and the constructors targeted by `super(...)`/`this(...)`.
- [ ] Separate **prologue**, constructor invocation, and **epilogue**.
- [ ] Remember that instance fields start with default values.
- [ ] Identify when the superclass constructor completes.
- [ ] List field initializers + instance blocks in **source order**.
- [ ] With `this(...)`, do not count extra instance initialization passes beyond the target constructor.
- [ ] Do not read `this`/instance fields or invoke instance methods in the early context against the rules.
- [ ] Ensure any early field assignment has a valid reason and is not unintentionally overwritten by a field initializer.
- [ ] Blank `final` fields satisfy definite assignment on every constructor path.
- [ ] No `this(...)` constructor cycles.
- [ ] Do not assume overridden methods called from a superclass constructor are safe.
- [ ] Exception paths do not skip cleanup or leave dangerous side effects behind.
- [ ] Distinguish static blocks from instance blocks.
- [ ] If code relies on Java 25 syntax, compiler, `--release`, and target runtime match.
- [ ] Tests verify both **execution order** and **final state**.
- [ ] Do not depend on legacy mechanisms such as object finalization to finish initialization.

**Conclusion:** In Java 25, a constructor prologue can execute **before** the parent constructor, yet the subclass's instance field initializers and instance initializer blocks still execute **after** the parent constructor completes and **in exact source order**. When delegating with `this(...)`, the chain eventually reaches the constructor that initializes the superclass; the same class's instance initializers **do not re-run** for each delegating constructor. Mastering these three rules lets you write flexible constructors while protecting object consistency.

## 23. Authoritative References

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): finalized feature in Java 25 and design motivation.
- [Java SE 25 Language Guide — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): prologue/epilogue, early construction context, field assignment before `super(...)`.
- [JLS Java SE 25 — Section 12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): formal execution order and dynamic dispatch example.
- [JLS Java SE 25 — Section 8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): syntax, prologue, epilogue, and single invocation limit.
- [JLS Java SE 25 — Section 8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7.1): `this(...)`/`super(...)` and early construction context.
- [JLS Java SE 25 — Section 16.9 Definite Assignment, Constructors, and Instance Initializers](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html#jls-16.9): assigning blank final fields across constructor paths.
- [JLS Java SE 25 — Section 12.4 Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.4): static initialization vs. instance construction.
- [Java SE 25 javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): using `--release 25` when compiling.

Examples follow rules **finalized in Java 25** rather than repeating old preview status as deployment advice. For JDKs other than Java 25, always check the specification matching the configured source level.
