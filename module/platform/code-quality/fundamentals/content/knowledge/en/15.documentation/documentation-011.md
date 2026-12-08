# Updating Knowledge Alongside Related Code Changes

In the **Documentation** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore a key principle for maintainability: **when a source code change renders an existing understanding of the system untrue, related knowledge must also be updated in a verifiable and handoff-ready way**.

The module's goal is understanding the properties that make source code **reliable, understandable, and easy to change**. Accurate documentation tells readers what the system does, why a decision was made, how to use interfaces, and how to operate safely. Stale documentation, by contrast, causes harm: developers follow outdated contracts, operators execute obsolete recovery steps, or consumers integrate an API using broken examples.

> **The definition of "change complete" should not stop at compiling code and passing tests. If a change alters how others understand, use, test, or operate the system, update the right knowledge sources and verify the new information matches actual behavior.**

This lesson does not ask you to write docs for every line of code. The focus is identifying **which information was impacted**, picking **the accountable location** to update, and making knowledge synchronization a natural part of software development.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why stale knowledge poses risks to correctness, readability, and cost of changing code.
2. Distinguish **executable code**, **tests**, **API contracts**, **operational guides**, **usage docs**, and **design decision records**.
3. Identify which changes require documentation updates and which do not alter public knowledge.
4. Carry out a workflow updating code, tests, contracts, and related knowledge within the same review cycle.
5. Use Java examples to verify that guidance on business rules remains accurate after changes.
6. Curb duplicate docs and select an appropriate *source of truth* for each kind of information.
7. Design completion criteria, checklists, and automated checks to catch stale documentation.
8. Evaluate scenarios requiring doc updates before, simultaneous with, or after deployment without giving users info at the wrong time.

## 2. What Is "Knowledge" in a Software Project?

Knowledge here means the information someone needs to **understand and take the right action** regarding the software—not merely prose stored in a docs folder.

A code change can affect multiple distinct audiences:

- **API consumers:** need endpoints, parameters, errors, compatibility, and version-migration paths.
- **Maintainers:** need invariants, responsibility boundaries, business rules, and rationale for difficult decisions.
- **Testers:** need acceptance criteria, input–output examples, and critical boundary cases.
- **Operators:** need configuration, alert signals, recovery steps, and unsafe actions to avoid.
- **Product or support teams:** need user-observable behaviors and how to explain unusual scenarios.

### 2.1. Where Knowledge Commonly Lives

| Information Container | Best Answers Which Question? | When to Check for Updates? |
| --- | --- | --- |
| **Source code and meaningful names** | What mechanism is being executed? | When logic, names, boundaries, or code contracts change. |
| **Tests and fixtures** | Which behaviors are checked with executable examples? | When requirements, valid inputs, boundaries, or expected outcomes change. |
| **Javadoc / library contracts** | What may callers do; what are exceptions and postconditions? | When APIs or behavioral guarantees change. |
| **API specs, schemas** | What shape and rules govern cross-component communication? | When requests/responses, error states, versions, or fields change. |
| **Usage documentation** | How must users interact and what results will they see? | When usage or observable rules change. |
| **Runbooks / deployment docs** | How to configure, monitor, troubleshoot, and roll back? | When config, infra, alerts, ops steps, or recovery points change. |
| **ADRs / decision logs** | Why was this option picked; which options were rejected? | When a new architectural decision occurs or supersedes an old one. |
| **Release notes / migration guides** | What changed in the new version and what must users do? | When releases impact consumers or operators. |

Each source has a specific role. Never turn them all into copies of the same explanation. For instance, tests can express "exact threshold receives free shipping", while guides clarify the threshold uses pre-discount merchandise totals. Both forms of evidence **complement** each other.

### 2.2. Knowledge Does Not Live Only in the Repository

Information may also live on wikis, dashboards, announcement emails, or support-team answer bases. If the team only updates Markdown inside the repository while the published documentation portal still shows the old contract, users continue receiving wrong information.

Hence, know **which knowledge sources readers actually consume** and **how those sources are published**. Keeping docs close to code aids reviewing, yet does not automatically ensure the published destination is updated.

## 3. Why Updating Documentation With Code Matters

### 3.1. Stale Documentation Creates an Alternate Version of Truth

