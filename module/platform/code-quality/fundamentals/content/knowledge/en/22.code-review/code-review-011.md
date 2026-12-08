# Resolving Disagreements Based on Contracts, Conventions, and Evidence

In a pull request, the author wants to use `>` because “a threshold must be exceeded to apply”; the reviewer reads the spec saying “from 500,000 and up” and argues `>=` is required. One person prefers returning `null` to indicate not found; another wants `Optional`. Both are experienced, both want to protect quality, yet the exchange begins turning into an argument over personal style.

Code review adds value when disagreements are grounded in **contracts to preserve, agreed conventions, and verifiable evidence**. The goal is not proving who is right through seniority or stronger wording; the goal is making decisions that keep source code reliable, understandable, and easy to change.

In the **Code Review** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on resolving disagreements during review. The material aligns with the module's objective: understanding the attributes that determine whether source code is **reliable, understandable, and easy to change**.

A good review does not mean everyone always agrees. It means disagreements are clarified, weighed accurately for risk, resolved by the accountable owner, and documented when decisions have lasting impact.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish disagreements over contracts, correctness, conventions, maintainability, performance, and security.
2. Identify the authoritative source for a decision instead of relying on personal opinion.
3. Turn vague remarks into verifiable questions or requirements.
4. Use tests, minimal reproductions, specs, analyzers, and measurements fitting the kind of disagreement.
5. Respond to reviews professionally, defending positions with reasoning while remaining open to new evidence.
6. Classify severity, identify decision owners, and handle unresolved disagreements.
7. Record important decisions to avoid repeating the same debate in future changes.

## 1. What Kinds of Disagreements Happen in Code Review?

Before debating, identify **what the two sides actually disagree on**. The same comment “we should do it this way” can contain very different kinds of issues.

| Disagreement Type | Question to Answer | Usually Appropriate Verification Source |
| --- | --- | --- |
| **Contract / correctness** | Which behavior was promised? Which inputs and outputs are valid? | Approved spec, API contract, business rules, tests with valid oracles. |
| **Compatibility** | Will existing callers or legacy data keep working? | Versioning policy, schemas, compatibility tests, consumer inventory. |
| **Convention** | Which style or structure has the team agreed on? | Formatter, linter, coding standard, ADR, or project guidelines. |
| **Maintainability** | Which option clarifies responsibilities and future changes? | Usage examples, dependency scope, change history, domain model. |
| **Performance** | Which option is faster for the workload needing support? | Reproducible benchmarks, profilers, production metrics, and resource limits. |
| **Security / reliability** | Which path could leak data, lose data, or leave invalid state? | Threat model, security policy, reproduction, tests, and flow analysis. |
| **Personal preference** | Which writing style does the reviewer prefer? | No mandatory evidence yet; weigh practical benefit and current conventions. |

A disagreement can span multiple categories. For instance, changing `null` to `Optional.empty()` both alters a Java signature and affects source compatibility and caller contracts. Debating only “`Optional` is cleaner” fails to address those impacts.

### Do Not Apply One Standard to Every Kind of Disagreement

- Defects distorting money, access control, or data state require evidence on **contracts and impact**.
- Automated formatting violations should be handled by formatters, not turned into aesthetic debates.
- Optimization proposals need measurements from a fitting workload; intuition can generate hypotheses, not conclusions.
- Naming choices with multiple acceptable options can be settled by team conventions without proving one name is “the sole right one.”

## 2. Identifying the Authoritative Source: Contracts Before Taste

When two people interpret differently, the first question should not be “who has more seniority?” but **which promise is this decision serving, and who has authority to confirm that promise?**

### Sources Commonly Checked

1. **Mandatory rules and constraints:** security policies, legal/compliance, privacy, safety requirements, or customer-signed SLAs.
2. **External contracts:** API schemas, protocols, data formats, published behaviors, and compatibility policies.
3. **Approved business requirements:** rules, boundary cases, definitions of done, and exceptions.
4. **Active architecture/design decisions:** ADRs, module standards, ownership or operational decisions.
5. **Tests and execution evidence:** contract tests, regression tests, reproductions, sanitized logs/traces.
6. **Team conventions:** naming, formatting, package layout, API usage, and review standards.
7. **Technical rationale and taste:** readability, familiarity, perceived simplicity.

