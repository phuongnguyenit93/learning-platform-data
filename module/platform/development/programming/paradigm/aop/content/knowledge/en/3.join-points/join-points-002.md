# Join Points on Object Creation and Constructor Execution in AOP

> **Learning objective:** Distinguish the join point at **the site requesting object creation** from the join point **when a constructor executes**; understand how these join points relate to the object initialization lifecycle; recognize pointcut/advice scope, execution order, exception handling, and cases that cannot be intercepted by a given AOP mechanism.

## 1. Why Can Object Creation Also Be a Join Point?

When talking about AOP (Aspect-Oriented Programming), learners often picture advice running before or after a business method. However, object creation also has observable execution boundaries: the program requests creation of an object, a constructor is called, initialization steps run, and the object may be returned to the caller.

For example, an application might want to collect creation counts for monitored types, trace failed creations, measure initialization cost, or verify a policy at a resource-creation boundary. If the same rule is inserted manually at every `new` site or constructor, code becomes scattered and tangled with business logic. An AOP model lets you describe **join points** associated with these activities when the mechanism in use supports them.

Avoid concluding that wherever `new` appears, every AOP tool can intercept it. The set of join point kinds and where advice runs **depend on the AOP model and weaving technique**. This lesson explains the general semantics, includes Java 17 examples observing the lifecycle, and clearly distinguishes illustrative Java code from actual weaving.

## 2. Terms to Keep Distinct

- **Object:** an instance of a class with its own state and identity, allocated and initialized according to language/runtime rules.
- **Constructor:** an initialization unit tied to setting up a new instance; in Java, a constructor has no return type and is not a regular method.
- **Class instance creation expression:** an expression such as `new Order(...)` at the **call site**.
- **Constructor invocation:** the action of requesting a constructor to run; in Java this also includes forwarding calls `this(...)` or `super(...)` inside a constructor.
- **Constructor execution:** the process of executing the initialization logic of a specific constructor.
- **Join point:** a location/activity in the execution model that AOP can recognize and attach behavior to, if supported.
- **Pointcut:** a predicate selecting the set of join points to advise.
- **Advice:** additional behavior running before, after, or around a join point according to the corresponding model.
- **Weaving:** how aspect behavior is combined into the program or execution flow.

**"Object initialization"** in the broad sense can cover more steps than **"running a constructor body"**. Depending on the AOP language, points such as *constructor call*, *constructor execution*, and *object initialization* may be treated as distinct join point kinds with different scopes and timings.

## 3. Join Point at the Constructor Call Site: Constructor Call

Consider Java:

```java
Order order = new Order("A-100");
```

In many AOP models, we can focus on the **constructor call** join point: the code site requesting creation of an `Order`. This is the perspective **from the caller side**.

A conceptual pointcut might express:

```text
Select constructor call sites of Order with valid-format arguments.
```

If the mechanism supports advice on constructor-call join points, a policy can wrap the creation operation at specific call sites:

```text
Caller
  |
  |  before creation request
  v
  new Order(...)
  |
  |  after the new expression completes normally
  v
  Caller receives Order reference
```

**Key points to understand:**

1. **Call-site boundary:** this is a point in the flow of **the side requesting object creation**. It can be used to measure total time of the object creation expression (depending on how the advice measures and where it is inserted).
2. **Not synonymous with every allocated object:** a pointcut based on specific call sites or `new` expressions only covers the call sites it matches and that the mechanism can intercept.
3. **Not synonymous with a constructor body:** a `new Child(...)` expression can trigger a chain of constructor executions across superclass and subclass.
4. **Success and failure outcomes differ:** if creation throws an exception, the caller **does not receive a new reference via the normal completion branch**; advice that runs only "after success" will not run on that error branch.

The crucial point is that **the call site** and **where the constructor is defined** are two different locations in a program. One constructor can be called from many places; each call site can be selected by different rules when the AOP mechanism supports it.

## 4. Join Point When Executing a Constructor: Constructor Execution

Suppose a class has a constructor:

```java
final class Order {
    private final String id;

    Order(String id) {
        this.id = id;
    }
}
```

Here **constructor execution** refers to the execution point of the `Order(String)` constructor. This is the perspective **from the element being executed**.

A pointcut might express:

```text
Select executions of constructor Order(String).
```

