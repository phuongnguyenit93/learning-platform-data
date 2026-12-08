# Field Reads and Writes When Supported by the AOP Model

An object usually stores state in **fields** and exposes access to state through **properties** or methods. Some Aspect-Oriented Programming (AOP) models allow selecting **field read** and **field write** points as join points. In those models, an aspect can execute additional behavior right around retrieving or assigning a value—for example, logging access, observing state changes, or checking a technical policy.

The key takeaway of this lesson: **not every AOP mechanism supports field read/write join points**. A mechanism that only wraps method calls can monitor `getScore()` and `setScore(...)`, yet will not automatically monitor `object.score` or `object.score = ...`. We must distinguish join point kinds, actual execution paths, and aspect combination mechanisms (weaving).

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish fields, properties, getters/setters, and **read/write events** at the language level.
- Identify when a read or write operation is treated as a join point by an AOP model.
- Explain how pointcuts select **field get** or **field set** and how advice can run before, after, or around the selected operation.
- Recognize the difference between intercepting **direct field access** and intercepting **accessor method calls**.
- Understand the role of compile-time, binary, and load-time weaving in intervening on field-access bytecode.
- Avoid common mistakes involving missed join points, duplicate interception, advice recursion, state invariants, performance, and concurrency.
- Test a read/write monitoring policy without accidentally altering business outcomes.

## 2. Distinguishing Fields, Properties, and Access Operations

In Java, a **field** is a variable declared in a class or object:

```java
class Device {
    int temperature;
}
```

Where accessible, the expression `device.temperature` reads the field; the statement `device.temperature = 25` writes the field. This is **direct field access**.

An object can also guard its state through methods:

```java
class Device {
    private int temperature;

    public int getTemperature() {
        return temperature;
    }

    public void setTemperature(int value) {
        if (value < -50 || value > 150) {
            throw new IllegalArgumentException("Out of range");
        }
        temperature = value;
    }
}
```

There are two layers of meaning here:

1. Callers invoke `device.getTemperature()` or `device.setTemperature(25)`: these are **method calls**.
2. Inside the methods, the JVM executes instructions reading or writing `temperature`: these are **field accesses**.

An AOP model capable of selecting **method execution/method call** join points can observe the first layer. A model supporting **field get/field set** can observe the second layer. Both layers can appear in a single call; if aspects are applied to both simultaneously, events may be recorded twice unless the design accounts for it.

### 2.1. A "Property" Does Not Necessarily Correspond to One Field

The term *property* often describes a logical characteristic of an object. In Java, a property can be represented via naming-convention getters/setters without necessarily having a field of the same name:

```java
class Rectangle {
    private final int width;
    private final int height;

    Rectangle(int width, int height) {
        this.width = width;
        this.height = height;
    }

    public int getArea() {
        return width * height;
    }
}
```

`getArea()` provides a property derived from two fields. There is no `area` field for a pointcut to select on reading `area`. Likewise, a setter might update multiple fields, emit events, or reject the write. Intercepting getter/setter calls and intercepting field read/write bytecode therefore **cannot be substituted mechanically for each other**.

### 2.2. Reading and Writing Are Two Different Behaviors

| Case | Example | Observed behavior |
| --- | --- | --- |
| Field read | `int x = device.temperature;` | Retrieves the field's current value |
| Field write | `device.temperature = 25;` | Stores a new value into the field |
| Getter call | `int x = device.getTemperature();` | Runs the method, which may include one or more field reads |
| Setter call | `device.setTemperature(25);` | Runs the method, which may validate, transform, and then write the field |
| Computed property read | `rectangle.getArea();` | Runs calculation logic, without requiring a matching field |

In Java, an expression that both reads and writes like `counter.value++` usually needs to **read the current value and then write the new value**. If the model and corresponding transformation points support both, a single source statement can produce **more than one join point**. Do not count events by counting lines of code.

## 3. Read/Write Points in an AOP Model

### 3.1. Join Point: A Point That Can Be Advised

A **join point** is an execution point recognized by the AOP model that allows attaching additional behavior. For a mechanism supporting field access, it may include:

- **Field get:** the point where code is retrieving a value from a field.
- **Field set:** the point where code is assigning a value to a field.
- Other point kinds, if supported by the technology, such as method execution, object creation, and exception handling.

Do not infer that a technology supporting field get automatically supports every form of state-read observation. For instance, a reflection call, a native operation, access via a special method, or an execution path outside the transformation scope may follow different rules. **The set of join points is determined by the AOP mechanism and weaving approach**, not just by Java syntax.

### 3.2. Pointcut: Selecting Which Operations

A **pointcut** is a rule for selecting join points. For field access, a pointcut can be based on:

- Field name, data type, declaring class, and class/package scope;
- Static or instance fields, if the model distinguishes them;
- Read or write operation;
- Execution-path context, the accessed object, or dynamic conditions supported by the mechanism;
- Exclusion rules for the aspect's own code and parts that need no observation.

An overly broad pointcut like "every access to every field" can generate huge advice volume and easily observe internal library state. An overly narrow pointcut can miss important write paths. It is better to specify clearly **which fields**, **which operations**, and **at which boundaries** a policy is truly needed.

### 3.3. Advice: Behavior to Combine

**Advice** is behavior executed at the selected point, for example:

| Advice kind | When applied to read/write | Points to note |
| --- | --- | --- |
| Before | Records an impending read or impending write | For writes, "about to write" does not prove the assignment succeeded |
| After returning | Records that the operation completed normally | Reflects only the success outcome, not every error branch |
| After throwing | Tracks exceptions related to the access point | Simple field accesses have fewer error paths than business methods |
| After / finally | Cleans up measurement context across branches | Exact semantics depend on the advice model |
| Around | Can coordinate the read/write operation or its result | Risks blocking the operation, altering values, repeating execution, or causing errors |

Some technologies support only a subset of advice kinds per join point type or impose constraints on return/argument types. Do not assume every advice is valid on every field.

### 3.4. Weaving: Turning Rules Into Actual Behavior

A pointcut and advice specification does not magically cause every read/write in the program to be monitored. **Weaving** combines the aspect into the program so that at supported points, the extra behavior runs in the right place.

Some tools transform source or bytecode at compile time or post-compile; some allow transformation before the JVM defines classes; some only organize call interceptors around objects. These choices directly affect whether field get/set operations are observable.

## 4. When Field Get/Set Are Join Points, What Happens?

Suppose a program has:

```java
class Meter {
    int reading;
}

Meter meter = new Meter();
meter.reading = 42;
int current = meter.reading;
```

This is an **illustrative code snippet**, not a standalone runnable file.

If the tool can intervene on field access and the pointcut selects `Meter.reading`, the rule can be understood conceptually as:

```text
meter.reading = 42
         |
         v
[Does pointcut select field set of Meter.reading?]
         |
        Yes
         |
         v
[Before-write advice, if any]
         |
         v
[Operation writing value 42]
         |
         v
[After-write advice, if any]

int current = meter.reading
                   |
                   v
[Does pointcut select field get of Meter.reading?]
                   |
                  Yes
                   |
                   v
[Before-read advice, if any]
                   |
                   v
[Operation retrieving value]
                   |
                   v
[After-read advice, if any]
```

A bytecode transformation layer can insert instructions serving advice right around the corresponding field-access instructions. That differs from requiring all callers to write `audit(...)` manually.

### 4.1. Field Read and the Observed Value

Once a read has produced a result, **after returning** can help observe the returned value *if the technology supports binding the result into advice*. However, that value is not necessarily the "latest value system-wide" in a multithreaded environment; visibility depends on the memory model.

If **around advice** is permitted to replace the result of a read, the program can observe a value different from what is actually stored. That is a change capable of affecting business rules and invariants, no longer pure observation.

### 4.2. Field Write and Before/After State

Before writing, advice may see information about the field, object, or value about to be written **if the join point and mechanism support passing that data**. However:

- The intended value is not guaranteed to become the stored value: the operation may be blocked, fail, or be transformed;
- Re-reading the field to look up the old value can trigger **another read join point**, leading to duplicate logging or infinite recursion unless excluded;
- In concurrent environments, reading the "old value" at one moment and comparing it with the "new value" at another **does not guarantee the two values form an atomic state transition**;
- Advice running after a write does not automatically turn the operation into a rollbackable transaction.

If you need an event meaning "state transitioned cleanly from A to B", identify the atomic update operation or business boundary producing that event. Observing a raw field set alone does not provide that full guarantee.

### 4.3. The Same State Can Have Multiple Access Paths

A private field may be written in a constructor, setter, internal method, or via a special access mechanism. Which cases produce join points and are actually woven must be verified.

For instance:

```java
class Account {
    private int balance;

    Account(int openingBalance) {
        this.balance = openingBalance;
    }

    void deposit(int amount) {
        this.balance += amount;
    }

    int balance() {
        return this.balance;
    }
}
```

Above, `deposit` typically involves both reading and writing `balance`; the constructor involves a write; `balance()` involves a read. If the weaver selects field get/set operations and has authority to transform the corresponding code, multiple join points can exist. If the mechanism only observes calls to `deposit()` or `balance()`, those are **method join points**, with different coverage.

## 5. Distinguishing Two Technical Approaches: Field Weaving vs. Getter/Setter Proxies

| Criterion | Field get/set weaving (when supported) | Intercepting getter/setter via proxy/interceptor |
| --- | --- | --- |
| Selected point | Read/write operations on a field in code that can be transformed | Method calls such as `getValue()` or `setValue(...)` |
| Caller accessing field directly | Can be intercepted if that bytecode path was woven and is supported | Does not go through getter/setter, so unobserved by a getter/setter proxy |
| Self-invocation within the object | Internal field access can be intercepted when the code containing the access is transformed | Calls via `this` usually bypass an outer proxy |
| Computed getter | Without a corresponding backing field, no field get exists to select | Can still observe the getter call |
| Technical scope | Usually requires code/bytecode weaving within supported scope | Can be organized dynamically via proxy objects or interceptor chains |
| Semantics | Observes a specific storage access | Observes an operation defined by the object's API |
| Common risks | Too many join points, performance, recursion, missed untransformed access paths | Bypassed call paths, proxy identity differences, setter not writing just one field |

**Do not equate** "method `getX()` was called" with "field `x` was read". A getter can return a constant, compute a value, read a cache, call another service, or throw an error; a setter can reject an assignment or update multiple fields.

### 5.1. A Fundamental Limitation of JDK Dynamic Proxy

In Java, a standard JDK dynamic proxy receives calls **through interface methods**. It does not automatically intercept `obj.field`, `obj.field = value`, constructors, or all internal behavior of the target class.

Therefore, an example using only a proxy for getters/setters **is not proof of weaving field get/set join points**. We can learn how to separate observation behavior using a proxy, but we must accurately interpret which behavioral layer is being observed.

## 6. Runnable Java 17 Example: Observing Access Through Getters/Setters

This example uses a JDK dynamic proxy to illustrate one approach to **tracking property access via method APIs**. The real data still lives in `Score`, while the wrapper merely records activity. The example requires no libraries beyond the JDK.

