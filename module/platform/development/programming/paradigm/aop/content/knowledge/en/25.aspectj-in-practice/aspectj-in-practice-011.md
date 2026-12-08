# Distinguishing AspectJ-Specific Features from General AOP Concepts

## 1. Two Layers of Knowledge to Separate

**Aspect-Oriented Programming (AOP)** is a paradigm for modularizing **cross-cutting concerns**: a policy such as logging, access control, tracing, metrics, or precondition checking can apply at multiple locations in a program without repeating those lines inside every business method.

**AspectJ** is one concrete technology in the Java ecosystem implementing that paradigm. It provides a pointcut language, a join point model, advice syntax, compiler/weaving tools, declarations that modify type structure, and rules for ordering advice.

These two statements are very different:

- "AOP allows describing cross-cutting logic in an aspect and applying it at matching join points" — **general concept**.
- "A pointcut written with `execution(* Account.transfer(..))` and compiled alongside a `.aj` file using `ajc`" — **description of an AspectJ implementation**.

Never treat one AspectJ syntax as the mandatory definition for every AOP system. Conversely, never deny real capabilities of AspectJ simply because another AOP model does not support them.

### Objectives

After this lesson, you will be able to:

1. Distinguish aspects, join points, pointcuts, advice, and weaving at an abstract level.
2. Recognize concrete points supported by AspectJ such as method call, method execution, field get/set, and `cflow`.
3. Understand why `execution` and `call` have different application sites.
4. Separate the essence of before/after/around from AspectJ's `proceed` syntax and semantics.
5. Understand that compile-time, binary, and load-time weaving are not three mandatory steps for all AOP.
6. Identify inter-type declarations, `declare parents`, `declare error`/`warning`, and `declare precedence` as AspectJ-specific capabilities.
7. Compile a Java 17 program with an AspectJ `.aj` file and explain its exact stdout.
8. Transfer knowledge to another AOP mechanism without imposing AspectJ's rules upon it.

## 2. General AOP Vocabulary vs. AspectJ Realization

| Term | AOP Conceptual Layer | Realization in AspectJ |
| --- | --- | --- |
| Concern | Cross-module goal/policy | Logging, metrics, authorization described via aspects |
| Aspect | Unit modularizing a concern | Code-style or annotation-style aspect supported by AspectJ tools |
| Join point | Execution point observable/interceptable by an AOP system | Specific defined set: `call`, `execution`, `get`/`set`, and others |
| Pointcut | Rule selecting join points | Language constructs `execution(...)`, `call(...)`, `args(...)`, `within(...)`, `cflow(...)` |
| Advice | Logic running when a point matches | `before`, `after`, `after returning`, `after throwing`, `around` |
| Continuation | Inner execution invocable from around | The `proceed(...)` keyword in code-style AspectJ |
| Weaving | How aspects combine with the program | The `ajc` tool, weaving source/bytecode or weaving at class load time |
| Context binding | How arguments/results/exceptions/context are obtained | `args`, `this`, `target`, `thisJoinPoint`, `returning`, and `throwing` bindings |
| Introduction | Adding members/type relationships if the model allows | Inter-type declarations and `declare parents` |
| Precedence | Order of advice/aspects when matching together | AspectJ precedence rules and `declare precedence` |
| Coverage | Where a concern actually executes | Depends on pointcut, woven code, and runtime conditions |

The AOP concept does not require every library to support everything in the right-hand column. A library intercepting only method calls can still apply concern separation, even if it lacks `get`/`set` pointcuts or introducing new methods.

## 3. Cross-Cutting Concerns Are a Concept, Not Syntax

Example of a Java business system:

~~~java
// Illustrative Java fragment, not a standalone program.
Order placeOrder(Request request);
PaymentResult charge(Payment payment);
Inventory reserve(String sku, int quantity);
~~~

All three operations may need:

- Authentication and authorization.
- Timing measurement and metric recording.
- Trace/correlation ID logging.
- Logging at entry, exit, and errors.
- Retry bounds or timeout management.

If concern code repeats inside every method, maintenance becomes harder. AOP proposes describing a concern in one place and applying it via selection rules.

~~~text
                   Aspect: logging/tracing
                     |      |      |
                     v      v      v
placeOrder()       charge()     reserve()
       \              |           /
        \-------- business -------/
~~~

