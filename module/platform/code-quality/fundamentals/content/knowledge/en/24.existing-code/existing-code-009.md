# Making Local Improvements While Performing Necessary Changes

A team is tasked with adding a remote-area delivery surcharge to a fee-calculation class that has existed for many years. While making the edit, the developer notices the fee rates are hardcoded directly in expressions and variable names do not clearly express intent. They could spend a few extra minutes naming constants and extracting the standard fee calculation into a clearly named step. Or they could use the occasion to rewrite all of checkout, reorganize packages, swap frameworks, and move every related class.

Both choices start from the same request, yet their scopes and risks differ vastly. **Making local improvements while performing necessary changes** means raising quality right in the code area being touched, within a scope small enough to understand, verify, and review.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Existing Code** chapter, a key skill is working safely with a codebase that already has history, callers, data, and conventions. Redesigning from scratch is rarely an option; we usually have to improve incrementally as product needs require touching the code.

This lesson explains how to select worthwhile improvements, preserve out-of-scope behavior, use tests as an anchor, and avoid turning a small change into an uncontrolled refactoring project.

## 1. What Is a Local Improvement?

A **local improvement** is an intentional change aimed at making the code currently being modified easier to understand, more reliable, or easier to change, while keeping scope and impact verifiable.

Examples:

- Naming business values currently written inline inside expressions.
- Extracting a hard-to-read conditional block into an intention-revealing method.
- Adding tests for boundary cases right in the area under change.
- Removing a duplicated piece of logic after confirming the flows truly share the same contract.
- Clarifying resource handling inside the exact method being edited.
- Updating comments or Javadoc rendered obsolete by the current change.
- Placing a direct dependency behind a small interface when doing so directly solves a difficulty of the change.

A local improvement does not have to be big to be valuable. Sometimes a clear variable name or a single boundary test makes the next edit noticeably safer.

### The Principle of "Leaving Code Better Than You Found It"

A familiar phrasing is the **Boy Scout Rule**: when touching an area of code, try to leave it slightly cleaner than when you started. This rule encourages continuous improvement instead of waiting for a massive cleanup project.

However, applying it well requires three constraints:

1. **Relevant:** the improvement ties to the area under change or directly lowers the risk of the current request.
2. **Verifiable:** you know which behaviors must stay unchanged, which tests protect them, and which diff lines express the change.
3. **Right-sized:** the benefit clearly outweighs added review, testing, and coordination costs.

The Boy Scout Rule is not an invitation to fix everything visible across the repository. If every PR spills into unrelated modules, reviewing becomes hard and pinpointing failure causes gets difficult.

## 2. Why Improve While Touching the Code?

Code currently being modified is already loaded into the developer's and reviewer's working context. They are reading callers, understanding rules, running tests, and inspecting related data. This is a favorable moment for a small, related improvement.

Benefits can include:

- **Lower cost for future edits:** clearer variable names, constants, and responsibility boundaries.
- **Fewer recurring defects:** new tests protect the exact branches just touched.
- **Less duplication:** a shared rule lives with its proper owner.
- **Preserved codebase knowledge:** comments and docs stay updated alongside behavior.
- **Lower expansion risk:** dependencies or side effects are clarified before adding features.
- **Continuous progress:** small improvements accumulate without halting delivery to rewrite the entire system.

However, an improvement only adds value when it does not obscure the primary goal. A PR adding a remote-area surcharge that simultaneously alters authentication, database structure, and repository-wide formatting creates too many things to verify.

**Local improvements lower future change costs; they are not a reason to inflate the scope of every PR.**

## 3. Separate Primary Requirements from Accompanying Improvements

When starting work on existing code, classify planned edits:

