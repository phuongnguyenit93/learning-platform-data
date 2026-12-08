# Static Information and Dynamic Context of a Join Point in AOP

## 1. The Core Problem: One Pre-Described Point, Many Occurrences at Runtime

In **Aspect-Oriented Programming (AOP)**, a **join point** is a point in the execution model that an AOP mechanism can observe or intervene at. Examples: a method execution, a method call site, or a field read, if the tool's join point model supports that kind.

When analyzing a join point, separate two questions:

1. **Static information:** which kind of point is this, which code element is it attached to, which signature, which code location? These characteristics can be determined from program structure and the weaving model before knowing the specific data of each run.
2. **Dynamic context:** on which object is the current execution running, with what arguments, under what conditions, and ending with which result or exception? This information can only be known at the appropriate moment of a specific run.

For example, the same method:

```java
String transfer(String account, long amount) {
    return account + ":" + amount;
}
```

This is an **illustrative snippet** inside a Java type, not a standalone program. The signature `transfer(String,long):String` stays the same across calls. Yet `transfer("A", 100)` and `transfer("B", 500)` have different arguments and results.

If an aspect logs methods, static information identifies **which method it applies to**; dynamic context identifies **which call**, **which data**, and **what happened**.

**Key point:** static does not mean "never changes across the entire lifetime of the software"; it means characteristics of **the join point location/kind in the code version under consideration**, relatively independent of each dynamic occurrence. When code changes, a different class is loaded, or weaving configuration changes, the static information set can change.

## 2. The Concept of Join-Point Shadow and Dynamic Occurrence

In AOP models that distinguish two layers, a **join-point shadow** is a static code location or construct *capable of generating* one or more join points at runtime. Each time control flow actually passes through that location, it can produce **a dynamic occurrence**.

Illustration:

```java
for (int i = 1; i <= 3; i++) {
    gateway.pay("ORDER-" + i, i * 100);
}
```

This is illustrative code where `gateway` is assumed to be an object with a `pay` method. The call `gateway.pay(...)` appears at **one static location**, yet the loop produces **three dynamic calls**:

```text
Static location: gateway.pay(String, int)
   |
   +-- Run 1: pay("ORDER-1", 100)
   +-- Run 2: pay("ORDER-2", 200)
   +-- Run 3: pay("ORDER-3", 300)
```

Depending on the model, the location above may represent a *method-call join point shadow*; when the body of `pay` executes, another *method-execution join point* may arise on the called method's side.

Two takeaways to remember:

- Do not infer **how many times advice runs** solely from the number of source-code locations. One shadow can be traversed many times, zero times, or nested in recursion.
- Not every potential shadow is processed by advice. A pointcut may select by static conditions or additionally check dynamic conditions; weaving scope also depends on the tool.

The term *shadow* is not required to exist in every AOP API, yet distinguishing **a location in code** from **a concrete execution** is fundamental to understanding this topic.

## 3. What Is Typically Considered Static Information

Static information describes the shape/identity of a join point. How detailed it is depends on the join point kind and metadata provided by the tool.

| Static information | Meaning | Example |
| --- | --- | --- |
| **Join point kind** | Which event is being modeled | Method call, method execution, field read |
| **Signature** | Name, declaring type, parameter type list, return type if applicable | `PaymentService.pay(String,long):Receipt` |
| **Declaring type** | Type where the member/signature is declared | `PaymentService` |
| **Modifiers/visibility** | Attributes such as `public`, `static` if represented | `public` |
| **Source location** | File/line/position linked to the shadow if available | `Checkout.java:42` |
| **Other structural traits** | Type relationships, annotations, field types, constructors... | Method carrying an audit marker |

Several important notes:

1. **Source location does not always exist.** Generated code, classes compiled without debug info, native code, or platforms not retaining source mappings may omit file/line info.
2. **Signatures at call sites and execution sites can differ in perspective.** A call join point usually ties to the call location; an execution join point ties to the executed body. Do not assume the signature/object seen from the caller always matches the actual target.
3. **Declaring type differs from runtime type.** Interface `PaymentGateway` may declare `pay`, while at runtime the actual object is `RemotePaymentGateway`.
4. **Same name does not suffice to identify a method.** Java has overloading, so `pay(String)` and `pay(String,long)` are two distinct signatures.
5. **Static information is metadata, not an interception guarantee.** The tool being able to read a signature does not prove every call path was woven.

