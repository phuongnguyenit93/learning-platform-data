# Cross-Checking Metric Improvements Against Understandability and Actual Behavior

Lowering complexity is a common goal when improving code quality, yet lower numbers do not by themselves prove that code is easier to understand or behaves better. A function may meet a complexity threshold after being split into many tiny functions, while processing flow becomes harder to trace because readers must jump across many call layers. A branch might be removed to lower a score while accidentally dropping a business rule. Conversely, a refactor might slightly raise one function's score while making names, responsibility boundaries, and data flow much clearer.

Therefore, complexity improvements must be evaluated using both measurements and evidence from code, tests, reviews, and system behavior. Metrics help locate areas needing inspection; understandability and correctness determine whether refactoring actually added value.

## What Does Complexity Measure and What Does It Not Measure?

Tools may provide multiple types of complexity. Two common types are:

- **Cyclomatic complexity:** estimates the number of independent paths in the control flow of a function or method. Branching points like `if`, `case`, loops, and conditional operators typically increase the metric. Detailed counting rules depend on language and tool.
- **Cognitive complexity:** estimates the effort readers need to understand control flow. Nested structures, branches, and interrupted control flow can raise the score. Specific calculation rules depend on the tool.

Cyclomatic complexity is often useful for thinking about the number of paths needing testing. Cognitive complexity targets the code-reading experience, yet remains an approximate model. Two tools or versions may calculate scores differently; do not compare directly without confirming definitions.

Complexity does not directly measure:

- Whether code accurately expresses business requirements.
- Whether function, variable, and type names help readers understand intent.
- Whether modules depend on each other excessively.
- Whether a function has unpredictable side effects, data access, or concurrency behavior.
- Whether tests verify right outcomes and boundary cases.
- Whether maintainers can trace the processing flow without needing to understand too many other components.

A short function can still be hard to understand if it holds implicit state, ambiguous names, or calls multiple services with side effects. A longer function can be easy to read if it executes a linear workflow, uses clear names, and follows a consistent structure. Therefore, do not treat complexity as a composite quality score.

## Evaluating Improvements Across Multiple Layers

When reviewing a change aimed at lowering complexity, examine four layers simultaneously:

| Evaluation Layer | Question to Answer | Suitable Evidence |
|---|---|---|
| **Metrics** | Which metric changed, in which function/module, and under the same measurement method? | Before/after scanner reports, same base commit, same rule version and scope. |
| **Understandability** | Do readers understand intent, responsibilities, and processing flow faster? | Function/variable names, branch structure, nesting depth, module boundaries, and independent review. |
| **Behavior** | Are results, errors, side-effect ordering, and contracts preserved accurately? | Regression tests, boundary tests, integration checks, and requirement verification. |
| **Maintainability** | Are subsequent changes easier to make and lower risk? | Cohesion, coupling, number of places needing edits, API stability, and review experience. |

A trustworthy improvement typically shows evidence across multiple layers. For example, complexity drops, nested branches decrease, function names accurately describe policies, tests still confirm old cases, and reviewers understand the processing flow without tracing unnecessary layers.

## Signs Code Is Genuinely Easier to Understand

There is no single formula for understandability, but the following signs can be observed:

- **Clear intent:** function, variable, type, and condition names describe business reasons rather than merely technical operations.
- **Focused responsibility:** a function or module has a clear purpose; steps are grouped around a meaningful concept.
- **Easy-to-follow control flow:** few unnecessary nested branches; the main path and exceptional cases are clearly distinguished.
- **Observable state:** input data, outputs, and side effects are not hidden behind multiple call layers.
- **Intentional dependencies:** functions do not need to know excessive details of other modules; abstractions have clear contracts.
- **No reading interruptions:** readers do not have to jump through many tiny functions just to piece together a simple expression.
- **Behavior-describing tests:** test names and assertions help clarify the feature's contract without guessing from implementation.

These signs must be evaluated in context. Splitting a long function into functions aligned with business steps usually helps readability. Splitting a simple expression into many one-line functions with generic names like `process`, `handle`, or `doWork` can lengthen the call path without improving understandability.

