# A Code Smell Is an Investigation Signal, Not a Bug Verdict

In the **Code Smells** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we begin with an important principle: **recognizing a suspicious sign in source code does not mean you have proven the code is wrong or must refactor it immediately**.

The **CODE_QUALITY_FUNDAMENTALS** module aims to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. Characteristics such as a very long method, many conditional branches, duplicated logic, unclear names, or a class with multiple responsibilities can make maintenance harder. They are commonly called *code smells*.

However, there is no rule such as "a method over 50 lines is a bug", "all duplicated code must be merged", or "using `switch` is bad design" that holds in every system. A structure may be suitable today, yet become hard to maintain when requirements, data scale, or the team changes. What needs to be learned is **using code smells to guide investigation into causes and risks**, rather than turning them into verdicts based solely on appearance.

> **A code smell is a sign suggesting that a design decision may incur costs in understanding, modifying, or testing. To conclude and act, you need to examine context, behavior, risk level, and evidence.**

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **code smell**, **functional bug**, **security vulnerability**, **convention violation**, and **technical debt**.
2. Recognize common code smell groups: long method, class carrying too many responsibilities, duplicated code, long parameter list, primitive obsession, feature envy, shared state, and unnecessary abstraction.
3. Explain why the same symptom may be acceptable in one context but need fixing in another.
4. Use investigative questions to find the **actual cost and design cause** behind a symptom.
5. Propose small, responsibility-aligned, evidence-backed refactorings, rather than automatically creating many classes/helpers.
6. Preserve Java behavior when refactoring, especially with boundary conditions, exceptions, arithmetic, state, and side effects.
7. Prioritize issues by change frequency, business risk, maintenance cost, and safety of modification.
8. Write code review comments distinguishing **observation**, **hypothesis**, **evidence**, and **proposal**.

## 2. A Code Smell Is Not a Proven Bug

### 2.1. Four Concepts to Distinguish

| Concept | What Is Known | Example | Appropriate Response |
| --- | --- | --- | --- |
| **Code smell** | There is a structural sign that *may* make code hard to maintain. | A 120-line method performing multiple tasks. | Investigate responsibilities, change frequency, dependencies, and actual impact. |
| **Functional bug** | Observed behavior does not match requirements. | An order right at the 500,000 threshold is still charged a fee. | Reproduce, confirm specification, fix the bug, and add a regression test. |
| **Security vulnerability** | There is a condition causing a violation of security requirements or assumptions. | Trusting client-asserted permissions; SQL built by concatenating untrusted input. | Analyze exploitability/impact, prioritize security remediation, and verify. |
| **Convention violation** | Code does not follow project agreements/tooling. | Wrong class naming convention or inconsistent formatting. | Clarify conventions and fix consistently when needed. |
| **Technical debt** | A decision creates an obligation or cost for future changes. | The same business rule lives in three services, forcing every change to edit all three. | Assess cost and prioritize paying down debt according to development goals. |

These concepts can be related, yet **they are not identical**. Duplicated code may be a code smell without causing a bug right now. When one copy is changed while the other is forgotten, a new **bug** appears. A security vulnerability must be evaluated by actual impact and cannot be lumped into "clean up only when there is spare time".

### 2.2. The Same Code Snippet Can Warrant Multiple Assessments

Example:

~~~java
static int shippingFee(long subtotalCents) {
    if (subtotalCents > 500_000) {
        return 0;
    }
    return 30_000;
}
~~~

If the specification is "free shipping when subtotal is **500,000 or more**", the condition `>` instead of `>=` is a **provable functional bug** via a test at the exact threshold. It is not merely a code smell.

If there is no specification yet for the threshold point, seeing `>` does not allow concluding on your own that it is wrong. The first question must be **what does the business contract specify?**

### 2.3. "Not Wrong Today" Does Not Mean "No Risk"

A class holding payment logic, email sending, and report generation may still return correct results. However, when those three rules change independently, every edit risks affecting other behavior. That is a **maintenance risk** worth investigating even before a bug happens.

Conversely, a linear 70-line calculation function with clear data, rare changes, and good tests does not necessarily need splitting just for exceeding a line-count threshold.

## 3. Code Smells Tell You What to Ask, Not Pre-Made Answers

When spotting a code smell, separate three layers of information:

**Observation:** what can be directly verified, for example "the method has six levels of `if`", "three classes contain the same 500,000 rule".

**Hypothesis:** why that symptom might cause harm, for example "changing the fee will require editing multiple places", "readers struggle to tell error branches apart".