| Change Type | Goal | Example | How to Manage |
| --- | --- | --- | --- |
| **Required change** | Fulfill product requirement or fix current defect. | Add 15,000 VND remote-area surcharge. | Must be completed and tested per spec. |
| **Enabling refactor** | Clarify structure in target area to implement the request safely. | Extract standard fee calculation into a helper. | Preserve old behavior outside the new feature; review together if scope is small. |
| **Adjacent optional improvement** | Reduce a concrete friction found in the touched area. | Rename local variable from `fee` to `standardFee`. | Only do if diff stays small and benefit is clear. |
| **Independent work** | Fix issues elsewhere or require broad decisions. | Swap checkout framework, reorganize packages system-wide. | Split into a separate issue/PR or plan independently. |
| **Newly discovered bug** | Fix behavior violating a contract. | Orders right at the free threshold still get charged. | Explicitly label as a bug fix; consider splitting if it changes scope or risk. |

Having multiple change types does not automatically force multiple PRs. A small refactor directly enabling a feature with clear tests can live in the same PR. Yet independent, large, or contract-changing work needs separate consideration.

### One Question to Keep Scope Bounded

Before adding an edit, ask yourself:

> Without the current request, would I make this change right now? And if I do it, does it directly make the area under edit safer or easier to change?

If the answer is "unrelated, just while I'm here," it is likely better logged as separate work or skipped.

## 4. Read Existing Code Before Editing

Legacy code often has reasons for existing that an isolated snippet cannot fully show. Before modifying, gather enough context:

- **Callers:** Who calls the method, with what data, and across how many paths?
- **Contracts:** Which APIs, schemas, exceptions, states, and outcomes do callers rely on?
- **Existing tests:** Which tests guard rules vs merely test implementation details?
- **Conventions:** What are the module's formatting, naming, packaging, and error-handling conventions?
- **Dependencies:** Are there databases, SDKs, message brokers, filesystems, or external services?
- **Relevant change history:** Why does this area usually change? Are there recurring bugs?
- **Owners:** Who understands the business rules or owns the component's contract?

You do not need to read the entire repository before every edit. Expand investigation scope according to **dependency paths and actual risk level**.

A small private method may only require reading its enclosing class and tests. A public method used by multiple services requires checking callers, contracts, and compatibility before changing.

## 5. Establish an Anchor Before Improving

If the code area has good tests, run relevant tests before editing to establish a baseline. If tests are missing, build appropriate evidence before or during the change.

A useful baseline can include:

- Current test results.
- Representative inputs and contracted expected outputs.
- Error-path behavior.
- Meaningful data states or side effects.
- Performance/resource constraints if the area is sensitive.
- Any tests already failing before starting.

**Do not assume all legacy code behavior is right.** If an existing bug is found, classify it as a bug and decide intentionally to fix it. Tests recording legacy behavior should only become long-term contracts after confirming that behavior is required.

### Characterization Tests When Legacy Code Is Not Fully Understood

Without clear docs, use **characterization tests** to record observed behavior:

1. Select representative inputs from actual usage.
2. Run the current version and record outputs, exceptions, states, or side effects.
3. Cross-check results with requirements and business owners.
4. Classify what to keep, what is a bug, and what is unclear.
5. Add assertions for behaviors confirmed to need protection.

Do not copy all old outputs into expected values and call that a specification. Doing so can freeze bugs or bad data into the test suite.

## 6. Running Example: Adding a Remote-Area Surcharge to Legacy Fee Code

Suppose the codebase has a fee-calculation class used by multiple callers. Current contract:

- Item subtotal **subtotalVnd** is supplied in whole VND.
- Orders of **500,000 VND** or more get free standard shipping.
- Orders below the threshold pay standard fee **30,000 VND**.
- Express delivery adds **20,000 VND**.
- Existing callers do not yet have a remote-area concept.

New requirement:

- If an order is in a remote area, add a **15,000 VND** surcharge.
- The remote-area surcharge applies independently of standard and express fees.
- Callers not selecting remote area must retain previous results.

These are **hypothetical rules for a learning example**, not an actual product's policy.

### Current Version

~~~java
public final class ShippingFeeCalculator {
    private ShippingFeeCalculator() {
    }

    public static long calculate(long subtotalVnd, boolean express) {
        long fee = subtotalVnd >= 500_000L ? 0L : 30_000L;

        if (express) {
            fee = fee + 20_000L;
        }

        return fee;
    }
}
~~~

This code is short and likely works per the current contract. Yet the numbers are unnamed and the method expresses only total fee without distinguishing components.

