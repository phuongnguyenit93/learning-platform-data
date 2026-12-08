# Keeping Changes Focused Enough for Others to Review

A pull request is opened to fix the free-shipping rule. When the reviewer opens the diff, they see all at once: thousands of lines reformatted by a formatter, a class split into multiple services, a price-threshold condition changed, a migration adding a database column, a library version bump, and some logging deleted. Each change may have its own reason, yet the reviewer must figure out which part actually fixes the bug, which part only restructures, and which part could affect live data.

When scopes are mixed, evaluation becomes harder: reviewers struggle to identify intent, spot defects inside a large diff, and map which tests guard which behaviors. If an issue is found, tracing root causes and reverting also take more effort.

**Keeping changes focused enough for others to review** means designing a change set with a clear purpose, closely related parts, and a scope tight enough for reviewers to grasp its impact. That does not mean every pull request must be tiny. A change spanning multiple files to keep a contract consistent can still be a good review unit; conversely, a few-line PR hiding multiple out-of-scope effects remains hard to evaluate.

In the **Code Review** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, how changes are organized directly impacts the ability to build code that is **reliable, understandable, and easy to change**. Effective reviews help others check the problem, fix rationale, new behavior, risks, and verification evidence.

After this lesson, you will be able to:

- Recognize diffs mixing multiple independent goals and explain why that raises review cost.
- Choose change boundaries around one describable purpose rather than mechanically chasing line counts.
- Separate behavior-preserving refactors from feature changes, bug fixes, and infrastructure edits.
- Split work into ordered commits or pull requests while keeping intermediate states safe.
- Know when migrations, APIs, configs, tests, and production code must be reviewed together.
- Write PR descriptions, supply evidence, and guide reviewers through diffs.
- Reduce noise from formatters, generated code, lockfiles, and unrelated edits.
- Evaluate scope by risk, cohesion, and verifiability.

## 1. What Is a Reviewable Change?

A reviewable change lets reviewers answer core questions without reconstructing the entire development history:

1. **What problem is being solved?**
2. **What is the intended change?**
3. **Which parts of the system are affected?**
4. **Where do before and after behaviors differ?**
5. **What evidence shows the change is right and does not break related parts?**
6. **What risks or unchecked areas remain?**

A good change set can span many files, or even multiple modules, if together they execute one coherent change. For instance, renaming an API field may require updating DTOs, mappers, controllers, docs, contract tests, and internal clients. Splitting these files into PRs that cannot integrate independently can strip reviewers of context or create broken half-states.

Conversely, a few-line PR that simultaneously alters a price threshold, refund policy, and timeout handling may hold three distinct business decisions. **Diff size signals reading cost; goal cohesion determines whether scope is sound.**

### Three Properties of a Focused Change

- **Single clear purpose:** describable in one concrete sentence, e.g., “reject checkout when shipping fee is negative.”
- **Justified interdependent parts:** files and commits in the diff together complete that goal.
- **Verifiable:** reviewers know which tests, checks, or evidence confirm the behavior.

“Refactor entire checkout” may be too broad a goal if it mixes API changes, pricing policies, transactions, and notifications. Yet if a change must move multiple components to uphold one invariant, keeping them in one PR can be the right choice.

## 2. Defining Scope by Goal, Not by File Count

Consider a requirement: “Orders with subtotal from 500,000 VND and up get free shipping.”

Related tasks might include:

| Task | Purpose | Can It Be Independent? |
| --- | --- | --- |
| Add tests for current threshold | Document behavior and boundary conditions | Can be a separate prep step |
| Restructure fee-calculation class | Clarify responsibilities, preserve behavior | Can be split if tests protect enough |
| Change condition from `>` to `>=` | Fix behavior right at the threshold | Can be a dedicated functional change |
| Add regional policy | Expand business rules | Usually a separate goal |
| Format entire repository | Standardize presentation | Should have a separate plan |
| Upgrade database driver version | Change infrastructure dependency | Needs separate rationale and verification |

