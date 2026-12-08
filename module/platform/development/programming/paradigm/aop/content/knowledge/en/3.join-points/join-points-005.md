# Exception Handler Join Points and Tool-Specific Limitations

## 1. Why Are Exception Handler Points Worth Studying as Join Points?

In Aspect-Oriented Programming (**AOP**), a **join point** is a location in the execution flow where an AOP mechanism may allow attaching additional behavior. Exception-related points are especially important because they determine *when an error is observed*, *who actually receives the error*, and *whether the error has been handled or continues propagating*.

Java clearly distinguishes two phenomena:

- **An operation ending with an exception:** the exception escapes the observed call/method; **after-throwing** advice can trigger at this boundary if the AOP technology supports it.
- **An exception handler being entered:** execution control enters a `catch` block matching the exception; in mechanisms that support **exception-handler join points**, entering this handler itself can be where advice runs.

These are **two different points**. An exception may be caught and handled inside a method so that the method returns normally: the handler ran, yet **there is no after-throwing event at that method's boundary**. Conversely, an exception escaping a method does not necessarily have a handler inside that method.

This topic focuses on properly understanding **exception handler join points**, what advice can know there, and **tool-dependent limitations** (proxies, weaving, join point models, exception types, asynchrony).

## 2. Reviewing the Exception Lifecycle in Java

Consider a conceptual program:

~~~java
String readValue() {
    try {
        return load(); // may throw IllegalStateException
    } catch (IllegalStateException problem) {
        return "fallback";
    } finally {
        release();
    }
}
~~~

Execution flow proceeds in steps:

1. `load()` is called inside `try`.
2. If `load()` succeeds, the `catch` block is skipped, while `finally` still executes before the method returns.
3. If `load()` throws `IllegalStateException`, Java searches for a compatible `catch` block in declaration order; the matching handler is entered.
4. The handler in the example returns `"fallback"`, then `finally` runs; provided `release()` does not throw, the method **returns normally**.
5. If there is no matching handler in the method, or the handler rethrows the error, the exception keeps propagating to outer callers.
6. If `release()` inside `finally` throws an exception, that new exception can change the observed outcome or even mask the earlier error. Hence the entire handling structure must be considered.

In Java, handler selection is based on exception type and compatibility with the `catch` declaration. For example, `catch (RuntimeException e)` can receive `IllegalArgumentException` or `IllegalStateException` because they are subtypes of `RuntimeException`. With multiple `catch` blocks, declaration order and language rules determine which handler is valid and chosen.

**A handler point is not where the exception was created with `throw`.** If a `throw` statement occurs in function A while the handling `catch` is in outer function B, the throw site and handler entry live in two different parts of the program.

## 3. Distinguishing Four Observable Event Types

| Event | When it occurs | Appropriate observation point | What cannot be inferred |
| --- | --- | --- | --- |
| **Throw** | Code executes `throw` or an operation causes an exception | Throw site (if supported by the mechanism) | Not yet known whether it will ultimately be handled |
| **Handler entry** | Control transfers into a matching `catch` | Exception-handler join point (if available) | Not yet known whether the handler will swallow, rethrow, or replace the error |
| **Exceptional method exit** | Exception escapes the observed method | `after throwing` advice at method execution/call | Does not see errors handled completely inside |
| **Normal method exit** | Method returns a result, including a fallback value after `catch` | `after returning` advice | Does not prove no exception occurred internally |

Example:

~~~text
Caller
  |
  +-> operation()
         |
         +-> riskyCall() ---- throws IllegalStateException ---+
         |                                                    |
         +<------------------- catch IllegalStateException <--+
         |                     [handler entry]
         |                     return "fallback"
         |
  <------ "fallback" (normal return)
~~~

At `operation()`, there is a **handler entry** and then a **normal return**. An aspect observing only `after throwing` at `operation()`'s boundary will not receive this error event. That does not mean the aspect malfunctioned; the pointcut simply targets **a different kind of join point**.

If the handler executes `throw e;`, the error can keep escaping and produce an exceptional exit event at the outer boundary. If the handler replaces it with a different exception, the outer call sees the new exception while the initial handler entry may observe the old one. Decide **whether you want to measure "an error occurred", "an error was handled", or "the operation ultimately failed"** before selecting a join point.