**Evidence:** what supports or refutes the hypothesis, for example a history of three PRs editing multiple files together, a bug from missing a copy, hard-to-write tests, or reviewers having to trace too much state.

~~~text
Detect code smell
      |
      v
Describe concrete symptom
      |
      v
Form hypothesis about cost/risk
      |
      v
Check context and evidence
      |
      +--> Worthwhile issue to solve --> Choose smallest suitable change
      |
      +--> Insufficient basis ---------> Monitor, ask questions, or leave as is
      |
      v
Protect behavior and evaluate outcome
~~~

This approach avoids two extremes: **ignoring every warning because "the code still runs"** and **refactoring everything flagged by a tool without understanding functionality**.

## 4. Code Smell Group: Length and Structure

### 4.1. Long Method

A long method can force readers to hold many conditions and local variables in their head, especially when multiple responsibilities are interleaved.

Signs to look deeper:

- The method validates data, calculates prices, accesses the database, and sends emails all together.
- Variables live from start to finish but are only used in a few distant spots.
- Changing one rule requires reading many unrelated branches.
- It is hard to write a test for one case because you cannot control the remaining side effects.

**Yet do not conclude from line count alone.** An algorithm with tightly cohesive steps, clear naming, and controlled state scope can be harder to read after being sliced into many intermediate helpers.

### 4.2. Oversized or Overburdened Class (*Large Class / God Class*)

A class with many fields, many methods, and many reasons to change is a signal worth examining. For example, `OrderManager` calculates promotions, manages inventory, processes payments, sends emails, and exports reports.

Key questions:

- Do these parts **change for the same reason**?
- Are there data fields serving only one subset of methods?
- Do functional groups have separate tests and dependencies?
- Can responsibilities be named clearly enough to extract without creating a more complex coupling layer?

A many-line class containing only methods that serve a single algorithm or structured configuration data is not automatically a "God Class".

### 4.3. Deep Nesting

~~~java
if (customer != null) {
    if (customer.active()) {
        if (order.paid()) {
            if (!order.cancelled()) {
                releaseOrder(order);
            }
        }
    }
}
~~~

Readers must remember many conditions to know when `releaseOrder` happens. Guard clauses or naming the business condition can be considered. However, if changing check order affects exceptions or side effects, **flattening code must not mean changing behavior unintentionally**.

### 4.4. Long Parameter List

~~~java
void createInvoice(
        String customerId,
        String address,
        String currency,
        long subtotal,
        long tax,
        long discount,
        String paymentMethod,
        String campaignCode) {
    // ...
}
~~~

A long list can signal data that always travels together or too many responsibilities. Yet creating an `EverythingContext` object holding every unrelated variable just to shorten the signature **does not automatically improve the design**.

Ask whether the data belongs to a real **business concept** such as `InvoiceAmount` or `BillingAddress`, and whether the contract becomes easier to understand after grouping.

## 5. Code Smell Group: Duplication and Component Relationships

### 5.1. Duplicated Code

Two snippets containing the same condition can create out-of-sync update risks. However, **syntactic similarity does not necessarily mean responsibility similarity**.

- If two snippets implement **the same rule** owned by the same place, having two copies is a strong signal to review.
- If they belong to **two business areas with independent reasons to change**, merging them into a shared helper can wrongly force them to change together.
- If it is just a few obvious lines, the cost of adding abstraction and coupling may outweigh the benefit of deduplication.

Before applying *Don't Repeat Yourself* (DRY), determine whether what is duplicated is **real knowledge/rules**, not merely statement shape.

### 5.2. *Shotgun Surgery*: One Small Change Touches Many Places

Suppose the shipping threshold changes from 500,000 to 550,000 and the developer must edit a controller, service, exporter, email notification, and scheduled job.

This can be a stronger code smell than "seeing three `500,000` literals", because **change history shows real cost and real risk of missing a spot**.

Identify where the policy's source of truth belongs. You may need a shared service/policy, or configuration data accessed by components via a clear contract. Do not rush to move everything into a shared library if services genuinely need independent policy versions.

### 5.3. *Divergent Change*: One Class Changes for Many Unrelated Reasons

Opposite to shotgun surgery, here one class is edited frequently by **different** requests: changing report layout, changing shipping fee, adding a payment method.

The class may be mixing multiple responsibilities. Examine PR history and parts of code that tend to change independently; method count alone is not enough to indicate extraction boundaries.

### 5.4. *Feature Envy*: Logic Cares Too Much About Another Object's Data

~~~java
boolean canShip(Order order) {
    return order.paid()
            && !order.cancelled()
            && order.address().validated();
}
~~~