This thinking exists independently of `.aj` files. Solutions using decorators, interceptors, weaving, or code generation can all serve concern separation, yet do not automatically share AspectJ's join point set or semantics.

**Boundary of AOP:** not all logic is a cross-cutting concern. Calculating selling prices, transitioning order states, or maintaining aggregate invariants naturally belong in the domain model. Moving those into advice just because a tool allows it can increase hidden coupling and make control flow hard to read.

## 4. Join Points: General Idea, Technology-Defined Set

A **join point** is a location eligible to receive advice in the model being used. General AOP does not mandate that "all join points are method executions" or "every field write can be intercepted."

AspectJ has a rich join point model, including:

- Method execution: executing a method body.
- Method call: site issuing a method call.
- Constructor call/execution and certain initialization points.
- Field `get` and field `set`.
- Static initialization and certain object-initialization join points.
- Exception handlers and certain advice-execution points.

These kinds belong to the **AspectJ join point model**, not a mandatory checklist for all AOP systems.

### 4.1. Method Execution Differs from Method Call

Two AspectJ patterns:

~~~java
// Pointcut expressions, not standalone Java code.
execution(* AccountService.transfer(..))
call(* AccountService.transfer(..))
~~~

`execution` targets **executing the `transfer` method body**. `call` targets **sites issuing calls** to that method.

~~~text
CallerA ------ call site A -------+
                                 |
CallerB ------ call site B ------> AccountService.transfer()
                                 ^ method execution join point
~~~

Important consequences:

1. Execution advice requires the target method body to be woven appropriately.
2. Call advice requires the relevant call sites to be woven appropriately.
3. With callers outside the weaving region, call advice will not necessarily observe those callers, even if the target method body is woven.
4. An internal call on the same object can still trigger execution advice woven into the method, whereas a mechanism intercepting only calls through a delegate proxy may skip self-invocation.
5. Attaching both call advice and execution advice to count operations can double-count a single call path unless metric units are defined clearly.

You cannot look solely at method names and conclude two pointcuts are equivalent. **Join point location, weaving scope, and dynamic conditions** together determine behavior.

### 4.2. Field `get`/`set` Is Not Universal

AspectJ allows selecting field accesses:

~~~java
// AspectJ pointcut expressions, not standalone compilable with javac.
get(int Account.balance)
set(int Account.balance)
~~~

An AOP mechanism intercepting only method invocations does not necessarily observe field reads/writes. Thus the statement "AOP always intercepts field reads and writes" is false.

Even where AspectJ supports `get`/`set`, a security policy must not rely solely on assuming all data access goes through field pointcuts; weaving coverage, reflection, and external application boundaries must still be verified.

## 5. Pointcuts: General Selection Predicate, Technology-Specific Expression

At the abstract level, a pointcut is **a predicate**: whichever join points satisfy the condition receive advice. Conditions may involve method signatures, objects, arguments, code locations, annotations, or dynamic control flow, depending on the AOP mechanism.

AspectJ uses a **concrete pointcut language**. For example:

~~~java
// Code-style AspectJ in a .aj file.
pointcut moneyMovement():
    execution(* AccountService.transfer(..));

before(): moneyMovement() {
    System.out.println("Entering transfer");
}
~~~

The `execution` notation, `..`, and combinators `&&`, `||`, and `!` follow AspectJ rules. Do not copy this syntax to another interceptor engine and expect identical meaning.

### 5.1. Representative Pointcut Designators

| Designator | Illustrative Meaning | Characteristics to Note |
| --- | --- | --- |
| `execution(signature)` | Method/constructor execution | Observes on the executing side |
| `call(signature)` | Method/constructor call site | Observes on the caller side |
| `get(fieldPattern)`, `set(fieldPattern)` | Field read/write | Not supported by all AOP systems |
| `within(typePattern)` | Code region declared inside matching types | Lexical location constraint |
| `withincode(methodPattern)` | Points inside code of matching method/constructor | Differs from dynamic control flow |
| `this`, `target` | Objects associated with the join point | Requires knowing per-join-point-kind meaning |
| `args` | Argument condition/binding | Relates to runtime arguments and types |
| `cflow`, `cflowbelow` | Dynamic control flow of another pointcut | Not a mandatory feature of all AOP |
| `if` | Dynamic contextual condition | Carries runtime cost and usage limits |
| `@annotation`, `@within`, `@target` | Selection by annotation | Depends on target metadata and corresponding boundary |

