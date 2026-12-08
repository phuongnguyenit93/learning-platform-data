# Class Initialization, Object Initialization, and Execution Order in AOP

## 1. Why Is Initialization a Special Group of Join Points?

In Aspect-Oriented Programming (AOP), a **join point** is an identifiable point during execution where additional behavior (**advice**) can be applied according to a selection rule (**pointcut**). Beyond regular methods, class and object lifecycles create a notable group of join points: **class initialization**, **constructor call**, **constructor execution**, **object pre-initialization**, and **object initialization**.

The critical distinction is that **class initialization** happens over the lifecycle of a class loaded by a class loader, whereas **object initialization** happens per individual object. A class may initialize once and then produce millions of objects; therefore, advice at class initialization and advice around constructors differ dramatically in scope, frequency, object state, and risk.

Ask three questions before designing an initialization-related aspect:

1. **Do you need to observe a class becoming ready, or each creation of an object?**
2. **Do you need to intercept at the site calling the object creation, inside a constructor, or across the whole initialization phase?**
3. **At the moment advice runs, is the object's data valid yet, and can it be accessed safely?**

Join point names and pointcut selection capabilities depend on the AOP language/tool. Some bytecode weavers support many lifecycle points; a system that only intercepts methods via proxies may **not** provide join points at static initializers or constructors. This lesson presents the general AOP model, uses Java 17 as the foundation to understand execution order, and highlights limits when interpreting for a specific tool.

## 2. Four Things Often Confused as "Initialization"

Before discussing advice, accurately distinguish these Java runtime activities:

| Activity | Meaning | Scope | Same as running a constructor? |
|---|---|---|---|
| **Loading** | Finding/reading or creating the binary representation so the JVM has the class definition | Per class identity and class loader | No |
| **Linking** | Verifying, preparing, and optionally resolving symbolic references | Per class | No |
| **Class initialization** | Executing static field initializers and static initializer blocks of the class per language rules | Each time a class is initialized under its runtime identity | No |
| **Object creation and initialization** | Allocating the object, setting default values, running the constructor chain and instance initialization steps | Per individual object | Directly related |

**Loading does not automatically mean initialization.** A class can be loaded and prepared without yet running its static parts. Likewise, **class initialization does not create an instance**: calling a static method can cause class initialization without running any constructor.

Conversely, a **new SomeClass(...)** expression usually requires the relevant class to be initialized before the first object is created. Once that class has initialized, subsequent instance creations do not re-run the static part simply because a constructor is called again.

### 2.1. Class Identity in the JVM

From the JVM perspective, a class name alone is not enough to identify a runtime identity: **binary name + defining class loader** is the key factor. Two different class loaders can define two classes with the same name; each definition has its own initialization process. Thus, saying "a static initializer runs exactly once across the entire application" is imprecise in systems with multiple class loaders.

A stricter phrasing: a class is initialized according to JVM rules **once per class identity**; the JVM synchronizes so two arbitrary threads do not independently initialize the same class twice. Subsequent accesses after successful initialization use the initialized state.

## 3. Class Initialization: When Does It Happen and in What Order?

In Java, typical **active use** situations that trigger class initialization before proceeding include:

- Creating an instance of the class with **new**.
- Invoking a **static** method declared in the class.
- Assigning or reading a **static** field declared in the class, except certain compile-time constant accesses per language rules.
- Certain reflective operations or runtime mechanisms whose semantics require initializing the class.

When initializing a class, the JVM must initialize required superclasses first; in modern Java, superinterfaces declaring default methods can also be part of the required initialization chain. Afterward, **static field** initializers and **static initializer blocks** within each class run in **textual order of that class**, as they execute as part of initialization.

Example class:

~~~java
class Counter {
    static int first = announce("static field");
    static {
        announce("static block");
    }

    static int announce(String message) {
        System.out.println(message);
        return 1;
    }
}
~~~

This is an illustrative Java snippet, not a standalone program with **main**. Initializing **Counter** prints:

~~~text
static field
static block
~~~