### 3.1. "Static" Relative to the Join Point Under Consideration

If an application has the same method signature in two different classes, their static information still differs by **declaring type**. If a method appears at multiple call sites, the **call shadows** may have different source locations while targeting the related signature.

This matters when the requirement is "track *every execution of a method*" versus "track *calls originating from a specific file/code block*". The two requirements can require different join point kinds and different static criteria.

## 4. What Typically Belongs to Dynamic Context

Dynamic context belongs to **one specific occurrence** of a join point. Depending on the point kind and advice kind, the system may provide the following data:

| Dynamic context | Example | Timing/limitations |
| --- | --- | --- |
| **Currently executing object (if any)** | Instance of `CheckoutService` | Not every join point has an associated object |
| **Target object receiving the operation (if any)** | Instance of `PaymentGatewayImpl` | Often differs from the calling object |
| **Parameter values** | `["A-01", 500]` | Available when the call starts; may be altered by advice/mechanisms |
| **Thread or execution context info** | Current thread, trace ID | Can change across thread hops; not always propagated automatically |
| **Return value** | A `Receipt` | Known only after normal completion at the corresponding point |
| **Thrown exception** | `IllegalArgumentException` | Available only on failure paths seen by the observed boundary |
| **Timestamp/duration** | Start time and processing duration | Must be measured/recorded explicitly via advice or observation mechanism |
| **Related runtime state** | Data used in point-selection predicates | Depends on application and tool contracts |

Not every item is a built-in API field on a `JoinPoint` object. For instance, **execution duration** usually has to be measured by capturing start/end timestamps, and a **trace ID** may live in application-specific context. The table distinguishes information *that can be collected/observed* from default fields promised by a specific API.

### 4.1. Values Changing Within a Single Run

Arguments are dynamic context even though **parameter types** are static information. An argument referencing a mutable object can change state while the operation runs. Likewise, a return value does not exist yet at `before` advice time, and an exception does not exist until the throwing branch actually occurs.

Example:

```text
Static:
  kind = method execution
  signature = OrderService.place(String, int):String

Call #1:
  target = OrderServiceImpl instance X
  args = ["ORD-7", 2]
  outcome = return "ACCEPTED:ORD-7"

Call #2:
  target = OrderServiceImpl instance Y
  args = ["ORD-8", -1]
  outcome = throw IllegalArgumentException
```

The static metadata of both calls **can be identical**, while dynamic outcomes differ completely. Instance names X/Y are illustrative labels; avoid putting raw memory addresses in logs or treating identity hashes as business identities.

## 5. When Information Appears in the Advice Flow

A simple model for a synchronous operation:

```text
[Static info about the selected point is available]
                 |
                 v
Join point begins one execution
  |  + Actual args / relevant objects (if supported by point kind)
  |  + Before advice can observe starting context
  |
  v
Original body executes (or next around layer)
  |
  +---- normal return ---------> Return value exists for success branch
  |                                  |
  |                                  +--> After-returning advice
  |
  +---- throws exception ------> Escaping exception exists at boundary
                                     |
                                     +--> After-throwing advice

Advice chain completion/finally steps (if supported)
                 |
                 v
Caller receives result or exception after intervention
```

This conceptual diagram does not mandate a default order for every tool and does not guarantee all advice runs in every situation. **Around advice** may skip calling the original part; it may also modify arguments, results, or exceptions if the AOP solution permits.

From this follow practical principles:

- **Before:** suited for static metadata, argument values, and start-time objects. Do not ask for the "returned result" before the operation has run.
- **After returning:** can correlate the return value with the signature and arguments of a successful run.
- **After throwing:** can correlate the escaping exception with the point and the failed execution.
- **Around:** can see multiple stages, measure duration, or alter flow; clearly define behavior when not calling `proceed`.

**There is no single "result or exception" field across every join-point API.** Outcomes and exceptions are typically supplied by advice or the interception mechanism at the appropriate completion stage.

## 6. Runnable Java 17 Example: One Static Signature, Two Dynamic Contexts

