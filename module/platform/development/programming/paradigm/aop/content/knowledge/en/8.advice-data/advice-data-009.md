# Separating Context Extraction from Aspect Processing Logic in AOP

> **Objective:** Design advice by separating **how data is collected, normalized, and validated at a join point** from the **processing rules the aspect performs on that data**. Learners must understand join point context boundaries, how to build safe data snapshots, how to implement an independent testable extraction layer, how advice coordinates before/after/exception phases, and limitations around weaving, performance, privacy, and concurrent state.

## 1. The Problem: One Advice Doing Too Much

Suppose an aspect observes payment operations. On every call, the advice needs to determine the method name, read arguments, mask account data, check if the operation should be tracked, generate an event code, write logs, and handle errors. Writing "everything inside one advice" easily produces code like this:

~~~text
around selectedPaymentOperation:
    read signature
    read arguments
    locate account name and amount
    convert / mask sensitive values
    decide which event type to log
    initialize logger, formatter, metrics
    log call started
    try:
        result = proceed()
        read result to decide status
        log call completed
        return result
    catch error:
        read exception
        log error
        throw error
~~~

This is **tool-independent pseudocode**, not the syntax of a specific aspect language.

The snippet mixes at least three responsibilities:

1. **Reading and interpreting the join point:** retrieving signature, target, arguments, metadata, results, and errors.
2. **Applying cross-cutting concern rules:** which events get logged, at what level, how they are counted, and how error types are handled.
3. **Coordinating execution flow:** forwarding to original behavior, preserving return values/exceptions, and running before/after logic at the right times.

Mixing them makes testing difficult, makes switching AOP tools hard, and can accidentally turn context reading into a dangerous business operation. A stronger design separates these into units with clear interfaces and responsibilities.

**Main idea:** advice is the **coordination point**; the extractor is the **context adapter/transformer**; the aspect policy is the **decision-maker and handler for the cross-cutting concern**. Policies should not have to depend directly on join point objects specific to one weaving mechanism.

## 2. Understanding "Aspect Processing Logic" Correctly

In this lesson, **"aspect processing logic"** does not mean copying payment, ordering, or billing logic from the application into the aspect. It refers to the **rules of the concern that the aspect itself owns**.

For example, with an observability aspect:

- Context extraction: identifies `PaymentApi.pay(String,int)`, target class name, permissible amount value, and completion kind.
- Aspect rules: for payment operations, emit one `STARTED` event and one `FINISHED` event; record only the exception class name, not sensitive messages.
- Original business logic: decides whether the payment is valid, computes results, persists state, and calls external systems.

These three groups are distinct.

An auditing aspect should not decide "payment succeeded" merely because a method returned normally if the method returns a business object indicating decline. A timing aspect should not open/close business resources it does not own.

**The purpose of layering is not moving core business logic into aspects, but preventing aspect logic from being tightly coupled to how data is pulled from a concrete join point.**

## 3. Recommended Structure: Adapter → Extractor → Context → Policy

A conceptual architecture model:

~~~text
                       Selected join point
                                |
                                v
                     +----------------------+
                     | Advice / Adapter     |
                     | before/around/after  |
                     +----------------------+
                       |               ^
                       v               |
                +--------------+       | continuation
                | Context      |       | result/exception
                | Extractor    |       |
                +--------------+       |
                       |               |
                       v               |
                +--------------+       |
                | Context      |       |
                | Snapshot     |       |
                +--------------+       |
                       |               |
                       v               |
                +--------------+       |
                | Aspect       |       |
                | Policy       |       |
                +--------------+       |
                       |               |
                       v               |
                +--------------+       |
                | Event Sink / |       |
                | Observer     |       |
                +--------------+       |
                                       |
                      proceed / next --+
                                       |
                                Original body
~~~

The diagram illustrates **responsibilities**; actual call ordering depends on advice kind and when data is read. If policy needs results/exceptions, advice can emit events after `proceed` returns or throws.

### 3.1. What Does the Advice/Adapter Do?

- Receives control at join points selected by the pointcut.
- Retrieves data provided by the AOP model and passes it to the extractor.
- Invokes the policy at appropriate milestones: before, after success, after error, or finally.
- For around advice, decides to continue via `proceed` or an equivalent mechanism **per the defined contract**.
- Preserves original results and exceptions when the aspect is purely observational.
- Keeps coordination concise without complex parsing/formatting in the advice body.

### 3.2. What Does the Context Extractor Do?

- Receives structured raw data from the join point.
- Extracts only permitted/required fields.
- Normalizes operation name, signature, types, and values for observation goals.
- Masks or removes sensitive information.
- Produces a **context snapshot** independent of the AOP tool's direct API.
- Returns errors or missing-data representations per an explicit contract without altering core business logic.

### 3.3. What Does the Aspect Policy Do?

- Receives context adhering to a stable schema.
- Applies cross-cutting rules: which events to emit, which metrics to record, how to classify technical success/failure.
- Dispatches events to sinks/loggers/collectors via a separate interface.
- Needs no `Method`, `Field`, `proceed`, or tool-specific join point objects unless required by the policy itself.

### 3.4. What Is a Context Snapshot?

A **small snapshot** describing a single observation: operation, point kind, target class, safe fields, correlation ID if present, and timestamp if needed. It is not a "copy of the entire application state".

Prefer **immutable** structures so passing between steps is safe and one policy cannot accidentally mutate data used by another.

## 4. What Data Exists at an Interception Point?

Not every join point provides the same fields.

