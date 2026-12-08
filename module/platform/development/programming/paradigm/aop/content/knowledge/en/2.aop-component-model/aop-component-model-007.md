# Distinguishing Location Selection, Context Passing, and Behavior Execution in AOP

In Aspect-Oriented Programming (**AOP**), to move logging, timing, or access control out of business code, we must solve three distinct questions:

1. **Location selection:** which points during program execution should be affected?
2. **Context passing:** at the selected point, what information about the current execution does the additional behavior need?
3. **Behavior execution:** once the point and context are known, what does the additional code do before, after, or around the business logic?

In AOP terminology, location selection relates to **join point** and **pointcut**; supplying data to additional code is **context exposure/binding**; and the code performing the action is **advice**. An **aspect** groups rules and behavior for the same cross-cutting concern. These are three responsibilities that can coordinate, yet must be clearly distinguished for design, testing, and debugging.

## 1. Introductory Example: One Call, Three Questions

A booking system has `reserve(user, seats)` and `status(id)`. We want to write logs for every reservation, without writing the same kind of log for status checks.

| Responsibility | Concrete question | How answered in the example |
| --- | --- | --- |
| Location selection | Which calls trigger the policy? | Only the `reserve` operation |
| Context passing | What data does logging code need? | Operation name, `user`, `seats`, result, or exception |
| Behavior execution | When triggered, what must be done? | Print `BEFORE`, invoke business logic, print `AFTER` on success or `ERROR` on failure |

The key point is: **a selector does not write logs itself**, **context does not decide permissions itself**, and **advice does not know where it applies** unless combined with a point-selection mechanism.

~~~text
A call occurs
        |
        v
 [Join points supported by the mechanism]
        |
        v
 [POINTCUT: does it match this point?]
        |                         \
       Yes                         No
        |                           |
        v                           v
 [BINDING: create/fetch context]  Do not run this advice
        |
        v
 [ADVICE: auxiliary behavior]
        |
        +--> Before
        +--> Invoke or block business logic
        +--> After success / After error / Finally
~~~

This is a conceptual diagram. The list of join points, bindable data, and implementation form depend on the AOP technique in use.

## 2. Location Selection: Distinguishing Join Point and Pointcut

### 2.1 Join Point Is an Interceptable Location

A **join point** is a defined point during program execution where an AOP mechanism *is capable of* attaching additional handling. For example: when calling a method, when entering a method body execution, or other events supported by the mechanism.

Distinguish two common cases:

- **Method call:** point on the caller side issuing a call to a method.
- **Method execution:** point executing the target method body.

If method A calls B three times, we have three call points and correspondingly three executions of B. However, a wrapper intercepting external calls may see calls passing through the wrapper while not seeing internal calls inside B. A code-transforming mechanism may observe other points. Thus, do not assume supporting one join-point kind implies supporting all others.

**A join point is a candidate site for intervention**, not yet implying any advice ran there.

### 2.2 Pointcut Is a Selection Rule

A **pointcut** describes a set of join points meeting conditions. Conditions can rely on method signature, class, code scope, or runtime data if supported by the mechanism.

Described in pseudocode, independent of library syntax:

~~~text
pointcut: executions of reserve(user, seats)
advice:   record info before and after business logic
~~~

The first line is **location selection**; only the second line states **behavior to execute**. You can keep the same pointcut and swap logging advice for timing advice. Conversely, you can apply the same advice to another set of points, provided data and execution contracts align.

Some selection rules can be resolved via static structure like method name and signature. Others must be evaluated at runtime, such as checking the actual runtime object type or argument values. Thus, not every pointcut is merely a method-name search.

**Selecting too broadly** clutters logs, wastes resources, or interferes with unrelated code. **Selecting too narrowly** leaves important call paths unobserved or unprotected. Test suites must confirm both positions that *must be selected* and positions that *must not be selected*.

### 2.3 Do Not Confuse Selection Points with Security Decisions

Suppose every data deletion must pass an authorization check. If the pointcut only selects calls that "already have sufficient permission," unauthorized calls might **never enter the checking advice** and still reach business logic if no other barrier exists. A cleaner organization is selecting **all points needing protection** and performing authorization evaluation inside consistently applied behavior.