Standard Java does not natively include a unified aspect/pointcut syntax. The example below uses a **JDK interface proxy** to observe calls passing through the proxy. `java.lang.reflect.Method` supplies metadata corresponding to static information; `target`, `arguments`, and each call's result/exception are dynamic context collected by the handler.

This is a **limited interception illustration model**, not an implementation of all AOP join point kinds. It only observes calls routed through the created proxy.

Save to `JoinPointContextDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;
import java.util.stream.Collectors;

public class JoinPointContextDemo {

    interface Operation {
        String execute(String requestId, int units);
    }

    static final class DefaultOperation implements Operation {
        @Override
        public String execute(String requestId, int units) {
            System.out.println("business: " + requestId + " x " + units);
            if (units < 0) {
                throw new IllegalArgumentException("units must be nonnegative");
            }
            return requestId + ":" + units;
        }
    }

    public static void main(String[] args) {
        Operation target = new DefaultOperation();

        Operation proxy = (Operation) Proxy.newProxyInstance(
                Operation.class.getClassLoader(),
                new Class<?>[] { Operation.class },
                (ignoredProxy, method, arguments) -> invoke(target, method, arguments)
        );

        System.out.println("caller: " + proxy.execute("JOB-7", 2));

        try {
            proxy.execute("BAD", -1);
        } catch (IllegalArgumentException ex) {
            System.out.println("caller caught: " + ex.getMessage());
        }
    }

    private static Object invoke(Operation target, Method method, Object[] arguments)
            throws Throwable {
        String parameterTypes = Arrays.stream(method.getParameterTypes())
                .map(Class::getSimpleName)
                .collect(Collectors.joining(","));

        String signature = method.getDeclaringClass().getSimpleName()
                + "." + method.getName()
                + "(" + parameterTypes + "):"
                + method.getReturnType().getSimpleName();

        System.out.println("static: " + signature);
        System.out.println("dynamic: target=" + target.getClass().getSimpleName()
                + ", args=" + Arrays.toString(arguments));

        try {
            Object result = method.invoke(target, arguments);
            System.out.println("outcome: return " + result);
            return result;
        } catch (InvocationTargetException wrapped) {
            Throwable cause = wrapped.getCause();
            System.out.println("outcome: throw " + cause.getClass().getSimpleName()
                    + ": " + cause.getMessage());
            throw cause;
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac JoinPointContextDemo.java
java JoinPointContextDemo
```

Deterministic output:

```text
static: Operation.execute(String,int):String
dynamic: target=DefaultOperation, args=[JOB-7, 2]
business: JOB-7 x 2
outcome: return JOB-7:2
caller: JOB-7:2
static: Operation.execute(String,int):String
dynamic: target=DefaultOperation, args=[BAD, -1]
business: BAD x -1
outcome: throw IllegalArgumentException: units must be nonnegative
caller caught: units must be nonnegative
```

### 6.1. Explaining Differences Across Output Lines

- Both runs print `static: Operation.execute(String,int):String`. In the handler, the `Method` object describes the same interface method, so name, parameter types, and return type do not change between the two calls.
- `target=DefaultOperation` is the actual object type forwarded to in the example; this is **runtime info** inferred from `target`. Having the same target type in both runs does not make it part of the static signature.
- Argument arrays `[JOB-7, 2]` and `[BAD, -1]` differ; this is **dynamic context**.
- After business logic runs, the success outcome `JOB-7:2` appears only on the first run. The second run triggers `IllegalArgumentException`; the handler unwraps `InvocationTargetException` produced by reflection and rethrows the original error.
- The caller receives the result or catches the exception **after** the interception mechanism finishes its handling.

### 6.2. What Exactly Does the Example Simulate?

The proxy illustrates separating **relatively stable metadata** from **per-invocation data**. It lacks a general pointcut engine, cannot automatically intercept field accesses or internal calls, and `Method` in the handler is the method on the proxy's interface—not necessarily all metadata of an execution join point in a full weaving tool.

Nor should you infer that `getDeclaringClass()` always returns **the actual implementation class**. In this example it returns `Operation` because the handler receives the interface `Method`; `target.getClass().getSimpleName()` returns `DefaultOperation`. This is precisely why **declaring type** must be separated from **runtime target type**.

