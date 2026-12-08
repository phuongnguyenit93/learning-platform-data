# Why Can't a Single Score Describe All of Quality?

An analysis tool reports that a project achieved an **86/100 code quality score**. That number can be useful for tracking trends, yet it fails to answer a more important question: **is the code secure, correct, and easy enough to change for its current purpose?** An application with clean structure, fast execution, and many tests can still leak data because of one authorization bug.

In this introduction to **CODE_QUALITY_FUNDAMENTALS** (Code Quality Fundamentals), we explore why quality must be viewed across multiple dimensions, what information a composite score hides, and how to use metrics to make technical decisions.

## Learning Objectives

After this lesson, you will be able to:

- Explain why software quality and code quality are **multidimensional** concepts that depend on purpose and context.
- Distinguish **individual metrics**, **composite scores**, and **mandatory conditions (quality gates)** when assessing quality.
- Spot risks masked by averages, test coverage percentages, or tool warning counts.
- Build a concise multi-dimensional scorecard listing dimensions, evidence, and remediation priorities.

## 1. Quality Is Not a Single Property

Code quality involves code **fulfilling requirements**, **introducing no unacceptable risks**, and **being sustainably understandable, testable, and modifiable**. For a running system, we also need evidence from real behavior such as latency, error rate, and recoverability. None of this can be observed solely by reading code or running a single static analyzer.

| Dimension | Question to Answer | Common Evidence |
| --- | --- | --- |
| Correctness | Does the system meet requirements, including edge cases? | Requirement-based tests, integration tests, output reconciliation |
| Security | Can users access only permitted data and actions? | Authorization tests, data-flow review, vulnerability analysis |
| Reliability | How does the system handle errors, retries, and incidents? | Fault tests, recovery tests, production error rates |
| Maintainability | Can others understand and change code at reasonable risk? | Code reviews, complexity, coupling, change history |
| Testability | Can critical behaviors be verified reliably? | Test design, automated tests, dependency isolation |
| Performance | Does the system meet time and resource goals? | p95 latency, throughput, memory under representative load |

These dimensions **relate to one another yet cannot substitute for one another**. Concise code is not automatically secure; many tests do not automatically prove requirement correctness; strong performance does not compensate for double-charging customers.

Each dimension's weight also depends on context. In a payment system, correctness and idempotent transaction handling may be non-negotiable conditions. In a small internal tool serving a few staff, some performance micro-optimizations matter less than clarity and maintainability. Therefore, evaluating quality requires knowing **what the system is for, what happens when it fails, and what risk tolerance applies**.

## 2. What Does a Composite Score Hide?

Suppose a system calculates a weighted average score. The example below is purely illustrative; these scores and weights are not industry standards.

| Dimension | Weight | Component Score (0–100) | Contribution |
| --- | ---: | ---: | ---: |
| Correctness | 40% | 95 | 38.0 |
| Security | 10% | 30 | 3.0 |
| Maintainability | 25% | 90 | 22.5 |
| Performance | 15% | 92 | 13.8 |
| Testability | 10% | 90 | 9.0 |
| **Total** | **100%** | | **86.3/100** |

Formula:

\[
S = \sum_{i=1}^{n} w_i s_i,\qquad \sum_{i=1}^{n}w_i=1
\]

Where `s_i` is each dimension's score and `w_i` is its weight. **86.3/100** looks fairly strong, yet security is only **30/100**. If a bug allows users to read other users' documents, that can be grounds to **block release**, regardless of how high the composite score is.

A composite score loses at least four kinds of information:

1. **Critical weaknesses:** high scores in one area arithmetically offset low scores in another, even though real-world risk cannot be averaged away like that.
2. **Measurement source and reliability:** numbers might come from tests missing key scenarios, unrepresentative load data, or ill-suited static rules.
3. **Context-dependent priorities:** changing weights to 30% correctness, 30% security, 20% maintainability, 10% performance, and 10% testability drops the exact same example system to **73.7/100**; not a single line of code changed.
4. **Trends and distribution:** two teams scoring 85 can look totally different: one steady across every dimension, the other strong on most criteria while hiding one severe risk.

Therefore, **a composite score is a lossy summary**, not certification that a system meets quality standards. Always inspect component scores, measurement methods, weights, and open issues.

## 3. Java Example: Simple Code Can Still Fail Severely

Consider a document-viewing feature. Assume the business requirement is: *only an active-account owner may view a document*. The snippet below looks simple and readable:

```java
boolean canView(User user, Document document) {
    return user != null && user.isActive();
}
```

The method has few branches, executes fast, and can reach 100% line coverage with tests for active and deactivated users. Yet the `document` parameter is never used. Any active user can view **every document**, including documents they do not own.

Under the **owner-only viewing rule** in this example, a fix might be:

```java
boolean canView(User user, Document document) {
    return user != null
        && document != null
        && user.isActive()
        && user.getId() != null
        && user.getId().equals(document.getOwnerId());
}
```

Tests must derive from requirements and risks, such as:

| Scenario | Expected Result |
| --- | --- |
| Active user views their own document | Allow |
| Active user views someone else's document | Deny |
| Owner with deactivated account | Deny |
| User or document is `null` | Deny |

This is a minimal ownership check example. Real systems may need role policies, document sharing, or multi-layer authorization. The takeaway is: **low complexity, readable code, high speed, and high line coverage still do not replace testing security scenarios**.

## 4. Why Do Individual Metrics Also Have Limits?

A metric is very helpful when answering **the exact question it measures**. Trouble begins when interpreting one metric as a claim about all of quality.

| Metric | What It Tells You | What It Does Not Prove on Its Own |
| --- | --- | --- |
| Line coverage | Percentage of lines executed during tests | That test assertions are accurate and business scenarios are covered |
| Passing test count | Written scenarios currently pass checks | That missing scenarios also work properly |
| Function complexity | A hint at control-flow comprehension or testing difficulty | Whether the function meets requirements or is secure |
| Static analysis warnings | Risk patterns caught by the configured ruleset | That no other bugs exist, or that all warnings have equal severity |
| Reported bug count | Issues discovered and logged so far | True total bugs; projects with few logged bugs may simply lack testing |
| p95 latency | 95% of measurements stayed below this value in the measured dataset | Performance across all loads, devices, or times |

For example, **90% line coverage** may be better than 40% under identical conditions, yet does not mean a 90% probability of system correctness. Likewise, **no vulnerabilities found** means current tools and reviews have not detected one, not that none exist.

Metrics can also conflict. Splitting a large function into smaller ones often aids reading, yet over-splitting adds indirection and makes flow harder to trace. Optimizing response time can make logic harder to maintain. Evaluators must understand **trade-offs** instead of blindly maximizing every number.

## 5. A More Useful Assessment Approach for Technical Decisions

A practical method is a **multidimensional scorecard**, combining mandatory gates with metrics that improve over time.

**Step 1 — Define purpose and risks.** Who does the system serve? What happens if it fails? For private documents, unauthorized access is a critical risk; for order processing, correctness and duplicate-processing prevention may take priority.

**Step 2 — Set mandatory conditions (quality gates).** Certain issues must be resolved before release regardless of average score. Examples: zero confirmed critical authorization flaws, key business flows passing tests, and committed performance targets verified. Gates must fit the context and be agreed upon upfront.

**Step 3 — Gather evidence per dimension.** Combine code reviews, requirement-based tests, static analysis, security evaluations, and operational measurements as needed. Record environment, scope, and measurement time to avoid skewed comparisons.

**Step 4 — Record both strengths and remaining risks.** The table below uses hypothetical data for the document-viewing feature:

| Dimension | Evidence | Assessment / Action |
| --- | --- | --- |
| Functional correctness | 24/24 existing tests pass | Add cross-user access tests |
| Security | User B can view User A's private document | **Block release**, fix permission check, write regression test |
| Maintainability | Short methods, readable, low branching | Satisfactory within reviewed code scope |
| Performance | p95 = 80 ms at 100 req/s test load; hypothetical target 200 ms | Met under measured load conditions |
| Testability | Automated tests exist, missing authorization cases | Update test matrix per requirements |

**Step 5 — Decide and track trends.** If a mandatory gate fails, prioritize fixing and re-verifying. Once critical gates pass, component scores and trends help pick where to invest next. Do not ask only "did the score go up?"—ask "**which risks decreased, what evidence proves it, and what remains unverified?**"

## 6. When Is a Composite Score Still Useful?

A score can help **track variation over time**, **spot areas needing inspection**, or **communicate briefly** with people who do not read code directly. To use it responsibly:

- Keep scoring rules consistent when comparing measurements; if weights change, state so explicitly.
- Allow drilling down into component scores and underlying evidence.
- Never let a high score "cancel out" a failing mandatory gate.
- Treat scores as signals to investigate, not the sole goal. If a team chases points, they optimize what tools count while ignoring unmeasured risks.
- Re-evaluate metrics when the product, user base, or data sensitivity changes.

For instance, increasing coverage from 70% to 90% is worth noting. Still, verify whether new tests protect key flows and fail on behavioral changes, or merely execute extra lines.

## 7. Self-Check

**Scenario:** Two versions of a service report these results:

- **Version A:** 92/100 composite score, fast execution, few style warnings; review uncovers a bug allowing access to other users' data.
- **Version B:** 81/100 composite score, several methods need refactoring; no unauthorized access bugs found in current tests and reviews.

**Question:** Should you release Version A right away because its score is higher than B? What must be checked before deciding?

**Suggested answer:** No. The confirmed unauthorized access bug in A is a potential release blocker. For B, "none found" is not an absolute guarantee either; verify coverage of critical scenarios, security review thoroughness, correctness, and agreed release gates. Only after top risks are addressed should scores guide subsequent improvements.

## Key Takeaways

**Quality is a collection of attributes and evidence, not a single number.** Composite scores condense information for trend tracking, yet can mask severe flaws, shift with weights, and omit unmeasured aspects. A useful assessment clearly states **usage context, mandatory gates, individual quality dimensions, supporting evidence, and remaining risks**.