With mechanisms supporting this join point kind, every creation path reaching that constructor can be a candidate, even when coming from multiple call sites; however, **actual coverage must be verified via the weaving technique**, not inferred from a pointcut expression alone.

**Do not assume advice "before constructor execution" runs before every part of the object is initialized.** In Java, invoking the superclass constructor, running field initializers, and running instance initializer blocks happen in an order defined by the language. An AOP model may define a constructor-execution region separately from an object-initialization region, and is constrained by JVM safety rules regarding uninitialized `this` references. Exact advice timing must be checked against the semantics of the mechanism in use.

## 5. Comparing the Join Point Kinds

| Perspective | Constructor call | Constructor execution | Object initialization (if separately supported by the model) |
|---|---|---|---|
| Focus | **Where** object creation is requested | **Execution** of a constructor | **Initialization process** of an instance |
| Conceptual location | Caller / call-site side | Target constructor side | Initialization lifecycle boundary defined by the model |
| Descriptive example | "Select places calling `new Order(...)`" | "Select running `Order(String)`" | "Select the initialization phase of `Order`" |
| Multiple creation sites using the same constructor | Can be multiple call join points | Same constructor definition executed multiple times | Relates to each instance initialization process |
| With inheritance / `this(...)` | Must identify the exact site/call considered a join point by the model | Can have multiple constructor executions in the chain | Must determine initialization phase semantics |
| Outcome after success | Caller receives the result of the creation expression | Specific constructor completes normally | Initialization completes within the defined scope |

The last column is not a "mandatory join point kind" of every AOP system. Different models may define fewer kinds or organize them differently.

### 5.1. Constructor Call and Method Call Are Not the Same

In Java, `new Order(...)` is an instance creation expression that invokes a constructor. `order.submit()` is a regular method call. A tool that only has a mechanism to intercept **method calls through an intermediary object** does not automatically see `new` expressions.

### 5.2. Constructor Execution and Method Execution Are Not the Same

Constructors are not inherited via overriding like instance methods; `new Child(...)` is bound to a matching constructor according to language rules. Therefore, explanations of dynamic method dispatch cannot be copied directly over to constructor execution.

## 6. Object Initialization Order in Java: Must Be Understood Before Attaching Advice

A typical `new Child()` expression does not merely run a few statements in `Child()`'s body. The JVM/JLS also coordinates allocation, default values, forwarding through superclass constructors, fields and initializer blocks, and only then completes.

For a regular Java object, you can visualize:

```text
Begin object creation expression (new Child(...))
  |
  |  evaluate arguments per language rules
  |  allocate instance, fields start with default values
  v
Run constructor chain via inheritance / forwarding
  |
  |  superclass constructor and superclass initialization
  |  subclass field initializers / instance initializers at the appropriate step
  |  run bodies of the involved constructors
  v
Complete normally → new expression returns reference
Or throw exception → new expression does not return reference via success branch
```

The diagram intentionally shows **relative order**; exact steps with `this(...)`, `super(...)`, nested classes, and inheritance must follow the Java Language Specification. Do not equate "executing a constructor body" with the entire span from argument evaluation until a reference is returned.

### 6.1. Runnable Java 17 Example: Inheritance and Constructor Forwarding

Save file **`ConstructionOrderDemo.java`**:

```java
public class ConstructionOrderDemo {
    static class Base {
        int baseValue = initializeBase();

        Base() {
            System.out.println("Base constructor body");
        }

        private int initializeBase() {
            System.out.println("Base field initializer");
            return 1;
        }
    }

    static class Child extends Base {
        int childValue = initializeChild();

        Child() {
            this("standard");
            System.out.println("Child() body");
        }

        Child(String label) {
            super();
            System.out.println("Child(String) body: " + label);
        }

        private int initializeChild() {
            System.out.println("Child field initializer");
            return 2;
        }
    }

    public static void main(String[] args) {
        System.out.println("Before new Child()");
        Child child = new Child();
        System.out.println("After new: " + child.baseValue + ", " + child.childValue);
    }
}
```

Compile and run:

```bash
javac ConstructionOrderDemo.java
java ConstructionOrderDemo
```

**Exact stdout:**

```text
Before new Child()
Base field initializer
Base constructor body
Child field initializer
Child(String) body: standard
Child() body
After new: 1, 2
```

