# Distinguishing Required Fixes, Improvement Suggestions, and Personal Preferences

One reviewer spots a wrong fee-calculation condition right at the free-shipping threshold. Another wants to rename a variable for clarity. A third prefers an `if` statement over a conditional operator. If all three opinions are written as “must fix before merge,” the pull request stalls and the team struggles to tell what actually matters.

In the **CODE_QUALITY_FUNDAMENTALS** module, the goal is to understand the factors that make source code **reliable, understandable, and easy to change**. In the **Code Review** chapter, code review helps the team verify correctness, contracts, security, maintainability, and risk level of a change. To review effectively, we must distinguish:

1. **Required fixes (defects):** There is evidence that the code fails to meet a requirement or creates an unacceptable risk.
2. **Improvement suggestions:** There is an approach that could make code clearer, easier to modify, or better to operate, yet has not been proven mandatory for the current change to be safe.
3. **Personal preferences:** One individual style choice among multiple options that all satisfy the contract and agreed conventions.

This lesson explains how to classify comments, write evidence-backed feedback, handle disagreements, and keep reviews focused on risk rather than style debates.

## 1. Code Review Is Not a Contest to Find the Most Defects

A good code review does not necessarily produce many comments. The desired outcome is **higher confidence that the change fulfills its intent, introduces no serious regressions, and remains easy to maintain**.

Common goals include:

- **Correctness:** Do inputs and state lead to the required outputs?
- **Reliability:** Are error paths, timeouts, nulls, retries, and side effects handled properly?
- **Security:** Are access controls, sensitive data, and trust boundaries respected?
- **Contracts:** Are APIs, schemas, error codes, compatibility, or caller behaviors altered unintentionally?
- **Changeability:** Does the code have clear responsibilities, sound dependencies, and no unnecessary maintenance cost?
- **Test evidence:** Do tests check critical scenarios with trustworthy expected outcomes?
- **Operations:** Are resources, performance, observability, and rollout processes considered proportionally to risk?

Code review also shares knowledge across team members. Yet that does not mean every difference in writing style should become a change request.

**A good comment should answer at least two questions:** “Where is the issue or opportunity?” and “Why should the recipient care?”

## 2. Three Comment Categories and Requiredness Levels

| Category | Nature | Example | Appropriate Phrasing |
| --- | --- | --- | --- |
| **Required fix** | Violates a requirement, creates a proven risk, or lacks an essential safety condition. | Using `>` instead of `>=` at threshold; skipping authorization; sending notifications twice. | State the wrong behavior, evidence, and why it must be fixed before merge. |
| **Improvement suggestion** | An option makes code clearer or lowers maintenance cost, yet the current change is acceptable. | Extracting a formula into a named helper; adding explanation for a tricky rule. | State the benefit and optionality or suitable timing. |
| **Personal preference** | One of several valid choices making no material difference to contracts or quality. | Preferring `switch` over `if` in a simple case; preferring a specific line-wrapping style. | Explicitly mark non-mandatory, or omit the comment if it adds no value. |

**Requiredness should not be inferred from how forceful the wording sounds.** A comment saying “this doesn't feel right to me” might be a critical security flaw, or might merely be personal taste. Reviewers must state **evidence, impact, and the desired decision**.

Likewise, a maintainability comment can sometimes **become a mandatory requirement** when risk is high enough or it violates an agreed standard. These three categories are a guide, not rigid boxes for every context.

## 3. What Is a Required Fix?

A **required fix** is an issue where, if left as-is, the change fails to meet defined acceptance standards. It may fall into these groups:

- **Incorrect behavior:** Outputs fail to match the specification for a concrete input or state.
- **Contract breach:** An API alters error codes, return payloads, nullability, or schemas outside the requested scope.
- **Security defect:** Unauthorized users have a path to read/write protected data.
- **Reliability defect:** Data loss, duplicate operations, swallowed dependency errors, or broken invariants.
- **Severe resource defect:** Unbounded queues on an uncontrolled ingress path, or opening resources without releasing them on failure.
- **Missing essential evidence:** A high-risk change lacks appropriate tests/verification, even if a bug has not yet been reproduced.