Table rows only introduce **construct families**, not all combinations valid in every context. In practice, consult the syntax and AspectJ version installed, especially for argument binding and annotation matching.

### 5.2. Static Matching vs. Dynamic Matching

A pointcut can be partially analyzed at weave time: type names, method names, signatures. Conditions based on runtime objects, arguments, or control flow may require runtime checks.

This affects performance and coverage:

- Being selected by signature does not mean every execution satisfies dynamic conditions.
- Dynamic tests can prevent advice from running on a given call even though bytecode is woven.
- Performance measurements should separate pointcut check time from advice body work.
- When testing permissions, verify reliable enforcement for all sensitive scenarios; a buggy dynamic condition can become a bypass path.

## 6. Aspects Are Conceptual Modules; AspectJ's `aspect` Syntax Is One Choice

At the general AOP level, an **aspect** is a module containing cross-cutting behavior and application rules.

Code-style AspectJ enables `.aj` files and declarations:

~~~java
// Trace.aj: AspectJ code-style snippet, not a standalone program.
public aspect Trace {
    before(): execution(void Work.start()) {
        System.out.println("Before start");
    }
}
~~~

The `aspect` keyword and `before` declaration with colons are concrete syntax, **not plain Java** compiled separately by `javac` as a regular class.

AspectJ also offers an annotation style in Java code. Annotation-style still needs appropriate processing/weaving; merely placing an annotation on a class does not make the JVM understand it and inject advice into bytecode automatically.

At the conceptual level:

- Concerns must be modularized.
- Points of application must be specified clearly.
- Execution must have a mechanism connecting into join points.

At the technology level: `.aj` files, `ajc`, AspectJ annotations, compiler/runtime JARs, and weaving configuration are details **specific to learning AspectJ**.

## 7. Advice: `before`, `after`, and `around` at Two Levels

In general AOP, advice answers **when cross-cutting logic runs relative to a join point**. Yet each AOP language has different advice kinds, exception interaction rules, and data-binding mechanisms.

Code-style AspectJ provides:

~~~java
// Standalone AspectJ advice snippets, not a complete program.
before(): execution(void Work.open()) {
    System.out.println("Before");
}

after(): execution(void Work.close()) {
    System.out.println("After finally");
}

after() returning(int result): execution(int Work.count()) {
    System.out.println("Returned: " + result);
}

after() throwing(IllegalArgumentException error):
        execution(void Work.fail()) {
    System.out.println("Threw: " + error.getMessage());
}

String around(): execution(String Work.label(String)) {
    return proceed();
}
~~~

**Before** runs prior to the corresponding join point. If the advice itself throws an exception, the target may not run; never treat `before` as purely passive observation incapable of affecting outcomes.

**Finally-style after** runs when the join point exits normally or by throwing, within the corresponding advice scope. It does not mean "business logic succeeded."

**After returning** runs when the join point returns normally and can bind the return value. If the target returns a pending `CompletableFuture`, you only know the target returned a future object normally; you do not yet know whether the inner task succeeded.

**After throwing** runs when an exception exits the join point matching the binding type. Binding `IllegalArgumentException` does not mean the observer catches every throwable.

**Around** can execute before and after the inner part, alter results, skip continuing the inner part, or intentionally continue multiple times.

The general concept is **execution-timing patterns**. The syntax `returning(...)`, `throwing(...)`, pointcut types, and composition rules are AspectJ-specific.

### Table for Choosing Advice by Goal

| Goal | Usually Suitable Advice / Hook | Notes |
| --- | --- | --- |
| Log prior to execution | `before` | Logging failure can block target |
| Log on exit regardless of outcome | `after` / `finally` | Do not log success unconditionally |
| Read synchronous return value | `after returning` | Returning a future is not future completion |
| Record synchronous exceptions | `after throwing` | Throwable binding must match |
| Cache and short-circuit | `around` | Can skip inner execution |
| Conditional retry | `around` | Risk of invoking target multiple times |
| Transform arguments/return | `around` | Alters the business contract |
| Record async task status | Completion callback/hook of the async model | `after returning` on the future-creating call alone is insufficient |

## 8. `proceed`: Powerful Control Feature, Not Syntactically Universal

