# Distinguishing Identical Lines, Identical Tokens, and Identical Business Meaning

When evaluating duplication (repeated code), it is necessary to distinguish three levels of similarity: identical lines of text, identical token sequences, and code segments that implement the same business meaning. These three levels are related but not identical. Two code segments may look alike while serving two different rules; conversely, two code segments may be written very differently while still performing the same calculation or business decision.

Distinguishing them properly helps the team read quality analysis tool warnings more accurately and decide when to refactor. If the team only looks at the duplication percentage, it may merge code segments that should not be merged or overlook duplicated business rules that do not share many identical lines. In the evaluation process at commit, pull request (PR), and CI, duplication metrics must be examined alongside coverage, complexity, warnings, and change context.

## 1. Three different questions when talking about duplicated code

When two similar code segments are detected, separate the inquiry into three layers:

1. **Is the text identical?** Do the lines have the same characters, statements, and order, or are they only partially similar?
2. **Is the token structure identical?** After ignoring whitespace, formatting, or normalizing variable names, do the two code segments still share the same sequence of syntactic elements?
3. **Is the business meaning identical?** Do the two code segments implement the same rule, the same decision, or the same data transformation?

The first two layers mainly concern code form and structure. The third layer concerns intent and behavior. Duplication detection tools generally perform better on line-based or token-based patterns; determining whether two code segments share the same business meaning usually requires understanding the domain, inputs, conditions, and effects.

| Similarity level | Object compared | How can it be identified? | Key question |
|---|---|---|---|
| Identical lines | Text of code lines | Line comparison after some normalization steps | Are the lines actually identical in content? |
| Identical tokens | Token sequence and syntactic structure | Lexical or syntactic analysis, possibly normalizing identifiers | Does the structural pattern repeat even if variable names or formatting differ? |
| Identical business meaning | Behavior, rules, and purpose of the code | Context analysis, testing, contracts, and business review | Do the two segments share the same reason to exist and need to change together? |

No single level of similarity automatically proves that extraction into a shared function or module is needed. The reuse decision also depends on responsibilities, module boundaries, and each code segment's reason to change.

## 2. Identical lines: text-level duplication

At the simplest level, two code segments have identical lines when their text matches completely or nearly completely under the selected comparison rules. Example:

```java
if (order == null) {
    throw new IllegalArgumentException("order is required");
}

if (order == null) {
    throw new IllegalArgumentException("order is required");
}
```

The two blocks above have identical lines. If the same input check condition is copied in multiple places, changing error handling or the message may require updating multiple locations.

However, text comparison is very sensitive to how code is written. The following two segments may behave similarly without being line-by-line identical:

```java
if (order == null) {
    throw new IllegalArgumentException("order is required");
}
```

```java
if (null == order) throw new IllegalArgumentException("order is required");
```

Differences in formatting or expression order can change line comparison results, even though the meaning of the check remains the same in this language. Therefore, tools often need normalization or token-based comparison to detect cases that are not exact text matches.

### When identical lines are not a refactoring issue

Some repeated lines are natural and do not represent the same business rule:

- Field declarations in DTOs that share a similar structure but represent different objects.
- Input data setup steps in tests, where repetition keeps each test case independent and easy to read.
- Auto-generated code from schemas or client generation tools.
- Configuration commands or declarations required by a framework.

For example, `customerId` in `CustomerRequest` and `supplierId` in `SupplierRequest` may be declared using very similar lines. Having the same data type does not mean the two concepts should be merged into one business object. You must examine the data's role and rules before taking action.

## 3. Identical tokens: code structure-level duplication

Tokens are syntactic units recognized by a lexical analyzer, such as keywords, identifiers, operators, delimiters, strings, and literals. Token comparison helps identify code segments with the same structure even when whitespace, line breaks, or some variable names differ.

For example, the following two methods have different variable and parameter names but share the same structure:

```java
public Money calculateShipping(Order order) {
    if (order.subtotal().isAtLeast(freeThreshold)) {
        return Money.zero(order.currency());
    }
    return order.shippingZone().baseFee();
}
```

```java
public Money calculateHandling(Parcel parcel) {
    if (parcel.value().isAtLeast(freeHandlingLimit)) {
        return Money.zero(parcel.currency());
    }
    return parcel.route().handlingFee();
}
```

