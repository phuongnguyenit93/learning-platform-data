# Cost of Understanding, Verifying, Changing, and Fixing Defects

> **Chapter:** Introduction  
> **Scope:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`)

## Learning Objectives

After this lesson, you will be able to:

- Explain why code quality affects time and risk throughout the software lifecycle, even when current features still run correctly.
- Distinguish four cost categories: **understanding code**, **verifying behavior**, **changing functionality**, and **resolving defects**.
- Identify design characteristics that raise or lower each type of cost.
- Evaluate a quality improvement decision using concrete examples and practical signals, rather than personal coding preferences.

## 1. Where Does Code Quality Create Value?

Finishing a feature does not mean work on that code is over. Over the following months or years, team members will read it to answer questions, verify it as the system evolves, modify it for new requirements, and investigate root causes during incidents. These activities consume time, require coordination, and can disrupt services.

**Code quality** can be viewed very pragmatically: how much effort the code requires for humans to **understand accurately, verify reliably, modify safely, and diagnose defects**. Short code is not automatically cheap to maintain; code with a few extra functions, tests, or notes may take more effort upfront yet save substantial time in future work.

We can use this mental model:

```text
Lifecycle cost related to code
  ≈ cost of understanding
  + cost of verification
  + cost of change
  + cost of defect resolution
  + other costs (operations, deployment, coordination, ...)
```

This is a **categorization for discussion**, not an exact accounting formula. An hour spent investigating to fix a bug can belong to both understanding and defect resolution; when measuring in practice, allocation rules are needed to avoid double-counting.

| Cost Category | Questions Engineers Must Answer | What Makes the Work Expensive |
| --- | --- | --- |
| **Understanding** | What does this code do, why does it do it, and who depends on it? | Cryptic names, tangled flow, implicit rules, unclear dependencies |
| **Verification** | How do we know behavior is right and causes no regressions? | Hard to prepare data, external service coupling, flaky tests |
| **Change** | Where to edit, what is affected, and is deployment safe? | Duplicated logic, tight coupling, blurry responsibility boundaries |
| **Defect resolution** | When does the bug occur, what causes it, and how to prevent recurrence? | Missing observability, hard to reproduce, hidden state and side effects |

## 2. Cost of Understanding

The cost of understanding is the effort required for a person to build an **accurate mental model** of the system before confidently answering questions or making edits. That person may be a new teammate, the original author months later, or a peer reviewing a pull request.

For example, a hundred-line `process()` function simultaneously calculates discounts, writes to the database, sends emails, and calls a payment gateway. To know whether altering a discount rule affects email delivery, a reader must trace many conditional branches and side effects. Even when the function has no bugs, reading it repeatedly wastes time.

Factors that commonly increase the cost of understanding:

- Generic variable/function names (`data`, `handle`, `doProcess`) that fail to reveal intent.
- A single unit of code holding too many responsibilities, forcing readers to juggle too much context in memory.
- Magic values, business rules, and input assumptions scattered without explanation.
- Near-duplicate logic differing in small details, leaving readers unsure which is the source of truth.
- Documentation describing outdated behavior or explaining *what* while omitting *why*.

Improving this does not mean commenting every line. Accurate names, clear structure, focused functions, and examples of key behaviors usually help readers much faster. Comments are most useful when explaining **reasons, constraints, or exceptions** that the statements themselves cannot express.

**Observable signs:** someone changing a small rule must ask several teammates, open numerous unrelated files, or spend a long time reading before daring to make a change. Still, reading time also depends on familiarity and the inherent complexity of the problem; not every difficulty should be blamed on coding style.

## 3. Cost of Verification

A change is truly ready only when the team has sufficient evidence that expected behavior holds and critical cases work properly. Verification cost covers preparing data, configuring environments, writing/running tests, inspecting results, performing manual checks when needed, and dealing with false alarms.

Suppose you want to verify a discount rule, yet current code calculates prices solely inside the live checkout flow. A tester may have to create accounts, connect to a database, mock a payment gateway, and clean up data afterward. A simple calculation turns into a slow, hard-to-reproduce integration test that breaks easily due to factors outside what is being verified.

Typical causes that drive up verification cost:

- **Mixed logic and side effects:** calculations require network, system clock, or database just to run.
- **Hard-to-observe outputs:** functions mutate global state instead of returning clear results.
- **Missing edge cases:** testing only the happy path while skipping empty inputs, negative numbers, value limits, and external failures.
- **Flaky tests:** identical code and data pass sometimes and fail other times due to timing, ordering, or environment.
- **Slow test suites:** every tiny edit forces a long wait for feedback.

Testable design typically separates **pure rules** (calculations, validations) from **external interactions** (storage, network, notifications). Fast unit tests can then verify the rules, while integration/end-to-end tests verify how components coordinate. Lots of unit tests do not replace integration checks when contracts across services are the real risk source.

**Observable signs:** heavy setup effort for a small check, repetitive manual testing, or low trust in test results due to frequent random failures.

## 4. Cost of Change

The cost of change is the total effort and risk involved in moving from current behavior to new behavior: locating edit points, updating code, keeping compatibility, regression checking, reviewing, and deploying. The number of lines edited is only a small fraction of this cost.

For example, a business changes the threshold for VIP perks. If that threshold was copied into the API, UI, background jobs, and reports, a modifier must find all four places and verify consistency. Missing one location can cause the same order to be calculated differently across flows.

Characteristics that make changes safer include:

- **A single source of truth** for each important business rule, avoiding copies that drift apart.
- **Clear responsibilities** so pricing policies can change without touching email handling, payments, or data access.
- **Stable interfaces and contracts** between components, helping predict impact scope.
- **Adequate regression tests** giving rapid feedback when existing behavior is unintentionally affected.
- **Small, reviewable changes** so others clearly see intent and risk.

Do not split every line into a class or create abstraction layers just because something might change someday. Too many layers and levels of indirection also make a request's path hard to follow, raising both understanding and change costs. Appropriate separation depends on which parts **actually vary independently**.

**Observable signs:** every small request triggers edits across many files with different responsibilities, repeated similar `if` branches, or review and regression time far exceeding the time to write the new logic.

## 5. Cost of Defect Resolution

Defect resolution cost is not just the time spent typing a patch. An incident typically goes through a chain of tasks:

```text
Detection → Impact assessment → Reproduction → Root-cause isolation
          → Bug fix → Regression testing → Deployment/recovery → Monitoring