Not every row in the table must become a separate PR. This is a breakdown to help teams spot distinct decisions being bundled together.

### A Useful Scope-Summary Sentence

Try completing:

> This PR changes ______ in order to ______; the behaviors ______ remain unchanged and are verified by ______.

Example:

> This PR extracts the shipping-fee policy out of `CheckoutManager` so pricing rules can be tested independently; current thresholds and outputs remain unchanged, verified by tests below, at, and above the threshold.

If scope cannot be stated like that, the goal may be too broad or still unclear.

## 3. Why Large Diffs Raise Cognitive Cost

Reviewers do not just read line by line. They must build a mental model of data flows, decisions, and change impacts. A wide diff increases several costs:

- **Signal-hunting cost:** separating substantive edits from whitespace-only lines.
- **Context-switching cost:** jumping from pricing logic to unrelated migrations, configs, or logging.
- **Interaction-checking cost:** understanding multiple goals to tell whether they interact.
- **Verification cost:** mapping each requirement to its matching test.
- **Regression-detection cost:** edits in one place get buried under changes elsewhere.
- **Feedback cost:** reviewers take longer to comment, and authors struggle to tell what needs fixing.
- **Revert cost:** when one goal has defects, it may be impossible to revert without breaking the rest.

That is why large diffs typically take more review passes. Yet one cannot conclude “smaller diff is always better”: splitting an atomic change into PRs whose intermediate states fail to run also increases risk.

### Signal and Noise in a Diff

```text
A readable diff:
  - goal is clearly stated
  - related edits are grouped close together
  - tests for new behavior are present
  - unrelated parts stay out of scope

A noisy diff:
  - bulk formatting mixed with logic
  - unplanned bulk renames
  - unexplained edits to generated files
  - unrelated dependency updates
  - fixing old warnings outside the goal
```

“Noise” here does not mean those lines lack value. A migration or lockfile can be crucial, yet without explaining its link, reviewers struggle to separate it from accidental edits.

## 4. Java Example: A PR Mixing Refactor and Behavior Change

Suppose the current version is:

```java
final class ShippingFeePolicy {
    long fee(long subtotalVnd, boolean vip) {
        if (vip || subtotalVnd > 500_000L) {
            return 0L;
        }
        return 25_000L;
    }
}
```

The new requirement is **orders of exactly 500,000 VND also get free shipping**. The needed functional edit is simply `>` to `>=` plus boundary tests.

Yet the author packs all of these into the same PR:

- Renames `ShippingFeePolicy` to `DeliveryPricingEngine`.
- Moves it to another package.
- Creates a new interface and factory.
- Renames parameters and all variables across many files.
- Formats the entire module.
- Changes the threshold condition.
- Adds an unrequested delivery-region configuration.

Reviewers must separate **the threshold bug fix** from **architectural changes** and **the new policy**. If tests only check 400,000 and 600,000 VND, the bug at 500,000 VND can still slip through.

A more focused organization could be:

1. Add tests confirming old behavior and current boundaries.
2. Extract methods or classes with identical behavior, if refactoring is truly needed.
3. In a separate change, switch `>` to `>=` and add exact-threshold tests.
4. Put regional policy into separate work once requirements and contracts are clear.

These steps should become independent PRs only if each post-merge state still builds, passes tests, and deploys safely. If splitting the class and fixing the threshold must happen simultaneously to avoid a broken intermediate state, keep them together yet present the two parts clearly in diff and tests.

## 5. Separating Refactors from Functional Changes

**Refactors** alter internal structure while intending to preserve observable behavior. **Functional changes** alter outputs or contracts. Mixing both makes it hard for reviewers to tell whether a difference is intentional or an accidental bug.

Example, refactor:

```java
final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 25_000L;

    long fee(long subtotalVnd, boolean vip) {
        return isFreeShipping(subtotalVnd, vip)
                ? 0L
                : STANDARD_FEE_VND;
    }

    private boolean isFreeShipping(long subtotalVnd, boolean vip) {
        return vip || subtotalVnd > FREE_THRESHOLD_VND;
    }
}
```