The new requirement needs one more condition. We could **simply add one branch**, or combine a small refactor so names and calculation steps become clearer.

First thing to protect: with `remoteArea = false`, outcomes of the old API must remain unchanged across all confirmed cases.

## 7. Local Improvements Supporting the Change

A revised version could be:

~~~java
public final class ShippingFeeCalculator {
    private static final long FREE_STANDARD_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;
    private static final long EXPRESS_SURCHARGE = 20_000L;
    private static final long REMOTE_AREA_SURCHARGE = 15_000L;

    private ShippingFeeCalculator() {
    }

    public static long calculate(
            long subtotalVnd,
            boolean express,
            boolean remoteArea) {

        long standardFee = calculateStandardFee(subtotalVnd);
        long expressFee = express ? EXPRESS_SURCHARGE : 0L;
        long remoteAreaFee =
                remoteArea ? REMOTE_AREA_SURCHARGE : 0L;

        return standardFee + expressFee + remoteAreaFee;
    }

    private static long calculateStandardFee(long subtotalVnd) {
        return subtotalVnd >= FREE_STANDARD_THRESHOLD
                ? 0L
                : STANDARD_FEE;
    }
}
~~~

Local improvements made:

- **Named constants:** readers understand which policy each number represents.
- **Extracted standard-fee calculation:** the main method shows each fee component.
- **Meaningful variable names:** `standardFee`, `expressFee`, and `remoteAreaFee` are easier to check than `fee`.
- **No unnecessary abstraction layers:** only one helper that genuinely clarifies responsibility.
- **Preserved old rule:** when `remoteArea = false`, remote surcharge is 0.

The behavioral change is **remoteArea = true** increasing the total fee by 15,000 VND. Refactor and feature can be reviewed in the same PR because they belong directly to the same calculation and remain separable via tests.

If the two-parameter method is a public API that existing callers must keep using, retain an overload:

~~~java
public static long calculate(long subtotalVnd, boolean express) {
    return calculate(subtotalVnd, express, false);
}
~~~

If the API is strictly internal and all callers can be updated together, changing the signature and updating callers may be simpler. The decision depends on **contract and compatibility scope**, not personal preference for overloads.

## 8. Testing Both Old and New Parts

A JUnit 5 suite can protect these cases:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    @ParameterizedTest
    @CsvSource({
            "0, false, false, 30000",
            "499999, false, false, 30000",
            "500000, false, false, 0",
            "500001, false, false, 0",
            "500000, true, false, 20000"
    })
    void preservesExistingBehaviorWhenNotRemote(
            long subtotal, boolean express,
            boolean remoteArea, long expected) {
        assertEquals(expected,
                ShippingFeeCalculator.calculate(
                        subtotal, express, remoteArea));
    }

    @Test
    void addsRemoteSurchargeBelowFreeThreshold() {
        assertEquals(45_000L,
                ShippingFeeCalculator.calculate(499_999L, false, true));
    }

    @Test
    void addsRemoteSurchargeEvenWhenStandardShippingIsFree() {
        assertEquals(15_000L,
                ShippingFeeCalculator.calculate(500_000L, false, true));
    }

    @Test
    void combinesExpressAndRemoteSurcharges() {
        assertEquals(35_000L,
                ShippingFeeCalculator.calculate(500_000L, true, true));
    }
}
~~~

Expected results:

| subtotalVnd | express | remoteArea | Standard Fee | Express Surcharge | Remote Surcharge | Total |
| ---: | :---: | :---: | ---: | ---: | ---: | ---: |
| 499,999 | false | false | 30,000 | 0 | 0 | **30,000** |
| 500,000 | false | false | 0 | 0 | 0 | **0** |
| 500,000 | true | false | 0 | 20,000 | 0 | **20,000** |
| 499,999 | false | true | 30,000 | 0 | 15,000 | **45,000** |
| 500,000 | false | true | 0 | 0 | 15,000 | **15,000** |
| 500,000 | true | true | 0 | 20,000 | 15,000 | **35,000** |

The suite separates two goals:

- With `remoteArea = false`, **old behavior must remain unchanged**.
- With `remoteArea = true`, **the new feature must apply accurately**.

Testing only `remoteArea = true` could miss an accidental threshold change during refactoring. Testing only old cases leaves the new feature unverified.

This illustrates how to write tests, not actual repository test execution output.

## 9. Choose Which Improvements Are Worth Doing Now

Not every issue spotted in the code area needs immediate fixing. Use these criteria:

| Criterion | Question |
| --- | --- |
| **Relevance** | Does the improvement tie directly to the request or code area being touched? |
| **Concrete benefit** | Which risk does it reduce or how does it make the next edit easier? |
| **Scope** | Can it be done in a few small, easy-to-follow edits? |
| **Evidence** | Are there tests, contracts, or review criteria to prove it? |
| **Compatibility** | Does it affect callers, data, APIs, serialization, or operations? |
| **Review cost** | Does it force reviewers to understand unrelated modules? |
| **Splittability** | If deferred, can it be filed as a separate issue/PR without increasing current risk? |

A simple decision matrix:

| Situation | Appropriate Action |
| --- | --- |
| Naming constants for three values used in the calculation just edited | Usually do now if it clarifies policy. |
| Adding threshold tests touched by the new feature | Do now; this is required evidence. |
| Extracting a small helper to keep new calculation readable | Do now if old behavior stays intact and no extra abstraction is added. |
| Spotting a security bug on the related call path | Address according to risk; do not delay merely because it was outside the original ask. |
| Wanting to reformat the whole repository | Split into a separate plan/PR unless required by the current task. |
| Wanting to swap the persistence framework | Analyze and schedule separate work, unless mandatory for the request. |
| Wanting to rename an API used by many consumers | Evaluate compatibility and migration; do not treat as a minor cleanup. |
| Seeing another long unrelated class | Log with evidence and owner; do not arbitrarily expand the diff. |

## 10. Small Improvements Must Not Silently Alter Contracts

Some seemingly internal edits can alter behavior:

- Changing the order of input validation and dependency calls.
- Switching lazy evaluation to eager evaluation.
- Switching a `HashMap` to an ordered structure or vice versa when callers observe iteration order.
- Replacing a specific exception with a generic one.
- Changing null to an empty collection or vice versa.
- Moving an external call into a loop or outside a transaction.
- Changing when events are published.
- Adding a cache that keeps stale data alive longer.
- Switching integer math to floating point for monetary calculations.
- Adding new validation that rejects previously accepted callers.

If an improvement changes a contract, name it accurately as a **bug fix, behavior change, or contract change**. It may still be a good decision, yet requires appropriate tests and approval.

### Example: Adding Validation Can Be a Behavioral Change

Suppose legacy code accepted a negative subtotal and returned a meaningless result. Adding a negative-subtotal check may be a needed bug fix, yet it also changes how the API responds to that input.

Before adding it, know:

- Does the contract require a non-negative subtotal?
- Where do callers already validate?
- Do any clients send negative sentinel values?
- Which exception type or error code is expected?
- Do API docs and contract tests need updating?

Never call this change "just a refactor" to bypass contract review.

## 11. Do Not Merge Rules That Merely Look Alike by Coincidence

Removing duplicate code is a common improvement, yet **two syntactically identical blocks do not necessarily represent the same concept**.

For instance, two markets currently share:

- Free-shipping threshold: 500,000 VND.
- Standard fee: 30,000 VND.

Yet the two markets have independent owners, regulations, and effective schedules. Merging them into a single policy means a future change for market A could unintentionally affect market B.

Before merging, verify:

1. Do the two blocks share the same **business meaning**?
2. Do they share the same owner and reason to change?
3. Are differences merely parameters of the same rule?
4. Are versions or effective dates needed?
5. Does combining them introduce unwanted new dependencies?

If answers are unclear, improve naming and tests within each area first, then make the design decision once context is clear.

**Avoiding syntactic duplication can help; merging the wrong concepts creates new debt.**

## 12. Local Improvements for Common Existing-Code Patterns

