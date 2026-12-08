# Feedback Based on Code and Impact Rather Than Judging People

## 1. Lesson Objectives

In the **Collaboration and Responsibilities** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to give technical feedback in code reviews and team discussions so that recipients clearly understand the issue, its impact, and next steps. The focus is on **evaluating evidence in the code and consequences of the change**, rather than labeling the author’s competence, personality, or motives.

The module aims to **understand the attributes that determine whether source code is reliable, understandable, and changeable**. Software quality is a shared responsibility: a bug can stem from unclear requirements, a hard-to-use API, missing tests, blind spots in tooling, or schedule pressure. Useful feedback helps the team improve both the code and how they work together.

After this lesson, you will be able to:

- Distinguish **observations about code behavior** from **judgments about the person who wrote it**.
- Write feedback that specifies location, evidence, impact, and proposed action.
- Choose appropriate phrasing for mandatory fixes, improvement suggestions, and clarifying questions.
- Discuss technical disagreements using contracts, examples, and verifiable risks.
- Respond to code review feedback without turning the exchange into a personal argument.
- Build the habit of treating bugs and technical debt as opportunities to strengthen the entire team’s systems, workflows, and tools.

## 2. Why Should Feedback Focus on Code and Impact?

A comment like:

> “Your code is so sloppy. How could you make such a basic mistake?”

does not tell the recipient precisely what is wrong, under which conditions the bug appears, or how to fix it. Worse, it shifts the conversation from **a verifiable technical issue** to **a personal judgment that invites defensiveness**.

By contrast:

> “When `quantity` is 0, the calculation still returns a line item with a total of 0. The endpoint contract requires positive quantities. Could we validate this input before calculating and add a test for this case?”

This second comment identifies:

- **What was observed:** an input of 0 is still processed.
- **Reference standard:** the contract requires positive quantities.
- **Impact:** the system can create an invalid line item.
- **Action:** validate the input and add a test.

The author can verify it or share missing context without defending their pride. The reviewer can also update their assessment if the real contract differs from what they assumed.

### Impact on Quality and Collaboration

Evidence-focused feedback helps teams:

1. **Find the real cause:** fix conditions, contracts, or designs rather than symptoms.
2. **Reduce misunderstandings:** the author knows exactly which behavior worries the reviewer and why.
3. **Preserve learning safety:** newcomers can ask follow-up questions and learn engineering principles without being labeled.
4. **Create clear decision history:** PR comments explain why the team chose a given solution.
5. **Share accountability:** issues are examined in the context of systems, requirements, tests, and processes.

This does not mean softening every critique. When a change risks data loss, information disclosure, or misbilling, state the severity clearly and require a fix. **Respecting the recipient never means sacrificing precision or ducking critical problems.**

## 3. An Actionable Feedback Structure

A strong technical comment typically has four parts:

1. **Location or behavior:** the code block, condition, data flow, or outcome under discussion.
2. **Evidence and condition:** sample input, execution path, contract, or test result.
3. **Impact:** what could happen to users, data, security, operations, or maintainability?
4. **Request or next step:** must it be fixed, clarified, or simply considered?

You can use a concise pattern:

> **When [condition], [behavior] causes [impact] because [evidence/contract]. Could we [concrete action]?**

Not every comment needs all four clauses. For an obvious bug, one sentence suffices. For a complex architectural choice, include assumptions, options, and trade-offs.

### Examples: Turning Personal Judgments Into Code- and Impact-Based Feedback

| Unhelpful Phrasing | Code- and Impact-Based Phrasing |
| --- | --- |
| “Don’t you understand transactions?” | “If saving the order fails after reserving inventory, stock remains held even though no order exists. Does a transaction or compensating action cover both operations?” |
| “This code is a mess.” | “This method validates the request, calculates fees, and sends email in one flow. When fee rules change, email logic also has to be touched or retested. Can we separate fee calculation from notification?” |
| “You always forget tests.” | “This PR lacks a test for a missing SKU. When the catalog returns an error, how should the endpoint respond? Could we add a test for that error contract?” |
| “Using this API here is stupid.” | “`Map.copyOf` does not guarantee iteration order. Do callers require SKU ordering? If so, the return type should express an ordered contract.” |
| “Stop doing it like that.” | “Calling the adapter directly couples application code to JDBC. The project keeps dependencies pointing through ports; could we put a read interface into the application contract?” |

Good feedback does not avoid technical terms. What matters is **describing a verifiable problem** instead of wielding jargon as a label against the author.

## 4. Separating Observations, Inferences, and Assumptions

