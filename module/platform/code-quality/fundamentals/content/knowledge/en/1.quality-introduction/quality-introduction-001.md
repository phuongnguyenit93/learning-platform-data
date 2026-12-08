# What Is Code Quality?

## 1. Lesson Objectives

After this lesson, you will be able to:

- Explain what code quality is and why a program that runs correctly can still contain low-quality code.
- Identify the attributes that make code **reliable, understandable, and easy to change**.
- Analyze a simple Java example, distinguishing between improving how code is written and proving that the code works correctly.
- Ask the right questions when evaluating code quality in the context of a real project.

In the **CODE_QUALITY_FUNDAMENTALS** module, the focus is on understanding the attributes that determine whether source code is reliable, understandable, and safely changeable over time.

## 2. Definition of Code Quality

**Code quality** is the degree to which a system's code meets its requirements and constraints, while enabling people to understand, verify, operate, and modify the system's behavior safely and at a reasonable cost.

This definition consists of two related but distinct aspects:

1. **Runtime behavior:** the program solves the right problem, handles expected situations, protects data, and meets critical operational requirements.
2. **Workability of the code:** developers can read and understand intent, find bugs, write tests, and make changes without easily introducing unintended defects.

For example, a shipping fee calculation feature might return the right amount for current orders. However, if the formula is written with cryptic numbers, duplicated across multiple places, and lacks tests at threshold boundaries, adjusting the fee policy next month can take significant effort and easily cause errors.

Therefore, the question is not only *"Does the program run?"* but also *"Under what conditions does it run correctly, and can it be modified safely when requirements change?"*

### Quality Depends on Context

There is no single best coding style for every system. A financial transaction application may place special emphasis on correctness, traceability, and data safety. A service handling millions of requests per second must also pay close attention to latency and resource usage. A small internal tool often needs to prioritize simplicity and maintainability.

Priorities may differ, but technical decisions should still be grounded in **real requirements, real risks, and verifiable evidence**. "Performance optimization" should not be used to justify hard-to-read code when no performance issue has been measured.

## 3. Commonly Used Attributes for Evaluation

Code quality has many dimensions. The attributes below help a development team discuss more concretely instead of simply saying "clean code" or "bad code."

| Attribute | Question to Answer | Practical Signs |
| --- | --- | --- |
| **Correctness** | Does the code implement business rules and input/output contracts accurately? | Output is right for normal cases, edge cases, and invalid data according to the specification. |
| **Reliability** | Does the system behave stably under expected faults or abnormal conditions? | Clear error handling; failures are detected, isolated, or recovered appropriately. |
| **Readability** | Can others understand what the code is doing and why? | Meaningful names, clear control flow, moderate complexity. |
| **Maintainability** | Can a rule be modified with minimal unintended impact on other parts? | Well-separated responsibilities, low duplication of knowledge, manageable dependencies. |
| **Testability** | Can behavior be verified with reliable checks? | Clear contracts, controllable dependencies, tests covering key risks. |
| **Security** | Does the code protect the system and data from unauthorized actions? | Access control, input handling, sensitive data protection, and error handling aligned with the threat model. |
| **Efficiency** | Does the code meet time, memory, and resource constraints? | Latency, throughput, and resource usage meet measurable targets. |

These attributes are related, yet **they do not replace one another**. Code with clear variable names can still calculate wrongly; fast code can still be insecure; having many tests does not guarantee the important cases are actually tested. Some attributes also reflect the quality of the whole system and operations, so conclusions cannot be drawn by looking at a single function in isolation.

### Three Foundational Questions

When first evaluating a piece of code, you can prioritize these three questions:

1. **Is it reliable?** Is behavior clearly defined, and is there verifiable evidence for the main risks?
2. **Is it understandable?** Can someone who did not write the code identify its intent and key handling paths?
3. **Is it easy to change?** When a rule changes, can you locate where to modify and stay confident that related parts still work properly?

## 4. Java Example: Same Functionality, Different Understandability

Suppose a store applies the following shipping fee rule:

- Subtotal of **500,000 VND** or more: free shipping.
- Below that threshold, **Premium** customers pay **15,000 VND**.
- Other customers pay **30,000 VND**.

The snippet below implements the rule with a short expression:

```java
static int f(int x, boolean p) {
    return x >= 500000 ? 0 : (p ? 15000 : 30000);
}
```

For typical inputs, this function may return the right result. However, `f`, `x`, `p`, and the literal numbers do not explain the business meaning. Readers must infer it from external context; changing the threshold or fee amounts can easily lead to mistakes.

It can be rewritten as follows while keeping **the exact same fee calculation rule**:

```java
static int shippingFee(int subtotalVnd, boolean premiumCustomer) {
    final int freeShippingFromVnd = 500_000;
    final int premiumFeeVnd = 15_000;
    final int standardFeeVnd = 30_000;

    if (subtotalVnd >= freeShippingFromVnd) {
        return 0;
    }

    return premiumCustomer ? premiumFeeVnd : standardFeeVnd;
}
```

The improvements are:

- Function, parameter, and variable names express **intent**, currency unit, and business rules.
- The free-shipping condition is presented separately, making it easier to read or inspect at the threshold.
- Fee amounts have explicit names, reducing the risk of changing the wrong value when the policy changes.
- The function depends only on its parameters and returns a result, making it easy to test without setting up a database or network.

**Note:** Renaming and reformatting code does not by itself prove correctness. Neither version specifies how to handle a negative `subtotalVnd`. If business requirements forbid negative values, the contract and behavior for such input must be defined and tested separately. Switching to another data type or adding validation must also consider actual requirements rather than being assumed to be the right improvement in every case.