In AOP, around advice can **delegate next execution** to the inner chain. Code-style AspectJ uses `proceed`.

~~~java
// Code-style AspectJ snippet; Work.decorate exists.
String around(String input):
        execution(String Work.decorate(String)) && args(input) {
    System.out.println("around entry");
    String value = proceed(input);
    System.out.println("around exit");
    return value;
}
~~~

`proceed` does not necessarily call the target directly and skip other advice. It continues **through the inner chain** according to established precedence.

### 8.1. Not Calling `proceed`

~~~java
// AspectJ snippet illustrating short-circuiting.
String around(): execution(String Work.decorate(String)) {
    return "CACHE_VALUE";
}
~~~

If advice runs without calling `proceed`, the inner part does not execute on that branch. Useful for caching or denial, yet unsuitable for pure tracing if the target must execute.

### 8.2. Calling `proceed` Multiple Times

~~~java
// AspectJ snippet illustrating retry;
// TransientFailure is a hypothetical application-defined exception.
String around(): execution(String Work.decorate(String)) {
    try {
        return proceed();
    } catch (TransientFailure ex) {
        return proceed();
    }
}
~~~

One `proceed` can produce side effects and then throw. Another `proceed` can duplicate side effects; retry policies need attempt counts, time budgets, idempotency, and handling of uncertain outcomes.

### 8.3. Passing New Arguments

~~~java
// AspectJ snippet replacing another around on the same Work.decorate.
String around(String input):
        execution(String Work.decorate(String)) && args(input) {
    String normalized = input.trim();
    return proceed(normalized);
}
~~~

This is an input-mutation capability. It is not best-effort logging and can affect authentication, cache keys, signatures, nullability, or domain behavior. Argument-passing syntax to `proceed` belongs to code-style AspectJ; another AOP model may use an invocation object, argument array, or callback.

**Distinguishing principle from syntax:** "around can continue" is the broad idea; `proceed(...)` with exact binding rules is the concrete realization.

## 9. Weaving: General Concept, Stages, and Concrete Tools

Weaving is combining aspect definitions with join points in a program. In AOP practice, behavior insertion has many mechanisms: compile-time transformation, load-time bytecode instrumentation, runtime interception, proxies, or decorators.

AspectJ provides common forms:

1. **Compile-time weaving:** `ajc` compiles sources and aspects to produce woven bytecode.
2. **Post-compile/binary weaving:** weaving already-compiled classes/JARs.
3. **Load-time weaving:** using an agent/config and appropriate class loader to weave as classes load.

These three are **AspectJ options**, not three mandatory stages every AOP application must go through.

~~~text
Java source + AspectJ source
              |
              +--> ajc compile-time weaving
              |
Class/JAR ----+--> post-compile weaving
              |
Class loading +--> load-time weaving
              |
              v
Executable bytecode containing advice at matching join points
~~~

An aspect file existing in the source tree **does not prove** advice was woven or will trigger. You must verify compiler/weaver, classpath/module path, class-loading configuration, instrumented classes/call sites, and pointcut matching.

### Why Does Internal Self-Invocation Have No Single Universal Answer?

With AspectJ execution weaving into a method body, a matching self-call can still trigger advice when that method executes. With an interception form intercepting only calls passing through a delegate object, self-calls may bypass the interceptor.

Hence "all AOP ignores self-invocation" is false; "all AOP catches self-invocation" is also false. The right question is **which join point kind is being intercepted and which code is instrumented**.

## 10. Inter-Type Declarations: Notable Feature, Not Mandatory Essence of AOP

Separating concerns via advice differs from augmenting type structures. AspectJ has **inter-type declarations (ITDs)** allowing adding methods/fields or type relationships to selected types per compiler/weaving rules.

Example of two fragments:

~~~java
// Customer.java — plain Java
class Customer {
}
~~~

~~~java
// CustomerExtension.aj — AspectJ code-style
public aspect CustomerExtension {
    public String Customer.displayName() {
        return "anonymous";
    }
}
~~~

In an appropriately woven build, `displayName` can be added to `Customer` per AspectJ rules. That does not mean a standalone Java class as above acquires the method if compiled with `javac` alone.

Distinguish clearly:

- **Advice:** applies behavior at runtime join points.
- **ITD/introduction:** adds members or type relationships.
- **Decorator:** provides a wrapping object with a designed interface without necessarily changing the original type.
- **Inheritance/composition:** standard object-oriented techniques.

ITDs can help provide capabilities across types, yet increase hidden coupling and make it harder for source readers to see the full real API. Method collisions, binary compatibility, version lifecycles, and debuggability must be managed.

### `declare parents`

AspectJ also supports hierarchy declarations such as `declare parents`, subject to type-system and compiler rules. This is an AspectJ-specific capability; an AOP system without introductions can still cleanly observe/intercept concerns for its goals.

## 11. `declare precedence`, `declare warning`, and `declare error`

A distinct facet of AspectJ is the **`declare` construct group** for structural/architectural rules and aspect ordering.

Illustrative fragment example:

~~~java
// AspectJ syntax in .aj, assuming the aspects are already defined.
declare precedence: SecurityPolicy, TracingPolicy, *;
~~~

This expresses a desired aspect ordering. **Ordering security before telemetry** is a general design concern; the `declare precedence` statement is AspectJ's language syntax.

Another example:

~~~java
// Fragment in AspectJ .aj, not plain Java.
declare warning:
    call(* java.lang.System.exit(..)) :
    "Process termination calls should be reviewed";
~~~

This declaration can emit warnings from the compiler/weaver for matching join points to check architectural rules. This capability is **not** a prerequisite for a library to count as AOP.

- `declare warning`/`error` helps catch violations expressible as pointcuts.
- It does not replace full static analyzers, linters, or security testing.
- Results depend on analyzed classes/call sites and tool versions.
- If a permission rule must be enforced at runtime, emitting a build-time warning does not replace mandatory runtime enforcement.

## 12. Runnable Java 17 + AspectJ Example Distinguishing the Two Layers

The program consists of **two files**:

- `Demo.java`: standard Java 17 with business methods.
- `SampleAspect.aj`: AspectJ code-style file weaving advice onto matching methods.

To keep stdout order transparent, only one `around` selects `decorate`, while `before`/`after` select `prepare`, `after returning` selects `amount`, and `after throwing` selects `broken`.

### 12.1. File `Demo.java`

~~~java
import java.util.Locale;

final class Service {
    void prepare() {
        System.out.println("TARGET prepare");
    }

    int amount() {
        System.out.println("TARGET amount");
        return 12;
    }

    String decorate(String input) {
        System.out.println("TARGET decorate");
        return input.toUpperCase(Locale.ROOT);
    }

    void broken() {
        System.out.println("TARGET broken");
        throw new IllegalArgumentException("invalid");
    }
}

public class Demo {
    public static void main(String[] args) {
        Service service = new Service();
        service.prepare();
        System.out.println("CALLER amount=" + service.amount());
        System.out.println("CALLER decorate=" + service.decorate("aop"));

        try {
            service.broken();
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER error=" + error.getMessage());
        }
    }
}
~~~

The file above **runs as plain Java**; it has no aspect or advice declarations in its source.

### 12.2. File `SampleAspect.aj`

~~~java
public aspect SampleAspect {
    before(): execution(void Service.prepare()) {
        System.out.println("BEFORE prepare");
    }

    after(): execution(void Service.prepare()) {
        System.out.println("AFTER prepare");
    }

    after() returning(int value): execution(int Service.amount()) {
        System.out.println("AFTER returning=" + value);
    }

    after() throwing(IllegalArgumentException error):
            execution(void Service.broken()) {
        System.out.println("AFTER throwing=" + error.getMessage());
    }

    String around(String input):
            execution(String Service.decorate(String)) && args(input) {
        System.out.println("AROUND enter=" + input);
        String result = proceed(input);
        System.out.println("AROUND exit=" + result);
        return result;
    }
}
~~~

Here:

1. `aspect` and `.aj` syntax belong to the AspectJ code-style language.
2. `execution(...)` is AspectJ's pointcut designator.
3. `before`/`after`/`around` concretize general advice patterns.
4. `returning` and `throwing` bindings are AspectJ data-binding rules.
5. `proceed(input)` continues through execution inside `around`.
6. Method `Service.decorate` contains no logging lines; `AROUND` output comes from woven code.

### 12.3. Compile and Run

