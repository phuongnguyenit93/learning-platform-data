# Code Scattering and Code Tangling in AOP Thinking

> **Learning objective:** Identify two design issues that often make a system hard to maintain; explain why *cross-cutting concerns* cause them; see how Aspect-Oriented Programming (AOP) thinking separates shared behavior from business logic; and evaluate the benefits, limitations, and risks of applying it.

## 1. From One Business Feature to Multiple Concerns

A business method usually has a primary responsibility, such as confirming an order, calculating fees, or updating inventory. In real applications, before and after that operation there are other tasks:

- **Tracing/observability:** record start time, completion, errors, and the call's correlation ID.
- **Timing:** collect execution duration across multiple groups of operations.
- **Access control:** enforce authorization policies at defined boundaries.
- **Transactions, auditing, or error policies:** enforce a consistent rule across many appropriate locations.

These tasks are **concerns** distinct from the business rules. When the same concern must appear at many points in the system, it has a **cross-cutting** nature.

For example, the requirement "record every observed order-processing operation" does not belong solely to payment calculation or warehouse dispatch. If handled directly inside each method, tracing logic can spread across many classes, while each method ends up containing both business code and tracing code.

Those are two perspectives on one code-organization problem:

- **Scattering:** looking **along the dimension of a single concern**, the code implementing it lies scattered across many locations.
- **Tangling:** looking **along the dimension of a single code unit**, multiple different concerns are mixed into that same unit.

The two phenomena often appear together, yet they are **not synonymous** and do not have to coexist.

## 2. Scattering: One Concern Dispersed Across Many Places

**Scattering** occurs when code serving a shared responsibility is distributed across many classes, methods, or modules. To change that shared policy, a maintainer must locate and update many points.

Imagine 20 business methods each writing on their own:

```text
trace("begin", operation);
... business logic ...
trace("end", operation);
```

Tracing logic resides in 20 places. If a new regulation requires adding a correlation ID or logging errors in the same format, developers must edit many spots. Some places get updated, some are forgotten, and some use a different format: the observability policy becomes inconsistent.

**Signs of scattering:**

- The same technical rule or processing snippet is repeated across many methods.
- A policy change requires editing numerous files that are unrelated in business terms.
- When adding a business feature, developers must remember to copy a shared "ceremony."
- Assessing policy coverage requires manually searching many locations.

**Note:** two pieces of code that look similar are not necessarily scattering that should be handled with AOP. If they represent **two different business rules**, merging them just because their syntax looks alike can create improper coupling. You must verify whether they truly share the same responsibility and the same reason to change.

## 3. Tangling: Multiple Concerns Intertwined in One Code Unit

**Tangling** occurs when code for different responsibilities sits interleaved inside one method, class, or execution flow. An order-placement function might simultaneously perform:

```text
permission check → write trace → validate input → calculate price
                 → measure time → write audit → return result
```

Here business logic, observability, authorization, and measurement are tangled into a single flow. As a result:

- Core business flow is hard to read because auxiliary operations cut in between.
- Changing an auxiliary policy easily touches business code.
- Testing one behavior requires setting up many unrelated dependencies.
- Handling on exception branches, early returns, or asynchronous flows is easily missed.
- Responsibility boundaries blur: the business class knows too many observability or infrastructure details.

**Tangling is not simply a "long function."** A short method can still contain unrelated responsibilities; conversely, a long business algorithm that is cohesive in responsibility is not necessarily tangled.

## 4. One Java Example: Seeing the Problem from Both Dimensions

Below is a **complete Java 17+ program** simulating two simple business operations. Each method both returns a business result and directly writes trace logs.

Save `BeforeSeparation.java`:

```java
public class BeforeSeparation {
    static class BillingService {
        String pay() {
            System.out.println("[trace] begin pay");
            String result = "PAID";
            System.out.println("[trace] end pay");
            return result;
        }
    }

    static class ShippingService {
        String ship() {
            System.out.println("[trace] begin ship");
            String result = "SHIPPED";
            System.out.println("[trace] end ship");
            return result;
        }
    }

    public static void main(String[] args) {
        BillingService billing = new BillingService();
        ShippingService shipping = new ShippingService();

        System.out.println(billing.pay());
        System.out.println(shipping.ship());
    }
}
```

Run:

```bash
javac BeforeSeparation.java
java BeforeSeparation
```

Expected output:

```text
[trace] begin pay
[trace] end pay
PAID
[trace] begin ship
[trace] end ship
SHIPPED
```

Analysis by **scattering**: the responsibility "write begin/end" is duplicated in `BillingService` and `ShippingService`. When a third business operation is added, the author may have to copy it again.

Analysis by **tangling**: inside each method, trace statements cut into the processing flow and return statement. If business logic has multiple return branches or throws exceptions, manually written trace statements also easily become unbalanced. For instance, the code above **does not guarantee recording completion if a statement in the middle throws an exception**.