## Example: Reducing Nesting While Keeping Business Rules Clear

Suppose a function decides whether an order can be refunded. The initial version has many nested branches:

```java
// Illustrative pseudocode.
RefundResult refund(Order order, User user) {
    if (order != null) {
        if (user != null) {
            if (user.isOwnerOf(order)) {
                if (order.isPaid()) {
                    if (!order.isRefunded()) {
                        return paymentGateway.refund(order);
                    }
                }
            }
        }
    }
    return RefundResult.rejected();
}
```

The main path can be clarified using guard clauses:

```java
// Illustrative pseudocode.
RefundResult refund(Order order, User user) {
    if (order == null || user == null) {
        return RefundResult.rejected();
    }
    if (!user.isOwnerOf(order)) {
        return RefundResult.rejected();
    }
    if (!order.isPaid() || order.isRefunded()) {
        return RefundResult.rejected();
    }

    return paymentGateway.refund(order);
}
```

The later version has fewer nesting layers and rejection conditions read sequentially. Yet a lower score alone is not enough to conclude the refactor is right. Also confirm:

- When `order` or `user` is null, the outcome still matches the prior contract.
- Users who do not own the order cannot get a refund.
- Unpaid or already-refunded orders remain rejected.
- The payment gateway call only runs when all conditions are valid.
- Check ordering and side effects did not change unintentionally.

If rejection rules differ by business policy, separate outcomes or error codes may be needed instead of sharing `rejected()`. The goal is clarifying behavior and intent, not merely shortening code.

## When Function Extraction Helps and When It Makes Code Harder to Understand

Extracting a function typically helps when the extracted part has a nameable meaning, can be verified independently, or is reused within the same concept. For example, `isEligibleForRefund(order, user)` can express a clear business rule if that condition has distinct meaning and a stable contract.

Conversely, extracting a function can cause harm when:

- The new function merely wraps a simple expression without adding meaning.
- Generic function names force readers to open the body just to know what it does.
- Control flow is scattered across unnecessary call layers.
- Data must be passed through many parameters just to avoid a few lines of code.
- State or side effects are hidden inside helpers, making execution order hard to predict.
- A business rule is sliced into many pieces without an abstraction expressing the overall rule.

Ask: "If a reader sees only the function name and call site, will they understand the purpose of this step?" If the answer is no, extracting the function may not have created a useful abstraction.

### Do Not Shift Complexity Elsewhere

A refactor may lower the complexity of the measured function while shifting branches into a helper, an orchestrator class, or another module. If the new helper becomes a dumping ground for every condition, system-wide complexity does not meaningfully decrease. If logic is scattered, understanding behavior can become harder.

When evaluating, inspect all of:

- Complexity of the original function and newly created functions.
- Number of classes or modules that must be read to understand one requirement.
- New dependencies and call sites.
- Cohesion/concentration of business rules.
- Number of places needing changes when similar requirements change.

It is not always necessary to lower total complexity at all costs. Sometimes separating responsibilities makes total measured points rise slightly while each unit becomes independent, clearly named, and easy to test. In such cases, explain the rationale and verify whether maintainability benefits genuinely exist.

## Ways of "Dressing Up Metrics" Without Improving Code

Certain changes can make measurements look better without improving understandability:

1. **Arbitrary splitting:** slicing a function into many tiny helpers lacking distinct meaning, forcing readers to jump across files/functions.
2. **Moving conditions into obscure abstractions:** replacing branches with a chain of hard-to-trace strategies/factories or callbacks, hiding actual flow.
3. **Hiding logic inside complex expressions:** lowering line counts or a rule's score while creating compound conditions, nested operators, or hard-to-read state.
4. **Excluding files from analysis:** average complexity drops because measurement scope shrank, not because code improved.
5. **Disabling or relaxing rules:** reports show fewer warnings due to policy changes rather than refactoring.
6. **Deleting branches or error handling:** metrics drop because a business case was omitted.
7. **Moving logic into configuration or generated code:** complexity no longer sits in source-file metrics yet still exists in the system.