After normalizing identifier names, the tool can recognize a similar conditional pattern and return structure. This is a signal to review, but it is not enough to conclude that the two methods implement the same rule. One method calculates shipping fees while the other calculates handling fees; free thresholds, data sources, and policies may change independently.

### What can token normalization include?

Depending on the tool and language, the comparison step may:

- Ignore whitespace, line breaks, and some comments.
- Normalize variable names, parameter names, or function names to a common symbol.
- Normalize literals or certain values to recognize structural patterns.
- Compare token sequences or syntax trees instead of individual lines of text.
- Report only blocks that exceed a minimum line or token threshold.

Stronger normalization steps increase the likelihood of finding similar patterns, but also increase the risk of flagging segments that share form while differing in meaning. Therefore, results depend on rules, thresholds, file types, languages, and exclusion policies in the quality profile.

### Common clone classification

In code analysis research and tools, clone forms are often described in four groups. Exact naming and implementation may vary between tools, but the following classification helps interpret results:

| Group | Characteristics | Example changes between two segments |
|---|---|---|
| Type 1 — exact clones | Identical code content, possibly ignoring formatting and comment differences | Only whitespace or line breaks changed |
| Type 2 — structural clones | Identical token structure after normalization | Renamed variables, parameters, or some literals |
| Type 3 — near-miss clones | Share most of the structure, with some statements added, removed, or modified | Added a condition, changed a statement, or partially reordered |
| Type 4 — behaviorally equivalent clones | Structure may differ, but perform equivalent behavior | Different algorithm or expression producing the same result |

Most line-based or token-based duplication detectors focus on Type 1, Type 2, and parts of Type 3. Type 4 is harder to detect because it requires inferring behavior in context; do not assume token duplication reports cover business-equivalent code segments.

## 4. Identical business meaning: rule or behavior duplication

Two code segments have the same business meaning when they execute the same rule or decision in the same context, even if written differently. This is an important layer when searching for technical debt because copying a rule can cause different places to drift out of sync later.

For example, two APIs both apply a free-shipping rule for orders meeting a threshold. One API writes the condition directly, while the other calls a helper function:

```java
if (order.total().compareTo(freeShippingThreshold) >= 0) {
    fee = Money.zero(order.currency());
}
```

```java
fee = isEligibleForFreeShipping(order)
    ? Money.zero(order.currency())
    : calculateBaseFee(order);
```

If `isEligibleForFreeShipping` checks the exact same threshold and business conditions, both places depend on the same rule. If the rule is copied across multiple components, when the policy changes the team must find and update every location. Missing one place can cause the two APIs to return different results.

Conversely, two segments with identical tokens do not necessarily share the same business meaning. For example, one segment comparing a threshold for free shipping and another comparing a credit limit may share the same form while having different owners, data, and reasons to change.

### How to verify business meaning

When suspecting two code segments implement the same rule, verify:

1. **Inputs:** do the two segments receive the same type of data or different business concepts?
2. **Conditions:** do they check the same rules, thresholds, statuses, and exceptions?
3. **Outputs and effects:** do the returned values or state changes have the same meaning?
4. **Boundaries:** do they belong to the same business domain or the same responsible component?
5. **Reason to change:** when the rule changes, do both code segments need to be updated together?
6. **Testing:** do existing tests confirm edge cases and behavioral equivalence?

If the two segments share the same purpose and the same reason to change, a shared abstraction can reduce the risk of rule drift. If they are only syntactically similar with independent reasons to change, keeping them separate can make business boundaries clearer.

## 5. Comparing the three similarity levels through examples

Suppose a system has two code segments that validate conditions before allowing an operation. We can observe them across three layers:

| Observation | Identical lines | Identical tokens | Identical business meaning |
|---|---|---|---|
| Formatting changes | May break line matching | Usually still recognized after ignoring formatting | Does not change meaning |
| Variable renaming | Text is no longer completely identical | May still match after normalizing identifiers | Must check whether the new variable represents the same concept |
| Changing a few statements | Line blocks may differ significantly | May only match partially | May still follow the same rule if behavior is equivalent |
| Written with different structure | Hard to detect by line comparison | May no longer match tokens | May still implement the same business rule |
| Same syntactic pattern but different domain | May duplicate many lines | May duplicate many tokens | Not necessarily the same meaning or reason to change |

A small example of two equivalent ways of writing in the same context:

```java
if (isEligible) {
    return true;
}
return false;
```

```java
return isEligible;
```

