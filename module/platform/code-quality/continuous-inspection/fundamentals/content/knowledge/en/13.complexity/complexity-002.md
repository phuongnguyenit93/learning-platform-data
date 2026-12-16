# Cognitive Complexity and Difficulties in Understanding Code

A piece of code can run correctly, have few lines, and still be very hard to understand. Readers have to trace multiple nested conditions, keep track of state across many steps, decode long boolean expressions, or jump continuously between functions to understand a single business decision. In such cases, the cost lies not only in writing the code but also in reviewing, testing, fixing bugs, and modifying the code later.

**Cognitive complexity** is a way to estimate how difficult it is to follow control flow and understand code structure. This metric complements cyclomatic complexity: cyclomatic complexity focuses on the number of independent paths to consider when testing, whereas cognitive complexity tries to reflect points that interrupt natural reading flow, especially nested structures.

In continuous inspection, cognitive complexity can help identify functions that need review or restructuring. However, it is a supporting signal, not an exact measurement of total human cognitive load. Naming, abstraction quality, domain knowledge, project conventions, and call context also heavily influence understandability.

## 1. What Does Cognitive Complexity Measure?

When reading linear code, a reader can follow statements from top to bottom. Each time a conditional branch, loop, exception handler, or unusual control flow is encountered, the reader must pause to determine which case is being handled. If those structures are nested, the reader must also keep the surrounding conditions in mind to understand the meaning of the current branch.

Cognitive complexity attempts to capture these interruptions. Factors that typically increase the metric include:

- Branching points in control flow, such as `if`, `else`, `switch`, loops, and `catch`.
- Nesting depth of control structures; the deeper a branch sits inside layers of conditions, the harder it is to follow.
- Sequences of logical operators that alternate between AND and OR, depending on how the tool detects them.
- Statements that alter normal reading flow such as `break`, `continue`, `goto`, or recursion in certain measurement models.

Details and exact calculations depend on the tool. Some tools publish their own algorithms, such as how points are added for control structures and nesting levels. Therefore, read the documentation of the scanner in use before comparing scores or setting thresholds.

### What Cognitive Complexity Is Not

- Not a line count of code.
- Not a count of functions or classes.
- Not the probability of a bug occurring.
- Not the number of tests that need to be written.
- Not an absolute judgment that a function exceeding a threshold is bad code.
- Does not fully measure algorithm difficulty, domain knowledge, or naming quality.

A function with low cognitive complexity can still be hard to understand if variable names are ambiguous, abstractions hide behavior, or the algorithm uses unexplained specialized concepts. Conversely, a function with a high score may express a complex business rule while still being very clearly named and structured. Always examine the metric alongside code review.

## 2. Distinguishing Cognitive Complexity and Cyclomatic Complexity

The two metrics both relate to control structure, but they answer different questions.

| Aspect | Cyclomatic complexity | Cognitive complexity |
| --- | --- | --- |
| Focus | Number of independent paths in the control flow graph. | Degree of reading-flow interruption and difficulty following structure. |
| Intended use | Helps estimate the number of paths needing testing and identify functions with many branches. | Identifies code with hard-to-read structure, especially due to nested conditions and complex control flow. |
| Conditional branches | Typically increases the number of paths. | Increases the score according to tool rules; deep nesting typically adds extra cognitive load. |
| Nested structures | May not fully reflect unreadability caused by nesting depth. | Nesting depth is typically penalized additionally. |
| Function calls | Does not automatically increase the path count of the function under inspection. | Typically does not add points merely for a function call; good abstractions can help readers understand at a higher level. |
| Interpretation | Useful for test structuring. | Useful for reviewing readability and maintainability. |

For example, a function with many sequential `if` branches may have high cyclomatic complexity yet remain easy to follow because each condition is independent. A function with few branches nested across many layers may not have excessively high cyclomatic complexity yet still be hard to read because many surrounding conditions must be kept in mind.

Do not completely replace one metric with the other. Both can be used to observe two aspects: test-path complexity and code-tracking difficulty.

## 3. Factors That Increase Cognitive Load

### 3.1. Nested Conditions

Each nesting layer forces the reader to hold additional context. When a branch lies inside multiple conditions, one must understand all outer conditions before knowing when the current block executes.

Example:

~~~java
if (customer != null) {
    if (customer.isActive()) {
        if (customer.hasCredit()) {
            if (order != null && order.isValid()) {
                approve(order);
            }
        }
    }
}
~~~