To prevent metric gaming, compare against the same base commit, same file scope, same scanner version, and same rule configuration. Document include/exclude, profile, or threshold changes. If metrics improved due to measurement changes, reports must state that explicitly.

## Confirming Behavior Before and After Refactoring

Refactoring aimed at structural improvement usually requires preserving observable behavior. However, "behavior" includes more than return values:

- Returned results and statuses.
- Error types or exceptions thrown.
- Order of data writes, message dispatches, or external service calls.
- Access permissions and rejection branches.
- Transactional consistency and retry handling.
- Logs, metrics, audit events, and meaningful side effects.
- Behavior on null, empty, invalid, or boundary data.

Before refactoring, identify the contract to preserve. Use existing tests and add tests for undocumented cases. For high-impact changes, compare outputs of old and new versions on the same dataset or use characterization tests to capture current behavior.

Passing tests are not absolute proof that behavior did not change if tests fail to cover critical branches. High coverage also does not prove assertions are right. Inspect whether tests verify results, errors, and side effects that must be preserved.

### Suitable Testing Evidence

| Evidence Type | When Useful | Limitations |
|---|---|---|
| Unit test | Verifies small rules, branches, and boundary cases. | May miss interactions with databases, queues, or external services. |
| Integration test | Verifies contracts between components and ordering of side effects. | Can be slow and may not cover every branch. |
| Characterization test | Records current behavior before refactoring poorly documented legacy areas. | May freeze buggy behavior too; must distinguish committed behavior from defects to fix. |
| Property-based test | Verifies invariants across many datasets. | Requires defining meaningful properties and suitable data generation strategies. |
| Contract test | Confirms APIs or inter-component communication still honor contracts. | Does not by itself verify full internal behavior. |
| Review and trace | Checks call order, side effects, and business intent. | Depends on reviewer knowledge; should pair with tests and runtime evidence. |

For large refactors, work in small steps: first add tests describing behavior, then change structure incrementally, re-run tests, and review diffs. This helps pinpoint which step caused a regression if an error occurs.

## Measuring and Comparing Complexity Fairly

When comparing before and after, keep measurement conditions consistent:

1. Same source scope and file list, or explicitly list added/removed/excluded files.
2. Same scanner, rule version, and metric calculation method.
3. Same complexity type, e.g., do not compare cyclomatic with cognitive.
4. Same aggregation unit: function, class, module, or repository.
5. Same baseline and new-code definition.
6. Keep both distribution and hotspots, not just a single average.

A useful comparison table may include:

| Metric | Before Refactor | After Refactor | Interpretation |
|---|---:|---:|---|
| Cyclomatic complexity of main function | 18 | 9 | Independent paths in main function decreased; inspect complexity in new helpers. |
| Cognitive complexity of processing flow | 24 | 13 | May be easier to read if nesting dropped and helpers have meaningful names. |
| Number of involved functions | 1 | 4 | More units to read; verify new functions have clear responsibilities. |
| Tests for business branches | 6 | 10 | Additional evidence for valid, rejected, and boundary cases. |
| Observable behavior | Baseline | Preserved per contract | Tests and integration checks confirm outputs, errors, and side effects. |

Figures above only illustrate reporting style. There is no universal complexity threshold across all languages and modules. Explain both improved metrics and new costs, such as extra call layers or added abstractions.

## Evaluating at the Function, Module, and System Levels

A high-complexity function may be a hotspot needing attention, yet refactoring decisions should consider its position in the architecture.

- **Function level:** inspect branch count, nesting, variable names, length, side effects, and testability.
- **Class/module level:** inspect responsibilities, cohesion, coupling, dependency counts, and concentration of business rules.
- **System level:** inspect cross-service flows, interaction ordering, error policies, retries, transactions, and observability.

If one function's complexity drops yet a module now has to depend on many more modules or a rule becomes scattered across services, system-wide understandability can drop. Conversely, separating a module with a clear responsibility can make each part more independent even if total function count increases.

Do not rank modules solely by average complexity. Inspect functions exceeding thresholds, maximum values, percentiles, change frequency, and historical defect counts. A complex function sitting in a frequently modified payment flow may deserve higher priority than a large yet stable function in an internal tool.

