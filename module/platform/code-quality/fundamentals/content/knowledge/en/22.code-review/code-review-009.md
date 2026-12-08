# Proposing Fixes While Preserving the Author's Right to Explain

> **Chapter:** Code Review  
> **Module:** CODE_QUALITY_FUNDAMENTALS — understanding the attributes that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Explain code review as a collaborative activity to inspect behavior, risk, and maintainability, not a bug-hunting contest or imposition of personal style.
2. Write comments containing **specific observations, impact, rationale, and actionable next steps**, while giving the author room to explain context.
3. Distinguish mandatory requirements, improvement suggestions, clarifying questions, and formatting notes; state priority clearly so the author knows what blocks merge.
4. Propose fix directions without turning the reviewer's preferred implementation into the sole requirement when multiple valid options exist.
5. Respond constructively when the author explains a decision, supplies evidence, or disagrees with a suggestion.
6. Handle disagreements based on contracts, risk, quality criteria, and team conventions; know when to add tests, talk synchronously, or involve the decision owner.
7. Maintain the reviewer's accountability for identified risks while respecting the author's right to supply context and choose an appropriate fix.
8. Write and process review comments so discussions stay focused on code and behavior, not judging people.

## 1. Code Review Is an Exchange About Quality and Risk

A pull request changes VIP pricing calculation. The reviewer sees a greater-than operator and believes it should be greater-than-or-equal. If they only write:

> “Wrong. Change to greater-than-or-equal.”

the author may not know which policy the reviewer is referencing. Perhaps the specification truly is “greater than the threshold,” or a separate rule exists for another program. The reviewer might be right, yet the comment leaves little room to confirm context.

A better comment:

> “Under the VIP policy currently described as applying from 1,000,000 VND and up, greater-than misses orders right at the threshold. Was that intentional for this campaign? If we follow the general policy, I suggest changing to greater-than-or-equal and adding a test at the exact threshold.”

The second comment clarifies:

- **Observation:** the condition uses greater-than.
- **Impact:** misses the case equal to the threshold.
- **Basis:** the policy as understood is “from ... and up.”
- **Question:** does the author have different context?
- **Direction:** change the condition and add a test if following the same policy.

The reviewer stated the risk without assuming they hold the entire context. The author can confirm the spec, point out an exception, or provide evidence so both align on how to proceed.

**Good code review both protects quality and leaves room for the knowledge of the person directly making the change.** Authors often know product reasons, decision history, system constraints, or deployment conditions not visible in the diff. Reviewers are responsible for asking questions and checking risks; authors are responsible for explaining and resolving verified issues.

### Two Complementary Roles

| Role | Primary Responsibility |
| --- | --- |
| **Author** | Explain goal, context, design choices, tests, and impact of the change; respond to raised risks |
| **Reviewer** | Check correctness, security, contracts, readability, tests, and risks; present evidence-backed feedback |
| **Module owner / maintainer** | Help resolve decisions on architecture, conventions, and ownership boundaries when the team is not aligned |
| **Team** | Maintain review conventions, blocking levels, exception handling, and merge criteria |

Respecting the author's right to explain **does not mean reviewers must accept every choice**. If there is a confirmed security flaw, wrong data, or contract violation, the reviewer must state clearly what must be resolved before merge. Respect here means demanding evidence and fair dialogue, not overlooking risk.

## 2. Start from the Goal of the Change, Not Only Individual Diff Lines

A diff only shows which lines changed. It does not explain **why** the change is necessary or what must remain unchanged.

Before commenting, reviewers should seek answers to:

1. Which problem or need does the PR solve?
2. Which behavior changes, and which must stay intact?
3. Which modules, APIs, data, or users are affected?
4. Why did the author pick this solution given constraints or past decisions?
5. What tests or evidence protect the contract?
6. Are there risks not shown in the diff, such as migrations, config, permissions, retries, or rollout?

If the PR description is insufficient, ask before judging:

> “I don't see the reason for changing the retry behavior here yet. Could you describe the failure scenario this PR targets and the expected behavior after a timeout?”

This question does not force a specific implementation upfront. It asks to clarify **the contract and problem** so the reviewer can evaluate the solution.

### Reading Diffs Across Four Layers

| Layer | What to Look For | Example |
| --- | --- | --- |
| **Intent** | Problem and behavior to change | Support partial refunds |
| **Contract** | Inputs, outputs, errors, permissions, state | Only refund paid orders |
| **Implementation** | Structure, algorithms, dependencies, transactions | Create refund command with idempotency key |
| **Evidence** | Tests, logs, migrations, docs, rollout | Timeout test after provider received request |