### Checking Behavior at Boundaries

Example test cases with JUnit 5 (assuming `shippingFee` is accessible from the test class):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

@Test
void calculatesShippingFeeAroundThreshold() {
    assertEquals(0, shippingFee(500_000, false));
    assertEquals(30_000, shippingFee(499_999, false));
    assertEquals(15_000, shippingFee(499_999, true));
}
```

These cases record part of the expected behavior, especially at the `499_999` and `500_000` boundary. They **do not** prove that the function is correct for all inputs or that the whole system operates safely. For instance, requirements around negative amounts, extremely large values, or how order totals are computed must be decided and verified under their own contracts.

## 5. Why Does Code Quality Affect a Project?

Source code is typically read and modified many times after it is first written. As a system lives longer, small decisions accumulate into real costs:

| Situation | When Quality Is Inadequate | When Quality Is Prioritized |
| --- | --- | --- |
| Adding a new policy | Must find and update the same rule in multiple places; easy to miss one. | Rule locations and impact scope are clearer. |
| Fixing a production bug | Hard to reproduce the bug or tell which branch produced the wrong output. | Clear responsibility boundaries, diagnostic info, and supporting tests. |
| Onboarding a new team member | Time spent decoding abbreviations and tangled control flow. | Naming, structure, and contracts help build understanding faster. |
| Upgrading libraries or architecture | Widespread coupling causes changes to trigger cascading failures. | Dependencies are managed, making update points and regressions easier to identify. |

Code quality is therefore directly tied to **sustainable development speed**: a shortcut that saves a few minutes today can slow down future changes. Conversely, adding too many layers of abstraction for a simple rule also makes code harder to read and modify. The goal is a level of structure sufficient for current needs and reasonably anticipated changes.

## 6. Common Misconceptions

**"If it runs and passes tests, the code is high quality."** This is positive evidence for part of correctness, but only strong within the scope of tested conditions. It does not tell you whether the code is understandable, secure, or easy to modify.

**"Fewer lines is always better."** Short code does not equal simple code. An expression with deeply nested operators may have fewer lines than `if` statements, yet be harder to read and verify.

**"Zero duplication is the only good code."** Removing two similar blocks sometimes creates a useful shared function; other times it forces two independent business rules to depend on each other. You need to check whether they truly share the same responsibility and tend to change together.

**"Running static analysis tools measures all of quality."** Tools can catch bug patterns, security warnings, or suspicious complexity; they do not fully understand business requirements, user priorities, or all operational risks.

**"Code with more abstract design is easier to extend."** Abstraction helps when it isolates real reasons for change. Created too early or along the wrong boundaries, it can increase the number of classes to read and raise modification costs.

## 7. What Evidence Should Be Used to Evaluate Quality?

No single metric fully represents code quality. Instead, multiple sources of evidence can be combined:

| Source of Evidence | What It Tells You | Limitations to Remember |
| --- | --- | --- |
| Automated tests | Certain behaviors have been verified and can be re-checked when code changes. | Missing edge cases or a wrong specification can still yield green tests. |
| Code review | Others evaluate naming, design, behavior changes, and risks. | Depends on context and the quality of reviewer feedback. |
| Static analysis | Detects rule violations, bug patterns, and signs of complexity. | May produce irrelevant warnings or miss business logic bugs. |
| Performance measurement and system observability | Provides data on latency, resources, errors, and real-world behavior. | Requires representative environment and load; good metrics do not prove everything else. |
| Regression frequency, bug-fix time | Signals difficulty in changing and operating the system over time. | Also influenced by change size, process, and environment. |

Measurements such as **complexity**, **duplication level**, **warning counts**, or **test coverage** are signals for further investigation. For example, 100% line coverage does not mean every logic branch and every business requirement has been verified. When using a metric, you should know what it measures, what it does not measure, and what the system's goals are.

## 8. How to Apply This When Reading or Writing a Small Change

When modifying a piece of code, you can follow this practical process:

1. **Clarify requirements:** Write down inputs, outputs, rules, and important edge cases. If a rule is unclear, verify it before concluding whether the code is right or wrong.
2. **Read the current execution flow:** Identify who calls the code, what data it uses, and what side effects it has. Locate the parts directly relevant to the change.
3. **Choose the clearest structure that meets the requirements:** Use meaningful names, limit responsibilities, and only extract functions or abstractions when doing so makes the code easier to grasp.
4. **Add verification evidence:** Test important behaviors, edge cases, and potentially damaging failures. For non-functional requirements, measure with appropriate tools and conditions.
5. **Review impact:** Check whether updating one rule alters other behaviors; review clarity and any newly introduced dependencies.

Throughout this process, **quality is the result of explainable and verifiable decisions**, not a checklist of formal rules applied mechanically.

## 9. Self-Check

Try answering before looking at the hints:

1. A Java function has clear names, yet returns the wrong result at a value threshold. Is that function high quality? Why or why not?
2. If two implementations are equally correct, and one is shorter but harder to read, what should you consider when choosing between them?
3. A project reports high test coverage. What other types of evidence do you need to evaluate the reliability of a payment feature?

**Hints:** (1) It fails correctness, so good naming alone is not enough. (2) Evaluate readability, changeability, risk, and usage context rather than line count alone. (3) Check business scenarios and edge cases, review data security, observe production errors, and verify related operational requirements.

## 10. Key Takeaways

Code quality is reflected in both **reliable behavior** and **the ability to understand and change code safely**. Code running correctly today is necessary, but not enough to conclude overall quality. Evaluate against project requirements, use concrete attributes in discussions, and combine testing, review, analysis, and operational metrics to make well-founded judgments.