The two segments differ in structure and line count but return the same boolean value if `isEligible` is the same condition. This is simple behavioral equivalence, not necessarily a duplication issue needing action. If the `isEligible` condition itself is re-implemented repeatedly across modules, the inner rule is what needs investigation.

Another example is two segments both containing a loop and an `if` statement, where one filters overdue orders and the other filters locked accounts. Similar tokens may simply reflect a common processing pattern, not proof that they should share a function. Splitting or merging based solely on syntactic shape easily creates abstractions with the wrong boundaries.

## 6. What does a duplication detection tool see?

Code quality analysis tools typically scan source files, apply clone detection rules, and report blocks considered duplicated. Results may depend on:

- The programming language and corresponding analyzer.
- Minimum number of lines or tokens for a block to count as duplication.
- Normalization of whitespace, comments, identifiers, and literals.
- File types analyzed and excluded paths.
- How clone blocks are grouped, and how duplicated lines and duplication percentage are calculated.
- Scanner version, analyzer version, and quality profile configuration.

Therefore, do not assume every tool uses the same algorithm or thresholds. When reading a report, inspect the project's tool documentation and configuration to understand precisely what the metric measures.

### Reading the duplication rate

Some tools report the ratio of duplicated lines to total analyzed lines. This can be conceptualized with a general formula:

\[
\text{Duplication rate} = \frac{\text{Lines counted as duplicated}}{\text{Total lines in measurement scope}} \times 100\%
\]

This is only a general interpretation. Exact calculations, denominators, grouping rules, and handling of excluded files depend on the tool. Use the definition in your project's report when comparing or setting quality gates.

The overall rate can mask local issues. An important module with extensive duplicated logic can be diluted by a large repository with many files having zero duplication. Therefore, also inspect the duplicated block locations, occurrence counts, module scope, and rule criticality.

### Detection thresholds and false positives

Minimum thresholds help ignore very short, common segments, such as a declaration line or mandatory syntactic pattern. However:

- A threshold that is too low can generate many low-value warnings.
- A threshold that is too high can miss rules copied in short blocks.
- Overly aggressive normalization can group segments that share structure but differ in purpose.
- Overly broad file exclusions can hide problems in code directly maintained by the team.

False positives must be verified using context and configuration policy. If a file type genuinely falls outside the evaluation scope, document the exclusion reason and maintain a consistent policy. Do not exclude files just to make the rate look better.

## 7. Deciding when to merge duplicated code

Detecting duplication is the first step to investigate, not a command to refactor automatically. Before extracting into a shared function, class, or module, consider:

| Situation | Typically appropriate handling | Reason |
|---|---|---|
| Same business rule, same reason to change | Consider extracting shared logic | Reduces the risk of missing an update in one place |
| Same structure, different rules and owners | Keep separate or share only truly common technical parts | Avoids coupling independent business domains |
| Auto-generated code | Manage generation source and appropriate exclusion policy | Editing generated files may be overwritten on the next generation |
| Repeated test patterns that keep tests independent and readable | Extract fixtures/helpers only when it improves comprehension | Avoids making tests interdependent or obscuring test intent |
| Short, common, rarely changing repeated segment | May keep as-is | Abstraction cost may exceed benefit |
| Same rule, but each place has separate exceptions | Clarify the shared rule and extension points before merging | Avoids creating a shared function with many parameters and confusing branches |

### Signs you should create a shared component

- The rule has a stable business definition needed in multiple places.
- Copies usually must be edited simultaneously when the policy changes.
- The shared component can be placed in a module that consumers logically depend on.
- The component's name and interface can express meaning clearly without many control flags.
- Independent tests can be written for shared behavior and exception cases.

### Signs you should keep code segments separate

- The two segments are only syntactically similar but represent different concepts.
- They change for different business reasons or belong to different responsible teams.
- The shared component would need many parameters, flags, or callbacks to distinguish behavior.
- Merging creates dependencies between modules that ought to change independently.
- The abstraction makes the business flow harder for readers to understand than the current code.

The goal is to reduce repetition of the same rule and preserve meaningful boundaries. Fewer lines or a lower duplication rate are only side effects; they do not by themselves prove a better design.

## 8. Practical example: two shipping-fee calculation APIs

Suppose two APIs both calculate shipping fees based on total order value and delivery zone. Initially, both APIs independently implement the free-shipping condition. When the free threshold changes, one API is updated while the other still uses the old threshold.