## Review Workflow for a Complexity-Reducing Change

Reviewers and authors can use the following sequence:

1. **State the real problem:** how is the function hard to test, deeply nested, defect-prone, or hard to change?
2. **Record the baseline:** save complexity by metric type, file/function, scanner, and configuration in use.
3. **Identify behavior to preserve:** list contracts, boundary cases, errors, and side effects.
4. **Choose meaningful refactoring:** name rules, separate responsibilities, or simplify control flow; avoid splitting solely to drop scores.
5. **Add or adjust tests:** verify critical branches, boundary inputs, and observable behavior.
6. **Review new structure:** read from entry point to helpers, checking whether responsibilities and dependencies are clear.
7. **Re-run tests and analysis:** confirm behavior and measure over the same scope/configuration.
8. **Cross-check metrics with code:** find where complexity dropped, where it may have moved, and impacts on other modules.
9. **Document trade-offs:** explain why a complex function was kept or why extra abstraction was accepted if benefits are clear.

Not every function exceeding a threshold needs immediate refactoring. If a function is complex yet stable, well-tested, and rarely changed, it can be scheduled by risk. When already editing that function, it is an appropriate time to improve related parts within a safe scope.

## Example: Metrics Drop While Understandability Does Not Improve

A pricing function has 25 complexity points. The author splits it into 12 one-line helpers named `step1`, `step2`, `checkA`, and `checkB`. The scanner reports low complexity for each helper, yet reviewers must open many functions to understand discount rules, coupon application order, and customer-level caps. Tests only check the total price of a single case.

Per-function metrics dropped, yet understandability did not improve. A better approach is grouping logic by clearly named business concepts such as `calculateEligibleDiscount`, `applyCoupon`, and `enforceCustomerLimit`, while keeping a short orchestrating function showing policy order. Tests should confirm whether coupons apply before or after caps, rounding behavior, ineligible customer cases, and behavior when coupons expire.

After refactoring, reviewers can read the main flow as a sequence of meaningful decisions; child functions have clear responsibilities and are tested at the appropriate level. Metrics are part of the evidence, while structure and tests show whether the change genuinely aids maintainability.

## Tracking Effectiveness After Merging

Refactoring does not end when a PR is merged. Teams can track:

- Complexity of modified functions across subsequent snapshots.
- Number of times the same area must be edited to meet new requirements.
- Bugs or regressions occurring in the recently refactored flow.
- Review time and investigation time during incidents.
- Number of places needing updates when business rules change.
- Test trends for critical branches and boundary cases.

These figures should be read alongside change size and release context. Shorter review time may stem from smaller PRs rather than more readable code. Fewer bugs may stem from fewer edits in the module. Combine metrics with maintainer feedback and incident evidence.

## Checklist: Do Better Metrics Go Together with Better Code?

- [ ] Identified the complexity type and tool/version used for measurement.
- [ ] File scope, baseline, and before/after configuration are comparable.
- [ ] Complexity dropped in the actual unit needing improvement, not merely due to excluding files or changing rules.
- [ ] Logic was not shifted to another helper/module in a way that makes tracing harder.
- [ ] New function, variable, and abstraction names clearly express intent.
- [ ] Responsibilities and module boundaries are clearer or at least not degraded.
- [ ] Control flow and side effects are easy to observe.
- [ ] Tests confirm old behavior, error branches, boundary data, and required side-effect ordering.
- [ ] Assertions verify meaningful outcomes; coverage is not used as sole evidence.
- [ ] Reviewers can explain processing flow from entry point to outcome without tracing unnecessary layers.
- [ ] Trade-offs and rationale for retaining complexity are documented when needed.
- [ ] Post-merge tracking exists for regressions and maintainability of the edited area.

A complexity improvement is only genuinely valuable when metrics are interpreted properly and code becomes easier to understand, test, and change while preserving behavior per contract. Use metrics to find hotspots, use reviews to assess structure, and use tests alongside operational evidence to confirm behavior. When all three perspectives support the conclusion, teams can distinguish beneficial refactoring from merely dressing up numbers on a dashboard.