| Signal When Touching Code | Small Improvement to Consider | What to Preserve |
| --- | --- | --- |
| Business values hardcoded multiple times | Name constants or clearly owned configuration. | Contracted values and effective timing. |
| Long expression mixing multiple rules | Extract an intention-revealing helper. | Order, outputs, and exceptions. |
| Duplicate logic sharing the same concept | Consolidate at a shared owner. | Real differences between callers. |
| Missing tests for modified branch | Add relevant boundary and error tests. | Expectations derived from independent requirements. |
| Comments describing outdated code | Update or delete stale comments. | Business rationale still worth keeping if not inferable from code. |
| Method with multiple side effects | Clarify boundaries and operation ordering. | Transactions, idempotency, and event ordering. |
| Manually opened resources | Use proper lifecycle constructs like try-with-resources. | Closing timing and error handling. |
| Hard-to-swap dependency right where extending | Isolate behind a small adapter/interface. | Contracts, timeouts, retries, and error mapping. |
| Example docs broken by current change | Update in the same PR or route to the right owner. | Docs reflecting approved contracts. |
| Missing operational context in logs at edit site | Add needed operational details. | Never log secrets, personal data, or sensitive payloads. |

Nothing in the table is a mandate to apply everywhere. **Apply only when it solves a real problem in context.**

## 13. Split Changes by Goal When Diffs Begin Growing

A PR can start small and grow:

- Adding the remote-area feature.
- Renaming related classes.
- Moving packages.
- Formatting the entire module.
- Changing data persistence.
- Upgrading frameworks.

When that happens, re-evaluate boundaries. A practical rule:

- **Same goal, same area, low risk:** can stay in one PR.
- **Small refactor enabling a feature:** can share the PR if the diff is clear and tests protect behavior.
- **Independent bug:** consider splitting, unless current risk demands fixing alongside the change.
- **Broad migration/contract change:** usually requires a separate plan and review.
- **Wide format-only edits:** usually split to prevent diff noise.
- **Unrelated work:** file an issue or drop from the PR.

A large change is not automatically wrong, yet reviewers must be able to see **what changed, why it changed, and which evidence confirms it**. If you cannot explain the whole diff coherently, split it.

## 14. Keep Changes Rollback-Ready and Easy to Investigate

Local improvements should favor small, verifiable, reversible steps:

1. Add tests protecting existing behavior.
2. Perform a small mechanical refactor.
3. Re-run tests and inspect the diff.
4. Add the new behavior.
5. Add tests for the new behavior.
6. Verify callers and integration.
7. Record results and remaining risks.

Not every change needs this exact order. For a simple feature, you can add new tests with the implementation and refactor in the same commit. Yet when the baseline is weak or risk is high, **splitting steps to pinpoint why tests fail** pays off.

If one refactoring step introduces a failure, you can revert to the last step where tests were green. This avoids packing multiple change types into one commit that makes root-cause analysis hard.

## 15. When Should You Stop Improving and Open Separate Work?

Signs an improvement has outgrown local scope:

- Requires changing contracts across multiple services or consumers.
- Requires major database or data migrations.
- Requires swapping frameworks, core libraries, or deployment models.
- Requires coordinating multiple teams or business owners.
- Requires broad changes to security, permissions, or operational processes.
- Lacks tests or environments sufficient to verify risk.
- The PR starts containing architectural decisions unrelated to the initial request.

When that happens:

- Document the issue and evidence clearly.
- Note the impact of continuing to defer it.
- Propose a dedicated scope and owner.
- List dependencies and prerequisites before starting.
- Keep the current edit safely bounded if possible.

Do not file an issue for every passing idea. Track only issues with **clear value, risk, or maintenance cost**.

## 16. Local Improvement Does Not Mean Fixing Every Code Smell

A code smell is a signal to investigate, not an automatic verdict. A long class, a method with many parameters, or minor duplication may warrant review, yet decisions depend on context.

Examples:

- A long switch may be the clearest way to map a small enum.
- A long method may express a sequential workflow with mandatory ordering.
- Two similar blocks may represent two independent policies.
- A single-implementation interface may be essential at an architectural boundary, or mere indirection.
- A class with many fields may be a data transfer object rather than having too many responsibilities.