In this step, the condition stays `>`. If the initial goal is preserving behavior, switching to `>=` in the same change stops it from being a pure refactor.

Subsequent functional change:

```java
private boolean isFreeShipping(long subtotalVnd, boolean vip) {
    return vip || subtotalVnd >= FREE_THRESHOLD_VND;
}
```

And boundary tests:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void exactThresholdIsFreeAfterPolicyChange() {
        assertEquals(0L, policy.fee(500_000L, false));
    }

    @Test
    void amountBelowThresholdPaysStandardFee() {
        assertEquals(25_000L, policy.fee(499_999L, false));
    }

    @Test
    void vipReceivesFreeShipping() {
        assertEquals(0L, policy.fee(100_000L, true));
    }
}
```

Separated this way, reviewers can judge structure first and business change in the next step. However, **never force every refactor and bugfix into two PRs if the refactor PR cannot merge safely or if preserved behavior cannot be established**. Keep them in one PR split into clearly described commits if technical coupling requires them to move together.

## 6. Choosing PR Size by Comprehensibility and Verifiability

There is no universal line limit for every repository. A 500-line PR updating auto-generated data can be easy to check given the generator source and explained diff. An 80-line PR changing an authorization algorithm may require far deeper review.

Use signals like these:

| Signal | Question |
| --- | --- |
| Changed files and lines | Can reviewers read it thoroughly in reasonable time? |
| Independent goals | Can one part be split off while keeping a valid state? |
| System layers touched | Does it change API, DB, queue, UI, and ops simultaneously? |
| Business complexity | Are there many new rules or boundary conditions? |
| Risk | Does the change touch money, permissions, data, or concurrency? |
| Testability | Can each behavior be mapped to corresponding tests? |
| Dependency breadth | Must reviewers read many unrelated components to understand it? |

Some teams pick review-time targets or diff-size warnings. Those numbers should be **prompts for discussion**, not rigid laws. If a PR exceeds the target, examine why: is the change genuinely large, or is there formatting noise, generated files, or mixed goals?

### Signs a PR Has Grown Too Broad

- The PR description contains multiple “also…” sentences.
- The title uses vague words like “cleanup,” “misc fixes,” or “improve everything.”
- Tests change for behaviors not mentioned in the goal.
- Many files change only formatting or names without rationale.
- Reviewers keep asking “how does this relate to the requirement?” in multiple spots.
- The author cannot explain why the parts must merge together.

A broad PR can still be justified when the change is a cross-system migration or an indivisible contract change. In that case, elevate description quality, reading order, tests, and evidence accordingly.

## 7. When to Split into Multiple Commits vs. Multiple PRs

These two tools solve different problems:

- **Multiple commits in one PR:** keep a single merge target while letting reviewers walk through changes step by logical step.
- **Multiple PRs:** separate goals that can be developed, reviewed, and integrated independently.

For example, refactoring a checkout class might have commits:

```text
1. Add characterization tests for current checkout behavior
2. Extract shipping fee calculation without changing behavior
3. Inject clock and receipt ID source
4. Update service wiring and remove obsolete fields
5. Add tests for the new shipping threshold behavior
```

If early commits build and pass tests, reviewers can read sequentially. If commit 2 only builds after commit 4 due to a missing class, a commit sequence can still help yet must be explained; do not pretend each commit is a complete state.

### One PR or Multiple PRs?

| Condition | Organization That May Fit |
| --- | --- |
| Single goal, tightly coupled files | One PR, commits split by step |
| Behavior-preserving refactor mergeable independently | Refactor PR first, feature PR after |
| Contract and all consumers must update together | Coordinated PR or phased backward-compatible rollout |
| Feature-unrelated dependency bump | Separate PR to isolate impact |
| Repository-wide formatting | Separate commit/PR, planned around open branches |
| Migration and new code must deploy together | One PR if possible; or expand–migrate–contract workflow |

Do not split merely to shrink line counts. Split when each piece has **independent review value and a safe integration state**.

## 8. Keeping Intermediate States Safe When Splitting Changes

A chain of PRs can create incompatible states. Example: renaming a database column:

- PR A updates code to read only the new column.
- PR B adds the new column to the database.

If PR A deploys first, the application may fail. Design a compatible rollout order.

A commonly used strategy is **expand–migrate–contract**:

```text
Phase 1 — Expand
  Add new structure, keep old structure working.

