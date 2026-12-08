# The Relationship Between Code Quality and Product Quality

## 1. Lesson Objectives

In the **Introduction** section of the **CODE_QUALITY_FUNDAMENTALS** module, we explore why writing code that is **reliable, understandable, and easy to change** affects the product users receive. The two concepts *code quality* and *product quality* are closely linked, yet not synonymous.

After this lesson, you will be able to:

- Distinguish the quality of internal code from the product quality evaluated by users and stakeholders.
- Explain the mechanisms through which code correctness, maintainability, testability, security, and performance affect the product.
- Analyze scenarios where a program has readable code yet delivers a poor experience, or where a product currently runs smoothly yet hides risks during changes.
- Select evidence to evaluate **both source code and product outcomes**, avoiding conclusions drawn from a single metric.

## 2. Two Layers of Quality Seen from Two Perspectives

**Code quality** is the extent to which code meets technical requirements and helps the development team understand, verify, debug, and modify it safely. Commonly examined attributes include correctness, readability, testability, maintainability, security, and resource efficiency.

**Product quality** is the extent to which the **complete product** meets the needs and reasonable expectations of users, customers, and stakeholders in a specific usage context. Users typically judge a product by task completion, correct behavior, responsiveness, stability, usability, safety, and support when issues happen.

The difference lies in **what is being evaluated**:

| Perspective | Code Quality | Product Quality |
| --- | --- | --- |
| Subject | How the system is implemented and maintained in code | The outcomes the entire product delivers in real-world use |
| Central question | Can developers trust, understand, test, and modify the code safely? | Can users complete their tasks accurately, conveniently, and reliably? |
| Typical evidence | Reviews, tests, static analysis, dependency structure, modification speed, regression defects | Task completion rate, production defects, end-to-end performance, user feedback, support tickets |
| Scope | Source code and related technical interactions | Code, architecture, infrastructure, data, UI, content, operational processes, and business value |
| Stakeholders | Developers, testers, architects, operations teams | Users, product owners, customers, support teams, and engineering teams |

For instance, an order placement screen might be built with clearly named Java classes, good tests, and low coupling. Yet if the checkout button is hard to find, shipping fees display wrongly, or items frequently appear available when out of stock, users still have good reason to rate the product poorly. Conversely, an existing checkout page might currently be easy to use and rarely fail, yet contain tangled logic inside that makes every pricing policy change risky.

## 3. How Does Source Code Affect the Product?

Code influences the product through **two primary pathways**:

1. **Direct impact on runtime behavior:** a wrong billing branch, improper exception handling, slow response, or incorrect access control can cause immediate errors for users.
2. **Indirect impact through changeability:** code that is hard to understand and test slows down bug fixes, increases regression risk, and makes the team hesitant to adapt the product to new needs.

This relationship can be visualized as follows:

```mermaid
flowchart TD
    A[Code Quality] --> B[Runtime Behavior]
    A --> C[Testability and Changeability]
    C --> D[Quality of Fixes and Releases]
    D --> B
    B --> E[Product Experience and Reliability]
    F[Business Requirements, UX, Data, Infrastructure, Operations] --> E
```

This diagram explains **mechanisms of influence**, not a guaranteed formula: raising a code quality metric does not automatically make users happier. Factors outside a specific piece of code can still determine the real-world experience.

### Connecting Attributes to Concrete Outcomes

| Code Attribute | Impact Mechanism | What Users Can Notice |
| --- | --- | --- |
| **Correctness** | Accurately implements business rules, boundary conditions, and data contracts | Orders, balances, or access permissions are processed accurately |
| **Reliability and error handling** | Controls exceptions, contains failures, and maintains valid state | Fewer broken transactions, clearer error messages, better recovery |
| **Testability** | Catches deviations before release and when rules are modified | Fewer regressions reaching users when test suites are adequate |
| **Clarity and maintainability** | Helps locate change points and understand impact scope | Faster bug fixes and feature delivery with fewer side effects |
| **Security** | Reduces code vulnerabilities and improper data/authorization handling | Lower risk of data leaks or unauthorized actions |
| **Resource efficiency** | Eliminates unnecessary work, reduces computational bottlenecks | Better response times and capacity under load |

These links represent **potential impact**, not guaranteed one-way causality. For instance, having many tests will not catch a defect if those tests verify the exact misunderstanding a developer had about a requirement.

## 4. Java Example: One Comparison Character Can Become a Product Defect

Suppose a store defines its shipping fee policy as follows:

- Orders with a subtotal of **500,000 VND or more** get free shipping.
- Orders below the threshold pay **30,000 VND** for shipping.
- Input subtotal is denominated in VND and must not be negative.

A snippet can look concise and readable yet be wrong right at the boundary:

