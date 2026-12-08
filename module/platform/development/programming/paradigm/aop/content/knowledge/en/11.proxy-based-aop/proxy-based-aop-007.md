# Interceptor Chains and the Continuation Mechanism in Proxy-Based AOP

When using a **proxy** to implement part of **Aspect-Oriented Programming (AOP)** behavior, a caller's invocation does not go straight to the business object; it first enters a **proxy object**. The proxy can execute multiple **interceptors** in order to record timing, check permissions, rate-limit, transform results, or manage context. Multiple interceptors arranged sequentially form an **interceptor chain**.

The essence of the chain is not merely calling functions one after another. **Each interceptor decides whether to forward the call to the rest of the chain, when to forward, how many times to forward, and what to do with results or exceptions.** This operation is commonly called **`proceed()`**, **`next()`**, or “invoke next” depending on the tool. Once the end of the chain is reached, the mechanism forwards the call to the **target method**.

To understand and apply it properly, distinguish:

- **Proxy:** the external entry point receiving the call and dispatching to interceptors or target.
- **Interceptor:** a functional layer capable of intervening around an invocation.
- **Invocation context:** information about the call, including method, arguments, target, and chain state if provided by the mechanism.
- **Proceed/next:** the step continuing to the next interceptor or target, **not necessarily** a direct call to the business method.
- **Join point/pointcut:** the model and conditions selecting points to intercept; proxies support only a specific set of points.
- **Target:** the actual business object invoked at the end when the chain permits continuation.

This lesson presents basic and advanced AOP concepts **in general**. There is no single standard for all interceptor signatures, argument passing, or whether calling `proceed` multiple times is allowed. The example uses Java 17 and JDK dynamic proxies to build a small model from scratch, allowing precise observation of principles without assuming it represents a specific framework's algorithm.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why an interceptor chain is a **nested structure** rather than a flat list of callbacks run top-to-bottom.
2. Trace the path **proxy → interceptor A → interceptor B → target**, and the return path **target → B → A → caller**.
3. Describe the role of the **invocation context**: method, arguments, target, cursor, and forwarding operation.
4. Distinguish calling `proceed` once, zero times, or multiple times, and their effects on core behavior.
5. Analyze how outer/inner interceptors observe results and exceptions at their **own boundaries**.
6. Evaluate placement order for authorization, caching, retry, transactions, timing, and logging.
7. Identify issues with **self-invocation**, direct target calls, non-proxied methods, recursion, nested proxies, and overloaded methods.
8. Write and run a Java 17 program with a complete interceptor chain, covering success, retry, error, and bypass branches.
9. Test preservation of results, exceptions, invocation counts, and interception scope.

## 2. What Is an Interceptor Chain?

An invocation can be modeled as:

```text
Client
  |
  v
Proxy
  |
  +--> Interceptor A: before
         |
         +--> proceed()
                |
                +--> Interceptor B: before
                       |
                       +--> proceed()
                              |
                              +--> Target.method()
                              |
                       <------+-- result / error
                       |
                  Interceptor B: after / catch / finally
                |
         <------+-- result / error
         |
     Interceptor A: after / catch / finally
  |
  v
Client receives result / error
```

The downward order is **A then B then target**. When the inner part returns, the upward order is usually **B then A**. If the target throws an exception, interceptors can observe it on the way back up and execute `catch`/`finally` according to each layer's structure.

This is why we often express it as:

```text
A(B(Target))
```

rather than thinking `A; B; Target; A; B` as completely separate functions. An interceptor may choose not to forward, or may forward multiple times; in that case control-flow structure changes.

### 2.1. How Does an Interceptor Differ From Advice?

**Advice** is the AOP concept for behavior added at a join point. An **interceptor** is typically a programming/runtime construct implementing that behavior, especially for method interception. They may correspond closely yet **are not absolute synonyms** in every system:

- Advice can be woven directly into bytecode without using a proxy.
- An interceptor can sit in a request- or event-handling chain without carrying a full AOP pointcut model.
- An around-style interceptor can organize before, after-returning, after-throwing, and finally in one structure.
- An AOP system may support more join-point types than proxy method calls, depending on technology.

Within this lesson, an interceptor chain is treated as **one way of implementing AOP via a proxy**.

### 2.2. Not Every Call Traverses the Chain

A `Service` object may simultaneously be held via two references:

```text
original  -> Service
proxied   -> Proxy -> Interceptors -> Service
```

If the client calls `original.execute()`, the proxy chain is not triggered. If it calls `proxied.execute()`, the call traverses the chain, provided the method is supported by the mechanism and permitted by filters.

A **seemingly valid pointcut** is not enough to guarantee advice runs. You must check where object references are supplied, method kinds, and concrete execution paths.