**Explanation:**

- `main` prints `Before new Child()` before invoking the `new Child()` expression.
- Constructor `Child()` forwards via `this("standard")`; `Child(String)` calls `super()`.
- `Base`'s field is initialized, then `Base()`'s body runs.
- `Child`'s field initialization runs **once** in a valid constructor chain, not repeatedly just because `this(...)` is present.
- `Child(String)` prints its message, then control returns to `Child()`'s body.
- Only after the entire chain completes does `main` print `After new: 1, 2`.

**AOP takeaway:** A single `new Child()` expression on the caller side produces **one instance creation** but involves executing **multiple constructors** (`Base()`, `Child(String)`, `Child()`) in the initialization chain. If a policy based on constructor execution is applied at multiple levels, the number of times advice appears can differ from the expectation that "each `new` has only one constructor".

This is a pure Java observation; the code does not perform weaving itself. Actual advice points depend on the join points defined by the AOP model.

## 7. Illustrating Two Boundaries: Wrapping Outside the Call Site and Observing Inside the Constructor

To make observation easier, the following example uses **pure Java**:

- `atCreationSite(...)` is a wrapper **outside** the `new` expression, simulating behavior wrapping an object-creation call site.
- The `[constructor] ...` print statements are written **inside** the constructor to simulate observation at the constructor body.

**This is a visual learning model, not an auto-weaving AOP system.** In a real AOP system, an aspect can attach advice by weaving according to supported join point kinds.

Save file **`ConstructorBoundaryDemo.java`**:

```java
import java.util.function.Supplier;

public class ConstructorBoundaryDemo {
    static final class Ticket {
        private static int nextId;
        final int id;

        Ticket(boolean reject) {
            System.out.println("[constructor] enter");
            try {
                if (reject) {
                    System.out.println("[constructor] reject");
                    throw new IllegalArgumentException("invalid");
                }
                id = ++nextId;
                System.out.println("[constructor] assigned " + id);
            } finally {
                System.out.println("[constructor] exit");
            }
        }
    }

    static <T> T atCreationSite(Supplier<T> constructorCall) {
        System.out.println("[site] before");
        try {
            T value = constructorCall.get();
            System.out.println("[site] success");
            return value;
        } catch (RuntimeException ex) {
            System.out.println("[site] failure: " + ex.getMessage());
            throw ex;
        }
    }

    public static void main(String[] args) {
        try {
            Ticket first = atCreationSite(() -> new Ticket(false));
            System.out.println("Ticket ready: " + first.id);

            atCreationSite(() -> new Ticket(true));
        } catch (IllegalArgumentException ex) {
            System.out.println("Caller caught: " + ex.getMessage());
        }
    }
}
```

Run:

```bash
javac ConstructorBoundaryDemo.java
java ConstructorBoundaryDemo
```

**Exact stdout:**

```text
[site] before
[constructor] enter
[constructor] assigned 1
[constructor] exit
[site] success
Ticket ready: 1
[site] before
[constructor] enter
[constructor] reject
[constructor] exit
[site] failure: invalid
Caller caught: invalid
```

### 7.1. What Can Be Drawn From This?

**Successful creation:** The call-site wrapper logs `[site] before`, the constructor executes its interior, and only then does the wrapper receive the result and log `[site] success`. The two observation points serve **two different boundaries**.

**Failed creation:** The constructor throws `IllegalArgumentException`, yet `finally` inside the constructor body still runs once the `try` block has been entered; the wrapper catches the exception and logs `[site] failure`. No `Ticket` is returned via the success branch.

**Contract of an "after" marker:** `[constructor] exit` in `finally` only reports that execution exited the `try` scope in the constructor body; it **does not guarantee successful initialization**. If you need to count successfully created objects, record it on the branch that truly completes normally.

### 7.2. Limitations of the Example

`atCreationSite` only works when **the call site actively uses the wrapper**. It does not automatically intercept all other `new Ticket(...)` calls. The print statements inside the constructor are manually written code and cannot be treated as automatic advice. In particular, `try/finally` inside the constructor body **cannot observe** errors occurring before that body runs, such as in the superclass constructor chain or field initialization; therefore, do not claim the example measures the entire initialization lifecycle.