Phase 2 — Migrate
  Application supports compatible read/write during transition.
  Backfill/migrate data and verify.

Phase 3 — Switch
  Point consumers to new structure, monitor results.

Phase 4 — Contract
  Remove old structure only when no consumers still depend on it.
```

Not every schema change needs four phases; this organizes changes with live consumers and compatibility needs. Define rollback policies, old/new data handling, and parallel-running safety before splitting PRs.

**A focused change set must still include enough parts to ensure consistency for the phase it alters.** Splitting code and migration into two PRs makes sense if each PR keeps the system running; otherwise keep them in one deployment unit or follow an explicit compatibility workflow.

## 9. Managing Noise-Prone Files

A diff can contain many files that reviewers struggle to assess through normal reading.

### Lockfiles and Dependencies

When upgrading a library, build files and lockfiles usually change together. Reviewers need to know:

- Which dependency was upgraded and why?
- Is there a major-version or default-behavior change?
- Was the lockfile generated by the right package/build tool?
- Are there relevant CVEs, compatibility issues, or license changes?
- Which tests verify how the application uses that library?

Do not omit the lockfile from the diff just because it is long; it may be what ensures reproducible builds. Instead, point reviewers to the substantive dependency change and tool reports.

### Auto-Generated Code

Generated code can dominate a diff. Supply the generator source, generator version, and regeneration command. Reviewers focus on schema/template or input edits, then verify output was generated consistently.

Do not hand-edit generated files if the next generator run will overwrite them, unless project workflow explicitly marks them as owned source.

### Snapshots, Fixtures, and Sample Data

Large snapshots need reasons for changes and verification methods. If hundreds of JSON lines change because of one new field, highlight the schema or behavior causing the change. Reviewers can use structural diff tools while avoiding hiding sensitive data in fixtures.

### Formatting and Renames

For bulk formatting, use a dedicated format-only commit or clearly state how to filter formatting out to view logic. For bulk renames, preserve old–new mappings or rename detection so reviewers see which files were merely renamed.

## 10. A Focused Change Still Needs Adequate Related Tests and Docs

“Small PR” must not mean “edit production files only, skip tests.” A solid business change typically updates accompanying evidence:

- Unit tests for rules and boundary values.
- Integration tests when queries, transactions, serialization, or adapters change.
- Contract/API tests if consumers depend on them.
- Migration tests or schema compatibility checks when data changes.
- Docs/README/API specs if public contracts change.
- Metrics/logs/alerts if operations or error handling change.

For instance, fixing a shipping condition at 500,000 VND without adding an exact-threshold test creates a tiny diff that is hard to review for correctness. **Focus does not mean stripping out evidence; it means bundling the right evidence with the same goal.**

### Mapping Requirements to Evidence

| Goal | Evidence That Should Exist |
| --- | --- |
| Order at exact threshold gets free shipping | Tests at 499,999, 500,000, and 500,001 |
| Do not save order on amount overflow | Overflow test verifying store receives no save call |
| New API compatible with consumers | Contract tests or affected-consumer checks |
| New column migrated | Migration tests, legacy data check, and rollback |
| Retry change | Attempt count, deadline, and idempotency tests |
| Formatter update | Format check using exact tool version |

Tests must prove the described behavior, not merely turn the build green.

## 11. Ordering Diffs to Help Reviewers Understand

A PR can be well-focused yet still hard to read if edits appear jumbled. Authors can proactively:

1. Place core changes first, such as models or policies.
2. Follow with integration/call sites.
3. Then add tests for behaviors and failure cases.
4. Put generated files/lockfiles last or in separate commits if tools support it.
5. List key files in the PR description.

Commit ordering helps reviewers step through changes. However, not all review platforms display commits the same way; the PR description should give a clear **reading path**.

### Using Diff Commands to Check Scope Before Submitting

Authors should read their own diff like a first-time reviewer:

```text
git status --short
git diff --stat
git diff --check
git diff --name-only
git diff
```

These commands are Git illustrations:

- `git status --short` catches unintended files.
- `git diff --stat` shows change scale.
- `git diff --check` flags whitespace errors under Git rules.
- `git diff --name-only` checks file scope.
- `git diff` lets you inspect actual content.

If commits are staged, also check `git diff --cached`; if the PR compares against a base branch, check the exact comparison range. Do not inspect only the working-tree diff and assume that is the whole PR.

## 12. PR Descriptions Are Part of Reviewability

Reviewers should not have to infer full context from branch names or old chats. A helpful PR description can follow a template:

```markdown
## Problem
Describe current behavior and observed impact.