### 6.3. What Must Not Be Inferred From the Output

The example does not prove that every AOP tool obtains source locations, caller objects, source parameter names, return values in before advice, or full context of calls executed outside proxies. It only proves what the JDK handler actually observes.

## 7. How Do Static Signature, Declaring Type, and Runtime Target Differ?

In Java, polymorphism lets the same signature viewed from the caller lead to different implementations.

```java
interface Formatter {
    String format(String value);
}

final class UpperFormatter implements Formatter {
    public String format(String value) {
        return value.toUpperCase(java.util.Locale.ROOT);
    }
}

final class LowerFormatter implements Formatter {
    public String format(String value) {
        return value.toLowerCase(java.util.Locale.ROOT);
    }
}
```

The snippet above only illustrates types and implementations; it has no standalone `main`. Given `Formatter formatter = ...; formatter.format("AbC")`:

- The signature observed from the interface type may be `Formatter.format(String):String`.
- If the actual object is `UpperFormatter`, the result is `"ABC"`.
- If the actual object is `LowerFormatter`, the result is `"abc"`.
- Depending on join point kind, static info may attach to **the call site**, **the interface declaration**, or **the implementation's execution point**.

Do not impose a single interpretation across all AOP models. Before designing pointcuts/advice, clarify: **am I observing method call or method execution, and what semantics does the metadata returned by the specific solution carry?**

### 7.1. Overloading and Overriding Are Not the Same

- **Overload:** `pay(String)` and `pay(String,long)` have different parameter type lists; the name `pay` alone does not uniquely identify a method.
- **Override:** a subclass overrides a method with a matching signature; the runtime type can determine which implementation actually runs.
- **Generic/bridge methods:** the Java compiler can generate bridge methods to preserve polymorphism after type erasure. Interception/weaving tools may see bytecode-level metadata different from source expectations.

Therefore, do not build critical policies purely on method-name strings; understand how your platform identifies signatures and execution points.

## 8. Caller Object, Target Object, and Current Object

A join point model can distinguish multiple roles:

- **Caller:** the component initiating a call, if the join point kind allows identifying it.
- **Current/`this` object:** the object associated with the currently executing code on one side of the point, depending on tool semantics.
- **Target object:** the object receiving the operation or the target object associated with the join point.
- **Proxy/interceptor object:** an intermediary object callers may see in some implementation mechanisms.

They may coincide or differ. In `checkoutService.checkout()` calling `gateway.charge()` internally, `checkoutService` can be the calling side while `gateway` is the target, with a proxy possibly sitting in between.

Diagram example:

```text
CheckoutService instance X
    |
    | gateway.charge("ORD-7")
    v
Gateway proxy P (if present)
    |
    | forwards call
    v
GatewayImpl instance Y
```

If advice receives these objects, know at **which join point kind** the tool defines them. Do not assume `this`, `target`, proxy, and caller are always the same object. At `static` points or non-instance events, some roles do not even exist.

More importantly, **object identity** differs from **object type**: `GatewayImpl` can be shared across thousands of calls; distinct instances still share the same class name. Do not rely on default `toString()` or memory addresses instead of stable business IDs or trace IDs.

## 9. Outcome Context and Exception Context Do Not Share the Same Lifecycle

A single execution can be observed across multiple stages:

```text
Before:
  static  = kind/signature/location
  dynamic = target + args + available context

Proceed:
  original business logic runs

After returning:
  return value + context tied to this execution

After throwing:
  escaping exception + context tied to this execution

After/finally:
  closing behavior per tool advice semantics
```

Example method:

```java
String lookup(int code) {
    if (code < 0) {
        throw new IllegalArgumentException("bad code");
    }
    return "VALUE-" + code;
}
```

This is an illustrative snippet without standalone `main`. Advice before execution can know `code=-1` and the signature, yet **no escaping exception exists yet**. Advice observing after throwing can know `IllegalArgumentException` because by then the execution path has failed.

### 9.1. Internally Caught Exceptions Do Not Escape the Join Point

```java
String safeLookup(int code) {
    try {
        return lookup(code);
    } catch (IllegalArgumentException ex) {
        return "FALLBACK";
    }
}
```