## 3. Components of an Invocation Context

An invocation context object may carry the following fields, depending on design:

| Data | Meaning | Note |
| --- | --- | --- |
| **Method/signature** | Intercepted method, parameter type list | Differs from runtime types of arguments |
| **Arguments** | Values passed into the invocation | May contain null or boxed wrappers |
| **Target** | Business object receiving the operation | Not necessarily identical to proxy |
| **Proxy/this context** | Proxy or external context | `this`/`target` semantics depend on model |
| **Interceptor list** | Interceptors applied in order | Order determines what each observes |
| **Current position** | Continuation index in the chain | Prevents unintentionally looping back to current interceptor |
| **Proceed/next** | Continues to the rest of the chain | Calls target when no interceptors remain |
| **Invocation metadata** | Operation name, target type, auxiliary data | Does not by itself prove data trustworthiness |
| **Context attributes** | Per-invocation state if supported | Must be safe under nesting/concurrency |

Not every field must appear in one API. Some mechanisms hide the cursor in a closure, some provide a `MethodInvocation` object, and others use a `next` function accepting arguments.

### 3.1. Method Signature vs. Runtime Arguments

Suppose an interface declares:

```java
void send(Object value);
void send(String value);
```

A call `send((Object) "A")` selects the declared overload `send(Object)` even though the actual argument is a `String`. An interceptor filtering by `args[0] instanceof String` may yield different results from a filter selecting signature `send(String)`.

When interception applies different policies per overload, inspect **declared parameter types, count, and order**; do not infer from runtime argument values.

### 3.2. Primitives, Boxing, and Null

In a JDK dynamic proxy, a method accepting `int count` still has signature `int.class`, yet when passed via `Object[] args`, the primitive value is represented as `Integer`. Do not cast a `Long` to `Integer` merely because both are numbers.

If a method takes no parameters, `args` may be `null` under the `InvocationHandler` contract. If it has one reference parameter whose value is null, `args` may be a one-element array `[null]`. These are two different cases.

An observational interceptor must not unbox a `null` `Integer` to `int`, as that causes an interceptor-induced `NullPointerException`.

## 4. The `proceed()` Mechanism: Stepping One Layer Deeper

Consider a chain with three interceptors A, B, C:

```text
A -> B -> C -> Target
```

At A, calling `proceed()` conceptually means **calling the remainder starting from B**. At B, continuing from C. At C, continuing into Target.

Conceptual pseudocode:

```text
invoke(position, invocation):
    if position == interceptorCount:
        return targetCall(invocation.arguments)
    interceptor = interceptors[position]
    return interceptor.around(
        invocation.withNext(() -> invoke(position + 1, invocation))
    )
```

This is **pseudocode**, not a unified Java/AOP API. The key idea is that the “next” callback **already knows the next position** so it does not loop back to the current interceptor.

### 4.1. Return Values Must Travel Back Through the Entire Chain

If the target returns `"OK"`, B can log it and return `"OK"`; A receives the result of **B(Target)**, not necessarily reading directly from the target.

If B modifies the result to `"CACHED"`, A will receive `"CACHED"`. Hence outer interceptors see **the result of the inner chain**, which can differ from the original target result.

### 4.2. Exceptions Also Propagate Upward

If the target throws `IllegalArgumentException`, C, B, and A can catch or propagate it. Yet if B catches the error and returns a fallback, A may observe a **success path**. If B itself throws from logging, A may see that error instead of the target's error.

You cannot assume every interceptor “will see the target's exception” when an inner interceptor alters control flow.

### 4.3. `finally` Order

An interceptor structured as:

```java
Object around(Invocation invocation) throws Throwable {
    acquireContext();
    try {
        return invocation.proceed();
    } finally {
        releaseContext();
    }
}
```

This is an **illustrative snippet**, where `Invocation`, `acquireContext`, and `releaseContext` belong to a hypothetical model. Cleanup runs when the `try` scope exits normally or via an exception. If `acquireContext()` throws **before entering `try`**, that `finally` block does not cover that error path. Identify which resources were acquired and must be released.

## 5. Proceeding Zero, One, or Multiple Times

An around-style interceptor can choose:

| Forwarding count | Common behavior | Risks or requirements |
| --- | --- | --- |
| **0** | Permission denial, cache hit, returning fallback | Target does not run; must be permitted by contract |
| **1** | Standard logging, timing, tracing | Forward results/exceptions faithfully |
| **Multiple** | Conditional retry, trying multiple strategies | Can multiply side effects and inner advice |

If the goal is purely technical logging, **a single `proceed`** is usually the safe choice. Forwarding multiple times does not merely “run logs multiple times”: it can **re-invoke the entire business logic**.