If this rule is an **intrinsic invariant of an order**, placing it near the `Order` model or an order policy may fit. If it is a coordination rule between the order and the shipping system, keeping it in a coordination service may be right.

Merely seeing `order.xxx()` multiple times is not enough to conclude the method must move into `Order`. Look at **who owns the meaning of the decision**.

## 6. Code Smell Group: Data and State

### 6.1. *Primitive Obsession*: Using Primitives When a Concept Is Needed

~~~java
void transfer(String from, String to, long amount) {
    // Is amount in VND, cents, or the smallest unit?
}
~~~

Three primitive parameters are not wrong by themselves. But if `amount` needs units, a valid domain, rounding rules, and invariants across layers, a meaningful data type can reduce confusion:

~~~java
record MoneyCents(long value) {
    MoneyCents {
        if (value < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
    }
}
~~~

The `MoneyCents` type states the unit and one precondition. It is **not yet a complete currency model**: it contains no currency type, conversion policy, tax, or multi-currency precision. If the business actually needs those properties, the contract must be designed accordingly.

For a very small local calculation, creating a new type may not be worthwhile. The smell becomes worth addressing when unit mistakes or repeated checks occur frequently.

### 6.2. Data Clumps

For example, the three values `street`, `district`, `postalCode` are always passed together across many methods. They may represent a `ShippingAddress` with clear invariants.

However, grouping parameters just because "they appear on the same line" can create a meaningless utility object, making changes harder.

### 6.3. Hard-to-Control Shared State

~~~java
final class CheckoutService {
    private String lastCoupon;