Requires JDK 17 and an AspectJ compiler `ajc` release supporting Java 17, along with the corresponding runtime JAR. Assume `ASPECTJ_HOME` points to an installation containing `lib/aspectjrt.jar` and `ajc` is on `PATH`.

On Unix:

~~~bash
mkdir -p out
ajc -source 17 -target 17 -classpath "$ASPECTJ_HOME/lib/aspectjrt.jar" -d out Demo.java SampleAspect.aj
java -cp "out:$ASPECTJ_HOME/lib/aspectjrt.jar" Demo
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
ajc -source 17 -target 17 -classpath "$env:ASPECTJ_HOME\lib\aspectjrt.jar" -d out Demo.java SampleAspect.aj
java -cp "out;$env:ASPECTJ_HOME\lib\aspectjrt.jar" Demo
~~~

Different distributions may place compiler/runtime JARs elsewhere or invoke `ajc` via a different launcher. The essential requirement is a toolset supporting Java 17 and a valid classpath. `.aj` code is not compiled directly by `javac`; `ajc` performs compile-time weaving in this example.

### 12.4. Expected Stdout When Successfully Woven

~~~text
BEFORE prepare
TARGET prepare
AFTER prepare
TARGET amount
AFTER returning=12
CALLER amount=12
AROUND enter=aop
TARGET decorate
AROUND exit=AOP
CALLER decorate=AOP
TARGET broken
AFTER throwing=invalid
CALLER error=invalid
~~~

Explanation:

- `prepare`: `before` runs prior to the method body; finally-style `after` runs after the method body returns normally.
- `amount`: method prints and returns 12; `after returning` receives 12 before the caller's `println` expression uses the return value.
- `decorate`: `around` prints on entry, calls `proceed`, the original method prints and returns `AOP`, `around` prints on exit, and the caller receives `AOP`.
- `broken`: method body prints and throws `IllegalArgumentException`; `after throwing` receives the compatible error, then the caller catches it.

Although `prepare` has both a `before` and an `after`, pre/body/post order stays straightforward; the example has no competing `around` advice on the same join point.

### 12.5. Running Plain Java for Comparison

Compile `Demo.java` alone into a separate folder without the aspect:

~~~bash
mkdir -p plain
javac -d plain Demo.java
java -cp plain Demo
~~~

Stdout with no other weaving mechanism active:

~~~text
TARGET prepare
TARGET amount
CALLER amount=12
TARGET decorate
CALLER decorate=AOP
TARGET broken
CALLER error=invalid
~~~

Compared with the `ajc` build:

- `TARGET`/`CALLER` lines are produced by Java code.
- `BEFORE`/`AFTER`/`AROUND` lines are produced by the aspect via weaving.
- Without weaving, the exact same Java code runs with no advice.
- AOP is the idea of organizing concerns; **AspectJ provides a concrete mechanism turning that idea into runtime behavior**.

## 13. Why This Example Does Not Prove Every AOP Feature Everywhere

The example illustrates a concrete set of pointcuts and advice supported by AspectJ. It **does not prove**:

- Every AOP mechanism has field access join points.
- Every mechanism intercepts self-invocation the same way.
- Every mechanism uses the `ajc` compiler or `.aj` files.
- Every system allows altering the type system with ITDs.
- Every advice in every technology follows identical precedence rules.
- A method returning a future has finished its inner task.
- An aspect present in the source tree is always active.

To evaluate another AOP technology, keep asking in terms of concern/join point/pointcut/advice/continuation/ordering and verify its actual capabilities.

## 14. An Experiment Distinguishing `call` from `execution`

Once you have run the main example, try creating a separate aspect observing a method at two points:

~~~java
// Two AspectJ pointcut/advice fragments; not a standalone program.
before(): call(String Service.decorate(String)) {
    System.out.println("AT CALL SITE");
}

before(): execution(String Service.decorate(String)) {
    System.out.println("AT METHOD EXECUTION");
}
~~~

When both the caller containing the call site and the method body are woven, one invocation can pass through both advice forms. Yet event counts depend on instrumentation scope and callers. Do not conclude "every call prints two lines" without fully verifying builds and loaders.

**This verifies a characteristic of AspectJ:** call-side and execution-side can differ. **It is not a requirement of every AOP implementation.**

### Self-Invocation

~~~java
// Java fragment, not a standalone compilable example.
class Task {
    void run() {
        sensitive();
    }

