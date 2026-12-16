# Choosing Context-Aware Thresholds Instead of Mechanical Splitting

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, along with coverage, duplication, and complexity metrics. Complexity helps identify functions, methods, or components with hard-to-understand control flow and responsibilities. However, a complexity threshold is only meaningful when read in the context of the code and quality control goals.

A function exceeding a threshold does not automatically have a bad design, and a function below a threshold is not inherently easy to maintain. A business rule with many valid cases may require many clear branches. Conversely, a function with low complexity can still be hard to understand if naming is ambiguous, it depends on hidden state, or it orchestrates many unrelated components.

Splitting functions solely to lower complexity scores can produce many tiny functions without meaningful purpose, scattering processing flow and raising reading costs. Teams should select thresholds based on metric type, language, responsibility, risk, change frequency, and testability; then use thresholds as signals for review and targeted improvement.

## 1. Which Aspects of Code Does Complexity Reflect?

Complexity is a group of metrics describing the complexity of program structure. Depending on the tool, a metric may focus on the number of control paths, cognitive effort when reading code, nesting depth, branch count, or component size.

Complexity is not a single quantity. Before setting a threshold, identify exactly which kind the tool measures, what the unit is, and whether it applies at the function, method, class, or project level.

Common forms include:

- **Cyclomatic complexity:** estimates the number of independent paths in control flow.
- **Cognitive complexity:** estimates how difficult it is for humans to read and follow control flow.
- **Nesting depth:** measures the depth of nested conditional or loop structures.
- **Function or method size:** measures the number of lines, statements, or expressions in a function.
- **Class complexity:** aggregates the number of methods, responsibilities, or complexity of a class per tool definition.
- **Coupling and fan-out:** measures the number of dependencies or components a code unit calls; this is a related design metric, not synonymous with complexity.

These metrics can complement one another but cannot replace one another. A short function can have many branches; a long function can mainly consist of simple data-mapping lists. A class with few methods can still orchestrate too many dependencies.

### 1.1. Cyclomatic Complexity

Cyclomatic complexity estimates the number of independent paths in a control-flow graph. A common calculation starts at 1 for linear flow and increments for branching points such as `if`, `case`, loops, or conditional operators, depending on language and tool rules.

Example:

~~~typescript
function shippingFee(weight: number, remote: boolean): number {
  let fee = 12000 + weight * 2500;

  if (remote) {
    fee += 15000;
  }

  return fee;
}
~~~

The function has one condition, so cyclomatic complexity under common counting is 2: one path when `remote` is false and one path when `remote` is true. Tools may handle logical operators or `switch` constructs according to their own rules, so use the definition of the tool being deployed.

Cyclomatic complexity is useful when examining how many paths need consideration in testing. However, path count is not directly equivalent to the mandatory test count in every case. Conditions may depend on each other, some branches may be unreachable, or testing may be needed at the integration level.

### 1.2. Cognitive Complexity

Cognitive complexity targets the effort required for humans to understand processing flow. This metric typically examines points that interrupt natural reading flow such as conditions, loops, nested branches, exception handling, or complex control flow. Deeply nested structures often force readers to hold multiple contexts simultaneously.

Example:

~~~typescript
function canRefund(order: Order, user: User): boolean {
  if (order.status === "PAID") {
    if (user.active) {
      if (user.roles.includes("SUPPORT")) {
        if (order.refundedAmount < order.total) {
          return true;
        }
      }
    }
  }

  return false;
}
~~~

The logic may be right, yet readers must trace multiple nested conditions. Using guard clauses can make the flow clearer:

~~~typescript
function canRefund(order: Order, user: User): boolean {
  if (order.status !== "PAID") return false;
  if (!user.active) return false;
  if (!user.roles.includes("SUPPORT")) return false;
  if (order.refundedAmount >= order.total) return false;

  return true;
}
~~~

Both styles can preserve the same behavior, while the second structure is typically easier to read one exclusion condition at a time. Reducing nesting can lower cognitive complexity, even though cyclomatic complexity does not necessarily change accordingly.

### 1.3. Function Size and Nesting Depth