This is a **checklist of sources to consult**, not a rigid mechanical order for every situation. For instance, an old test may conflict with a new contract; an ADR may have been superseded; an internal guideline cannot override mandatory security requirements. Verify **the active source, applicable scope, and owner**.

### What If Sources Conflict?

Suppose the API spec says `preferredName` is required, while the README example omits it. You cannot pick one randomly. Determine:

- Does the spec match the supported version?
- Is the README an outdated example or meant for another endpoint?
- Which contract do real consumers rely on?
- Who owns the API and has authority to confirm changes?
- If the contract must change, is a new version or transition phase needed?

If no answer exists yet, mark this as an **open contract ambiguity** and ask the owner to confirm. Never quietly treat the current implementation as the new specification.

## 3. Running Example: Disagreement Over a Boundary Condition

Suppose the confirmed shipping-fee contract states:

- Basket subtotal is non-negative.
- Baskets totaling **from 500,000 currency units and up** get free shipping.
- Below the threshold, the standard fee is 30,000.

This is an illustrative rule, not a real tariff table.

Implementation in the pull request:

```java
public final class ShippingFeePolicy {
    private static final long FREE_FROM = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeMinor(long basketMinor) {
        if (basketMinor < 0) {
            throw new IllegalArgumentException(
                    "Basket amount must be non-negative");
        }
        return basketMinor > FREE_FROM ? 0L : STANDARD_FEE;
    }
}
```

The author explains: “Orders must exceed 500,000 for free shipping.” The reviewer says: “The spec says **from 500,000**, so right at the threshold must also be free.”

This is no longer a debate over style. The two expressions produce different results at one exact value:

| `basketMinor` | Contract “from 500,000” | Current Code Using `>` |
| ---: | ---: | ---: |
| 499,999 | 30,000 | 30,000 |
| 500,000 | 0 | 30,000 |
| 500,001 | 0 | 0 |

### What Evidence Resolves This?

