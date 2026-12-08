# Core Concerns and Cross-Cutting Concerns in AOP

A program must both **perform its business logic correctly** and satisfy operational requirements such as monitoring, access control, auditing, and error handling. Aspect-Oriented Programming (AOP) helps us reason more clearly about those two groups of concerns, especially when the same rule appears in many places.

This lesson focuses on how to **identify, distinguish, and organize** core concerns versus cross-cutting concerns. AOP terminology and a Java example illustrate how to separate responsibilities; they do not turn every shared rule into an aspect.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what a "concern" is and why it differs from a function or a class.
- Identify core concerns and cross-cutting concerns by **responsibility and context**, rather than by name.
- Point out two problems when code handling one concern is scattered or tangled with code of another concern.
- Describe how AOP can centralize shared policies around selected execution points.
- Distinguish business logic that should stay in the business domain from infrastructure logic that can be separated; evaluate the limits and risks of separation.

## 2. What Is a "Concern"?

In software design, a **concern** is a requirement, rule, responsibility, or perspective that the system must address. It answers the question: "What needs to be ensured or performed?" A single concern can span multiple classes, multiple functions, or even multiple processes.

Examples in a ticket-booking application:

- **Seat reservation:** check available seats and transition a seat to the reserved state.
- **Pricing:** apply ticket prices, discounts, and taxes according to business rules.
- **Auditing:** record who performed a sensitive operation and its outcome.
- **Monitoring:** record the timestamp, duration, and failure cause of requests.
- **Access control:** allow only appropriate users to perform an operation.

One method may serve multiple concerns. Conversely, one concern may require coordinating multiple methods. Therefore, **a concern is a way of dividing responsibilities**, not synonymous with "each concern must have exactly one class."

### 2.1. Core concern

This is the responsibility that directly implements **the primary purpose of a feature or system**. Without it, the feature no longer performs the work users actually need.

For ticket booking: finding showtimes, confirming available seats, applying pricing rules, holding seats, and issuing tickets are core tasks. They represent concrete business logic; they cannot be replaced by a generic logging operation.

A system may have multiple core concerns. "Core" is typically defined by **the boundary under consideration**: calculating prices is core to a pricing service, whereas for a tool whose sole job is performance measurement, measurement itself may be that tool's core purpose.

### 2.2. Cross-cutting concern

This is a responsibility that has **the same nature or policy applied across multiple functional parts**, so the code implementing it tends to repeat across components whose main tasks are different.

Common examples:

| Concern | Cross-cutting manifestation | What to distinguish |
| --- | --- | --- |
| Operational logging | Log start, completion, and errors of many operations | Content of significant business events may belong to the business domain |
| Monitoring, timing, tracing | Measure many calls, correlate requests across layers | Must not distort results or leak sensitive data |
| Auditing | Record who performed a controlled action | Rules on **which events must be recorded** are often tied to business and legal requirements |
| Authentication / access control | Apply shared policy at multiple entry points | Rules for specific ownership, quotas, or state may be core rules |
| Transaction boundary management | Begin, commit, or roll back around a unit of work | Consistency boundaries and business invariants must be defined properly |
| Fault-tolerance policies | Timeouts, retry limits across many external calls | Must not unconditionally retry operations with side effects |

**Cross-cutting does not mean secondary, optional, or unimportant.** Access control and auditing can be mission-critical. "Cross-cutting" refers to scope of impact and the tendency of code to disperse, not priority rank.

### 2.3. Two Dimensions of a Feature

Imagine the features "Book Ticket" and "Refund Ticket" as two vertical workflows. Both need several horizontal policies:

| Policy / Feature | Book Ticket | Refund Ticket |
| --- | --- | --- |
| Specific business rules | Check seats, calculate price, issue ticket | Check refund conditions, calculate refund amount |
| Technical logging | Can be shared | Can be shared |
| Duration measurement | Can be shared | Can be shared |
| Recording sensitive operations | Need to determine events to record | Need to determine events to record |
| Permission check | Conditions of the booking action | Conditions of the refund action |

The "shared" cells are candidates to consolidate into a single policy; the cells containing rules specific to each action still require business decisions. This table only helps visualize the two dimensions of responsibility; **it does not by itself prove that every horizontal row should be written with AOP**.

## 3. Why Does This Distinction Matter?

Failing to separate the two kinds of responsibility easily leads to two classic problems.

### 3.1. Scattered code (scattering)

Suppose 20 operations all need to log start time, outcome, and duration. If each operation implements the same recorder itself, the monitoring policy is scattered across 20 places. To change the log format or add a request correlation ID, maintainers must find and edit many snippets.

Consequence: easy to miss a flow, policy drift across places, and bugs during bulk edits.

### 3.2. Tangled responsibilities (tangling)