### 5.1. Subtlety: Mutable Cursor vs. Reusable Continuation

Two chain organizations deserve distinction:

- **Mutable incrementing cursor:** the same context object holds an advancing index. Calling `proceed` a second time on that context may jump to another position, skip interceptors, or be rejected; this depends on the implementation.
- **Fixed continuation to the tail:** each interceptor receives a context representing exactly “the remaining chain.” Calling `proceed` multiple times can re-run the tail from the same position, if the API allows.

Do not treat an example that implements multiple `proceed` calls as proof that every AOP tool shares that property. For real retries, verify the **continuation API's contract** and associated side effects.

### 5.2. Retries Can Repeat Inner Interceptors

```text
Audit(Retry(Metrics(Target)))
```

If `Retry` tries twice and each `proceed` traverses the tail again:

- **Audit** wrapping the outside is usually triggered once per logical request.
- **Metrics** sitting inside can run twice, measuring each attempt.
- **Target** can be called twice.

If reordered to `Retry(Audit(Metrics(Target)))`, audit can also run per attempt. This is the significance of **nested ordering**; there is no universal default order across all technologies.

## 6. Java 17 Example: Building a Complete Interceptor Chain

The example below implements an **interceptor chain model on top of a JDK dynamic proxy**, including:

- A `WorkPort` interface proxy and `WorkService` target;
- An invocation context carrying method, arguments, interceptor list, next index, and terminal call;
- Two `Trace` interceptors on the outside and inside;
- A `Retry` interceptor in between, retrying upon a defined transient error;
- A success path, a fail-first-then-succeed path, a non-retried error, and a bypass call.

**This is a standalone Java 17 program using no AOP libraries outside the JDK.** It demonstrates chain structure and `proceed`, not a weaver capable of intercepting every execution point.

Save everything in `InterceptorChainDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class InterceptorChainDemo {
    interface WorkPort {
        String execute(String id);
        String inspect(String id);
    }

    static final class WorkService implements WorkPort {
        private final Map<String, Integer> attempts = new HashMap<>();

        @Override
        public String execute(String id) {
            int n = attempts.merge(id, 1, Integer::sum);

            if (id.equals("again") && n == 1) {
                throw new IllegalStateException("temporary");
            }
            if (id.equals("bad")) {
                throw new IllegalArgumentException("invalid");
            }
            return "OK:" + id + "#" + n;
        }

        @Override
        public String inspect(String id) {
            return "LOOKUP:" + id;
        }
    }

    @FunctionalInterface
    interface Terminal {
        Object call() throws Throwable;
    }

    @FunctionalInterface
    interface Interceptor {
        Object intercept(Invocation invocation) throws Throwable;
    }

    static final class Invocation {
        final Method method;
        final Object[] arguments;
        final List<Interceptor> chain;
        final int nextIndex;
        final Terminal terminal;

        Invocation(Method method, Object[] arguments,
                   List<Interceptor> chain, int nextIndex,
                   Terminal terminal) {
            this.method = method;
            this.arguments = arguments;
            this.chain = chain;
            this.nextIndex = nextIndex;
            this.terminal = terminal;
        }

        Object proceed() throws Throwable {
            if (nextIndex == chain.size()) {
                return terminal.call();
            }
            Interceptor next = chain.get(nextIndex);
            Invocation remainder = new Invocation(
                    method, arguments, chain, nextIndex + 1, terminal);
            return next.intercept(remainder);
        }
    }

    static final class Trace implements Interceptor {
        private final String label;

        Trace(String label) {
            this.label = label;
        }

        @Override
        public Object intercept(Invocation invocation) throws Throwable {
            System.out.println("[" + label + "] before execute");
            try {
                Object result = invocation.proceed();
                System.out.println("[" + label + "] return " + result);
                return result;
            } catch (Throwable error) {
                System.out.println("[" + label + "] throw "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println("[" + label + "] finally");
            }
        }
    }

    static final class Retry implements Interceptor {
        @Override
        public Object intercept(Invocation invocation) throws Throwable {
            for (int attempt = 1; attempt <= 2; attempt++) {
                System.out.println("[RETRY] attempt " + attempt);
                try {
                    return invocation.proceed();
                } catch (IllegalStateException error) {
                    if (attempt == 2) {
                        throw error;
                    }
                    System.out.println("[RETRY] retry");
                }
            }
            throw new AssertionError("unreachable");
        }
    }

    static Object callTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static WorkPort wrap(WorkPort target, List<Interceptor> chain) {
        return (WorkPort) Proxy.newProxyInstance(
                WorkPort.class.getClassLoader(),
                new Class<?>[] { WorkPort.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("execute")) {
                        return callTarget(method, target, args);
                    }
                    Object[] values = args == null
                            ? new Object[0] : args.clone();
                    Terminal terminal = () ->
                            callTarget(method, target, values);
                    Invocation first = new Invocation(
                            method, values, chain, 0, terminal);
                    return first.proceed();
                });
    }

    public static void main(String[] args) {
        WorkService service = new WorkService();
        List<Interceptor> chain = List.of(
                new Trace("OUTER"), new Retry(), new Trace("INNER"));
        WorkPort proxy = wrap(service, chain);

        System.out.println("READY");
        System.out.println("RESULT " + proxy.execute("ok"));
        System.out.println("RESULT " + proxy.execute("again"));

        try {
            proxy.execute("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("ERROR " + error.getMessage());
        }

        System.out.println("LOOKUP " + proxy.inspect("x"));
        System.out.println("DIRECT " + service.execute("direct"));
    }
}
```