First is the **approved contract source**. If “from 500,000” is authoritative and inclusive of the threshold, the code needs `>=`. Then add boundary tests turning the contract into executable evidence:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeImmediatelyBelowThreshold() {
        assertEquals(30_000L, policy.feeMinor(499_999L));
    }

    @Test
    void waivesFeeAtExactlyTheThreshold() {
        assertEquals(0L, policy.feeMinor(500_000L));
    }

    @Test
    void waivesFeeImmediatelyAboveThreshold() {
        assertEquals(0L, policy.feeMinor(500_001L));
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.feeMinor(-1L));
    }
}
```

Corresponding implementation:

```java
return basketMinor >= FREE_FROM ? 0L : STANDARD_FEE;
```

Tests are not a self-standing source of truth: they are written **from the confirmed contract**. If the requirement genuinely changes to “greater than 500,000,” tests must update to match that decision. Do not let an old test force the system to keep running a validly replaced rule.

### When the Specification Is Unclear

If docs only say “meets the threshold” without stating whether 500,000 is included, the review should ask:

> “At exactly 500,000, does the customer get free shipping? We need to confirm the boundary rule before locking in `>` vs. `>=`.”

While awaiting confirmation, do not turn either side's guess into a decision. If the change blocks release, identify the business owner and when a response is needed.

## 4. Matching the Right Kind of Evidence to the Right Question

A comment may cite “tests are green,” “analyzer flagged,” “benchmark is faster,” or “running in production.” Yet **evidence is valid only within the scope of what it measures or checks**.

| Evidence Type | Useful for Verifying | Limitations to Remember |
| --- | --- | --- |
| Approved spec/contract | Behavior that must be met. | May be outdated or ambiguously phrased; confirm version/owner. |
| Unit tests with independent expecteds | Pure rules, boundaries, exceptions. | Does not verify DB, network, or real consumers on its own. |
| Integration/contract tests | Component interactions and protocols. | Covers only configured environments and tested scenarios. |
| Minimal reproduction | A defect reproducible with specific inputs. | One reproduction does not cover every case. |
| Compiler/type checker | Syntax errors, type errors, some language constraints. | Does not prove business logic is right. |
| Static analyzer | Bug patterns and some data-flow paths. | Has false positives/negatives; depends on rules and models. |
| Benchmark/profiler | Cost on measured workload, environment, and config. | Do not extrapolate to other workloads without grounds. |
| Production metrics/logs/traces | Observed behavior in a concrete environment. | Inspect sampling, timeframe, config, privacy, and representativeness. |
| Coding conventions/formatters | Presentation and agreed team rules. | Cannot decide contracts or fix business bugs. |

### Evidence Must Answer the Specific Question

Examples:

- “Can this branch dereference `null`?” → trace paths, annotations, analyzer output, and suitable null-input tests.
- “Does this break V1 API?” → compare schema/behavior against contract and run consumer/provider tests.
- “Is the new way faster?” → reproducible benchmark on representative workload or controlled production measurement.
- “Should this variable be renamed?” → read context, conventions, and clarity at callers; benchmarks or tests may not be needed.

There is no need to pile on links or screenshots. A short, well-scoped, easy-to-run reproduction beats a long debate paragraph.

## 5. Distinguishing Team Conventions from Personal Preferences

Not every disagreement needs a test. Compare two snippets:

```java
if (request == null) {
    throw new IllegalArgumentException("request is required");
}
```

and:

```java
Objects.requireNonNull(request, "request");
```

In one context, they express the same intent; yet the exception type and message differ, so **they must not be treated as equivalent by default** if callers rely on the error contract. If debating presentation inside a private helper with no special constraints, team conventions or whichever reads more clearly may decide.

### Tools Should Settle What Can Be Automated

- Formatters decide indentation, spacing, braces, and import order per config.
- Linters check naming rules, complexity, or agreed patterns.
- Compilers and builds catch API incompatibilities at compile time.
- Test/contract checks guard critical behaviors.

Once a formatter is the repository standard, review comments like “I prefer braces on the next line” should not recur. Let tooling enforce consistency. Human reviews belong to **semantics, design, risks, and things tools cannot understand**.

### When No Convention Exists Yet

Do not turn a reviewer's preference into a “team rule” mid-PR. You can:

1. State concrete benefits of the proposed style.
2. Ask whether the team needs an agreed convention.
3. If the decision has broad impact, document it in guidelines/ADRs and apply consistently in appropriate changes.
4. Do not demand fixing all legacy code in an unrelated PR without a migration plan.

A convention helps when it reduces repetitive decisions and improves readability; it becomes baggage when applied mechanically across differing contexts.

## 6. How to Write Actionable Review Comments

A good comment helps the recipient see **what is happening, why it matters, and what the next step is**.

### Suggested Structure

1. **Observation:** point to the specific snippet or behavior.
2. **Basis:** which contract, convention, data, or reproduction applies?
3. **Impact:** if unchanged, what could happen?
4. **Proposal:** what fix, test, confirmation, or recorded decision is needed?

Example of a constructive comment:

> **Blocking —** The shipping-fee spec says “from 500,000,” so exact threshold values must be free. With `>` currently, `500_000` still gets charged 30,000. Suggest switching to `>=` and adding an exact-threshold test to preserve this contract.

This comment specifies severity, basis, reproducing input, wrong output, and required change.

Vague comment:

> “This logic is wrong. Fix it.”

The recipient cannot tell if the error is in the contract, implementation, style, or personal expectations. When unsure, ask a question rather than asserting.

### One Comment Should Hold One Main Issue

Avoid packing into a single comment:

- Boundary condition bug.
- Variable rename.
- Extract method.
- Rewrite all tests.
- Upgrade library.

When demands mix, authors struggle to tell what blocks merge and reviewers struggle to confirm what is resolved. Split comments or file a follow-up issue if a suggestion lies outside the current change scope.

### Use Questions When Evidence Is Incomplete

Example:

> “I don't see a test yet for provider timeout after receiving the request. Does the current retry contract guarantee idempotency? If not, I think we should confirm that before adding automatic retries.”

This surfaces risk and asks for clarity without assuming the author missed a guaranteed rule.

## 7. Comment Severity: What Actually Blocks Merge?

If every comment is labeled “blocking,” the team cannot tell dangerous bugs from improvement ideas. If no comment is marked with severity, an author may overlook a critical issue.

A simple classification:

| Severity | Meaning | Example |
| --- | --- | --- |
| **Blocker** | Severe defect or risk; must be resolved before merge/release per team policy. | Wrong money, breaking supported API, leaked secrets, data loss, race creating invalid state. |
| **Major** | Significantly impacts correctness, maintainability, or operability; needs resolution or explicit decision. | Missing test for critical error branch, incompatible dependency change. |
| **Suggestion** | Worthwhile improvement option that need not block the change. | Extracting a helper to reduce duplication or clarifying a name. |
| **Nit / style** | Minor detail usually handled by formatters or conventions. | Whitespace, blank lines, wording with no semantic impact. |

Exact severity names and merge-blocking authority depend on repository policy. A blocker comment must state **impact and conditions to clear it**. Never use high severity merely to force personal preference.

### Severity Is Not the Sole Priority Order

One issue may be severe yet unlikely; another frequent yet low-impact. Review considers **probability, impact, detectability, and scope**. Still, security, legal, or safety constraints can require immediate fixes regardless of frequency.

If a comment does not block merge, clarify whether it can be handled in this PR or filed as a follow-up issue. Avoid letting a suggestion turn into an implicit obligation after approval.

## 8. How Authors Respond to Disagreements

Authors do not have to agree with every comment, yet must **address the substance** and show how the comment was handled.

### A Helpful Reply Typically Includes

- Status: fixed, not fixed, needs clarification, or follow-up proposed.
- Basis: link/spec/test/reproduction or brief technical explanation.
- Change scope: commit or location updated if applicable.
- Residual items: what risks remain and who needs to decide.

Example:

> “Switched to `>=` and added a test at 500,000 per section 3.2 of the fee contract. Cases 499,999 and 500,001 are also kept to guard both sides of the threshold.”

When disagreeing:

> “I understand the suggestion to use `Optional` for missing data. However, this is a public method called by SDK V1 whose contract currently returns `null`. Changing the return type would break source compatibility. I suggest adding a new method returning `Optional` and keeping the old one during deprecation. If the goal is changing the contract immediately, I'll need versioning confirmation from the API owner.”

This reply gives reasons and options; it does not shut down discussion with “I've always done it this way.”

### Avoid Dead-End Replies

- “Works on my machine” does not substitute for reproducing in supported environments/versions.
- “Tests are green” settles nothing if tests do not exercise the debated behavior.
- “It's my code” is not a reason to refuse review.
- “You're more senior so I'll follow you” does not confirm a contract.
- Silently clicking resolve gives no indication whether the issue was fixed or ignored.

## 9. End-to-End Disagreement Resolution Workflow

```mermaid
flowchart TD
    A["Comment states specific issue"] --> B["Classify: contract, convention, risk, or preference"]
    B --> C["Find authoritative source and evidence"]
    C --> D{"Clear enough to decide?"}
    D -->|Yes| E["Choose option and document rationale"]
    D -->|No| F["Reproduce / add test / ask owner"]
    F --> C
    E --> G["Author updates code or logs follow-up"]
    G --> H["Reviewer confirms issue is resolved"]
    H --> I["Resolve comment / record long-term decision"]
