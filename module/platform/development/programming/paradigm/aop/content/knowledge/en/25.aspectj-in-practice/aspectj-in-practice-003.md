# `execution`, `call`, and `within` Expressions in AspectJ Pointcuts

## 1. Three Different Questions About a Method Call

In Aspect-Oriented Programming (**AOP**), an **aspect** encapsulates a concern that cuts across components; **advice** is the logic attached at **join points** selected by a **pointcut**. AspectJ is a Java implementation of AOP, providing a pointcut language with multiple join point kinds and expressions to select them.

Three key pointcut designators:

- **`execution(MethodPattern)`**: selects the **execution point** of a matching method; asks "which method is starting to run?".
- **`call(MethodPattern)`**: selects the **call site** of a matching method; asks "where is a call to that method originating?".
- **`within(TypePattern)`**: filters by the **lexical location in source code/enclosing declaring type** of the join point; asks "which type is the join point located inside?".

The biggest distinction is that **execution focuses on the callee**, **call focuses on the call site**, and **within focuses on the enclosing location of the join point**, without by itself defining whether it is a call or an execution.

Hypothetical example:

~~~java
class Task {
    void run() {
        System.out.println("running");
    }
}

class Client {
    void start(Task task) {
        task.run();
    }
}
~~~

For a call `task.run()` from `Client.start()`:

~~~text
Client.start()  -- call(Task.run()) -->  Task.run() body
        ^                                    ^
        |                                    |
    call join point                     execution join point
    belongs to Client                   belongs to Task

within(Client): true at the call site inside Client
within(Task): true at the execution join point of Task.run
~~~

A normal invocation can lead to both `call` and `execution` join points, **if both locations fall within the woven scope**. This does not mean every invocation is guaranteed to observe both: supported join point kinds, pointcuts, weaving scope, native/reflective calls, and dispatch paths all affect the set of points appearing in a running program.

## 2. Syntax Foundations: Signature Patterns and Type Patterns

AspectJ has its own expression language. The syntax examples below use **code-style AspectJ**, where `aspect` and pointcuts can be declared using `execution(...)`, `call(...)`, and `within(...)`.

Common method signature patterns:

~~~aspectj
execution(public * demo.services.OrderService.submit(..))
call(* demo.services.OrderService.submit(..))
~~~

Reading the patterns above:

| Component | Meaning |
| --- | --- |
| `public` | Modifier constraint; can be omitted to avoid restricting by that modifier |
| First `*` | Any return type |
| `demo.services.OrderService` | Declaring type of the selected method |
| `submit` | Method name |
| `(..)` | Any number and types of parameters |
| `(String)` | Exactly one `String` parameter |
| `(String, ..)` | First parameter is `String`, optionally followed by more parameters |
| `demo.services..*` in a type pattern | Types in that package and its subpackages per type pattern rules |
| `+` after a type pattern | That type and matching subtypes |

Some illustrative expressions:

~~~aspectj
// Every public method of a class, any parameters.
execution(public * demo.services.OrderService.*(..))

// Every method named save returning void and taking exactly one String.
execution(void demo.services.OrderService.save(String))

// Calls to methods named log on a class.
call(* demo.telemetry.AuditLogger.log(..))

// Method execution points whose declaring types belong to the services area.
execution(* demo.services..*.*(..))

// Join points lexically located inside types belonging to the application area.
within(demo.application..*)
~~~

**Note:** `execution` and `call` require a **method pattern**; `within` requires a **type pattern**. Do not write `within(* demo.Service.run(..))`, as that is a method pattern, not a type pattern. Conversely, `execution(demo.services..*)` is not a complete method execution pattern.

The syntax `*`, `..`, and `+` carries position-dependent meaning. For example, `..` inside a parameter list represents multiple parameters, whereas `..` in a type/package pattern relates to package/type hierarchy. Do not assume they have the exact same meaning in every context.

## 3. `execution(...)`: The Execution Point Inside the Target Method

The expression:

~~~aspectj
pointcut selectedExecution():
    execution(void demo.WorkUnit.run(String));
~~~

selects the corresponding method-execution join point when `WorkUnit.run(String)` executes, provided the appropriate method body has been woven under the deployment mechanism.

Typical timeline:

~~~text
caller prepares arguments
caller invokes WorkUnit.run(...)
    [execution advice before / around entry]
    WorkUnit.run(...) body
    [execution advice after / around exit]
caller continues
~~~

`execution` is appropriate when the goal is to **wrap the callee's behavior**. If a method is called from many places, a single execution advice on the method body can observe the corresponding executions without enumerating each caller.

Common uses:

- Measuring the actual execution duration of a business method.
- Checking conditions at the entry boundary of execution.
- Attaching context for a single operation.
- Recording exceptions thrown synchronously by the method body.
- Enforcing technical policies described around the method execution lifecycle.

However, the "method execution" point is still a **synchronous-call boundary**: if a method only returns an incomplete future, `execution` does not automatically wait for the asynchronous task to finish.

### 3.1. Multiple Callers, One Execution Pointcut

~~~text
CallerA -> WorkUnit.run()
CallerB -> WorkUnit.run()
Worker  -> WorkUnit.run()
                  |
                  v
         execution(WorkUnit.run)
~~~

One execution pointcut can apply to all executions within the woven scope, whereas a call pointcut placed only on one set of call sites sees only calls from that set.

### 3.2. Returning vs. Throwing Exceptions

`before()` advice at `execution` runs at the start of an execution. `after() returning` and `after() throwing` advice can distinguish normal returns from synchronous throws according to advice semantics. `around()` can wrap `proceed` and modify behavior if designed to do so.

Do not equate `run()` returning a `CompletionStage` with the successful completion state of the work represented by that stage.

### 3.3. Class Patterns and Inheritance

If actual types use inheritance or interfaces, you must examine the executed method signature, declaring type, and overridden methods. For example, a pointcut for `execution(* demo.Base.work(..))` should not be treated as a promise to cover every implementation of `work` on every type just because the objects share a subtype relationship.

When you want to match subtypes, use an appropriate type pattern (e.g., `Base+`) and then **verify against real classes**, especially with overrides, generic bridge methods, and methods with similar signatures.

## 4. `call(...)`: The Call Site on the Caller Side

The expression:

~~~aspectj
pointcut selectedCall():
    call(void demo.WorkUnit.run(String));
~~~

selects join points occurring at **the code site calling** a method with a matching signature. `call` advice can run before control transfers to the callee.

Timeline:

~~~text
Caller:
    create/evaluate receiver, arguments
    [call advice before]
    invoke target method
        [execution advice before if present]
        run method body
        [execution advice after if present]
    [call advice after]
    caller continues
~~~

The timing of receiver and argument evaluation is also part of Java language semantics. Do not assume `before() : call(...)` runs before every expression constructing arguments; it runs at the call join point after the values required for the call have been prepared in Java evaluation order.

`call` is especially useful when the goal is to **observe specific callers** or the very act of crossing a dependency boundary, such as "every call site in the input layer calling a dangerous API."

Example:

~~~aspectj
before():
    call(* demo.remote.RemoteClient.request(..))
    && within(demo.application..*) {
    System.out.println("outgoing request from application code");
}
~~~

The pointcut above selects call join points to `RemoteClient.request` whose **call sites lie inside types belonging to `demo.application` or its subpackages**. It does not automatically select every method of RemoteClient, nor does it select call sites located in other packages.

### 4.1. Same Callee, Multiple Call Sites

~~~text
ClientA.run() --- call site A ---+
                                 +--> Worker.perform()
ClientB.run() --- call site B ---+
Internal.tick() - call site C ---+
~~~

`call(Worker.perform)` can select woven sites A, B, and C. Adding `&& within(ClientA)` narrows it to site A. An execution pointcut for Worker.perform is a **different kind of point** at Worker's execution.

### 4.2. Weaving Scope on the Caller Is Crucial

If only the callee class is woven, a `call` advice located in unwoven caller code may not run. Conversely, `execution` advice on a woven callee can still run when an out-of-scope caller invokes it.

This matters with third-party libraries, separate classloaders, dynamically loaded code, multi-artifact environments, or when weaving only a designated set of classes. **Without an instrumented call join point at the call site, call advice cannot appear there.**

### 4.3. Reflective or Indirect Calls