Compile and run commands:

```bash
javac -encoding UTF-8 InterceptorChainDemo.java
java InterceptorChainDemo
```

Exact expected stdout:

```text
READY
[OUTER] before execute
[RETRY] attempt 1
[INNER] before execute
[INNER] return OK:ok#1
[INNER] finally
[OUTER] return OK:ok#1
[OUTER] finally
RESULT OK:ok#1
[OUTER] before execute
[RETRY] attempt 1
[INNER] before execute
[INNER] throw IllegalStateException
[INNER] finally
[RETRY] retry
[RETRY] attempt 2
[INNER] before execute
[INNER] return OK:again#2
[INNER] finally
[OUTER] return OK:again#2
[OUTER] finally
RESULT OK:again#2
[OUTER] before execute
[RETRY] attempt 1
[INNER] before execute
[INNER] throw IllegalArgumentException
[INNER] finally
[OUTER] throw IllegalArgumentException
[OUTER] finally
ERROR invalid
LOOKUP LOOKUP:x
DIRECT OK:direct#1
```

### 6.1. Assembling the Chain and Starting a Call Are Two Separate Milestones

`List.of(new Trace(...), new Retry(), ...)` builds the interceptor list; `wrap(service, chain)` creates the proxy. At that point **no advice is triggered**. `READY` prints before any `[OUTER]` or `[INNER]` lines.

When `proxy.execute("ok")` occurs, the proxy's handler creates `Invocation` and calls `first.proceed()`. That starts traversing the chain.

### 6.2. Why Do OUTER and INNER Run in Reverse Order When Returning?

Because the list is wired as `OUTER -> RETRY -> INNER -> target`. OUTER calls forward to RETRY; RETRY calls forward to INNER; INNER calls target. After target returns, INNER runs `return/finally` first before OUTER receives the result.

`[OUTER] return OK:ok#1` does not appear immediately after `[OUTER] before`, because OUTER must wait for **the entire inner chain**.

### 6.3. Why Does INNER Run Twice While OUTER Runs Only Once for `again`?

`Retry` receives a context whose `nextIndex` points to INNER. In the sample program, the context holds an **immutable next index**. Each time Retry calls `invocation.proceed()`, a new `Invocation remainder` is created starting at INNER. Thus both attempts traverse INNER and target twice.

OUTER called `proceed()` **once** to enter Retry; it receives the outcome only after Retry finishes. So OUTER logs one `before` and one `return/finally` for the logical request `again`.

This model intentionally supports invoking the tail multiple times. Another AOP library may manage cursors/continuations under different rules; do not infer from this Java sample that a particular API supports retries via `proceed` in the exact same way.

### 6.4. How Does the `bad` Error Branch Differ From `again`?

The target throws `IllegalArgumentException("invalid")` for id `bad`. Retry only catches `IllegalStateException`, so it **does not retry** this error. INNER logs `throw` and `finally`; the exception propagates through Retry and OUTER; OUTER also logs `throw/finally`.

The caller receives the exact message `invalid`. The example merely illustrates error-type selection; in real systems, **do not assume every `IllegalStateException` is a safe transient error to retry**. Inspect contracts and possible side effects.

### 6.5. Two Paths That Do Not Trigger the Chain

`proxy.inspect("x")` still reaches the proxy handler yet is forwarded directly because the condition in the sample only selects `execute`. It returns `LOOKUP:x` with **no interceptor logs**.

`service.execute("direct")` calls the original target directly, bypassing the proxy and the entire chain. It returns `OK:direct#1` without `[OUTER]` logs. This is a limitation specific to **proxy-based AOP**, not a claim that every bytecode weaver behaves the same way.

### 6.6. Notes on State in the Example