Suppose code changes free shipping from "500,000 upward" to "300,000 upward for premium customers", yet the integration guide still lists a single 500,000 threshold. Teams might:

1. Build tests for the old rule and file false bug reports.
2. Duplicate fee calculation logic in clients and diverge from the server.
3. Give wrong explanations to customers.
4. "Fix" a supposed bug in code that was actually implementing the new requirement.

Documentation ceases to be an aid; it becomes **a source of errors**.

### 3.2. Code Authors Know Context Best at Edit Time

While making edits, the team clearly grasps the requirement, before–after differences, considered options, and edge cases. Weeks later, the rationale behind a choice fades from memory.

Updating knowledge within the same change cycle captures available context. Leaving a "add docs later" task with no owner or deadline creates **documentation debt**: new code ships while old understanding keeps circulating.

### 3.3. Same Change Does Not Always Mean Same Publish Moment

Engineering workflows and when users need to see information **do not always coincide**:

- For internal changes, docs and code can update in the same pull request.
- For APIs with transition windows, migration guides must publish **before** removing old behavior.
- For unreleased flag-gated features, docs can be prepared and reviewed early yet published only once the feature is ready.
- For operational procedures spanning infra steps, runbooks must mirror each stage's actual state, avoiding publishing commands that do not work yet.

The principle is **managed together in a verifiable change plan**, not forcing every doc page to publish at the exact second code merges.

## 4. Classifying Changes to Know Which Knowledge Needs Updating

A tiny line-count diff can still have broad information reach. Judge by **behavior and audiences**, not diff size alone.

| Change Type | Example | Knowledge Sources to Check |
| --- | --- | --- |
| **Business behavior** | Changing free-shipping threshold or refund eligibility. | Acceptance criteria, boundary tests, user docs, support guides. |
| **API contract** | Changing field types, pagination, error codes, parameter requiredness. | Schemas/OpenAPI, Javadoc or SDK, contract tests, migration/release notes. |
| **Configuration** | Adding env vars or changing defaults. | Deployment docs, sample configs, rollback procedures, runbooks. |
| **Data and schema** | Adding required columns, altering state meanings. | Migration guides, data models, recovery steps, integration tests. |
| **Security and access control** | Changing permissions needed to call an endpoint. | API usage guides, auth policies, authorization tests, relevant notices. |
| **Operations** | Changing health checks, alerts, retries, or backups. | Runbooks, dashboards, on-call guides, deployment instructions. |
| **Design / module boundaries** | Extracting a policy into another service. | ADR if significant, architecture diagrams, ownership records. |
| **Behavior-preserving refactor** | Renaming local variables, extracting private helpers. | Check if Javadoc, diagrams, or guides depended on old details; no new docs needed if unaffected. |
| **Bug fix** | Fixing `>` to `>=` at threshold. | Regression tests, docs if previously wrong, release notes if user-facing. |

This table is a **guide**, not a mandate to touch every document on every edit. An internal-only change altering zero contracts may only need tests and a clear PR description.

## 5. Identify "Related Knowledge" Instead of Writing Docs Indiscriminately

Start from one question:

> "If someone keeps following existing information after this change deploys, could they make a wrong decision?"

If yes, locate that source and update or version-tag it.

### 5.1. Three Information Layers to Check

**Layer 1 — What the system promises.** E.g. fee calculation accepts non-negative amounts, API returns 400 on invalid params, feature has version limits. This is the contract callers rely on.

**Layer 2 — What maintainers need to know.** E.g. why shipping uses subtotal **before** discounts, why two operations share a transaction, or why backward-compatibility aliases exist.

**Layer 3 — What operators must do.** E.g. which environments enable feature flags, rollback steps, when caches refresh, and how to spot unapplied config.

When behavior shifts, not all three layers necessarily change. Yet **deliberately inspect each layer**, rather than assuming "unit tests updated equals knowledge updated".

### 5.2. Avoid Transcribing Details Easily Inferred From Code

Comments like this add little value:

~~~java
// Increase count by one
count++;
~~~

Readers already see the increment. If a business invariant states "each successful transaction may increment usage count only once", that belongs in contracts or tests; it **cannot be reliably deduced** from a `++` operator alone.

Good docs prioritize **purpose, guarantees, exceptions, assumptions, and usage**, rather than narrating implementation lines.