Save to file `PropertyAccessDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class PropertyAccessDemo {
    interface ScorePort {
        int getScore();
        void setScore(int next);
    }

    static final class Score implements ScorePort {
        private int score = 10;

        @Override
        public int getScore() {
            return score;
        }

        @Override
        public void setScore(int next) {
            if (next < 0) {
                throw new IllegalArgumentException("Score must be non-negative");
            }
            score = next;
        }
    }

    static Object invoke(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static ScorePort observe(ScorePort target) {
        return (ScorePort) Proxy.newProxyInstance(
                ScorePort.class.getClassLoader(),
                new Class<?>[] { ScorePort.class },
                (proxy, method, args) -> {
                    String name = method.getName();
                    boolean reading = name.equals("getScore");
                    boolean writing = name.equals("setScore");

                    if (reading) {
                        System.out.println("[READ] begin");
                    }
                    if (writing) {
                        System.out.println("[WRITE] requested=" + args[0]);
                    }

                    try {
                        Object result = invoke(method, target, args);
                        if (reading) {
                            System.out.println("[READ] ok");
                        }
                        if (writing) {
                            System.out.println("[WRITE] ok");
                        }
                        return result;
                    } catch (Throwable ex) {
                        if (writing) {
                            System.out.println("[WRITE] rejected");
                        }
                        throw ex;
                    }
                });
    }

    public static void main(String[] args) {
        Score real = new Score();
        ScorePort observed = observe(real);

        System.out.println("Initial score: " + observed.getScore());
        observed.setScore(12);
        System.out.println("New score: " + observed.getScore());

        try {
            observed.setScore(-1);
        } catch (IllegalArgumentException ex) {
            System.out.println("Error: " + ex.getMessage());
        }

        System.out.println("Direct read: " + real.getScore());
    }
}
```

Compile and run with Java 17 or newer:

```bash
javac PropertyAccessDemo.java
java PropertyAccessDemo
```

Output:

```text
[READ] begin
[READ] ok
Initial score: 10
[WRITE] requested=12
[WRITE] ok
[READ] begin
[READ] ok
New score: 12
[WRITE] requested=-1
[WRITE] rejected
Error: Score must be non-negative
Direct read: 12
```

**Exact explanation of the mechanism:**

1. `Score` owns the state and **business invariant**: score must not be negative. The proxy does not alter this rule.
2. `observe(real)` creates a proxy object. Callers using `observed` pass through logging logic before and after getter/setter calls.
3. `method.invoke(...)` uses reflection to forward the call to the real object. `InvocationTargetException` is unwrapped to preserve the `IllegalArgumentException` thrown by `Score.setScore`.
4. The failed write prints `[WRITE] rejected`, and the error still reaches the caller. The value inside `Score` remains `12`; the final direct read shows this.
5. `real.getScore()` calls the target object directly and bypasses the proxy, so it **does not emit** `[READ]` lines. This is the proxy's interception boundary, not a bug in the example.
6. Here simple pointcuts are simulated by method names; the example **does not directly intercept reads/writes of the `score` field**.

In real applications, logging every property value can expose sensitive data. Information such as passwords, tokens, personal data, or secret keys must be excluded or masked according to an appropriate policy.

## 7. Example of a Model With Field Join Points: AspectJ Syntax for Comparison

To see **a technology that actually expresses field read/write points**, we can look at AspectJ aspect syntax as a concrete example. The `get(...)` and `set(...)` syntax in this section belongs to **AspectJ's join point model**; it is not standard Java syntax and does not imply every AOP system supports it.

Target class code, file `FieldDemo.java`:

```java
public class FieldDemo {
    public int score;

    public static void main(String[] args) {
        FieldDemo example = new FieldDemo();
        example.score = 7;
        System.out.println("Score=" + example.score);
    }
}
```

Aspect, file `ScoreFieldAspect.aj`:

```java
public aspect ScoreFieldAspect {
    before(): set(int FieldDemo.score) {
        System.out.println("[FIELD] set");
    }

    before(): get(int FieldDemo.score) {
        System.out.println("[FIELD] get");
    }
}
```

These are **two files for a compatible AspectJ compiler/weaver**, not a program where `ScoreFieldAspect.aj` can be compiled with ordinary `javac`. If the aspect is woven into the corresponding operations in `FieldDemo.main`, the output is:

```text
[FIELD] set
[FIELD] get
Score=7
```

If you only compile and run `FieldDemo.java` with plain Java without the weaving step, the output is simply:

```text
Score=7
```

Point to observe: `example.score = 7` is a **direct field write**, and `example.score` in the print expression is a **direct field read**. In this example, selecting them relies on the field type and declaring class, not getter/setter names. `public` is used to keep the example short, **not as a recommendation to expose object state publicly** in normal design.

### 7.1. What Conditions Are Needed for Field Weaving to Take Effect?