Ask **what cost is this smell imposing on the current request?** Without concrete impact, observe rather than edit immediately.

## 17. How to Review an Accompanying Improvement

Reviewers should evaluate both the main goal and the accompanying improvement:

| Question | Evidence to Inspect |
| --- | --- |
| Is the primary feature right? | Tests per requirements, boundary values, and callers. |
| Is out-of-scope old behavior preserved? | Regression/characterization tests and diff. |
| Is the improvement relevant? | Direct tie to the area under change. |
| Is the resulting structure clearer? | Responsibilities, names, data flow, and dependencies. |
| Was unnecessary abstraction introduced? | Indirection layers, real reusability, and ownership. |
| Were unintended contract changes introduced? | APIs, schemas, exceptions, states, side effects. |
| Is the scope too wide? | List of files, modules, migrations, and independent decisions. |
| Are tests reliable enough? | Independent expectations, isolated data, and right test level. |

If an improvement is optional, comments should state **non-blocking** or suggest follow-up work. If an improvement is required to avoid significant risk, the reviewer should cite the contract or impact making it mandatory.

## 18. PR Description Template Distinguishing Feature from Local Improvement

A clear description can state:

~~~markdown
## Required Change
Add 15,000 VND remote-area surcharge to shipping fee calculation.

## Accompanying Local Improvements
- Name constants for thresholds and fee rates.
- Extract standard fee calculation into a clearly named helper.
- Keep legacy invocation via overload if existing callers need compatibility.

## Protected Behavior
- Without remote area: preserve previous outcomes.
- Free standard shipping from 500,000 VND.
- Express delivery still adds 20,000 VND.
- Remote area adds 15,000 VND independently of other amounts.

## Verification
- Tests below, at, and above threshold.
- Tests across express/remoteArea combinations.
- Verify callers and related contracts.
- Record actual test run results on the final revision.
~~~

This template shows reviewers **which parts are requirements, which are enabling refactors, and which behaviors must be kept**. In practice, report only tests actually run and real results.

## 19. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Better Approach |
| --- | --- | --- |
| **Opportunistically rewriting the module** | Large diff, high risk, hard to isolate causes. | Pick direct improvements and split large plans. |
| **Removing duplication without understanding concepts** | Accidentally merges two independent policies. | Confirm shared owner, contract, and reason to change. |
| **Altering behavior under a "refactor" label** | Bug fixes or features hidden inside structural edits. | Classify and test separately. |
| **Adding abstractions for speculative reuse** | Extra classes and indirection paths. | Abstract only when resolving a concrete dependency or responsibility. |
| **Fixing every code smell in sight** | PR loses focus, reviewers overloaded. | Prioritize by impact and bound scope. |
| **Skipping the baseline** | Cannot tell pre-existing failures from newly introduced ones. | Record test status before editing. |
| **Deriving expected values from old implementation** | Freezes bugs into tests. | Cross-check specs and business owners. |
| **Testing only the happy path** | Misses boundaries, errors, and side effects. | Add tests based on risk. |
| **Formatting the whole repository with a small feature** | Diff noise and merge conflicts. | Split format-only edits or limit to touched files. |
| **Forgetting to update callers** | Some flows use old APIs while others use new logic. | Find callers and verify compatibility. |
| **Filing issues for every nit** | Backlog cluttered with low-value items. | Track issues with clear impact. |
| **Omitting rationale for improvements** | Reviewers cannot tell why scope grew. | State benefit and completion criteria in the PR. |

## 20. Workflow for Practicing Local Improvements

~~~mermaid
flowchart TD
    A["Receive change request"] --> B["Read callers, contracts, and related tests"]
    B --> C["Record baseline and identify risks"]
    C --> D["Pick small improvement tied to touched area"]
    D --> E{"Verifiable within reasonable scope?"}
    E -- "No" --> F["Split into issue/PR or request clarification"]
    E -- "Yes" --> G["Edit in small steps"]
    G --> H["Run tests and inspect diff"]
    H --> I{"Out-of-scope behavior preserved?"}
    I -- "No" --> J["Fix or reclassify as bug/contract change"]
    J --> G
    I -- "Yes" --> K["Review goal, improvement, and risks"]
    K --> L["Merge when mandatory gates pass"]