If the observed join point is **method execution of `safeLookup`**, it can terminate normally with `"FALLBACK"`. The exception raised inside `lookup` was handled before exiting `safeLookup`. To observe the exception handler itself or `lookup`'s execution, you need the corresponding join point **if supported by the tool**.

### 9.2. Advice Can Also Change What Outer Layers See

An around advice can catch an exception and return a fallback, or throw a new exception itself. Outer advice then observes the transformed result/exception, which can differ from the original result/exception. Thus, when analyzing **dynamic outcome**, specify **the observed boundary**: the original business body, an inner advice layer, or the full advice chain.

## 10. Static Conditions and Dynamic Conditions in Pointcuts

A pointcut can combine conditions based on program structure and conditions based on a runtime invocation. Exact expression syntax depends on the AOP solution.

Pseudocode (not Java syntax or universal syntax for every tool):

```text
pointcut largeTransfer:
    kind == METHOD_EXECUTION
    AND signature == TransferService.transfer(String,long)
    AND runtimeArgument("amount") > 1000

before largeTransfer(context):
    recordAudit(context.signature, context.arguments)
```

Analysis:

- `kind == METHOD_EXECUTION` is a condition on **join point kind**, belonging to static structure.
- `signature == ...` is a condition **on the signature**.
- `amount > 1000` is a condition **on a dynamic value** of a single execution.
- `recordAudit` uses both static metadata and dynamic data.

The same shadow can be traversed multiple times:

| Call | Signature | Amount | Does pointcut match? |
| --- | --- | ---: | --- |
| #1 | `transfer(String,long)` | 100 | No |
| #2 | `transfer(String,long)` | 1001 | Yes |
| #3 | `transfer(String,long)` | 5000 | Yes |

The table reflects **the pseudocode rules** and assumes the execution point is intercepted by the tool. Not every tool supports selecting join points by parameter values or source parameter names.

### 10.1. When Are Dynamic Conditions Checked?

Depending on the mechanism, part of a pointcut may be resolved at compile/load time, while conditions depending on arguments or subjects still must be checked **at the relevant runtime invocation**. This can incur overhead when static points are hit very frequently.

Do not assume "the pointcut matched once" means every subsequent invocation will match. Conversely, a policy whose dynamic condition checks at the wrong time can read mutated state and yield confusing results.

### 10.2. Static Parameter Types Differ From Dynamic Parameter Values

For signature `save(List<String> items)`:

- The declared type stored in Java bytecode is affected by **type erasure**; generic type information may require separate metadata access.
- The dynamic value `items` is **a concrete list object** at each invocation, which may be empty or hold hundreds of elements.
- Inferring element count from the **signature** is wrong; to know `items.size()`, observe the object at the appropriate runtime invocation.

## 11. Multithreading, Recursion, and Per-Invocation State

Static information can be shared across countless executions, whereas each run's dynamic context must be managed within proper boundaries.

### 11.1. Multiple Threads Using the Same Method

Two threads concurrently call `transfer`:

```text
Thread A:  static S  | args ["A", 100]  | start A ------- end A
Thread B:  static S  | args ["B", 900]  |    start B -------- end B
```

Both can share the same static signature S. However, state like `startTime`, `requestId`, and `outcome` must not be placed in a shared instance variable and arbitrarily overwritten. Otherwise, durations and traces can bleed across calls.

Synchronous around advice can usually keep local variables per call; if shared memory is used, design locks or thread-safe data structures appropriately.

### 11.2. Recursion: Same Signature, Multiple Live Frames Simultaneously

```text
factorial(3)
   -> factorial(2)
      -> factorial(1)
      <- result 1
   <- result 2
<- result 6
```

The same `factorial(int)` execution point kind has multiple nested occurrences. If advice stores timestamps in a shared variable, a deeper call overwrites the outer call. Dynamic data must be tied to **the exact invocation/frame**, not merely the signature.

### 11.3. Thread-Local Context Does Not Always Follow the Task

Some systems use `ThreadLocal` for trace IDs or temporary data. If an operation switches to a worker thread or uses an asynchronous model, that context **does not automatically cross every boundary**. Explicit context propagation per task is required if the design needs it.

## 12. Asynchrony: Method Return Differs From Work Completion

Suppose a method `startExport()` returns `CompletableFuture<Report>`:

```text
Call startExport()
   |
   | static = startExport():CompletableFuture
   | dynamic args = request data
   v
Method return -> Incomplete Future
   |
   | ... work continues ...
   v
Future completes with Report or error
```

If the join point is **method execution of `startExport`**, advice after the method returns may only see **the Future object**, not the final report. Exceptions from the asynchronous task may be represented inside the Future rather than escaping directly from the initiating method.

To record the final outcome, also observe the task's completion boundary (completion stage/callback or another suitable point). Never equate:

- **Dynamic return value of method execution:** the Future object.
- **Dynamic outcome of the asynchronous task:** the Report value or error at completion later.

This also impacts timing, logging, and propagating context across threads.

## 13. Static Data Does Not Guarantee Runtime Interception

An AOP system can perform compile-time weaving, load-time weaving, or runtime call interception. These approaches do not share the same join point set.

- **Compile-time weaving:** executable code may already have advice combined at build time.
- **Load-time weaving:** code may be transformed as components load.
- **Runtime interception:** calls may need to traverse a specific intermediary object.

An easy point of confusion: Java reflection can read metadata of `method.execute()`, yet if the application invokes `target.execute()` directly without going through the proxy in the example, the handler **does not run**, even though the signature exists.

Thus separate two questions:

1. **Can this point be described by metadata?**
2. **Can the current AOP mechanism actually intervene on this runtime path?**

Only the second answers whether advice runs for the invocation in question. Variants such as self-invocation, library calls, dynamically loaded code, or field accesses must be verified separately per tool.

## 14. Using Static Information and Dynamic Context for Logging, Auditing, and Metrics

### 14.1. Designing a Structured Record

A useful observation record can separate execution-point identity from per-call data:

```json
{
  "joinPoint": {
    "kind": "method-execution",
    "signature": "PaymentService.pay(String,long)"
  },
  "invocation": {
    "correlationId": "req-204",
    "durationMs": 18,
    "status": "success"
  }
}
```

This is an **illustrative data sample**, not output from a default API. `durationMs` and `correlationId` must be generated by the application/measurement mechanism, not automatically produced merely because a join point exists.

In general, use:

- Static metadata to **group** by method, point kind, and component.
- Dynamic context to **correlate invocations**, count successes/failures, and measure duration.
- A dedicated correlation ID to link logs belonging to the same request/task.
- Metric label sets with bounded cardinality; avoid using unbounded values such as per-request IDs as metric labels.

### 14.2. Protecting Sensitive Data

Dynamic parameters and results can contain passwords, tokens, personal data, or payment details. Advice that automatically calls `toString()` on all `args` or `result` can inadvertently leak data.

Therefore:

1. Log only fields serving defined observability goals.
2. Exclude or mask sensitive data before writing.
3. Limit record size and depth to prevent oversized payloads, circular references, or `toString()` throwing errors.
4. Define log retention lifecycles and access controls.
5. Do not let telemetry break business contracts solely because logging failed, unless system policy intentionally requires it.

### 14.3. Distinguishing Static Metadata From Inferred Values

File/line names, signatures, and join point kinds attach to code structure. Yet labeling `status=success` can depend on how the application defines "success": returning normally does not automatically mean a distributed transaction committed in an external system.

Advice must pick **the right business boundary** before inferring dynamic state into a business event.

## 15. Common Mistakes

**"Static information is just the method name."** Insufficient. Consider join point kind, signature, declaring type, code location, and other metadata as appropriate.

**"The target object is part of the static signature."** Usually false. A signature only describes method/type; the concrete target object is invocation data. Runtime type can also differ from declaring type.

**"One shadow corresponds to exactly one advice run."** False. A code location can execute zero, many, or recursive times; dynamic pointcuts can also filter certain runs.

**"Before advice already knows the result and exception."** Not in the ordinary sense. Results and escaping errors are known only once the observed work runs, unless mocked/predicted by the advice itself.

**"If a source location exists in source code, runtime can always read that location."** Not guaranteed. Depends on debug metadata, tools, code generation, and transformations.

**"Method call and method execution share the exact same context."** Not necessarily. Calling side and execution body side can have different object roles, static locations, and available info.