Reviewers do not always have to run a new test to prove a defect. Some issues can be demonstrated conclusively from code, contracts, and execution paths. However, **comments must show the basis for the conclusion** instead of merely saying “this approach looks wrong.”

### Signs of a Quality Defect Comment

A comment is usually clearer when it includes:

1. **Location:** Relevant line of code, branch, or processing path.
2. **Triggering condition:** Which input or state triggers the issue.
3. **Actual vs. expected outcome:** What the code currently does vs. what the contract requires.
4. **Impact:** How the discrepancy affects users, data, or stability.
5. **Verification or fix direction:** A test, constraint, or simple fix that can be applied.

For example, “wrong here” is not clear enough. Saying “For an order total of exactly 500,000 VND, the `>` condition still charges 30,000 VND; policy requires free shipping from 500,000 and up, so we need `>=` and a boundary test” is both specific and verifiable.

## 4. What Is an Improvement Suggestion?

An **improvement suggestion** targets practical benefit without necessarily blocking the current pull request.

Examples:

- Naming variables to express business meaning instead of vague abbreviations.
- Extracting a long branch so readers spot processing steps faster.
- Adding tests for a lower-risk case that still improves regression protection.
- Moving configuration out of call sites to reduce duplication.
- Rewriting docs so callers understand the policy more clearly.
- Reducing duplication between two blocks if they genuinely share the same responsibility.

A valuable suggestion must explain **why the improvement is worth doing**. If it only alters form to suit personal taste, it likely belongs under preference.

### When Suggestions Should Wait Until Later

If an improvement requires editing many files, expands review scope, or is unrelated to the current requirement, you can:

- Leave a **non-blocking** comment.
- File an issue with clear scope, owner, and rationale when the benefit is worth tracking.
- Wait until that component is next changed for a fitting business need.
- Propose a dedicated PR if the optimization/standardization effort is substantial.

Do not create issues for every tiny preference. Backlogs become far less useful if filled with hundreds of “rename this to look nicer” notes with no impact.

## 5. What Is Personal Preference and When Does It Stop Being Preference?

Choices that may be personal preferences:

- Using **if/else** vs. the conditional operator in a short, clear expression.
- Preferring to name a local variable **fee** vs. **shippingFee** when both have sufficient context.
- Ordering private helpers in a way that does not affect behavior.
- Wrapping lines in a formatting style not yet standardized by the team.

However, the exact same point **stops being a preference** if:

- The repository has an **agreed convention**.
- One phrasing causes behavior to be misread or genuinely hard to verify.
- The name is used in a **public API**, JSON, or monitoring tools.
- The style violates language requirements or project tooling rules.
- The difference affects compatibility, security, concurrency, or performance.

For example, choosing between two clear local variable names may be a preference. Changing a **JSON response field** affects clients; that is a contract issue.

**Team conventions must be defined and discoverable**, not a reviewer's preference imposed after the author has finished writing the code.

## 6. Decision Tree for Classifying a Comment

~~~mermaid
flowchart TD
    A["Spot an item to inspect in the diff"] --> B{"Violates contract, creates major risk, or breaks mandatory standard?"}
    B -- "Has evidence" --> C["Defect / issue requiring action"]
    B -- "Unclear" --> D{"Enough info to verify?"}
    D -- "Not yet" --> E["Ask questions, request evidence"]
    D -- "Yes" --> F{"Does new option significantly improve quality?"}
    F -- "Yes" --> G["Improvement suggestion"]
    F -- "Unclear or no" --> H{"Mainly a difference in writing style?"}
    H -- "Yes" --> I["Preference: optional or skip"]
    H -- "No" --> J["Clarify context and goal"]
    C --> K["State impact and verification criteria"]
    G --> L["State benefit, cost, and optionality"]