- A weaver that actually understands and supports `get`/`set` join point kinds;
- Supplying both the aspect and the code containing the access operations to the proper weaving pipeline;
- The access point being recognized by the tool and not excluded by configuration;
- The woven artifact or classes actually being what runs.

Do not attribute the `[FIELD]...` output to default Java/JVM behavior: it is **the aspect mechanism** that produces this extra behavior.

### 7.2. What Must Not Be Inferred From the Example?

The example does not prove that every reflection call, `VarHandle`, native operation, or access generated by external libraries emits the same join points. Nor does it prove that every weaver has permission to modify every class, module, or bytecode segment.

Some weaving mechanisms can intercept field read/write instructions inside woven bytecode; a mechanism that only wraps methods will not gain that capability automatically. **Interception scope must be verified along the actual execution path of the chosen tool.**

## 8. Which Concerns Should This Be Applied To?

Not every property read/write carries the same meaning. Choosing AOP makes sense when a **cross-cutting policy** needs to apply consistently across many points, while invariants and business rules retain clear ownership.

| Need | What advice can do when supported | Limits to maintain |
| --- | --- | --- |
| Count reads of a group of fields for performance analysis | Increment a counter on each observed field get | Do not infer physical memory/JIT reads or every access path |
| Audit access to sensitive state | Log operation type and minimal context | Do not log secret values; enforce authorization at trusted boundaries |
| Diagnose state changes | Record traces at field set | Does not guarantee a committed transaction or confirmed business event |
| Enforce a technical policy across many setters | Intercept setter calls within selected scope | Do not replace domain invariants or miss other write paths |
| Measure access frequency | Record counts, class/field, time intervals | Avoid heavy overhead and duplicate observation |
| Collect operational events | Emit technical telemetry from supported points | Protect reliability and avoid failing the main operation because of logging |

### 8.1. Distinguishing Domain Validation From Technical Observation

For example, "balance must not be negative" is an invariant that belongs in the owner of the data, transaction, or appropriate domain boundary. Putting this check **only in field-set advice** can be insufficient if there are write paths outside weaving scope, especially when data also changes in a database or external system.

Conversely, counting accesses for operational monitoring is a natural candidate for a cross-cutting behavior, provided cost and exact point selection are controlled.

### 8.2. Recording a Field Set Does Not Equal a Business Event

A business event "order transitioned to paid" normally requires order identity, payment amount, transaction status, confirmation timestamp, and reliable event publication. A field might be assigned several times while constructing, restoring, or copying an object. Thus a memory-level `set(status)` is not necessarily a **completed state-transition event**.

To emit accurate business events, originate from the domain operation or a trusted transaction boundary, using aspects only for suitable infrastructure concerns if needed.

## 9. Advanced Cases and Subtle Limitations

### 9.1. Reading/Writing `final` Fields, Immutability, and Initialization

A `final` field follows specific language assignment and initialization rules. An observation aspect should not assume it can **alter an immutable write** or modify the field after object construction. Even if a tool reports it can select a write point during initialization, authority to change the outcome remains constrained by Java semantics and the weaver's capabilities.

For immutable objects, values are typically set once and thereafter only read; logging every read can incur heavy cost without adding new business insight.

### 9.2. `static` Fields, Shared State, and Event Volume

A `static` field belongs to the class, not to individual instances. If a pointcut also selects `static` accesses, the join point context may have no specific receiver object. Advice should not assume `this` or a target object is always present.

A field read inside a large loop can also trigger **a very large number of advice executions**. If each invocation performs synchronous logging or network calls, the monitoring policy itself can visibly alter performance.

### 9.3. Concurrency, `volatile`, and the Java Memory Model

A field access observed by advice does not automatically change the atomicity or memory-visibility rules of the underlying read/write. With a normal field, other threads may not see updates as expected if the program lacks proper synchronization relationships. With `volatile`, Java defines specific visibility and ordering guarantees, yet **`count++` is still not an atomic increment** merely because the field is `volatile`.

