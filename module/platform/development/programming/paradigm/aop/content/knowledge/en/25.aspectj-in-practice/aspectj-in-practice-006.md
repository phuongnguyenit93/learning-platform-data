# Before, After, Around Advice and the Proceed Call: Illustrating AOP with AspectJ

## 1. Learning Objectives

In Aspect-Oriented Programming (AOP), a cross-cutting concern such as logging, timing measurement, access control, or metric collection often appears at many different places in business code. **Advice** is the behavior that an aspect inserts at **join points** selected by a **pointcut**.

Four common advice mechanisms are:

- **Before:** runs prior to the selected join point.
- **After:** runs after the join point; in AspectJ, distinguish finally-style after, after returning, and after throwing.
- **Around:** wraps the join point, able to execute before and after, observe or alter the result, and even decide whether to continue the join point.
- **Proceed:** the dedicated mechanism inside around advice to continue the execution lying inside the advice along the woven chain.

The goal of this lesson is not just memorizing syntax, but understanding **what is guaranteed, what can change, when proceed must be called, and why omitting/duplicating proceed can break business contracts**.

The examples use **AspectJ** as a concrete illustration of basic and advanced AOP. The concepts of advice, join point, and pointcut have general meaning in AOP, while syntax and join point sets depend on the implementation mechanism.

## 2. Three Concepts to Understand Before Reading Code