Technical discussions frequently blend three different kinds of statements:

- **Observation:** what is directly visible in the diff, logs, tests, or configuration.
- **Inference:** a conclusion drawn from observations plus certain assumptions.
- **Assumption:** something unconfirmed yet used to reason.

Example:

| Statement | Type | How to Use It |
| --- | --- | --- |
| `findBySku` can return `Optional.empty()`. | Observation from signature/implementation | Points to a branch that needs checking. |
| If the caller ignores empty, the request may fail or return wrong data. | Inference | Explains impact and identifies call sites to verify. |
| Missing SKUs can occur in production data. | Assumption if data hasn't been checked | Ask or cite data before treating as certainty. |
| Current tests cover only existing SKUs. | Observation from tests | Supports requesting a missing-SKU test case. |

Trustworthy feedback signals its degree of certainty:

- **Certain:** “In this branch, integer division truncates the fractional part.”
- **Conditional:** “If `customer` can be absent under the API contract, this call will throw `NullPointerException`.”
- **Needs confirmation:** “I don’t see the rule for two lines sharing the same SKU. Should the system merge quantities or reject it?”

When information is incomplete, ask a concrete question. Never fake certainty just to sound authoritative.

## 5. Java 17 Example: Giving Feedback on Monetary Boundary Conditions

Suppose a PR adds a method to compute member-discounted pricing. Confirmed contract:

- `unitPriceVnd` is the unit price in non-negative integer VND.
- Members receive a 10,000 VND discount, **never exceeding the base price**.
- Non-members pay the base price unchanged.
- Returned amount is never negative.

### 5.1. Problematic Code

```java
public final class MemberPricing {
    private MemberPricing() {}

    public static long finalPriceVnd(
            long unitPriceVnd, boolean member) {
        if (!member) {
            return unitPriceVnd;
        }
        return unitPriceVnd - 10_000L;
    }
}
```

With a price of 5,000 VND for a member, the method returns **-5,000 VND**. The defect lies in the discount boundary condition, not in the author’s character or competence.

### 5.2. Helpful Review Comment

> “With `unitPriceVnd = 5_000` and `member = true`, this returns `-5_000`, whereas the contract requires non-negative final prices and discounts capped at the base price. Could we cap the discount at `min(unitPriceVnd, 10_000)` and add tests for 0 / 5,000 / 10,000?”

This comment provides a reproducing input, cites the violated contract, and suggests a verifiable fix. The author can reply with tests or clarify if the contract was meant differently.

### 5.3. An Appropriate Fix

```java
public final class MemberPricing {
    private static final long MEMBER_DISCOUNT_VND = 10_000L;

    private MemberPricing() {}

    public static long finalPriceVnd(
            long unitPriceVnd, boolean member) {
        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException(
                    "unitPriceVnd must not be negative");
        }
        if (!member) {
            return unitPriceVnd;
        }
        long discountVnd = Math.min(
                unitPriceVnd, MEMBER_DISCOUNT_VND);
        return unitPriceVnd - discountVnd;
    }
}
```