If code calls `java.lang.reflect.Method.invoke(...)`, the call join point at the source site may be `Method.invoke`, not a direct call written like `service.work()`. Meanwhile, a woven execution join point on `work()` can still observe the method execution when reflection triggers it.

This is a difference in join point kind, **not a claim that reflection always evades AOP**. You must check the runtime, method kinds, and weaving mechanism in use.

## 5. `within(...)`: Filtering by Lexical Location, Not Runtime Receiver

The expression:

~~~aspectj
within(demo.WorkUnit)
~~~

selects join points **located lexically inside code declared in type `demo.WorkUnit`**, per the type pattern. It does not mean "any arbitrary call to a WorkUnit object."

Example:

~~~java
class WorkUnit {
    void run() {
        // run body is inside WorkUnit
    }

    void localCall() {
        run(); // this call site is also inside WorkUnit
    }
}

class Client {
    void invoke(WorkUnit unit) {
        unit.run(); // this call site is inside Client
    }
}
~~~

Comparison table:

| Join point | `within(WorkUnit)` | `within(Client)` | Reason |
| --- | --- | --- | --- |
| `execution(WorkUnit.run)` | Yes | No | Execution is declared in WorkUnit |
| `call(WorkUnit.run)` from WorkUnit.localCall | Yes | No | Call site is inside WorkUnit |
| `call(WorkUnit.run)` from Client.invoke | No | Yes | Call site is inside Client |
| `execution(Client.invoke)` | No | Yes | Execution is declared in Client |

**Remember:** `within` describes the **type containing the join point**, not the runtime type of the receiver or the object being invoked.

A very common point of confusion:

~~~aspectj
call(void demo.WorkUnit.run(..))
&& within(demo.Client)
~~~

reads accurately as "calls to WorkUnit.run **written in Client's code**." It does **not** mean "method WorkUnit.run declared in Client," nor does it select all executions of WorkUnit.run.

Conversely:

~~~aspectj
execution(void demo.WorkUnit.run(..))
&& within(demo.WorkUnit)
~~~

usually matches the declaring location of WorkUnit.run, yet `within` here does not turn it into a call pointcut. When only method execution on a specific type is needed, using `execution` alone is usually clearer.

### 5.1. `within` Alone Does Not Select Only Methods

An expression `within(SomeType)` by itself restricts the **enclosing location** of join point kinds supported by AspectJ. It can match many kinds of join points appearing in that type, not just method `call` or `execution`. Thus, to avoid advice "applying to everything inside the class," combine it:

~~~aspectj
execution(* demo.WorkUnit.*(..))
&& within(demo.WorkUnit)
~~~

or:

~~~aspectj
call(* demo.RemoteApi.*(..))
&& within(demo.application..*)
~~~

The first condition identifies the **kind and signature of the pointcut**, and the second restricts the code location containing that point.

### 5.2. Do Not Confuse `within` with `withincode`, `this`, or `target`

Other keywords answer different questions:

| Pointcut designator | Selects by |
| --- | --- |
| `within(TypePattern)` | Lexical type enclosing the join point |
| `withincode(MethodPattern)` | Code belonging to the body of a matching method/constructor |
| `this(TypeOrId)` | The `this` object at the join point per each join point kind's semantics |
| `target(TypeOrId)` | The target object of the join point per each join point kind's semantics |
| `args(TypeOrId, ..)` | Arguments at the join point |
| `execution(MethodPattern)` | Method execution |
| `call(MethodPattern)` | Method call site |

For example, `within(Client)` does not require the receiver of the call to be Client; caller code may call a WorkUnit or RemoteApi object. If you want to constrain the receiver by runtime type, consider `target(...)` and the join point kind instead of substituting `within`.

## 6. Complete Example: Three Designators Producing Different Results

The example below can be compiled with the **AspectJ compiler (`ajc`)** and run on Java 17 if the environment has an AspectJ release supporting the JDK in use. It uses **code-style AspectJ**; `aspect` syntax lives in a `.aj` file and cannot be compiled with `javac` alone.

Create the structure:

~~~text
demo/
  Demo.java
  WorkUnit.java
  TraceAspect.aj
~~~

### 6.1. File `demo/WorkUnit.java`

~~~java
package demo;

public class WorkUnit {
    public void run(String message) {
        System.out.println("BODY " + message);
    }

    public void self() {
        run("internal");
    }
}
~~~