Function size and nesting depth are often used alongside complexity to find hard-to-read functions. They serve as complementary signals:

- Long functions may contain multiple responsibilities or multiple sequential blocks.
- Short functions can still contain multiple nested conditions.
- Deep nesting can make control flow hard to follow.
- Functions with many parameters may indicate an overly broad contract or lack of an appropriate data structure.

Do not use line count as the sole proxy for difficulty. A long function containing an explicit lookup table can be easier to understand than a short function packed with dense conditional expressions.

## 2. One Threshold Cannot Represent Every Type of Complexity

Each metric measures a different aspect, so thresholds must match the specific metric and unit. For example, a function's cyclomatic complexity threshold cannot be applied directly to cognitive complexity or class-level total complexity.

| Metric | Common Unit | Review-Supporting Question |
|---|---|---|
| Cyclomatic complexity | Points per function or method | How many control paths need to be considered? |
| Cognitive complexity | Points per function or method | Is the processing flow hard to read and follow? |
| Nesting depth | Number of nesting levels | How many layers of context must readers hold? |
| Function size | Lines or statements | Is the function carrying too many steps or responsibilities? |
| Class complexity | Points or count at class level | Does the class have too many roles or behaviors? |
| Coupling / fan-out | Number of dependencies or calls | Will changes here pull in many dependencies? |

Tools may bundle certain metrics into rules or issues. Read rule descriptions, scope, and units before establishing internal thresholds.

### 2.1. Thresholds Are Starting Points for Investigation

Thresholds help teams find areas needing review. When a function exceeds a threshold, appropriate questions are:

- Do the branches reflect distinct business cases?
- Can conditions be named to clarify meaning?
- Does the function have multiple responsibilities or multiple reasons to change?
- Is there hidden state or dependencies making the flow hard to follow?
- Do tests cover the important paths?
- Is there a way to simplify without hiding business rules?

If there is no specific issue, splitting functions solely to lower a score can worsen design.

### 2.2. Warning Thresholds and Blocking Thresholds

Not every complexity rule needs to block PRs. Teams can distinguish:

- **Warning threshold:** creates a signal for reviewers to inspect; does not necessarily fail the quality gate.
- **Blocking threshold:** applied to cases with clear risk, usually new code or high-impact changes.
- **Monitoring threshold:** used to watch project-wide trends and identify areas needing improvement.

Policies can set warning thresholds lower than blocking thresholds, provided the meaning and corresponding actions are explained. If every alert blocks merging, developers may be pushed toward mechanical splitting or creating unnecessary exceptions.

## 3. What Context Should Be Considered When Choosing Thresholds?

A useful threshold reflects the responsibility and risk of the code. The following factors can be considered.

### 3.1. Business Risk

A function handling authorization, billing, authentication, or transaction state may need closer review than a content-formatting function. Many branches in critical business logic may represent many scenarios needing dedicated tests.

Consider:

- Consequences if one branch processes incorrectly.
- Affected data or assets.
- Whether the component handles untrusted inputs.
- Whether rollback or recovery is easy.
- Whether behavior involves security, finance, or critical data.

High risk does not mean forcing every function down to the lowest possible complexity. It means teams need stronger evidence: tests for critical branches, understandable condition names, intentional error handling, and thorough review.

### 3.2. Component Role and Responsibility

A workflow-orchestrating function may have many steps where each step is clearly named and executes a high-level responsibility. Another function may have few lines yet combine validation, calculation, data persistence, and notifications.

Ask whether the function or class has one clear reason to change. If multiple independent rules sit inside one unit, separating by responsibility may be needed. If multiple branches are simply cases of the same rule, keeping them in one function can help readers see the full policy in one place.

### 3.3. Language and Programming Style

Languages have different control structures, expressions, and abstractions. Some languages encourage pattern matching; others use `switch` or `if` chains. Tool complexity calculations can also differ.

For example, a pattern-matching expression may concisely express many cases yet still require testing each branch. Do not compare complexity scores across two languages or two tools if definitions and calculations are incompatible.

### 3.4. Change Frequency and Stability

A function edited frequently can accumulate conditions and exceptions over time. This is an area worth inspecting because each new edit requires re-understanding old branches.