### 5.4. JUnit 5 Contract Verification

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class MemberPricingTest {
    @Test
    void keepsRegularCustomerPriceUnchanged() {
        assertEquals(15_000L,
                MemberPricing.finalPriceVnd(15_000L, false));
    }

    @Test
    void appliesDiscountWithoutMakingPriceNegative() {
        assertEquals(0L,
                MemberPricing.finalPriceVnd(0L, true));
        assertEquals(0L,
                MemberPricing.finalPriceVnd(5_000L, true));
        assertEquals(0L,
                MemberPricing.finalPriceVnd(10_000L, true));
        assertEquals(5_000L,
                MemberPricing.finalPriceVnd(15_000L, true));
    }

    @Test
    void rejectsNegativeUnitPrice() {
        assertThrows(IllegalArgumentException.class,
                () -> MemberPricing.finalPriceVnd(-1L, true));
    }
}
```

During review, do not insist on `Math.min` specifically if an alternative preserves the exact contract clearly. Reviewers evaluate **guarantees and evidence**, rather than forcing one personal coding idiom when multiple valid solutions exist.

## 6. Classifying Feedback by Severity and Purpose

Not every comment carries the same weight. If every remark sounds like a blocker, authors cannot tell what truly prevents merging. If every issue sounds like a mild suggestion, critical risks may slip past.

A team can align on severity labels like these:

| Severity | When to Use | Suggested Phrasing |
| --- | --- | --- |
| **Blocker / Must fix** | Contract violation, data corruption, security flaw, unintended side effects, or broken functionality | “Must be addressed before merge because…” |
| **Should fix** | Meaningful maintainability or reliability risk, or missing evidence on an important path | “Should fix in this PR because…” |
| **Question / Clarification** | Missing information to conclude; unclear contract or assumption | “I’d like to confirm…” |
| **Suggestion / Nit** | Minor improvement with negligible impact on correctness | “Another option is…; non-blocking if you prefer keeping this.” |

Label names and thresholds vary across teams. What matters is that everyone shares **the exact same meaning** and reviewers never abuse high severity for personal style preferences.

### Every Comment Needs a Clear Resolution Condition

Comments like “make this cleaner” fail to specify when the thread is satisfied. State concrete evidence needed:

- “Add a test proving 5,000 VND after discount is non-negative.”
- “Add a check preventing `application` from importing `adapter` packages.”
- “Verify transaction rollback when persistence fails.”
- “Update API docs with the error code for missing SKUs.”

When completion criteria are explicit, authors know what to deliver and reviewers can verify without guessing.

## 7. Ask Questions Instead of Dictating When Context Is Missing

Reviewers rarely know every prior agreement behind a change. When context is missing, a targeted question surfaces critical facts:

- “Does the contract allow `customer` to be absent? If so, where does this flow handle that case?”
- “Is price read at preview time or locked at order creation? Can it change between those two steps?”
- “Why is this adapter placed inside the `application` module? Is there a deployment constraint requiring it here?”
- “Does this test assert a new requirement or lock down legacy behavior? Is there a ticket/spec to cross-check?”

Good questions **pinpoint what is unknown**. Avoid accusatory pseudo-questions such as:

- “Did you even read the requirements?”
- “Why would you think this works?”
- “Do you know how transactions work?”

When a change truly is required, state it directly along with the reason. Never wrap mandatory blockers in overly polite questions so vague that the author cannot tell they must fix it.

## 8. Technical Disagreements: Debating Evidence and Trade-Offs

Two engineers can read the same requirement and propose different designs. For example:

- Engineer A wants a cache to cut latency.
- Engineer B wants direct database reads to avoid cache invalidation and stale data.

Productive discussion clarifies:

1. **Goals:** latency, consistency, operational cost, or simplicity?
2. **Constraints:** how stale may data be, expected load, instance count, fault tolerance?
3. **Evidence:** benchmarks, production metrics, integration tests, or only assumptions so far?
4. **Trade-offs:** where does each option add complexity, risk, or cost?
5. **Reversal triggers:** which metric or requirement shift would change the choice?

Example comment:

> “Caching cuts repeated reads, yet I don’t see invalidation when product descriptions update. If users must see edits promptly, we need to lock a staleness bound before choosing a TTL. Do we have load numbers or freshness requirements to compare both options?”

This is reasoned feedback—it never accuses the caching proponent of “not understanding consistency.”

### When Should a Disagreement Become a Design Decision Record?

If a choice affects multiple modules, public APIs, data, or operations long-term, capture a brief decision record:

- Context and requirements.
- Options considered.
- Evidence and assumptions.
- Chosen option and rationale.
- Consequences and review triggers.

Code reviews then focus on verifying the PR **implements the agreed decision accurately**, instead of re-litigating the entire architecture line by line.

## 9. Reviewees Also Share Responsibility in the Conversation

Feedback is a two-way exchange. When receiving comments, authors can:

1. **Read to understand before reacting.** Identify whether the comment targets behavior, contracts, or style preference.
2. **Ask for concrete examples when unclear.** “Could you point to an input that breaks this?” is constructive collaboration.
3. **Respond with evidence.** Cite tests, specs, logs, or prior decisions rather than saying “it works.”
4. **Accept and fix when right.** Briefly summarize what changed and which tests were added.
5. **Explain when disagreeing.** Share context, trade-offs, and evidence without guessing the reviewer’s motives.
6. **Agree on thread resolution.** Mark threads resolved only once fixed or accepted by decision—not merely to tidy the UI.

Example responses:

**When agreeing:**

> “Good catch—for prices below the discount, the result went negative. I’ve capped the discount at the base price and added tests for 0, 5,000, and 10,000 VND.”

**When clarifying:**

> “I see the risk you flagged. Right now the endpoint validates SKUs upstream, though nothing enforces that inside the service layer. I’ll add boundary validation here so the use case doesn’t depend on controller checks.”

**When disagreeing:**

> “I kept `LinkedHashMap` because the export contract requires preserving first-seen SKU order. `exportPreservesFirstSeenOrder` tests that guarantee. If we want to drop ordering guarantees, I think we should update the API contract and tests separately.”

You do not have to agree with every comment. What matters is **responding to the argument and evidence**, while staying open to adjusting when new facts emerge.

## 10. Separating Individual Mistakes from Systemic Problems

When the same mistake repeats, merely telling individuals to “be more careful” fails. Ask instead:

- Are requirements clear and easy to locate?
- Is the API easy to misuse?
- Do tests cover critical cases?
- Does CI run the right rules on the right source sets?
- Do reviews allow enough time and reach reviewers with context?
- Does the release workflow incentivize skipping checks?
- Are too many responsibilities or dependencies tangled together for one author to reason about safely?

For instance, if multiple PRs repeatedly forget integer overflow checks in billing math, the team can:

- Introduce a shared money type or safe arithmetic helper.
- Add an appropriate static-analysis rule.
- Add sample boundary tests for arithmetic edge cases.
- Strengthen payment review checklists.
- Add examples to internal guides.

The goal is to **reduce the likelihood of repeated errors**, not ask everyone to memorize one more rule.

### Never Use “Shared Responsibility” to Erase Concrete Ownership

Sharing responsibility does not mean nobody is accountable. Every issue still needs someone to fix it, someone to review it, and someone to resolve disagreements. Yet assigning an owner is not assigning personal blame to whoever uncovered or triggered the situation.

Say instead:

> “The payments team will add overflow checks to the shared currency API and shared boundary tests. Meanwhile, this PR needs that check applied before merging.”

That statement sets **a clear owner and concrete action**, while addressing the recurring systemic root cause.

## 11. Phrases to Avoid and How to Rewrite Them

| Avoid | Why It Fails | Evidence-Based Rewrite |
| --- | --- | --- |
| “This code is dumb.” | Insulting, names no bug | “When `quantity = 0`, the method still creates a line item; the contract requires positive quantities.” |
| “You always forget null checks.” | Sweeping judgment about the person and history | “This branch doesn’t handle an absent `customer`; does the contract allow that state?” |
| “Write clean code.” | Names no concrete standard | “This method queries the database and computes fees together. Can we move queries behind a port and keep fee logic in the policy?” |
| “Isn’t this obvious?” | Neither teaches nor verifies | “The `>` check misses exact `500,000`; current tests only check `499,999`.” |
| “I don’t like this.” | Pure personal preference | “This introduces an extra runtime dependency. I don’t see the benefit yet—could you explain what this abstraction buys us?” |
| “I already told you to fix it.” | Escalates conflict without restating the gap | “The rollback gap on save failure is still present. We need a test proving the reservation reverts before resolving this.” |
| “The author must be held accountable.” | Personalizes failure and ignores context | “This PR needs the order-flow owner to confirm commit ordering and event emission.” |

### Avoid Absolute Language Without Proof

Words like **“always,” “never,” “obviously,”** and **“everyone knows”** make statements fragile and adversarial. Replace them with concrete scope:

- “In this test…”
- “For a request containing field…”
- “When this endpoint is invoked concurrently…”
- “Under the current API contract…”
- “In the module’s active configuration…”

This makes feedback precise and invites others to add missing evidence.

## 12. Handling Misunderstood Tone in Comments

Short written PR comments strip out tone of voice and facial context. A question can read like a command; a gentle suggestion can read like a hard blocker.

When you sense misunderstanding:

1. **Restate the technical concern:** “My concern is emitting the message before the database commit.”
2. **State the concrete impact:** “If the transaction rolls back, consumers receive an event for an order that doesn’t exist.”
3. **Clarify severity:** “This needs addressing before merge because it can corrupt downstream state.”
4. **Invite missing context:** “If an outbox or shared transaction already covers this, could you point me to that config?”
5. **Switch channels when needed:** if threads drag on with competing assumptions, hold a quick call and record the decision back in the PR.

Never let a personal argument drag across dozens of PR comments. Once aligned, document **the decision, owner, and completion criteria** so future readers understand the resolution.

## 13. Quality Reviews Are a Whole-Team Responsibility

Teams can align on practical habits:

- **Authors supply context:** PR goal, scope, risks, and tests run.
- **Reviewers prioritize effectively:** inspect contracts and design first, then implementation details.
- **Both separate facts from assumptions:** ask questions and cite sources when uncertain.
- **Teams share severity vocabulary:** blocker, should-fix, question, and suggestion mean the same thing to everyone.
- **Decision owners are clear:** disagreements over business rules, security, or architecture go to the proper owner.
- **Bugs drive improvements:** add tests, rules, docs, or workflow fixes where possible.
- **Review history stays readable:** key decisions are documented rather than lost in verbal chats.

### Judge Reviews by Outcomes, Not Comment Counts

A reviewer leaving 30 formatting nits did not necessarily deliver a better review than someone leaving 3 comments catching transaction and contract bugs. An author resolving every thread still might not understand the issue unless reasoning was shared.

Better indicators:

- High-impact bugs caught before release.
- Comments backed by evidence with clear completion criteria.
- Reasonable turnaround without pointless argument loops.
- Recurring issues fixed systemically.
- Newcomers growing in codebase and standard mastery.
- Key architectural decisions preserved clearly.

Never turn these indicators into individual leaderboards. Their purpose is improving collaboration and software quality.

## 14. Practice Exercises

### Exercise 1 — Rewriting a Comment

A reviewer writes:

> “You didn’t validate anything. This method is dangerous.”

In code, division accepts `quantity = 0`, and tests only cover `quantity = 1`.

**Task:** Rewrite the comment with condition, impact, contract reference, and proposed action.

**Hint:**

> “When `quantity = 0`, this division throws `ArithmeticException`; current tests only check `1`. Does the contract require positive quantities? If so, let’s reject invalid input at the boundary and add a test for `0`.”

### Exercise 2 — Distinguishing Blockers from Suggestions

A PR has two issues:

- A: the failure branch still returns HTTP 200 with a success payload even after a database rollback.
- B: local variable `tmp` could be renamed to `subtotalVnd`.

**Question:** Which must block merge, and why?

**Hint:** A misleads callers into believing the operation succeeded despite unpersisted data and must be fixed per API contract. B improves readability and fits as a suggestion unless it violates a mandatory convention.

### Exercise 3 — Responding When You Disagree

A reviewer asks to swap `LinkedHashMap` for `HashMap`. The author knows the file-export endpoint must keep SKUs in first-seen order.

**Task:** Write an evidence-backed reply instead of “I prefer `LinkedHashMap`.”

**Hint:**

> “The export endpoint contract guarantees first-seen SKU ordering. `HashMap` doesn’t preserve insertion order, and `exportPreservesFirstSeenOrder` enforces that rule. I recommend keeping `LinkedHashMap`, or updating the API contract and tests separately if we want to drop ordering guarantees.”

### Exercise 4 — Turning Repeated Errors Into Systemic Improvements

Across three consecutive PRs, the team caught currency multiplication overflows on `long`.

**Question:** Beyond telling authors to be more careful, what systemic changes reduce recurrence?

**Hint:** Introduce a shared money type or safe math helper, add static-analysis rules, include overflow boundary tests in templates, update payment review checklists, and document billing guidelines with an assigned owner to verify effectiveness.

### Exercise 5 — Comment Lacking Context

A reviewer writes “Don’t use caching here.” The author cannot tell whether it is mandatory or a personal opinion.

**Question:** What should the reviewer clarify?

**Hint:** State freshness requirements, load assumptions, impact of stale data, existing evidence or assumptions, and comment severity. If undecided, reframe as a comparison question and document the team’s choice once agreed.

## 15. Pre-Send Feedback Checklist

- **Is it about code or the author?** Strip labels like sloppy, weak, or clueless.
- **Are location and reproduction conditions stated?** Name the branch, input, or call path.
- **Is it anchored to a contract or rule?** Avoid pure personal preference.
- **Is impact explained?** How are users, data, security, operations, or maintainability affected?
- **Is the request actionable?** Fix, add tests, clarify contract, or supply evidence?
- **Does severity fit?** Reserve blockers for issues that truly must stop merge.
- **Is certainty stated honestly?** Distinguish observations, inferences, and assumptions.
- **Is there room for missing context?** Ask questions when information is incomplete.
- **Can an example or test clarify it?** Concrete evidence beats broad claims.
- **If recurring, is there a systemic fix?** Avoid merely telling people to be more careful.

## 16. Key Takeaways

**Feedback based on code and impact rather than judging people** turns code review into collaborative problem-solving. State what you observed, reference the contract, explain consequences, and propose verifiable next steps. Separate mandatory requirements from suggestions, express certainty honestly, and resolve disagreements using evidence and trade-offs. When mistakes repeat, strengthen APIs, tests, tooling, or workflows alongside fixing the immediate bug. This style of collaboration keeps **technical standards high, supports shared learning, and sustains joint accountability for code quality**.