The `HashMap` tracking attempt counts per id merely simulates an operation failing transiently on the first attempt. The program runs sequentially. It **does not** guarantee thread safety or business deduplication. In real software, use concurrency-safe state at the true owner of business effects.

`args.clone()` creates a shallow copy of the argument array without making referenced objects inside immutable. The terminal in the sample calls the target with the chosen array once; the example **does not support mutating arguments via `proceed(newArgs)`**. To add argument replacement, define a clear validation contract for parameter counts/types.

## 7. Why Must the Invocation Context Know “the Remainder”?

An error-prone implementation holds a **shared mutable cursor**:

```text
class Invocation:
    index = 0

    proceed():
        current = chain[index]
        index++
        return current.invoke(this)
```

This is **hazardous pseudocode**, not a complete Java API. If an interceptor calls `proceed` the first time, the cursor advances across the tail. When it calls `proceed` a second time, the cursor may already point to the terminal or past the end of the chain; inner interceptors then **do not re-run as on the first attempt**.

Depending on design goals, tools may:

- Forbid calling `proceed` multiple times;
- Treat the cursor as single-use state;
- Clone the context or create a fresh continuation per call;
- Provide a dedicated API to re-execute the tail.

**Lesson:** do not build retries by guessing the cursor will “rewind automatically.” Understand the implementation mechanism and test execution counts of **each interceptor** as well as the target.

### 7.1. Why Does the Example Use an Immutable `nextIndex`?

In the example, the context passed to Retry holds the index starting at INNER. When calling `proceed()`, it **creates a new context** for INNER with an incremented next index. Retry's own context does not mutate `nextIndex`. Consequently, when Retry calls `proceed()` a second time, the same tail is traversed again.

This was chosen to clearly demonstrate retry semantics, not as a universal requirement for every AOP system.

### 7.2. Per-Invocation Context Is Not a Global Variable

Each call to the proxy in the example allocates a fresh `Invocation`. `nextIndex` and `values` belong to that call. Replacing them with shared fields on a singleton interceptor to store “current method” or “current arguments” allows two threads to overwrite each other's data.

Even when the interceptor list is immutable, **individual interceptor objects** can hold mutable state. Thread safety must be guaranteed by design; using `List.of` does not imply all components are concurrency-safe.

## 8. Interceptor Ordering: Alters Behavior, Not Just Logs

Consider three policies:

- **Authorization:** reject callers lacking permission.
- **Cache:** return existing data without calling the target.
- **Audit:** record events matching requests.

If arranged as:

```text
Cache(Authorization(Target))
```

a cache hit can **return immediately** without calling `proceed`, so the inner Authorization logic **does not run**. If policy requires authorizing **every** access, this order can be wrong.

Conversely:

```text
Authorization(Cache(Target))
```

gives permission checks a chance to run before caching. Even so, still verify whether cached entries are partitioned by user/permissions.

### 8.1. Retries and Transactions

```text
Retry(Transaction(Target))
Transaction(Retry(Target))
```

In the first structure, each attempt can open a fresh transaction scope if the Transaction interceptor re-runs. In the second, multiple attempts can sit inside the same transaction scope.

There is no universally right option: transaction status after errors, retry conditions, and external side effects all matter. Some errors mark the current transaction rollback-only; retrying inside the old scope can be unsafe.

### 8.2. Timing and Metrics

```text
Timer(Retry(Target)) -> usually measures the entire request including retries
Retry(Timer(Target)) -> Timer can measure each attempt
```

When reporting, distinguish **logical requests**, **attempts**, and **committed effects**. Two `proceed` calls can create two side effects; one success log in an outer interceptor does not prove only one effect occurred.

### 8.3. Tracing and Context

An interceptor can open a trace span before `proceed` and close it in `finally`. Outside retry, it observes the whole request; inside retry, it can create per-attempt spans. Manage context lifecycles carefully and avoid storing per-call context in global fields that other threads can overwrite.

When async tasks switch to another thread, context does not automatically propagate merely because `proceed` ran on the initial thread.

## 9. Return Values, Exceptions, and Preservation Obligations

An **observational** interceptor should not alter the contract. Conceptual structure:

```text
before(context)
try:
    result = proceed()
    afterReturning(result)
    return result
catch error:
    afterThrowing(error)
    throw error
finally:
    cleanup()
```

This is **AOP pseudocode**, not a standalone program. If `afterReturning` or `cleanup` throws an error itself, the result/error seen by outer interceptors can change; hence an observational-failure handling policy is required.

### 9.1. Normal Return Differs From Business Success

A target may return `Result.failure("DECLINED")` without throwing an exception. To an interceptor, that is a **normal return path**. It does not confirm payment succeeded. Audit advice must inspect the result contract or business status, not merely return/throw branches.