## 6. Java Example: Changing Shipping Rules and Updating Knowledge Together

Consider a store with a shipping fee calculation feature. Old policy:

> All customers with orders from 500,000 minor units upward get free shipping. Lower orders pay 30,000.

New policy:

> **STANDARD** customers get free shipping from 500,000; **PREMIUM** customers get free shipping from 300,000. Thresholds compare against **merchandise subtotal before discounts**. The flat fee below threshold remains 30,000.

This is a **hypothetical example** illustrating knowledge updates, not a universal policy.

### 6.1. Code Version Before the Change

~~~java
final class ShippingFeeCalculatorBefore {
    static long calculate(long merchandiseSubtotalCents) {
        if (merchandiseSubtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return merchandiseSubtotalCents >= 500_000 ? 0 : 30_000;
    }
}
~~~

Old documentation might read:

~~~markdown
Shipping fee:
- Merchandise subtotal from 500,000 upward: free.
- Merchandise subtotal below 500,000: 30,000 fee.
~~~

For the old version, that description was helpful. Once the policy introduces PREMIUM tiers, it is no longer complete.

### 6.2. Code Version After the Change

Java 17+ example:

~~~java
import java.util.Objects;

enum CustomerTier {
    STANDARD,
    PREMIUM
}

record ShippingPolicy(
        long standardFreeFromCents,
        long premiumFreeFromCents,
        long flatFeeCents) {

    ShippingPolicy {
        if (standardFreeFromCents < 0
                || premiumFreeFromCents < 0
                || flatFeeCents < 0) {
            throw new IllegalArgumentException("Negative policy value");
        }
    }
}

final class ShippingFeeCalculator {
    private final ShippingPolicy policy;

    ShippingFeeCalculator(ShippingPolicy policy) {
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    long calculate(long merchandiseSubtotalCents, CustomerTier tier) {
        if (merchandiseSubtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        Objects.requireNonNull(tier, "tier");

        long threshold = tier == CustomerTier.PREMIUM
                ? policy.premiumFreeFromCents()
                : policy.standardFreeFromCents();

        return merchandiseSubtotalCents >= threshold
                ? 0
                : policy.flatFeeCents();
    }
}
~~~

Calling with the illustrative policy:

~~~java
var policy = new ShippingPolicy(500_000, 300_000, 30_000);
var calculator = new ShippingFeeCalculator(policy);

long standardFee =
        calculator.calculate(400_000, CustomerTier.STANDARD); // 30_000
long premiumFee =
        calculator.calculate(400_000, CustomerTier.PREMIUM);  // 0
~~~

Now behavior depends not just on subtotal, but also on **customer tier**. The old docs lack an input that determines the fee. If clients keep estimating locally with a single 500,000 threshold, they will display fees mismatching the backend.

### 6.3. Updating Behavior Docs at the Authoritative Source

Updated documentation might read:

~~~markdown
## Shipping Fee Rules

Free-shipping thresholds are evaluated against **merchandise subtotal
before discounts**, measured in the system's smallest currency unit.

| Customer Tier | Free Shipping Threshold |
| --- | ---: |
| STANDARD | From 500,000 upward |
| PREMIUM | From 300,000 upward |

Below the corresponding threshold, the shipping fee is 30,000.

- Negative merchandise subtotal: invalid input.
- At the **exact threshold**: free shipping.
- Figures are configured in ShippingPolicy; do not duplicate
  constants across multiple parts of the application.

Example: merchandise subtotal 400,000 → STANDARD pays 30,000,
PREMIUM pays 0.
~~~

This documentation states **business semantics** not fully conveyed by a function signature: pre-discount totals, tier-based thresholds, exact-boundary inclusiveness, and currency units.

If actual figures move to runtime configuration, do not copy hardcoded numbers into a page as if they never change. Publish **the rule that values come from managed policy**, with versions or effective dates, and maintain one source of truth for active numbers.

### 6.4. Updating Tests at the Same Business Boundaries

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator(
                    new ShippingPolicy(500_000, 300_000, 30_000));

    @Test
    void standardJustBelowThresholdPaysFlatFee() {
        assertEquals(30_000,
                calculator.calculate(499_999, CustomerTier.STANDARD));
    }

    @Test
    void standardAtThresholdGetsFreeShipping() {
        assertEquals(0,
                calculator.calculate(500_000, CustomerTier.STANDARD));
    }

    @Test
    void premiumJustBelowThresholdPaysFlatFee() {
        assertEquals(30_000,
                calculator.calculate(299_999, CustomerTier.PREMIUM));
    }

    @Test
    void premiumAtThresholdGetsFreeShipping() {
        assertEquals(0,
                calculator.calculate(300_000, CustomerTier.PREMIUM));
    }

    @Test
    void bothTiersUseDifferentThresholdsOnSameSubtotal() {
        assertEquals(30_000,
                calculator.calculate(400_000, CustomerTier.STANDARD));
        assertEquals(0,
                calculator.calculate(400_000, CustomerTier.PREMIUM));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(-1, CustomerTier.PREMIUM));
    }