A complex function that is stable, well-tested, and rarely changed may not need immediate refactoring. Conversely, a moderately complex function on a frequently modified flow may be worth improving first.

Complexity can be combined with change frequency, edit counts, contributor counts, and defect history to identify hotspots. Such data helps prioritize rather than merely sorting by the highest score.

### 3.5. Testability and Existing Evidence

High complexity typically increases the number of paths to consider. If existing tests do not verify critical branches, risk becomes greater.

Check:

- Do tests check both success and failure branches?
- Are boundary conditions verified?
- Do branches depend on time, network, or external state?
- Can stable tests be built using dependency injection or test doubles?
- Are there regression tests for previously occurring defects?

A high-complexity function with clear tests may still need refactoring to lower change cost. Good tests do not eliminate readability issues, though they make refactoring safer.

## 4. When Should a Function Be Split?

Splitting a function helps when it clarifies a responsibility, names a concept, or creates a testable boundary. The goal is helping readers understand the flow and enabling a rule to change without adjusting unrelated parts.

Signs to consider splitting:

- A processing block has its own purpose and can be clearly named.
- The function has multiple groups of conditions for different phases.
- Some error-handling or data-transformation branches can be extracted independently.
- Repeated logic is used in multiple places and changes together under one rule.
- One part can be tested independently without setting up the entire workflow.
- The function has multiple reasons to change belonging to different responsibilities.

### 4.1. Split by Meaning, Not Line Count

For example, a refund-processing function might perform these steps:

1. Check transaction status.
2. Verify caller permissions.
3. Calculate refundable amount.
4. Send request to payment gateway.
5. Update status and record audit log.

If each step has its own rules, they can be extracted into meaningfully named functions. The high-level orchestrator will show processing order.

~~~typescript
async function refundOrder(order: Order, actor: User): Promise<RefundResult> {
  validateRefundEligibility(order);
  authorizeRefund(actor, order);

  const amount = calculateRefundableAmount(order);
  const paymentResult = await requestPaymentRefund(order, amount);

  await recordRefundOutcome(order, paymentResult);

  return paymentResult;
}
~~~

Extracted functions should represent meaningful concepts, not arbitrary slices of a long block.

### 4.2. Use Guard Clauses to Clarify Exclusion Conditions

When a function has many nested conditions, guard clauses can make the main flow easier to follow:

~~~typescript
function canApplyDiscount(order: Order, customer: Customer): boolean {
  if (order.status !== "DRAFT") return false;
  if (!customer.active) return false;
  if (order.total <= 0) return false;
  if (customer.discountBlocked) return false;

  return true;
}
~~~

This approach fits when conditions are independent reasons to reject. If conditions have priority ordering or require preserving a tree structure to reflect business rules, do not convert them merely to lower nesting.

### 4.3. Separate Computation from I/O

A function that computes while also calling networks, reading databases, and writing logs is often hard to test. Pure logic can be separated from I/O operations:

- Pure function takes data and returns results.
- Adapter performs external access.
- Orchestrator connects the two parts.

This separation allows testing logic across many inputs without infrastructure dependencies, while clarifying where external errors can occur.

### 4.4. Extract Business Branches into Strategies When There Are Multiple Stable Variants

If a workflow has multiple interchangeable algorithms or policies, strategy or polymorphism may fit. Each strategy holds one variant with a clear responsibility, while the orchestrator selects the strategy by context.

Do not use strategies for a few simple branches merely to reduce scores. Patterns add abstraction and navigation overhead; they are only useful when variants are genuinely independent or tend to evolve separately.

## 5. When Should a Function Keep Multiple Branches?

Multiple branches can be a direct, testable expression of a business rule. Splitting them out can sometimes force readers to open many files to understand the entire policy.

Keeping the current structure can make sense when:

- Branches are cases of the same decision.
- Conditions are clearly named and directly express business requirements.
- The function is reasonably sized and easy to read.
- Tests verify important cases.
- Branches rarely change and do not carry multiple side responsibilities.
- Splitting would create wrappers or helpers without distinct meaning.