    boolean eligible(String couponCode) {
        lastCoupon = couponCode;
        return "SAVE10".equals(lastCoupon);
    }
}
~~~

If `CheckoutService` is used by multiple requests, the `lastCoupon` field is unnecessary and can be overwritten when calls run concurrently. The sign to investigate is **a check that only needs a parameter yet stores request information in a long-lived object**.

A version without hidden state is easier to reason about:

~~~java
static boolean eligible(String couponCode) {
    return "SAVE10".equals(couponCode);
}
~~~

In this example, the change only reorganizes input data; for the same `couponCode`, both checks yield the same Boolean result in sequential execution. However, if the system relies on `lastCoupon` for another feature, removing the field requires verifying the entire contract and all call sites before editing.

### 6.4. Mutable Variables Passing Through Multiple Stages

A `ProcessingContext` object with dozens of fields updated across many helpers can turn call order into a hidden contract.

Ask whether each stage can take explicit data and return a named result. Yet there are workflows like builders or transaction sessions that need state across steps — in those cases clarify **scope and ownership**, rather than banning mutable state absolutely.

## 7. Code Smell Group: Naming, Conditionals, and Abstraction

### 7.1. Ambiguous Names and *Magic Numbers*

~~~java
int x = 500_000;

if (total >= x) {
    fee = 0;
}
~~~

Readers do not know what threshold this is, what unit it uses, or who manages it. A name like `freeShippingFromCents` and an appropriate policy boundary usually help understanding.

However, not every literal needs a constant. The `0` in `count == 0` already has obvious meaning; extracting it into `ZERO_COUNT` can lengthen code without adding knowledge.

### 7.2. Boolean Flag Controlling Two Behaviors (*Flag Argument*)

~~~java
void exportReport(Report report, boolean sendEmail) {
    // ...
}
~~~

If `sendEmail` leads to two different workflows with many conditions, the method may be carrying two responsibilities. But if the flag merely controls a small option and the contract is already clear, creating two strategy classes may be over-engineering.

Look at how independent the behaviors are, whether call sites are easy to read, and whether extension actually occurs.

### 7.3. Long and Negated Conditional Branches

~~~java
if (!(!order.paid() || order.cancelled())) {
    dispatch(order);
}
~~~

The expression can be equivalent to:

~~~java
if (order.paid() && !order.cancelled()) {
    dispatch(order);
}
~~~

The latter expresses intent more clearly. Yet when transforming conditions with calls that have **side effects**, exceptions, or order dependencies, operators and clause order must not be flipped mechanically. In Java, `&&`/`||` evaluate left-to-right and short-circuit.

### 7.4. *Speculative Generality*

A simple feature may pass through `Factory`, `Strategy`, `Provider`, `Resolver`, `Registry`, and `Adapter` even though there is currently only one behavior with no expected change. This can be a code smell because **readers must trace too many layers to understand a small decision**.

On the other hand, those layers might be required for a framework contract, dependency substitutability, security, or versioning. Investigate the real responsibility of each layer before deleting it.

### 7.5. Lots of Comments Are Not Always Bad

A block with a long comment explaining why write ordering must be preserved to satisfy an external contract can be crucial. Yet comments that repeat every line or always have to be updated alongside code can signal unclear names and structure, or knowledge placed in the wrong spot.

The question is not "how many comments are too many?" but "do comments capture **reasons, invariants, and decisions** that the code cannot express on its own?".

## 8. Java Example: Seeing Duplicated Code, Then Verifying the Real Problem

Suppose two components handle the same store shipping policy:

- `STANDARD` customers get free shipping from 500,000 smallest currency units.
- `PREMIUM` customers get free shipping from 300,000.
- Orders below the threshold pay a 30,000 fee.
- The threshold is based on item subtotal **before discount**.
- Negative subtotal is invalid input.

This is an illustrative specification for the example, not the policy of a specific system.

### 8.1. Observation: The Rule Appears in Two Places

~~~java
enum CustomerTier { STANDARD, PREMIUM }

final class CheckoutFee {
    static long calculate(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        java.util.Objects.requireNonNull(tier, "tier");

        long threshold = tier == CustomerTier.PREMIUM
                ? 300_000 : 500_000;
        return subtotalCents >= threshold ? 0 : 30_000;
    }
}

final class ReportFee {
    static long calculate(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        java.util.Objects.requireNonNull(tier, "tier");

        long threshold = tier == CustomerTier.PREMIUM
                ? 300_000 : 500_000;
        return subtotalCents >= threshold ? 0 : 30_000;
    }
}
~~~

**Certain observation:** there are two identical copies of the formula. Yet that alone is not enough to conclude they must be merged.

### 8.2. Investigation: Do Both Rules Share the Same Owner?

Ask:

1. Must checkout and the report display **the same actual shipping fee**?
2. When the policy changes, **must both places change together**?
3. Has history ever seen the report use the old threshold while checkout used the new threshold?
4. Does the report require keeping a **historical snapshot** of the fee at order creation time?
5. Are multiple policy versions active at the same time?

The fourth point is especially important: a historical report may need **the fee finalized on the order**, not recalculated under the current policy. If so, the right fix may be reading the stored fee, **not forcing both places to call a latest formula**.

Here, the post-investigation assumption is that **both places need the current estimated fee and must use the same policy**. In that case, the duplicated-code smell represents a real synchronization cost.

### 8.3. Refactor: Centralize the Policy at a Meaningful Boundary

Java 17+ example:

~~~java
import java.util.Objects;

record ShippingPolicy(
        long standardFreeFromCents,
        long premiumFreeFromCents,
        long flatFeeCents) {

    ShippingPolicy {
        if (standardFreeFromCents < 0
                || premiumFreeFromCents < 0
                || flatFeeCents < 0) {
            throw new IllegalArgumentException("Negative policy value");
        }
    }

    long feeFor(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(tier, "tier");

        long threshold = tier == CustomerTier.PREMIUM
                ? premiumFreeFromCents
                : standardFreeFromCents;
        return subtotalCents >= threshold ? 0 : flatFeeCents;
    }
}
~~~

In components that need the **current estimated fee**, the same clearly configured policy can be used:

~~~java
ShippingPolicy currentPolicy =
        new ShippingPolicy(500_000, 300_000, 30_000);

long checkoutFee =
        currentPolicy.feeFor(400_000, CustomerTier.STANDARD); // 30_000

long reportEstimate =
        currentPolicy.feeFor(400_000, CustomerTier.PREMIUM);  // 0
~~~

This example uses one fee-calculation source for illustration and does not design configuration lifecycle or how instances are shared across services. In a distributed deployment, you must decide policy source, active version, update mechanism, and consistency. **Do not automatically turn an in-process shared record into a tightly coupled library across multiple systems.**

### 8.4. What Was Actually Improved

After refactoring, changing a threshold in the policy does not require finding and editing two identical formulas. The name `ShippingPolicy` expresses a business boundary. If a new rule is to be added, readers know where fee decisions are centralized.

However, refactoring also creates a **shared dependency**. If two business areas genuinely need to change independently, merging can worsen the design. The improvement is justified only when the assumption that **the same knowledge must stay synchronized** holds true.

## 9. Testing to Protect Behavior Before and After Refactoring

A structural change should only be called a **behavior-preserving refactoring** when observable results still match the original contract. For `ShippingPolicy`, boundary values are key evidence.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    private final ShippingPolicy policy =
            new ShippingPolicy(500_000, 300_000, 30_000);