### 9.2. Exceptions Wrapped When Using Reflection

In the sample code, `Method.invoke` can wrap target errors in `InvocationTargetException`. `callTarget` extracts `wrapper.getCause()` to propagate the original error. Thus interceptors see `IllegalArgumentException` rather than only the reflection wrapper.

However, errors thrown **inside an interceptor itself** (bad cast, null dereference, or logging error) do not come from the target. Diagnostics should distinguish which layer originated the error.

### 9.3. `void` and Primitive Returns

When a JDK dynamic proxy intercepts a method returning `int`, the handler still returns `Object`; the proxy runtime must unbox from the matching wrapper. Returning `null` for `int` can throw `NullPointerException`; returning the wrong type can throw `ClassCastException`. `void` methods have their own return convention in the handler API.

An around interceptor must not return `null` as a default for all methods without inspecting signatures.

### 9.4. `finally` Also Has Limits

Cleanup in `finally` runs when control leaves `try` via normal return or throw, yet does not prove the resource was acquired beforehand, and is not guaranteed if the process is forcibly terminated. If cleanup throws a new error, it can mask the business error. For `AutoCloseable` resources, try-with-resources helps handle close errors and suppressed exceptions properly when applicable.

## 10. Caching, Short-Circuiting, and Skipping `proceed`

An interceptor can skip calling `proceed` when a usable result is already available:

```text
intercept(invocation):
    if hasAuthorizedCachedResult(invocation):
        return cachedResult
    return proceed()
```

This is pseudocode. Checks required:

1. Is the cache hit valid for the request's **permissions, tenant, and state**?
2. Is there any business obligation that must run even on a cache hit?
3. Do bypassed inner interceptors contain mandatory auditing or security checks?
4. Is the cached return value compatible with the signature and contract?
5. If the target has side effects, does skipping the target corrupt business state?

**Skipping `proceed` is a decision that alters execution flow**, not a “free” optimization. For write methods, short-circuiting can be very dangerous unless explicitly defined as valid behavior.

## 11. Multiple `proceed` Calls and Duplicate Side-Effect Risks

A retry interceptor can invoke the tail multiple times upon errors. Yet a timeout does not prove the prior attempt produced no effect.

Example:

```text
Attempt 1:
    Server creates payment record
    Network response is lost
    Client observes timeout

Attempt 2:
    Same logical request sent again
    Server may create second payment record
```

Safe retries may require a durable **idempotency key** at the effect owner, duplicate detection policies, and reconciliation for uncertain outcomes.

Do not catch every `RuntimeException` and retry; invalid-data errors, security errors, and post-commit failures have different meanings. Define:

- Which errors are retryable;
- Maximum attempts and deadline;
- Backoff/jitter where appropriate;
- A key bound to the logical request, unchanged across attempts;
- Handling of “in progress”, payload conflicts, and ambiguous outcomes;
- Transaction boundaries and resource lifecycles per attempt;
- Audit trails separating logical requests, attempts, and real effects.

The Java example above uses `IllegalStateException` solely as a **simulated transient failure signal**. It does not implement safe retries for payments or distributed systems.

## 12. Proxy Bypass, Self-Invocation, and Recursion

### 12.1. Direct Target Calls

If code holds `target` alongside `proxy`, calling `target.execute()` skips the proxy's interceptors. Therefore components subject to policy must receive the **appropriate proxy reference**, not the raw object.

### 12.2. Self-Invocation

In many proxy models wrapping a target object, when a target method calls `this.otherMethod()`, the internal call executes directly on `this` and **does not loop back through the proxy**. Even if `otherMethod` matches the name/signature criteria, the proxy's interceptor chain may not run.

This behavior varies between proxy types and bytecode weaving. Do not try to fix it by widening pointcuts; understand the **call path** being bypassed.

### 12.3. Calling the Proxy Itself From an Interceptor

A dangerous design bug is an interceptor calling `proxy.execute()` again instead of `invocation.proceed()`:

```text
proxy.execute()
  -> interceptor
       -> proxy.execute()
            -> interceptor
                 -> ...
```

The call restarts **from the beginning of the chain**, risking infinite recursion or multiplied side effects. `proceed` means **advancing to the remainder**, not re-entering the external entry point.

### 12.4. Nested Proxies

Two independent proxies wrapping the same target can introduce more interception layers than expected. If each layer retries or logs, execution counts can multiply. Distinguish **two interceptors in one chain** from **two chains across two different proxies**; ordering and scope can differ.

## 13. Differences Across AOP Technologies to Verify

Different proxy-based mechanisms may vary in:

- Supporting **interface** vs. **class** proxies;
- Which kinds of methods can be intercepted;
- Where named pointcuts, annotation matching, or signature filtering are provided;
- Whether arguments can be replaced in `proceed`;
- Whether calling `proceed` multiple times is allowed or rejected;
- Managing the **cursor** with mutable state vs. fresh continuations;
- Special rules when generic methods emit bridge methods;
- Determining interceptor order from configuration or registration;
- Wrapping and propagating exceptions under specific API contracts;
- Handling `Object` methods, default methods, and class loaders.

Do not use properties of **JDK dynamic proxies** in the example to assume every AOP system works identically. For critical policies, consult the documentation and write tests for the actual technology deployed.

## 14. Designing Practical Interceptors

### 14.1. Clarity of Responsibility

An interceptor should have a clear purpose: permission check, timing, tracing, caching, retry, or translation. If one interceptor simultaneously allocates resources, retries, translates errors, and logs audits, determining ordering and error paths becomes difficult.

Separating policies does not mean they are wholly independent: they require a **composition contract** covering order, outcomes, and lifecycles.

### 14.2. Do Not Store Invocation Data in Shared Fields

Avoid this pattern:

```java
class BadInterceptor {
    String currentId;
    // before: currentId = requestId
    // after:  log(currentId)
}
```

This is **non-standalone illustrative code**. If multiple threads share one interceptor instance, call A can read call B's `currentId`. Per-invocation local variables/context are safer for isolation; still inspect mutable objects referenced inside.

### 14.3. Do Not Mutate Data Just for Logging

If a policy only measures duration, the interceptor must not alter arguments, invoke the target multiple times, or change the result. If a policy legitimately transforms inputs, validate types, permissions, normalization, and the operation's business contract.

`args.clone()` only clones the **array**, without making objects inside immutable. An interceptor can still mutate caller objects if it writes into their state.

### 14.4. Select the Right Method and Overload

`method.getName().equals("execute")` suffices when only one overload with that name exists. In systems with `execute(String)`, `execute(Object)`, and `execute(String,int)`, filtering by name alone is too broad. Filter also by declared parameter types and parameter count/order when targeting a specific overload.

## 15. Testing the Chain Properly, Not Just Final Results

Suggested test table:

| Scenario | What to Verify |
| --- | --- |
| Single success | OUTER before → INNER before → target → INNER return/finally → OUTER return/finally |
| Target throws non-retried error | Both INNER/OUTER handle error; original error preserved |
| One retry | INNER/target run twice per continuation semantics; OUTER once |
| Interceptor skips `proceed` | Target and inner interceptors do not run |
| Interceptor calls `proceed` multiple times | Execution counts of each component match; no unintended effects |
| Method outside pointcut | Does not enter unrelated chain |
| Direct target call | Does not receive proxy advice |
| Self-invocation | Confirm whether the call path bypasses |
| Multiple overloads | Pointcut does not mismatch |
| Returning primitive/`null`/`void` | Result through proxy has right type |
| `InvocationTargetException` | Original exception propagates |
| `finally` or logging throws | Does not mask original error against contract |
| Multiple threads | Context/cursor never leaks across concurrent invocations |
| Cache early return | Mandatory policies are not bypassed |
| Retry outside/inside transaction | Resource scope and attempt counts are right |

### 15.1. Why Comparing Results Alone Is Not Enough

If a caller receives `OK` after two attempts, a test asserting only `equals("OK")` still passes even if business code wrote data twice. Measure **target call counts, attempt counts, and confirmed effects**.

Also write negative tests: a method outside the pointcut **must not** receive logs/advice. This catches overly broad filters and misordered configurations.

### 15.2. How to Diagnose Missing Logs

1. Check whether the caller holds **the proxy or the original target**.
2. Verify the method is within the set supported by the proxy/interceptor.
3. Verify signature/argument filters match.
4. Check whether an outer interceptor returned early without calling `proceed`.
5. Identify the number of proxy layers and the effective chain order.
6. Check for self-invocation or calls through `this` fields.
7. Check whether an error branch aborted before inner advice was entered.
8. Check whether errors in logging/binding itself broke flow before reaching the target.
9. Use integration tests to distinguish **pointcut matched**, **crossed proxy**, and **advice actually ran**.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking interceptors run flatly in one direction | Misunderstands after/catch/finally order | View nested structure `A(B(Target))` |
| Thinking `proceed` always calls target immediately | Ignores inner interceptors | Understand `proceed` calls **the rest of the chain** |
| Sharing an uncontrolled mutable cursor | Retries skip inner layers or land at wrong index | Follow API rules, use proper continuations |
| Calling proxy from inside an interceptor | Risks infinite recursion | Call `proceed`/next properly |
| Calling `proceed` multiple times for logging | Can duplicate side effects | Default to once for observational advice |
| Retrying every error | Retries permanent errors, creates load | Filter errors and enforce limits/reconciliation |
| Placing Cache before Authorization without permission checks | Can return data while skipping checks | Define security precedence |
| Failing to verify proxy reference | Calls bypass advice | Manage object provisioning explicitly |
| Confusing overloads via runtime types | Applies policy to wrong method | Inspect declared signatures |
| Swallowing exceptions and returning null | Breaks contract, risks primitive NPE | Preserve errors or define explicit fallbacks |
| Storing request ID in singleton field | Data mixes across threads | Use per-invocation context |
| Assuming success log means single effect | Misses double commits | Verify business state |
| Treating proxies as bytecode weaving | Assumes interception of fields/constructors | Verify supported join-point kinds |