## Goal of Change
State the exact behavior or structure being changed.

## Scope
- Modified components and why.
- Related parts preserved unchanged.
- What is out of scope.

## Implementation
Summarize key technical decisions.

## Testing
- Commands executed.
- Tests/boundary conditions added.
- Actual results.

## Risks and Rollout
Migrations, compatibility, feature flags, rollback, or unverified areas.

## Review Guide
Files/commits to read first and questions to focus on.
```

You do not need every heading for a tiny PR. A simple bugfix may only need problem, change, and tests. The goal is giving enough information for independent evaluation.

### Explicitly State What Is Out of Scope

If a PR extracts pricing policy without changing email sending, say so clearly. That prevents reviewers from mistakenly assuming email sending was handled. Similarly, if only unit tests ran and not integration tests against a real database, state that limit clearly.

Never write “fully tested” after running only one command. State actual commands and results.

## 13. Reviewers Should Read by Goal and Risk

Reviewers can use this sequence:

1. **Read problem and goal:** understand which behavior must change.
2. **Inspect tests:** see which expectations the author codified into tests.
3. **Read the main path:** trace data from input to output/side effects.
4. **Check boundaries:** nulls, threshold values, errors, concurrency, access control, and legacy data when relevant.
5. **Inspect migrations/config/dependencies:** ensure safe rollout and operations.
6. **Challenge out-of-scope parts:** ask why they appear in the diff.
7. **Give concrete feedback:** specify location, issue, impact, and fix direction when needed.

Review is not a contest for maximum comments. One comment on a condition that miscalculates money outweighs ten comments on variable names. When an issue does not affect correctness, security, maintainability, or agreed conventions, leave it as a suggestion rather than a blocker.

### Distinguishing Blockers from Suggestions

- **Blocker:** defect capable of causing wrong behavior, data loss, permission leaks, contract violations, or un-deployable systems.
- **Needs clarification:** missing information to confirm safety, e.g., migration without rollback strategy.
- **Suggestion:** useful improvement not required for the current change to be right.
- **Out-of-scope issue:** create separate tracked work if it does not need immediate fixing for PR safety.

Clear classification tells authors what to fix and avoids bloating the PR over unrelated suggestions.

## 14. When Not to Split?

Some changes must be evaluated as one unit because parts depend tightly on one another:

- Changing a method signature and updating all call sites so code compiles.
- Changing schema and mapper together so data reads properly.
- Adding validation and updating tests for the new contract.
- Fixing transaction and side-effect order to protect invariants.
- Changing storage format along with compatible read/write code.
- A security fix updating policy, enforcement, and tests together.

If split, each step must stay **buildable, testable, and safely deployable**, or follow a concrete compatibility rollout plan. Otherwise splitting merely shifts complexity from reviewers onto integrators.

### An API Change Example

Suppose an API renames `customerId` to `customerRef`. If the server drops the old field before all consumers upgrade, legacy client apps break. You may need a phase where the server accepts both, consumers upgrade, usage is monitored, and only then is the old field removed. Those steps can be reviewed separately if each step preserves compatibility; otherwise they must be coordinated as an ordered release change.

**Focus does not mean artificial independence.** Good boundaries reflect real dependencies.

## 15. Using Stacked PRs When a Large Change Has Dependent Steps

A chain of dependent PRs (*stacked changes*) can divide large work into reviewable units:

```text
PR 1: Add new model/policy without switching consumers yet
             |
             v