To understand when `approve(order)` is called, the reader must hold multiple conditions at once. Guard clauses can flatten the main flow:

~~~java
if (customer == null) return;
if (!customer.isActive()) return;
if (!customer.hasCredit()) return;
if (order == null || !order.isValid()) return;

approve(order);
~~~

Both snippets illustrate the same conditional direction, but the second version surfaces invalid cases early. Readers can see the conditions required to continue processing right at the start of the function.

Guard clauses are not always appropriate. If each branch requires different cleanup, logging, or state transitions, early returns can scatter logic. Ensure resources are released and all postconditions still hold.

### 3.2. Long Boolean Expressions

A condition containing many AND/OR operators, negations, and function calls can be hard to read, especially when parentheses or descriptive variable names are missing.

~~~java
if (user != null && user.isEnabled() && (isAdmin(user) || (hasRole(user, "EDITOR") && !isSuspended(user)))) {
    publish();
}
~~~

A name can be given to the business rule:

~~~java
boolean canPublish =
    user != null
    && user.isEnabled()
    && (isAdmin(user) || hasEditorRole(user))
    && !isSuspended(user);

if (canPublish) {
    publish();
}
~~~

Extracting a condition only helps when the new name accurately expresses meaning and does not hide side effects. If `isAdmin`, `hasEditorRole`, or `isSuspended` can mutate state, make network calls, or access data, the reader still needs to know that. Predicates should have predictable behavior and clear names.

### 3.3. Many Branches and Many Exception Cases

A function handling multiple states may contain many `if/else`, `switch`, `catch`, or special cases. If those branches interact with each other, the reader must remember prior conditions and the impact of each branch on state.

Instead of letting one function validate input, compute values, persist data, and send notifications, consider whether it can be divided by clear business responsibilities. Each small function should have a name describing a meaningful action or decision.

### 3.4. Abrupt Control-Flow Changes

`break`, `continue`, mid-loop `return`, jump labels, or recursion can force the reader to search for continuation points and termination conditions. These constructs are not inherently wrong; they become hard to understand when overused or lacking names and structure that help readers predict behavior.

For instance, multiple `continue` statements inside a loop can obscure record-filtering conditions. This can be improved by extracting a filter predicate or using a clearer processing structure, provided processing order and side effects are preserved.

### 3.5. State Changing Across Many Steps

A function may have few branches yet still be hard to understand if a state variable is updated multiple times, values depend on call order, or a single boolean flag represents multiple meanings. The reader must remember the history of changes to know the current state.

Prefer immutable variables when appropriate, represent state using explicit types, and reduce the number of places where the same value can be updated. For multi-state workflows, modeling states and transitions can be easier to understand than a collection of disconnected booleans.

## 4. Side-by-Side Example: Same Behavior, Different Readability

Suppose a system calculates shipping fees based on customer status, region, and order weight.

### Deeply Nested Version

~~~java
Money shippingFee(Order order, Customer customer) {
    if (order != null) {
        if (customer != null) {
            if (customer.isActive()) {
                if (order.getWeight() <= 5) {
                    if (customer.isPremium()) {
                        return Money.zero();
                    } else {
                        if (order.isRemoteArea()) {
                            return Money.of(8);
                        } else {
                            return Money.of(4);
                        }
                    }
                } else {
                    if (order.isRemoteArea()) {
                        return Money.of(15);
                    } else {
                        return Money.of(10);
                    }
                }
            }
        }
    }
    return Money.of(20);
}
~~~

The reader must trace multiple layers of conditions to know which case returns which fee. The code also repeats the remote-area condition and has many deeply nested return points.

### Version Clarifying the Main Flow

~~~java
Money shippingFee(Order order, Customer customer) {
    if (order == null || customer == null || !customer.isActive()) {
        return Money.of(20);
    }

    if (customer.isPremium() && order.getWeight() <= 5) {
        return Money.zero();
    }

    return standardShippingFee(order);
}

Money standardShippingFee(Order order) {
    if (order.isRemoteArea()) {
        return order.getWeight() <= 5
            ? Money.of(8)
            : Money.of(15);
    }

    return order.getWeight() <= 5
        ? Money.of(4)
        : Money.of(10);
}
~~~

The second version moves invalid conditions to the top, names the standard fee calculation, and clarifies the free-shipping case. It reduces nesting depth and groups logic by business meaning.

This example illustrates structure. Before applying a refactor in a project, confirm whether null cases, inactive customers, boundary weights, and remote areas match the current policy. Do not use lowering a complexity score as an excuse to change business outcomes.