    @Test
    void rejectsMissingTier() {
        assertThrows(NullPointerException.class,
                () -> calculator.calculate(100_000, null));
    }
}
~~~

The test suite confirms the behaviors described in docs. Later, if thresholds or tiers change, the team must review **both tests and documentation**. Tests do not replace user-facing descriptions; conversely, documentation cannot execute itself to catch regressions.

### 6.5. Change Impact Map

| Artifact | What Must Be Verified? | Usually Appropriate Action |
| --- | --- | --- |
| Fee calculation code | Receives tier properly and computes right at thresholds? | Update logic and calling contract. |
| Unit tests | Has STANDARD/PREMIUM cases right around thresholds? | Update test cases. |
| API or SDK if adding tier parameter | Must callers send a new field; what is default? | Update schema, contract tests, migration guides. |
| Business documentation | Are new thresholds and "pre-discount" meaning clear? | Update guide at authoritative source. |
| Config and operations | Who manages policy; how to roll back if wrong? | Update config guide/runbook if needed. |
| User interface | Does displayed price use the same decision source? | Check UI notices or user documentation. |
| Release notes | Does change affect consumers of the new version? | Announce change and effective timing appropriately. |

**Limitation of the example:** it presents only an in-memory calculation. No API, database, payment flow, or production policy update exists yet. Table rows are **review checkpoints**, not claims that the illustrative system contains those components.

## 7. Why "Tests Were Updated" Is Not Enough

Tests are **executable documentation** for concrete behaviors. They excel at guarding boundaries and preventing regressions, yet have limitations:

- API consumers may lack access to or struggle to read a service's internal test suite.
- Unit tests do not fully describe wire formats, access permissions, or compatibility rules.
- Tests may omit design rationale: "why are thresholds based on pre-discount totals?".
- Tests do not tell on-call operators how to verify deployments, spot misconfigs, or recover.
- Tests can also suffer from wrong oracles if requirements were unconfirmed.

Conversely, lengthy docs without regression tests quickly drift from code.

**Effective combination:** contracts state *what must hold*, tests supply executable examples catching drift, and decision notes explain *why the choice exists*.

### 7.1. Do Not Turn Tests Into Brittle Mirrors of Implementation

A test verifying only that `calculate` calls a private helper named `getThreshold` breaks easily during refactoring, even if the returned fee stays identical. Tests should prioritize **observable behavior**: whether PREMIUM gets free shipping at its threshold, and whether invalid inputs are handled as promised.

Likewise, docs should not record call sequences of private helpers if consumers do not depend on them.

## 8. Managing Sources of Truth and Avoiding Fragile Duplication

A system could hold three copies of shipping rules:

1. Constants in Java source.
2. Production environment config.
3. A numbers table in a wiki.

If all three are edited manually, sooner or later they diverge. **Updating "alongside code" does not mean copying the same numbers into as many places as possible.**

### 8.1. Distinguish Sources of Truth by Data Type

No single file is the source of truth for every aspect:

| Information | Primary Accountable Source |
| --- | --- |
| Active policy values in an environment | Config/policy managed with workflow and versioning. |
| Calculation logic and algorithm invariants | Source code with matching contract and tests. |
| Public API shape | Versioned API spec/schema. |
| Rationale behind architectural choices | Managed ADR or decision record. |
| Deployment and recovery procedures | Runbooks with operational owners. |
| How users use a feature | Version-accurate published user docs. |

What matters is readers knowing **which place holds authority for the question they are asking**.

### 8.2. Prefer Controlled Derivation When Possible

If an API schema is authoritative, API reference docs can be **generated from the schema** to reduce manual drift. If a config table must display in an admin portal, pull data straight from the config source rather than copying tables across pages.

Still, auto-generated content cannot explain **business intent** or **decision rationale**. Guides covering behavior, usage scenarios, and critical warnings still need intentional authoring or confirmation.

### 8.3. When Repetition Is Unavoidable, Set Sync Rules

Repetition cannot always be eliminated: release notes must summarize changes already in API guides; training lessons need self-contained examples.

When repeating:

- Link to the authoritative source if readers need latest details.
- State the version and effective date of examples.
- Assign someone to review when contracts change.
- Avoid copying long config tables onto multiple pages.
- Verify critical copies during the release process.

## 9. Updating Javadoc and Comments When Contracts Change

### 9.1. Javadoc Must Clarify What Callers Depend On

For an API shared across teams, Javadoc can state:

~~~java
// Example showing Javadoc placement on an illustrative interface.
interface ShippingFeeContract {
    /**
     * Calculates the shipping fee for a merchandise subtotal and customer tier.
     *
     * <p>The free-shipping threshold is applied to the merchandise subtotal
     * before discounts. The applicable threshold is selected by customer tier.
     *
     * @param merchandiseSubtotalCents subtotal before discounts, non-negative
     * @param tier customer tier, must not be null
     * @return zero when the subtotal meets the tier threshold;
     *         otherwise the configured flat shipping fee
     * @throws IllegalArgumentException if subtotal is negative
     * @throws NullPointerException if tier is null
     */
    long calculate(long merchandiseSubtotalCents, CustomerTier tier);
}
~~~

This is an **example of Javadoc on an interface**, not a recommendation to create extra interfaces solely to host docs. In the `ShippingFeeCalculator` design from section 6, you can place matching Javadoc directly on the real `calculate` method. The goal is documenting the contract callers need, not inventing dummy implementations or unnecessary abstraction layers.

Javadoc helps because it sits close to the interface maintainers read. Yet if a threshold constant changes via configuration, describe the **applicable rule** rather than hardcoding a value that will not stay fixed.

### 9.2. "Why" Comments Matter More Than "What" Comments

Example:

~~~java
// Evaluate free shipping before applying discounts because the
// checkout policy defines eligibility using merchandise subtotal.
long threshold = tier == CustomerTier.PREMIUM
        ? policy.premiumFreeFromCents()
        : policy.standardFreeFromCents();
~~~

A comment explaining a decision prevents misunderstandings when someone later looks only at the expression. Yet comments must also be reviewed when policies change. A wrong comment sitting next to code harms more than having no comment.

### 9.3. Do Not Turn Comments Into History Logs

Do not prepend comment chains like "2023 fixed A, 2024 fixed B, 2025 reverted to A" to every method. Git history, issues, or ADRs are better homes for long-term change context when genuinely worth preserving.

Inside code, prioritize **the contract true right now** and non-obvious reasons.

## 10. Recording Design Decisions When Trade-Offs Matter

Some changes do more than alter behavior—they create **hard-to-reverse decisions**: caching with invalidation policies, switching from sync to async APIs, choosing state storage models, or setting module boundaries.

In those cases, a short *Architecture Decision Record (ADR)* helps future readers understand not just the selected option, but **conditions making it reasonable**.

Example ADR content:

~~~markdown
# Decision: Use tier-based shipping fee policy

Status: Accepted for the version under development

## Context
Free-shipping thresholds differ between STANDARD and PREMIUM.
Rules must remain consistent everywhere shipping fees are computed.

## Decision
Use ShippingPolicy to hold thresholds and flat fee;
ShippingFeeCalculator selects the threshold based on CustomerTier.

## Options Considered
- Duplicate logic in each client.
- Build a general-purpose rule engine upfront.
- Use one centralized policy and simple calculation.

## Rationale
Current needs have two clear variants; a general rule engine
lacks sufficient justification yet.

## Consequences
Must manage the policy configuration source and update tests
for each customer tier when policies change.
~~~

ADRs do not list every line of code, do not replace Javadoc or tests, and should not be written for variable renames. Their value lies in preserving **decisions, alternatives, and consequences** when those details continue influencing architecture ahead.

When an old decision is replaced, mark it superseded and link to the new decision rather than erasing history and leaving future readers puzzled why the current structure exists.

## 11. APIs and Compatibility: Knowledge Must Reach Consumers

A change tiny inside a service can be huge for clients.

Suppose an API currently accepts:

~~~json
{
  "merchandiseSubtotalCents": 400000
}
~~~

And adds tier-based shipping. If the new API version expects `customerTier`, clarify:

- Is the new field **required**?
- How are older clients omitting the field handled?
- Can the backend resolve customer tier from authenticated identity instead of trusting client-sent fields?
- Which error code returns if the value is invalid?
- Is there a transition period or a new API version?
- Which clients must update before rollout?

Example new request shape, **for spec illustration only**:

~~~json
{
  "merchandiseSubtotalCents": 400000,
  "customerTier": "PREMIUM"
}
~~~

**Security note:** if premium benefits come from server-side customer profiles, the API must not blindly trust client-asserted `customerTier` values. Identity and data verification rules are part of the contract and must be explained and tested.

### 11.1. When Breaking Compatibility Occurs

A solid plan may include:

1. Identifying affected clients or services.
2. Publishing migration guides and sunset dates before cutting off old behavior when possible.
3. Updating schemas, request/response examples, and contract tests.
4. Providing backward compatibility or versioning when needed.
5. Rolling out in defined stages and monitoring legacy version traffic.
6. Marking legacy docs as version-specific so they do not look current.

Never edit docs to show the new API as active while production still runs the old API. Conversely, never deploy a new contract and abandon clients relying on old docs.

## 12. Runbooks, Configuration, and Operational Knowledge

A code change invisible in the UI can still directly affect on-call responders.

For example, adding a policy cache to a service may require updating:

- Config for TTL, max size, refresh source.
- Metrics/alerts for cache misses or refresh errors.
- How to check which policy version a node uses.
- Safe procedure to disable caching if stale data is suspected.
- Recovery steps after bad config changes.

A helpful runbook usually answers:

| Operational Question | Example Info Needed |
| --- | --- |
| How do we know the system is impacted? | Metric names, alert signals, user impact. |
| How to verify the cause? | Steps checking version/policy without accessing secrets. |
| Safe remediation steps? | How to roll back config, toggle off features, and revisit triggers. |
| What **must not** be done? | Do not delete active data; do not manually edit quotas. |
| When to escalate? | Signs exceeding handling scope and responsible person/team. |
| How to confirm recovery? | Behavioral evidence, metrics, and confirmation tests. |

**Never put real credentials or tokens in runbooks** just to speed up onboarding. Docs should point to proper authorization and secrets management tools.

### 12.1. Operational Changes May Need Docs Before Code Runs

If a rollout requires operators to create config or run migrations beforehand, guides should be reviewed and ready prior to dependent deployment steps. Clearly state **ordering, safety preconditions, and recovery plans**.

## 13. Knowledge Sync Workflow Across a Change Lifecycle

### 13.1. Before Coding: Identify Contracts and What Will Change

Upon receiving a requirement, jot down a brief impact tree:

~~~text
New requirement
    |
    +-- Which behavior changes?
    +-- Who uses / tests / operates that behavior?
    +-- Where does current knowledge live?
    +-- Any compatibility, config, or data changes?
    +-- What evidence verifies the new behavior?
~~~

The goal is not kicking off a massive writing project—simply spotting **which knowledge outputs are impacted** and who owns updating them.

### 13.2. During Implementation: Update Code and Knowledge in the Same Review Cycle

An easy-to-follow workflow:

1. Translate requirements into acceptance criteria, including boundary cases.
2. Edit code and add/update tests for committed behavior.
3. Update affected Javadoc, schemas, guides, or runbooks.
4. Link changes in the PR so reviewers see **code–tests–docs** describing one unified rule.
5. Note which docs cannot publish until feature activation or release.
6. If migration phases exist, record timing and owners for each step.

When external docs follow separate processes, attach a link to the draft or tracked publishing task in the PR. Do not mark work complete if users still see only old guidance without a clear update plan.

### 13.3. During Review: Check Consistency, Not Just Spelling

Reviewers can verify:

- Do numbers and boundaries match across tests, code, and docs?
- Are new inputs/outputs explained with consistent names and units?
- Do doc examples genuinely work on the referenced version?
- Are error contracts, permissions, and effective timing stated?
- Is rationale for unusual decisions recorded in the right place?
- Can operators follow the runbook accurately post-rollout?
- Do any legacy docs need updating, version-tagging, or archiving notices?

This review turns documentation into **a verifiable part of the change**, rather than an afterthought checked last.

### 13.4. After Deployment: Confirm Information Reached Readers

If docs publish on a web portal, verify the right version appears live. For changes involving migrations, monitor whether clients or ops teams have transitioned.

If discrepancies arise between guides and live releases, fix both sides: **source content** and **publishing channel**. Accurate Markdown sitting in Git helps nobody if readers are routed to a stale portal page.

## 14. Automation to Reduce Stale Documentation

Not every kind of knowledge can be automated, yet common drift patterns can be guarded.

| Check | Purpose | Limitation |
| --- | --- | --- |
| Build Java examples in docs | Detects syntax/API shifts. | Compiling does not prove business correctness. |
| Run doctests or executable snippets | Compares outputs and executes runnable samples. | Covers only wired samples. |
| Generate reference docs from schemas | Reduces drift between technical contracts and reference pages. | Does not replace purpose and trade-off explanations. |
| Producer/consumer contract tests | Catches shape or API guarantee mismatches. | Does not replace all end-to-end user journeys. |
| Link checker | Finds broken links and missing targets. | Working links do not prove content accuracy. |
| Config sample checks | Finds missing or unsupported config keys. | Syntactically valid samples may not be production-safe. |
| Doc linting / heading checks | Keeps structure readable and publishable. | Does not verify business meaning. |
| PR checklists / CODEOWNERS | Reminds accountable reviewers to check knowledge impact. | Can degrade into checkbox theater if unread. |

### 14.1. Pick Checks With Good Value-to-Cost Ratios

Small projects rarely need elaborate publishing pipelines. Start with **docs near changes, short checklists, and contract-aware reviewers**. As clients, versions, and docs scale up, automating example builds, contract tests, or schema-driven docs becomes worth the investment.

### 14.2. Never Use Tools to Substitute for Business Understanding

An example `shippingFee(500_000)` can compile and run yet output the wrong fee if expectations were mistyped. Tools verify technical consistency; **business owners** must confirm requirement meaning on real changes.

## 15. Common Pitfalls in Knowledge Management

### 15.1. Updating Only Code Because "Tests Are Green"

Tests do not teach API consumers new parameters, guide deployments, or explain why a special branch exists.

**Improvement:** identify impacted readers and update the information sources they use.

### 15.2. Deferring Docs Weeks Later With No Plan

Key context from edit time gets forgotten; other teams have already relied on old guides.

**Improvement:** include knowledge updates in the definition of done, or create tracked publishing tasks with clear owners and timing when publishing separates from deployment.

### 15.3. Copying the Same Numbers Into Many Places

Every copy is another place that can go stale. A small config change becomes a treasure hunt across wikis and comments.

**Improvement:** define a source of truth per info type; where copies are unavoidable, version-tag or link to the source and check sync.

### 15.4. Recording How Without Why

A diagram shows two services talking yet fails to explain why a queue was chosen over direct calls. Future maintainers may "simplify" it and break fault tolerance.

**Improvement:** capture constraints and trade-offs in ADRs or design docs when carrying long-term value.

### 15.5. Over-Documenting Private Implementation Details

Changing a private helper turns dozens of doc pages "wrong" even though public behavior stayed identical.

**Improvement:** document stable contracts and concepts; document internals only when maintainers truly need them to edit safely.

### 15.6. Failing to Distinguish Effective Versions

New docs appear before feature flags enable, or old docs lack deprecation markers, misleading clients.

**Improvement:** mark versions, rollout phases, and support statuses where readers see them.

### 15.7. Letting Sensitive Info Leak Into Docs

Deployment guides can accidentally hold tokens, customer data, real connection strings, or copied production data.

**Improvement:** use fake samples, proper secrets managers, and access controls; audit content before publishing.

## 16. Case Study: Changing an Order-Creation API

Previously, clients sent an order-creation request and received results immediately. The team switched to asynchronous processing because inventory confirmation takes considerable time. The new API returns a job ID; clients must poll status to learn whether the order succeeded or failed.

Backend code and unit tests were updated; load dashboards improved. However, API guides still show sample responses containing an immediate `orderId`, and the runbook still states "if the request returns success, the order is saved".

**Questions:**

1. Which statements in current documentation are now wrong?
2. Which user/consumer groups are affected?
3. What is the minimum set of knowledge sources needing updates?
4. Can the change be deemed complete if the backend works well yet clients do not know how to poll jobs?
5. What evidence verifies the new documentation matches real behavior?

**Analysis hints:**

- **Response contract changed:** receiving a job ID differs from receiving a completed order. "Accepted" must never be equated with "Completed" unless business rules guarantee it.
- **Both clients and operations are impacted:** clients must handle pending states, timeouts, failures, and retries; on-call responders must distinguish queue backlogs from order-creation failures.
- **Related docs:** API specs, request/response samples, migration guides, error states, contract tests, runbooks, and release notes.
- **Communication timing matters:** if breaking compatibility, provide versioning or transition windows rather than leaving old clients guessing.
- **Evidence:** integration tests covering order submission and status polling, checking doc samples against staging environments, testing retry/idempotency, and appropriate monitoring points.

This exercise illustrates that **getting the algorithm right is not enough** when how others use the software also changes.

## 17. A Pull Request Checklist You Can Use

- [ ] I clearly identified which behavior, contract, or operational step changed.
- [ ] Affected reader groups were identified.
- [ ] Tests and acceptance criteria reflect new rules, including boundary values.
- [ ] Javadoc/comments at relevant boundaries still accurately describe behavior.
- [ ] API schemas, examples, SDKs, and contract tests are updated when interfaces change.
- [ ] User guides and support team docs reflect accurate observable rules.
- [ ] Configuration, migrations, and runbooks are updated when operations change.
- [ ] Important architectural decisions record context, alternatives, and consequences when needed.
- [ ] Dynamic values are not copied into multiple hard-to-sync places.
- [ ] Docs and code use consistent terminology, units, states, and version scopes.
- [ ] Critical examples were verified in an appropriate way.
- [ ] Docs contain no passwords, tokens, or real customer data.
- [ ] If docs publish post-deploy, owners, timing, and conditions are clear.
- [ ] Legacy docs were updated, version-tagged, or marked non-current as needed.
- [ ] Reviewers can cross-check code–tests–docs and explain the new behavior consistently.
- [ ] If no doc update was made, there is a clear reason why the change affects no relied-upon knowledge.

## 18. Practical Rule: Small Changes Get Proportional Updates

Not every diff needs a new document. When renaming variables, formatting, or internal optimizations **preserve behavior and boundaries**, confirming existing docs remain accurate can suffice.

Conversely, a one-character edit from `>=` to `>` can alter threshold contracts and invalidate business guides. **Knowledge impact is not proportional to lines changed.**

A three-tier rule helps:

| Impact Level | Appropriate Handling |
| --- | --- |
| **No relied-upon knowledge changed** | Confirm existing docs remain accurate; avoid pointless doc churn. |
| **Local behavior or contract changed** | Update tests, Javadoc, or related docs at accountable sources. |
| **Integration, deployment, or operations changed** | Plan matching documentation, migrations, notices, and release timing. |

The goal is **accurate, easy-to-maintain documentation**, not maximizing page counts.

## 19. Summary

**Updating knowledge alongside related code changes** is a practice protecting correctness and maintainability. Shipping new code while guides, tests, contracts, or runbooks still describe old ways creates conflicting versions of truth, leading others to fix the wrong places or operate unsafely.

In **CODE_QUALITY_FUNDAMENTALS**, start from a change's real impact: **who needs to know what to use, test, modify, and operate the system safely?** Then update the right knowledge sources, verify consistency against executed behavior, and embed doc review/publishing into the change lifecycle.

A reliable project does not merely have code running right today—it also holds **knowledge accurate enough for the next person to understand why it works, spot when it changes, and continue evolving it safely**.