Inside a single ticket-booking function, lines of code may interleave seat checks, logging, general permission checks, timing, opening transactions, pricing, and technical error handling.

Consequence: reading the code obscures the business sequence; testing business logic faces many unnecessary dependencies; an infrastructure change risks impacting domain code.

These are two distinct issues: **scattering** is *one responsibility spread across many places*; **tangling** is *many responsibilities intertwined in one place*. They often occur together, though not always.

### 3.3. Design goal

The goal is to **separate reasons to change**: changing ticket pricing rules should mainly touch the business domain; changing how operations are monitored should mainly touch the monitoring policy. This is an expression of Separation of Concerns (SoC).

Separating code does not mean eliminating all interaction: business logic still needs identity information, authorization decisions, or transaction outcomes when they are essential facts. Relationships must be expressed through clear contracts.

## 4. How Does AOP Help Enforce Cross-Cutting Policies?

AOP adds a mechanism to **select application points and execute behavior** without forcing every business method to copy the same policy. To read this mechanism, distinguish:

- **Join point:** an event where intervention is possible (such as method execution), within the scope supported by the tool.
- **Pointcut:** a condition selecting *which join points* to apply to; selecting too broadly runs unnecessarily, too narrowly misses points.
- **Advice:** behavior applied *before, after, on error, or around* selected events.
- **Aspect:** the unit centralizing a policy along with how to select points and run that behavior.
- **Weaving/interception:** the technique combining behavior with execution paths, via transformed code or an intermediary boundary depending on the tool.

For example, a booking system may apply a shared timer to marked operations while business logic retains seat checking and ticket issuance. What "applied" means must be **verified on the actual call path**, not merely assumed from a pointcut's existence.

```text
Caller
  → [Point observed by AOP mechanism]
      → [Before policy, if applicable]
          → [Seat reservation / refund business logic]
      ← [Policy on result or exception]
  ← Result or error per contract
```

The model above does not mandate one order for all advice. **Before, after returning, after throwing, and cleanup regardless of outcome** have distinct meanings; around advice can also change whether the business logic executes at all. When auditing, authorization, and transaction boundaries all apply together, order must be specified: logging success *before* the result is truly persisted does not mean the business operation succeeded.

Nor should "everything shareable" be extracted into aspects: **the business domain still decides refund rules, seat state, resource ownership, and mandatory events**. Aspects can support observability or enforce a general check, but trust boundaries and exception call paths must be thoroughly tested.

## 5. Java 17 Example: Keeping Business Logic Separate, Wrapping Audit Policy

This example uses **JDK built-in dynamic proxies** to illustrate one way of implementing cross-cutting behavior at runtime. It is an interface-call wrapping technique, **not the full capability of AOP**.

Create `ConcernDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class ConcernDemo {
    public interface OrderPort {
        String place(String itemCode);
    }

    public static final class OrderService implements OrderPort {
        @Override
        public String place(String itemCode) {
            if (itemCode == null || itemCode.isBlank()) {
                throw new IllegalArgumentException("Invalid item code");
            }
            return "Placed " + itemCode;
        }
    }

    public static OrderPort withAudit(OrderPort target) {
        return (OrderPort) Proxy.newProxyInstance(
            OrderPort.class.getClassLoader(),
            new Class<?>[] { OrderPort.class },
            (proxy, method, args) -> {
                System.out.println("[AUDIT] start " + method.getName());
                try {
                    Object result = method.invoke(target, args);
                    System.out.println("[AUDIT] success " + method.getName());
                    return result;
                } catch (InvocationTargetException ex) {
                    System.out.println("[AUDIT] failed " + method.getName());
                    throw ex.getCause();
                } finally {
                    System.out.println("[AUDIT] end " + method.getName());
                }
            }
        );
    }

    public static void main(String[] args) {
        OrderPort orders = withAudit(new OrderService());

        System.out.println(orders.place("A17"));
        try {
            orders.place(" ");
        } catch (IllegalArgumentException ex) {
            System.out.println("Error: " + ex.getMessage());
        }
    }
}
```

Compile and run from the directory containing the file:

```bash
javac ConcernDemo.java
java ConcernDemo
```

Output:

```text
[AUDIT] start place
[AUDIT] success place
[AUDIT] end place
Placed A17
[AUDIT] start place
[AUDIT] failed place
[AUDIT] end place
Error: Invalid item code
```

**Reading the example by responsibility:**