```

At each step, code quality and system observability make a huge difference. If an order is mispriced, the team needs to know which policy applied, which service version handled it, which inputs were valid, and where the amount changed. Without this information, the team may have to guess across many code branches or wait for the bug to recur.

Ways to reduce defect resolution cost:

- Validate and clarify input/output conditions; fail close to the source so root causes are easy to isolate.
- Keep side-effecting operations at clear boundaries; make decision logic reproducible from input data where possible.
- Log events with useful context like request ID, step name, and error category; protect sensitive data.
- Write a test reproducing the defect before or alongside the fix, and keep it to prevent recurrence.
- Distinguish **symptoms** from **root causes**: wrapping in `try/catch` to swallow errors may silence alerts while making future incidents harder to detect.

Beyond engineering hours, bugs can cause lost revenue, service outages, customer support load, or loss of trust. Impact severity depends on context: a text display glitch and a billing error do not carry the same priority.

**Observable signs:** the team struggles to reproduce bugs, lacks tracing information, repeatedly fixes the same kind of incident, or frequently introduces new bugs after patches.

## 6. End-to-End Example: Order Discount Rules

Assume a store has the following illustrative rules:

1. VIP customers get 10% off the **initial item subtotal** when that subtotal is at least `1_000_000` VND.
2. Promo code `SAVE50` deducts an extra `50_000` VND and stacks with the VIP discount.
3. The total amount due must never be negative.

In the initial version, price calculation sits right in the middle of external system calls:

```java
void completeOrder(Order order) {
    int amount = order.subtotalVnd();
    if (order.isVip() && amount >= 1_000_000) {
        amount -= amount / 10;
    }
    if ("SAVE50".equals(order.coupon())) {
        amount -= 50_000;
    }
    amount = Math.max(0, amount);

    paymentGateway.charge(order.customerId(), amount);
    orderRepository.save(order, amount);
    emailGateway.sendReceipt(order.customerId(), amount);
}
```

With this code, anyone wanting solely to verify the math has to enter a method performing payment charging, database saving, and email sending. Changing pricing policy also forces the modifier to read a flow with multiple responsibilities, widening the scope to consider.

We can **extract the pricing rule** into a pure unit with a clear contract:

```java
final class PricingPolicy {
    private PricingPolicy() {}

    static int amountDue(int subtotalVnd, boolean vip, String coupon) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal cannot be negative");
        }

        int vipDiscount = (vip && subtotalVnd >= 1_000_000)
                ? subtotalVnd / 10
                : 0;
        int couponDiscount = "SAVE50".equals(coupon) ? 50_000 : 0;

        return Math.max(0, subtotalVnd - vipDiscount - couponDiscount);
    }
}
```

The order flow then keeps the coordination responsibility:

```java
void completeOrder(Order order) {
    int amount = PricingPolicy.amountDue(
            order.subtotalVnd(), order.isVip(), order.coupon());

    paymentGateway.charge(order.customerId(), amount);
    orderRepository.save(order, amount);
    emailGateway.sendReceipt(order.customerId(), amount);
}
```

Because the calculation does not depend on a database or network, we can directly verify key cases with JUnit 5 (assuming `@Test`, `assertEquals`, and `assertThrows` are imported):

```java
@Test
void combinesVipAndCouponDiscount() {
    assertEquals(1_030_000,
            PricingPolicy.amountDue(1_200_000, true, "SAVE50"));
}

@Test
void totalNeverBecomesNegative() {
    assertEquals(0,
            PricingPolicy.amountDue(30_000, false, "SAVE50"));
}