The example has `final int id`. If the constructor throws an exception before assigning `id`, Java does not require that throwing branch to complete initialization as a normal return branch must. The success branch always assigns `id` before the constructor finishes.

## 8. What Should a Pointcut for Initialization and Constructor Execution Describe?

When designing a constructor-related pointcut, answer these questions:

1. **Join point kind:** select *constructor call*, *constructor execution*, or an *initialization* kind (if available)?
2. **Object type:** constructors of which class, subclasses, or type group?
3. **Constructor signature:** how many parameters, which types, which visibility?
4. **Dynamic context:** inspect actual arguments or caller, and does the model supply that data?
5. **Different creation paths:** is the object created via direct `new`, a factory, reflection, or another special path?
6. **Advice timing:** before, after success, after failure, or around the selected point?
7. **What is preserved:** initialization result, exceptions, creation count, final state?

Tool-independent pseudocode example, **not Java syntax or a specific AOP library**:

```text
aspect ConstructionObservability:
    pointcut selectedCreationSites:
        constructor-call(Order(String)) AND caller-in(BatchImporter)

    pointcut selectedExecutions:
        constructor-execution(Order(String))

    before selectedCreationSites:
        record("requested from importer")

    after-success selectedExecutions:
        record("Order constructor completed successfully")

    after-failure selectedExecutions:
        record("Order constructor failed")
```

Illustrative purpose: the first pointcut selects **call sites** from a group of callers; the second selects **executions** of a constructor. Coverage can differ significantly. Names like `constructor-call`, `after-success`, etc. are just notation used in this article and do not guarantee any tool accepts that exact syntax.

### 8.1. Signature Conditions Are Not Value Conditions

Constructor `Order(String code)` has a signature taking a `String`; a selection condition "constructor taking a `String`" can match `new Order("A")`, `new Order("")`, and `new Order(null)`. If you want to select only codes starting with `"VIP-"`, you need a **dynamic** condition inspecting the value, when the AOP tool provides the corresponding context.

### 8.2. Be Careful With Overloads

```java
Order()
Order(String code)
Order(String code, int quantity)
```

These three constructors have different signatures. A pointcut selecting `Order(String)` does not automatically cover all three. If one constructor calls `this(...)` to forward, the number of execution join points and the semantics of constructor-call join points also depend on the exact points the model recognizes.

### 8.3. Type Conditions and Inheritance

An object created with `new PremiumOrder(...)` can execute constructors of both superclass `Order` and the subclass. A pointcut for "constructors declared in `Order`" and a pointcut for "creating a runtime object of type `PremiumOrder`" are not equivalent. Furthermore, at very early stages of initialization, you must not arbitrarily access subclass state as if it were already complete.

## 9. Distinguishing Before, After-Returning, After-Throwing, and Around During Object Construction

Common advice kinds can carry different meanings at constructor join points:

| Conceptual advice | What to distinguish |
|---|---|
| **Before** | Occurs before the milestone the model calls the join point; does not inherently precede every allocation/initialization step |
| **After successful completion** | Only when the wrapped operation is observed to complete normally |
| **After exceptional completion** | When the wrapped operation terminates with an exception within the mechanism's observable scope |
| **After/finally** | Runs when leaving the wrapped scope, regardless of success or error per the tool's semantics |
| **Around** | Can wrap proceeding with the join point; permission to replace/block/alter results depends on tool capabilities and constraints |

**Example difference:** If the constructor assigns fields and completes normally, but the caller throws an error right after `new`, an after-success attached to constructor execution can still succeed while the caller's larger `try` block fails. Conversely, if evaluating the argument to `new Order(computeId())` throws **before the constructor starts**, advice attached only to constructor execution has no reason to run for that attempt.

This is especially important when counting "creation requests", "constructor starts", "completions", and "failed creations": these are **different measurements**.

## 10. When Argument Evaluation Fails Before the Constructor Executes

Look at this Java snippet:

```java
static String getId() {
    throw new IllegalStateException("cannot prepare id");
}

Order item = new Order(getId());
```

This is an **isolated illustrative snippet**, not a standalone program. Under Java semantics, the argument expression `getId()` is evaluated before execution of the corresponding `Order(String)` constructor begins. Because `getId()` throws an exception, `Order`'s constructor body does not run.