1. `OrderService.place` holds the core rule: a valid item code places an order, otherwise it throws an error. This is a simplified example; a real system also needs inventory, state, consistency, and many other checks.
2. `withAudit` applies a recording policy to calls through `OrderPort`. Every call to `orders.place(...)` passes through the wrapper, even when the target method throws an error.
3. `InvocationTargetException` is a wrapper created by reflection; rethrowing `ex.getCause()` lets the caller receive the original `IllegalArgumentException`. The `finally` block still prints the end line.
4. Calling `new OrderService().place(...)` directly **does not** go through the proxy. Likewise, a call from a target method to another method on `this` itself does not loop back through the proxy. Usage mechanisms and interception boundaries must be clearly understood.

This uses `System.out` for demonstration, not a durable audit system. Real audit events typically require trustworthy identity, timestamps, retention policies, avoiding sensitive-data exposure, and storage suited to the needed reliability. **Deciding which business events must be audited still depends on business rules.**

### 5.1. What if you don't use an AOP mechanism?

You can still apply SoC via **Decorators**, higher-order functions, interceptors, middleware, or dedicated service structures. An `AuditedOrderPort` class implementing `OrderPort`, delegating to `OrderService`, and recording events before/after also separates responsibilities cleanly.

AOP is especially useful when you need to **declare one policy and apply it consistently across many selected points**. Yet not every code separation needs AOP: if there is only one clear spot, a direct call or readable Decorator may be more appropriate.

## 6. Classification Rules: Look at Role Rather Than Name

A requirement does not carry a fixed "core" or "cross-cutting" label for every system. Examine in turn:

1. **Purpose:** If this responsibility were removed, would the main task still fulfill the user's or business's requirement?
2. **Scope:** Does the same policy apply to multiple tasks belonging to different features?
3. **Reason to change:** Does the policy change relatively independently of individual feature rules?
4. **Required data:** Can timing and required data be determined at the application boundary without hiding business logic inside a shared policy?
5. **Observability:** Can readers easily find where the policy is applied, its execution order, and its effect?

**Examples of easily confused boundaries:**

| Requirement | Potentially cross-cutting part | Usually core part |
| --- | --- | --- |
| Only valid users may operate | Identity verification, general entry-point authorization policy | Rule "only the unused-ticket owner may refund" |
| Ensure data consistency | Creating/closing transaction boundaries | Deciding which steps must succeed together and invariants to uphold |
| Record changes | Collecting, propagating, storing events per shared policy | Defining the "TicketIssued" event and its business payload |
| Validate data | Repeated technical rules such as required fields or size limits | Rule "no refunds after showtime" |
| Error handling | Standardizing error formats and tracking technical errors | Deciding which errors allow recovery, refunds, or releasing holds |
| Retries | Timeout, backoff, and retry-count mechanics | Deciding whether an operation is safe to execute repeatedly |

For example: "every request must have a correlation ID" is a shared technical policy. "A money transfer must not lose total balance" is a business invariant; it should not be hidden in an aspect matched by method name.

### 6.1. Cross-cutting does not mean code duplication

Two functions both calling `calculatePrice()` is not enough to conclude pricing is cross-cutting. That may be **shared business domain logic**. Simple duplication can be handled with a shared function, class, or module without needing join-point behavior injection.

Conversely, a technical policy currently applied at only a few points can still be a cross-cutting concern if it crosses multiple functional boundaries and has its own reason to change.

### 6.2. Boundaries matter more than file location

Putting logging in an `AuditAspect` file does not guarantee SoC if that file contains ticket-pricing rules, refund conditions, or hidden business decisions. Conversely, a business class explicitly calling an audit component via an interface can be a clean design even without using aspects.

Evaluate **who owns the rule**, who merely executes the mechanism, and what contract connects the two; class names or annotations do not prove design quality.

## 7. Advanced Considerations When Organizing Cross-Cutting Concerns

### 7.1. Intervention points and behavioral visibility

Cross-cutting behavior runs outside the target method body, so someone reading only one function may not see it. If selected points are too broad, the policy may affect unintended operations; if too narrow, a call path is missed.

Clear naming conventions, traceable configuration, documentation of application points, and testing at **the real boundary** are needed. Do not treat attaching a marker or declaring a pointcut rule as proof that the behavior ran.

### 7.2. Ordering and error outcomes

Suppose authorization, transaction, auditing, and timing surround the same operation. Checking permissions before or after the task determines whether the task can be blocked in time. Recording audit logs before or after transaction commit changes the meaning of "success."

If an around behavior skips the next call, calls it multiple times, or modifies the result, it can alter business behavior. Allowed behavior must be clearly defined, especially on error. **Preserving original exceptions and return semantics** is a good default for purely observational aspects.

### 7.3. Atomicity, side effects, and retries

Timeouts or retries are commonly shared policies, yet retrying a call that already caused side effects can create two orders or double-charge a customer. Before placing a retry policy around an operation, you must know whether the operation has **idempotency**, whether there is a deduplication key or unique request ID, and how transaction scope is defined.