## 5. How to Read a Cognitive Complexity Finding

Scanners typically attach a finding to a function or method whose cognitive complexity score exceeds a configured threshold. When receiving an alert, do not look only at the number. Examine which constructs contribute the most and why a reader has to hold so much context.

A review workflow:

1. Open the exact revision and flagged method.
2. Check the metric definition and threshold of the scanner being used.
3. Identify the points that add to the score: branches, loops, `catch`, logical chains, or nesting depth.
4. Read function names, variable names, data structures, and related calls to understand the business meaning.
5. Determine whether the complexity comes from genuinely necessary logic or from code organization.
6. Choose a small change that makes the reading flow clearer while preserving behavior.
7. Run regression tests and re-analyze to confirm both behavior and metrics.

If a method has many valid business branches, splitting along clearly named concepts may help. If a method is long only because of one boolean expression, naming a predicate may suffice. If loops and branches represent a multi-state workflow, consider modeling a state transition.

### Do Not Look Only at the Threshold

A cognitive complexity threshold is a project convention or default tool rule, not a universal boundary between good and bad code. A method below the threshold can still be hard to understand; a method slightly above the threshold might be the clearest way to express a business rule.

Prioritize findings with deep nesting, many interacting states, many side effects, or in areas that change frequently. The metric helps select where to review, while refactoring decisions rely on context.

## 6. Techniques to Reduce Cognitive Load When Refactoring

### 6.1. Use Guard Clauses for Exclusion Conditions

Moving invalid or unnecessary-to-process cases to the top of the function keeps the main flow less nested. This is especially useful when multiple conditions merely exist to stop early.

Before using them, check evaluation order and side effects. If a later condition depends on an earlier condition to avoid null or avoid calling a service, preserve that order.

### 6.2. Extract Functions by Meaning, Not by Line Count

A well-named small function can hide unnecessary implementation details at the call site. Extract along a meaningful business decision, rule, or action.

A function name should answer "what is being decided?" or "what action is being performed?". Avoid generic names like `processPart`, `handleData`, or `doCheck` if they do not convey intent.

Do not extract functions solely to lower a score. If readers must jump across too many one-line functions with vague names, total cognitive load can increase.

### 6.3. Name Conditions and Concepts

Long expressions can be extracted into predicates or boolean variables with names describing the rule. Names should use the language of the business domain, such as `canRefund`, `isEligibleForDiscount`, or `requiresManualReview`.

Do not pick names that merely repeat syntax like `condition1` or `checkResult`. A good name lets readers understand the meaning without re-decoding the expression.

### 6.4. Reduce Mutable State

Limit variables updated across multiple branches. Use explicit return values, data types representing states, and functions with minimal side effects when appropriate. If state is part of a business workflow, represent valid states and transitions instead of using multiple unrelated flags.

### 6.5. Clarify Conditions and Processing Order

Break complex expressions into named steps. Use parentheses when combining AND/OR to express intent. For long `switch` or `if/else` chains, group cases by shared rules and handle the default case explicitly.

### 6.6. Use Abstraction at the Right Level

Good abstraction helps readers understand at a high level before needing details. However, over-abstraction can introduce excessive indirection layers, unnecessary interfaces, or names that do not reflect behavior.

Before extracting an abstraction, ask:

- Is there an independent business concept or responsibility?
- Do the grouped parts share the same reason to change?
- Does the abstraction's name express its behavior?
- Do readers have to trace through too many layers to understand the flow?
- Does the abstraction hide potential side effects or errors?

## 7. Cognitive Complexity in Review and Continuous Inspection

In a continuous inspection workflow, cognitive complexity is typically computed per method or function and displayed as a code smell or metric. Teams can use it to:

- Detect new functions with hard-to-follow structures.
- Prioritize reviews for deeply nested or multi-branch code.
- Track complexity trends by module.
- Include conditions on new code in the quality gate.
- Identify legacy areas needing planned improvement.

### 7.1. Using It on New Code

For pull requests, focus on new functions or modified portions as supported by the tool. If a new function exceeds the threshold, reviewers can ask to clarify conditions, separate responsibilities, or add tests for branches.

Do not block a pull request solely over a number if the team has not agreed on calculation rules, thresholds, and exceptions. Pilot on representative code, examine false positives, and determine suitable thresholds before turning it into a required check.

### 7.2. Using It on Legacy Code

