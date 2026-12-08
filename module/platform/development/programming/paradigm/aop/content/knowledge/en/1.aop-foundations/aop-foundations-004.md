# Why Do Logging, Timing, or Access Control Repeat Easily?

An application has different features such as creating orders, exporting reports, transferring money, and updating profiles. Each feature solves a distinct business task, yet before, during, or after execution we often have to do the same things: **check who is allowed to call, record what happens, and measure execution duration**. As the number of features grows, these code snippets appear repeatedly across many classes and methods.

This is a key motivation behind **Aspect-Oriented Programming (AOP)**: separating shared concerns that cut across multiple business flows from the business execution itself. This lesson explains the causes of such repetition, its design consequences, AOP thinking, and the limits of that approach.

## 1. Why Does the Same Policy Appear in Many Places?

Suppose a system has three requirements:

- **Business:** creating orders, exporting reports, and approving payments must follow their own rules.
- **Operations:** important operations must record start, completion, and failures; administrators want to know runtime duration.
- **Access:** only subjects satisfying the authorization policy may perform certain sensitive operations.

The algorithm for creating an order does not resemble exporting a report. However, both have an **execution boundary**: receive call → decide whether to allow → start work → return result or raise error → finish. These are natural places to put logs, timers, and permission checks.

Repetition usually stems from four factors:

1. **Broadly applicable policies.** Rules like "log on failure," "measure latency of important operations," and "check permissions before sensitive actions" do not belong to any single feature.
2. **A convenient implementation spot sits right inside the method.** The method author clearly knows the start, end, arguments, and result, making it easy to insert auxiliary statements directly there.
3. **Features are built independently.** Different developers build different features; without a shared application mechanism, each person must remember to implement the same policy.
4. **Diverse exceptions and call paths.** An operation can succeed, throw an exception, be denied, or be called from multiple entry points. Every manually written method must handle those cases again.

Repetition here is **repeating policy and behavioral coordination**. Log statements bearing different method names can still be copies of the same rule: "log START before and END after."

## 2. Seeing the Repetition in Java

The file `Before.java` below is a standalone Java 17+ program. Two different business operations repeat permission checks, logging, and timing.

~~~java
public class Before {
    static void createOrder(String role) {
        if (!"ADMIN".equals(role)) {
            throw new SecurityException("Access denied");
        }
        long started = System.nanoTime();
        System.out.println("START createOrder");
        try {
            System.out.println("BUSINESS create order");
        } finally {
            System.out.println("END createOrder; elapsedNs="
                    + (System.nanoTime() - started));
        }
    }

    static void exportReport(String role) {
        if (!"ADMIN".equals(role)) {
            throw new SecurityException("Access denied");
        }
        long started = System.nanoTime();
        System.out.println("START exportReport");
        try {
            System.out.println("BUSINESS export report");
        } finally {
            System.out.println("END exportReport; elapsedNs="
                    + (System.nanoTime() - started));
        }
    }

    public static void main(String[] args) {
        createOrder("ADMIN");
        exportReport("ADMIN");
    }
}
~~~

Run:

~~~bash
javac Before.java
java Before
~~~

Each operation prints `START`, then `BUSINESS`, and finally `END`. The nanosecond count changes on each run. Measuring differences with `System.nanoTime()` is more suitable than subtracting two wall-clock timestamps. The `finally` block ensures the end line is printed when the business section throws an error.

There is an important decision here: the permission check runs **before** timing and logging start. Consequently, denied calls produce no `START` log or timing metric. If the system requires counting denied attempts as well, that order must change. This shows that **the execution order of shared behaviors is itself a policy**.

With two methods, repetition looks minor. With hundreds of methods, adding a correlation ID, changing the log format, measuring failure duration as well, or changing permission rules requires editing many places. A single method forgetting `finally` or forgetting the permission check can make operational data inconsistent or even create a vulnerability.

## 3. Scattering and Tangling: Two Sides of the Same Problem

AOP uses two important concepts:

**Scattering:** *one* concern appears in *many* locations. For example, timing logic is scattered across 80 methods. To update one policy, we must find and update many copies; omissions happen easily.

**Tangling:** *one* method mixes *many* concerns. For example, a money-transfer method checks balances and writes data while also logging, timing, checking permissions, and recording stats. Readers struggle to see which part makes up the actual business behavior.

| Perspective | Symptom | Consequence |
| --- | --- | --- |
| Scattering | The same logging/timing/authorization rule sits inside many methods | Hard to change uniformly; easy to miss or drift in policy |
| Tangling | One method mixes business logic with many infrastructure statements | Hard to understand, hard to test, hard to trace error causes |
| Both | Many methods mix the same policies together | Maintenance cost scales with size and change frequency |

You can tell them apart with two questions: **"How many places does this concern live in?"** is scattering; **"How many concerns does this method have to carry?"** is tangling.

## 4. Why Are These Cross-Cutting Concerns?

A **concern** is a software responsibility or requirement. Order tax calculation is a concrete business concern. By contrast, the policy "log failures" applies to orders, reports, and many other operations: it **cuts across (cross-cutting)** features.

The three concerns under consideration have different goals:

| Concern | Question | Common intervention points | Risks if inserted manually |
| --- | --- | --- | --- |
| Logging | Who did what, when, with what outcome or error? | Before/after call, when exceptions occur | Missing context, duplicate logs, exposing sensitive data |
| Timing | How long did it take from point A to point B? | Right before and after the measured section, including on error | Wrong measurement scope, missed error paths, confusing elapsed vs. CPU time |
| Access control | Is this subject allowed to act on this resource? | Before the protected action | Missing a call path, trusting self-asserted roles, deciding on the wrong object |

The three concerns all **appear in many places**, though that does not mean they apply *identically everywhere*. A simple getter might not need logging or timing; deleting sensitive data may require a stricter permission policy than viewing a public catalog.

A cross-cutting policy therefore has two parts to answer clearly:

- **What to do?** For example, log failure status with a correlation ID, measure elapsed time, or check permissions.
- **Where and when?** For example, write operations, before a sensitive action, after a call fails.

Separating these two questions is the transition from **repeating statements in every method** to **managing policy in one place**.

## 5. What Does Extracting a Helper Solve, and What Is Still Missing?

You can start by extracting a utility function:

~~~java
long started = Metrics.begin("exportReport");
try {
    // Report export business logic
} finally {
    Metrics.end("exportReport", started);
}
~~~

This is **illustrative code, not a standalone program**: `Metrics` represents a hypothetical helper. A helper centralizes the formula and metric format, yet each method must still **explicitly call the right helper**, place `try/finally` in the right spot, and remember error paths. Attaching the policy to execution points remains scattered.

Common organizational approaches have different scopes:

- **Helper:** reuses the algorithm, but calls are still placed by each method.
- **Wrapper/decorator:** places shared behavior around an object or interface; calls must pass through the wrapped object.
- **Control at system boundaries:** handles certain policies at an entry point or resource layer; covers only flows passing through that boundary.
- **AOP:** specifies *application points* and *cross-cutting behavior* separately, then combines them via a concrete mechanism.

The problem to solve is not merely "removing duplicate lines" but **"ensuring policies are applied consistently in the right places."**

## 6. How Do AOP Concepts Address That Need?

At the general level of AOP thinking:

- **Join point:** a point during execution where the AOP mechanism can act, such as calling or executing a method. Supported join-point kinds depend on the mechanism.
- **Pointcut:** describes *which join points* need the policy applied. For example, selecting sensitive business operations rather than every method.
- **Advice:** logic running before, after, on error, or around a join point. Around advice can proceed with the call, observe the result, or block the call.
- **Aspect:** a module organizing a cross-cutting concern together with its point-selection rules and related behavior.
- **Weaving:** connecting aspect behavior with the program at selected points. Depending on the mechanism, this can happen via source/bytecode transformation or via a runtime proxy object.