    void sensitive() {
        updateData();
    }
}
~~~

If the body of `sensitive` is woven with a matching `execution` pointcut, calling from `run` on the same object can still be observed by advice. With only proxy-based call interception at an outer boundary, self-calls may not cross the proxy. Never generalize an observation from one mechanism onto every other mechanism.

## 15. Priority Between Multiple Aspects Is a Real Design Problem

Suppose authentication, authorization, retry, transaction, and metrics all apply to one operation.

~~~text
Authorization
  -> Retry
      -> Metrics
          -> Business logic
      <- Metrics
  <- Retry
<- Authorization
~~~

The diagram is only a hypothetical ordering for analysis:

- Metrics inside retry measures each attempt.
- Metrics outside retry measures the whole operation.
- Authorization outside retry can be evaluated once; inside retry it may re-evaluate per attempt.
- An `around` skipping `proceed` can prevent inner advice from executing.
- Recording audit in `after finally` can occur even when the target fails; order and failure policies matter.

**Precedence/ordering is a general question.** AspectJ's `declare precedence` and advice rules are one specific technology's solution to that question. When correctness depends on order, test/design explicit ordering rather than believing file compilation order dictates behavior.

## 16. Instrumentation Errors and Exceptions: General Principles for All AOP

If a `before` advice logs and the logger throws an exception, the target may not run. If `after finally` throws while logging, the caller may see a logging error instead of the business return or exception. `around` can accidentally call `proceed` twice or skip `proceed`.

Anti-pattern example:

~~~java
// AspectJ fragment, assuming logger and Work.process exist.
after(): execution(* Work.process(..)) {
    logger.write("finished");
}
~~~

If the logger throws, business behavior can change. How to handle it depends on **policy**:

- Best-effort telemetry/logging should isolate recoverable errors.
- Mandatory auditing must be designed at appropriate commit/durability boundaries, never letting a post-commit error turn an operation into a fake failure.
- Early authorization rejection is an intentional control-flow change requiring tests.
- Retries are valid only with attempt limits/timeouts/idempotency.
- Future cancellation does not guarantee the task stopped; method `after returning` does not equate to end-to-end success.

All of these are sound programming principles extending far beyond `.aj` syntax.

## 17. Asynchrony: Synchronous Join Points Do Not Automatically See Completion

Suppose a Java method returns a pending `CompletableFuture`:

~~~java
// Java fragment; pending supplied from surrounding context.
CompletableFuture<String> loadAsync() {
    return pending;
}
~~~

`after returning` on `loadAsync` execution runs when the method returns the future object. It does not wait for the result computed later. `after throwing` on the method also does not automatically receive errors occurring later on a worker thread.

To observe completion, APIs of the asynchronous model can be used:

~~~java
// Java fragment, stage and recordOutcome already defined.
CompletionStage<String> monitored = stage.whenComplete(
        (value, failure) -> recordOutcome(value, failure));
~~~

Notes:

1. `whenComplete` creates a dependent stage; if the observer callback throws, the dependent stage can fail even if the source succeeded.
2. Completion callbacks may run immediately upon attachment if the source is already complete, or run on whichever thread completes the source.
3. `ThreadLocal` context does not automatically propagate across all callbacks/executors.
4. Timing out a future does not prove the underlying task stopped; late side effects may still occur.
5. For best-effort logging, observer callbacks must isolate logging errors per policy.

AOP can help attach concerns at suitable places, yet **async lifecycle semantics belong to the execution model**, not inferred solely from an `after` advice label.

## 18. Checklist for Transferring Knowledge to Another AOP System

Before applying a lesson learned from AspectJ to another technology, verify:

1. What is the concern to separate? Is it genuinely cross-cutting or a domain invariant?
2. Which join points are supported: method call, method execution, constructor, field, callback, or another set?
3. Are pointcuts/selections expressed via syntax, annotations, interceptor registration, or code generation?
4. Does advice include `before`, `after finally`, `returning`, `throwing`, `around`; what are their exact semantics?
5. Is the continuation mechanism `proceed`, an invocation object, or a callback?
6. Can it short-circuit or invoke the inner part multiple times? What are the return/exception contracts?
7. Is advice attached at compile-time, load-time, or runtime? What code is actually instrumented?
8. How do self-invocation, direct calls, reflection, overloads, and new class loaders affect coverage?
9. How is ordering of multiple advice determined?
10. Are introductions/ITDs or type-structure changes available? Are they truly needed?
11. Could logging/metrics errors mask business errors?
12. Do future-returning methods need separate completion hooks to observe outcomes?
13. Which integration tests prove pointcuts match and targets execute the exact expected number of times?