Long-lived codebases may have many complex functions. It is not necessary to fix all of them before continuing development. Build a backlog by module, impact level, change frequency, and testability. When touching an old function, consider improving the relevant part if the scope is safe.

### 7.3. Tracking Trends

To compare over time, keep the same metric definition, scanner version, source scope, and baseline. You can track:

- Number of functions exceeding the threshold.
- High percentiles of cognitive complexity by module.
- New findings in pull requests.
- Number of findings resolved.
- Modules with high change frequency and high bug counts.

If you upgrade the scanner or change rules, metrics may shift even if the source code has not changed. Record the transition point and avoid interpreting that delta as pure quality improvement or degradation.

## 8. Relationship with Testing

Cognitive complexity does not directly tell you how many tests to write. However, complex control structures often create many scenarios to verify and make tests hard to organize.

Cyclomatic complexity is usually more directly related to the number of independent paths to consider when testing. Cognitive complexity helps identify whether those paths are hard to follow and understand.

When refactoring a complex function:

1. Read existing tests and identify the protected behaviors.
2. Add tests for missing boundary cases or important branches.
3. Refactor in small steps without changing observable results.
4. Re-run tests after each meaningful change.
5. Check coverage and complexity over the same scope.

High coverage does not prove logic has been verified properly. Tests need assertions reflecting business outcomes, errors, and important side effects.

## 9. Example: Order State Processing

An order-processing function might need to check the current state, caller permissions, payment status, inventory, and delivery requirements. If all of this is placed in one method with multiple layers of `if/else`, readers must remember many conditions simultaneously.

One possible organization could be:

~~~text
processOrder(order, actor)
    |
    +--> validateRequest(order)
    |
    +--> authorize(actor, order)
    |
    +--> evaluateOrderState(order)
    |
    +--> reserveInventory(order)
    |
    +--> confirmPayment(order)
    |
    +--> scheduleDelivery(order)
~~~

Each step represents a named responsibility. The orchestrating function shows the business sequence; child functions contain the conditional details of each part.

However, it is necessary to clearly specify whether steps are retryable, which operations have side effects, how to roll back when payment fails, and the order state after each error. Extracting functions does not by itself solve transactional consistency. If a workflow has many states and transitions, it can be modeled with a state machine to clarify valid states and transition events.

## 10. Mistakes When Reducing Cognitive Complexity

**Splitting functions only to lower the score:** many small functions with unclear names force readers to switch context constantly. Split by meaning and responsibility.

**Restructuring without preserving behavior:** guard clauses or reordering conditions can cause side effects to run differently. Check evaluation order and regression tests.

**Cramming all conditions into one long boolean:** nesting points may drop, but the expression remains hard to understand. Name predicates and split by business concepts.

**Overusing polymorphism or abstraction:** too many indirection layers can make execution flow hard to trace. Only create abstractions when genuine responsibility boundaries exist.

**Optimizing to scanner thresholds:** a function just below the threshold is not automatically readable. Examine structure, naming, side effects, and maintainability.

**Confusing cognitive complexity with cyclomatic complexity:** the two metrics have different goals. Use the right metric for the question being answered.

**Ignoring state and side effects:** a function with few branches can still be hard to understand if it mutates many states. Examine the full data lifecycle and interactions.

**Having no tests before refactoring:** changing structure can accidentally alter behavior. Establish test evidence before and during edits.

## 11. Cognitive Complexity Review Checklist

- [ ] Can the function's purpose be understood from its name and signature?
- [ ] Can nested conditions be safely flattened with guard clauses?
- [ ] Can boolean expressions be named or split into meaningful predicates?
- [ ] Are there multiple unrelated business responsibilities in the same function?
- [ ] Do readers have to keep track of too many mutating states?
- [ ] Do `break`, `continue`, `return`, or exception branches make the flow hard to follow?
- [ ] Do function calls and abstractions have clear names and predictable side effects?
- [ ] Can cases be grouped by business rules without adding extra indirection layers?
- [ ] Do existing tests protect behavior and edge cases before refactoring?
- [ ] Are cognitive complexity and cyclomatic complexity interpreted for their proper purposes?
- [ ] Are scanner thresholds and rule versions recorded when used in CI?
- [ ] Are findings addressed based on context rather than merely optimizing scores?

Cognitive complexity helps teams see structures that may take readers significant effort to understand. When combining the metric with reviews, meaningful naming, regression tests, and domain understanding, teams can choose the right places to refactor, keep new code readable, and gradually reduce the maintenance cost of the codebase.