```

### Step 1 — State the Disagreement as a Testable Claim

Instead of “this design is bad,” state specifics: “the service depends directly on the HTTP client, so unit tests require network access and cannot swap providers independently.”

### Step 2 — Classify

Is this a contract defect, security risk, convention violation, or maintainability suggestion? Classification determines appropriate evidence and severity.

### Step 3 — Verify Source and Scope

Confirm spec version, API scope, conventions, JDK, configs, or workload. Never cite an obsolete document.

### Step 4 — Produce Minimal Evidence

If debating logic, add a small test. If performance, benchmark the right workload. If API, run contract tests. If style, run the formatter. Create only the measurement needed to distinguish the two options.

### Step 5 — Decide and Document

The contract owner confirms rules; the API owner decides versioning; security owners confirm security risks; the team aligns on conventions. A single reviewer does not automatically hold authority to change product policies or public promises.

### Step 6 — Confirm Resolution

Reviewers verify the new edit or evidence, then resolve the comment per process. If out-of-scope work remains, create a tracked follow-up with owner and completion criteria; never let a blocker vanish from review without a decision.

## 10. When Two Sides Have Conflicting Evidence

Having tests or logs does not automatically end disagreement. Evidence can differ because:

- Tests target a different version.
- Local and CI environments use different configurations.
- Feature flags, timezones, data, or permissions differ.
- Tests mock a dependency while production hits a real provider.
- Logs are sampled, metrics lag, or reproductions do not match the same state.
- The spec was updated yet tests/README were not.

### How to Resolve

1. State **conditions producing each result**: commit, version, environment, inputs, flags, timestamps.
2. Reproduce under identical configuration or build a shared fixture.
3. Inspect what tests assert; do expected values have an independent source?
4. Determine which evidence directly answers the contested contract.
5. If canonical sources conflict, invite the contract/design owner to confirm and update the source.
6. Record the conclusion, limits, and tests to add.

Never cherry-pick evidence just because it supports your favorite approach. If production exhibits behavior differing from the spec, that may be a **production bug**, not an automatic reason to rewrite the spec.

### Example of Conflicting Benchmarks

The author says Option A is faster at 20 ns locally; the reviewer says Option B is faster in production profiling. Before arguing:

- Do both measurements share the same workload, input distribution, and JDK?
- Did the benchmark warm up, fork, and consume results properly?
- Did the profiler measure this snippet or overall I/O and queue time?
- Does the difference matter to system latency/throughput?
- Are there new memory, allocation, or complexity costs?

If the difference does not affect operational targets, pick the simpler option per convention. If it affects SLOs, design a representative benchmark/experiment and decide from results.

## 11. When to Talk Synchronously or Escalate

Most small disagreements resolve inside review threads. Synchronous discussion or owner escalation makes sense when:

- Both sides interpret a critical contract differently.
- Comments bounce back and forth multiple rounds without generating new evidence.
- Security, data, or compatibility risks lie beyond the reviewer's scope.
- The decision spans multiple modules/teams or sets a new convention.
- Release timelines demand someone accountable for accepting risk.

### A Brief Meeting Should Yield Clear Outputs

1. State the disagreement in one sentence.
2. List sources and evidence each side uses.
3. Pinpoint where agreement breaks down: contract, facts, or trade-offs.
4. Identify the authorized decision maker if needed.
5. Record decision, assignee, and verification conditions in the PR/ADR/issue.

Escalation is not “bringing in someone higher up to win.” The goal is **routing the decision to the owner of the risk or contract**. Whoever is invited needs concise context and concrete questions, not just a huge debate thread.

### If Unresolved Before the Deadline

- For blockers on correctness, security, data, or compatibility: keep unapproved status per team policy until an accountable decision is made.
- For suggestions not affecting contracts: log follow-up and proceed if the team agrees.
- For intentionally accepted risks: record who accepted, scope, mitigations, and review date.

Never treat “reviewer got tired” or “deadline is near” as evidence that a risk disappeared.

## 12. Recording Decisions to Prevent Repeat Debates

Not every comment needs an ADR. Yet decisions affecting multiple modules, public APIs, data, or operations should be recorded somewhere discoverable.

Short ADR example:

```markdown
# ADR-012: Preserve free-shipping contract at threshold