For example, a function classifying order statuses using `switch` can be easier to read than many tiny functions corresponding to each status. If cases together form a single simple decision, keeping them in one clear `switch` is reasonable.

~~~typescript
function nextOrderStatus(event: OrderEvent): OrderStatus {
  switch (event.type) {
    case "PAYMENT_CONFIRMED":
      return "PAID";
    case "PAYMENT_FAILED":
      return "PAYMENT_FAILED";
    case "CANCEL_REQUESTED":
      return "CANCELLED";
    case "REFUND_COMPLETED":
      return "REFUNDED";
    default:
      return "PENDING";
  }
}
~~~

Branches need to be tested, yet do not necessarily need to be split into multiple functions when each case is a direct mapping.

## 6. Mechanical Splitting Can Make Design Worse

If the sole goal is driving complexity below a threshold, developers may split functions branch by branch or every few lines. The result is more functions without improved system understandability.

Signs of mechanical splitting:

- A new function contains only one statement delegating to a helper without adding meaning.
- Helper names repeat variable names or describe syntax instead of intent.
- Readers must open many functions to understand a simple condition.
- Helpers share extensive state or implicit dependencies.
- Control flow is scattered across many classes or files.
- The parent function becomes a list of calls lacking clear business structure.
- Parameter counts and data passed between helpers rise sharply.
- Tests must mock excessive internal functions just because structure was fragmented.

Bad example:

~~~typescript
function isActive(user: User): boolean {
  return checkActive(user);
}

function checkActive(user: User): boolean {
  return user.status === "ACTIVE";
}
~~~

If `checkActive` does not represent a reused concept or meaningful boundary, this helper only adds an indirection step. It does not meaningfully reduce the cost of understanding or change.

### 6.1. Complexity May Drop in One Function Yet Rise Elsewhere

When moving branches into helpers, the original function's score may fall. However, total workflow complexity does not necessarily drop. Readers still have to understand all helpers and relationships among them.

Therefore, inspect all of:

- Complexity of both the source function and newly created functions.
- Number of functions and each function's responsibility.
- Coupling and fan-out.
- Navigation depth when reading.
- Clarity of names and contracts.
- Testability at the appropriate level.

Do not optimize a local score while making overall structure harder to understand.

### 6.2. Premature Abstraction Also Creates Cost

Two pieces of logic that currently look alike may evolve in two different directions. If merged too early, the abstraction accumulates parameters, control flags, or special branches. One shared function can then become more complex than two independent ones.

Extract only when there is evidence that they represent the same concept or share the same reason to change. When unsure, keeping them separate and monitoring is reasonable.

## 7. End-to-End Example: Refund Eligibility Function

Suppose a system has a function deciding whether a refund request is eligible for processing. The original function combines order status, user permissions, deadline, amount, and dispute status.

~~~typescript
function canRefund(order: Order, user: User, now: Date): boolean {
  if (order.status === "PAID") {
    if (user.active) {
      if (user.roles.includes("SUPPORT") || user.roles.includes("ADMIN")) {
        if (now.getTime() <= order.refundDeadline.getTime()) {
          if (order.refundedAmount < order.total) {
            if (!order.disputed) {
              return true;
            }
          }
        }
      }
    }
  }

  return false;
}
~~~

The function has many nested conditions. Before refactoring, identify which rules the conditions correspond to and whether evaluation order affects behavior.

### 7.1. Clarifying Rules with Named Conditions

One improvement can be naming independent conditions:

~~~typescript
function canRefund(order: Order, user: User, now: Date): boolean {
  const isPaid = order.status === "PAID";
  const hasPermission =
    user.active &&
    (user.roles.includes("SUPPORT") || user.roles.includes("ADMIN"));
  const isWithinDeadline =
    now.getTime() <= order.refundDeadline.getTime();
  const hasRemainingAmount =
    order.refundedAmount < order.total;
  const hasNoDispute = !order.disputed;

  return (
    isPaid &&
    hasPermission &&
    isWithinDeadline &&
    hasRemainingAmount &&
    hasNoDispute
  );
}
~~~

Condition names help readers identify the rules. However, if conditions carry cost or side effects, computing all of them upfront can alter behavior relative to the short-circuiting of the original version. In this example, checks only read data; in real logic, order and side effects must be preserved.