Conclusion: a pointcut answers **"which points to examine?"**. Allowing or denying an action is the responsibility of an enforcement policy at an appropriate boundary.

## 3. Context Passing: What Does Context Binding Solve?

After identifying a point, advice usually needs concrete data for **this specific invocation**, not just the method name. **Context exposure/binding** brings available data into the advice's processing scope.

Example:

~~~text
reserve("Lan", 2)
~~~

Context can include:

| Context group | Example | Purpose |
| --- | --- | --- |
| Join-point info | Name, signature of `reserve` | Name operations, classify logs/metrics |
| Related object | Target object receiving the operation | Identify the component being acted on |
| Runtime arguments | `"Lan"`, `2` | Observe data of the specific call |
| Result | Returned booking code | Confirm success, record permitted outcome |
| Exception | `IllegalArgumentException` | Classify and record errors |
| Validated business/infra context | Correlation ID, authenticated identity | Correlate events and check policies |

Understand the **timing of data availability**. Before business logic runs, we may have the signature and arguments, yet cannot yet have the business result. Normal completion provides the return value; failure provides the exception. Some advice runs only on the success branch, some only on the error branch. Data binding must match the point kind and execution branch.

Two easily confused concepts:

- **Point-descriptive info** is relatively stable, such as method signature.
- **Dynamic info** varies per run, such as `seats=2` the first time and `seats=0` the next time.

The same pointcut can select both calls; context binding lets advice distinguish the data of each call.

In some AOP models, a selection expression both checks a condition and binds parameter names to pass to advice. This does not collapse the three responsibilities into one: **selection decides which points**, **binding decides what data is supplied**, and **advice decides what action occurs**.

### 3.1 Context Passing Does Not Automatically Propagate Data

Do not assume information on one execution thread is present inside a background task or another thread. With asynchronous operations, context may need explicit propagation across thread or task boundaries. If a mechanism uses thread-bound state, consider lifecycle, isolation across calls, and cleanup after use.

Context is also not automatically trustworthy. A role string taken from user input does not prove access permissions by itself. Observed log data must be filtered, especially for passwords, tokens, personal data, and sensitive payloads.

## 4. Behavior Execution: Forms of Advice

**Advice** is additional code triggered at matching join points. It can log, measure timing, check permissions, track errors, or perform other processing.

| Behavior type | Timing | Application |
| --- | --- | --- |
| Before | Before business logic | Record START, check preconditions |
| After returning / success | After business logic exits normally | Record result, success counters |
| After throwing / error | When business logic throws an error | Log or classify exceptions |
| After / finally | Upon leaving the wrapped scope | Stop timer, release resources |
| Around | Wraps business logic | Control before/after, forwarding, result, and exceptions |

Exact names and capabilities depend on the implementation mechanism. Do not assume every advice type can block calls or alter return values.

### 4.1 Around Advice and Continuation Mechanisms

Around advice typically has the ability to invoke `proceed` or an equivalent continuation to execute the wrapped target.

~~~text
around(context, proceed):
    started = monotonicTime()
    logStart(context.operation)
    try:
        result = proceed()
        logSuccess(context.operation)
        return result
    catch error:
        logFailure(context.operation, error)
        throw error
    finally:
        recordDuration(monotonicTime() - started)
~~~

The snippet above is **conceptual pseudocode**: `context.operation` is supplied by binding, while logging, forwarding, and timing are advice behavior. Omitting `proceed` can block business execution; calling it twice can execute it twice in mechanisms that allow it. Swallowing errors, altering results, or retrying must respect contracts and safety of business side effects.

## 5. Java 17 Example: Modeling Each Responsibility

The following example uses a **Java dynamic proxy** to illustrate wrapping calls through an interface. This is an illustration of AOP thinking, not an AOP mechanism covering every join-point type.