| Data Group | Examples | Notes When Separating Extractor |
|---|---|---|
| **Join point kind** | Method call, method execution, constructor execution | Depends on join point model |
| **Signature** | Name, declaring type, parameter types | Usually structural info |
| **Declared metadata** | Modifiers, annotations if accessible | Interface/implementation sources may differ |
| **Involved objects** | Target, receiver, `this` | May differ in proxies and across AOP models |
| **Runtime arguments** | Order ID, quantity, priority flag | Changes per call, may be sensitive |
| **Result** | Return value on normal completion | Does not exist before original code runs |
| **Exception** | Error exiting the observation boundary | Internally caught errors may not surface |
| **Source location** | File, source line number if provided | Not guaranteed to exist or remain stable |
| **Correlated context** | Correlation ID, task/thread info | Must identify source and propagation rules |

**Do not assume an extractor can read every field in every advice kind.** Before advice does not know results ahead of time. Method execution and method call have different boundaries; a tool using only interface proxies lacks constructor or field-access join points.

A good extractor has an **explicit input contract**: which data is present, which may be missing, and what to do when absent.

## 5. Distinguishing Static Data from Per-Call Data

For a Java method:

~~~java
String pay(String accountId, int amount);
~~~

*This is an illustrative declaration, not a standalone program.*

**Structural information** can usually be reused:

~~~text
declaringType = PaymentApi
memberName    = pay
parameterType = [String, int]
returnType    = String
~~~

**Dynamic information** changes across calls:

~~~text
Call 1: accountId="acct-1", amount=120
Call 2: accountId="acct-2", amount=0
~~~

Do not cache **argument values** by method signature. You may cache **signature formatting** when the cache key and class lifecycle match, yet a context snapshot for each invocation should be built from that exact call's data.

An observation policy needing only operation-level info (`operationName`) may not need to store arguments at all. Limiting information right at the extractor layer reduces leakage risk and processing cost.

## 6. Designing a Context DTO with an Explicit Contract

In Java 17, **`record`** fits many small data snapshots, such as:

~~~java
record InvocationSnapshot(
        String operation,
        String targetType,
        java.util.List<String> safeArguments
) {
    InvocationSnapshot {
        safeArguments = java.util.List.copyOf(safeArguments);
    }
}
~~~

This is an **illustrative Java snippet**, suitable inside an appropriate class/file.

Advantages:

- **Explicitly meaningful field names:** `operation`, `targetType`, `safeArguments`.
- **Stores minimal information:** does not store the full join point, proxy, or target.
- **Immutable at the API surface:** `record` prevents reassigning components after creation; `List.copyOf` yields an unmodifiable list.
- **Decoupled from AOP tools:** policies can be unit-tested simply by constructing the record.

**Caution on "deep immutability":** a `record` holds only immutable references. If a field points to a mutable object, that object's contents can still change. Therefore prefer primitives, `String`, enums, other immutable records, and safe copies of collections.

Do not place a mutable `Object[] args` directly into the DTO merely because it is handy. Arrays can be mutated, and objects inside can carry sensitive data or state that changes after the advice finishes.

## 7. What Should an Extractor Accept and Return?

Two common design directions exist.

### 7.1. Extractor Accepts Raw Join Point Object

~~~text
extract(RawJoinPoint) -> InvocationSnapshot
~~~

Advantage: fewer lines in the adapter. Disadvantage: extractor becomes coupled to a specific AOP API, harder to unit-test independently or migrate to another weaving mechanism.

### 7.2. Adapter Maps Data to a Neutral Input Model

~~~text
Advice reads:
    kind, memberDescriptor, target, arguments

ContextExtractor.extract:
    (kind, memberDescriptor, targetInfo, arguments)
        -> InvocationSnapshot
~~~

Advantage: extractor depends minimally on the AOP mechanism; tests can construct inputs directly. Disadvantage: adapter must map data accurately without losing critical differences between method call and method execution.

Neither choice is universally best for every case. A balanced approach:

- **Adapter** owns tool coupling and gathers provided fields.
- **Extractor** owns **transforming/validating/selecting data** per contract.
- **Policy** knows only the neutral model and aspect rules.

If the extractor needs specialized info such as annotation metadata, pass it through a neutral descriptor rather than handing tool-specific runtime objects down to policy.

## 8. How Should Responsibilities Be Separated in Interfaces?

Tool-independent pseudocode:

~~~text
interface ContextExtractor:
    extract(rawMetadata, runtimeArguments) -> ContextSnapshot

interface AspectPolicy:
    before(snapshot)
    completed(snapshot, completion)

interface EventSink:
    emit(event)

around selectedJoinPoint:
    snapshot = extractor.extract(joinPoint.metadata, joinPoint.arguments)
    policy.before(snapshot)
    try:
        result = proceed()
        policy.completed(snapshot, NormalCompletion)
        return result
    catch error:
        policy.completed(snapshot, ExceptionalCompletion(typeOf(error)))
        throw error
~~~

The above illustrates responsibilities. **Do not copy it verbatim** if the AOP mechanism handles errors, outcomes, invocations, or returns/throws differently; obey the tool's contract.

An extractor **must never call `proceed` itself**. If `proceed` lives inside the extractor, the data-transformation layer has seized business control; testing and reuse become difficult and the original code may run the wrong number of times.

Nor should normal observational policy **call target methods directly via reflection**. Those operations belong to the adapter/around advice's continuation lifecycle, not the responsibility of deciding log content.

## 9. Complete Java 17 Example: Independent Advice Adapter, Extractor, and Policy

To learn how to separate the three responsibilities, the example below uses **Java Dynamic Proxy** as an **illustrative interception boundary**. It does not weave all join points and does not represent the full semantics of any specific AOP tool.

Design:

- `InvocationSnapshot` is an immutable DTO holding only safe info.
- `ContextExtractor` converts `Method`, target, and arguments into a snapshot.
- `AuditPolicy` receives only the snapshot and completion status, knowing nothing about reflection/proxies.
- `AdviceBridge` is the coordinating adapter, forwarding calls to business code and preserving original results/exceptions across the demo paths.
- `PaymentService` is the actual business logic; it knows nothing about the aspect.

Save the file **`SeparatedAdviceDemo.java`**:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

public class SeparatedAdviceDemo {
    interface PaymentApi {
        String pay(String accountId, int amount);
        String status();
    }

    static final class PaymentService implements PaymentApi {
        @Override
        public String pay(String accountId, int amount) {
            System.out.println("[business] pay amount=" + amount);
            if (amount <= 0) {
                throw new IllegalArgumentException("amount must be positive");
            }
            return "ok-" + amount;
        }

        @Override
        public String status() {
            System.out.println("[business] status");
            return "READY";
        }
    }

    record InvocationSnapshot(
            String operation,
            String targetType,
            List<String> safeArguments
    ) {
        InvocationSnapshot {
            safeArguments = List.copyOf(safeArguments);
        }
    }

    enum Completion {
        RETURNED,
        THREW
    }

    static final class ContextExtractor {
        InvocationSnapshot extract(
                Method method, Object target, Object[] arguments) {
            List<String> safe = new ArrayList<>();

            // Expose only fields permitted by the contract.
            if (method.getName().equals("pay")
                    && method.getParameterCount() == 2
                    && arguments != null && arguments.length == 2) {
                safe.add("account=***");
                safe.add("amount=" + arguments[1]);
            } else if (arguments != null) {
                for (int i = 0; i < arguments.length; i++) {
                    safe.add("arg" + i + "=<hidden>");
                }
            }

            return new InvocationSnapshot(
                    method.getDeclaringClass().getSimpleName()
                            + "." + method.getName(),
                    target.getClass().getSimpleName(),
                    safe
            );
        }
    }

    static final class AuditPolicy {
        void started(InvocationSnapshot context) {
            System.out.println("[aspect] enter "
                    + context.operation()
                    + " target=" + context.targetType()
                    + " args=" + context.safeArguments());
        }

        void finished(
                InvocationSnapshot context,
                Completion completion,
                String detail) {
            System.out.println("[aspect] exit "
                    + context.operation()
                    + " outcome=" + completion
                    + " detail=" + detail);
        }
    }

    static final class AdviceBridge implements InvocationHandler {
        private final Object target;
        private final ContextExtractor extractor;
        private final AuditPolicy policy;

        AdviceBridge(
                Object target,
                ContextExtractor extractor,
                AuditPolicy policy) {
            this.target = target;
            this.extractor = extractor;
            this.policy = policy;
        }

        @Override
        public Object invoke(
                Object proxy, Method method, Object[] arguments)
                throws Throwable {
            InvocationSnapshot context =
                    extractor.extract(method, target, arguments);
            policy.started(context);

            try {
                Object result = method.invoke(target, arguments);
                policy.finished(
                        context, Completion.RETURNED, "returned");
                return result;
            } catch (InvocationTargetException wrapped) {
                Throwable cause = wrapped.getCause();
                policy.finished(
                        context, Completion.THREW,
                        cause.getClass().getSimpleName());
                throw cause;
            }
        }
    }