An AOP condition on **constructor execution** therefore cannot infer that a constructor execution occurred for advice to handle in this case. For a **constructor-call join point**, whether the argument-evaluation phase is included or excluded depends on the **exact model definition** and weaving position. Verify at the semantics/tool level rather than assuming advice sees every error originating from the whole `new` expression.

## 11. Object Creation Paths Are Not Limited to a `new` Keyword at the Caller

Java supports multiple ways to obtain an object. Not all of them appear as `new SomeClass(...)` directly in caller code:

- **Factory method:** the caller invokes `OrderFactory.create(...)`; inside the factory it might use `new`, reuse an instance, or return a different subtype.
- **Reflection:** `Constructor.newInstance(...)` can invoke the appropriate constructor reflectively even though the caller never writes `new Order(...)` directly.
- **Cloning:** an object can be copied via cloning; the class's normal constructor does not necessarily run as in `new`.
- **Deserialization:** in some object restoration mechanisms, not every constructor of the restored class runs along the standard instance-creation chain.
- **Other runtime/native mechanisms:** the join point recognition model may not observe every allocation path.

Consequently, two statements must be kept separate:

1. "I selected **every code location containing `new Order(...)`** visible to the tool."
2. "I selected **every time an `Order` object comes into existence in the system**."

The second statement is **broader** and does not follow automatically from the first. If the requirement is to count every actually allocated object, you may need specialized runtime/instrumentation tooling or a centralized lifecycle point, rather than relying solely on a specific constructor pointcut.

## 12. Inheritance and `this`/`super` Calls: Why Join Point Counts Are Easily Misunderstood

In Java, a subclass constructor must coordinate with a superclass constructor. Additionally, a constructor can **forward** to another constructor in the same class via `this(...)`.

The example in section 6 had a single `new Child()` expression yet went through:

```text
new Child()
  └── Child()
      └── Child(String)
          └── Base()
```

This models the forwarding relationship (the order of **body execution** after forwarding calls looks opposite to the arrow order). A pointcut selecting constructor execution of `Base()` can match during creation of `Child`, even though caller source code only directly requested `Child()`.

If the goal is "one event per successfully initialized `Child` object", attaching the same advice to **every constructor execution** in the entire chain risks counting multiple times. If the goal is "measure the individual execution cost of each constructor", observing each constructor makes sense.

**Design according to the quantity to measure**, for example:

| Quantity | Observation boundary to consider |
|---|---|
| How many requests to create `Child` from a group of callers? | Constructor call at the corresponding call sites |
| How many times does `Child(String)` execute? | Constructor execution of `Child(String)` |
| How many `Child` instances are initialized successfully? | Appropriate initialization completion point, avoiding double-counting the constructor chain |
| How long does it take the caller to receive a ready object? | Well-defined boundary wrapping the entire creation process |
| Cost of a specific constructor? | Execution boundary of that constructor and the parts actually included in the measurement |

## 13. Incomplete `this` State and Risks of Advice During Object Creation

Advising a constructor is more delicate than observing a method running on an already-ready object.

### 13.1. Reading Fields Too Early

Right after allocation, instance fields have default values; field initializers and constructor bodies may not have run yet. `final` fields might not yet hold the values assigned in the constructor. If advice runs at an early point permitted by the mechanism and reads `this.id` as complete state, results can be wrong or cause errors.

### 13.2. Letting `this` Escape During Construction

An anti-pattern is publishing `this` from a constructor into callbacks, listeners, global collections, or another thread before initialization finishes. Other code can then observe the object in a half-built state.

Aspect advice running too early can also inadvertently cause `this` to "escape", for instance by pushing the object reference into an event system. Principle: publish an instance only when the contract allows it and the appropriate lifecycle stage has completed.

### 13.3. Calling Overridable Methods Inside a Constructor

When a constructor calls an overridable instance method, dispatch can reach a subclass override even while subclass state is still incomplete. If advice intercepts that call path, execution order becomes even more complex. Do not use advice as an excuse to invoke additional overridable methods on an object under construction.

### 13.4. Altering Construction Results

An around advice may have the ability to coordinate proceeding, replacing, or skipping the original operation in some models. However, constructors and new objects have language/runtime constraints: you cannot assume every transformation capability available in method advice applies to constructor advice.