    @Test
    void standardBelowThresholdPaysFlatFee() {
        assertEquals(30_000,
                policy.feeFor(499_999, CustomerTier.STANDARD));
    }

    @Test
    void standardAtThresholdGetsFreeShipping() {
        assertEquals(0,
                policy.feeFor(500_000, CustomerTier.STANDARD));
    }

    @Test
    void premiumBelowThresholdPaysFlatFee() {
        assertEquals(30_000,
                policy.feeFor(299_999, CustomerTier.PREMIUM));
    }

    @Test
    void premiumAtThresholdGetsFreeShipping() {
        assertEquals(0,
                policy.feeFor(300_000, CustomerTier.PREMIUM));
    }

    @Test
    void sameSubtotalMayHaveDifferentFeesByTier() {
        assertEquals(30_000,
                policy.feeFor(400_000, CustomerTier.STANDARD));
        assertEquals(0,
                policy.feeFor(400_000, CustomerTier.PREMIUM));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.feeFor(-1, CustomerTier.STANDARD));
    }

    @Test
    void rejectsMissingTier() {
        assertThrows(NullPointerException.class,
                () -> policy.feeFor(100_000, null));
    }
}
~~~

These tests verify **observable behavior** rather than which private method is called. They help catch errors at thresholds and data constraints, but do not by themselves prove correctness of production configuration or historical report data.

If two old implementations had **unintended behavioral differences**, picking a unified version must be treated as a bug-fix decision with specification confirmation, rather than assuming both sides were always equivalent.

### 9.1. Protecting Refactoring Hotspots That Easily Alter Behavior

- **Check order:** check `null` before calling methods on an object.
- **Exceptions:** preserve error types/conditions per the existing contract.
- **Boundary values:** distinguish `>=` from `>`, negative numbers, and very large values.
- **Arithmetic:** preserve units, rounding, and overflow handling if part of the contract.
- **Side effects:** do not inadvertently change event emission counts, DB updates, or retries.
- **Ordering and concurrency:** do not break atomicity or alter required business ordering.

The goal of this lesson is learning how to **handle code smell signals**; the example uses JUnit 5 to illustrate verification, has not executed live tests, and does not cover external integrations.

## 10. When Refactoring by Code Smells Causes Harm

### 10.1. Merging Two Similar Snippets That Will Change Differently

Two invoice display screens share the same date-formatting snippet. One screen uses the local business calendar, while the other uses UTC per audit contract. Today the formatting looks identical, yet merging both into a helper without a context parameter can cause a future timezone change to break one side.

**Lesson:** syntactic duplication is not necessarily knowledge duplication.

### 10.2. Splitting Methods Just to Reduce Line Count

~~~java
int calculateFee(long subtotal) {
    validateStep(subtotal);
    return chooseStep(subtotal);
}
~~~

If `validateStep` and `chooseStep` do not convey intent, readers must open multiple places to understand a short condition. The caller's complexity score may drop, but **navigation cost** rises.

Ask whether each new method has its own responsibility, clear name, and sufficiently useful contract.

### 10.3. Moving Logic Into Another Class Just Because of "Feature Envy"

A service reading many properties of `Order` does not always mean `Order` should hold repository calls, event publishing, and payment logic. Pushing infrastructure dependencies into an entity can worsen responsibility boundaries.

### 10.4. Deleting "Dead Code" Without Checking Dynamic Usage

A method with no direct calls in code search may be invoked via reflection, serialization, plugins, configuration, scripts, or external clients. Static analysis tools give an investigation signal, not absolute proof that code is unused.

Inspect runtime contracts and observability before deleting, especially for public APIs.

### 10.5. Adding Abstraction Layers to Be "Extensible" Before Any Need Exists

A simple Boolean check may not need an interface, factory, registry, and dependency injection. If there truly are many policies changing independently, abstraction may pay off; otherwise, it creates more places to search and edit.

## 11. Evaluating by Change Context and Ownership

Whether a code smell is severe or minor often depends on the system's **axis of change**.

| Context | What to Examine | Potentially Appropriate Response |
| --- | --- | --- |
| Code rarely changes, clear responsibility, solid tests | Is the warning mostly stylistic? | Note it and consider leaving it as is. |
| One rule changes frequently in many places | Are there missed-update bugs or multi-file PRs? | Centralize the rule or data source when appropriate. |
| Multiple people edit one large class together | Are there merge conflicts, overlapping duties, hard reviews? | Revisit module boundaries and ownership. |
| Money calculation, access control, or critical state logic | What is the consequence of being wrong, are boundary/error tests present? | Prioritize protecting behavior, fix bugs/vulnerabilities first; refactor with control. |
| System scheduled for retirement | Will refactoring cost pay back within remaining lifetime? | Focus on real risks; avoid starting a major structural project unnecessarily. |
| API migration underway | Do two versions need to coexist legitimately? | Document compatibility lifecycle; do not force premature merging. |