Save file `AopRolesDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AopRolesDemo {
    interface Booking {
        String reserve(String actor, int seats);
        String status(int requestId);
    }

    static final class BookingImpl implements Booking {
        @Override
        public String reserve(String actor, int seats) {
            System.out.println("BUSINESS reserve");
            if (seats <= 0) {
                throw new IllegalArgumentException("seats must be positive");
            }
            return "R-" + seats;
        }

        @Override
        public String status(int requestId) {
            System.out.println("BUSINESS status");
            return "OPEN";
        }
    }

    // Context of a single invocation.
    record JoinContext(Booking target, Method method, Object[] arguments) {
    }

    @FunctionalInterface
    interface Proceed {
        Object call() throws Throwable;
    }

    // 1. LOCATION SELECTION.
    static boolean pointcut(Method method) {
        return method.getDeclaringClass() == Booking.class
                && method.getName().equals("reserve")
                && method.getParameterCount() == 2;
    }

    static Object invokeTarget(JoinContext context) throws Throwable {
        try {
            return context.method().invoke(
                    context.target(), context.arguments());
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    // 3. BEHAVIOR EXECUTION.
    static Object advice(JoinContext context, Proceed proceed)
            throws Throwable {
        System.out.println("BEFORE " + context.method().getName()
                + " actor=" + context.arguments()[0]
                + " seats=" + context.arguments()[1]);
        try {
            Object result = proceed.call();
            System.out.println("AFTER result=" + result);
            return result;
        } catch (Throwable error) {
            System.out.println(
                    "ERROR " + error.getClass().getSimpleName());
            throw error;
        }
    }

    static Booking weave(Booking target) {
        return (Booking) Proxy.newProxyInstance(
                Booking.class.getClassLoader(),
                new Class<?>[] { Booking.class },
                (proxy, method, args) -> {
                    // 2. CONTEXT PASSING.
                    Object[] callArgs =
                            args == null ? new Object[0] : args.clone();
                    JoinContext context =
                            new JoinContext(target, method, callArgs);

                    if (!pointcut(method)) {
                        return invokeTarget(context);
                    }
                    return advice(context, () -> invokeTarget(context));
                });
    }

    public static void main(String[] args) {
        Booking booking = weave(new BookingImpl());
        System.out.println("RESULT " + booking.reserve("Lan", 2));
        System.out.println("RESULT " + booking.status(7));
        try {
            booking.reserve("Lan", 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER " + ex.getMessage());
        }
    }
}
~~~

Run with Java 17+:

~~~bash
javac AopRolesDemo.java
java AopRolesDemo
~~~

Stdout:

~~~text
BEFORE reserve actor=Lan seats=2
BUSINESS reserve
AFTER result=R-2
RESULT R-2
BUSINESS status
RESULT OPEN
BEFORE reserve actor=Lan seats=0
BUSINESS reserve
ERROR IllegalArgumentException
CALLER seats must be positive
~~~

**Mapping back to the three responsibilities:**

1. `pointcut(Method)` selects only `reserve` calls through the `Booking` interface with two parameters. `status` does not match, so no `BEFORE` or `AFTER` lines appear.
2. `JoinContext` stores the target object, `Method`, and arguments of the *current call*. Both `reserve` calls match the pointcut, yet the first has `seats=2` and the second has `seats=0`.
3. `advice(...)` prints `BEFORE`, calls `proceed.call()`, and prints `AFTER` or `ERROR`. The error branch rethrows; `invokeTarget` unwraps reflection's `InvocationTargetException` to preserve the original exception for the caller.

The name `weave` in the example only denotes **attaching a wrapper when creating a proxy**. Other AOP systems combine code using different techniques; creating a proxy is not the sole definition of weaving.

**Important limitation:** the proxy only intercepts calls passing **through the proxy**. Calling `new BookingImpl().reserve(...)` directly does not go through this selector and advice. Internal calls on the target object also do not automatically pass through the proxy. The example uses the `actor` parameter to illustrate binding, not to represent an identity authentication mechanism.

## 6. Comparing the Three Responsibilities Across Real Scenarios

### 6.1 Logging

- **Location selection:** operations needing recording; include ones that may fail if errors must be observed.
- **Context passing:** operation name, correlation ID, status, and permitted fields.
- **Behavior execution:** log start, success, or failure events while masking sensitive data.

If advice only runs on the success branch, no matter how well error context is designed, error logs never get a chance to run. This is a mismatch between **point selection / advice type** and logging goals.

### 6.2 Timing

- **Location selection:** operations whose latency must be tracked.
- **Context passing:** metric name, operation type, status; avoid high-cardinality labels.
- **Behavior execution:** capture timestamps with an interval clock, invoke business logic, record delta on the exit branch.

Measurement scope depends on where advice attaches: does it include authorization checks, network calls, or wait time? If a call merely kicks off an async task and returns immediately, wrapping the call only reflects *dispatch* time, not *completion* time.

### 6.3 Access Control

- **Location selection:** entry points of protected actions.
- **Context passing:** authenticated identity, action, resource, and policy attributes.
- **Behavior execution:** evaluate permissions and block before protected side effects occur.

A `role` argument passed into context is not inherently trustworthy. Input data is just **data**, whereas verifying provenance and evaluating permissions belong to security policy. You must also inspect call paths bypassing proxies, background tasks, and boundaries outside the interception mechanism's coverage.

## 7. Common Confusions

**Confusing join point with pointcut.** A join point is a point that can be affected; a pointcut is a rule selecting a set of such points. A method existing in a program does not mean all its executions carry advice.

**Confusing point selection with execution.** Having a rule matching `reserve` does not itself print logs, block callers, or measure time. Advice and application order produce actual behavior.

**Confusing binding with selection conditions.** Binding `seats=0` supplies data to advice; the value 0 by itself does not block the call without a rule or behavior checking it.

**Assuming every piece of context is available at every moment.** Return values exist only after normal completion; exceptions appear on the error branch. Thread context does not automatically propagate to every asynchronous task.

**Forgetting continuation in around advice.** Without forwarding, business logic may not run. Calling it twice may run it twice. Swallowing errors presents a different contract to callers.

**Believing selecting the right method name suffices for security.** You must verify all actual entry paths, authenticated identity source, affected resources, and check timing. Critical business invariants may still need protection at the data or domain layer.

## 8. When Multiple Advice Apply Together

Suppose a booking operation requires authorization checks, logging, and latency measurement:

~~~text
Caller
  |
  +-- Start timing
       |
       +-- Check permission
            |-- Denied --> Error (START may not have been logged)
            |
            +-- Log START
                 |
                 +-- Execute business logic
                 |
            +-- Log SUCCESS or ERROR
       |
  +-- Stop timer in exit branch
~~~

If logging is placed outside the permission check, denied requests can also be logged. If the timer is placed inside the permission check, rejection time is excluded from that measurement. Thus, with the exact same **selected point set** and same **context source**, changing **advice ordering** changes observed results.

With multiple aspects, define clear ordering rules and test success, failure, and rejection cases. Ordering actions inside advice must also avoid accidentally logging success on an invocation that throws an error.

## 9. Checklist for Design and Testing

| Scenario | Location selection | Context passing | Behavior execution |
| --- | --- | --- | --- |
| `reserve("Lan", 2)` | Matches | `actor=Lan`, `seats=2` | BEFORE → business → AFTER |
| `status(7)` | Does not match | No context needed for that advice | Advice does not run |
| `reserve("Lan", 0)` | Still matches | `seats=0` | BEFORE → business throws → ERROR; caller gets original error |
| Direct call to `BookingImpl` | Bypasses illustrative proxy | Not passed via proxy | No proxy advice |
| Multiple advice match together | Each policy's point set determined | Each advice gets permitted data | Right order and exit branches |

When testing beyond the example, examine overloads, internal call paths, inherited methods, `null` arguments, `void` returns, unexpected errors, asynchronous tasks, and cases where one point is selected multiple times. Each test group serves a different responsibility; seeing a log line appear does not prove every call needing protection is covered.

## 10. Analysis Practice

Suppose every profile **update** operation must check permissions and log, whereas profile **read** operations only need latency measurement. Someone proposes "select all methods and log all arguments."

Analyze:

- **Location selection:** cleanly split update vs. read scope; avoid automatically attaching update policies to read methods.
- **Context passing:** access control needs authenticated identity and resource; logging receives only disclosable info; latency metrics need metric name and status, usually not the full profile.
- **Behavior execution:** check permissions before updating; record appropriate events on success/error branches; measure duration on the exit branch of read operations.
- **Verification:** test unauthorized users, direct call paths, business failures, sensitive data, and return values/exceptions before and after adding aspects.

**Remember:** **pointcut selects "where/when"**, **binding supplies "which info of the execution"**, and **advice decides "what to do with that info and execution flow"**. Keeping the three responsibilities distinct ensures an aspect stays properly scoped, passes the right data, and produces the right behavior.