@Test
void rejectsNegativeSubtotal() {
    assertThrows(IllegalArgumentException.class,
            () -> PricingPolicy.amountDue(-1, false, null));
}
```

Results compared across the four costs:

| Cost | Before Extraction | After Extraction |
| --- | --- | --- |
| Understanding | Must read math alongside payment/storage/email flow | Can read pricing rules independently before reading the order flow |
| Verification | Must handle or mock dependencies of order placement | Pricing branches tested fast with no external services |
| Change | Edit policy inside a method with many side effects | Focused edits in `PricingPolicy`, backed by regression tests |
| Defect resolution | Hard to tell if mispricing came from policy or external steps | Can reproduce calculation alone, then investigate integration if needed |

**Limitations of the example:** extracting a function does not automatically guarantee a safe payment transaction. Real systems still require integration tests, error/retry handling, duplicate-charge prevention, data consistency controls, and behavioral observability. The `int` type here only illustrates integer VND values and simple rules; multiple currencies or complex rounding require an appropriate money model.

## 7. Looking at Total Cost, Not Just Initial Writing Effort

Consider a **hypothetical example** for the same feature over one year:

| Activity | Approach A: quick implementation, hard to test | Approach B: separated responsibilities and tests |
| --- | ---: | ---: |
| Initial writing | 8 hours | 12 hours |
| 8 requirement changes × average time | 8 × 3 = 24 hours | 8 × 1.5 = 12 hours |
| Verifying changes | 8 × 2 = 16 hours | 8 × 1 = 8 hours |
| Investigating and fixing incidents | 2 × 6 = 12 hours | 1 × 3 = 3 hours |
| **Hypothetical total** | **60 hours** | **35 hours** |

These numbers **only illustrate a way of thinking**, not measured data or a promise that extracting functions reduces bugs by a fixed percentage. Four extra hours invested in code organization and tests can pay off if the component keeps changing. Conversely, a one-off, low-risk script not expected to change may not warrant the same level of investment.

When deciding, ask:

- Is this component frequently read, edited, or integrated with other parts?
- If it fails, what are the consequences and time to detect/recover?
- Does the improvement actually reduce future effort, or merely move complexity somewhere else?
- What small step can let the team observe benefits before expanding the design?

## 8. Measuring and Improving in Practical Work

No single metric measures overall code quality. Combine **quantitative signals** with direct assessment during maintenance:

| What to Learn | Reference Signals | Notes on Interpretation |
| --- | --- | --- |
| How easy to understand? | Onboarding time for an area of code; recurring review questions; frequency of asking about rules | Depends on experience, problem difficulty, and documentation quality |
| How costly to verify? | Suite runtime; flaky test rate; data setup effort | Running fast while missing important scenarios is not good |
| How safe to change? | Lead time from request to completion; number of affected areas; regression defects | Task sizes vary, so compare equivalent cases |
| How effective is bug fixing? | Time to detect, isolate, and recover; recurring bugs; log/tracing quality | Incidents vary widely in severity; inspect context |

These metrics are useful for locating **process or design bottlenecks**. Avoid using any single metric to rank individuals: that encourages optimizing the measurement rather than real quality.

A practical improvement cycle might look like this:

1. **Pick a concrete problem:** e.g., every pricing formula update requires manual testing through a payment gateway.
2. **Identify the root cause:** pricing logic is mixed with external operations, making isolated execution hard.
3. **Make a small change:** extract the pricing function, document rules, and add tests for edge cases.
4. **Observe the next change:** does test preparation time drop, is review easier, and do new bugs appear?
5. **Keep or adjust the approach:** expand the pattern only when benefits justify maintenance costs.

## 9. Misconceptions to Avoid

- **"If it runs right, the code is high quality."** Running right today is critical, yet reveals nothing about testability or adaptability to future requirements.
- **"Fewer lines are always cheaper."** Overly terse code with nested expressions can be harder to read and edit than longer, clearer code.
- **"More abstraction always lowers change cost."** Abstraction without real need forces readers to trace extra layers, increasing maintenance effort.
- **"Many unit tests mean complete safety."** Integration bugs, wrong business assumptions, and operational issues still exist outside unit-test reach.
- **"Fast bug fixing just means patching the wrong line."** Reproduction, impact assessment, regression checks, and post-deploy monitoring are all part of fixing defects.

## 10. Self-Check

1. A change only modifies three lines yet requires manual testing across five systems. Among the four cost categories, which stands out and what design cause might lead to it?
2. If a team extracts business logic into pure functions, which activity becomes cheaper first? What still requires integration tests?
3. Why can copying the same rule into multiple services raise all three costs: understanding, changing, and fixing defects?
4. Does a rarely changing component need to be split into many interfaces and classes? Which signals would you use to decide?
5. When evaluating quality improvement effectiveness, why should you not merely count lines of code or number of tests?

**Core takeaway:** code quality is the ability to sustain correct behavior at reasonable cost and risk across repeated reading, verification, modification, and bug fixing. Good design choices make a team's practical work clearer, easier to verify, and safer over time.