Status: Accepted

## Context
The quoting API specifies orders from 500,000 and up receive
free shipping. A PR used the condition > 500,000.

## Decision
The business condition is basketMinor >= 500_000.

## Evidence
Pricing spec confirmed by business owner.
JUnit tests verify 499_999, 500_000, and 500_001.

## Consequences
All adapters/APIs must preserve identical semantics.
Threshold changes require review with pricing policy owner.
```

This is an **illustrative** ADR, not a real project decision. ADRs need status, date, owner, and links to superseding records when decisions change. Do not copy an example and treat it as a real product contract source.

### Settled Comments Do Not Need Long Documents

If an issue is merely naming a private helper and the team has conventions, resolving in the PR suffices. If a decision changes APIs, schemas, retry policies, or business rules, document it in the appropriate contract doc/ADR so future consumers do not have to mine comment history.

## 13. Anti-Patterns in Review Disagreements

**Using seniority instead of evidence.** “I've written Java for ten years so this is right” explains neither behavior, contracts, nor trade-offs. Experience helps form hypotheses, yet grounding is still required.

**Turning preferences into blockers.** A naming choice differing from the reviewer's taste does not make code wrong. Without conventions or clear impact, leave a suggestion or discuss guidelines separately.

**Citing “best practice” without context.** Best practices for one library, workload, and organization may not fit elsewhere. State the concrete problem and applicability conditions.

**Citing only green tests.** Tests can miss cases, use flawed mocks, or copy expected values from implementation. Inspect which contract tests protect.

**Moving goalposts mid-discussion.** First asking to fix correctness, then demanding a full architectural rewrite after fixes arrive. New requirements need separate rationale and scope.

**Bundling multiple requests into one comment.** Recipients struggle to see what is mandatory and reviewers struggle to verify completion.

**Resolving comments without a reply.** Erases risk tracking without resolving the disagreement.

**Re-reviewing settled points after a decision.** Without new evidence or requirements, respect active decisions; if new info exists, state what changed.

**Using review to demand out-of-scope rewrites.** If a suggestion is unnecessary to guard the PR's contract, file a separate issue and prioritize by risk.

**Attacking people instead of evaluating code.** “You don't understand the system” does not locate bugs. Describe paths, facts, and impacts.

## 14. Checklist for Reviewers and Authors

### Reviewer

1. Have I identified whether this is contract, convention, risk, or preference?
2. Can I point to a specific line, input, path, or behavior?
3. Is the source I cite still active and the right version?
4. Does my evidence directly address what I am asserting?
5. Is the blocker level proportional to impact and team policy?
6. Does my comment state a clear proposal or question?
7. Am I asking for out-of-scope edits without explaining why?
8. If this is a long-term decision, should it be recorded in an ADR/contract?

### Author

1. Have I understood the comment and disagreement type?
2. Can I reproduce or cite the relevant contract source?
3. If disagreeing, have I explained impacts and trade-offs?
4. Do tests have independent expecteds covering the contested case?
5. Have I clearly stated fixed, unfixed, or needing owner decision?
6. Has the reviewer confirmed the comment before resolving?
7. Are residual risks tracked as follow-ups with owners?

### Both Sides

- Focus on **behavior and evidence**, not attributing motives to people.
- Separate blockers from suggestions.
- Use the same version, environment, and assumptions when verifying.
- Be willing to update views when stronger evidence appears.
- Record decisions clearly enough that future readers understand why the option was chosen.

## 15. Self-Check Questions

**Question 1.** The reviewer asks for `>=` because the spec says “from 500,000,” while the author wants `>` reading it as “exceeding threshold.” Where should they start?

*Hint:* Confirm the contract source and meaning right at the threshold; then write tests for 499,999, 500,000, and 500,001. Do not settle by seniority.

**Question 2.** A formatter is configured in CI yet the reviewer still blocks the PR because braces do not match personal preference. What is an appropriate handling?

*Hint:* Let the formatter and agreed conventions decide. Start a separate discussion only if a real readability issue exists or the team wants to change shared standards.

**Question 3.** The author says “all tests are green,” while the reviewer notes there is no test for timeout after upstream accepted a transaction. Who needs to supply what evidence?

*Hint:* The reviewer states the contract and retry/duplicate risk; author and reviewer inspect the contract, add an error-path test at the right layer, and verify idempotency. Passing existing tests does not answer an unexecuted case.

**Question 4.** Two benchmarks yield opposite results. Should you pick the result favoring your preferred option?

*Hint:* No. Compare workloads, JDKs, warm-up, forks, environments, input distributions, and measurement setup; redesign a reproducible benchmark if performance truly matters.

**Question 5.** One comment suggests renaming a private method and one comment flags an API response violating schema. Should both be marked blockers?

*Hint:* Usually not. Schema violations can break consumers and must follow contract; renaming a private method is typically a suggestion unless clear impact dictates otherwise.

**Question 6.** Reviewer and author each have tests showing different outcomes. What should be checked?

*Hint:* Where each test's expected values come from, whether versions/fixtures/configs match, whether tests use different mocks or implementations, and what contract the owner confirmed.

**Question 7.** An API decision is settled inside a PR yet will affect many consumers going forward. Should an ADR be written?

*Hint:* If the decision is long-lived or impacts compatibility, record it in contracts/ADRs and link the PR; not every small comment needs an ADR.

## Key Takeaways

- **Disagreements must be classified before resolution.** Contracts, conventions, maintainability, performance, and preferences require different kinds of evidence.
- **Authoritative sources determine what must hold.** Tests and implementations must be verified against requirements, versions, and owners; they do not automatically become truth.
- **Good comments state observations, basis, impact, and proposals.** When unsure, ask verifiable questions instead of making vague assertions.
- **Severity must reflect risk.** Blockers are for issues requiring resolution before merge per policy; suggestions must not become hidden mandates.
- **Authors and reviewers share responsibility for clarity.** Reply with evidence, confirm decisions, and resolve only once issues are addressed or risks are formally accepted.
- **Record long-term decisions in the right place.** ADRs, API contracts, and tests save future contributors from repeating the same debates.

**Question before asking for a fix:** “Which contract or convention am I protecting, what evidence shows the current change violates it, and what concrete step can the author take to verify or resolve the issue?”