~~~

This tree is a **thinking guide**, not an automated grading script. Reviewers must weigh certainty of evidence, severity, PR scope, and agreed acceptance standards.

In particular, asking “Why use this approach?” **does not equal demanding a different approach**. An exploratory question helps the reviewer check whether context is missing.

## 7. Running Example: A Shipping-Fee Pull Request

Suppose the team has an approved business contract:

1. **subtotalVnd** is a non-negative whole VND integer.
2. Orders **below 500,000 VND** pay the standard shipping fee of **30,000 VND**.
3. Orders **from 500,000 VND and up** get free standard shipping.
4. If **express** is chosen, add a **20,000 VND** surcharge.
5. The function only calculates the fee and returns the result, **with no side effects**.

These are **hypothetical lesson rules**, not the default policy of a real store.

A Java 17 PR is submitted for review:

~~~java
public final class ShippingFeeCalculator {
    private ShippingFeeCalculator() {
    }

    public static long calculate(long subtotalVnd, boolean express) {
        long fee = subtotalVnd > 500_000L ? 0L : 30_000L;
        return fee + (express ? 20_000L : 0L);
    }
}
~~~

Against these requirements, the code has at least **two functional defects**:

- Uses **`>`** instead of **`>=`** at the 500,000 VND threshold.
- Does not reject **negative `subtotalVnd`**, even though the contract requires non-negative values.

Meanwhile, the variable name **fee** and using the conditional operator are points open to discussion for readability, yet **nowhere near the severity** of the two defects above.

## 8. Review Must Start from Boundary Data and Contracts

The table below compares actual code outputs with expected results:

| subtotalVnd | express | Expected | Current Code | Assessment |
| ---: | :---: | ---: | ---: | --- |
| 0 | false | 30,000 | 30,000 | Correct. |
| 499,999 | false | 30,000 | 30,000 | Correct. |
| 500,000 | false | **0** | **30,000** | **Boundary bug.** |
| 500,000 | true | **20,000** | **50,000** | **Boundary bug with express delivery.** |
| 500,001 | false | 0 | 0 | Correct. |
| -1 | false | **Reject** | **30,000** | **Precondition violation bug.** |

Looking only at inputs 300,000 and 700,000 VND lets the reviewer miss the defect. Checking only that the function “runs without throwing exceptions” lets tests pass while returning wrong values.

**Concrete evidence clarifies whether a comment is mandatory.** There is no need to turn every style difference into a blocker when two business discrepancies already require priority.

## 9. Three Comments on the Same Piece of Code

### Comment A — Required Fix, Blocking Merge

> **Must fix – correctness:** Per the contract, orders from 500,000 VND get free standard shipping. With subtotalVnd = 500_000 and express = false, `>` currently returns 30,000 instead of 0. Suggest changing to `>=` and adding tests at 499,999, 500,000, and 500,001 to guard this boundary.

Why it is good:

- Pinpoints the exact **faulty condition**.
- States **actual** and **expected**.
- Cites the **confirmed rule**.
- Proposes a small edit and verification method.
- Helps the author understand this is a **merge condition**, not optional advice.

Another defect comment:

> **Must fix – input contract:** The method currently accepts negative `subtotalVnd` and returns a fee as if it were a valid order. The contract requires rejecting negative values, so validate before computing and add a test for -1.

### Comment B — Improvement Suggestion

> **Suggestion, non-blocking:** The numbers 500,000, 30,000, and 20,000 represent business rules. Naming constants such as FREE_THRESHOLD and EXPRESS_SURCHARGE will make future fee updates easier to locate. Can be done now if the diff stays small, or in a separate cleanup PR.

Why is this usually only a suggestion?

- The code can satisfy the contract even with literals.
- The value of naming depends on how often policies change and project conventions.
- The reviewer explains **maintenance benefit**, not merely “I like constants.”