## 4. What Is an Exception-Handler Join Point Actually?

In an AOP mechanism supporting exception handler points, an **exception-handler join point** typically represents the moment control transfers to a selected `catch` handler in the program. This is a point tied to *exception-handling structure*, not merely to whether a method returns or throws.

Conceptual model:

~~~text
try {
    perform();
} catch (SpecificProblem problem) {
    // [handler join point: when this catch is entered]
    recover(problem);
}
~~~

Advice attached to this point can be designed to record error type, handler region name (if provided by the mechanism), trace details, or usage counts of the handler. However, check tool documentation for crucial details:

- **Is the "handler" join point kind supported?** A tool that only wraps methods via proxies generally has no join point inside a `catch` block.
- **Can handlers be selected by exception type?** If so, is selection based on the declared `catch` type, the runtime error type, or another criterion?
- **Where exactly does advice run?** Before the handler body, after the handler, or wrapping the handling? Do not assume all advice kinds are available on handler join points.
- **Which values are exposed to advice?** Are the exception variable, enclosing method signature, target, and other local variables visible? These are not guaranteed by default across tools.
- **What if advice throws an error?** It can disrupt the recovery the handler intended to perform; that alters program semantics.
- **Are compiler-generated and implicit handlers included?** Bytecode technology and compilation details can affect which points are actually observable.

Therefore, the accurate phrasing is: **handler is a join point kind that may be supported in some AOP models**. Not every AOP engine can intercept `catch`, and method-level `after throwing` cannot be treated as equivalent to a handler join point.

## 5. Limitations by How Aspects Are Combined Into the Program

### 5.1. Proxy-Based Mechanisms

A proxy sitting between caller and target can observe events of **calls through the proxy**: arguments, return values, and exceptions escaping from the call. Yet it typically cannot inspect individual statements inside the target, including `try`, `catch`, and internal handlers.

For instance, method `fetch()` throws an error, catches it internally, and returns `"cached"`. To a proxy wrapping `fetch()`, the outcome is simply **a successful call returning `"cached"`**. The proxy cannot know for sure whether a handler ran unless the target explicitly emits an event or another internal interception mechanism exists.

Familiar proxy limitations also include:

- Calls going straight to the target, bypassing the proxy, are not intercepted.
- Internal calls between methods via `this` may not pass through the proxy (**self-invocation**).
- Which methods can be intercepted depends on proxy technique: interfaces, classes, overridability, and access constraints. Do not apply one assumption across all proxy styles.
- A method-call proxy does not automatically add join points for constructors, field accesses, `throw` statements, or `catch` blocks.

### 5.2. Bytecode / Compile-Time Weaving Mechanisms

A weaving mechanism can insert behavior at deeper scope, including points inside method bodies **if its join point model supports them**. This capability must be verified explicitly rather than inferred from the name "weaver".

Tool-dependent factors include weaving time (compile-time, post-compile, or load-time), which classes are in weaving scope, whether third-party libraries are transformed, JDK-managed classes, and module/classloader boundaries.

A theoretical join point inside a class that is **not woven** still produces no advice. This commonly causes the misunderstanding "the pointcut is right, yet there is no log".

### 5.3. Pointcut Syntax and Advice Kind Limitations

Not every pointcut language has an operator for selecting handlers; not every advice kind applies to every join point kind. If you need to reference the exception in `catch`, verify the corresponding binding syntax. Do not use one technology's syntax to guess that another technology supports the same thing.

## 6. Java 17+ Example: Proving Handler Entry Differs From Exceptional Exit

The standalone runnable example below uses **pure Java**. The `HANDLER` line is called *explicitly inside `catch`* to simulate the "entering handler" event. The `RETURN` and `THROWING` lines are logged by a **JDK dynamic proxy**, representing what a proxy can observe at the method boundary. This is a mechanism simulation, not an implementation of a handler join point weaver.