Thus, the same example demonstrates **one responsibility dispersed across many places** and **many responsibilities intertwined in each place**.

## 5. First Separation Step: Moving Shared Policy to a Boundary

A simple improvement is centralizing tracing behavior into a *wrapper* function and keeping the business logic focused only on its outcome. This demonstrates **separation-of-concerns thinking in plain Java**, not an AOP mechanism automatically applying to execution points.

Save `AfterSeparation.java`:

```java
import java.util.function.Supplier;

public class AfterSeparation {
    static class BillingService {
        String pay() {
            return "PAID";
        }
    }

    static class ShippingService {
        String ship() {
            return "SHIPPED";
        }
    }

    static <T> T trace(String operation, Supplier<T> action) {
        System.out.println("[trace] begin " + operation);
        try {
            return action.get();
        } finally {
            System.out.println("[trace] end " + operation);
        }
    }

    public static void main(String[] args) {
        BillingService billing = new BillingService();
        ShippingService shipping = new ShippingService();

        System.out.println(trace("pay", billing::pay));
        System.out.println(trace("ship", shipping::ship));
    }
}
```

Run:

```bash
javac AfterSeparation.java
java AfterSeparation
```

Expected output:

```text
[trace] begin pay
[trace] end pay
PAID
[trace] begin ship
[trace] end ship
SHIPPED
```

Comparison:

| Criterion | Before separation | After separation via wrapper |
|---|---|---|
| Location of trace handling | Inside each business method | Inside the `trace` function |
| Policy centralization | Repeated across many places | Defined in one place |
| Business readability | Trace cuts into business code | Business methods focus on results |
| Policy application points | Inside methods, easy to miss | At each wrapper call, **still must remember to use it** |
| Exception branch | End log may be missed | `finally` runs whether `action.get()` ends normally or via exception |

**Two limitations to understand clearly:**

1. Although the business method body is cleaner, call sites must still explicitly write `trace(...)`. If a caller forgets the wrapper, the policy is not applied. Scattering at **application sites** is therefore not necessarily fully resolved.
2. The `[trace] end` line in `finally` only means **execution left the scope**, not that the call succeeded. If success and failure must be distinguished, the trace policy must separate normal results from exceptions. `Supplier<T>` is also only directly suited for tasks that do not declare checked exceptions; the example is not a mechanism covering every kind of call.

Important learning point: **separating where a policy is defined** and **centralizing how places to apply the policy are selected** are two different tasks. AOP thinking makes selecting application points an explicit design component.

## 6. How Does AOP Address Scattering and Tangling?

**Aspect-Oriented Programming (AOP)** modularizes concerns that cut across many parts of a program. Instead of manually inserting the same technical snippet into each business unit, we describe **which points need it applied** and **what behavior to execute** at those points.

Foundational terms:

| Term | Meaning in AOP thinking | Connection to the example |
|---|---|---|
| **Concern** | An identifiable responsibility or processing purpose | Writing traces, calculating fees |
| **Cross-cutting concern** | A concern that must appear at multiple boundaries or processing points | Tracing across multiple operations |
| **Join point** | A point during execution/program structure where an AOP model can act | Execution of method `pay()` |
| **Pointcut** | A rule selecting a set of join points | Select executions of `pay()` and `ship()` |
| **Advice** | Behavior executed at selected join points | Log begin/end around calls |
| **Aspect** | Module combining related policy/pointcut/advice | Call-observability aspect |
| **Weaving** | Process of combining aspect behavior with target code/program | Connect tracing to selected points |

**Conceptual model:**

```text
   Business code               Aspect module
  ┌────────────────┐          ┌─────────────────────────┐
  │ pay()          │          │ Pointcut: select pay/ship│
  │ ship()         │          │ Advice: trace begin/end  │
  └────────────────┘          └─────────────────────────┘
            \                         /
             \______ weaving ________/
                       |
                       v
           Execution calls have tracing
           without inserting trace calls
           into each method body
```

The pseudocode below expresses only **the idea**, not the syntax of a specific AOP language:

```text
aspect Tracing:
    pointcut observed = execution(pay) OR execution(ship)

    around observed:
        log("begin", currentOperation)
        try:
            return proceed()  // continue original processing
        finally:
            log("end", currentOperation)
```

When execution-point selection rules and trace behavior are modularized centrally:

- **Reduces scattering:** the trace definition and selection rule for applicable operations live in one policy module, not copied into each method.
- **Reduces tangling:** the bodies of `pay()` and `ship()` do not have to contain observability statements unrelated to business logic.
- **Improves coordinated change:** change the trace format or policy right where it is owned.