If the project has a mandatory standard forbidding literals for policy values, or this has repeatedly caused missed updates, requiredness may differ. The reviewer should state **that basis**.

### Comment C — Personal Preference

> **Nit, completely optional:** I'm more used to reading `if/else` than the ternary operator here. If the team has no other convention and you find the current expression clear, feel free to keep it.

Why should this not block merge?

- Both ways can be behaviorally equivalent.
- There is no evidence one way is clearly superior in this context.
- Consistency with the project's formatter or style guide matters more than personal habit.

A good review might **omit Comment C entirely** to save attention for real defects.

## 10. Minimal Fix Version and JUnit 5 Tests

After fixing the two functional bugs, the code can be:

~~~java
public final class ShippingFeeCalculator {
    private ShippingFeeCalculator() {
    }

    public static long calculate(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "Subtotal must be non-negative");
        }

        long fee = subtotalVnd >= 500_000L ? 0L : 30_000L;
        return fee + (express ? 20_000L : 0L);
    }
}
~~~

This is a **minimal bug fix**, without forcing variable renames or constant extraction. Doing so lets reviewers clearly see the **two contract-level changes** before discussing other improvements.

An illustrative JUnit 5 suite:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    @ParameterizedTest
    @CsvSource({
            "0, false, 30000",
            "499999, false, 30000",
            "500000, false, 0",
            "500000, true, 20000",
            "500001, false, 0",
            "500001, true, 20000"
    })
    void respectsShippingPolicy(
            long subtotalVnd, boolean express, long expected) {
        assertEquals(expected,
                ShippingFeeCalculator.calculate(subtotalVnd, express));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeeCalculator.calculate(-1L, false));
    }
}
~~~

The example uses **JUnit Jupiter** and **JUnit Jupiter Params**. No test functions were executed while authoring this material; the code illustrates how to prove the reviewer's comment.

Tests should use **expected results from the contract**, not compute expected values by calling the same method under test.

## 11. Recognizing Required Fixes When They Are Not Arithmetic Bugs

Not every bug has a simple actual/expected table like fee calculation. Still, **paths, invariants, and consequences** can be identified.

| Observed Issue | Usually Fitting Classification | Evidence to Look At |
| --- | --- | --- |
| Querying a document by client-supplied ID without per-document authorization check | **Security defect requiring action.** | Unauthorized access path, tenant/resource, and existing controls. |
| Authorization service times out and defaults to allow | **Security defect requiring action.** | Enters read/write path without a trustworthy PERMIT decision. |
| Sending refund command twice when the same request is retried | **Business/reliability defect requiring action.** | Idempotency invariant, side effects, and reproduction case. |
| Failing to close resource when error branch occurs | **Resource defect**, severity by impact. | Exception paths and file/connection leaks. |
| Renaming a public JSON field with no transition plan | **Compatibility issue requiring evaluation.** | Client contracts and versioning policy. |
| Query in a loop causes N+1 and breaches agreed SLO | **Performance defect or SLO blocker.** | Representative workload, query count, and latency budget. |
| Multiple wrappers merely forwarding calls through one another | **Design improvement suggestion** if no severe direct consequence. | Cost of tracing behavior, edit count, and simpler alternatives. |
| Poorly named variable causing no confusion in current context | **Suggestion or preference.** | Impact on readability and team conventions. |
| Whitespace not matching mandatory formatter | **Convention violation verifiable automatically.** | Agreed config/CI, no personal-taste debate needed. |

A defect **may require fixing** even when no test fails yet—for example, when review uncovers a data path bypassing authorization. Conversely, a style difference need not be fixed even if the reviewer is experienced.

## 12. Severity Differs from Certainty

Do not confuse **potential impact** with **certainty that the issue exists**.

Examples:

- “Reproduced: input 500,000 VND returns wrong fee” → **high certainty**, clear business impact.
- “Possible race condition when two requests decrement stock” → **high potential risk**, but inspect actual transactions/atomic updates.
- “Variable name may mislead readers” → maintainability comment, certainty depends on context.
- “I prefer Stream over loops” → mainly personal preference, should not be framed as a bug.

A response matrix:

| Potential Impact | Certainty | Appropriate Response |
| --- | --- | --- |
| High | High | Raise blocker with evidence and acceptance criteria. |
| High | Low / insufficient data | Ask prioritized question, require clarification/verification before merge if risk is unacceptable. |
| Low | High | Suggest small fix or note for handling per convention. |
| Low | Low | Avoid jumping to conclusions; ask briefly or skip if low value. |

**Do not use questions as a substitute for a clear risk warning.** If a security path looks concerning, state the suspected scope and require verification, even before confirming with certainty.

Nor should you declare “this is a bug” purely from speculative possibility; check related configs, conditions, and controls.

## 13. Use Questions to Clarify, Not to Disguise Demands

Effective questions:

> “On this call path, at which layer is negative `subtotalVnd` validated? Does `calculate`'s contract allow negatives or require rejecting them itself?”

> “Do these two endpoints share the same fee policy? If they share one contract, should we consider consolidating the rule to avoid divergent updates?”

These questions help verify **requirement sources and responsibility boundaries**.

Less effective:

> “Why don't you know to use constants?”

> “Don't you find this style annoying?”

> “Doesn't everyone know to use Stream here?”

These pass judgment on people or personal taste instead of an actionable engineering issue.

If a mandatory convention truly applies, state it directly and cite the source:

> “Per the formatter/rule configured in this repository, this section needs to match that formatting config; CI is currently flagging this file.”

**Clarity about requiredness is better than applying pressure through harsh tone.**

## 14. Review Labels Help When Meanings Are Agreed Upon

A team can agree on label conventions:

| Suggested Label | Meaning | Blocks Merge? |
| --- | --- | --- |
| **Blocker / Must fix** | Contract breach, serious risk, or missing mandatory acceptance condition. | Yes, until resolved or a valid risk-acceptance decision is made. |
| **Suggestion** | Improvement option with concrete benefit. | No by default; scope can be discussed. |
| **Nit / Optional** | Minor preference or trivial polish. | No. |
| **Question** | Insufficient context to evaluate. | Not automatically; can become a blocker if high risk surfaces. |
| **Praise / Note** | Recognizes good design or knowledge worth sharing. | No. |

Exact label names are examples. If the team already uses another convention, follow it consistently so different reviewers do not interpret “nit” or “suggestion” differently.

**Do not use labels to dodge explaining.** “Blocker” must state its reason; “Suggestion” must explain the expected improvement.

## 15. When an Improvement Suggestion Becomes Mandatory

There is no absolute line between **must fix** and **should improve**. Classification must reflect product risk and standards.

Examples:

**Scenario A:** An 80-line method is hard to read yet handles only one data transformation, has good tests, and few branches. Extracting helpers may be a suggestion.

**Scenario B:** An 80-line method handles authorization, writes data, calls payment, and emits events across hard-to-follow branches. New code breaks transaction boundaries and risks sending duplicate payments. Then the issue is no longer simply “long method”; boundaries and side effects may be a **required fix**.

**Scenario C:** An unsupported SDK is newly introduced into a sensitive-data flow. Even without an active failure seen yet, security policy and risk level may make swapping the dependency or adding mitigations an acceptance condition.

**Scenario D:** The project has mandatory naming/schema criteria per contract. Renaming a public symbol in violation of those criteria can be a compatibility blocker, not a preference.

Therefore, reviewers should describe the **underlying problem** rather than merely saying “this class is too long,” “this isn't clean,” or “needs more SOLID.”

## 16. Reviewing Within the Pull Request's Scope

A PR has a concrete goal, such as fixing a fee threshold. A good review ensures that goal is met without regressions.

**Prioritize:**