This is duplication at the business rule level. A tool may detect similar tokens or code blocks, but reviewers must verify whether the two APIs share the same policy, order types, and exception handling.

If they genuinely apply one policy, the team can place the rule into a dedicated component:

```java
public final class ShippingFeePolicy {
    private final Money freeShippingThreshold;

    public ShippingFeePolicy(Money freeShippingThreshold) {
        this.freeShippingThreshold = freeShippingThreshold;
    }

    public boolean isFreeShipping(Order order) {
        return order.subtotal().isAtLeast(freeShippingThreshold)
            && order.address().isServiceable();
    }
}
```

Both APIs can use this policy to decide the free-shipping condition. The example only illustrates structure; types `Money`, `Order`, and zone rules must be defined according to the application's business domain.

Before merging, check whether the two APIs differ by order type, zone, discount code, customer type, or policy effective time. If real differences exist, the shared policy must express those rules explicitly, or the logic should remain separate.

After refactoring, the team should:

1. Write tests for orders below, at, and above the threshold.
2. Check unsupported addresses and business exceptions.
3. Verify that both APIs use the right policy and no old copies remain.
4. Run regression tests and inspect coverage of the new branches.
5. Re-read duplication and complexity to see if duplication truly decreased and the shared component remains easy to understand.
6. Review API contract changes, data impacts, and effects on consuming flows.

If the duplication metric decreases while the new policy has confusing branches and parameters, the team should re-evaluate abstraction quality rather than treating the refactoring as a success based solely on numbers.

## 9. Monitoring duplication in commits, PRs, and CI

To continuously control duplication, the team can apply the following process:

1. **At commit:** run fast checks if supported by tools, helping the author spot new code with repeated structure.
2. **In PRs:** inspect newly duplicated blocks, compare locations, understand the business rule, and decide whether refactoring is needed.
3. **In CI:** run the agreed scanner version and quality profile; store results tied to the commit SHA.
4. **At the quality gate:** set conditions on new-code duplication or cap increases per project policy.
5. **After merging:** monitor trends by module and review configuration changes before concluding whether rates are rising or falling.

Focusing on new code helps the team prevent duplication from growing without having to resolve all legacy technical debt at once. However, if a new change touches a high-risk legacy rule, the team should inspect related copies to avoid continuing to maintain multiple sources of truth.

### Reading results in context

| Observed result | Interpretation | Next action |
|---|---|---|
| Duplication increases on new code | The PR may have introduced additional similar blocks | Inspect locations, clone type, and business meaning |
| Duplication decreases after refactoring | Copies may have been removed or measurement scope changed | Verify behavior, tests, and exclusion settings |
| Many identical tokens across different modules | May be a common syntactic pattern or the same rule copied | Verify owners and reasons to change |
| No duplication warning, yet the same rule appears in multiple places | The tool may not recognize behavioral similarity | Perform business review and manual inspection |
| Low project-wide rate, yet one sensitive module has many clones | Overall metric masks local risk | Inspect by module and prioritize by impact |

Quality gates should support improvement habits, not replace reviews. Specific thresholds must be chosen based on baseline, project type, language characteristics, and testing capability. When changing rules, thresholds, or exclusion policies, document them so results across runs remain properly comparable.

## 10. Checklist for reviewing a duplication warning

- [ ] Identify whether the tool is comparing lines, tokens, or another structural representation.
- [ ] Check the active rules, minimum thresholds, and exclusion policies.
- [ ] Read all reported blocks in full within their file and module context.
- [ ] Distinguish syntactic similarity from truly identical business rules.
- [ ] Verify inputs, conditions, outputs, and exception cases.
- [ ] Determine whether the code segments share the same reason to change and can be reasonably shared.
- [ ] Consider the abstraction's impact on dependencies, complexity, and readability.
- [ ] Add or update tests to protect behavior before refactoring.
- [ ] Check duplication, coverage, complexity, and quality gate after changes.
- [ ] Document the reason for keeping as-is, refactoring, or accepting an exception if needed.

Distinguishing identical lines, identical tokens, and identical business meaning helps the team properly understand what the tool is warning about. Lines and tokens are evidence of formal similarity; business meaning must be verified through context, behavior, and reasons to change. Combining all three perspectives with testing and review enables the team to reduce risky repetition while preserving clear module boundaries and long-term maintainability.