Advice attempting to "read old then write new" across two moments does not automatically lock other threads; the measurements may fail to form a consistent snapshot of state. When concurrent invariants are needed, use appropriate constructs such as locks, atomic operations, or transaction coordination depending on the problem domain.

### 9.4. Advice Reading/Writing the Same Field

Consider advice on every read of `x` that inside the advice reads `x` again to log it. If the inner operation also matches the pointcut and is woven, the advice can recursively invoke itself.

Preventive measures include:

- Excluding code inside the aspect itself or monitoring infrastructure from the pointcut, as supported by the language;
- Selecting a narrow set of fields and avoiding accessing them inside the advice;
- Using reentrancy guards when truly needed and designing scope cleanly per thread/task;
- Reading only join point info supplied by the mechanism instead of re-reading the field multiple times.

Reentrancy guards also require care with multithreading and asynchronous code. A single shared global flag is not a safe solution for all situations.

### 9.5. Two Aspects on the Same Point

One access can match both a timing aspect and an auditing aspect. If aspect A wraps B, the result typically has the structure **A(B(access))**; changing the order can change the observation point and error handling. Do not assume order is determined by file names or declaration order.

For purely observational advice, preserve the read result, written value, and exceptions. If an around advice genuinely alters a value, document the change explicitly and check its impact on other advice.

### 9.6. Reflection, `VarHandle`, Native Access, and Out-of-Scope Access Paths

Access paths outside direct field syntax can occur through special APIs. A weaver operating on **bytecode points in transformed code** does not necessarily see operations happening in library code, the JVM, or native code. Depending on the tool, some of those paths may be interceptable, but **do not assume so** just because the field name matches.

When a policy is a critical safety condition, inventory all paths that can touch the state and test bypass cases. If they cannot all be controlled, use a different enforcement boundary.

### 9.7. Compiler/JIT Effects and Measurement Scope

Source code can be compiled into specific bytecode instructions; the JVM can optimize during execution. Advice adding observable behavior can change optimizations and overhead. Counting advice invocations on field join points **is not equivalent to measuring RAM or CPU cache access counts**.

Do not use get/set advice counts as hardware-level performance metrics. For performance analysis, design experiments and use measurement tools fit for purpose.

## 10. Testing That Read/Write Interception Is Effective

A field get/set policy must be tested with **code that actually executes the access operations** and under the exact weaving configuration. Seeing the pointcut declared is not enough.

| Test case | What to verify |
| --- | --- |
| Selected field write | Write advice runs the exact expected number of times at the right moment |
| Selected field read | Read advice runs the exact expected number of times without unexpectedly altering the result |
| Field outside pointcut | No out-of-scope advice is triggered |
| Getter with multiple field reads | Distinguish getter call count from field get count |
| Setter rejecting input | Does not report "write succeeded" when the setter fails |
| Writes in constructor/internal paths | Observe the exact scope supported by the weaving mechanism |
| Proxy calls vs. proxy bypass | Understand which points are only method interception |
| Concurrent read/write | No mixed context, no false promises of atomicity |
| Advice self-referencing field | No infinite loop or abnormal count spikes |
| Running with a different artifact or missing weaving | Detect when the policy is not applied |

### 10.1. Diagnostic Workflow When Events Are Missing

1. **Classify the operation:** is this a field get/set or a getter/setter call?
2. **Check the join point model:** does the tool support the operation kind under consideration?
3. **Check the pointcut:** do field name, type, declaring location, dynamic conditions, and exclusions actually match?
4. **Check weaving scope:** was the code performing the access compiled/transformed/loaded through the proper pipeline?
5. **Check call paths:** is a proxy bypassed, is the read in an unwoven class, or is a special access API used?
6. **Check multiple aspects:** is there duplicate logging, early blocking, or an exception inside advice?
7. **Check outcomes:** are counts, post-write values, exceptions, and business-function effects accurate?

### 10.2. Distinguishing Observation From Control

If the goal is **diagnostics**, missing a group of accesses can skew metrics. If the goal is **access control**, missing a single access path can be far more serious: an advice layer that does not cover all write paths should not be treated as the sole protection boundary.