1. Does the change implement the requirement accurately?
2. Are important input, error, or side-effect paths missed?
3. Do tests protect boundaries and expected outcomes?
4. Are out-of-scope contracts affected?
5. Are there unhandled security, data, reliability, or resource risks?

**Think twice before asking for extras:**

- Refactoring an entire unrelated module.
- Broadly changing formatter configurations.
- Rewriting a library or swapping tech due to team habit.
- Renaming numerous classes outside the affected area.
- Optimizing without metrics or connection to SLOs.

A large improvement may be justified, yet should be **split into a separate issue or PR** if it expands the scope and risk of the current change.

Do not let comments on spaces or local names consume all the time meant for **authorization conditions, transactions, and customer data**.

## 17. Correctness and Consistency Are Not Mutually Exclusive

Agreed conventions are helpful: they cut down repetitive debates and help readers understand code quickly.

Still, conventions should be operated as follows:

- **Formatters/checkers** handle differences that can be decided automatically.
- **Style guides or conventions** are documented clearly for cases requiring human judgment.
- **Code review** focuses on semantics, contracts, risks, and justified exceptions.
- **New convention changes** are discussed and adopted at the team level, not imposed ad hoc in random PRs.

If a reviewer wants to change an agreed convention, start a separate discussion. Never hold a feature PR “hostage” to settle a project-wide brace-style debate.

### When Formatters or Linters Report Errors

This can be a **mandatory process requirement**, yet distinguish it from a behavioral bug:

- “CI format failed” means the team's agreed quality/tooling gate was not met.
- It **does not by itself prove** arithmetic or business logic is wrong.
- The fix is usually running the right formatter/config or adjusting a justified exception.
- Reviewers need not leave dozens of identical whitespace comments when machines already report them clearly.

Separating reasons helps authors prioritize and resolve quickly.

## 18. An Effective Comment Has a Simple Structure

A template can be used:

~~~text
[Classification and requiredness]
Context: which line/processing path?
Evidence: for input/state X, where does actual differ from expected?
Impact: why does it matter?
Proposal: what action or test resolves it?
~~~

Do not fill it out like a rigid form for every comment. The goal is conveying **facts, reasons, and expectations** in collaborative language.

Example comments across the three categories:

~~~text
[Must fix] When subtotalVnd = 500_000, the > branch still charges
30_000, violating the rule of free shipping from the threshold up.
Fix the condition and add boundary tests before merge.

[Suggestion] We could name constants for the threshold and surcharge
so future policy updates are easier to find. Does not block this PR.

[Nit/optional] I'm more used to if/else than ternary here,
but both ways are clear under current style; feel free to skip.
~~~

These differ in **evidence and requiredness**, not merely wording.

## 19. Review Focuses on Code, Not Attacking People

Comment phrasing affects discussion quality. Examples:

| Less Effective | Better |
| --- | --- |
| “You wrote this wrong.” | “For this input, output does not match the contract; here is a repro case.” |
| “Why would anyone code like this?” | “Is there a constraint behind choosing this approach that I haven't seen yet?” |
| “Definitely must refactor everything.” | “This forces rule edits in three places; could we extract the duplication in a follow-up change?” |
| “Everyone knows to use Stream.” | “Does Stream bring a concrete benefit over this loop here? If not, I lean toward keeping what's clearer.” |
| “LGTM, looks fine.” | “Checked threshold, negative inputs, and tests; no issues found within this scope.” |

Avoid commenting on the author's competence or attitude. **Code can contain bugs while the author is doing solid work under tough constraints**, and reviewers may also lack context.

This does not mean shying away from important feedback. An evidence-backed blocker should be stated **clearly, politely, and promptly**.

## 20. Author Responsibilities When Receiving Feedback

Authors also play a role in making reviews effective:

1. **Read content and classify:** Is this a blocker, suggestion, nit, or question?
2. **Verify evidence:** If an example is reported wrong, check the corresponding requirement and test.
3. **Fix what needs fixing:** Focus on verifiable outcomes and states.
4. **Respond when disagreeing:** Provide technical rationale or contract docs, not just “I think this is better.”
5. **Call out scope:** If a suggestion is too large, propose a separate issue/PR or explain why it stays as-is.
6. **Report changes:** Point to which commit or test resolves the comment.
7. **Do not edit just to appease review metrics:** If behavior is right yet the comment is unclear, discuss to align rather than doing unnecessary refactors.

Example response to a blocker:

> “Right, 500,000 VND was returning 30,000. Switched to `>=` and added tests for 499,999/500,000/500,001 plus negative subtotal. Please re-check the diff.”

Example response to a suggestion:

> “I agree named constants will help. This PR is an urgent threshold patch so I'm keeping scope small, and will open a follow-up change to consolidate fee values once the contract is confirmed.”

A good exchange does not require the reviewer to always be right or the author to always agree. It requires **transparent reasoning and evidence-based decisions**.

## 21. When Reviewer and Author Disagree

Disagreements can stem from:

- Two people relying on **different versions of requirements**.
- One person knowing an undocumented operational rule.
- Two people weighing **risk and cost** differently.
- A comment that is actually preference presented as a blocker.
- Unclear ownership or merge criteria.

A suitable workflow:

~~~mermaid
flowchart TD
    A["Review disagreement"] --> B["Clarify whether comment is defect, suggestion, or preference"]
    B --> C["Compare against contract and evidence"]
    C --> D{"Is there a risk requiring resolution under merge criteria?"}
    D -- "Yes" --> E["Choose fix/mitigation, add verification"]
    D -- "Unclear" --> F["Ask relevant owner/team to confirm"]
    D -- "No" --> G["Keep appropriate approach; note optional improvement"]
    F --> H["Finalize decision and rationale"]
    E --> H
    G --> H
~~~

If the disagreement involves money, authorization, data loss, or compatibility, seek the **contract owner** or appropriate domain reviewer instead of dropping it as “two people have two opinions.”

If it is merely writing-style preference, favor the existing style guide or a simple decision and close the debate. **Do not drag a PR out with comment loops that generate no new evidence.**

## 22. Avoid Using Comment Counts to Judge Review Quality

A review with 30 comments on variable names and whitespace is not necessarily more valuable than a review catching one critical authorization bug.

More useful signals when evaluating the process:

- Were **serious defects missed** that could have been spotted from the diff and contract?
- Did reviewers state **reproduction conditions or technical bases**?
- Did comments help authors distinguish **must-fix from optional**?
- Are PRs delayed long over preference debates?
- Are recurring mistakes turned into **tests or automated checks**?
- Are large structural improvements tracked appropriately instead of crammed into urgent patches?
- After review, do future maintainers understand risks and contracts better?

**Do not optimize comment count, blocker count, or review time as isolated metrics.** They are operational signals that must be paired with real impact.

## 23. Quick Checklist Before Sending a Comment

Ask yourself:

1. **Am I talking about wrong behavior, a useful improvement, or personal preference?**
2. **If treated as a defect, which requirement source or invariant is violated?**
3. **Is there a specific input/state or code path to verify it?**
4. **What is the consequence, and is it significant enough to block merge?**
5. **Am I guessing without having read enough context?**
6. **Is this a shared convention or merely my personal taste?**
7. **Is the suggestion within the PR's scope?**
8. **Would an automated tool handle this sufficiently?**
9. **Does the comment state requiredness clearly?**
10. **Is the wording focused on code and contracts rather than judging the author?**

If a comment boils down to “I like another way,” consider **not sending it**, or explicitly mark it nit/optional. Reviewer and author attention is a finite resource.

## 24. Self-Practice Scenarios

### Scenario A — Missing Authorization Condition

An endpoint returns document contents by `documentId`. The author checks that the user is logged in, yet does not check whether the user has permission on that specific document.

**Question:** Required fix, suggestion, or preference?