A comment focused only at the implementation layer like “use stream to make it shorter” can miss a contract bug. Conversely, not every PR needs a system-wide architecture review; focus on the layers tied to the change's risk.

## 3. A Useful Review Comment Has Clear Structure

Not every comment must be long. Yet for comments affecting behavior, clarify four components:

1. **Location/observation:** which specific snippet or condition is being discussed?
2. **Impact:** what could go wrong, and who or what is affected?
3. **Reason/basis:** what contract, data, convention, or evidence makes this worth attention?
4. **Suggestion or question:** what can the author verify, change, or explain?

### Short Example

**Less helpful:**

> “This code isn't good.”

**More helpful:**

> “If repository persistence fails after the gateway has accepted the payment command, a retried request could create a second transaction. I don't see the idempotency key preserved across retries yet. Could you confirm where the gateway handles this key and add a test for timeout after the provider receives the request?”

The second comment states a reproducible failure mode, highlights what is unknown, and requests fitting evidence. It does not impose a specific class design if the author has an equivalent mechanism.

### Suggestions Should State the Goal, Not Only How to Write It

Instead of:

> “Extract this method.”

Write:

> “This block checks ownership and updates state together. Extracting the authorization decision into a named policy might make cross-tenant cases easier to test independently. Does that fit the service's current boundaries?”

The author can still choose another way, provided it solves the issue the comment identified.

## 4. Classify Comments So Authors Know What Actually Blocks Merge

A comment can be right yet confusing if its severity is unspoken. Teams should agree on labels. For example:

| Comment Type | Meaning | How the Author Responds |
| --- | --- | --- |
| **Blocking / Required** | Risk or requirement that must be resolved before merge | Fix, supply evidence there is no issue, or agree on an alternative |
| **Suggestion** | Improvement proposal, not a mandatory condition | Weigh benefit vs. cost; can accept or explain why deferred |
| **Question** | Reviewer needs to understand context or behavior | Answer, add docs/tests, or adjust code if an issue is uncovered |
| **Nit** | Minor detail of presentation or phrasing | Fix if convenient; should not slow down important changes |
| **Praise / Observation** | Recognizes a good choice or notable trait | Helps share useful practices, no edit required |

Specific label names can vary across teams. What matters is that **a suggestion is not misread as a blocker**, and a blocker is not hidden under vague phrasing like “maybe consider revisiting.”

### When Is a Blocker Needed?

Block merge when there is credible evidence that the change:

- Violates confirmed requirements or business invariants.
- Creates a security risk or unauthorized data access.
- Breaks API contracts, schemas, or data relied upon by consumers.
- Could lose, duplicate, or corrupt transactions.
- Lacks mandatory evidence per repository/team policy.
- Causes a serious reliability or performance regression under agreed criteria.

Do not use blockers merely because the reviewer prefers another variable name, library, or design pattern. If multiple valid implementations exist, state which criterion the current choice fails to satisfy.

### Writing Severity into Comments

~~~text
[BLOCKER] Retried requests may send the refund command a second time.
[QUESTION] How is gateway timeout after processing distinguished?
[SUGGESTION] We could suffix variable names with Vnd to avoid scale confusion.
[NIT] Extra blank line between two imports can be removed.
~~~

This is an illustrative convention. If the team already uses different labels or priority tiers, apply one system consistently.

## 5. Proposing Fix Directions Without Imposing One Implementation

Reviewers often know a familiar solution and want the author to use that exact one. Yet **what worked for the reviewer before is not automatically the sole standard**.

For example, three options to prevent cross-tenant order reads:

- The repository always queries by order ID and tenant.
- The service loads within scope and evaluates a policy.
- The database enforces Row-Level Security (RLS) with a safely established tenant context.

Each option has its own conditions and limits. Reviewers should focus on the requirement:

> “Every read path must be scoped to the verified tenant, including list and export queries. At which boundaries does the current approach enforce that?”

If the author supplies evidence that RLS is properly configured, connection pools do not leak context, and queries run in the right transactions, the reviewer should evaluate that evidence. Do not force the author to copy the repository approach the reviewer prefers if the current solution meets the contract.

### Three Levels of Proposal