The shared mechanism executes retries; **the business logic determines eligibility for retry**. The two responsibilities cooperate, not replace each other.

### 7.4. Execution context and asynchrony

Request tracking may require correlation IDs, identities, or trace metadata. When work moves to another thread, queue, or asynchronous task, context may not propagate automatically. An aspect reading thread-bound data without a context propagation mechanism will record missing or wrong information.

Monitoring policies must define when context is created, propagated, restored, and cleared; avoid mixing context across concurrent requests. This is an execution-boundary problem, not just aspect syntax.

### 7.5. Access control and reliability

Permission checks only in a wrapper can be insufficient if another call path bypasses the intervention point. Critical rules also need protection at a reliable boundary and testing across different access paths. Resource ownership or business state invariants must have a guaranteed enforcement point.

Logging/auditing also needs to restrict passwords, access tokens, personal data, or full sensitive arguments. Broadly reusing a policy increases blast radius if it collects inappropriate data.

### 7.6. Operational overhead and testing

Each intervention layer can add calls, allocations, measurements, context propagation, or external interactions. More importantly, it adds **hidden behavior relative to business code**. When testing, besides testing core functions, you must test application points, ordering, success/failure branches, and proxy- or weaving-bypass scenarios.

An overly complex indirect aspect can cause greater difficulty than the duplicated code it solved. Therefore, weigh this cost against the number of application points and actual quality requirements.

## 8. When Should and Shouldn't You Separate with AOP?

**AOP is a suitable candidate** when a relatively uniform policy must apply across many points, has clear selection criteria, runs around supported boundaries, and can be tested independently. Example: recording duration for a group of calls or attaching correlation IDs to designated entry points.

**Prefer explicit representation** when behavior is a business rule readers need to see in the main flow, when application points vary too much, when side-effect order must be controlled step by step, or when a function calling a shared component is already clear enough.

Common design mistakes:

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Treating all shared logic as an "aspect" | Obscures business rules | Distinguish functional reuse from cross-cutting policy |
| Selecting overly broad application points | Behavior runs where unintended | Narrow rules and test each call path |
| Hiding business decisions inside advice | Hard to diagnose and protect invariants | Keep decisions in the business domain; use aspects for shared mechanics |
| Swallowing errors or altering return values when only monitoring | Results differ from caller expectations | Preserve return values and forward original errors |
| Forgetting internal calls / bypassing wrappers | Policy fails to run on some paths | Verify actual proxy or weaving behavior |
| Ignoring aspect ordering | Logs, transactions, and permissions have wrong semantics | Specify order and test both error and success |
| Applying generic retries to write operations | Side effects get duplicated | Classify operations, establish idempotency and safe boundaries |

## 9. Context-Based Classification Exercise

In a ticket-booking system, identify the **core part**, the **potentially cross-cutting part**, and the reason:

1. Calculating ticket price by seat type and promotions.
2. Recording processing duration for every request through the API gateway.
3. Allowing ticket refunds only when at least 60 minutes remain before showtime.
4. Attaching a trace ID across booking and refund operations.
5. Retrying calls to the payment provider after a network error.
6. Every ticket status change must emit a `TicketStatusChanged` event.

**Suggested answers:**

1. **Core.** The pricing formula is a product rule; it can be reused in its own module but is not inherently an aspect.
2. **Potentially cross-cutting.** The same timing policy spans multiple entry points.
3. **Core.** The refund rule governs user entitlements and business state; it should not be hidden solely in a technical hook.
4. **Potentially cross-cutting.** Collecting and propagating trace IDs is an observability policy across features, provided context is propagated properly.
5. **Mixed.** Retry mechanics can be shared, but whether a payment operation may be retried depends on idempotency, transaction state, and the provider contract.
6. **Mixed.** "When and with what data an event must exist" is a business requirement; the mechanism emitting or transporting the event can be shared infrastructure. It must be designed so events are not lost when state changes.

**Self-check:** For each example, also answer: "Who owns the rule?", "At which boundary must it run?", "What if another call path is taken?", and "Is its failure allowed to fail the business operation?" These questions usually matter more than naming a class an "aspect."

## 10. Key Takeaways

- **Core** states what the system must do to satisfy business logic; **cross-cutting** describes a policy that must be applied across multiple parts of the system.
- **Scattering** spreads one responsibility across many places; **tangling** mixes multiple responsibilities in the same place.
- AOP helps express **application points + shared behavior** to separate certain cross-cutting concerns; actual capabilities depend on the aspect-combination mechanism.
- **Classification depends on context and rule ownership.** Being shared does not automatically make something cross-cutting; being cross-cutting does not mean less important.
- Before choosing AOP, evaluate intervention points, ordering, errors, asynchrony, security, idempotency, and testability. Good separation of concerns must still keep the business flow clear and correct.