Check carefully: does the tool support `around` on this join point kind, does it allow replacing the object, how is the return value defined, and is invoking the original part multiple times legal/contract-compliant? **Do not guess that around-constructor is always equivalent to around on a function returning an object.**

## 14. Exceptions, Resources, and the Difference Between "Exiting" and "Creating Successfully"

At least three cases must be distinguished:

1. **Failure before entering the target constructor:** argument evaluation or preparation logic can fail.
2. **Failure within the initialization chain:** superclass constructor, initializers, or the target constructor can throw an exception.
3. **Constructor completes, caller fails afterward:** the object may have been initialized while the larger business process still fails.

If a constructor opens a resource and then throws an exception, Java does not automatically turn an "after" advice into proper resource cleanup. Initialization code must still uphold its own safety guarantees, such as releasing opened resources when initialization fails. Well-behaved observation advice must avoid masking the original exception or throwing logging errors that distort the root cause.

**Common mistake:** treating a counter of "constructor executions started" as "usable objects". Count according to intent: creation requests, executions started, successful initializations, or objects published to the rest of the system each have distinct semantics.

## 15. Weaving and Interception Scope Limitations

AOP is not required to share one implementation architecture. Depending on the model:

- **Source/bytecode or compile-time weaving:** can recognize points that intermediary mechanisms based solely on method calls cannot intercept, within supported scope.
- **Load-time weaving:** can rewrite code during class loading if the runtime/tool supports it and relevant classes are processed within the right scope.
- **Runtime intermediary mechanisms:** typically observe only calls crossing the placed intermediary boundary; they do not automatically see every `new` expression.

Each technique has its own limitations and overhead. In Java, a dynamic proxy created with `java.lang.reflect.Proxy` **is a proxy for interface method calls**; by itself it does not intercept every `new` or add advice to constructor bodies. A factory or wrapper can centralize object creation calls, but that is **an intentional call boundary**, not an automatic constructor pointcut applied everywhere.

**Before claiming coverage, verify three layers:**

```text
Pointcut syntax/conditions
          ∩
Join point kinds supported by the tool
          ∩
Code scope / execution paths actually woven
          =
Set of join points where advice can trigger
```

A conceptually right pointcut whose join point kind is unsupported or whose call path is unwoven will not produce the expected behavior.

## 16. Some Advanced Scenarios

### 16.1. Creating Objects in Tight Loops

A pointcut applied to the constructor of a very frequently created object can make advice incur substantial overhead. This overhead includes condition evaluation, logging, string building, timing, or synchronizing statistics.

One strategy is selecting clearly meaningful objects to observe and using appropriate sampling. If exact counts of all creations are required, verify that measurement neither alters behavior nor overloads the program. Do not draw AOP performance conclusions from a benchmark that only runs `System.out.println`.

### 16.2. Nested Constructors and Indirect Object Creation

Constructor `Order()` may itself create an `Address()`, `LineItem()`, or other objects. If a broad pointcut selects every constructor, a single business object creation request can emit multiple advice events.

Clarify whether you want to count **root objects**, **all dependent instances**, or **constructor calls of a specific type**; avoid mixing them into the same metric.

### 16.3. Object Invariants

A constructor can ensure an object is never published if its data is invalid. A pointcut selecting a constructor to log conditions may be reasonable; however, advice must not break the contract that "an object only exists in a valid state after construction finishes".

Especially for invariants involving `final` fields, thread safety, and access control, avoid observing/modifying state at a point where the class has not finished initializing.

### 16.4. Factory Returning a Cached Object

```java
Order order = factory.getOrCreate("A-100");
```

One call to `getOrCreate` does not mean one constructor execution: the factory might return a cached instance. If the requirement is "count requests to obtain an object", a pointcut on the factory may make more sense. If the requirement is "count creations of new instances", the actual creation point is what matters.

### 16.5. Reflection and Special Creation Paths

An AOP tool might observe constructor execution invoked via reflection yet not see the same `new` call site as a source expression; or it might have other limits. With cloning and certain deserialization mechanisms, class constructor logic may not run like regular object creation. Therefore, a constructor pointcut must never be described as an absolute object counter without verifying all relevant creation paths.

## 17. Guide to Choosing the Right Join Point for Your Goal