| Level | How to Write | When to Use |
| --- | --- | --- |
| **State desired outcome** | “Must not return another tenant's data.” | When multiple implementations are valid |
| **Suggest solution direction** | “Could scope by tenant directly in the query to avoid loading out-of-bounds rows.” | When one direction is worth considering |
| **Propose concrete implementation** | “Use a query method taking order ID and tenant, then test two tenants.” | When the solution fits existing architecture and can be justified |

Further down, proposals become more concrete. Yet specificity should match **certainty about context**. If the reviewer does not yet know the schema or policy, starting with a contract question works better.

## 6. Java Example: Commenting on Object-Level Authorization

Suppose an endpoint returns an order:

~~~java
OrderResponse getOrder(String actorId, long orderId) {
    Order order = repository.findById(orderId).orElseThrow();
    return mapper.toResponse(order);
}
~~~

The reviewer sees the method takes `actorId` without using it. Looking only here, one cannot tell whether authorization happened in a filter, an upstream service, or a database policy. Still, an unused parameter signals something worth clarifying.

**Poor comment:**

> “Add a condition comparing actor to owner right here.”

This assumes only the owner can read an order. Perhaps support staff in the same tenant may also view it, or the policy is enforced in another layer.

**Better comment:**

> “I noticed `actorId` is unused in this method. Where is order-read authorization checked? If there is no per-object/tenant check yet, a user who knows an `orderId` could read orders outside their scope. Could you point to the active policy and add a cross-account access test?”

The author may reply:

> “The controller has an annotation checking order-read scope, yet you're right—that scope only verifies permission to call the endpoint, not owner or tenant. I'll add a policy in the service and test two tenants.”

Or the author may explain:

> “This repository is only called from a handler that checks permissions inside the transaction; `actorId` was passed for audit logging but isn't needed in this method. Still, the parameter is misplaced here, so I'll move the audit context into an interceptor.”

Both replies move the review forward. The reviewer does not need to defend their initial suggestion at all costs; what needs defending is **that the authorization contract is actually enforced**.

### A Verifiable Fix Direction

If the confirmed policy allows the owner or authorized staff in the same tenant to read, a service like this can work:

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

record Actor(String userId, String tenantId, Set<String> permissions) {
    Actor {
        Objects.requireNonNull(userId);
        Objects.requireNonNull(tenantId);
        permissions = Set.copyOf(permissions);
    }
}

record Order(long id, String tenantId, String ownerId) {}

interface OrderRepository {
    Optional<Order> findByIdAndTenant(long orderId, String tenantId);
}

final class OrderReader {
    private final OrderRepository repository;

    OrderReader(OrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Optional<Order> findReadableOrder(Actor actor, long orderId) {
        return repository.findByIdAndTenant(orderId, actor.tenantId())
                .filter(order ->
                        actor.userId().equals(order.ownerId())
                        || actor.permissions().contains("orders:read:tenant"));
    }
}
~~~

This is only an **illustrative implementation**. `Actor` must be built from server-verified identity and permissions, never taken directly from a client-supplied body. Real APIs must also define 403/404, DTOs, audit trails, and behavior when the policy service is unavailable.

Tests can verify both allowed and denied cases:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;
import java.util.Optional;
import java.util.Set;

class OrderReaderTest {
    private final List<Order> orders = List.of(
            new Order(42L, "shop-a", "alice"),
            new Order(43L, "shop-a", "bob"),
            new Order(42L, "shop-b", "carol")
    );

    private final OrderRepository repository = (id, tenantId) ->
            orders.stream()
                    .filter(order -> order.id() == id)
                    .filter(order -> order.tenantId().equals(tenantId))
                    .findFirst();

    private final OrderReader reader = new OrderReader(repository);

    @Test
    void ownerCanReadOwnOrder() {
        Actor alice = new Actor("alice", "shop-a", Set.of());

        assertTrue(reader.findReadableOrder(alice, 42L).isPresent());
    }

    @Test
    void anotherCustomerCannotReadOwnersOrder() {
        Actor bob = new Actor("bob", "shop-a", Set.of());

        assertTrue(reader.findReadableOrder(bob, 42L).isEmpty());
    }