### 7.2. Separating by Responsibility If Rules Need Independent Reuse or Testing

If refund permission is an independent policy, it can be extracted:

~~~typescript
function hasRefundPermission(user: User): boolean {
  return user.active &&
    (user.roles.includes("SUPPORT") || user.roles.includes("ADMIN"));
}

function isRefundWithinDeadline(order: Order, now: Date): boolean {
  return now.getTime() <= order.refundDeadline.getTime();
}

function hasRefundableBalance(order: Order): boolean {
  return order.refundedAmount < order.total;
}

function canRefund(order: Order, user: User, now: Date): boolean {
  if (order.status !== "PAID") return false;
  if (!hasRefundPermission(user)) return false;
  if (!isRefundWithinDeadline(order, now)) return false;
  if (!hasRefundableBalance(order)) return false;
  if (order.disputed) return false;

  return true;
}
~~~

Splitting makes sense if rules can be reused, tested independently, or changed separately. If they are only used once and variable names are already clear enough, the named-conditions version can be easier to read.

### 7.3. Verifying Behavior After Refactoring

Before modifying, ensure tests exist for:

- Unpaid order.
- Inactive user.
- User without suitable role.
- Request past deadline.
- Refunded amount equal to or exceeding total.
- Disputed order.
- Case meeting all conditions.

After refactoring, re-run tests to ensure outcomes remain unchanged. If the function uses the current time, pass the timestamp in instead of calling the system clock directly so tests remain repeatable.

This example shows that complexity thresholds should prompt questions about structure and evidence. A good result is clearer logic and clearer tests, not just a lower score.

## 8. Choosing Thresholds by Level and Responsibility

Teams can define separate thresholds for function, class, or module if metrics and tools support it. However, avoid applying the same number across different units.

### 8.1. Function or Method Level

This is usually the right level for detecting many branches and hard-to-read control flow. When a function exceeds a threshold, review branches, nesting, responsibilities, and tests.

### 8.2. Class Level

At the class level, total complexity can rise simply because the class has many methods. Inspect whether the class carries too many responsibilities, states, or dependencies. Total score alone is insufficient to conclude every method needs splitting.

### 8.3. Module or Project Level

Overall metrics are useful for dashboards and trends. However, a total can mask several hotspots. Inspect distribution by function, module, and business area instead of using only averages.

### 8.4. Distinguishing Thresholds by Language and Rule

If a project uses multiple languages, check how the analyzer computes metrics in each language. Separate quality profiles or custom rule settings may be needed. Do not assume complexity scores from two analyzers are directly comparable.

## 9. Establishing Thresholds from Baselines and Evidence

Do not pick a number merely because it is popular in an article or sample config. Build thresholds from project data.

A reference process:

1. **Identify the metric:** choose cyclomatic, cognitive, or the specific index the team wants to control.
2. **Identify the unit:** function, method, class, or module.
3. **Collect baseline:** run the analyzer on the main branch and verify code scope.
4. **Inspect distribution:** find typical values, extremes, and hotspots, not just the mean.
5. **Cross-check risk:** see whether complex functions sit on critical or frequently changing flows.
6. **Cross-check tests:** verify whether branches are protected and whether recurring defects exist.
7. **Pick warning level:** use to build review lists and backlogs.
8. **Pick New Code conditions:** prevent new edits from raising complexity unchecked.
9. **Pilot:** apply on a few projects or teams before expanding.
10. **Review:** tune based on defects, review time, developer feedback, and metric trends.

### 9.1. Inspect Distribution Instead of Looking Only at Averages

Suppose a project has 100 functions. Most functions have low complexity, yet three very high functions sit in the billing module. The project-wide average may still appear low.

If tracking only the average, the team will miss hotspots. Inspect:

- Highest-scoring functions.
- Count of functions exceeding thresholds.
- Upper percentiles of the distribution if the tool or reporting system supports them.
- Location of functions within business flows.
- Their change rate and defect history.

A useful dashboard should allow drilling down from overview to individual functions or rule issues.

### 9.2. Different Thresholds by Component Type