PR 2: Migrate one group of consumers to the new policy
             |
             v
PR 3: Migrate remaining consumers and remove old path
             |
             v
PR 4: Clean up configs/compatibility shims no longer needed
```

This fits when each step integrates safely and reviewers can inspect small scopes. Clearly state which PR depends on which earlier PR, the base branch, and how downstream PRs update when base PRs change.

Risks:

- Child PR diffs include parent PR changes if the wrong base branch is chosen.
- Edits to parent PRs force downstream PRs to rebase.
- Merging out of order breaks compatibility.
- Reviewers lose context if descriptions do not link the pieces.

If the team lacks workflow support for stacked PRs, use one PR with ordered commits. Pick what fits the repository's integration capabilities.

## 16. Split by Risk, Not Only by Directory Structure

One change can touch many packages yet carry a single cross-cutting risk. Adding an idempotency key to order creation may require updating controller, service, schema, repository, and tests. Splitting by package into five PRs fails to reflect the goal.

Conversely, a PR editing one package might hold two unrelated business behaviors.

One way to find boundaries:

| Split Axis | Question |
| --- | --- |
| Behavior | How many new or changed behaviors exist? |
| Invariant | Do the parts together guard one invariant? |
| Risk | Do they share failure modes and verification methods? |
| Deployment | Can parts release independently and safely? |
| Ownership | Does this require coordinating different teams or owners? |
| Feedback | Can reviewers verify this part without understanding all the rest? |

If parts together change one contract or invariant, review them together. If they merely happened during the same work session, consider splitting.

## 17. Example: Breaking Down Checkout Work into PRs

Large requirement: “Improve checkout so fee policies are easy to change, support regional fees, and prevent duplicate orders on client retries.”

There are at least three distinct goals:

1. Extract fee policy from checkout orchestration.
2. Add regional fee rules.
3. Guard idempotency for order creation.

One possible plan:

| PR | Scope | Review/Merge Conditions |
| --- | --- | --- |
| PR A | Add characterization tests and extract `ShippingFeePolicy`, preserving behavior | Tests confirm old outputs and current threshold |
| PR B | Add regional policy and tests for regions/boundaries | Region contracts and config are clear |
| PR C | Add idempotency key, storage constraints, and retry handling | Migration, transactions, and concurrency tests reviewed together |
| PR D if needed | Remove legacy code or compatibility config post-rollout | No consumers still using old path |

PR C may need schema, repository, service, and integration tests in one PR because together they protect one invariant. PRs A and B can stand independently if each keeps valid contracts.

This is an **illustrative breakdown**, not a mandatory order. If regional policy must ship alongside an API contract change, or idempotency must deploy before opening new traffic, adjust the sequence.

## 18. Signs a PR Needs Reorganizing

| Symptom | Diagnostic Question | Action |
| --- | --- | --- |
| Thousands-of-lines diff for one bugfix | Is there bulk formatting/renaming? | Separate format-only edits or limit scope |
| One PR has multiple feature titles | Can goals merge independently? | Create separate PRs or split commits |
| Reviewers don't know where to start | Are reading path and core files listed? | Add review guide and commit ordering |
| Tests change across unrelated areas | Is there a hidden second goal? | Group tests by behavior and split independent parts |
| Migration mismatches code | Are intermediate deploy states safe? | Use expand–migrate–contract or keep in one unit |
| Child PR shows full parent PR diff | Is the base branch right? | Fix stacked PR base and describe dependencies |
| Reviewers repeatedly find out-of-scope files | Did the author self-check the diff? | Inspect `git status`, `git diff --stat`, `git diff --name-only` |
| Small PR lacks tests for new behavior | Was essential evidence trimmed away? | Add matching tests to the same goal |
| One PR blocked waiting on unrelated teams | Can scope split along contracts? | Define coordination boundaries and owners |
| Cannot roll back one part separately | Were goals coupled into one release? | Review feature flags, migrations, and rollout sequence |

This table is a diagnostic tool, not an automated rule. A 1,000-line PR need not be split if it is controlled generated code; a 20-line PR touching access control can still warrant deep review.

## 19. Case Study Exercises

### Case A: One Bugfix, Five Goals

A PR fixes a shipping-fee threshold bug while also formatting the whole module, renaming packages, upgrading the database driver, and adding a new VIP policy.

List the independent goals, identify which parts must travel together to build and deploy safely, and propose a commit/PR sequence. Which test proves the threshold bug is fixed?

### Case B: Incompatible Migration and Code

A PR renames column `customer_id` to `customer_ref`, while the old application stays live during rollout. The team wants to split migration and code into two small PRs.

Describe possible intermediate states, determine a suitable expand–migrate–contract sequence, and explain when they must be reviewed as a unified release plan.

### Case C: 30-Line PR Changing Access Control

A change edits only 30 lines in an authorization service yet could expose cross-tenant data. What evidence do reviewers need beyond line count? Identify tests, contracts, boundary data, and risks to inspect.

### Case D: Format-Only Diff

A PR fixes one condition yet the IDE reformats 400 files. Propose how to separate formatting edits, keep Git history useful, and help reviewers locate the actual logic lines changed.

### Case E: Stacked PR with Stale Base

PR B depends on PR A, yet PR A is updated after a reviewer asks for an API fix. PR B's diff now displays changes from both A and B.

Explain why, how to update the base/rebase, and how to document the dependency so reviewers do not evaluate duplicate changes.

### Case F: Very Small Yet Unreviewable PR

A PR changes one line from `>` to `>=`, with no description, tests, or requirement link. Reviewers do not know whether the threshold includes equality.

Rewrite the goal, boundary tests, and a short description sufficient for independent assessment.

### Case G: Cross-Module Change

An idempotency requirement needs edits to controller, application service, repository, database migration, and integration tests. The team wants one PR per module.

Identify the shared invariant to protect, whether intermediate states are safe, and how to structure commits/PRs so reviewers trace the full path without breaking atomicity.

For each case, answer along the chain: **goal → related parts → independent parts → intermediate states → verification evidence → presentation to reviewers**.

## 20. Key Takeaways

Keeping changes focused enough for others to review means making a change set's **purpose, scope, behavior, and evidence** transparent.

- Start from one problem and a goal describable in a single sentence.
- Split independent goals, yet keep together the parts needed to guard a contract or invariant.
- Separate behavior-preserving refactors from bug fixes and functional changes.
- Never use line count as the sole criterion; judge by cohesion, risk, readability, and integration state.
- Use ordered commits/PRs, stacked PRs, or multi-phase rollouts whenever they yield safe states.
- Explain migrations, lockfiles, generated code, and format-only diffs so reviewers know how to evaluate them.
- Keep related tests and evidence with the goal; a small PR lacking evidence remains hard to review.
- Write brief, concrete descriptions and review guides; also disclose what remains untested.
- Review by impact and risk, separating blockers from suggestions to avoid arbitrary scope creep.

A reviewable change is not always the smallest one. It is a change where others can **understand why it is needed, trace what changed, check the evidence, and assess risks** without guessing the author's intent.