However, **aspects do not eliminate coordination costs**. Runtime behavior still depends on pointcut configuration, the kinds of join points supported by the AOP mechanism, weaving timing, and advice order. Business code can become cleaner while actual execution paths become harder to see by opening just one source file.

### 6.1. How do before, after, and around differ?

- **Before:** behavior running prior to the selected join point; useful for recording inputs or checking preconditions before proceeding.
- **After:** behavior running when exiting a join point; some models distinguish normal completion, exception exit, and final completion regardless of outcome.
- **Around:** wraps the call and usually controls continuing original execution via a mechanism like `proceed()`; flexible, yet has the greatest impact on control flow.

Do not assume from the name "after" that it always means the same thing in every tool. When you need to log "success," "failure," and "scope exit" accurately, define each state separately and verify on the actual implementation tool.

### 6.2. When does weaving occur?

Depending on the tool and execution model, combining aspects can occur at compile time, when post-processing compiled code, when loading classes, or at runtime using an intermediary mechanism. These approaches differ in **join-point scope, technical limits, and cost**. Therefore, AOP is a **way of organizing concerns**, not identical to a single call-interception technique.

## 7. Distinguishing Scattering and Tangling in Real Cases

| Observation | Highlights scattering | Highlights tangling |
|---|---|---|
| "Every class has an identical audit-logging snippet." | Yes: one policy resides in many places | Possibly, if the audit snippet cuts into business logic |
| "One long method mixes permission checks, pricing, notifications, and metrics." | Cannot conclude from one method alone | Strong sign: multiple responsibilities packed into one place |
| "Changing log format requires editing 12 classes." | Very clear | Possible accompanying symptom |
| "Understanding pricing requires tracing through many technical control branches." | Not enough evidence | Very clear |
| "Some operations have auditing, while others forgot auditing." | Sign of scattered application | Not necessarily |

You can view system structure as a matrix:

```text
                       Code unit
Concern            Billing    Shipping    Inventory
----------------------------------------------------
Business logic        X           X            X
Tracing               X           X            X
Auditing              X                        X
Timing                X           X
```

Read **by row**: the Tracing concern appears across multiple code units → risk of **scattering**. Read **by column**: Billing contains business logic, Tracing, auditing, and timing → risk of **tangling**.

The matrix is just a lens for inspecting structure, not a mechanical rule that "having two X marks means bad code." Certain technical or business boundaries **require explicit coordination**, and over-consolidating them can obscure meaning.

## 8. Why Do Both Phenomena Increase the Cost of Change?

### 8.1. Increasing the number of edit points

When a shared policy is scattered across many places, the scope of change exceeds the scope of the reason for change. Editing a tracing requirement while having to scan all business groups increases the risk of omissions and drift across copies.

### 8.2. Making business flows harder to verify

If business conditions are surrounded by many technical statements, readers struggle to identify which lines alter business state. Tests may also be forced to initialize extra loggers, metric recorders, access controls, and infrastructure state.

### 8.3. Making error paths inconsistent

A method may return early or throw an exception. Tracing code placed sequentially at the end of a function runs only if execution reaches that line. Repeating this structure across many methods scatters bugs of the same kind as well.

### 8.4. Making cross-cutting policies hard to audit

An audit or observability rule is trustworthy only when it is clear **which points are covered, which are excluded, and what happens when the policy fails**. The more places it is copied manually, the harder coverage is to prove.

## 9. When Is AOP an Appropriate Choice?

AOP is worth considering when a behavior has a **shared policy, stably describable application boundaries, and low dependence on internal business details**. For example, consistent tracing across public operations of a group of services is an easy-to-understand candidate.

Conversely, logic such as "VIP customers get a 7% discount when buying item category A" is a **business rule**, which should usually be modeled as an explicitly named business behavior or policy. Hiding core rules inside a generic advice can make calculation results surprising.

| Approach | Strengths | Points to watch |
|---|---|---|
| **Shared function** | Centralized definition, simple, easy to trace | Each site still must call it |
| **Decorator/wrapper** | Clear boundary, easy to compose and test explicitly | Must ensure all required call paths go through the wrapper |
| **Interceptor/middleware** | Fits a specific pipeline or protocol | Covers only points managed by that pipeline |
| **AOP with pointcut/advice** | Centralizes both behavior and point-selection rules | Can create implicit dependencies, be harder to trace, and depend on weaving limits |

These options are not mutually exclusive. AOP thinking helps **identify cross-cutting responsibilities**; implementation choices should be based on where behavior arises, observability, testing needs, and real complexity.

## 10. Advanced Perspective: Risks When "Cleaning Up" Business Code

### 10.1. Pointcuts that are too broad or too narrow

For example, a pointcut selecting all methods whose names start with `save` may accidentally apply to operations outside the intended observability policy (**too broad**) and miss operations with the same meaning under a different name (**too narrow**).