```java
static long shippingFee(long subtotalVnd) {
    if (subtotalVnd > 500_000) { // Bug: 500,000 must qualify for free shipping.
        return 0;
    }
    return 30_000;
}
```

A user with an order of exactly **500,000 VND** is overcharged **30,000 VND**. This is first a defect in **code correctness**, manifesting externally as a **checkout product defect**. Having only a few lines, readable names, or fast execution does not compensate for this consequence.

A version that expresses the policy clearly and rejects prohibited input is:

```java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_FROM_VND = 500_000;
    private static final long STANDARD_SHIPPING_FEE_VND = 30_000;

    private ShippingFeePolicy() {
    }

    public static long calculate(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("subtotalVnd must not be negative");
        }

        if (subtotalVnd >= FREE_SHIPPING_FROM_VND) {
            return 0;
        }
        return STANDARD_SHIPPING_FEE_VND;
    }
}
```

**Why does this code benefit product quality?** The free-shipping rule is named; the threshold condition matches "...or more"; negative values are explicitly rejected; the function does not depend on network or database, making it easy to verify with deterministic inputs.

However, fixing the code only makes sense if the actual policy is **`>= 500_000`** and negative input is treated as an error. If business requirements differ, the code must follow the confirmed requirement. Naming constants and extracting a class do not guarantee that the rule itself was understood correctly.