| Requirement | What to select/measure | Notes |
|---|---|---|
| Record info about **requests** to create `Order` from a caller | Identified call site | Depends on which call sites are actually woven |
| Record activity of `Order(String)` | Constructor execution | Can capture eligible indirect call paths |
| Record one **successful `Order` initialization** event | Proper initialization completion | Avoid counting multiple constructors in one chain |
| Observe valid parameters | Condition on argument values at a boundary with data | Do not confuse parameter types with values; handle `null` |
| Measure total time for caller to receive object | Boundary wrapping enough of the creation expression | Clarify whether argument evaluation and initialization are inside the measurement |
| Catch initialization failures | Exception branch of the appropriate region | Early errors can happen before the target constructor |
| Observe all allocated instances | Runtime-appropriate allocation observation mechanism | Constructor pointcuts may miss special creation paths |

Choosing a join point kind should start from **the question to answer**, not from available advice names. Before implementing, state one clear sentence: "Am I observing a **call** or an **execution**, and what counts as **success**?"

## 18. Self-Check Exercises

### Exercise 1: Counting Constructor Executions

Consider the structure:

```java
class Parent {
    Parent() {}
}

class Child extends Parent {
    Child() {
        this(7);
    }

    Child(int value) {
        super();
    }
}
```

With `new Child()`, how many constructor bodies of these classes are executed?

**Answer:** three constructor bodies: `Parent()`, `Child(int)`, `Child()`, in their corresponding body-execution order. This is **one `Child` object creation**, not three independent objects.

### Exercise 2: Distinguishing Call Site and Execution Site

Two methods `checkout()` and `importBatch()` both call `new Order("A")`. If you want to attach behavior **only when the caller is `importBatch()`**, which join point description should be preferred if the AOP model supports it?

**Answer:** a constructor-call condition combined with the corresponding caller/call-site boundary. A pointcut saying only "constructor execution of `Order(String)`" does not distinguish the two call sites without adding context conditions.

### Exercise 3: Where Initialization Fails

If `new Order(loadCode())` fails because `loadCode()` throws an exception before returning, what is guaranteed to be true?

**Answer:** the `Order(String)` constructor did not execute because argument evaluation failed; advice attached only to that constructor execution cannot treat this as a constructor having started. At which stage an AOP mechanism can observe the failed call event depends on its specific semantics.

### Exercise 4: Verifying AOP Scope

A dynamic proxy for the `OrderService` interface intercepts `service.placeOrder()`, yet a new requirement asks to intercept every `new Order(...)`. Can we simply add a pointcut condition and guarantee the requirement is met?

**Answer:** no. First check whether the mechanism **supports constructor call/execution join points**; an interface method proxy does not automatically intercept `new`. You must pick an appropriate weaving technique, factory boundary, or lifecycle observation mechanism.

### Exercise 5: Counting Successful Creations

Given a `new Child()` expression with chain `Child() → Child(String) → Parent()`, if advice increments a counter at the start of *each constructor execution*, does the increment necessarily equal the number of `Child` objects initialized successfully?

**Answer:** no. One creation can have multiple constructor executions, and one of the initialization steps can throw an exception. A counter at execution start represents how many times selected constructors began executing, not how many instances completed initialization.

## 19. Takeaways

- **Constructor call** focuses on **where object creation is requested**; **constructor execution** focuses on **executing** a specific constructor; **object initialization** can be a separate scope if the model supports it.
- **One `new` expression does not mean only one constructor execution**, especially with `this(...)`, `super(...)`, and inheritance.
- A constructor body does not always cover the entire creation process; errors can occur during argument evaluation, in superclass constructors, or in initializers.
- "After exiting" advice and "after success" advice have different meanings. Starting once does not mean an object finished initializing.
- **Pointcuts are selection rules; advice is behavior; weaving determines how it is combined**, and support for constructor join points varies across AOP mechanisms.
- Do not assume a method-call proxy can intercept `new`; do not assume every object passes through regular constructors.
- When advising initialization, preserve valid order, original exceptions, and object invariants, and avoid publishing `this` prematurely.

A sustainable mindset is to specify exactly **whether you want to observe a creation request, each constructor execution, or an object that has completed initialization**. From that measurement goal, select the join point, pointcut, and advice handling suited to the specific AOP mechanism.