Only after answering these questions can an AspectJ example be translated to another technology without altering semantics.

## 19. Common Misconceptions

**"AOP is AspectJ."** False: AspectJ is one implementation of the AOP paradigm.

**"Having the `execution` keyword means you have AOP."** False: that is AspectJ's concrete selection syntax, not a universal standard.

**"All AOP intercepts field `get`/`set`."** False: join point sets differ.

**"AspectJ only observes method calls."** False: it has method execution and many other kinds.

**"Any Java code automatically activates `.aj` files."** False: appropriate compilation/weaving/runtime is needed.

**"`proceed` always invokes the target exactly once."** False: `around` controls whether and how many times to `proceed`, and may pass through other advice.

**"AOP requires compile-time weaving."** False: neither the AOP concept nor AspectJ technology is limited to a single weaving time.

**"Every AOP framework has inter-type declarations."** False: ITDs are not universal.

**"`after returning` proves an async task completed."** False: only that the method returned normally.

**"If advice didn't run, the pointcut must be wrong."** Insufficient: bytecode/call sites might be unwoven or the class loader might load a different artifact.

**"If advice runs, the business contract cannot be altered."** False: `around`, logger failures, exception transformations, and retries can all alter outcomes.

## 20. Self-Assessment Exercises

**Question 1.** Is AOP a paradigm or a specific source file format?

**Answer:** AOP is a paradigm/model for modularizing cross-cutting concerns at join points. `.aj` files are one realization using AspectJ.

**Question 2.** Why should `call` and `execution` in AspectJ not be treated as the same join point?

**Answer:** `call` observes the call site; `execution` observes the executed method body. Weaving scope and multiple callers can produce different coverage.

**Question 3.** If an AOP library supports only interceptors around methods, is it "not AOP" because it lacks `get`/`set`?

**Answer:** No. A model with a narrower join point set can still modularize cross-cutting concerns.

**Question 4.** What effect does an `around` advice have if it does not call `proceed`?

**Answer:** It can short-circuit the inner execution and return an alternate result. That behavior must be permitted by policy, especially when the target has side effects.

**Question 5.** Are inter-type declarations a mandatory feature of all AOP?

**Answer:** No. This is a type-extension capability supported by AspectJ; not every AOP system has it.

**Question 6.** An aspect exists yet prints no logs. What should be checked?

**Answer:** Whether the compiler/weaver ran, whether classes/call sites were woven, whether the pointcut matched, whether runtime conditions held, and whether class loaders and runtime versions matched.

**Question 7.** Why does `after returning` on a method returning `CompletableFuture` not yet indicate the operation succeeded?

**Answer:** The future may not be complete yet or may complete exceptionally at another time; the completion channel must be observed.

**Question 8.** What is `declare precedence`?

**Answer:** One AspectJ way to specify priority between aspects. Advice ordering is a general problem, yet that specific syntax is not universal.

**Question 9.** How do you clearly demonstrate the difference between plain Java and AspectJ weaving?

**Answer:** Compile `Demo.java` with `javac` to observe `TARGET`/`CALLER` lines, then weave with `SampleAspect.aj` using `ajc` to observe the corresponding `BEFORE`/`AFTER`/`AROUND` lines.

**Question 10.** What should you carry over when learning another AOP technology?

**Answer:** Concerns, join points, selection/pointcuts, advice semantics, continuation, weaving/interception, precedence, coverage, error/side-effect policies, and testing methodology; exact syntax must be relearned for that technology.

## Conclusion

**AOP provides the conceptual toolkit for organizing cross-cutting logic; AspectJ provides one concrete Java model and toolset to implement those concepts.** Method call/execution, `get`/`set`, `cflow`, `.aj` files, the `ajc` compiler, inter-type declarations, and `declare` constructs are vital features when learning AspectJ yet cannot be assumed as universal laws for all AOP. What to carry across technologies is the discipline of identifying concerns, intervention points, execution order, coverage scope, outcomes/exceptions, and tests verifying real behavior.