## 17. Applied Exercises With Answers

### Exercise 1 — Outbound and Return Order

Chain `A(B(C(Target)))` has three interceptors all logging before and after, each forwarding once. If Target returns normally, what is the order?

**Answer:** A-before, B-before, C-before, Target, C-after, B-after, A-after. It is a nested structure, not A-before, B-before, C-before, A-after, B-after, C-after.

### Exercise 2 — Short-Circuiting

A cache interceptor returns a result without calling `proceed`. Which components run?

**Answer:** Interceptors **outside the cache** can run and receive the cached value; interceptors **inside** and the target do not run for that call. If permission checks sit inside the cache, they risk being skipped.

### Exercise 3 — Retry and Scope

With `Audit(Retry(Metrics(Target)))`, Retry calls `proceed` twice and the continuation allows re-running the tail. How many times do Audit and Metrics run?

**Answer:** Audit usually triggers once on the outside; Metrics can run twice, once per attempt; Target can also run twice. Verify the `proceed` API of the technology in use.

### Exercise 4 — Post-Commit Error

Target creates a transaction and then times out. A retry interceptor calls `proceed` again. Why can't this be assumed safe?

**Answer:** A timeout can occur after the transaction already produced its effect. The next attempt can create a second effect. Idempotency at the effect owner and reconciliation of ambiguous outcomes are required.

### Exercise 5 — Calling the Proxy From Advice Itself

An interceptor calls `proxy.execute()` instead of `invocation.proceed()`. What likely happens?

**Answer:** The call restarts at the outer entry point, re-triggering the interceptor itself and risking recursion or duplicated processing. `proceed` must target the next segment of the chain.

### Exercise 6 — Concurrent Context

A singleton interceptor stores `currentMethod` and `currentArgs` in fields for post-call use. Why is this unsafe?

**Answer:** Two threads can overwrite the same fields. Keep state per invocation or pass lifecycle-scoped context, while also examining mutable objects inside.

### Exercise 7 — Recovered Exception

An inner interceptor catches the target's error and returns a fallback. Will an outer interceptor necessarily see after-throwing?

**Answer:** No. From the outer interceptor's boundary, the inner part **returned normally** due to the fallback, so the outer interceptor can see the return branch. Evaluate each interceptor's execution boundary.

### Exercise 8 — Proxy Bypass

A service has `outer()` calling `this.inner()`. Does a proxy wrapping the target object definitely intercept the `inner` call?

**Answer:** No. In many proxy models, self-invocation executes directly on the target without going back through the proxy. Check the technology or adjust the call boundary accordingly.

### Exercise 9 — Context Distinction

A JDK proxy receives an `int` argument via `Object[]`. What value type typically appears in the array element and what appears in the declared signature?

**Answer:** The array element uses wrapper `Integer`, while `Method.getParameterTypes()` still shows `int.class`. Do not conflate boxing with overloads.

## 18. Key Takeaways

- **Proxy is the entry point**, interceptors are intervention layers, and `proceed` advances to **the rest of the chain**.
- The chain is **nested**, so before and after orderings usually mirror each other.
- **Invocation context** belongs to one invocation and carries method/arguments/target/continuation position per supported model.
- Interceptors can return early, proceed once, or proceed multiple times **if the API permits**; each choice changes observable behavior.
- **Retries can re-run inner interceptors and the target**, leading to repeated side effects; examine idempotency and business boundaries.
- **Interceptor order is part of the contract**: cache, authorization, retry, transaction, timing, and auditing can change meaning when reordered.
- **Proxies have bypass paths** via direct target calls or self-invocation skipping the intermediary; do not assume interception of constructors/field access.
- Observational advice should preserve **arguments, results, exceptions, and execution counts**; run positive and negative tests on real call paths.