One possible execution flow:

~~~text
Caller
   |
   v
[Selected execution point]
   |
   +--> Permission check
   |      +--> Insufficient permission: deny, do not run business logic
   |
   +--> Log start + start timer
   |
   +--> Run business logic
   |      +--> Success: log success status
   |      +--> Error: log failure status; propagate error
   |
   +--> Stop timer and log end (even on error)
   |
   v
Caller receives result or error
~~~

This diagram describes **one policy order**. If denied requests must also be recorded, logging must wrap outside the permission check. If you want to measure the full duration including the guard layer, the timer start point must move too.

By defining behavior and application locations separately, AOP can reduce both scattering and tangling: business logic still describes the domain, while shared rules are managed centrally. Even so, AOP does not automatically guarantee that every call path is covered or that a security policy is always sound.

## 7. Java 17 Illustration: Centralizing Logic in One Proxy

This example uses **Java's standard dynamic proxy** to illustrate AOP thinking at the level of interface calls. This is a call-wrapping technique, **not a full AOP system** with all join-point kinds.

Save as `AopConceptDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class AopConceptDemo {
    public interface Task {
        void run();
    }

    public static class OrderTask implements Task {
        @Override
        public void run() {
            System.out.println("BUSINESS create order");
        }
    }

    public static class ReportTask implements Task {
        @Override
        public void run() {
            System.out.println("BUSINESS export report");
        }
    }

    static Task wrap(Task target, String role) {
        return (Task) Proxy.newProxyInstance(
                Task.class.getClassLoader(),
                new Class<?>[] {Task.class},
                (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return method.invoke(target,
                                args == null ? new Object[0] : args);
                    }

                    String name = target.getClass().getSimpleName()
                            + "." + method.getName();

                    if (!"ADMIN".equals(role)) {
                        System.out.println("DENIED " + name);
                        throw new SecurityException("Access denied");
                    }

                    long started = System.nanoTime();
                    System.out.println("START " + name);
                    try {
                        Object result = method.invoke(target,
                                args == null ? new Object[0] : args);
                        System.out.println("SUCCESS " + name);
                        return result;
                    } catch (InvocationTargetException e) {
                        System.out.println("ERROR " + name);
                        throw e.getCause();
                    } finally {
                        System.out.println("END " + name + "; elapsedNs="
                                + (System.nanoTime() - started));
                    }
                });
    }

    public static void main(String[] args) {
        Task order = wrap(new OrderTask(), "ADMIN");
        Task report = wrap(new ReportTask(), "ADMIN");
        order.run();
        report.run();
    }
}
~~~

Run:

~~~bash
javac AopConceptDemo.java
java AopConceptDemo
~~~

Output format (the two `elapsedNs` numbers are not fixed):

~~~text
START OrderTask.run
BUSINESS create order
SUCCESS OrderTask.run
END OrderTask.run; elapsedNs=<nanoseconds>
START ReportTask.run
BUSINESS export report
SUCCESS ReportTask.run
END ReportTask.run; elapsedNs=<nanoseconds>
~~~

The two `<nanoseconds>` placeholders are **illustrative notation**, not literal stdout; the actual program prints an integer after `=`.

Here, both `run()` calls pass through the proxy. The shared handler checks permissions, logs, measures duration, and forwards the call to the real object. Inside `OrderTask` and `ReportTask`, only business logic remains; auxiliary policies no longer need to be copied into each class.

**Limits of the example to understand:**

1. The proxy only intercepts when the caller **actually calls through the proxy** and the `Task` interface. Calling `new OrderTask().run()` directly bypasses the shared logic.
2. Internal calls from one method to another on the same object via `this` usually do not go through the proxy. You cannot assume every call in the system is protected.
3. The `role` string is simplified data for illustration. Real systems must obtain identity from an **authenticated** source and evaluate permissions against the specific action and resource; never trust self-asserted caller roles.
4. Methods invoked via reflection can throw `InvocationTargetException`, wrapping the real business error. `throw e.getCause()` preserves the original error instead of returning a different wrapped exception.
5. The timer only measures **the synchronous call duration inside the proxy**. If the method starts an asynchronous task and returns immediately, this is not the task completion duration.

## 8. Three Concerns That Look Similar Yet Need Distinct Policies

### 8.1 Logging

Logs should be structured, with operation names, correlation IDs, status, and appropriate error categories. Logging overly detailed output on every getter/setter causes noise; logging full parameters can expose passwords, tokens, personal information, or sensitive data. Logging policies must limit data types, verbosity, and frequency.

Technical logs like "method started/ended" **do not replace business events** such as "order paid" or "contract approved": event meaning must be determined where business context is known.

### 8.2 Timing

First define **what is being measured**: only the method body or authentication as well, whether network/database call time is included, whether queue wait time is included? Elapsed time is wall-clock duration elapsed, not CPU time. `System.nanoTime()` is suited for measuring intervals within one process.

To measure error paths as well, stop the clock in `finally` or an equivalent construct. For asynchronous work, measuring completion time requires observing the actual task completion event, not just when the method returns.

### 8.3 Access control

Permission checks must happen **before protected side effects**. A shared mechanism helps standardize checks at many entry points, yet if any call path bypasses that point, gaps remain. You must test allowed paths, denied paths, direct/internal calls, and alternative entry points.

Core business invariants (for example, preventing overdrafts, or allowing only owners to modify a resource) may need enforcement deeper at the domain or data boundary. **Extracting a shared policy does not mean delegating all safety to a proxy layer.**

### 8.4 Ordering, exceptions, and overhead

The order **authorization → timing → logging** differs from **timing → logging → authorization** in observation scope, recorded events, and information exposure. Around advice must clearly define its branches: before call, after success, on error, and finally. Never accidentally swallow exceptions, invoke business logic twice, or log "SUCCESS" when the business operation failed.

A chain of multiple aspects also carries costs: complex ordering coordination, harder-to-see runtime execution paths from source code, and additional measurement overhead. Overly broad pointcuts generate noise; overly narrow ones miss cases.

## 9. When Should You Think About AOP?

AOP thinking fits when a policy has **the same meaning at multiple boundaries**, clear application-point rules, testable scope and intervention order, and separating it keeps the business contract (results, exceptions, side effects) intact.

Do not put every duplicated code snippet into an aspect. Pricing decisions, order state transitions, transaction conditions, and domain rules may look structurally similar yet evolve independently per business area. Grouping them into a cross-cutting policy can make the design confusing and wrongly coupled.

When designing, ask:

- Is this truly **one shared policy**, or just pieces of code that happen to look alike?
- Which points must be included, and which must be excluded? Can any call path bypass it?
- Are intervention order, exception branches, and measurement scope clearly defined?
- Does it preserve business behavior and properly cover sensitive actions?
- Is there a way to test and observe the policy running at runtime?

## 10. Self-Check

A system has 40 methods, each manually placing `START/END` logs, a timer, and a permission check.

**Question:** Where is scattering? **Answer:** the same policy is repeated across 40 methods.

**Question:** Where is tangling? **Answer:** each method holds both business logic and logging, timing, and permission checks.

**Question:** Has extracting a helper solved everything? **Answer:** not yet; all 40 methods still must call the helper and place start/end boundaries properly.

**Question:** What part does AOP help with? **Answer:** organizing auxiliary behavior and execution-point selection rules separately, to apply policies consistently while reducing manual wiring in each business method.

**Question:** What must be verified after separation? **Answer:** all points requiring protection are covered; results, errors, measured durations, and log/permission order are right; proxy-bypass or async paths are handled as actually required.

**Key takeaway:** these operations repeat easily because they serve **policies cutting across multiple features**, whereas manual coding places them directly inside each method. AOP helps expose and manage **scattering** and **tangling**. Its full benefit is realized only when application-point selection, execution order, exceptions, and security boundaries are carefully designed and tested.