Accordingly, choose an AOP model based on required scope and reliability, not merely on how convenient the pointcut syntax looks.

## 11. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating every getter as a field get | Misunderstands join point counts and locations | Separate method invocation from storage access |
| Assuming a proxy intercepts `obj.field` | Direct paths go unobserved | Choose a mechanism that truly supports field access or change the access API |
| Logging "changed" right before a field set | Can report an event that failed | Distinguish write intent, write execution, and business confirmation |
| Using a pointcut matching all fields | Excessive event volume, data leakage | Limit fields/domains and exclude sensitive data |
| Advice re-reading the monitored field | Recursion, duplicate logs, stack overflow | Narrow pointcut scope or exclude advice code |
| Treating field set as an atomic transaction | Reports wrong state transitions under concurrent load | Place consistency at the owner of the invariant |
| Using advice to alter read results without domain review | Callers see unexpected values | Change results only under explicit contract; prefer preserving values for observation |
| Not testing special access paths | Missed events or bypassed checks | Inventory and test supported execution paths |
| Inferring capability from aspect names | Misunderstands the tool's model | Verify real join points, weaving stage, and artifacts |

## 12. Practice Exercises With Answers

### Exercise 1: Counting Join Points

Given the snippet:

```java
class Box {
    int value;
}

Box box = new Box();
box.value = 3;
box.value++;
System.out.println(box.value);
```

If **the model supports field get/set** and all of the access code above is woven, how many `value` access points are observed under standard bytecode intuition?

**Answer hint:** `box.value = 3` produces one field set. `box.value++` needs to read the old value and then write the incremented value, so it typically produces one field get and one field set. Printing `box.value` has one field get. Total: **2 reads, 2 writes**. This analyzes Java code under standard cases and proper weaving; it does not guarantee every tool/runtime produces the same event count if join point scopes differ.

### Exercise 2: Distinguishing Property and Field

A class declares `private int price`, while `getPrice()` returns `price + tax`. Is a pointcut selecting **getter calls** equivalent to a pointcut selecting **reads of field `price`**?

**Answer:** No. The getter returns price plus tax, whereas the field holds the base price; a getter may read multiple fields or perform calculations. The two pointcuts have different scopes and observed data.

### Exercise 3: Proxy Scenario

A program uses a proxy to log whenever `setStatus(...)` is called. Method `resetInternal()` on the target object directly assigns `this.status = "NEW"`. Why is no setter log seen?

**Answer:** Because the code writes the field directly inside the class without calling the setter through the proxy. A proxy monitoring setter calls does not automatically monitor field assignment instructions; only a mechanism with real field join points and properly scoped weaving can observe this path.

### Exercise 4: Business Event

A system emits an "Order delivered" event from advice whenever the `status` field is written as `DELIVERED`. Can this be taken as proof that the order was delivered successfully?

**Answer:** Not enough. In-memory state can be transient, restored from old data, or modified inside an unsuccessful operation. Business events must be determined at a boundary with appropriate consistency and confirmation.

### Exercise 5: Concurrency

Two threads simultaneously modify a `counter` field; advice reads the "before value" and "after value" to log. Does this guarantee each log entry represents a single unique state transition?

**Answer:** No. The two reads in advice can interleave with changes from the other thread. You must design an atomic update operation or proper synchronization if an exact before–after pair is required.

## 13. Takeaways

- Some AOP models treat **field read (get)** and **field write (set)** as join points; many other mechanisms only intercept **method calls**.
- **Field access** differs from **getter/setter invocation**; a logical property may not even have a corresponding field.
- Pointcuts identify **the exact read/write locations**, advice defines **the accompanying behavior**, and weaving makes that behavior take effect at genuinely supported points.
- Monitoring field set **does not automatically guarantee** business invariants, transactions, atomicity, access control, or confirmed domain events.
- To use this mechanism safely, check **weaving scope, bypass paths, advice recursion, concurrency, sensitive data, and measurement overhead**.
- When read/write points are not supported by the technology, use method boundaries or an explicit suitable design instead of assuming the AOP system automatically sees every state access.