**A code smell can become worth addressing when circumstances change**, even if the code itself did not change. For instance, an 80-line function maintained by one person might be clear enough to them; when multiple teams edit it together, missing responsibility boundaries expose their cost.

Yet do not rely on "the author understands it" as proof of good code either: verify whether others can understand and modify it safely.

## 12. Using Metrics and Automated Tools as Signals

A static analyzer, IDE, or dashboard may flag items such as:

- Methods exceeding a line-count threshold.
- High cyclomatic/cognitive complexity.
- Token- or structure-based duplicated code.
- Long parameter lists.
- Classes with many dependencies or fields.
- Warnings about mutable state, unused code, or naming rules.

They help **filter areas likely needing review**, especially in large codebases.

### 12.1. Metrics Do Not Equal a Final Judgment

| Tool Signal | What It Actually Supports | What It Does Not Prove by Itself |
| --- | --- | --- |
| High LOC | Scope worth reading carefully. | Code is hard to understand or buggy. |
| High cyclomatic complexity | Many execution paths/branches worth testing. | Every branch causes bugs or requires splitting classes. |
| High cognitive complexity | Control flow structure is hard to follow under the tool's model. | Every reader experiences that exact difficulty. |
| High duplicate code | Similar snippets worth checking for shared knowledge source. | The snippets must share one owner. |
| Many dependencies | Relationships across many components. | Every dependency is unnecessary. |
| Unused method warning | No call site found within analysis scope. | No dynamic calls or external clients exist. |

### 12.2. False Positives and False Negatives

- **False positive:** the tool flags a smell, yet in real context it is a sound design. For example, a long explicit decision table needed to audit each case individually.
- **False negative:** the tool stays silent, yet the code is very hard to change. For example, three short methods depending on global state that corrupt data across requests.

Tool thresholds can support consistent reviews, but do not treat "passing the score" as the supreme engineering goal.

### 12.3. Using Change History for Additional Perspective

A long method untouched for five years may carry less risk than a 10-line rule copied in six places and changed weekly. With proper access, you can look at edit frequency, regression bugs, number of affected spots, and post-change incidents.

History also needs interpretation: a frequently edited file may simply belong to an actively growing feature, which does not by itself prove bad design.

## 13. Prioritizing Code Smells by Risk and Improvement Value

A list of 200 warnings does not mean opening 200 refactoring PRs. Prioritize based on several factors:

1. **Impact if wrong:** money, data, access control, operational continuity.
2. **Edit frequency:** does the code actually change with real requirements?
3. **Current cost:** slow reviews, hard testing, many spots to edit, recurring missed-spot bugs.
4. **Confidence in hypothesis:** is there evidence or just discomfort?
5. **Refactoring scope:** can it be split into a small, easily reversible step, or does it touch the whole architecture?
6. **Behavior-protection evidence:** are tests/contracts strong enough to change safely?
7. **Timing:** what features is the team shipping, and is there risk of mixing refactoring with business changes?

### 13.1. Illustrative Priority Table

| Symptom | Context | Potentially Reasonable Priority |
| --- | --- | --- |
| Two copies of fee logic frequently drift in threshold | Previously caused wrong charges and more changes expected. | High: fix drift, add tests, establish policy source. |
| 60-line private helper with clear function | Rarely changes, adequate behavioral tests. | Low: refactor only when clear benefit exists. |
| `static` field holding request's customer ID | Shared service, risk of mixing user data. | Very high: assess and fix security/concurrency risk. |
| Five lines of date formatting repeated across two domains | Two domains have different timezone rules. | Can keep separate; document reason clearly. |
| One large class frequently causing merge conflicts | Multiple independent teams editing together. | Medium–high: investigate boundaries and ownership. |

Priority order is not a fixed law. **Real system assumptions and constraints** determine priority.

## 14. Process for Investigating Code Smells in Code Review

### Step 1 — State a Non-Judgmental Observation

Example: "The condition determining shipping fee appears in three classes with the same threshold."

Avoid immediately concluding "bad design" or blaming the author.

### Step 2 — Articulate the Concerned Consequence

"The threshold often changes with policy; if the three classes aren't updated together, users and reports may see different fees."

This lets readers understand **why the observation matters**.