Different warning thresholds can be set for critical business modules, shared libraries, or UI code. However, differences must be justified by responsibility and risk, not because a team wants certain modules to pass gates more easily.

If a module has complex business rules modeled cleanly with a decision table, it may need representation and test review rather than forced branch reduction. If an orchestrator function has multiple independent responsibilities, separating by responsibility can be a real improvement.

### 9.3. Do Not Set Thresholds Too Low

Thresholds that are too low generate too many alerts for reasonable structures. When alerts are noisy, developers tend to ignore them or create exceptions. The metric loses value if it no longer distinguishes hotspots.

Use data to pick actionable warning levels and review the proportion of alerts confirmed as genuine issues.

### 9.4. Do Not Set Thresholds Too High

Thresholds that are too high miss functions that are already hard to read and test. If teams care only about extremes, many moderately complex functions sitting on high-risk flows go unexamined.

Thresholds should combine with risk and hotspot reviews, rather than acting merely as an arithmetic filter.

## 10. New Code, Legacy Code, and Quality Gates

For long-lived codebases, many high-complexity functions may already exist. Forcing every PR to lower the project's entire complexity can create excessive workload and block small changes due to unrelated technical debt.

One approach is tracking overall complexity for planning while controlling New Code:

- Do not add new functions exceeding agreed thresholds without review.
- Do not substantially increase complexity of modified functions without justification.
- For changes on hotspots, require appropriate tests and review.
- Document exceptions with rationale and an owner.
- Place old hotspots into the backlog ordered by risk.

### 10.1. New Code Gate

A quality gate can evaluate complexity on new code according to platform capabilities. Depending on the tool, conditions can apply to new issue counts, complexity scores, or rule violations.

Conceptual policy example:

~~~yaml
quality_gate:
  scope: new_code
  complexity:
    warning_threshold: 10
    review_required_above: 15
  exception:
    rationale_required: true
    owner_required: true
~~~

Values in the example only illustrate how a policy can be expressed, not general recommended thresholds. Tools may not directly support these fields; translate them into suitable rules, issue workflows, or check steps.

### 10.2. Handling Edits to a Legacy Function

When a developer touches an old function, the modified lines may fall under New Code relative to the baseline. If complexity increases, the team needs to inspect:

- Was a genuinely necessary business branch added?
- Can conditions be named for clarity?
- Should any responsibility be extracted?
- Do tests cover the new paths?
- Does the change increase coupling or scatter the flow?

Do not automatically force reducing the complexity of the entire function if that leads to out-of-scope refactoring with high risk. The hotspot can be logged and scheduled separately if it cannot be safely improved inside the PR.

### 10.3. Do Not Turn Metrics into Individual Targets

Do not use the number of functions below a threshold or reduced complexity points to rank developers. Such measurement can incentivize mechanical splitting, unnecessary helpers, or avoiding difficult logic.

Use metrics at the codebase, module, and PR levels to support review and system improvement. Quality evaluation must combine behavior, tests, maintainability, and operational outcomes.

## 11. Measuring Effectiveness After Refactoring

A good refactor improves understandability, testability, or modifiability while preserving desired behavior. Lower complexity is one piece of evidence, not a sufficient condition.

After refactoring, verify:

- Is behavior before and after preserved?
- Do new functions have clear names and responsibilities?
- Is the orchestration flow easier to follow?
- Did dependency counts or shared state increase?
- Are tests clearer and more stable?
- Can critical branches be tested independently?
- Did complexity decrease at the actual hotspot or merely move into helpers?
- Do reviewers have to trace fewer files?

### 11.1. Combining Metrics with Other Evidence

Track concurrently:

| Evidence | What You Want to Know |
|---|---|
| Per-function complexity | Did structural hotspots decrease? |
| Branch coverage | Are critical branches executed? |
| Test assertions | Do tests verify the right results? |
| Defects and regressions | Did the change reduce recurring bugs? |
| Review feedback | Do reviewers understand the flow faster? |
| Change frequency | Is the function easier to modify when new requirements arrive? |
| Coupling | Did refactoring create unwanted dependencies? |