Subsequent constructor calls on **Counter** do not re-run those two static lines. If no activity has occurred that actually triggers class initialization, merely mentioning a class name in source code does not guarantee those lines have run.

### 3.1. Difference Between "Loaded" and "Initialized"

The following Java 17 program shows that referencing a compile-time constant and loading a class do not require immediate initialization, whereas reading a non-constant static field triggers initialization.

Create file **LoadingVsInitializing.java**:

~~~java
public class LoadingVsInitializing {
    static class Marker {
        static final int CONSTANT = 7;
        static int value = init();

        static int init() {
            System.out.println("Marker initialized");
            return 9;
        }
    }

    public static void main(String[] args) throws ClassNotFoundException {
        System.out.println("constant=" + Marker.CONSTANT);

        Class.forName(
                Marker.class.getName(),
                false,
                Marker.class.getClassLoader());

        System.out.println("loaded without initialization");
        System.out.println("value=" + Marker.value);
        System.out.println("again=" + Marker.value);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 LoadingVsInitializing.java
java LoadingVsInitializing
~~~

Stdout:

~~~text
constant=7
loaded without initialization
Marker initialized
value=9
again=9
~~~

Point-by-point explanation:

1. **Marker.CONSTANT** is a constant variable whose value is known at compile time; in this example reading the constant does not force initialization of **Marker**.
2. **Class.forName(name, false, loader)** asks to locate/load the class via API, while the **false** flag explicitly specifies not initializing the class solely from this operation. Nor does the expression **Marker.class** force static initialization of **Marker** to run.
3. Reading **Marker.value** causes the class to initialize; **init()** runs and prints once.
4. The next read of **Marker.value** simply retrieves the already computed value 9.

Takeaway for AOP: if a pointcut targets **class initialization**, the corresponding advice must not be assumed to run merely when the class is named, when reflection only loads the class, or on every field read. It is tied to **the class-initialization event supported by the tool**, which occurs at a well-defined moment under JVM semantics.

## 4. Object Creation: From Allocation to Constructor Completion

For a standard Java object creation expression, visualize these stages:

1. **Evaluate the creation expression and arguments** according to Java evaluation rules; if argument evaluation fails, there may not even be an object to initialize.
2. **Ensure required classes are initialized** before actual use per JVM rules.
3. **Allocate memory for the instance**, with instance fields taking default values: 0 for numbers, false for boolean, null for references, etc.
4. **Run the constructor chain** via **this(...)** or **super(...)** calls; each level in the inheritance hierarchy performs its appropriate initialization steps.
5. **Initialize instance fields and initializer blocks** in the respective class in textual order at the language-defined point.
6. **Execute the constructor body** after the prerequisite steps; upon success, the caller receives a reference to the object built by that call.

The description above is a **pedagogical diagram**, not an instruction list or universal join point milestone for every weaver. When studying fine-grained ordering, rely on the language specification and the conventions of the specific AOP tool.

### 4.1. Difference Between Allocation and Successful Initialization

Having an allocated object does not mean all of its invariants hold. During constructor execution, many fields may still hold default values; the superclass may have partially run while the subclass has not yet run its own initializer blocks.

This is why advice running at a very early stage **must not freely access subclass state**, invoke overridable methods, or register an incomplete reference into a shared registry.

A method can dynamically dispatch to a subclass even while the superclass constructor is running. If an overridden method depends on a field initialized only later, results can be unexpected. Weaving does not eliminate these dispatch rules.

### 4.2. Constructor Chaining: `this(...)` Differs From `super(...)`

- **this(...)** delegates to another constructor in the same class. It does not create another object.
- **super(...)** invokes a superclass constructor while building the current object.
- A single **new Child()** can cause multiple constructors to execute due to the **this/super** chain, yet the result is **one Child instance**, aside from other allocations explicitly performed by code.

In Java 17, explicit **this(...)**/**super(...)** constructor calls appear at language-specified positions. When participating in an aspect-advised creation lifecycle, distinguish **the constructor called by the `new` expression** from constructors executed due to chaining.

## 5. Java 17 Example: Superclass, Subclass, Static, and Instance Order

The following program has two nested classes **Parent** and **Child**. Each class has a static field initializer, static block, instance field initializer, instance block, and constructor. The subclass has two constructors chained via **this("default")**.

Create file **InitializationOrderDemo.java**:

~~~java
public class InitializationOrderDemo {
    static int traceValue(String event, int value) {
        System.out.println(event);
        return value;
    }

    static void trace(String event) {
        System.out.println(event);
    }

    static class Parent {
        static int parentStatic = traceValue("Parent.static field", 1);
        static {
            trace("Parent.static block");
        }

        int parentField = traceValue("Parent.instance field", 2);
        {
            trace("Parent.instance block");
        }

        Parent() {
            trace("Parent.constructor");
        }
    }

    static class Child extends Parent {
        static int childStatic = traceValue("Child.static field", 3);
        static {
            trace("Child.static block");
        }

        int childField = traceValue("Child.instance field", 4);
        {
            trace("Child.instance block");
        }

        Child() {
            this("default");
            trace("Child.constructor no-args");
        }

        Child(String source) {
            super();
            trace("Child.constructor arg=" + source);
        }
    }

    public static void main(String[] args) {
        trace("main: begin");
        trace("main: first object");
        new Child();
        trace("main: second object");
        new Child("explicit");
        trace("main: end");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 InitializationOrderDemo.java
java InitializationOrderDemo
~~~

Exact stdout:

~~~text
main: begin
main: first object
Parent.static field
Parent.static block
Child.static field
Child.static block
Parent.instance field
Parent.instance block
Parent.constructor
Child.instance field
Child.instance block
Child.constructor arg=default
Child.constructor no-args
main: second object
Parent.instance field
Parent.instance block
Parent.constructor
Child.instance field
Child.instance block
Child.constructor arg=explicit
main: end
~~~

Explanation:

- Before creating the first **Child**, **Parent** initializes its static parts and then **Child** does. Within each class, static field initializers and static blocks run in declaration order.
- Creating **Child** invokes the constructor chain; **Parent**'s instance initialization runs before **Parent()**'s body, then **Child**'s instance initialization runs before **Child(String)**'s body.
- **Child()** delegates to **Child("default")**. When the parameterized constructor finishes, control returns to **Child()**'s body, so **Child.constructor no-args** appears after **Child.constructor arg=default**.
- On the second creation, static lines do not repeat; instance and constructor lines repeat because that is **a new object**.
- This output observes **pure Java initialization rules**, without any aspect applied yet. Adding advice can produce additional lines or side effects at certain stages, depending on the weaver and pointcuts.

Diagram of the first **new Child()**:

~~~text
main: first object
    ↓
Class initialization
    Parent: static field → static block
    Child:  static field → static block
    ↓
Object initialization
    Parent: instance field → instance block → Parent()
    Child:  instance field → instance block → Child(String)
    Child:  remaining body of Child()
    ↓
Return to caller
~~~

Second diagram:

~~~text
main: second object
    ↓
Already-completed static initializers do not re-run
    ↓
Parent instance initialization + Parent()
    ↓
Child instance initialization + Child(String)
    ↓
Return to caller
~~~

The **traceValue** logs merely make the progress visible; real ordering also depends on other code running inside initializers, constructors, and superclasses. Do not infer that class initializers across the entire program have a single global order regardless of threads and dependencies.

## 6. Join Point Kinds Related to Initialization

The most important point of this lesson is that **each join point kind describes a different moment**. In AOP models supporting fine-grained lifecycle points, you may encounter the following groups.

| Join point kind | What does it target? | Point of view | Object state |
|---|---|---|---|
| **Class/static initialization** | Execution of class-level initializers | Class being initialized | Not tied to a specific target instance |
| **Constructor call** | A creation call on the caller side | Boundary where a new object is requested | May observe the reference only after the creation call succeeds |
| **Constructor execution** | Execution of a specific constructor | Inside the selected constructor | Object may not have completed all subclass steps |
| **Object pre-initialization** | Span before a class's instance initialization in the construction chain | Object lifecycle prior to that class's initialization phase | Instance fields must not be assumed valid |
| **Object initialization** | Phase running a class's instance initialization during the constructor chain | Object lifecycle | State evolves progressively; invariants may not all hold at every point |
| **Field set/get** | Assignment/read operation on a field, if supported by the model | Field access site | Not identical to the whole constructor/initialization event |

**Availability depends on the tool.** An AOP model that only intercepts interface calls typically lacks all of the join points above. Some detailed languages/weavers also distinguish a **constructor call** from an object-creation expression versus **this/super** calls within a constructor chain. Do not infer that every constructor chaining step emits another constructor-call join point just like **new**.

### 6.1. Constructor Call: Who Is Requesting the Object?

This is the view from caller code, such as:

~~~java
Child value = new Child();
~~~

A pointcut targeting constructor calls can observe **the site requesting the object**, arguments at the call boundary, and the resulting reference when the call succeeds, if the AOP language provides those capabilities.

When there are multiple **new Child()** sites, a pointcut selecting call sites may cover only certain callers or a specific code region. Intercepting a single factory has a similar viewpoint: it observes calls through the factory, but does not automatically guarantee observing **new** written directly elsewhere.

**Caution:** a constructor call is neither a static initialization event nor the whole activity inside the constructor. Do not describe it as "the constructor method preparing to run at the constructor body" while ignoring the caller side.

### 6.2. Constructor Execution: Which Constructor Actually Runs?

A constructor-execution point focuses on the constructor being executed. In a **Child() → Child(String) → Parent()** chain, multiple constructor bodies can execute on **the same object**.

If advice counts every constructor execution as a new object, the count can be inflated erroneously. Counting **constructor execution passes** does not necessarily equal **created instances**.

On the other hand, advice tied to execution must know the exact point the tool defines as "execution starts": some models do not treat **this/super** steps the same way as the constructor body. When full lifecycle tracking is needed, selecting plain constructor execution alone may not suffice.

### 6.3. Object Pre-Initialization and Object Initialization

These two concepts must be understood as **lifecycle phases**, not synonyms for constructor call.

A detailed model like AspectJ distinguishes:

- **Pre-initialization:** the span before a class's instance initialization runs, tied to starting the constructor chain and progressing up to the superclass.
- **Initialization:** the phase initializing a class during object creation, covering instance initializers and the corresponding constructor path after the appropriate superclass has been handled.

These descriptions depend on the formal definition of each AOP language; in concrete examples, the scope of one join point may enclose other join points. If a tool only supports method execution, you cannot obtain these points merely by renaming a pointcut.

**Do not treat an absolute advice order** like "pre-initialization → initialization → constructor execution" as universal across every tool or constructor chain. Verify nesting order, advice precedence, and tool-defined scopes.

### 6.4. Static Initialization Is a Class Join Point, Not an Object Join Point

During class initialization, no object may have been created yet. Therefore, advice at this point cannot assume **this** of a target object is available to read instance fields.

A weaver allowing interception of static initializers can identify the class being initialized; however, that event itself does not repeat on every **new**. Placing audit logic for "every created order" on the order class's static initialization will be wrong in scale by design.

## 7. Reading Pointcut and Advice Models at Different Points

Suppose we want to observe class **Child** and its instance creations. Below is **tool-independent AOP pseudocode**, not Java code to compile:

~~~text
aspect ConstructionTrace
    pointcut classReadyStage =
        static-initialization of Child

    pointcut callerCreatesChild =
        constructor-call Child(...)

    pointcut constructorsRunning =
        constructor-execution Child(...)

    before classReadyStage:
        report("initializing Child type")

    before callerCreatesChild:
        report("caller requests Child")

    after-returning callerCreatesChild:
        report("caller received Child")

    before constructorsRunning:
        report("a Child constructor executes")
end
~~~

Logical meaning:

- **static-initialization of Child** targets initializing the `Child` type. If the class was already initialized earlier, creating another object later does not emit another class-initialization event.
- **constructor-call Child(...)** observes the caller boundary requesting `Child`; it does not imply observing every **this/super** call in the exact same way.
- **constructor-execution Child(...)** can observe each executed constructor, including constructors in the chain per the model's rules.
- **after-returning constructor-call** runs only when the observed caller creation completes normally; if a constructor throws an exception, no new reference is returned along that path.

This pseudocode **does not predict the exact line order** without specifying weave points, constructor-chain handling, and advice precedence. Its safety lies in separating each point's role; in a real system, verify ordering with a small program under the specific weaver setup.

### 7.1. Counting Objects in the Right Place

Problem: each successfully created instance must increment a counter exactly once.

- A counter attached to **static initialization** increments only with class initializations, not objects.
- A counter attached to **every constructor execution** risks counting **this(...)** steps or multiple constructors belonging to the same object.
- A counter attached to **constructor call from selected sites** can count successes at those caller boundaries, yet may miss creations outside pointcut scope.
- An observation point attached to **object initialization completion** supported by the AOP language may be better suited; you must still verify what "once" means across class/superclass boundaries and selection rules.

Counting **live objects currently in memory** is a different problem altogether: "successfully created" does not mean "still alive", and lifetime/GC tracking cannot be inferred solely from constructor advice.

## 8. Advice Order vs. Java Initialization Order

Keep two rule layers separate:

1. **Underlying language rules:** superclass runs before subclass instance parts; static initialization has its own sequence; constructor chaining follows Java rules.
2. **AOP model rules:** which join points the pointcut selects, where advice is woven, and with what precedence advice runs before/after/around.

Measurement at a constructor call may begin before a constructor execution join point runs; yet relative ordering with class initialization, argument evaluation, or other advice must be verified in the corresponding tool. A weaver can create nested structures, so logs often look like:

~~~text
before of a call boundary
    before/near selected execution point
        original initialization behavior
    after selected execution point
after of a call boundary
~~~

This is a **conceptual diagram**, not universal stdout across all AOP systems.

### 8.1. "After" Advice Has Multiple Semantics

Do not use a single word "after" for every state without distinguishing:

| Behavior kind | When does it make sense? | Risk if misunderstood |
|---|---|---|
| **Before** | Before the join point as defined by the model | Object may not yet be valid |
| **After returning** | Join point terminates via normal path | Easy to confuse with "business transaction committed" |
| **After throwing** | Join point terminates with an exception | Must know which boundary's throwable is seen |
| **After/finally** | When leaving the join point per supported semantics, whether success or error | May log "created" even when constructor failed |
| **Around** | Wraps and may coordinate the join point | Can skip, repeat, or alter object construction semantics |

A callback running upon exiting a constructor does not prove the entire object creation finished if outer constructors in the chain still have to run. If the goal is "object completed construction", choose **the right boundary** and test constructor-chaining cases.

### 8.2. Ordering Across Multiple Aspects Must Not Be Inferred From File Names

Suppose both **ValidationTrace** and **ConstructionMetric** match a constructor. If both pieces of advice have side effects, their execution order can alter logs, metrics, and even outcomes if one advice throws an exception.

There is no universal rule that "whichever file compiles first runs advice first". Precedence/order is part of tool semantics and configuration. When guarantees are required, declare valid ordering per tool rules and write tests verifying expected behavior.

## 9. Diagram Comparing Three Distinct Observations on One `new` Operation

Consider a caller:

~~~java
Child child = new Child();
~~~

Conceptual observation points can be placed at three scopes:

~~~text
CALLER
   │
   ├─ A. constructor-call boundary (if supported by the mechanism)
   │       │
   │       ├─ Class initialization, if the class is not yet initialized
   │       │
   │       └─ Allocation and constructor chain of one object
   │               ├─ B. pre-initialization / initialization
   │               │       of classes in the chain
   │               └─ C. constructor-execution
   │                       of executed constructors
   │
   └─ Caller receives Child reference on success
~~~

**The diagram only shows observation scopes and does not mandate that A always precedes static initializers in every join point representation.** A weaver may define boundaries and execution points in its own order consistent with its specific semantics.

From a design perspective:

- A lets you attach behavior by **where an object is requested**.
- B lets you observe the **initialization lifecycle** at object/class level.
- C lets you attach behavior by **which constructor is executed**.

If the policy aims to guarantee "every object of type X is validly initialized", intercepting a few callers may not suffice. If the policy aims to record "which caller requested object creation", observing the constructor body may lack the desired caller context.

## 10. Special Case: Constructor Failure

A constructor can throw an exception before completing. When that happens:

- No successfully constructed reference is returned from the **new** expression to the caller.
- Some initializers or superclass/subclass constructors may have partially executed and caused side effects.
- Finally-style advice at points already entered may still run, depending on the join point and cut points.
- **After-returning** advice at a boundary that did not complete normally should not be treated as recording successful creation.

Suppose the business requirement logs "successfully created" in after-finally advice. If the constructor throws an error, that event becomes false data. Use success conditions and an appropriate observation point—typically the boundary **returning a successfully initialized object** as supported by the mechanism.

Conversely, to collect a metric of "how many attempts to create an object, including failures", recording on the caller side prior to creation or in before advice can make sense, provided it genuinely covers the intended attempts.

Do not use a single counter for "started creation", "constructor ran", and "object finished creating". Those three metrics measure three different events.

## 11. Special Case: Class Initialization Failure

A static field initializer or static block can throw an error. In Java, initialization failures follow specific propagation and class-state rules; for example, a non-Error exception thrown during static initialization can be wrapped in **ExceptionInInitializerError**; subsequent uses of a class marked erroneous can encounter **NoClassDefFoundError**.

From an AOP standpoint:

- Advice around a static initializer **must not assume the class always initializes successfully**.
- An advisor or advice **touching the very class that has not finished initializing** can create circular dependencies or observe unstable state.
- Distinguish weaver/agent errors, errors in the original static initializer, and errors caused by added advice.
- If advice records metrics, use labels indicating **started**, **succeeded**, or **failed**, instead of an ambiguous "initialized" label.

Unlike an instance constructor failure, a class initialization failure can affect **future uses of that same class definition**. That is why advice in class initialization should have as few side effects and cross-class lifecycle dependencies as possible.

## 12. Safety of Advice During Initialization

Initialization is sensitive because the target may be in an unstable state. Consider the following before attaching advice:

### 12.1. Do Not Leak an Incomplete Object

If a constructor or advice publishes **this** into a public registry, callback, executor, or listener before initialization finishes, other code can observe fields at default values or unestablished invariants. This phenomenon is commonly called **this escape**.

Telemetry/logging advice should avoid passing object references across threads or invoking external code while the object is half-built. If you only need the type, constructor signature, or timing, prefer low-risk metadata rather than reading full object state.

### 12.2. Do Not Rely on Method Overrides Inside Constructors

When a superclass constructor invokes an overridable method, Java can dispatch to a subclass override even while subclass instance fields are uninitialized. Advice at constructor execution that calls another overridable method can create a similarly fragile call path.

Do not use such a call to "verify the object is ready" while the target is still incomplete.

### 12.3. Control Reentrancy

Advice may create new objects, log, initialize helpers, or load other classes. Those actions can re-match the same pointcut and cause nested advice execution.

For example, an aspect monitoring **all constructors** whose own logger also creates objects can trigger far more join points than expected unless observation infrastructure is excluded or properly bounded.

### 12.4. Thread Safety

Class initialization has JVM synchronization; however, **your advice must still follow synchronization policies for any state it shares**. When multiple objects are created concurrently on multiple threads, constructor advice can run concurrently. A shared counter incremented non-atomically can be wrong.

If a count metric is needed, use an appropriate thread-safe structure and define clearly whether the event counts before, after, or on success.

### 12.5. Tool Stability

Static initialization and constructors appear across many infrastructure libraries, including logging/tracing libraries themselves. An overly broad pointcut easily triggers cascading effects, heavy startup cost, or instrumentation loops.

Choose an explicit set of types, test along real startup paths, and check compatibility between the weaving mechanism, class loaders, and the class forms supported by the tool.

## 13. Limitations When Using Only Proxies or Factories

A typical proxy works by receiving **method calls** through an intermediary object. With constructors, the issue is that **the object must be created before a proxy instance for it exists** under many common proxy designs.

A factory interception point:

~~~java
interface Factory<T> {
    T create();
}

static <T> T observeCreation(Factory<T> factory) {
    System.out.println("factory: before");
    try {
        return factory.create();
    } finally {
        System.out.println("factory: after");
    }
}
~~~

This is an **illustrative code snippet**, not a standalone Java program. Callers can invoke **observeCreation(() -> new Child())** to wrap one object creation path. That call logs begin/end of the **factory boundary**; it does not prove static initializers, constructor execution, or object pre-initialization were woven.

Limitations to remember:

1. If code creates an object **directly** with `new` without going through the factory, a factory interceptor does not observe that path.
2. A factory may return an existing or pooled object; one factory call does not necessarily equal one object allocation/initialization.
3. If class initialization occurred before the factory was called, timing measured at the factory excludes that prior class initialization.
4. Intercepting a custom-named **init()** method does not mean intercepting Java's object-initialization semantics.
5. With bytecode weaving that truly has constructor/static-initialization join points, the point set can differ, yet weaver compatibility and execution paths must still be verified.

This is the fundamental difference between **intercepting an object-creation API** and **intervening in language-level initialization semantics**.

## 14. Which Concern Belongs at Which Stage?

| Need | Observation point to consider | Rationale and conditions |
|---|---|---|
| Measure class initialization cost | Class/static initialization join point if supported | Counts per class lifecycle; do not infer object counts |
| Measure instance creation time through a public API | Constructor-call boundary or factory if covering the right callers | Tied to requests; can capture when reference is received |
| Track which constructors run | Constructor execution | Distinguishes overloads/chaining; do not assume one execution per object |
| Validate state after successful instance creation | Initialization completion boundary per supported model | Avoid reading state too early |
| Collect metrics including failed creation attempts | Before at request boundary + appropriate failure advice | Separate attempted/succeeded/failed |
| Enforce domain rules as an object takes shape | Constructor, factory, or explicit collaborator | Invariant rules should be explicit in domain design |
| Automatically trace many parts of a program | Appropriate pointcuts on weaver-supported join points | Verify coverage, order, and reentrancy avoidance |

AOP is most useful when a concern genuinely cuts across many places, has a stable selection scope, and is verifiable. Moving all business initialization logic into aspects can make an object appear complete in source code while actually depending on hidden advice, making testing harder.

## 15. Procedure for Verifying Execution Order When Using AOP

Start from a verified pure-Java example. Once you have a specific weaver, add an aspect with a **very narrow** scope—such as a single class and a single constructor—and follow these steps:

1. **Record baseline:** save stdout/assertions of the Java program before weaving. Clearly identify first creation, second creation, **this(...)** cases, and superclass behavior.
2. **Specify each pointcut:** choose the right group among static initialization, constructor call, constructor execution, or initialization; note explicitly whether the tool supports it.
3. **Add one advice at a time:** re-run and identify where the advice output appears in the trace.
4. **Test constructor chaining:** compare event counts against instance counts and invoked constructor bodies.
5. **Test failure paths:** force constructors or initializers to fail in dedicated test cases; confirm after-returning/after-throwing/finally semantics.
6. **Test multiple aspects:** add intentional precedence; verify both order and outcomes.
7. **Test out-of-scope paths:** create objects via other callers or other factories/proxies to uncover unobserved paths.
8. **Check side effects:** ensure advice does not leak objects early, double-increment metrics, throw new errors, or alter unintended functionality.

With compile-time or load-time weaving, only run tests against the exact artifact and JVM/configuration with the weaver active. Manually calling an aspect method in a unit test **does not prove** advice was applied at actual join points.

### 15.1. Minimum Test Matrix

| Scenario | Expectation to write as an assertion |
|---|---|
| First active use of the class | Static initialization within expected scope and count |
| Second instance creation | Static does not re-run; instance initialization runs |
| Constructor with **this(...)** | Do not confuse multiple constructor executions with new objects |
| Superclass constructor | Superclass parts precede subclass instance parts per Java |
| Constructor throws exception | No false "created successfully" event recorded |
| Caller outside pointcut | Does not trigger out-of-scope advice |
| Two aspects both apply | Stable ordering and correct outcomes |
| Multiple threads creating objects concurrently | Metrics and shared state remain thread-safe |
| Different class loader | Correctly understands class identity and independent initialization lifecycle |

## 16. Applied Questions

**Question 1.** A static-initializer probe recorded 1 event, while 300 instances were created. Is something broken?

**Answer:** Not necessarily. Static initialization measures class lifecycle, while constructor/object initialization tracks instance creations. Different counts are right when metrics are defined differently.

**Question 2.** **new Child()** forwards to **this("default")** and **super()**. If we instrument the three related constructor executions, were three objects created?

**Answer:** No. Multiple constructors execute while constructing the same instance; distinguish constructor execution counts from allocated object counts.

**Question 3.** Does calling **Class.forName(typeName, false, loader)** guarantee the static block has run?

**Answer:** No; the **false** parameter asks not to trigger initialization solely due to this operation.

**Question 4.** A before-constructor advice reads all subclass fields and sends **this** to another thread. What is the risk?

**Answer:** Fields may still have default/invalid values; the object escapes construction, allowing another thread to observe incomplete state.

**Question 5.** You want to count how many times callers request object creation via a factory. Should you intercept static initialization or the factory boundary?

**Answer:** The factory boundary; also remember a factory call may return an existing object rather than allocating a new one. Metric names must reflect the actual measured event.

**Question 6.** A constructor-call pointcut logs nothing when objects are created elsewhere. Does this prove the weaver is broken?

**Answer:** Not yet. The pointcut may cover only a subset of callers, or the execution path may bypass the interception mechanism. Check selection scope and the specific weaving mechanism.

**Question 7.** Does reading a **static final int** that is a compile-time constant always initialize the declaring class?

**Answer:** No. Java's constant variable rules allow the value to be used without initializing the class.

## 17. Summary Diagram for the Entire Lesson

~~~text
CLASS LIFECYCLE
    load ──► link ──► initialize class (static field/block)
                             │
                             │ usually before the first new
                             ▼
OBJECT LIFECYCLE
    request object ──► allocate, default values
                             │
                             ▼
                  super / this constructor chain
                             │
                             ▼
                  instance initializer + constructor body
                             │
                             ▼
                     object created successfully
                             │
                             ▼
                     caller receives reference
~~~

**AOP can observe different milestones in the diagram above** if the tool supports them: static initialization at the class level, constructor call on the caller side, constructor execution on the callee side, and pre-initialization/initialization phases in the instance lifecycle. There is no single "initialization" point representing every event.

To implement correctly, specify **which event to observe, which join point kind the pointcut selects, how far the weaver actually supports it, when advice runs, what state the object holds, and which side effects are allowed**. Original Java ordering is the baseline for evaluating post-weaving results; claims about advice ordering must be verified against the AOP mechanism in use.

## Reference Materials

- [Java Language Specification, Java SE 17, Chapter 12 — Execution](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html): distinguishes loading, linking, class initialization, and object creation.
- [AspectJ Programming Guide — Join Points](https://eclipse.dev/aspectj/doc/released/progguide/semantics-joinPoints.html): an example AOP model explicitly defining constructor call/execution, static initialization, pre-initialization, and initialization; do not extrapolate all those capabilities to every AOP tool.