Create file `ExceptionJoinPointDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class ExceptionJoinPointDemo {
    interface Work {
        String recover();
        String rethrow();
        String fail();
        String succeed();
    }

    static final class Core implements Work {
        private void onHandlerEntry(String where, Exception error) {
            System.out.println("HANDLER " + where + ": " + error.getMessage());
        }

        @Override
        public String recover() {
            try {
                throw new IllegalStateException("offline");
            } catch (IllegalStateException error) {
                onHandlerEntry("recover", error);
                return "cached";
            }
        }

        @Override
        public String rethrow() {
            try {
                throw new IllegalStateException("unavailable");
            } catch (IllegalStateException error) {
                onHandlerEntry("rethrow", error);
                throw error;
            }
        }

        @Override
        public String fail() {
            throw new IllegalArgumentException("invalid");
        }

        @Override
        public String succeed() {
            return "done";
        }
    }

    static Work observeCalls(Work target) {
        return (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(), new Class<?>[] { Work.class },
                (proxy, method, args) -> invokeObserved(target, method, args));
    }

    static Object invokeObserved(Work target, Method method, Object[] args)
            throws Throwable {
        try {
            Object result = method.invoke(target, args);
            System.out.println("RETURN " + method.getName() + ": " + result);
            return result;
        } catch (InvocationTargetException wrapper) {
            Throwable error = wrapper.getCause();
            System.out.println("THROWING " + method.getName() + ": "
                    + error.getClass().getSimpleName());
            throw error;
        }
    }

    public static void main(String[] args) {
        Work work = observeCalls(new Core());
        System.out.println("CALL recover: " + work.recover());
        try {
            work.rethrow();
        } catch (IllegalStateException error) {
            System.out.println("CALLER rethrow: " + error.getMessage());
        }
        try {
            work.fail();
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER fail: " + error.getMessage());
        }
        System.out.println("CALL succeed: " + work.succeed());
    }
}
~~~

Compile and run with Java 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 ExceptionJoinPointDemo.java
java ExceptionJoinPointDemo
~~~

Standard verified output after compilation:

~~~text
HANDLER recover: offline
RETURN recover: cached
CALL recover: cached
HANDLER rethrow: unavailable
THROWING rethrow: IllegalStateException
CALLER rethrow: unavailable
THROWING fail: IllegalArgumentException
CALLER fail: invalid
RETURN succeed: done
CALL succeed: done
~~~

Exact analysis of the four cases:

1. **`recover()`:** An `IllegalStateException` occurs, the `catch` handler is entered, and a fallback value is returned. The proxy observes **RETURN**, with no **THROWING** at `recover()`'s boundary.
2. **`rethrow()`:** The handler is entered and then rethrows the original exception. The proxy observes **THROWING** when the exception escapes the method. Both a handler join point and an exceptional exit event can occur in a single call.
3. **`fail()`:** An exception escapes the method with no internal handler. The proxy observes **THROWING**, while the caller catches the exception at a higher level.
4. **`succeed()`:** No exception. The proxy observes only **RETURN**.

Method `invokeObserved()` unwraps the `InvocationTargetException` created by reflection and rethrows the original cause. Without unwrapping, logs could mistake a business exception for a reflection API error. The example uses unchecked exceptions to avoid declaring `throws` in the interface; checked exceptions require a `throws` contract or explicit handling suited to the proxy.

Most importantly: **the proxy did not directly detect the `catch` statement at all**. We explicitly invoked `onHandlerEntry()` inside target code to illustrate the handler position. To intervene at handlers without editing business code directly, choose a tool with that capability and ensure the code region is actually woven.

## 7. How Do Catch Handler, After Throwing, Finally, and "Handled" Differ?

An **after-throwing** advice observes when the tracked join point terminates with an exception—for instance, a method execution throwing an error outward. A **handler join point** is the point when a specific `catch` block begins handling. **Finally** is a Java mechanism guaranteeing cleanup block execution within an enclosing `try`; it does not mean "a handler handled an exception".

A complex scenario:

~~~java
String load() {
    try {
        return readPrimary();
    } catch (IllegalStateException original) {
        logFailure(original);
        return readFallback(); // may throw another exception
    } finally {
        closeResource(); // may also throw an exception
    }
}
~~~

This is a **non-standalone illustrative snippet**: `readPrimary()`, `logFailure()`, `readFallback()`, and `closeResource()` represent application operations.

From this code you cannot conclude that every entry into `catch` results in a successful return. `readFallback()` might fail, or `closeResource()` might alter the outcome upon exit. Advice observing **handler entry** only knows the handler just started; advice observing **exceptional exit** at the end of `load()` sees the final escaping exception; advice observing **normal return** only knows there is a final result. These events have different meanings.

If the application uses `try-with-resources`, Java also manages exceptions thrown when closing resources and can attach closing exceptions as **suppressed exceptions** on the primary error. When auditing real root causes, check `Throwable.getSuppressed()` in appropriate cases rather than looking solely at the final exception's message.

## 8. Other Commonly Overlooked Limitations

### 8.1. Checked Exceptions, Unchecked Exceptions, and `Error`

`catch (Exception e)` does not cover every `Throwable` because `Error` is not a subclass of `Exception`. Selecting handlers requires understanding the exception type hierarchy. An `after throwing` advice can be configured to filter different error types depending on the tool. Do not assume "every failure is an Exception" when designing logging or metrics.

When a proxy handles a checked exception absent from the interface's `throws` signature, Java's proxy rules may force wrapping it. Software calling through the proxy may see **a different exception type than the original error**. Keep `throws` contracts clear, verify the actual exception type observed by callers, and distinguish target errors from errors originating inside advice.

### 8.2. Re-Throw, Error Translation, and Advice-Thrown Exceptions

If a handler runs `throw original;`, outer calls can receive the original cause again. If a handler runs `throw new DomainFailure(original);`, the outer event reflects the new exception with `cause` set to the old error. If advice itself throws an error while logging an audit record, that error can also cause the method to exit differently.

A handler point can observe the caught exception, **without guaranteeing prior knowledge of whether the handler will swallow or rethrow it**. To know the final outcome, observe the operation's completion boundary as well or have an event after handler execution, if supported by the technology.

### 8.3. Asynchrony: Errors Do Not Necessarily Escape at the Initial Call Site

A method may return a `CompletableFuture` immediately while the task running later fails. At that point, method `after returning` at Future creation time may already have run, while the task's actual outcome does not exist yet. The exception may be stored in the Future and surface only when awaiting/reading the result or in a completion callback.

To measure final task failures, observe the Future's completion point or where the exception is handled asynchronously. You cannot simply attach `after throwing` to the Future-returning method and expect to capture all inner task errors.

### 8.4. Tool-Visible Handlers vs. Author-Expected Handlers

The compiler can transform exception-control code, generating structures for `finally` or resource management. Some tools detect handlers only in woven classes; some intervene only at method boundaries; some have limits with library classes, classloaders, modules, or optimized bytecode.

Therefore, when testing handler join points, cross-check **which `catch` blocks are actually observed by the tool** rather than inferring from Java syntax. Even when the mechanism supports handler-type pointcuts, verify runtime types and compilation/weaving scope before trusting that every handler matches.

### 8.5. Data Policies and Secondary Errors

A handler may carry sensitive data in `message`, `cause`, or call parameters. Audit behavior at a handler should record minimal information, avoiding uncontrolled dumping of full payloads or stack traces. Meanwhile, if the event-recording mechanism itself fails, the system must have a policy preventing secondary errors from accidentally masking business errors or breaking recovery flow.

## 9. Choosing the Join Point Kind by Goal

| Observation goal | Which point to consider? | Why? |
| --- | --- | --- |
| Know whether a specific `catch` block was used | Handler entry if engine supports it, or explicit instrumentation | Event happens right when handling starts |
| Know whether an API call returned an error to the caller | Exceptional exit / `after throwing` at the API boundary | Measures failure per caller contract |
| Know error frequency even when recovered internally | Throw site or suitably broad, controlled handler point | Errors may be handled and never escape outward |
| Know whether a task ultimately succeeded | Task completion boundary or Future completion | A single `catch` does not decide final outcome |
| Ensure cleanup on both error and success paths | `finally` or equivalent advice within appropriate scope | Behavior needs to run on all exit paths from the scope |
| Track a specific recovery policy | Handler combined with handling outcome if observable | Handler entry alone does not prove successful recovery |

A practical workflow:

1. **State clearly which event to count:** error occurrences, handler entries, method failures, or final task failures?
2. **Select the point by event semantics**, not by similar-sounding advice names.
3. **Check tool capabilities:** which join points are supported, valid pointcut/advice names, bindable exception context, and weaving/proxy scope.
4. **Design observation boundaries:** avoid multi-counting one error as it bubbles through layers; decide whether recovered errors and unhandled errors should be separated.
5. **Test along real execution paths:** test handler swallowing errors, handler rethrowing, no internal handler, errors in `finally`, and async paths if the application uses them.
6. **Keep observation behavior safe:** do not alter exceptions, outcomes, or retry counts when the requirement is solely audit or metrics.

## 10. Essential Test Cases

| Case | Internal handler? | How does the method finish? | What to observe |
| --- | --- | --- | --- |
| No error | No | Normal return | No handler event |
| Recovered error | Yes | Fallback return | Handler event, no exceptional exit at that boundary |
| Rethrown error | Yes | Exits with exception | Handler event then exceptional exit |
| No matching internal handler | No | Exits with exception | Exceptional exit, outer caller may catch |
| Handler throws new error | Yes | May exit with new error | Distinguish original error and final error |
| `finally` throws error | Yes or no | May change final error | Root cause and cleanup error |
| Returns Future, error appears later | Maybe not at initial call | Method returns Future normally; task fails later | Observe completion, not just method exit |
| Direct call bypassing proxy | Depends on target | Per business logic | Do not expect proxy-only advice to appear |

Do not run unit tests solely on the advice function. With AOP, test **that the join point is actually selected and executed**. The easiest check runs the same target along two paths: calling through the advised boundary and calling directly, while verifying how many times the handler actually ran.

## 11. Common Misunderstandings

- **"Where there is a `throw`, there is definitely a handler join point there."** Incorrect; `throw` and `catch` are two different locations.
- **"After throwing catches every error that ever happened inside the method."** Incorrect if the error is handled internally and the method returns normally.
- **"Having a handler join point means advice knows recovery succeeded."** Incorrect; entering `catch` is only the start of handling.
- **"A proxy intercepts `catch` inside the target too."** Normally proxies see only the call boundary; weaving support or explicit event emission is needed to see inside handlers.
- **"Every AOP tool has handler pointcuts."** Join point models and pointcut languages are tool-dependent.
- **"Catching `Exception` means catching every `Throwable`."** `Error` is not under the `Exception` branch.
- **"An after-throwing on a Future-returning function always observes async errors."** The Future may report its failure only later.
- **"Logging inside advice cannot affect the program."** Logging errors, mutating arguments, transforming exceptions, or mis-proceeding can alter real behavior.

## 12. Self-Check Questions

**Question 1.** `read()` catches `IllegalStateException` internally and returns a fallback value. Does `after throwing` at `read()`'s boundary run for that error?  
**Answer:** No, if `read()` ultimately returns normally. The internal handler ran, but the exception did not escape the observed boundary.

**Question 2.** A handler receives an exception and executes `throw e;`. Which points can be observed now?  
**Answer:** Handler entry at the `catch` site if supported by the mechanism; thereafter exceptional exits at boundaries the error crosses where matching advice is attached.

**Question 3.** Why is calling through a dynamic proxy insufficient to observe every `catch`?  
**Answer:** A proxy intercepts at the call interface. A handler resolving completely inside the target creates no error-exit event at the method boundary.

**Question 4.** To measure the rate at which *asynchronous tasks ultimately fail*, what should be tracked?  
**Answer:** The final completion state of the task/Future, distinct from when the task-creating method returns.

**Question 5.** When choosing an AOP tool to advise handlers, what is the minimum you must verify?  
**Answer:** Whether the tool supports handler join points; whether pointcuts select the right handlers; whether advice/exception binding is supported; whether code containing handlers is in weaving scope; and actual results verified by running the program.

## 13. Takeaways

An **exception handler join point** is where the program *begins handling* an exception, distinct from the **throw site** and **method exceptional exit**. The ability to intervene directly at a handler depends on the join point model and techniques supported by the AOP tool. To track errors accurately, start from the event you want to observe, pick the right boundary, verify proxy/weaving capabilities, and thoroughly test recovery, rethrowing, cleanup errors, and asynchronous cases.