A refactor might not lower complexity much yet significantly improve naming and responsibility boundaries. Conversely, a sharp score drop paired with harder-to-understand tests and proliferating helpers can indicate metric optimization rather than design improvement.

## 12. Common Mistakes When Setting Complexity Thresholds

1. **Using one threshold for every metric:** ignoring differences among cyclomatic, cognitive, and nesting.
2. **Comparing scores across different languages or tools:** definitions and calculations may be incompatible.
3. **Splitting functions by line count:** creating meaningless helpers.
4. **Extracting every branch into a function:** scattering the business flow.
5. **Looking only at total complexity:** missing hotspots in critical modules.
6. **Looking only at the highest-scoring function:** missing moderately scoring functions that change constantly.
7. **Using gates to block on every warning:** driving teams to game metrics and create exceptions.
8. **Skipping tests:** reducing complexity without verifying behavior.
9. **Refactoring abstractions too early:** merging rules that have different reasons to change.
10. **Treating low complexity as guaranteed maintainability:** ignoring naming, coupling, state, and responsibilities.
11. **Forcing legacy code to hit thresholds immediately:** creating massive work unaligned with risk.
12. **Failing to document exceptions:** making policy hard to explain and review.

## 13. Context-Based Policy Examples

The cases below illustrate how to choose actions; they do not prescribe fixed numeric thresholds for every project.

| Context | Complexity Signal | Appropriate Action |
|---|---|---|
| Billing function with many boundary branches | Cyclomatic rises and logic affects financial data | Review rules, add tests for each case, consider separating by business concepts |
| Data converter with many mappings | Long function, yet branches are explicit mappings | Consider configuration tables or mapping groups; do not turn each line into a helper |
| Function orchestrating multiple services | Moderate complexity, yet high fan-out and coupling | Review orchestration boundaries and dependencies |
| Parser handling many syntax kinds | Many branches are inherent to grammar | Use clear classification structures, test by token type; consider strategy if branches evolve independently |
| Old function rarely changed, well-tested | High complexity, yet current change risk is low | Monitor and schedule; do not refactor solely to hit a score |
| New function on authentication flow | Complexity rises quickly and tests miss branches | Require review, testing, and simplification before merge if risk is uncontrolled |

Thresholds and actions should be agreed upon in the quality profile, review guidelines, and exception process so developers know what is expected.

## 14. Checklist for Selecting Thresholds and Handling Complexity

When configuring rules or reviewing a function exceeding a threshold, check:

- [ ] Identified the exact metric: cyclomatic, cognitive, nesting, or size.
- [ ] Know the unit and how the tool computes it.
- [ ] Do not directly compare scores from incompatible tools or languages.
- [ ] Understood the function's responsibilities and business rules.
- [ ] Assessed the risk if a branch handles a case incorrectly.
- [ ] Checked change frequency and defect history.
- [ ] Checked whether existing tests cover critical paths.
- [ ] Able to name a distinct concept or responsibility before splitting.
- [ ] Splitting makes flow clearer and avoids creating unnecessary coupling.
- [ ] Do not split helpers merely to reduce scores or line counts.
- [ ] Checked complexity of both new functions and the caller.
- [ ] Distinguished New Code from legacy hotspots.
- [ ] Warning and blocking thresholds have clear associated actions.
- [ ] Exceptions have rationale, an owner, and a review date.
- [ ] After refactoring, tests and analysis are re-run on the exact revision.
- [ ] Effectiveness is evaluated alongside tests, reviews, and modifiability.

## Conclusion

Complexity thresholds need to reflect metric type, language, responsibility, risk, and testability of a component. Cyclomatic complexity helps examine control-path counts; cognitive complexity focuses on reading effort; nesting and function size provide complementary signals. When a function exceeds a threshold, teams should investigate branches, responsibilities, dependencies, and test evidence before deciding to refactor. Split only when doing so creates meaningful names, boundaries, or responsibilities; preserve structure when branches directly express an understandable rule. Quality profiles and quality gates should use thresholds to detect hotspots and control New Code, while legacy code improvements should be prioritized by risk. The goal is making code easier to understand, test, and change, not merely making a number smaller.