**Join point** is a specific point during execution recognized by the AOP mechanism: for example, method execution, method call, object creation, field access, or exception handling (depending on the AOP technology's capabilities).

**Pointcut** is a condition selecting join points where advice should apply. A simple AspectJ pointcut:

~~~java
// Example of a pointcut expression, not a standalone Java program.
execution(String Work.transform(String))
~~~

The expression targets the **execution** of method `Work.transform` taking a `String` and returning a `String`. This is not an ordinary Java statement; it belongs to AspectJ's pointcut language. The same method can be called from many places, while an execution join point pertains to executing the method body.

**Advice** is the logic woven into matching points. In code-style AspectJ, an aspect is declared in a source file with its own syntax, such as:

~~~java
// AspectJ syntax snippet in a .aj file, not standalone compilable with javac.
public aspect TraceAspect {
    before(): execution(void Work.open()) {
        System.out.println("BEFORE open");
    }
}
~~~

**Weaving** is the process of integrating aspects into the program so that when a join point occurs, advice is invoked properly. AspectJ can weave at compile time, post-compile, or during class loading, depending on configuration. In the main example, we use **compile-time weaving with the `ajc` compiler**.

### Distinguishing `execution` from `call`

Two easily confused pointcuts:

~~~java
// AspectJ pointcut syntax, not standalone Java.
execution(* Work.transform(..))
call(* Work.transform(..))
~~~

- `execution` targets **executing the method body**, so it can cover different callers when the code is properly woven.
- `call` targets **sites issuing the call**, i.e., call sites; coverage depends on whether those call sites are woven.
- A call from unwoven code may not trigger `call` advice; that does not mean `execution` advice on the woven body is skipped as well.
- A class merely referencing or receiving a `Method` object does not necessarily create a corresponding `call` or `execution` join point.

When evaluating whether advice covers the behavior to control, you must identify the **join point kind and weaving scope**.

## 3. Before Advice: Runs First, Yet Does Not Automatically Handle Results Afterward

Before advice executes before the join point it wraps according to the active advice ordering:

~~~java
// AspectJ syntax in a .aj file.
before(): execution(void Work.open()) {
    System.out.println("BEFORE open");
}
~~~

If `Work.open` starts by printing "WORK open", we get "BEFORE open" before "WORK open", assuming no other advice alters the order.

Suitable uses:

- Recording a start event, capturing an entry timestamp.
- Checking access conditions before a sensitive operation occurs.
- Initializing context or validating arguments per policy.
- Counting join point entries.

Limitations:

- Before advice **does not have access to the return value** or exceptions that arise after the target runs.
- Before does not directly decide whether to proceed like around with `proceed`. However, if the before advice itself throws an exception, execution can be aborted **before the target**, so advice must not be treated as incapable of affecting control flow.
- If a logger inside before throws an exception, an otherwise valid call can be blocked. For best-effort logging, isolate logging errors; for access control, intentional denial is policy-driven behavior.
- When multiple aspects exist, ordering among before advice must be understood via precedence rules, not arbitrary file ordering.

A before advice is well suited for checking permissions **before** invoking a target, provided the pointcut genuinely covers all paths needing protection.

## 4. After Advice: Three Variants with Different Semantics

In AspectJ, "after" is not just a single kind. Three cases must be mastered.

### 4.1. `after()` — `finally` Semantics

~~~java
// AspectJ syntax.
after(): execution(void Work.finish()) {
    System.out.println("AFTER finally");
}
~~~

This kind of after runs when the join point exits normally **or** throws an exception, once control flow has reached the corresponding advice. It resembles a `finally` block around the join point.

Uses: releasing a scope or recording that the call ended, regardless of success or failure. Limitation: the advice itself can throw an error and mask the business result/exception; cleanup must be designed safely and preserve error policies.

Do not automatically log "operation succeeded" in a finally-style after: the target may have ended with an exception.

### 4.2. `after() returning` — Only on Normal Completion

~~~java
// AspectJ syntax.
after() returning(int value): execution(int Work.count()) {
    System.out.println("AFTER returning: " + value);
}
~~~

This variant runs only when the join point finishes **normally**. The return value can be bound to record, measure, or inspect as required.

Notes:

- The target's return value is observed via the binding variable; do not assume this advice can arbitrarily alter the target's result like around.
- For `void` methods, `after returning` can still be used without binding a return value.
- If a method returns a pending `CompletableFuture`, that is still a **normal method return**, not proof that the asynchronous operation succeeded.
- `after returning` advice itself can throw an exception and alter what the caller receives. Preserving semantics is the aspect's responsibility.

### 4.3. `after() throwing` — Only When the Join Point Throws an Exception

~~~java
// AspectJ syntax.
after() throwing(IllegalArgumentException error):
        execution(void Work.fail()) {
    System.out.println("AFTER throwing: " + error.getMessage());
}
~~~

This variant is selected when the join point exits via an exception compatible with the binding type, here `IllegalArgumentException`. If the target throws an incompatible exception type, advice with this binding does not run. `Throwable` can be used for broader scope, provided business errors and fatal errors are handled properly.

Uses: recording synchronous failure causes, counting errors by type, or adding operational context. If only observing, it is best **not to replace the original exception**. If the logger inside `after throwing` throws another exception, the caller may lose the root cause.

**`after throwing` on method execution does not automatically catch errors arising later inside callbacks or futures.** Those errors require hooks or pointcuts at the corresponding boundaries.

### Brief Comparison Table

| Advice Kind | Execution Condition | What Is Known at That Moment? | Common Mistakes |
| --- | --- | --- | --- |
| `before` | Prior to the corresponding join point | Arguments and entry context | Failing logger blocks target |
| `after()` | Join point ends, normal or exceptional | Synchronous call has exited | Logging "success" right after a failure |
| `after() returning` | Join point returns normally | Can bind return value | Confusing returning a future with business success |
| `after() throwing` | Join point exits via matching exception | Can bind throwable | Logger masks original exception |
| `around` | Wraps continuation when advice runs | Can observe before/after, return, throw | Skipping `proceed`, multiple `proceed`, altering contract |

## 5. Around Advice and `proceed`: The Most Powerful Tool, and Easiest to Misuse

Around advice replaces a segment of control flow with aspect-defined code. It typically follows the pattern:

~~~java
// AspectJ syntax fragment, not standalone Java.
String around(): execution(String Work.transform(String)) {
    System.out.println("AROUND enter");
    String result = proceed();
    System.out.println("AROUND exit");
    return result;
}
~~~

When the `Work.transform` join point executes:

1. Around advice is entered.
2. "AROUND enter" is printed.
3. **`proceed()`** continues execution inside the advice: usually reaching the target, yet possibly passing through lower-precedence advice.
4. Once that inner execution returns, the advice prints "AROUND exit".
5. The advice returns the value to the caller.

Important distinction: **`proceed` does not mean "call the target directly and skip all other advice."** It continues along the woven execution chain according to precedence order. If an inner around advice returns a result without calling `proceed`, the target may not run.

### 5.1. Skipping `proceed`

~~~java
// Illustrative fragment; valid only when policy allows short-circuiting.
String around(): execution(String Work.transform(String)) {
    return "CACHED"; // Does not call proceed().
}
~~~

This mechanism enables caching, execution denial, fallbacks, or synthetic responses. Yet if the target has side effects, skipping it can be a serious business behavior change.

Questions to answer before short-circuiting:

- Must the target run at least once according to its contract?
- Is the cached state valid for the current context/user?
- Should inner advice still run when `proceed` is skipped?
- Is mandatory auditing required before returning a substitute result?
- For security advice, is skipping `proceed` an intentional denial or accidental?
- Is the return value valid in type, nullability, and semantics?

### 5.2. Calling `proceed` Exactly Once

If the goal is purely observation, normal around advice should call `proceed` **exactly once**, preserve return values/exceptions, and avoid side effects affecting the caller:

~~~java
// Illustrative AspectJ syntax fragment; recordStart/recordEnd assumed defined.
String around(): execution(String Work.transform(String)) {
    recordStart();
    try {
        return proceed();
    } finally {
        recordEnd();
    }
}
~~~

Ensure `recordStart`/`recordEnd` do not throw errors outside policy; if `recordEnd` throws inside `finally`, it can mask the target's return value or exception. That is why "calling `proceed` once" is only **part** of transparency.

### 5.3. Calling `proceed` Multiple Times

~~~java
// Illustrative fragment for retry mechanism; dangerous with side effects.
String around(): execution(String Work.transform(String)) {
    try {
        return proceed();
    } catch (TransientFailure failure) {
        return proceed();
    }
}
~~~

Above, `TransientFailure` is an illustrative application-defined exception type. If the first attempt wrote data and then threw an error, the second attempt might write again. Retries require bounding attempts, duration, error conditions, idempotency, and interruption/cancellation policies.

An aspect used purely for tracing must never accidentally call `proceed` twice. Never assume `proceed` runs once by default: **only when code actually invokes it** does inner execution continue.

### 5.4. `proceed` Throwing an Exception

If the continuation throws an exception, lines after `proceed` in the same regular `try` block do not run:

~~~java
// Illustrative fragment, risky defined in application.
Object around(): execution(* Work.risky(..)) {
    System.out.println("before proceed");
    try {
        return proceed();
    } finally {
        System.out.println("after proceed, even on throw");
    }
}
~~~

The `finally` block runs when `proceed` returns or throws normally. However, if logging can throw inside `finally`, the new error can still mask the target's error. For exception transformation, make clear it is a business policy rather than a logging side effect.

## 6. Complete Java 17+ Example with AspectJ

The example below places each advice kind on a separate method, making **stdout order deterministic** without guessing precedence among multiple advice matching the same join point.

There are two files: `Main.java` is plain Java, and `TraceAspect.aj` contains AspectJ code. You must use the **AspectJ compiler `ajc`** to weave the aspect; running `javac` alone on `Main.java` will not perform weaving.

### 6.1. File `Main.java`

~~~java
import java.util.Locale;

class Work {
    void open() {
        System.out.println("WORK open");
    }

    void finish() {
        System.out.println("WORK finish");
    }

    int count() {
        System.out.println("WORK count");
        return 3;
    }

    String transform(String input) {
        System.out.println("WORK transform");
        return input.toUpperCase(Locale.ROOT);
    }

    void fail() {
        System.out.println("WORK fail");
        throw new IllegalArgumentException("denied");
    }
}

public class Main {
    public static void main(String[] args) {
        Work work = new Work();

        work.open();
        work.finish();

        System.out.println("CALLER count=" + work.count());
        System.out.println("CALLER transform=" + work.transform("aspect"));

        try {
            work.fail();
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER caught: " + error.getMessage());
        }
    }
}
~~~

### 6.2. File `TraceAspect.aj`

~~~java
public aspect TraceAspect {
    before(): execution(void Work.open()) {
        System.out.println("BEFORE open");
    }

    after(): execution(void Work.finish()) {
        System.out.println("AFTER finally");
    }

    after() returning(int value): execution(int Work.count()) {
        System.out.println("AFTER returning: " + value);
    }

    after() throwing(IllegalArgumentException error):
            execution(void Work.fail()) {
        System.out.println("AFTER throwing: " + error.getMessage());
    }

    String around(): execution(String Work.transform(String)) {
        System.out.println("AROUND enter");
        String result = proceed();
        System.out.println("AROUND exit");
        return result;
    }
}
~~~

**Type checking:** The around advice returns `String` because the `Work.transform` join point returns `String`. If advice selects a `void` join point, return syntax differs; if advice selects multiple methods with heterogeneous return types, an appropriate binding/return type design is needed. Do not pick an arbitrary return type merely because the compiler permits conversion.

### 6.3. Compiling with `ajc` and Running

Requires JDK 17, an AspectJ compiler release supporting Java 17, and the corresponding `aspectjrt.jar` runtime library. Assuming `ASPECTJ_HOME` points to an installation with a `lib` directory containing `aspectjrt.jar`, commands on Unix systems:

~~~bash
mkdir -p out
ajc -source 17 -target 17 -classpath "$ASPECTJ_HOME/lib/aspectjrt.jar" -d out Main.java TraceAspect.aj
java -cp "out:$ASPECTJ_HOME/lib/aspectjrt.jar" Main
~~~

On Windows PowerShell, the classpath separator is a semicolon:

~~~powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
ajc -source 17 -target 17 -classpath "$env:ASPECTJ_HOME\lib\aspectjrt.jar" -d out Main.java TraceAspect.aj
java -cp "out;$env:ASPECTJ_HOME\lib\aspectjrt.jar" Main
~~~

Note: some AspectJ distributions place compiler/runtime JARs in different paths; the essential requirement is that `ajc` works and the classpath resolves the matching runtime library. Use the same compiler/runtime version family to avoid mismatches. These are illustrative local commands once the toolset is installed, not standalone `javac` commands.

### 6.4. Expected Stdout

~~~text
BEFORE open
WORK open
WORK finish
AFTER finally
WORK count
AFTER returning: 3
CALLER count=3
AROUND enter
WORK transform
AROUND exit
CALLER transform=ASPECT
WORK fail
AFTER throwing: denied
CALLER caught: denied
~~~

**Group-by-group explanation:**

1. `Work.open`: before advice is invoked before the method prints "WORK open".
2. `Work.finish`: method body prints "WORK finish", then finally-style after runs.
3. `Work.count`: method returns 3; after returning receives that exact value and logs before the caller prints "CALLER count=3".
4. `Work.transform`: around prints the enter line, calls `proceed` so the method body prints "WORK transform" and returns "ASPECT", then around prints the exit line and returns the value to the caller.
5. `Work.fail`: method prints "WORK fail" and throws `IllegalArgumentException`; after throwing binds the error and prints "denied"; the caller catches the same error path per contract.

The example assigns only one advice to each method, so ordering questions among multiple advice at the same join point do not arise. In real programs, when multiple advice match, the outcome depends on precedence and advice kinds.

### 6.5. An Experiment to Observe `proceed` Yourself

In `TraceAspect.aj`, replace the body of `around` for `Work.transform` with:

~~~java
// Replacement snippet in the aspect; do not compile alongside
// the old around advice on the same join point.
String around(): execution(String Work.transform(String)) {
    System.out.println("AROUND bypass");
    return "OVERRIDE";
}
~~~

Upon recompiling, the `Work.transform` body does not run for that join point because the advice does not call `proceed`. The caller receives "OVERRIDE". This is an intentional control-flow change. Never use this version if the goal is pure tracing or if the method must produce side effects.

## 7. What Happens When Multiple Advice Match?

In the simple example, each method has its own advice. In large applications, one join point can be selected by multiple aspects, such as authorization checks, transaction policies, retries, metrics, and logging.

Visualization:

~~~text
caller
  -> around A (pre)
      -> before B
          -> around C (pre)
              -> target
          <- around C (post)
      <- after D
  <- around A (post)
~~~

The diagram depicts only **one possible order**, not a fixed precedence rule for every aspect. AspectJ provides mechanisms for declaring precedence between aspects and advice-ordering rules within an aspect; explicit precedence declarations can be used when design requires a guaranteed order.

Key questions:

- Must access control run before sensitive operations?
- Should retry wrap logging, or should logging wrap each attempt?
- Do metrics measure **each attempt** or the **entire operation**?
- Does an around advice skipping `proceed` prevent deeper advice from running?
- Can a logging exception in `finally` mask the target's exception?
- Might advice returning a fallback accidentally turn a business error into success?

If aspect A wraps B, the typically observed order is **A pre → B pre → target → B post → A post** when both call `proceed` once and neither throws. However, if advice takes short-circuit or exception branches, that sequence can change.

When contract preservation is critical, design explicit tests with multiple advice and outputs/counters rather than extrapolating from a single-aspect example.

## 8. Return Values and Data Types in Around

Around advice can produce the value seen by the caller. Constraints to consider:

- **Compatible return type:** around on a join point returning `String` must not arbitrarily return `Integer`. The compiler can catch many type violations before weaving.
- **Null values:** if a method allows `null`, advice must not assume all results are non-null. If the contract forbids `null`, returning a `null` fallback can break the caller.
- **Preserve original exceptions:** when only observing, rethrow the exact exception; never produce a new exception from a broken logger.
- **Side-effect contracts:** skipping `proceed` means the join point body may not run; calling `proceed` twice can execute side effects twice.
- **Return wrappers:** if the target returns a `CompletionStage` or an object whose identity matters, substituting another wrapper/stage can alter semantics.
- **Checked exceptions:** an around advice must obey AspectJ's exception-declaration, binding, and type-checking rules for the join points it selects.

A short example of intentional result transformation:

~~~java
// AspectJ syntax; assumes Work.transform is woven.
String around(): execution(String Work.transform(String)) {
    String original = proceed();
    return "[" + original + "]";
}
~~~

If input is "aspect", the caller receives "[ASPECT]". This is a **business or presentation policy change**; it should not be done inside a logging aspect meant only to record.

## 9. Binding Arguments and Calling `proceed` with Modified Data

Around can bind arguments from a join point via `args` and pass new arguments to `proceed` where the language mechanism permits. Code-style AspectJ example:

~~~java
// AspectJ syntax fragment, not a standalone Java snippet.
// If running with the full example, remove/replace the previous around
// selecting the same Work.transform to avoid conflicting policies.
String around(String input):
        execution(String Work.transform(String)) && args(input) {
    String normalized = input.trim();
    return proceed(normalized);
}
~~~

In this case, the advice selects `Work.transform` and binds the `String` parameter to `input`. It produces a trimmed value and passes it as the argument to `proceed`. This illustrates intervention capability; **do not use it for pure logging**, because it changes the data the target receives.

Do not confuse `proceed` in code-style AspectJ with every proxy API sharing a similar name; argument-passing syntax and binding rules can differ. With multiple bindings (`this`, `target`, `args`, annotation), argument order and binding types passed to `proceed` must follow AspectJ rules.

If normalizing input is a business contract, test:

1. Input with Unicode characters or special whitespace.
2. Null input: `input.trim()` can throw `NullPointerException`.
3. Does normalization alter permissions, digital signatures, or cache keys?
4. Do other advice depend on the original input?
5. Does the target have side effects or validation checking the raw data prior to alteration?

When purely measuring, it is better to read arguments for policy-compliant logging without modifying them.

## 10. `after throwing` vs. Catching Around `proceed`

`after throwing` records an exception exiting the selected join point; it does not by default recover by returning a fallback.

Around advice can catch exceptions from the continuation:

~~~java
// Illustrative fragment; Work.risky is defined in the application.
String around(): execution(String Work.risky()) {
    try {
        return proceed();
    } catch (IllegalStateException failure) {
        recordFailure(failure);
        throw failure;
    }
}
~~~

Here `recordFailure` is a hypothetical helper. The goal is **preserving the original exception object**. If `recordFailure` throws, the recording exception can mask the original error; safe logger design is part of the policy.

Around can also return a fallback instead of throwing, yet that is an explicit decision about the operation's contract. Distinguish:

- Observing the error, then rethrowing.
- Translating the error into another defined exception.
- Providing a fallback.
- Bounded retries after a classified set of errors.

If an `after throwing` advice catches only `RuntimeException` while the target throws a checked exception, do not assume that advice will see every failure. Choose throwable/binding types according to test requirements.

## 11. `after finally` and Errors Inside Advice

A common assumption: because finally-style `after` always runs after the target, it is safe for logging in all cases. This reasoning is wrong.

~~~java
// Illustrative fragment, sink declared elsewhere.
after(): execution(* Work.process(..)) {
    sink.write("operation finished"); // Can throw an error.
}
~~~

If the target succeeded and `sink.write` throws, the caller may see the logger error instead of the real result. If the target threw a business exception and `sink.write` also throws, the observed outcome can also be altered.

Define policies explicitly:

- **Best-effort diagnostics:** isolate logging errors inside the helper or advice; never corrupt the business outcome.
- **Mandatory auditing:** if business work is allowed only when audit is durable, design proper transaction/commit boundaries or reject before producing side effects. Do not "unexpectedly" throw an audit error after side effects committed and let the caller retry.
- **Mandatory cleanup:** if resource release fails, apply explicit handling/recording rules; do not silently swallow every error just because it is inside `after` advice.
- **Errors and fatal conditions:** catching `RuntimeException` differs from swallowing all `Throwable`; never promise absolute safety when the JVM runs out of memory or loses operability.

AOP does not render instrumentation bugs harmless. Every advice is real code that can throw exceptions and consume resources.

## 12. Advice and Asynchrony: Method `after returning` Is Not "After Completion"

A method can immediately return a pending `CompletableFuture`:

~~~java
// Java fragment inside a class; not standalone.
CompletableFuture<String> fetchAsync() {
    return pendingTask;
}
~~~

If `after returning` advice attaches to `fetchAsync` execution, it runs when **the method returns the future object**, rather than waiting for the task to complete. The task can continue, succeed, fail, or be canceled afterward.

To log the final result, a completion observer can be attached:

~~~java
// Java fragment using CompletionStage; recordOutcome must follow
// a policy of not throwing unintended observation errors.
CompletionStage<String> observed = stage.whenComplete((value, error) -> {
    recordOutcome(value, error);
});
~~~

The result of `whenComplete` is a dependent stage. If the observer throws when the source stage succeeded, the dependent stage can fail. And canceling the dependent stage is not always equivalent to canceling upstream. Thus, around advice replacing a returned stage must understand these semantics, not blindly attach a callback.

**Late errors inside callbacks do not automatically enter `after throwing` of the call that created the future.** To observe them, select join points/hooks genuinely tied to the callback or completion.

## 13. Self-Invocation and Methods Called from Multiple Places

In the `main` example, `Work` is a class woven by `ajc` at **method execution**, so execution advice targets the woven method body directly. This differs from mechanisms that intercept only when callers pass through a proxy object.

Suppose `Work.open` is called from another method inside `Work` itself. With proper execution weaving, advice can still apply when `Work.open` executes. If switched to proxy-restricted call interception, internal calls may not trigger advice.

Serious coverage testing must:

- Confirm the target code was actually woven.
- Invoke the join point via normal paths, internal paths, and callback paths if they exist.
- Distinguish `execution` from `call` pointcuts.
- Verify overloads and whether method signatures match the pointcut.
- Check whether newly added classes or dynamically loaded classes get woven.
- Avoid inferring from stdout of a compile-time weaving demo that every call in every runtime has identical coverage.

If advice enforces access control, ensure every path to the sensitive operation passes through an authoritative enforcement point; never infer safety from the word "aspect."

## 14. Execution Order When Exceptions Occur

To understand callback timing:

~~~text
Normal path (one around wrapping continuation):
around pre
  -> proceed
      -> target
      <- normal result
around post
<- caller receives result

Exception path:
around pre
  -> proceed
      -> target throws E
      <- E propagates out
around catch/finally (if present)
<- caller sees E or policy-transformed result
~~~

If around is written as:

~~~java
// Illustrative fragment: post-proceed runs only when proceed returns normally.
Object around(): execution(* Work.risky(..)) {
    System.out.println("enter");
    Object result = proceed();
    System.out.println("normal exit");
    return result;
}
~~~

When `proceed` throws, "normal exit" is skipped. To log an exit event on both branches, use `finally` (and isolate logger errors per policy). To distinguish success from failure, use intentional `catch` or true `after returning`/`after throwing`.

Do not promise a fixed order if multiple `around`/`before`/`after` apply without defined precedence; test with the same runtime and aspect set to determine actual order.

## 15. Common Pitfalls with `proceed` and How to Avoid Them

### Pitfall 1: Omitting `proceed` in Measurement-Only Advice

If around returns a default value without `proceed`, the business method does not run. Assert target invocation count equals 1 when the sole goal is observability.

### Pitfall 2: Accidental Multiple `proceed` Calls

An unbounded retry loop can produce duplicate side effects. Retry only with a budget, defined error conditions, and idempotent or reconciled behavior.

### Pitfall 3: Believing `proceed` Always Calls the Target Directly

`proceed` continues the inner chain; another advice can short-circuit or throw. Do not confuse logical chain order with a direct call.

### Pitfall 4: Treating `after returning` as "Operation Succeeded"

If the method returns a future, only the call **returned normally**. Observe completion when the final outcome is needed.

### Pitfall 5: Assuming Finally-Style `after()` Runs Only on Success

False. It applies to exception exits as well within woven scope; never log "success" unconditionally.

### Pitfall 6: Assuming `after throwing` Always Sees Every Error Kind

Specific type bindings may match only compatible exceptions. Moreover, errors occurring after the join point returns lie outside that synchronous invocation's scope.

### Pitfall 7: Assuming a Logger Inside Advice Cannot Alter Outcomes

False. An exception thrown by a logger can mask the business return or exception. Minimize side effects and isolate observation errors per policy.

### Pitfall 8: Overusing `around` for Every Case

If you only need pre-logging, `before` is simpler. If you only need return observation, `after returning` states intent more clearly. `around` fits when controlling continuation, transforming data, or combining two-sided stateful observation.

### Pitfall 9: Using `javac` Directly on `.aj` Files

Code-style AspectJ code requires a compatible compiler/weaver; plain `javac` does not understand `aspect` or advice declarations in `.aj` files.

### Pitfall 10: Assuming Multi-Aspect Order Matches Arbitrary File Order

Precedence is a matter of AOP semantics. When accuracy matters, declare precedence and test, especially for authorization, transaction policies, retries, and telemetry.

## 16. Checklist for Testing Advice Contracts

For a representative join point, include the following cases:

| Test | What Must Be Verified |
| --- | --- |
| `before` on normal method | Advice runs before target; target runs exactly once |
| `before` intentionally throws | Target does not run; caller receives denial error per contract |
| `after finally` when target returns normally | Advice runs after method body |
| `after finally` when target throws | Advice still runs; does not mask original error if policy requires |
| `after returning` with value | Advice receives exact return value of join point |
| `after returning` when target throws | Advice does not run |
| `after throwing` with matching exception | Advice receives exact error type and message |
| `after throwing` with non-matching exception | Advice does not match that binding |
| `around` proceeding once | Target body runs once; return and exception preserved |
| `around` without `proceed` | Target intentionally skipped; substitute value valid |
| `around` retry | Target invocation count matches attempts; no policy-violating side effects |
| `around` on async return | Advice returns at the right time; completion tracked separately |
| Multiple advice matching | Precedence and log order match configuration |
| Logger itself throws | Does not alter business outcome outside policy |
| Direct/internal calls | Coverage matches pointcut kind and weaving |
| Signature refactor | Pointcut still matches or regression test catches drift |

These tests distinguish **syntactic correctness** from **actual execution behavior**. A program that compiles cleanly can still be logically broken if it drops `proceed` or accidentally swallows exceptions.

## 17. Choosing Advice by Purpose

| Goal | Suitable Advice Kind | Reason |
| --- | --- | --- |
| Check permissions before entering target | `before` or `around` | Can reject before side effects occur |
| Measure method execution duration | `before` + end hook, or `around` | Needs start and end timestamps |
| Log each normal return of target | `after returning` | Cleanly separates from error path |
| Record synchronous exceptions | `after throwing` | Can bind throwable |
| Cleanup after both success and failure | `after finally` or `finally` in `around` | Sees both exit paths of join point |
| Caching with short-circuit | `around` | Can return result without `proceed` |
| Bounded retry | `around` | Can invoke `proceed` multiple times per policy |
| Transform arguments or return value | `around` | Can intervene before/after `proceed` |
| Trace asynchronous results | Completion hook combined with invocation advice | Returning a future does not mean complete |
| Observe without changing contract | Simplest advice, plus error isolation | Minimizes control-flow modification surface |

If the requirement is merely logging "started," `around` is unnecessary. If transforming return values is required, `before`/`after returning` are generally not the choice for mutating results; use `around` with an explicit contract.

## 18. Self-Assessment Exercises

**Question 1.** A `before` advice prints "start", and the target throws an exception. Does `before` automatically print "failed" after the target throws?

**Answer:** No. `before` runs prior to the join point and has no post-target branch. Use `after throwing` or `around` with `catch` when recording errors.

**Question 2.** How does finally-style `after()` differ from `after returning`?

**Answer:** `after` finally runs when the join point exits via either normal or exceptional paths (within applied advice scope). `after returning` runs only when the join point returns normally and can bind the return value.

**Question 3.** Does an `around` that omits `proceed` execute the method body?

**Answer:** No, for the join point slice inside that advice. `around` can legitimately short-circuit per policy, yet accidentally forgetting `proceed` drops business behavior.

**Question 4.** Is calling `proceed` twice harmless for an order-creation method?

**Answer:** No. The operation could create two orders or execute side effects twice. Retries require clear conditions, attempt limits, and idempotency.

**Question 5.** A method returns a pending `CompletableFuture`. `after returning` runs. Has the business operation succeeded?

**Answer:** Cannot conclude yet. Only the method returned the future normally. A completion hook is needed to know whether the future succeeded, failed, or was canceled.

**Question 6.** If an `after throwing` advice binds `IllegalArgumentException` while the target throws `IOException`, is that advice guaranteed to run?

**Answer:** No. Throwable binding must be compatible with the thrown exception type. For broad observation, design appropriate bindings and handle multiple error kinds.

**Question 7.** In `around`, does `proceed` always call the method body directly without passing through any other advice?

**Answer:** No. `proceed` continues down the inner chain per precedence; it may pass through other advice before reaching the target.

**Question 8.** A finally-style `after` advice fails while logging after the target already threw a business error. What error might the caller see?

**Answer:** If logging throws without isolation, the logger error can mask the business error. For best-effort observation policies, preserve the target error.

**Question 9.** Why can't `javac` alone compile `TraceAspect.aj`?

**Answer:** `.aj` files use AspectJ's dedicated syntax, requiring `ajc` or a compatible weaving mechanism. Plain Java compilers do not recognize code-style aspect declarations.

**Question 10.** In the example, `Work.transform` is called from multiple callers. Is `execution` advice necessarily identical to `call` advice across all callers?

**Answer:** No. `execution` advice is woven into method execution; `call` advice intercepts call sites within weaving scope. Their scopes differ, requiring appropriate tests.

## 19. Hands-On Practice with Three Experiments

**Experiment A — No `proceed`:** change `around` in `TraceAspect.aj` to return a fixed `String`. After recompiling, verify "WORK transform" disappears and the caller receives the substitute string. Explain why this is dangerous for methods with side effects.

**Experiment B — Single `proceed` with `finally`:** replace `around` with the `try/finally` pattern; modify `Work.transform` to throw `IllegalArgumentException` when input is `null`. Observe that `finally` still runs when `proceed` throws, whereas lines after `proceed` outside `finally` are skipped.

**Experiment C — Two advice on the same join point:** create a timing `around` and a logging `before` both selecting `Work.transform`. Define precedence, predict the order before running, and verify stdout. Try short-circuiting inside `around` and record which advice no longer runs. Be careful not to reverse-engineer precedence rules from one accidental observation.

Upon completion, you should be able to explain not only **which line prints first**, but also **how many times the target executes, what result the caller receives, and which cross-cutting concerns still run**.

## Conclusion

`before` suits pre-join-point handling. `after finally`, `after returning`, and `after throwing` represent **different exit conditions**. `around` wields strong control: it can continue via `proceed`, modify data, short-circuit, or retry. That power demands discipline over types, return values, exceptions, side effects, and advice ordering. AspectJ makes this mechanism concrete through `execution` pointcuts and woven `.aj` code, yet the principles belong to AOP broadly: **choose advice by intent, understand the enclosed execution, and alter business behavior only when policy genuinely requires it**.