### Boundary Testing with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void freeShippingStartsAtFiveHundredThousand() {
        assertEquals(30_000, ShippingFeePolicy.calculate(499_999));
        assertEquals(0, ShippingFeePolicy.calculate(500_000));
        assertEquals(0, ShippingFeePolicy.calculate(500_001));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
            () -> ShippingFeePolicy.calculate(-1));
    }
}
```

These tests help guard the rule against regressions. They do not prove the entire checkout flow is right: the subtotal might be miscalculated in a previous step, the UI might display something different from the backend result, or the payment gateway might charge the wrong amount. Therefore, integration tests, end-to-end tests, or transaction reconciliation are needed depending on risk.

### When Product Requirements Change

Suppose later the store adds custom shipping tiers for loyalty members. A function with a clear responsibility and tests protecting the old rule help the team identify which inputs, logic, and cases must be updated and re-verified. By contrast, if the `500_000` condition were duplicated across multiple services, controllers, and UI templates, updates would risk missing places and producing inconsistent outcomes.

This is the **indirect impact** of code quality on the product: easily changeable code helps the team deliver new needs more safely, even though users never see the Java class structure.

## 5. Cases Where the Two Types of Quality Cannot Be Equated

### Case A: maintainable code, yet the product is not useful

A scheduling app has a clean architecture, solid tests, and low latency. However, the product lacks a booking cancellation feature that users need every day. The code may score well on many technical attributes, yet **fitness for user need** remains low. The issue must be solved through product decisions and requirements, not just refactoring.

### Case B: product works well now, yet code hides technical debt

An e-commerce site has a high checkout success rate. Yet discount rules are copied across five places with no boundary tests. Current users may not notice any issue; risk surfaces when a promotional campaign changes. Product quality **at the current moment** does not erase the cost and risk for upcoming releases.

### Case C: good code, yet the product still suffers outages

A service processes logic correctly and is well-tested, but the system runs out of disk space or a payment provider goes down. Users still fail to complete transactions. Product quality also depends on overall architecture, infrastructure capacity, operational processes, and incident response; not every product failure can be blamed on a piece of code.

### Case D: code optimization degrades user experience

A team adds a cache to speed up price display. Response time drops, but cached prices are not invalidated when promotions change. Users see stale prices and may be charged a different amount at checkout. Here, a **local performance improvement** creates correctness and reliability issues for the product. Data consistency rules must be clarified and business outcomes measured before accepting an optimization.

## 6. Code Quality Creates Value Over Time

Within a single product version, users mainly notice how features work right now. Across multiple versions, **the ability to modify safely** also becomes decisive. Business policies may shift constantly, operating systems and libraries may need upgrades, or a vulnerability may require an urgent patch.

Understandable and verifiable code reduces risk during change:

| Stage | Problem When Code Is Hard to Change | Benefit When Code Quality Is Adequate |
| --- | --- | --- |
| Analyzing new requirements | Hard to locate where existing rules live | Easier to find handling points and understand related behavior |
| Implementation | Tangled dependencies; editing one place breaks others | Clearer responsibility boundaries and contracts |
| Verification | Missing test seams, heavy reliance on manual checks | Meaningful regression tests and test data |
| Release | Unpredictable failures, hard to roll back or isolate | Better basis for risk assessment and incident observability |
| Long-term maintenance | Cost to understand and edit rises after repeated patches | Features can be added while keeping complexity under control |

Still, one should not conclude that more classes, more design patterns, or more tests always yield higher product quality. Unnecessary abstraction also costs the team time to understand and modify. The goal is **enough structure to serve real requirements and the risks that need control**.

## 7. Evaluating the Relationship with Evidence

A development team needs to look at technical and product indicators together. Each indicator reflects only part of the picture:

| Evidence Group | Examples | Limitations |
| --- | --- | --- |
| Source code and tests | Reviews, complexity, static analysis warnings, boundary tests, regression tests | Good metrics do not prove business fit or end-to-end experience |
| Changeability | Bug-fix lead time, time from change to release, regression rate | Influenced by task size, processes, and requirement clarity |
| Production runtime | Error rate, p95/p99 latency, recoverability, security incidents | Must distinguish code bugs from infrastructure, data, or third-party issues |
| User outcomes | Task completion rate, checkout success rate, support tickets, usability feedback | Also depends on pricing, UX design, market demand, and other factors |

For example, after a team clarifies a fee policy, adds boundary tests, and deploys a fix, both sides can be tracked:

1. **Technical side:** tests catch threshold discrepancies, no related regressions appear, and the code can be adjusted within the expected scope.
2. **Product side:** fewer fee miscalculation transactions, fewer related complaints, or higher checkout completion rate among affected customers.

Seeing complaints drop alone is not enough to conclude that the code change **alone** caused the improvement; UI or policy adjustments might have happened at the same time. To assess impact, establish before/after baselines, affected user cohorts, concurrent changes, and incident logging. Conversely, seeing new tests turn green only tells you behavior passed those specific checks, not whether the overall product improved in practice.

### Prioritizing According to Risk

Not all code issues carry equal priority. Three questions help decide whether to fix now, schedule later, or keep monitoring:

1. **Impact:** Could the issue lead to wrong charges, data loss, information leaks, transaction outages, or is it merely a reading inconvenience?
2. **Likelihood and blast radius:** Is this code path used frequently, do many dependents rely on it, and can failures spread easily?
3. **Fix cost and risk:** Are tests available to support the change, might it affect other behavior, and can it be deployed, observed, and rolled back safely?

Defects with severe consequences for customers usually take higher priority than pure formatting or naming issues. Still, hard-to-read code inside a feature modified every week can be a long-term risk source worth improving within an appropriate scope.

## 8. Process for Connecting Code Improvements to Product Value

When proposing a refactor or technical fix, connect the decision to desired outcomes:

1. **Identify the behavior or risk:** State clearly which defect or friction is affecting users, releases, or operations. Example: the shipping fee policy repeatedly fails at boundary conditions.
2. **Locate the root cause at the right layer:** Distinguish unclear business requirements, faulty implementation, missing tests, bad data, or infrastructure issues. One product problem can have multiple causes.
3. **Pick a small, verifiable change:** Add contracts, clarify rules, separate responsibilities, or optimize a measured bottleneck. Avoid expanding edits beyond necessary scope.
4. **Protect behavior:** Test key cases and check integration impact, especially for high-risk features.
5. **Measure real outcomes:** Monitor both related technical and product indicators after release. If targets are missed, investigate further instead of assuming the code change was enough.

This workflow answers the question: **"Through what mechanism does this code change make the product more reliable or easier to evolve, and what evidence will tell us?"**

## 9. Self-Check

**Question 1.** A system has a clean class structure and comprehensive automated tests against specifications, yet users cannot find the feature they need. Which type of quality is lacking?

**Question 2.** A product runs stably today, yet every promotion policy update requires editing similar logic in multiple places. What does this imply for long-term product quality?

**Question 3.** Why might testing `shippingFee(500_000)` bring greater product value than merely renaming variables for readability in the scenario above?

**Question 4.** After replacing a linear lookup with a cache, p95 latency drops while complaints about wrong prices rise. Should you keep the optimization simply because the system is faster?

**Suggested answers:** (1) The product fails to meet user needs or usability; clean code does not solve feature selection or UX problems. (2) Hard-to-change code creates regression risks, slows releases, and degrades quality in future versions. (3) Boundary tests guard against real-world overcharging; renaming aids comprehension but does not prove rule correctness. (4) Prioritize investigating price correctness and consistency, weigh user impact, and only then decide whether to keep or adjust the optimization.

## 10. Key Takeaways

**Code quality is a vital foundation of product quality, though not the entirety of product quality.** Correct and reliable code protects current behavior; understandable, testable, and changeable code protects future releases. A product also depends on understanding user needs, experience design, data, infrastructure, and operations. To judge whether a technical improvement is valuable, link it to **reduced risk, protected behavior, and verifiable user outcomes**.