### Step 3 — Gather Evidence

- Do the three classes truly describe one policy?
- Does PR history show them frequently edited together?
- Have there been bugs from missing a copy?
- Are there tests/specs for boundary cases?
- Are there historical reports required to use the value at transaction time?

A refuted hypothesis is a useful investigation result: you avoid refactoring in the wrong place.

### Step 4 — Determine Cost and Scope of Change

Know who will depend on whom after extracting a shared policy. If reducing duplication requires introducing a library across three independent services, consider versioning and coupling.

### Step 5 — Choose the Smallest Useful Action

This could be:

- Adding regression tests and keeping the current structure.
- Renaming a condition to clarify intent.
- Narrowing a mutable variable or passing parameters explicitly.
- Extracting a rule along responsibility lines.
- Splitting a class at an independently changing boundary.
- Documenting the reason for accepting the smell and deferring refactoring.

### Step 6 — Verify the Outcome

When changing structure, confirm behavior has not changed; then evaluate whether maintainers find it easier to locate and update the rule. If edits still force opening many files/helpers or introduce new bugs, "the smell disappeared" on a dashboard is not enough proof of improvement.

## 15. Writing Evidence-Based Review Feedback

### 15.1. Unhelpful Comment

> "Function is too long. Split it so it looks nicer. Static analyzer is red so you have to fix it."

This comment lacks behavioral risk, lacks boundary suggestions, and may push the author to create meaningless helpers.

### 15.2. Actionable Comment

> "In `checkout`, input validation, fee calculation, and email sending are currently in one method. The last shipping policy change only needed to touch fees yet forced reviewing the email path as well. Could we extract fee calculation into a component taking subtotal and customer tier, returning the fee with no side effects? We should keep tests at the 300,000/500,000 thresholds and verify the error path does not send email before checkout is valid."

This comment provides **observation, risk, improvement direction, and evidence to preserve**. It leaves room for discussion if the author has different context.

### 15.3. When Not Refactoring Still Needs Explanation

A team might decide:

> "This state mapping table is 80 lines long, but each case must remain visible and cross-checked in audit reviews. Splitting it into many helpers would obscure the table's completeness. We will keep the current structure, add tests for missing states, and document the reason."

That is an evidence-backed decision, not "ignoring quality". What matters is **preserving the rationale and applicability conditions**, rather than turning exceptions into a license for all hard-to-read code.

## 16. Refactoring, Bug Fixing, and Adding Features: Distinguish Intent

When encountering a code smell while building a new feature, a developer might simultaneously want to:

1. Change structure for clarity.
2. Fix a discovered bug.
3. Change policy per new requirements.

These three goals carry different risk levels and verification criteria.

**Refactoring** aims to improve structure while preserving observable behavior under the current contract. **Bug fixing** intentionally changes wrong behavior to right behavior. **Feature changing** adds or modifies behavior based on new requirements.

Mixing all of them into one large diff makes it hard for reviewers to tell which parts are intentional changes and which are unintended regressions.

### 16.1. A Safe Strategy

1. Write tests describing current behavior and the right specification; clearly pinpoint what is wrong.
2. If needed, make a small **behavior-preserving** refactoring step to make the structure easier to modify.
3. Perform the bug fix / feature change separately as an intentional change, accompanied by tests expressing the new expectation.
4. For changes affecting interfaces or operations, update related contracts and documentation.
5. Review each step with the right questions: is the structure clearer, what behavior changed, are there tests verifying it?

Not every project needs separate PRs; you can separate logical commits and describe them clearly in one PR. The goal is **distinguishing structural changes from behavioral changes**, not adding bureaucratic ceremony.

### 16.2. Do Not "Fix Along the Way" Unrelated Changes

A developer spots poor variable names in the payment module and decides to rewrite the authentication flow and retry handling inside a report-fix PR. Even if some edits are beneficial, the broad scope makes review and rollback harder.

Prefer **investigating and routing the issue to its own change**, unless a severe risk requires immediate handling.

## 17. When Must a Signal Be Addressed Immediately?

Do not use "it's just a code smell" to downgrade a **proven bug** or high-risk situation.

Examples:

- User A's request data is held in a singleton and can be returned to User B.
- Two concurrent transactions can exceed inventory limits because check and update are non-atomic.
- Code constructs SQL from untrusted input in a way that creates injection risk.
- The system bypasses permission checks when a special parameter is passed.
- A money calculation overflows and produces a negative value for valid large inputs.

When seeing such situations, **investigate and handle them as correctness, security, or consistency bugs** according to impact. Refactoring may be part of the fix, yet the label "code smell" does not replace risk analysis.