    @Test
    void tenantPermissionDoesNotCrossTenant() {
        Actor support = new Actor(
                "support", "shop-b", Set.of("orders:read:tenant"));

        assertTrue(reader.findReadableOrder(support, 42L).isPresent());
        assertTrue(reader.findReadableOrder(support, 43L).isEmpty());
    }
}
~~~

A review comment should guide the author toward **the needed evidence**, such as a two-tenant test. Reviewers do not have to write the entire implementation for the author.

## 7. Ask to Understand Before Demanding Changes

Questions are valuable when the reviewer genuinely does not know the answer and is ready to update their view after hearing the explanation.

### Good Questions Target Unclear Points

- “Can this input arrive as null from clients, or is it validated at the boundary?”
- “How is a timeout after the gateway processed the request represented?”
- “Is the timestamp here UTC or the store's local date?”
- “Do these two fields mean the same thing, or is one a pre-discount price?”
- “Which background jobs invoke this code outside the controller?”
- “Is this update order kept for compatibility with legacy data?”
- “Do current tests verify post-commit state or only that a method was called?”

### Avoid Accusatory Questions

| Do Not Write | Write Instead |
| --- | --- |
| “Why did you write it like this?” | “Could you share the assumptions or constraints that led to this approach?” |
| “Did you read the spec?” | “I understand the spec requires X; is this part intentionally different?” |
| “Why not use a simpler way?” | “Is there a constraint making this approach necessary? I'd like to understand the trade-off before suggesting alternatives.” |
| “This is an obvious bug.” | “For input X, I expect Y; the code appears to return Z. Could you confirm the expectation?” |
| “This needs to be rewritten.” | “This section handles two independently changing responsibilities; would splitting boundaries improve testability and maintenance?” |

Polite tone does not mean watering down severity. If an access path could leak data, state clearly that it is a blocker and why. Simply avoid tying technical issues to personal character.

## 8. Authors May Explain Things Differently from Initial Assumptions

A responsible reviewer **updates conclusions when new evidence arrives**. That does not make the reviewer weak; it shows the goal is understanding the system accurately.

Example:

1. The reviewer sees a branch catching timeout and returning empty, suspecting an infrastructure error is masked as not found.
2. The author explains that timeout here applies only to an optional cache lookup; database fallback still runs and integration tests prove the contract.
3. The reviewer checks the fallback code and tests, confirming the case does not violate the contract.
4. The reviewer withdraws the blocker, perhaps suggesting a rename or log entry so future readers understand clearly if ambiguity remains.

If evidence is still insufficient, the reviewer can keep the question open or ask for a concrete test. **Never cling to a comment just to save face.**

### Distinguishing Explanations from Evidence

An explanation clarifies intent yet does not prove behavior. For example:

> “The gateway always prevents duplicates.”

That is useful context, yet for payments a reviewer may need the provider contract, how idempotency keys are sent, and timeout/retry tests. Conversely, not every comment needs external docs; explaining a variable name or structural choice may suffice.

Request **evidence proportional to the consequence**.

## 9. When the Author Disagrees with a Suggestion

Disagreement does not mean lack of cooperation. Perhaps the reviewer prioritizes readability while the author prioritizes compatibility; or the reviewer is unaware of a production constraint.

One way to handle it:

1. **Summarize the point of disagreement:** do the two sides differ on requirements or implementation?
2. **Separate goal from solution:** what is the goal, and which implementation is under debate?
3. **Present evidence:** specs, tests, traces, benchmarks, schemas, or compatibility history.
4. **Explore alternatives:** is there a way to meet the goal at lower cost or risk?
5. **Identify the decision maker:** if it is a module convention, ask the maintainer; if it is business policy, ask the business owner.
6. **Record the decision:** rationale for the chosen approach and revisit triggers when appropriate.

### Example Disagreement About Abstraction

The reviewer suggests extracting a `PricingPolicy` class. The author replies that although both blocks currently look similar, one computes live quotes while the other reads finalized prices on historical transactions; they have different lifecycles.

The reviewer should verify:

- Are quotes allowed to change when a new policy takes effect?
- Must finalized transactions preserve historical prices?
- Do both blocks share a formula yet **differ in when they apply**?
- Can lower-level math be shared while keeping policies/contracts separate?

If the difference is confirmed, keeping them separate may be the better choice. Reviews should not turn DRY into a mandate to merge every lookalike snippet.

### When Still Unresolved

Do not drag out dozens of repetitive comments. Switch to a brief synchronous discussion with an agenda:

- Scenario to resolve.
- Options and trade-offs.
- Mandatory constraints.
- Missing evidence.
- Who owns the decision.

Afterward, record the conclusion in the PR or relevant doc so next time nobody argues from scratch.

## 10. Responding to Reviews from the Author's Side

Authors also take an active role in helping reviewers understand changes. A good reply typically:

- Answers the question directly.
- States relevant assumptions or constraints.
- Points to tests, docs, or code proving the point when needed.
- Clarifies which commit holds the fix.
- If declining a suggestion, explains why and what alternative protects the same goal.

### Response Examples

**Reviewer:**

> “Is `amount` here the pre-discount or post-discount total? The current name might cause callers to pass the wrong amount.”

**Author:**

> “It is post-discount and pre-shipping. I'll rename it to `amountDueBeforeShippingVnd` to reflect the exact scope, and add an assertion in the checkout test.”

Or:

> “`amount` is part of an external library interface so I can't rename it directly. The internal adapter already maps it to `amountDueBeforeShippingVnd`; I'll link the mapping test in the PR.”

The second answer preserves the external interface while showing how the internal contract is guarded. Reviewers should evaluate **outcomes and evidence**, not merely count how many of their suggestions were adopted.

### Do Not Reply Simply by Resolving Threads

Marking a thread resolved should come with an edit or verifiable explanation. If the author disagrees or a question remains open, continue the dialogue or record who will follow up. The goal is **solving the problem**, not clearing comments from the PR UI.

## 11. Handling Comments by Severity Level

| Level | What Reviewer Should Do | What Author Should Do |
| --- | --- | --- |
| Evidence-backed Blocker | State failure mode, impact, and acceptance criteria | Fix or supply convincing evidence of no violation |
| Convention-based Required | Cite convention and applicable scope | Comply or propose exception via authorized owner |
| Suggestion | State expected benefit and cost | Consider; may decline with sound rationale |
| Question | Ask what is unclear without jumping to conclusions | Explain and add evidence if needed |
| Nit | State clearly it does not block merge | Fix if convenient without skewing priorities |
| Praise | Specify what is good and why | Can preserve the pattern or share with the team |

Some teams use priorities like P0/P1/P2 or blocking/non-blocking labels. Whatever names are used, avoid making **severity something to guess from tone**.

### Do Not Overuse Blockers

If a reviewer marks every preference as a blocker, authors struggle to separate real risks from personal opinions. That erodes trust and slows reviews down.

### Do Not Downplay Real Blockers

If there is a risk of data loss or information leakage, do not write “maybe consider revisiting.” State the severity, reproduction path, and condition that must be met before merge. **Respect shows in how you communicate, not in hiding risk levels.**

## 12. Offering Multiple Options When Trade-Offs Are Real

Some problems do not have a single right answer. For example, an API needing to prevent returning unauthorized data:

- Option A: filter by tenant in the repository.
- Option B: policy service performs object-level checks after safely scoped query.
- Option C: database RLS.

Instead of demanding one fixed way, the reviewer can write:

> “The goal is never loading or returning data outside the verified tenant. Repository scoping makes scope explicit in the query; RLS can add a safeguard if connection context is safely managed. Which option fits your current architecture, and which tests verify list/export are scoped too?”

The question lets the author present their choice. The reviewer can still require **evidence on specific access paths**, rather than accepting a generic description.

### When Should Only One Approach Be Proposed?

- A contract or standard explicitly prescribes it.
- Other options introduce known defects.
- Technical constraints render alternatives infeasible.
- High risk demands a mandatory condition, even if implementation details stay flexible.

Even when only one direction satisfies requirements, explain **why**. “Do what I say” is not a review basis.

## 13. Focus on Behavior, Not Judging the Author

Review wording can accidentally shift from evaluating code to evaluating people.

| Defensive-Triggering Phrasing | Issue-Focused Phrasing |
| --- | --- |
| “Don't you understand transactions?” | “If an exception occurs after the first write, does the current transaction roll back both operations?” |
| “You always forget tests.” | “This PR doesn't have a timeout test yet; I need evidence for that error path.” |
| “This approach is lazy and unmaintainable.” | “This method handles validation, persistence, and event publishing; editing one part may affect the other two responsibilities.” |
| “This code is silly.” | “On empty input, the loop returns a result differing from the described contract. Can we add a test and handle this case?” |
| “I told you to use X.” | “The condition to guard is Y. The current approach doesn't prove Y yet; could you propose an alternative that satisfies it?” |

Words like “always,” “never,” and “obviously” overgeneralize. Talk about **specific snippets and scenarios**.

### Praise Should Also Be Specific

Instead of “Good job,” write:

> “This test right at the threshold is very helpful: it catches the difference between greater-than and greater-than-or-equal that the happy path misses.”

Specific praise helps the author and future readers recognize **which patterns are worth keeping**.

## 14. Review Scope: Do Not Force Authors to Fix Everything Spotted

In a payment bugfix PR, the reviewer also notices:

- A variable name could be clearer.
- An old class is long.
- Another module has duplicated code.
- A security issue affects a different route.

Do not lump everything into the same level of demand. Distinguish:

1. **Issues introduced or exposed by the PR:** resolve in the current change if needed to protect correctness.
2. **Closely related pre-existing issues:** consider fixing together if scope and risk fit.
3. **Out-of-scope issues:** track separately with location, impact, and owner; do not turn the PR into an unbounded rewrite.
4. **Serious pre-existing risks:** report through the right process/owner even if this PR's author did not create them.

Keeping review scope clear avoids both extremes: ignoring serious flaws because “not part of this PR,” or forcing authors to fix the whole codebase before merging a small edit.

### Actionable Follow-Up Suggestions

An out-of-scope comment should state:

- File/module or location.
- Observed consequence or risk needing verification.
- Why not fixed in the current PR.
- Next action and owner/team if known.

Do not file issues for every nit. Split out work only when tracking brings real value.

## 15. Review Tests and Evidence, Not Only Implementation

Code can look reasonable while tests fail to protect behavior. Reviewers should check:

- Do tests reflect an **independent specification** or merely copy the implementation formula?
- Are there tests at thresholds, empty inputs, boundaries, and dependency failures?
- Do tests assert observable outcomes, not merely verify internal calls?
- Do mocked dependencies cover the exact boundary needing verification?
- Are there negative tests for authorization, tenants, states, or retries?
- Are integration/contract tests present when schemas, transactions, or APIs change?
- Are tests deterministic, data-independent, and easy to diagnose?

### Example Comment

> “Current tests verify `calculate` was called, yet don't check the final amount. If the implementation passes subtotal instead of post-discount amount, tests still pass. Could you assert the amount passed to the gateway for a VIP right at the threshold?”

This is a grounded request. The author can choose fitting unit/component/integration tests, provided **the right risk boundary** is checked.

## 16. Reviewing Structural and Convention Changes

When a PR renames, extracts classes, or consolidates code, reviewers must distinguish:

- **Behavior-preserving refactor:** structure changes, contract stays intact.
- **Defect fix:** wrong output corrected per spec.
- **Business change:** rules or behavior adjusted.
- **Compatibility change:** API, schema, data, or events change for consumers.
- **Operational change:** config, rollout, migration, monitoring, or deployment permissions.

If multiple types are mixed in one PR, ask:

> “This PR moves pricing calculation while also changing the VIP threshold. Could we separate the behavior-preserving part from the policy change? If they must travel together, please specify which tests protect each decision.”

Splitting into multiple PRs is not always mandatory; sometimes migrations and code must deploy together. What is needed is **explicitly describing which parts change behavior and which evidence guards them**.

### For Large Changes

You may ask for:

- Summary of goal and options weighed.
- Flow diagrams or module boundaries when needed.
- Migration/rollback plan.
- Contract tests for clients.
- Security, performance, and data impacts.
- What was left undone and why.

Review depth should scale with **risk level and scope**, not merely diff line count.

## 17. When Reviewers Propose Wrongly: Updating Your Comment

Reviewers can also misread code. When the author provides counter-evidence:

1. Re-read the reply and identify which initial assumption was wrong.
2. Inspect the cited tests, docs, or actual flow.
3. If the comment no longer applies, acknowledge clearly and resolve.
4. If part of the risk remains, retain only the unresolved portion.
5. Update blocker/approval status consistently.

Example:

> “Thanks for pointing out `OrderReader` is only invoked after the tenant middleware. I checked the integration test and confirmed scoping applies to this endpoint too. Withdrawing the initial blocker. I still suggest renaming the `tenant` parameter to `verifiedTenant` to signal its trusted source.”

Never keep a disproven comment as a blocker simply because the reviewer dislikes changing their mind.

### Authors Are Not Always Right Either

If an explanation lacks evidence, or tests fail to cover the stated failure mode, the reviewer may keep the requirement open. State clearly **what evidence is missing** and what criteria will resolve the blocker.

## 18. Reviewing Style and Personal Preference Disagreements

Many comments are not about real quality, but stylistic differences:

- Using loops vs. streams.
- Naming `load` vs. `find`.
- Choosing a helper class vs. private method.
- Ordering methods by visibility vs. use case.
- Early return vs. an `else` branch.

If the repository has an explicit convention, cite the convention and scope. If none exists, do not turn personal taste into a blocker.

### Example

**Prescriptive comment:**

> “Use stream, this is modern Java.”

**More grounded comment:**

> “Here stream doesn't clarify the transformation flow because there are two side-effect branches. The current loop may be easier to debug. I don't see a need to change; if the team has a specific convention, I'll follow that convention.”

Or if a real readability issue exists:

> “This filter/map/peek chain has a side effect inside `peek`, making it hard for readers to see when data is persisted. Could we move the side effect into an explicit step after filtering?”

The difference is that the second comment states **impact on comprehension and behavior**, not simply demanding a favored syntax.

## 19. Concluding a Review: Confirming Issues Are Resolved

A PR may have many answered comments whose final status remains unclear. Before approving or merging, verify:

- Blockers have been fixed or resolved with evidence.
- Questions affecting contracts have been answered.
- Relevant tests ran on the final commit.
- Non-mandatory suggestions were accepted or declined with rationale when needed.
- No new edits invalidated earlier review checks.
- Responsible approvers inspected the exact final diff.

### Approval Does Not Mean an Absolute Guarantee

An approval means the reviewer inspected the change within the **scope and understanding at review time** and found it meets team process criteria. It does not prove zero bugs remain. For high-risk changes, specialist reviewers, extra testing, monitored rollouts, or rollback plans may be needed.

### After Merge

If defects appear post-merge, review should feed learning:

- Were there signals in the diff/tests that the team missed?
- Were criteria or checklists missing something?
- Were comments unclear on severity?
- What context did the author/reviewer lack?
- Should tests, telemetry, or conventions be added so the bug does not recur?

Do not use incidents retrospectively to conclude someone “should have known.” Focus on **improving feedback loops and layers of defense**.

## 20. Checklist for Reviewers and Authors

### Reviewer

- [ ] I understand the PR goal and behaviors to preserve/change.
- [ ] I distinguish what I verified from my assumptions.
- [ ] Comments specify location, impact, and basis.
- [ ] I ask when context is missing instead of asserting prematurely.
- [ ] I clearly mark blocker, suggestion, question, or nit.
- [ ] I propose goals and acceptance criteria, without forcing preferences when multiple valid ways exist.
- [ ] I inspect tests at risk boundaries rather than relying on coverage alone.
- [ ] I consider APIs, DB, permissions, transactions, historical data, and rollout when impacted.
- [ ] I am ready to withdraw or revise comments when new evidence arrives.
- [ ] I focus on code and behavior, not labeling people.
- [ ] I keep review scope fitting without overlooking severe risks.
- [ ] I re-check the final diff before approving.

### Author

- [ ] The PR describes goal, scope, and behavioral changes.
- [ ] I explain constraints not visible in the diff.
- [ ] I answer questions with specific information or evidence.
- [ ] I do not treat every suggestion as a blocker.
- [ ] When declining a suggestion, I explain the alternative guarding the same criterion.
- [ ] I add tests proportional to risk.
- [ ] I resolve threads only once the issue is addressed or has a clear conclusion.
- [ ] I separate refactors, bug fixes, and contract changes when splitting makes review safer.
- [ ] I update the PR description if scope shifts during review.

## 21. Common Misconceptions

**“Reviewers must provide complete fix code.”** Reviewers need to pinpoint the issue and criteria; authors may choose an implementation better suited to context.

**“Preserving the right to explain means the author always gets the final say.”** Authors provide context and proposals; the team/maintainers remain accountable for merge standards and system risk.

**“The blunter the comment, the better.”** Clarity is essential, yet ungrounded claims or personal attacks degrade communication quality.

**“Asking questions shows indecisiveness.”** When context is missing, concrete questions prevent demanding fixes in the wrong direction.

**“Every reviewer suggestion must be implemented.”** Suggestions and preferences are not blockers; severity must be distinguished.

**“Disagreeing with a reviewer is being uncooperative.”** Disagreements can surface vital context about constraints, history, or contracts.

**“Reviewers must stick to their first opinion to stay consistent.”** When new evidence disproves old assumptions, update your conclusion.

**“Respecting authors means softening all risks.”** Severe risks must be stated plainly and blocked when necessary; adjust phrasing and grounding, not risk severity.

**“Code review only looks at changed lines.”** Changes can impact callers, schemas, permissions, historical data, background jobs, and rollout.

**“One green test is enough if the reviewer trusts the author.”** Trust does not replace appropriate evidence; inspection depth must match risk.

**“Many comments prove a thorough review.”** One well-targeted comment can add more value than dozens of nits and repetitive back-and-forth.

**“Approve means a zero-bug guarantee.”** Approval is an evaluation within existing scope, evidence, and process.

## 22. Practice Exercises

### Exercise A — Rewriting a Prescriptive Comment

Scenario: a method uses `if/else` instead of `stream`. Reviewer writes:

> “Switch to stream so it's modern and cleaner.”

Rewrite the comment so that:
- If it is pure preference, it clearly states non-blocking.
- If there is a real readability issue, it states concrete impact.
- It gives the author room to explain constraints or keep the current style.

### Exercise B — Asking About Access-Control Risk

An invoice-download endpoint only checks a valid token and queries by invoice ID. Write a comment that:
- Does not immediately claim the system definitely has a vulnerability without inspecting other layers.
- Points out the object-level authorization risk.
- Asks where policy is enforced.
- Requests evidence/tests with two accounts or two tenants.

### Exercise C — Classifying Severity

Classify each comment as blocker, required, suggestion, question, or nit; explain why:

1. The change leaks data belonging to another tenant.
2. Variable name `x` in a monetary formula leaves units unclear.
3. The reviewer prefers `switch` over chained `if`s.
4. Tests omit the exact specified threshold case.
5. The PR lacks an explanation for changing a public API.
6. There is an extra blank line between two methods.

### Exercise D — Author Explains Reasonably

The reviewer asks to merge two functions because their formulas match. The author explains one computes live quotes while the other reads finalized prices on historical transactions. Write the follow-up response:
- What information confirms the distinction?
- What remaining risks need checking?
- What parts can be shared without merging both policies?
- When should the original comment be withdrawn?

### Exercise E — Transaction Disagreement

The reviewer insists publishing events after commit is mandatory. The author says the system uses a transactional outbox and a worker publishes afterward. Identify the evidence to inspect (outbox write in transaction, retries, idempotency, publish status, crash/restart tests) before keeping or withdrawing the blocker.

### Exercise F — Scoped Review

In a price-display bugfix PR, the reviewer spots an unrelated legacy reporting module with lots of duplicated code. Write a short follow-up comment with location, impact to verify, and tracking proposal, without turning out-of-scope work into an arbitrary blocker.

## 23. Self-Check Questions

1. Why does code review need both the author's knowledge and the reviewer's independent perspective?
2. Which components should a good comment contain?
3. Distinguish blocker, suggestion, and question with examples.
4. When should you ask for clarification instead of proposing a concrete implementation?
5. Why should fix proposals focus on contracts and impact?
6. How does respecting the author's right to explain differ from accepting every decision?
7. When should a reviewer withdraw a blocker?
8. If the author explains verbally yet lacks tests for a critical failure mode, what should the reviewer do?
9. Why should blockers not be used for preferences around streams, names, or line counts?
10. How should a real security risk be phrased to convey severity without attacking people?
11. How should disagreements be resolved when two implementations are both valid?
12. Who should decide when disagreements involve module conventions vs. business policies?
13. How do you keep reviews from turning into repetitive debates across dozens of comments?
14. Why inspect callers, API contracts, migrations, and background jobs when only one method changed?
15. What can a test comparing two implementations miss if both share the same bug?
16. Why should reviewers re-check the final diff before approving?
17. How should a PR with many nits yet missing high-risk tests be evaluated?
18. After an incident, what should the team improve in the review process instead of blaming people?
19. How do you distinguish an out-of-scope suggestion from a severe risk needing immediate action?
20. Write a comment containing observation, impact, basis, and fix direction for a bug you have encountered.

## Key Takeaways

**Proposing fixes well helps the author clearly see the risks and criteria to guard, while leaving them room to explain context and pick a fitting implementation.** Reviewers must state concrete observations, impact, basis, and severity; authors must reply with context or evidence. Distinguish blockers from suggestions, ask when unclear, stay open to updating your view, and keep disagreements anchored in contracts and behavior. Respecting the author does not weaken quality stewardship; it helps the team make better, fully informed decisions so code stays **reliable, understandable, and easy to change**.