~~~

Steps to apply:

1. **Understand the request:** Clearly state the new behavior or bug to fix.
2. **Find affected areas:** Check callers, contracts, tests, and related dependencies.
3. **Record baseline:** Know which tests pass/fail and which behaviors are confirmed.
4. **Pick one adjacent improvement:** State concrete benefit; avoid generic cleanup lists.
5. **Assess scope:** If multiple modules or contracts must change, split the work.
6. **Execute small steps:** Name constants, extract helpers, remove true duplication, or add targeted tests.
7. **Verify:** Run relevant tests, inspect raw diff, check callers and side effects.
8. **Review:** Separate features, bug fixes, and refactors; explain rationale for improvements.
9. **Close out:** Update docs and track remaining issues only when truly needed.

## 21. Measuring the Value of Improvements

Do not measure local improvements solely by reduced line count, new class count, or test count. Judge outcomes against goals:

| Goal | Appropriate Signal |
| --- | --- |
| Clarify intent | Reviewers locate rules and execution steps faster. |
| Reduce same-concept duplication | A policy change updates one shared owner. |
| Lower regression risk | Previously unprotected branches/boundaries now have tests. |
| Reduce coupling | Swapping an adapter no longer spills into business logic. |
| Improve operability | Errors carry context, resources close cleanly, states are observable. |
| Shrink review scope | Diffs stay focused with minimal unrelated edits. |

An improvement may increase line count while making code clearer. A refactor may add an interface and tests while reducing change risk. **No single metric proves code got better.**

## 22. When Existing Code Lacks Tests or Is Hard to Run

This is common in long-lived systems. Writing full tests upfront is not always immediately possible:

- Components directly depend on a real database.
- Running requires external environments or credentials.
- Test data is hard to construct.
- Legacy test suites are flaky or overly slow.
- Behavior depends on framework magic or static state.
- No business owner is available to confirm expected behavior.

A cautious path forward:

1. **Find observable boundaries:** APIs, repositories, adapters, or outputs.
2. **Build small fixtures:** synthetic data representing cases needing edits.
3. **Use characterization tests:** record behaviors confirmed to preserve.
4. **Extract pure logic if sensible:** only when doing so does not alter contracts or add pointless abstraction.
5. **Run documented manual verification:** if automation is not yet feasible, record environment, steps, and outcomes.
6. **State evidence limits:** never claim full test coverage when parts remain unexecuted.

If missing tests make a high-risk change unverifiable, a dedicated preparation step may be needed before proceeding. **Never treat "code edits finished" as proof of safety.**

## 23. Handling Bugs Discovered During Improvement

While reading old code, you may spot a defect outside the original request. Classify it:

- **Severe or actively harmful bug:** prioritize by risk; may require a separate patch or coordination with the current request.
- **Small, directly related bug:** can be fixed in the same PR if tests and descriptions separate it clearly.
- **Independent, low-risk bug:** log an issue with reproduction steps and owner.
- **Unverified suspicion:** ask owners or write diagnostic tests before concluding.

For example, while adding the remote-area surcharge, you notice the free-shipping threshold uses **`>`** when the contract requires **`>=`**. That is a direct bug in the same calculation and needs boundary tests. It can be fixed in the same PR if **boundary behavior change** is clearly noted.

Conversely, spotting missing pagination on an unrelated reporting endpoint does not belong in the shipping-fee PR.

## 24. Maintaining Compatibility When Changing Widely Used Code

A small improvement in a method can affect many callers:

- Changing public signatures.
- Reordering parameters.
- Changing return types.
- Changing exceptions.
- Changing JSON fields or message schemas.
- Changing default configs.
- Changing event or state ordering.

Before making such changes, determine:

1. Who calls the API?
2. Which callers can be updated simultaneously?
3. Are there consumers outside the repository?
4. Is a compatibility overload or adapter needed?
5. Do versioning/deprecation rules apply?
6. Can it roll out in phases while keeping the system consistent?