**"Every runtime value is a mandatory field of a JoinPoint API."** False. Thread context, duration, correlation ID, or async completion results may require separate mechanisms.

**"Method metadata proves advice ran."** False. Verify whether the point is inside weaving/interception scope and matches the pointcut at runtime.

**"Logging all args/results gives the best debugging."** Unsafe and potentially very expensive. Selectively filter/mask data and bound sizes.

## 16. How to Self-Verify on a Program

When analyzing static and dynamic information of a specific join point, proceed in order:

1. **Choose the right point kind:** method call, execution, constructor, field access... depending on the tool.
2. **Identify static info:** full signature, declaring type, join point kind, code location if available.
3. **List actually available dynamic values:** objects, args, results/exceptions, and context at each advice stage.
4. **Separate caller side and target side:** especially with interfaces, overrides, proxies, or multiple call paths.
5. **Evaluate the pointcut:** static conditions select the right shadows; dynamic conditions select the right invocations.
6. **Check the execution path:** is the point actually woven/intercepted; are there direct or internal calls bypassing interception?
7. **Test at least two invocations with different data:** verify static metadata stays stable while dynamic values match each call.
8. **Test exception and async paths if applicable:** verify what advice receives at each stage.
9. **Test concurrency/recursion if relevant:** avoid mixing per-call state.

Illustrative test table:

| Case | Static metadata | Dynamic context | Expectation |
| --- | --- | --- | --- |
| `execute("X",1)` | Same signature | Args X,1; returns result | Accesses data specific to run X |
| `execute("Y",2)` | Same signature | Args Y,2; returns result | Does not mix with run X |
| `execute("BAD",-1)` | Same signature | Args BAD,-1; exception | Observes error path accurately |
| Call via another path | May share signature | Different invocation | Advice runs only if that path is supported |
| Two concurrent calls | Shared metadata | Separate contexts | Data does not interleave |
| Incomplete Future | Signature returns Future | Return is Future | Does not report task completion prematurely |

## 17. Practice Questions

**1. Can two calls to the same method have different static information?**

If they are the same join point kind at the same static location/definition, the corresponding metadata is generally identical; however, two **method-call shadows at different locations** or differing declarations/execution points can have different static information. Specify *which exact point kind* and *which location* are being compared.

**2. If a variable has type `Formatter` but points to `UpperFormatter`, what is static data and what is dynamic data?**

The type/signature describing the call site may be based on `Formatter.format(String)` on the calling side. The runtime `UpperFormatter` object is dynamic context. If observing the **execution** point of the implementation, static metadata of that point may attach to `UpperFormatter.format(String)`.

**3. A pointcut selects `transfer(String,long)` when `amount > 1000`. Two calls with 100 and 5000 share the same static signature—how many times does advice run?**

Under the hypothetical rule, advice runs only on the 5000 call **if** the join point is supported and the pointcut truly evaluates dynamic values as described.

**4. Why does `after-returning` on a Future-returning method not guarantee knowing the task's final outcome?**

Because when the method returns, the Future may not have completed yet. That is the result of *method execution*, distinct from the value/error of the work the Future represents later.

**5. Why should you not store a shared `currentArgument` variable inside an aspect for all calls?**

Because multiple invocations can run concurrently or nested; shared state can be overwritten, leading to wrong context. Store per invocation/task or synchronize purposefully.

**6. If the system can read `Method.getName()` yet advice does not run, what needs checking?**

Check the join point model, pointcut, path through proxy/weaving, scope of applied classes, dynamic conditions, and ordering/short-circuiting of outer advice. Reading metadata alone does not prove the call path was intercepted.

## 18. Conclusion

For any join point, always view it across **two complementary layers**:

- **Static information** identifies the execution point kind, structure/signature, declaring type, and code location when available. It determines *which points are candidates for selection* and supports expressing pointcuts.
- **Dynamic context** belongs to *each time that point actually occurs*: objects, parameters, state, results, exceptions, and relevant timing observations. It enables the aspect to act/record accurately per invocation.

One static location can spawn many runtime runs, two runs with the same signature can have different objects and outcomes, and not every call path is intercepted by AOP. Clearly understanding the **static shadow — dynamic occurrence — pointcut — advice — weaving** boundaries helps build accurate, testable aspects that preserve business semantics.