    public static void main(String[] args) {
        PaymentApi target = new PaymentService();
        ContextExtractor extractor = new ContextExtractor();
        AuditPolicy policy = new AuditPolicy();

        PaymentApi observed = (PaymentApi) Proxy.newProxyInstance(
                PaymentApi.class.getClassLoader(),
                new Class<?>[] {PaymentApi.class},
                new AdviceBridge(target, extractor, policy)
        );

        System.out.println("[caller] " + observed.pay("acct-123", 120));

        try {
            observed.pay("acct-999", 0);
        } catch (IllegalArgumentException error) {
            System.out.println("[caller] caught " + error.getMessage());
        }

        System.out.println("[caller] " + observed.status());
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac SeparatedAdviceDemo.java
java SeparatedAdviceDemo
~~~

**Exact stdout:**

~~~text
[aspect] enter PaymentApi.pay target=PaymentService args=[account=***, amount=120]
[business] pay amount=120
[aspect] exit PaymentApi.pay outcome=RETURNED detail=returned
[caller] ok-120
[aspect] enter PaymentApi.pay target=PaymentService args=[account=***, amount=0]
[business] pay amount=0
[aspect] exit PaymentApi.pay outcome=THREW detail=IllegalArgumentException
[caller] caught amount must be positive
[aspect] enter PaymentApi.status target=PaymentService args=[]
[business] status
[aspect] exit PaymentApi.status outcome=RETURNED detail=returned
[caller] READY
~~~

### 9.1. Business Logic and Aspect Do Not Depend on Each Other

`PaymentService` checks `amount` and returns the result string. It **never** calls the extractor, logs audit events, or knows about proxies.

`AuditPolicy` receives `InvocationSnapshot` along with the completion kind and a safe detail string. It **never** knows about `Method.invoke`, `InvocationTargetException`, real account names, or the target object reference.

This is the core benefit of layering: changing how metadata is gathered **does not force rewriting the audit policy**, and changing audit formatting **does not force changing business invocation**.

### 9.2. Why Does the Snapshot Mask the Account?

In `pay`, the extractor intentionally replaces every account ID with `"account=***"`. The policy never receives the raw value, making accidental logging unlikely. The `amount` field is chosen to illustrate unmasked data under the **example's own convention**.

In real applications, even monetary amounts can be sensitive. The list of permissible fields and masking rules must derive from concrete data contracts and privacy requirements.

### 9.3. Why Not Use `arguments.toString()`?

`Object[]` does not have a `toString()` that prints contents usefully, and `Arrays.toString(arguments)` can print sensitive info or trigger `toString()` on complex objects. The extractor must not serialize the argument array arbitrarily.

Here the extractor uses an **illustrative allowlist**: only for the two-parameter `pay` method does it read `amount`; all other parameters are hidden. Matching by name/parameter count works for a small demo, yet in real systems inspect the **exact signature, metadata, or descriptor** to avoid confusing same-named overloads.

### 9.4. Why Is `result` Not Stored in the Entry Context?

The snapshot is created **before invoking the original body**, so no return value exists yet. Once the body finishes, `AdviceBridge` passes `Completion.RETURNED` or `Completion.THREW` to the policy.

Keeping the **entry snapshot** and **completion event** separate avoids putting a `result` field into context while unknown, or mutating a DTO from "incomplete" to "completed".

### 9.5. Why Unwrap `InvocationTargetException`?

When invoking `method.invoke(target, arguments)`, errors thrown by the original body get wrapped in `InvocationTargetException`. The adapter unwraps it so the policy classifies the **original error type** and rethrows the cause itself.

This is a characteristic of **reflection in the example**, not mandatory syntax for every around advice. Other weaving mechanisms may pass returns/throws directly through continuations.

### 9.6. The Example's Scope Does Not Cover All Adapter Failures

The example illustrates handling **normal method returns** and **target throws wrapped in `InvocationTargetException`**. If the **extractor, policy, or reflection infrastructure itself** throws another error, the adapter code may not emit an exit event and aspect errors could impact callers.

This **must not be treated as a complete production design**. Later sections analyze error strategies and testing for infrastructure/aspect failures. It is important not to hide the limits of a program designed purely to teach layered architecture.

## 10. Criteria for a Good `ContextExtractor`

A dedicated extractor should have these qualities:

### 10.1. Clear Inputs and Outputs

Its interface explicitly declares which data it reads and what type it returns; it does not silently access global variables or log directly.

### 10.2. Minimal Side Effects

Ideally, the extractor is a pure data transformation: identical valid inputs yield identical snapshots (aside from dynamic metadata declared as part of the input). It performs no network I/O, database writes, or callbacks into business logic.

### 10.3. Never Controls `proceed`

Only the advice/adapter coordinates `proceed` or equivalents. The extractor never runs business code, retries, or short-circuits.

### 10.4. Does Not Expose Unnecessary Data

Applies allowlists and masking **before** handing data to policy or sinks. Also limits intermediate data retained too long.

### 10.5. Handles Missing Data Gracefully

If source location is unavailable, target is `null`, or the model provides no parameter names, the extractor returns an `unknown`/optional representation per schema or handles it per contract. Never guess unobserved fields.

### 10.6. Predictable Cost

Avoids traversing large payloads, calling `toString()` indiscriminately, excessive deep copying, or expensive repeated reflection when unnecessary.

### 10.7. Independently Testable

Can be invoked with mocked data without activating real AOP, then checked against the snapshot. This is a direct benefit of separating responsibilities.

## 11. Unit-Testing the Extractor Without Running the Whole Aspect

A well-designed extractor should be tested as a transformation function. Example cases for `ContextExtractor` in the Java 17 program above:

| Input | Expectation |
|---|---|
| `PaymentApi.pay("acct-123",120)` | Operation `PaymentApi.pay`; target `PaymentService`; args only `account=***`, `amount=120` |
| `PaymentApi.pay("acct-999",0)` | Account still masked; amount is `0` |
| `PaymentApi.status()` | Operation `PaymentApi.status`; args is empty list |
| Another method with arguments | Every argument masked with placeholder |
| Original argument array mutated after extraction | Snapshot unchanged because it stores only safe strings and `List.copyOf` |
| Signature not matching allowlist policy | Does not leak unapproved values |

### 11.1. A Minimal Java 17 Test

Assuming the classes reside in `SeparatedAdviceDemo`, we can add **a verification method** below inside that class (this is a **snippet to embed in the example**, not a standalone runnable file):

~~~java
static void verifyExtractor() throws Exception {
    var method = PaymentApi.class.getMethod(
            "pay", String.class, int.class);

    var extractor = new ContextExtractor();
    var context = extractor.extract(
            method, new PaymentService(),
            new Object[] {"private-account", 120});

    if (!context.operation().equals("PaymentApi.pay")) {
        throw new AssertionError("wrong operation");
    }
    if (!context.safeArguments().equals(
            List.of("account=***", "amount=120"))) {
        throw new AssertionError("unexpected safe arguments");
    }
    if (context.safeArguments().toString()
            .contains("private-account")) {
        throw new AssertionError("sensitive data leaked");
    }
}
~~~

To run this verification in the example, call `verifyExtractor()` from `main` or from a compatible Java test suite. Since the method prints nothing on success, `main`'s illustrative stdout **remains unchanged** when embedded and called at the start of `main`.

The key point is that **you do not need to create a proxy** to verify data masking. AOP/integration tests are still needed at another layer to verify the extractor is actually invoked at the expected join points.

## 12. Testing Policy Independently with Mock Context

Likewise, policy should not require a real join point object to run.

Pseudocode:

~~~text
snapshot = InvocationSnapshot(
    operation="PaymentApi.pay",
    targetType="PaymentService",
    safeArguments=["account=***", "amount=120"])

sink = FakeEventSink()

policy = AuditPolicy(sink)
policy.started(snapshot)
policy.finished(snapshot, RETURNED, "returned")

assert sink.events == [
    EnterEvent("PaymentApi.pay", ...),
    ExitEvent("PaymentApi.pay", RETURNED, ...)
]
~~~

This is **architecture-illustrative code**, not standalone Java syntax.

Using a **fake sink** keeps tests from writing real logs or calling external services. Policy testing focuses solely on event emission decisions; it needs no `Method`, `Proxy`, or knowledge of how the AOP engine binds parameters.

To achieve this in production code, separating `AuditPolicy` from `System.out` via an `EventSink` interface is a valuable step. The demo uses `System.out` directly only so stdout is easy to inspect.

## 13. Distinguishing Extractor, Policy, and Advice Adapter Tests

The three layers should each have separate tests:

| Layer | What to Test | What Not to Assume |
|---|---|---|
| **Extractor unit test** | Metadata mapping, masking, normalization, null/missing-field handling | Does not need weaving |
| **Policy unit test** | Rules for picking event types, completion classification, calling sink | Does not need tool join point objects |
| **Adapter/integration test** | Pointcut matches, adapter invoked, `proceed` once, return/throw preserved | Do not rely solely on `extract()` tests |
| **System/observability test** | Events reach sink properly at runtime, privacy limits and emit counts | Do not extrapolate from demo stdout |

**Passing extractor unit tests does not prove the pointcut covers all required call paths.** Conversely, an integration test showing a log line does not prove the extractor leaks no data across other overloads and failure modes.

## 14. Mistake: Letting the Extractor Depend on Policy

A poor design:

~~~text
extract(joinPoint):
    if methodName startsWith "pay":
        log("PAYMENT STARTED")
    updateMetrics()
    return rawArguments
~~~

Here the component named extractor both **reads** context and **executes policy**. Consequences:

- Impossible to test mapping without emitting logs.
- Changing audit rules forces editing join point extraction code.
- Reusing the extractor for metrics can trigger unwanted logs.
- Calling extraction multiple times can emit duplicate wrong events.
- Raw data is returned to policy, increasing leakage risk.

How to split:

~~~text
snapshot = extractor.extract(joinPoint)
policy.recordStart(snapshot)
~~~

The extractor returns only a safe snapshot; policy decides whether to emit events. If multiple policies are needed, they can share a schema while maintaining clear contracts on ordering and access permissions.

## 15. Opposite Mistake: Pushing All Context Decisions into Advice

Another design that is hard to maintain:

~~~text
around selected:
    if joinPoint.kind == METHOD_EXECUTION:
        if joinPoint.signature.name == "pay":
            if joinPoint.args.length == 2:
                account = joinPoint.args[0]
                amount = joinPoint.args[1]
                ...
    policy.handle(account, amount, declaringClass, ...)
~~~

Here the advice becomes a giant extractor. When adding overloads, method calls, constructors, or new context fields, `proceed` coordination risks breaking while updating mappings.

The solution is moving data mapping/normalization into **a named function with its own contract**. Advice becomes much cleaner:

~~~text
snapshot = extractor.extract(joinPointContext)
policy.before(snapshot)
return proceed()
~~~

If policy needs results/exceptions, advice passes completion events to policy after `proceed` without mixing signature-parsing code and flow-control code.

## 16. Why Not Pass `RawJoinPoint` Directly Down Through Every Layer?

A raw join point object can hold broad access:

- Original argument list containing sensitive data.
- Target reference permitting access to mutable state.
- Weaving/proxy engine data tied to the current invocation lifecycle.
- APIs like `proceed`, `getThis`, `getTarget`, `getArgs`, or equivalents with tool-dependent semantics.

Passing it directly across many layers makes policies **tool-dependent**, makes reading excess data easy, and risks misinvoking the original target. Retaining the join point after the invocation finishes can violate the mechanism's lifecycle contract.

A small context snapshot acts as a **least-privilege** boundary: providing only needed fields and denying policies control over the business call.

**Intentional exception:** some aspects genuinely require specialized join-point capabilities in policy (e.g., a policy permitted to transform arguments). In that case, define a narrow capability interface separate from the observational extractor rather than assuming all policies control `proceed`.

## 17. Signatures, Metadata, and Target Objects: Mapping the Right Sources

In Java:

~~~java
interface PaymentApi {
    String pay(String account, int amount);
}

final class PaymentService implements PaymentApi {
    public String pay(String account, int amount) {
        return "ok";
    }
}
~~~

These are **illustrative declarations**, not a standalone program.

A proxy for `PaymentApi` may provide the `Method` declared on the interface. Therefore:

- `method.getDeclaringClass()` can be `PaymentApi`.
- `target.getClass()` is `PaymentService`.

These are **two accurate pieces of info for different purposes**. The extractor must not mistake declaring type for runtime target type or vice versa.

Similarly, annotations may be declared on the interface or implementation. A reflection method from the interface **does not automatically carry all annotations from the implementation method**. If policy relies on annotations, the extractor/adapter must specify the metadata source and tool lookup rules explicitly.

### 17.1. Generics, Overloads, and Signature Variants

Method `submit(String)` differs from `submit(String,int)`. An extractor picking policies solely by name can confuse overloads. With Java generics, type arguments can undergo **type erasure** in bytecode; do not treat `List<String>` and `List<Integer>` as two distinct runtime signatures.

To stay safe, use a well-defined **operation descriptor**: join point kind, declaring type, method name, parameter types, and necessary metadata, rather than relying on a short name.

## 18. How Should Context Extraction Errors Be Handled?

There are two distinct error kinds:

1. **Original business error:** the observed processing throws an exception.
2. **Aspect/extractor/policy/sink error:** reading metadata, masking, formatting, or recording fails.

If the aspect is **observation-only**, a common requirement is not letting telemetry errors fail a business operation that would otherwise succeed. Yet if the aspect enforces **a mandatory guarantee** (such as policy verification at a designed boundary), choosing "ignore all errors and proceed" can violate correctness/security.

Classify policies clearly:

| Concern Kind | Error-Handling Direction to Consider |
|---|---|
| Best-effort metrics | Minimize business impact; mark dropped metrics through appropriate channels |
| Best-effort diagnostic logs | Have safe fallback/aggregation or drop strategies |
| Mandatory audit | Define explicit fail-closed/fail-open contracts, storage durability, and error reporting |
| Security control | Never silently ignore errors in mandatory checks |
| Mandatory context cleanup | Must preserve primary error while reporting cleanup errors |

### 18.1. If Extractor Fails Before `proceed`

An around advice calls the extractor **before** `proceed`. If the extractor throws, business code may **never execute**. That may be intentional for mandatory policies, yet is an unwanted risk for best-effort logging.

You can wrap the extractor safely to emit a minimal snapshot or report missing data, **only when policy allows**. Do not blindly substitute `"unknown"` on every error and silently pretend observation data is complete.

### 18.2. If Policy Fails After `proceed`

Business work may have finished, yet the policy/sink recording the result throws an error. Callers risk seeing an aspect error even though the business operation succeeded.

If business logic already threw an error and cleanup/policy also throws, the aspect error can **mask the original cause**. To preserve original errors, define explicit contracts when simultaneous exceptions arise.

### 18.3. Never Throw or Return Inside `finally`

In Java, `return` or `throw` inside `finally` can overwrite a pending return value or exception. Cleanup code in advice should avoid this unless implementing an intentional, tested transformation policy.

## 19. Entry Snapshots and Exit Events

A well-layered model often has **two milestones**:

~~~text
Entering join point:
    entry = extractor.extractEntry(rawContext)
    policy.onEntry(entry)

    result = proceed()

Normal exit:
    completion = extractor.extractReturn(entry, result)
    policy.onCompletion(completion)

Exceptional exit:
    completion = extractor.extractFailure(entry, error)
    policy.onCompletion(completion)
    throw error
~~~

This is pseudocode, not AOP tool syntax.

Because return values and exceptions do not exist at entry, consider two record types:

~~~text
EntrySnapshot(operation, safeArguments, correlation)
CompletionSnapshot(entryId, completionKind, safeResultOrErrorType)
~~~

This avoids creating a mutable object with initially `null` fields mutated later; concurrent policies observing it also do not have to worry about another thread modifying the snapshot after receipt.

### 19.1. "Method Return" Does Not Mean "Business Success"

A method can normally return a `DECLINED` result. Completion kind `RETURNED` states that no exception escaped the method boundary. Business status must be interpreted from the **result contract** if policy genuinely needs it, and only when permitted to read it.

### 19.2. "Method Return" Does Not Mean Asynchronous Task Completion

A method can return a `CompletionStage` or handle to running work. If policy needs to observe when the task completes, you need an extractor/adapter for **that completion event** or an appropriate callback mechanism. Advice around the returning method observes only the method boundary.

## 20. Concurrency, Nesting, and Context Lifecycle Notes

### 20.1. Do Not Use Global Variables as Invocation Snapshots

If advice writes `currentOperation` into a shared static variable, two threads or two nested calls can overwrite each other. Instead, keep snapshots in **per-invocation local variables** or a context mechanism explicitly designed per call.

### 20.2. Thread-Bound Context Needs Save-Restore

A `ThreadLocal` used for correlation can fit synchronous calls, yet with nested advice, setting a new value requires **restoring the old value** instead of clearing unconditionally. Otherwise, inner advice wipes out outer advice's context.

### 20.3. Do Not Retain `RawJoinPoint` for Later Processing

When sending events asynchronously to a queue, send a **minimal, immutable snapshot**, not a raw join point holding target references and mutable argument arrays. The original context may only be meaningful within the invocation's lifetime.

### 20.4. Bounded Data

An argument can hold large datasets. Snapshots should keep only necessary fields, bounded sizes, or safe reference codes, rather than copying entire object graphs through queues.

## 21. Extending to Multiple Join Point Kinds

If an AOP system supports **method call**, **method execution**, **constructor execution**, and **field get/set**, those point kinds carry different descriptive info. Do not design the extractor assuming `Method` and `Object[] args` always exist.

One way to extend:

~~~text
sealed ContextDescriptor:
    MethodDescriptor(kind, declaringType, name, parameterTypes)
    ConstructorDescriptor(kind, declaringType, parameterTypes)
    FieldDescriptor(kind, declaringType, fieldName, fieldType)

Extractor:
    extract(descriptor, runtimeData) -> ContextSnapshot
~~~

This is architecture-illustrating pseudocode. A Java 17 system can express a closed hierarchy using a `sealed interface` and implementing records.

**Not every join point kind needs the exact same schema.** For instance, field-set has an assigned value, field-get has a read value; constructor execution has no method-style return type. Specialized context types can avoid lots of `null` fields and unsafe casts.

### 21.1. Method Call and Method Execution Cannot Be Blindly Merged

The call site is where the caller initiates the call; execution is where the target runs. If policy observes "called from which module", call-site info must be captured at a join point kind with appropriate semantics. If an extractor has only method execution metadata, it cannot reliably infer the caller from the method signature.

### 21.2. Reading Metadata Differs from Interception Capability

Java Reflection can read `Method`, `Constructor`, and `Field`. That **does not prove** an AOP tool supports advice on every method call, constructor, or field access. Verify the join point model, weaving scope, and runtime paths before implementing extractors for those point kinds.

## 22. Which Layer Do Pointcut Conditions Belong To?

Pointcuts decide **which points** get selected. Extractors decide **which data** gets pulled once inside the adapter. The two concepts are distinct.

Example:

~~~text
Pointcut:
    select method execution in the payment operation group

Extractor:
    build snapshot with operation, targetType, and safe amount

Policy:
    log enter / exit for all matching points
~~~

If part of a condition depends on runtime arguments, an AOP language may offer **dynamic pointcuts**. Do not arbitrarily move all selection logic into the extractor pretending the effect is equivalent: that way, advice has already been triggered and paid overhead before the extractor decides to skip.

Conversely, do not cram all formatting and masking rules into the pointcut. Pointcuts should describe the point set, while extractors provide clean data for policies to act on.

**A maintainable boundary:** pointcuts choose *where* to observe, extractors choose *which data* to carry, and policies choose *how to react*.

## 23. When Should an Extractor Know About Policy?

Not every system wants an extractor completely "oblivious" to goals. To select safe fields, an extractor may accept **configuration** such as:

~~~text
ExtractionPolicy:
    allowedFields = ["operation", "targetType", "amount"]
    redactFields = ["accountId"]
    maxStringLength = 120
~~~

That differs from the extractor itself deciding whether to write audits or emit metrics.

- **Extraction configuration** describes permissible output fields and data protection rules.
- **Aspect policy** describes actions taken on extracted snapshots.
- **Sink policy** describes destinations, formats, and durability when emitting events.

Separation of concerns **does not necessarily** mean every class is configuration-free. What matters is avoiding circular dependencies where changing logging forces editing reflection code in every advice.

## 24. Performance: Separation Must Not Become Unbounded Copying

Allocating a DTO per join point has a cost. Yet mixing everything inside advice is not free either. Measure the main costs:

1. Retrieving signatures/annotations on high-frequency paths.
2. Copying or formatting arguments.
3. Normalizing, masking, and serializing data.
4. Allocating DTOs and events.
5. Synchronous or asynchronous sink emission.
6. Evaluating dynamic conditions.
7. Logging on hot paths.

Possible cost reductions:

- Keep pointcuts narrow enough not to intercept points needing no observation.
- Cache **static metadata** by appropriate identifiers and class loader lifecycles.
- Never cache **runtime arguments** as static data.
- Extract only fields actually required by policy.
- Limit `toString()` calls on objects of unknown origin.
- Use lightweight, size-bounded schemas/snapshots.
- If queuing, design capacity bounds, backpressure, and explicit drop policies.

Do not assume every AOP implementation optimizes steps the same way. Measure using the actual mechanism, pointcuts, and realistic workloads.

## 25. Common Mistakes and Fixes

### 25.1. "Extractor" Both Logs and Calls Target Code

**Mistake:** the data-transformation component has side effects and flow control.

**Fix:** extractor returns snapshots; adapter handles `proceed`; policy/sink handles event emission.

### 25.2. Policy Receives the Tool's Raw Join Point Object Directly

**Mistake:** policy becomes coupled to the AOP API, hard to unit-test, and able to read raw arguments unnecessarily.

**Fix:** pass a neutral context DTO; confine tool dependencies to the adapter.

### 25.3. Context Holds `Object[]` Without Snapshotting

**Mistake:** arguments are a mutable array that may hold sensitive objects; mutations after event emission create inconsistent data.

**Fix:** copy permissible data into immutable/normalized types.

### 25.4. Calling `toString()` on All Arguments

**Mistake:** leaks secrets, produces huge logs, or triggers side effects.

**Fix:** allowlists, masking, size limits; never serialize arbitrary objects.

### 25.5. Relying on Method Name While Ignoring Signature

**Mistake:** same-named overloads have different parameter contracts.

**Fix:** use descriptors with declaring type, name, and parameter types; test overloads.

### 25.6. Confusing Declared Type with Runtime Type

**Mistake:** treating the interface method's declaring type as the target's actual class.

**Fix:** separate `declaringType` and `targetType`, capturing only what is needed.

### 25.7. Catching Aspect Errors and Always Letting Operations Proceed

**Mistake:** for mandatory policies, fail-open can violate security requirements.

**Fix:** define error policies based on how mandatory the aspect is, not coding convenience.

### 25.8. Logging Errors Mask Business Exceptions

**Mistake:** advice throws a new exception while handling the original error.

**Fix:** define observation error policies and preserve original causes per contract; test double failures.

### 25.9. Using `ThreadLocal` Without Restoring

**Mistake:** nested contexts break or data leaks to subsequent tasks on thread pools.

**Fix:** save old values, restore in `finally`, and design async context handoff separately.

### 25.10. Keeping Raw Context After the Method Finishes

**Mistake:** invocation lifetime may have ended; references to targets or `args` remain mutable.

**Fix:** build a minimal snapshot before queuing or handing off to callbacks.

### 25.11. Letting Policy Judge Business Success Solely by Exceptions

**Mistake:** a method can normally return a decline status or a handle to incomplete work.

**Fix:** distinguish technical completion from business outcome; read from the right contract and observation point.

### 25.12. Treating One Extractor Unit Test as Sufficient for the Whole System

**Mistake:** extraction works, yet the pointcut fails to match or calls bypass weaving.

**Fix:** combine extractor, policy, adapter, and runtime integration tests with positive and negative call paths.

## 26. Advanced Scenario: Multiple Policies Sharing One Snapshot

A system can have multiple concerns:

- Metrics need only operation and completion.
- Audits need operation, correlation ID, and a few permitted fields.
- Tracing needs operation, span context, and timestamps.
- Diagnostics need extra metadata when debug mode is enabled.

A single overly broad shared snapshot easily exposes excess data to every policy. You can choose:

1. **A minimal base context**, with specialized extractors producing extensions per privilege.
2. **Purpose-specific DTOs**, such as `MetricContext` and `AuditContext`.
3. **A shared structural descriptor**, plus conditionally extracted runtime parts.

Trade-off: too many DTOs add complexity; one overly broad DTO adds risk. Choose based on sensitivity and rate of change of each concern.

**Do not hand all raw arguments to every policy merely because it makes the API more convenient.**

## 27. Checklist for Designing an Aspect with a Dedicated Extraction Layer

1. Have I verified which **join point kinds** and weaving scope are actually supported?
2. Which points does the pointcut select, and which cases are included/excluded?
3. Does the advice strictly handle **coordination** and preserve returns/throws?
4. Does the extractor have an explicit input/output data interface?
5. Does the snapshot separate structural metadata from runtime data?
6. Is the snapshot immutable, size-bounded, and free of unnecessary raw references?
7. Are allowlists/redaction applied to arguments and return values?
8. Can the policy be unit-tested without an AOP engine?
9. Is there a fake sink to verify event counts and types?
10. Are extractor/policy/sink errors handled under explicit mandatory or best-effort rules?
11. Are advice ordering, nested calls, and concurrency verified?
12. Is a method return ever mistaken for an async task having completed?
13. Were **success**, **exception**, **non-matching pointcut**, and **unwoven path** cases all tested?
14. Was absence of sensitive data verified in logs, exception messages, and fallback fields?
15. Is extraction logic duplicated across advice, and can it be standardized in a properly scoped class?

## 28. Self-Check Exercises

### Exercise 1: Separating Responsibilities

An advice directly calls `joinPoint.getArgs()`, formats JSON, sends audit messages, evaluates `proceed` results, and performs retries itself. Identify the three responsibilities being mixed.

**Answer:** reading/transforming context; audit policy and sink emission; coordinating original flow via continuation. Retry itself is a control policy with its own contract and should not be accidentally folded into an extractor.

### Exercise 2: Which Data Should Not Enter the Snapshot?

The metrics layer needs only operation kind and duration. Should it retain the entire `Object[] args` "for convenient lookup later"?

**Answer:** no. Keep only required fields; storing raw arguments increases privacy risks, cost, and mutability hazards.

### Exercise 3: Does Policy Need `Method`?

A policy only decides whether to log `STARTED` or `FINISHED` by operation. Does it need to receive `java.lang.reflect.Method`?

**Answer:** usually no. An `InvocationSnapshot` with a normalized operation and completion is enough. `Method` belongs in the adapter/extractor when metadata is needed.

### Exercise 4: Extractor Error

A best-effort logging extractor throws an exception before advice calls `proceed`. What can happen?

**Answer:** the original business code may never execute, even though the policy was meant only to observe. Aspect boundary errors must be designed explicitly and tested for that scenario.

### Exercise 5: Normal Return Yet Business Failure

A method returns `PaymentResult.declined()` without throwing an exception. What should the completion snapshot record if observing only the method boundary?

**Answer:** `RETURNED` or an equivalent status. Payment decline is a **business outcome**, not automatically an exceptional completion.

### Exercise 6: Context with Async

An advice puts a `RawJoinPoint` holding target and `args` onto a queue for deferred processing. What could go wrong?

**Answer:** mutable objects, join point lifecycle expiration, data leaks, and retaining large references; a safe, small, sufficient snapshot is needed instead.

### Exercise 7: Overloads

An extractor masks accounts for a method named `pay`, then an overload `pay(Account, String)` is added. Is checking only `method.getName().equals("pay")` enough?

**Answer:** no. You must inspect an appropriate descriptor/signature or contract metadata to map arguments accurately per overload.

### Exercise 8: Boundary Testing

Both extractor and policy pass unit tests, yet calling `target.pay(...)` directly emits no audit when using an interface proxy. Which layer causes this?

**Answer:** the runtime/weaving boundary of the proxy adapter. Unit tests of those two layers do not prove all call paths went through the proxy.

### Exercise 9: Multiple Policies

Metrics need the operation, audits need the masked account, and tracing needs correlation. Should all three receive raw arguments and filter them independently?

**Answer:** not by default. Better to use least-privilege minimal data, via a shared or specialized extractor with explicit schemas and masking prior to delivery.

## 29. Takeaways

- **Advice/adapter** is responsible for crossing the AOP boundary and coordinating continuations, returns, and exceptions.
- **Context extractor** is responsible for converting join point data into a **minimal, safe, testable snapshot**.
- **Aspect policy** is responsible for observation/audit/measurement rules; it does not need to understand reflection or weaving mechanisms unless required.
- **Event sink** is a separate dependency for emitting/writing events; policies can be tested with fake sinks.
- **Structural metadata** such as signatures differs from **arguments/results/exceptions** of each dynamic occurrence.
- Never pass broad-privilege or mutable raw data across layers when only a few normalized fields are needed.
- Layering does not remove the duty to verify **pointcuts, join point models, weaving scope, and runtime paths**.
- A well-designed observational aspect has explicit contracts for **its own errors**, privacy, concurrency, and asynchronous completion.

A simple self-test: **"If tomorrow I swap the AOP mechanism while keeping the same audit policy, do I only edit the join-point reader/adapter, or am I forced to rewrite the entire policy?"** If policy receives only a well-defined, immutable, neutral context, changes stay better isolated, while tests become simpler and far more trustworthy.