If a broad contract change is required, it may no longer be a local improvement. Separate it into an explicit compatibility plan rather than labeling it cleanup.

## 25. Self-Practice Exercises

### Scenario A — Adding a Feature and Naming Constants

You are asked to add a remote-area surcharge. Inside the method under edit are two hardcoded fee amounts and a variable named `total`.

**Question:** Can you name constants and rename the variable in the same PR?

**Hint:** Yes, if those edits tie directly to the calculation, preserve contracts, and keep the diff easy to review. Tests must protect old outcomes when `remoteArea` is not selected.

### Scenario B — Opportunistically Swapping Frameworks

While editing a controller, you dislike the current framework and want to migrate the entire module to a different framework.

**Question:** Is this an appropriate local improvement?

**Hint:** Usually no. Evaluate benefits, migration, compatibility, and multi-component scope separately. Track as separate work unless the framework directly prevents implementing the current requirement safely.

### Scenario C — Syntactic Match but Different Business Domains

Two markets currently share identical fee levels, yet have separate owners and change schedules.

**Question:** Should they be merged into one shared policy?

**Hint:** Not necessarily. Confirm whether they represent the same concept and share reasons to change. If independent, merging creates unwanted coupling.

### Scenario D — Pre-Existing Red Tests

Before editing a method, unit tests were already failing on the main branch due to an environment issue. After refactoring, tests remain red.

**Question:** Can you conclude the refactor caused the failure?

**Hint:** Not yet. Separate the baseline, verify the environment failure, and re-run under proper conditions. State clearly which parts lack evidence.

### Scenario E — Adding Unrequested Validation

An old method accepts empty strings. While touching it to add a feature, you want to add validation and throw an exception.

**Question:** Is this just cleanup?

**Hint:** Do not assume so. It alters behavior for that input. Confirm the contract, callers, and error types; classify as a bug fix or contract change if needed.

### Scenario F — PR with 40 Reformatted Files

A small change adds tests for a payment bug, yet the developer reformats the entire module, producing a 40-file diff.

**Question:** Should everything stay in the same PR?

**Hint:** Usually split format-only edits so reviewers can focus on logic and tests. Keep together only with clear dependency rationale where each objective remains separately reviewable.

### Scenario G — No Automated Tests

A legacy class depends directly on a real database and has no tests. An upcoming change touches account balances.

**Question:** Should you edit directly and hope manual testing is fine?

**Hint:** Build a verification anchor first: determine contracts, representative data, and boundary tests or controlled environments. If safety cannot be verified yet, document the blocker and preparatory steps.

### Scenario H — A New Helper Only Forwards Calls

You create three new classes, each merely calling a method on the next without isolating dependencies or clarifying responsibilities.

**Question:** Did the code improve just because it was split smaller?

**Hint:** Not necessarily. More classes can make flows harder to trace. Only introduce abstractions when they resolve a real boundary or axis of variation.

## 26. Checklist Before Completing a Local Improvement

- **Has the primary requirement been implemented accurately?**
- **Does the improvement tie directly to the area under change?**
- **Can a concrete benefit be stated?**
- **Have the baseline and behaviors to preserve been identified?**
- **Are bugs, features, and refactors clearly distinguished?**
- **Have callers, APIs, schemas, and side effects been checked?**
- **Do tests cover both legacy cases and new behavior?**
- **Is the diff free of unrelated cleanup or wide formatting edits?**
- **Were unnecessary abstractions, interfaces, or forwarding layers avoided?**
- **Have testing limits or remaining risks been documented?**
- **If work exceeded scope, was an issue/PR split out with an assigned owner?**
- **Can reviewers easily see what changed and what evidence confirms it?**

---

**Key Takeaway:** Local improvement is how you make existing code better step by step while carrying out necessary changes. Understand callers and contracts first, establish a baseline, choose an improvement tied to the area being touched, preserve out-of-scope behavior, and verify with appropriate tests. **Do not turn the Boy Scout Rule into an excuse to rewrite everything:** when scope grows, contracts widen, or risks become hard to control, split out separate work. Small, targeted, evidence-backed changes make a system easier to understand, more reliable, and easier to change over time.