Prefer boundaries with stable semantics and document the covered set of operations. After renaming, splitting classes, or adding new methods, re-evaluate pointcuts.

### 10.2. Implicit behavior and aspect ordering

When multiple aspects apply at the same join point, their order can affect outcomes. For instance, where should access control run relative to timing or auditing? If timing sits outside another wrapper, measurements include that layer's cost; if inside, they do not.

Define meaningful order explicitly and write tests at **observable boundaries**, rather than assuming everything is commutative.

### 10.3. Internal calls and interceptable scope

Not every weaving model sees the same kinds of join points. With intermediary techniques at object boundaries, a call **made internally within the same object** may not pass through the intermediary; code-level weaving mechanisms can have a different scope. Therefore, "having configured a pointcut" **does not prove** that every path is covered.

During design, specify target objects, how calls enter, supported join-point kinds, and bypassed cases.

### 10.4. Semantic changes from around advice

Around advice can skip, modify arguments, alter exceptions, transform return values, or call original processing multiple times, depending on the mechanism. This is both a strength and a hazard. An advice that automatically retries a payment operation with side effects, for example, requires deduplication rules and a clear error contract.

An important condition for a purely observational aspect is **not unintentionally altering business outcomes**: return values, exceptions, and original execution counts must be preserved per the chosen contract.

### 10.5. Asynchronous tasks and context scope

A returning call may only return an object representing an unfinished task. Advice running around **the task-creation call** does not automatically measure until the task finishes. Likewise, thread-bound correlation data may not automatically carry over to another thread.

Decide whether you are measuring **call time**, **work completion time**, or **full request duration**. These scopes differ; placing advice at the wrong point produces numbers that are technically accurate yet semantically wrong.

### 10.6. Overhead, data security, and diagnosability

An observability policy can add I/O, allocations, logging, or sensitive data collection. Extracting it into an aspect does not eliminate those costs. Log only necessary data, restrict secrets, provide toggles or appropriate detail levels, and measure before drawing performance conclusions.

Beyond business tests, have a way to determine **which aspect applied to which join point** when investigating execution paths that do not match visible source code.

## 11. Process for Improving Design Without Hiding Business Logic

1. **List concerns:** distinguish business rules (pricing, warehouse dispatch) from cross-cutting rules (tracing, auditing, timing).
2. **Map occurrences:** find repeated policy points (**scattering**) and methods holding multiple responsibilities (**tangling**). Identify where each operation starts and ends.
3. **Define a policy with a clear contract:** e.g., tracing must record operation name, start time, completion status, and must not alter business return values or exceptions.
4. **Extract the behavior definition:** move the policy out of business bodies, starting with functions or wrappers when appropriate; consider pointcut/advice when the rule truly cuts across boundaries.
5. **Define coverage scope:** specify covered operations, exclusions, internal calls, synchronous/asynchronous cases, and error paths.
6. **Before–after testing:** preserve business outcomes, test both errors and side effects, and verify the policy executes exactly once at intended points.
7. **Evaluate clarity after separation:** can readers tell why an aspect runs? If it is too hard to observe, clarify boundaries or naming.

**Do not move every shared line into aspects.** The goal is reducing the number of reasons to change in one code unit and reducing edit locations for a policy, while preserving the ability to explain execution flow.

## 12. Self-Check Exercise

Consider three scenarios:

**A.** Ten methods manually insert a "start → process → end" block; one method forgets to log on an early return.

**B.** There is only one invoice-issuance method, yet inside it tax calculation, diagnostic output, access-policy checking, and observability metrics are mixed together.

**C.** An order-promotion rule is duplicated across two screens, yet the two screens have different sales conditions.

**Suggested answers:**

- **A:** clear sign of **scattering** because one observability policy is repeated across many points; likely accompanied by **tangling** in each method. Behavior on early-return and exception branches must be clearly defined.
- **B:** clear sign of **tangling** because multiple responsibilities sit in the same flow; from a single method alone, **scattering cannot yet be concluded**.
- **C:** before consolidating, clarify whether the two copies share one policy or differ in business rules. Do not automatically choose AOP just because code looks duplicated.

You can check a design with four questions: **(1)** Is one shared policy being copied across many places? **(2)** Does one method carry multiple independent reasons to change? **(3)** After separation, what determines application points? **(4)** Do return values, exceptions, and business execution counts still honor the contract?

## 13. Key Takeaways

**Scattering** is *one concern spread across many code units*; **tangling** is *multiple concerns intertwined in one code unit*. They are two independent dimensions for evaluating program structure. AOP offers a way to modularize cross-cutting concerns using **aspects**, describing **join points/pointcuts**, and attaching **advice** via **weaving**. A good design reduces policy duplication, makes business logic easier to understand, and always verifies application boundaries, error paths, ordering, and actual runtime execution behavior.