### 6.2. File `demo/Demo.java`

~~~java
package demo;

public class Demo {
    public static void main(String[] args) {
        WorkUnit unit = new WorkUnit();
        unit.run("external");
        unit.self();
    }
}
~~~

### 6.3. File `demo/TraceAspect.aj`

~~~aspectj
package demo;

public aspect TraceAspect {
    // At the call site inside Demo.
    before():
        call(void demo.WorkUnit.run(String))
        && within(demo.Demo) {
        System.out.println("CALL from Demo");
    }

    // At the call site inside WorkUnit.self().
    before():
        call(void demo.WorkUnit.run(String))
        && within(demo.WorkUnit) {
        System.out.println("CALL from WorkUnit");
    }

    // At method execution, regardless of caller.
    before():
        execution(void demo.WorkUnit.run(String)) {
        System.out.println("EXEC WorkUnit.run");
    }
}
~~~

In this example, each call site to `run` matches **exactly one** `call` advice thanks to the two mutually exclusive `within` conditions. The `execution` advice is on a different join point kind. Therefore, the print order does not depend on guessing precedence among multiple advice at the same join point.

### 6.4. Compile and Run

Environment prerequisites:

- JDK 17+ and `java` available in PATH.
- The `ajc` tool (AspectJ compiler) from an AspectJ release compatible with the JDK.
- `aspectjrt.jar` on the runtime classpath if the AspectJ installation requires it (usually in the `lib` folder of the AspectJ distribution).

From the **parent directory of `demo`**, run the following commands on a Unix-like environment. The variable `ASPECTJ_HOME` is the path to the actual AspectJ installation on the machine and must be configured beforehand:

~~~bash
# ASPECTJ_HOME already points to the AspectJ installation directory.
mkdir -p out
ajc -17 -d out demo/WorkUnit.java demo/Demo.java demo/TraceAspect.aj
java -cp "out:$ASPECTJ_HOME/lib/aspectjrt.jar" demo.Demo
~~~

On Windows, the classpath separator is `;` instead of `:`; depending on installation, the location of `aspectjrt.jar` may vary. If the compiler tool does not support the `-17` flag, use an AspectJ release supporting the appropriate language level; the Java example above also uses no features beyond Java 17.

Stdout:

~~~text
CALL from Demo
EXEC WorkUnit.run
BODY external
CALL from WorkUnit
EXEC WorkUnit.run
BODY internal
~~~

**Why exactly those lines?**

1. `Demo.main` calls `unit.run("external")`. The call site is in type Demo: `call(...) && within(Demo)` matches and prints `CALL from Demo`.
2. Control enters method `WorkUnit.run`: `execution(...)` matches and prints `EXEC WorkUnit.run`.
3. The method body runs and prints `BODY external`.
4. Next, `Demo.main` calls `unit.self()`; the `call(run)` expression does not match the `self()` call because the method name differs.
5. Inside `WorkUnit.self`, the expression `run("internal")` creates a call site lexically inside WorkUnit: the second advice prints `CALL from WorkUnit`.
6. The `WorkUnit.run` body executes again, printing `EXEC WorkUnit.run`, then `BODY internal`.

If weaving is omitted from **`Demo`**, the `call && within(Demo)` advice no longer has a chance to intercept Demo's call site. If weaving is omitted from **`WorkUnit`**, both the call site inside `self()` and the execution of `run()` may go uninstrumented. That is why the example compiles/weaves **all three files together**.

### 6.5. Why Not Use `javac` for `.aj`?

`javac` understands regular Java but does not process `aspect` declarations or code-style AspectJ weaving logic. `ajc` compiles the necessary AspectJ and Java files and performs weaving as configured. In a project using load-time weaving, preparation and runtime workflows differ; in that case you must verify which classes are loaded/woven and not blindly apply the compilation command above as a universal recipe for all environments.

## 7. Pointcut Selection Matrix: Observing Caller or Callee?