Conversely, a sign of unclear naming or a long yet stable class with no evidence of impeding change can be tracked without outranking work that carries real risk.

## 18. Case Study Exercises

### Scenario A: Two Identical Code Snippets

Checkout and the invoice-printing system share the same shipping fee condition. After investigation, invoice printing must show **the fee applied when the order was created**, whereas checkout must compute **the current fee**.

**Question:** should both snippets be merged into one shared method to eliminate duplicated code?

**Hint:** not necessarily. The two workflows handle time and data differently. Historical invoices should likely read the finalized value, while checkout uses the latest policy. Identify the source of truth for each behavior before refactoring.

### Scenario B: A 150-Line Method

A data-scanning function is 150 lines long, with one linear loop, two temporary variables, and tightly cohesive calculation steps. A tool flags `Long Method`.

**Question:** what evidence is needed before splitting the function?

**Hint:** can readers follow the flow, are there multiple responsibilities/reasons to change, do variables have overly broad scope, are tests hard to write? If extraction increases parameter count and navigation without introducing a distinct concept, keeping it as is may be better.

### Scenario C: A 20-Method Class with Six Reasons to Change

`CustomerService` calculates customer tiers, exports CSVs, sends emails, checks access policies, and manages addresses. History shows independent changes frequently cause merge conflicts.

**Question:** what is this evidence of, and by what criteria should it be split?

**Hint:** there are signs of multiple responsibilities and real change cost. Identify which method groups use which data/dependencies, reasons to change, and ownership; split along responsibilities with clear contracts instead of dividing evenly into five methods per class.

### Scenario D: "Dead Code" and Reflection

A static analyzer reports no direct calls to a method. Yet the application loads handlers from configured class names and invokes them via reflection.

**Question:** can the method be deleted based solely on the warning?

**Hint:** no. Check dynamic contracts, configuration, and integration tests. Static analysis may miss runtime invocation paths.

### Scenario E: Flag Argument

A method `sendNotification(message, urgent)` has two branches: normal puts the message into a queue, urgent sends via a dedicated channel with retries. The urgent branch has independent bugs and configuration.

**Question:** when should the two behaviors be split, and what should be done first?

**Hint:** determine contracts, side effects, reasons to change, and test error/retry paths. If the two workflows are genuinely independent, separating responsibilities helps control; if it only changes a small attribute, a clearly named flag may suffice.

## 19. Checklist When Detecting and Handling Code Smells

- [ ] I can describe the **observable symptom** without immediately calling it a bug.
- [ ] I know the current business contract to distinguish real bugs from structural risk.
- [ ] I have a hypothesis about the **comprehension, modification, testing, or integration cost** the smell may cause.
- [ ] I have checked context: change frequency, risk level, ownership, and direction of evolution.
- [ ] For duplicated code, I distinguish **shared knowledge** from **coincidentally similar syntax**.
- [ ] For long methods/classes, I examine responsibilities and state, not just line count.
- [ ] I do not automatically create helpers, interfaces, or DTOs just to reduce warnings.
- [ ] I recognize tool metrics are signals that can have false positives and false negatives.
- [ ] I consider bug history, PRs, and review feedback when suitable data is available.
- [ ] I prioritize correctness, security, and high-risk data bugs ahead of stylistic changes.
- [ ] The refactoring plan produces genuinely clearer names and responsibility boundaries.
- [ ] Tests protect outputs, exceptions, arithmetic boundaries, side effects, and relevant invariants.
- [ ] I separate behavior-preserving refactoring from policy changes or bug fixes.
- [ ] After editing, I evaluate **actual maintenance cost**, not just how many warnings disappeared.
- [ ] If deciding to leave code as is, I can explain why and under what conditions to revisit it.

## 20. Conclusion

**A code smell is an investigation signal, not a bug verdict.** A suspicious structure may indicate high coupling, unclear responsibilities, hidden state, or high modification cost. Yet looking only at line counts, nesting depth, statement shapes, or static warnings is not enough to know where the system is wrong and what fix is best.

In **CODE_QUALITY_FUNDAMENTALS**, the useful approach is **observe → form hypothesis → check context and evidence → choose action → verify outcome**. When discovering a bug or vulnerability, address it according to actual risk; when there is only a code smell, weigh refactoring value and your ability to protect behavior before making changes.

Code that is **reliable, understandable, and easy to change** is not code with zero warnings, but code whose design decisions are **clear enough to explain, backed by enough evidence to trust, and flexible enough to change safely**.