**Hint:** This is a suspected **high-risk security defect**. Verify access-control enforcement across other layers and ensure unauthorized users cannot read documents; do not treat it as a stylistic improvement.

### Scenario B — Variable Naming

A short fee-calculation method uses variable **fee**; surrounding lines are clear and no convention demands a more detailed name.

**Question:** Should merge be blocked to rename it to `shippingFee`?

**Hint:** Usually not. It can be a suggestion or preference depending on readability in context. State a concrete benefit if commenting.

### Scenario C — Adding Boundary Tests

A change updates condition **`quantity > 10`** to **`quantity >= 10`**, yet only has a test with `quantity = 20`.

**Question:** How should the reviewer comment?

**Hint:** Request tests for 9, 10, and 11 because the boundary itself changed; missing tests right where behavior changes leaves acceptance evidence insufficient.

### Scenario D — Stream vs. Loop Debate

A snippet iterating over 5 items uses a clear `for-each`. The reviewer prefers `Stream` for fewer lines, with no mandatory convention.

**Question:** How should this be classified?

**Hint:** Primarily preference unless there is a concrete benefit to clarity, correctness, or editability. Do not change solely to cut LOC.

### Scenario E — Resource Bug Occurring Only on Failure Path

Code opens an `InputStream` yet closes it only when parsing succeeds. When the parser throws an exception, the stream stays unclosed.

**Question:** How should feedback be given?

**Hint:** Point out the exception path, risk of resource leakage, suggest `try-with-resources`, and request matching verification. This is usually a required fix, not merely preference.

### Scenario F — Suggesting Merging Two Policies

Two services have identical fee formulas today, yet are managed by two departments and change independently per market.

**Question:** Should we force a shared class to “remove duplication”?

**Hint:** Not by default. Confirm **whether rules share ownership and reasons to change**. Merging distinct concepts can increase coupling.

### Scenario G — Convention Enforced by CI

A PR's business logic is right, yet fails the team's agreed formatter check. The reviewer asks to run the formatter before merge.

**Question:** Is this merely personal preference?

**Hint:** No. This is an **agreed process/tooling gate**. Resolve via formatter/CI, while not confusing it with a business bug.

### Scenario H — Uncertain Risk

The reviewer suspects two threads could refund the same transaction concurrently, yet is unsure whether the repository uses optimistic locking or an idempotency key.

**Question:** Assert there is a bug or ask further?

**Hint:** State the severe risk, contention condition, and request verification at the storage boundary; avoid asserting certainty while missing information. The review can stay in a clarification-needed state before merge given high consequences.

## 25. Exercise in Rewriting Comments

Try turning the sentences below into evidence-backed comments with clear requiredness:

| Original Sentence | How to Improve |
| --- | --- |
| “This code is bad.” | Point to input/state, wrong behavior, and expected result. |
| “This name isn't pretty.” | Explain impact on comprehension; if no impact, mark preference. |
| “Must refactor.” | State which responsibilities are mixed, which future edits become hard, and improvement scope. |
| “Add tests.” | Pinpoint boundary cases, error paths, or side effects currently unguarded. |
| “I like the old way.” | Compare both options by requirements, risks, and conventions; if pure taste, do not block. |

A rewrite template for “Add tests.”:

> “The new condition shifts the threshold from `>` to `>=`. Existing tests do not include `quantity = 10`, so a bug at the transition point would slip through. Please add 9/10/11 with expected values matching requirements before merge.”

This comment is easy to act on because the author knows **which test is missing and why it matters**.

---

**Key Takeaways:** Quality code review is not about forcing everyone to write in the same personal style. Distinguish **required fixes** from **improvement suggestions** and **preferences** based on **contracts, impact, and evidence**. Clarify which comments block merge and which are optional, ask when context is insufficient, and prioritize high-risk paths. A good review makes code **more accurate, safer, and easier to change**, while keeping collaboration between author and reviewer productive.