| Need | Illustrative Expression | Reason |
| --- | --- | --- |
| Track every execution of `WorkUnit.run` | `execution(void demo.WorkUnit.run(String))` | Hooks onto the target method body |
| Track call sites calling `WorkUnit.run` | `call(void demo.WorkUnit.run(String))` | Hooks onto the point issuing the call |
| Track only callers inside `demo.ui` | `call(* demo.WorkUnit.run(..)) && within(demo.ui..*)` | Restricts where the call is written |
| Instrument only code in `demo.services` | `within(demo.services..*)` plus specific join point condition | Restricts enclosing location |
| Select execution of all approved services | `execution(* demo.services..*Service.*(..))` | Restricts method execution by type/name |
| Select call sites inside one specific method | `call(* demo.RemoteApi.*(..)) && withincode(* demo.Client.submit(..))` | Narrower than restricting by entire type |
| Select executions declared in a specific type | `execution(* demo.WorkUnit.*(..)) && within(demo.WorkUnit)` | Combines signature and enclosing location |
| Trace calls to a library class when only allowed to weave caller | `call(* demo.RemoteApi.*(..))` at woven call sites | Call-site advice does not require instrumenting library body, if call site is in scope |
| Protect a sensitive operation from many entry points | Consider execution at the trust boundary, with coverage checks | Intercepting at callee is usually better than relying solely on one caller set |

These are analysis templates, not guarantees that every expression will match in any build. You must verify actual type/method patterns, weaving scope, and control flow.

## 8. Choosing Between `call` and `execution` for Observability

### 8.1. Measurement Results Can Differ

Suppose target method `calculate` is fast, while the caller spends time computing complex arguments before calling. Advice at a call join point and advice at an execution join point do not automatically include all of that argument-preparation time.

- **`execution`** observes execution of the target method body.
- **`call`** observes activity around the call at a woven call site, including entering/exiting the call per AOP semantics.
- To measure an **end-to-end operation** including queuing, retries, or asynchronous completion, a broader contract-defined boundary is needed.

Measurements of "call duration" and "execution duration" can differ due to different advice layers, dispatch/bridges, wrappers, errors, thread scheduling, or observation scope. Do not assign them the same metric name.

### 8.2. Callers with Many Call Sites

If a method is called from 20 different places:

- `execution` at the callee usually provides centralized instrumentation.
- `call` can help distinguish call locations, especially when combined with `within` or `withincode`.
- Tracing every call site increases instrumentation points and overhead; keep it scoped to the goal.

### 8.3. Bytecode-Only Libraries

Sometimes developers cannot or do not want to weave library code. If a controlled caller is woven, `call` on the caller can observe calls from that caller into the library API without altering the library method body. However, other unwoven callers remain outside scope.

Conversely, if the library contains the method execution and is not woven, `execution` advice cannot magically appear inside the library body. Decisions must be grounded in actual build/load-time intervention capabilities in the real environment.

## 9. `within` Only Says "Where the Code Is," Not "Who Is Running"

Suppose:

~~~java
class Processor {
    void delegate(ExternalService service) {
        service.send();
    }
}
~~~

The join point `call(ExternalService.send)` is lexically inside `Processor.delegate`. Thus:

~~~aspectj
call(* demo.ExternalService.send(..)) && within(demo.Processor)
~~~

can match that call site. Even though the receiver is `ExternalService`, `within(ExternalService)` does **not** match a call site sitting inside Processor.

For method execution `ExternalService.send`, the reverse holds: execution lies in the type declaring the corresponding method. Using `within(Processor)` does not turn ExternalService's execution into a join point inside Processor just because Processor is the caller.

Questions to ask yourself:

1. Am I selecting **call** or **execution**?
2. Which **class's code** does that join point live in?
3. Does receiver/target type relate to `within`? (Usually not; that is `target`'s role when appropriate.)
4. Are there other call sites created in other types/packages?
5. If code is refactored into a helper class, does the `within` expression change the matched set?

That last point is very practical: moving a call line from `Client` to `Helper` can stop a `call && within(Client)` advice from running, even when external business behavior stays identical.

## 10. Pointcut Composition with Logical Operators

The three designators can be combined using:

- `&&`: both conditions are true at the **same join point**.
- `||`: either condition is true.
- `!`: excludes a condition.
- Parentheses `(...)` to group and control expression precedence.

Example:

~~~aspectj
pointcut observedCalls():
    call(* demo.RemoteClient.request(..))
    && within(demo.application..*)
    && !within(demo.telemetry..*);
~~~

Another expression:

~~~aspectj
pointcut observedMethods():
    execution(public * demo.services..*.*(..))
    && !within(demo.services.internal..*);
~~~

In general, `execution(...) && call(...)` typically **selects no normal method join point**, because method execution and method call are two **different join point kinds**. Do not use `&&` to mean "first call and then execution" on the same point.

To track both kinds, use `||` when appropriate:

~~~aspectj
pointcut bothKinds():
    call(void demo.WorkUnit.run(String))
    || execution(void demo.WorkUnit.run(String));
~~~

However, advice for `bothKinds()` can fire **twice for one fully woven invocation**: once at the call site and once at execution. If you only want one "operation started" event, this can cause double counting. Define the point kind and metric unit clearly.

### 10.1. Operator Precedence and Readability

For complex expressions, use parentheses:

~~~aspectj
(
    call(* demo.Api.read(..))
    || call(* demo.Api.write(..))
)
&& within(demo.clients..*)
~~~

Parentheses make it explicit that `within` applies to **both call groups**. Dropping parentheses and misunderstanding operator precedence can cause the pointcut to select more call sites than intended.

### 10.2. Named Pointcuts

An expression used in multiple places should have a meaningful name:

~~~aspectj
pointcut businessExecution():
    execution(public * demo.business..*Service.*(..));

pointcut inboundApiCalls():
    call(* demo.api..*.*(..))
    && within(demo.application..*);
~~~

Named pointcuts aid code review, yet **do not replace testing** which join points actually match. Each name should come with exclusions and a clear measurement/control intent.

## 11. Pattern Breadth and the Risk of Over-Instrumentation

Very broad expressions such as:

~~~aspectj
execution(* *(..))
call(* *(..))
within(demo..*)
~~~

can match huge numbers of join points. If advice invokes a logger, formatter, or metric exporter that also matches, the system can create infinite recursion, log storms, or massive overhead.

A good pointcut usually has:

1. **Positive pattern** identifying the group of behaviors to instrument.
2. **Location condition** using `within` when caller code or module boundaries must be constrained.
3. **Infrastructure exclusions** such as loggers, exporters, policy evaluators, and the aspect's own code.
4. **Outcome policy** for errors, timeouts, callbacks, and control-flow changes.
5. **Tests confirming the selected join point set**, both positive and negative.

Policy pseudocode example (not complete syntax):

~~~text
allowed =
    expected method execution
    AND within approved modules
    AND NOT instrumentation internals
    AND NOT sensitive utilities excluded by policy
~~~

Once `call` or `execution` is used for authorization, transactions, or retries, selecting the wrong set of points can cause functional bugs far worse than a bad metric; architectural review and error/side-effect analysis are required.

## 12. Advanced Cases to Distinguish

### 12.1. Internal Calls on `this`

With code:

~~~java
class A {
    void one() { two(); }
    void two() {}
}
~~~

The call `two()` sits inside A.one. In **properly woven code-style AspectJ**, `call(* A.two(..)) && within(A)` can match that call site; `execution(* A.two(..))` can match A.two's body. Do not take the self-invocation bypass rule of some proxy mechanisms and infer that AspectJ weaving always skips internal call sites.

### 12.2. Dynamic Dispatch and Method Patterns

With `Base b = new Child(); b.work();`, the caller knows a compile-time signature and the JVM dispatches to the actual implementation. `call` and `execution` can differ in which join point signature matches under inheritance, overrides, and bridge methods.

Do not deduce from the receiver's runtime class that every `call(Sub.work)` matches a call site written through a Base-typed variable. To track polymorphism, use proper type patterns, consider `+`/`target` binding where appropriate, and test both declared and runtime types.

### 12.3. Constructors Are Not Regular Method Calls

`execution(...)` and `call(...)` in this lesson apply to **methods**. AspectJ also has constructor-related join points/pointcuts, such as `initialization` or `preinitialization`, as well as constructor call patterns `call(Type.new(..))` in supported cases.

Do not use a method pattern `execution(void Type.new(..))` in place of constructor execution. If you need to instrument initialization lifecycles, learn and use constructor syntax and the appropriate initialization phases; ordering and execution points differ from regular methods.

### 12.4. Accessors, Bridges, and Compiler-Generated Methods

Compilers can generate bridge methods for generics or other helper code. An overly broad pointcut may hit points that are not expected business operations, depending on compiler version and weaving mode. If metrics require a unit of "one business invocation," verify actual event counts rather than assuming one method name equals one event.

### 12.5. Access Control Should Sit at the Effect Boundary

Suppose `call(SensitiveApi.delete)` is instrumented only at UI callers, yet jobs, event consumers, or reflection can also trigger the behavior. The set of UI call sites does not prove every path is protected. `execution` on a woven service method may be better suited, though you must still verify all paths to the effect and avoid relying on bypassable advice.

For sensitive resources, keeping authorization checks at a trusted boundary is a key architectural choice, even when AOP helps apply the same policy across multiple points.

### 12.6. Weaving Models and Runtime Scope

AspectJ can be integrated into the build to weave classes, or applied via load-time weaving as configured. Either way, you must verify **which call sites and callees were actually woven**, avoiding false conclusions from aspect sources merely compiling cleanly.

Common symptoms of scope bugs: `execution` emits events while `call` does not, or only one group of callers appears. Check weaving scope, classloaders, code kinds, and selected call sites; do not fix it by blindly loosening pointcuts program-wide without understanding the root cause.

## 13. Debugging Pointcuts and Verifying Actual Join Points

When advice does not appear to run, check systematically:

**Step 1 — Verify the desired join point kind.** A common mistake is wanting to know where callers are but writing `execution`, or wanting to protect a target method while selecting only `call` in a narrow package.

**Step 2 — Verify the pattern.** Check return type, modifiers, method name, parameter list, package, and subtype pattern. A different overload might not match.

**Step 3 — Verify `within`.** Which type's code encloses the join point? For call, that is the caller's source region; for execution, it is the region declaring/executing the instrumented method.

**Step 4 — Verify weaving.** For call, has the caller class been woven? For execution, has the callee been woven? Are there differing classloaders, build artifacts, or runtime configs?

**Step 5 — Verify ordering.** Another advice may return before `proceed()`, preventing inner advice from running.

**Step 6 — Verify self-calls, reflection, and dispatch.** Do not guess "all internal calls skip aspects" or "reflection always bypasses"; inspect the actual interception kind and receiver.

**Step 7 — Narrow the test.** Use a minimal two-class, one-method example similar to the demo; verify one join point first, then expand the pattern gradually.

**Step 8 — Verify excluded cases.** Ensure advice **does not** match telemetry internals or out-of-policy methods; avoid testing only the happy path.

A safe observation technique in test environments is using `thisJoinPointStaticPart` to inspect static info about the selected join point, while avoiding unbounded logging of all arguments or sensitive data.

## 14. Common Mistakes

**Mistake 1 — Treating `call` and `execution` as synonymous.** Call attaches to the call site; execution attaches to the method body. One side may be woven while the other is not.

**Mistake 2 — Treating `within(Type)` as "target has type Type."** Within is the lexical location enclosing the join point. For receiver type, use an appropriate pointcut construct such as `target`.

**Mistake 3 — Writing `call(...) && execution(...)` to "cover both."** One join point is usually not both kinds simultaneously. To select the union, use `||` and evaluate double-counting risk.

**Mistake 4 — Using the wrong method signature.** The method returns a different type, has another overload, or lives on a subtype not covered by the type pattern. Check the signature seen by the compiler.

**Mistake 5 — Putting `within(Callee)` on `call` expecting to catch every caller.** That captures only call sites **inside Callee**, not all calls toward Callee. To catch all woven call sites, remove or change the `within` condition.

**Mistake 6 — Weaving only one side while expecting both events.** If the caller is unwoven, call advice is missing; if the callee is unwoven, execution advice is missing. Manage weaving scope explicitly.

**Mistake 7 — Using overly broad pointcuts for loggers/metrics.** Advice can intercept the infrastructure it calls, causing recursion or huge overhead. Exclude and test.

**Mistake 8 — Equating method return with async task completion.** Returning a future is not future success; design a separate completion observer if needed.

**Mistake 9 — Relying on a single call pointcut to enforce all access paths.** Other callers, callbacks, jobs, or reflection may lie outside scope. Protect effects at a trusted boundary.

**Mistake 10 — Copying syntax from one AOP variant to another without checking.** Join point scope and weaving capabilities are tool-dependent. For instance, `.aj` code-style AspectJ requires `ajc`; you cannot assume every Java compiler or proxy mechanism understands that syntax.

## 15. Exercises with Answers

### Question 1. Given two classes:

~~~java
class A {
    void x(B b) { b.y(); }
}
class B {
    void y() {}
}
~~~

At the call `b.y()`, can `within(A)` combined with `call(B.y)` match?

**Answer:** Yes, if the call site inside A has been woven and the method pattern signature is correct. Meanwhile, `execution(B.y) && within(A)` does not match B.y's execution merely because A is the caller.

### Question 2. A method `B.y()` is called from A and C. To select every execution at the body of `B.y()`, which pointcut is most natural?

**Answer:** `execution(* B.y(..))` with an appropriate type pattern and weaving scope. A `call` pointcut restricted to A alone sees only A's call sites.

### Question 3. To measure calls to `RemoteClient.fetch` originating only from types in package `app.ui`, which expression should be chosen?

**Answer:** For example `call(* RemoteClient.fetch(..)) && within(app.ui..*)` with fully qualified type names per the project. `within` filters caller code, not where `fetch` is defined.

### Question 4. A class is woven at method execution, while callers come from an unwoven library. What can `execution` and `call` yield?

**Answer:** The callee's execution advice can run; call advice at unwoven library call sites will not run. You must know the weaving scope and actual join points.

### Question 5. A `call` advice selects the site inside `WorkUnit.self()` where `run()` is self-called. Can one conclude this is bypassed due to "self-call"?

**Answer:** No. In code-style AspectJ woven at that call site, `call` can match. The self-invocation limitation of some proxy mechanisms does not apply to every form of weaving.

### Question 6. The expression `call(..) || execution(..)` both select `run`. A developer records a metric on both. What is the risk?

**Answer:** One normal call can emit two events: one for the call site and one for execution. An `operations_total` metric may double-count if join point kinds are not distinguished.

### Question 7. Should one write `within(demo..*)` and treat it as only "every method in demo"?

**Answer:** No. `within` selects join points by code regions inside matching types, which can include multiple join point kinds. If you want only method executions, add `execution(...)`.

### Question 8. Moving an API call statement from `Client` into `Helper`, leaving business logic equivalent. Does pointcut `call(Api.send(..)) && within(Client)` still match?

**Answer:** Not necessarily; the lexical location of the call site has moved to Helper. You must update the pointcut or design around a boundary less dependent on source location.

## 16. Review Checklist Before Production Use

| Question | Evidence Required |
| --- | --- |
| Want to observe the called method or the call site? | Reasoned choice of `execution` or `call` |
| Need to filter callers in a module? | Use `call && within(CallerPattern)` if compatible with weaving scope |
| Need to filter code in a type? | `within(TypePattern)` used in its proper lexical sense |
| Is the signature exact? | Check return, modifiers, overloads, parameters, subtypes |
| Are caller/callee woven? | Compilation, load-time weave, and runtime tests confirm |
| Are there internal/reflective calls? | Check exact receivers and join point kinds |
| Are there overlapping advice? | Evaluate precedence, skip/proceed, and double counting |
| Is there recursion risk from telemetry? | Exclude aspect infrastructure and test failure paths |
| Used for access control? | No bypass paths to sensitive effects |
| Are there futures, callbacks, or Publishers? | Distinguish invocation return from logical completion |
| Are there retries or transactions? | Effects, transaction scope, and idempotency verified |
| Are there negative tests? | Methods/call sites outside scope truly do not match |

## 17. Summary

`execution`, `call`, and `within` answer three different questions:

~~~text
execution(...)  -> which callee is executing?
call(...)       -> where is the call to that callee located?
within(...)     -> in which type does the join point lexically reside?
~~~

Use `execution` when the target is a method's execution boundary; use `call` when the target is the call site or dependency region between components; use `within` to narrow by the enclosing code location of a clearly identified join point kind.

When combining them, write pointcuts that express the true goal, verify signatures and weaving scope, measure the right call/execution unit, and exclude infrastructure prone to recursion. For policies that can alter control flow or enforce authorization, verify that all execution paths and sensitive side effects are covered; the name of a pointcut expression does not replace runtime proof.
