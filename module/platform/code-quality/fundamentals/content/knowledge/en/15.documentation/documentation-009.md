# Documentation Close to Code Still Needs Someone Accountable

A development team keeps READMEs, configuration guides, API specifications, and usage examples right inside the repository. Every pull request runs Markdown and link checks. Even so, the documentation can still be wrong: the code changed how shipping fees are calculated, the README still describes the old policy, and the on-call engineer only finds out after customer complaints arrive.

**Placing documentation close to code makes it easier for editors to see and update, yet does not automatically guarantee the documentation is accurate, complete, and maintained.**

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that determine whether source code is reliable, understandable, and easy to change. In the **Documentation** chapter, quality is not just how many pages of guides exist. Good documentation must help others **use contracts properly, understand design rationale, make changes safely, and handle incidents**. Achieving that requires combining **sensible document placement, an update lifecycle, and explicit ownership accountability**.

This lesson focuses on operating documentation close to code (**docs-as-code**) without mistaking tool convenience for human responsibility.

## 1. What Does "Documentation Close to Code" Mean?

**Documentation close to code** means the information needed to understand and use a component lives where people editing that component can easily discover it—usually inside the repository or change-management tools tied to the code.

Examples:

- **Javadoc** beside public Java APIs, describing inputs, outputs, exceptions, and key conditions.
- **Module README** describing purpose, how to run tests, minimal config, and integration entry points.
- **Usage examples** or sample requests near API contract definitions.
- **ADR (Architecture Decision Record)** capturing architectural decisions and trade-offs affecting the module.
- **Schema/migration docs** accompanying related data changes.
- **Operational runbooks** linked from the corresponding component or service, even if the primary copy lives in an operations doc system.

"Close" does not necessarily mean the exact same directory. More important is being **easy to find from where work happens**, having links to authoritative sources, and being updatable within the same change.

### Example Layout in a Repository

~~~text
checkout/
  README.md                      # Module usage and operations
  docs/
    decisions/
      0003-shipping-policy.md     # Rationale for policy structure
    api-contract.md               # Module communication contract
  src/
    main/java/
      com/example/checkout/
        ShippingFeePolicy.java    # Code and API Javadoc
    test/java/
      com/example/checkout/
        ShippingFeePolicyTest.java
~~~

This layout illustrates **one possible organization**, not a mandatory structure. A small project may only need a README and Javadoc. A multi-service platform may use a central documentation portal while still keeping **canonical links** beside the code.

## 2. Why Is Documentation Close to Code Useful?

When documentation and code appear in the same review flow, the team has a better chance of spotting inconsistencies between them.

| Benefit | Mechanism Creating the Benefit | Limitation |
| --- | --- | --- |
| **Discoverability** | Someone reading a Java class sees Javadoc, README, or links to related designs. | Proximity does not guarantee clarity. |
| **Co-editing** | One pull request can modify code, tests, examples, and docs together. | Authors can still skip updating docs. |
| **History tracking** | Git shows which change modified the docs. | History only shows who edited, not that the decision was properly approved. |
| **In-context review** | Reviewers see differences between old and new contracts right in the diff. | Without a business-savvy reviewer, content can still be wrong. |
| **Partial automation** | CI can check links, runnable examples, structure, and formatting. | Machines cannot tell whether prose still matches real business policy. |
| **Onboarding support** | READMEs and examples explain how to run and why the module exists. | Changing data or environments can make guides stale. |

**The main benefit is reducing friction between editing code and updating docs**, not eliminating the need for someone accountable.

## 3. Why Close-to-Code Documentation Can Still Be Wrong

Consider this sequence of events:

1. The original contract specifies orders from **500,000 VND** get free standard shipping.
2. Product requests adding an **express surcharge of 20,000 VND**, even when standard shipping is free.
3. A developer updates the Java method and adds tests for express delivery.
4. The pull request includes only code and tests, while the README still reads "orders from 500,000 VND get all shipping fees waived".
5. CI passes Markdown formatting and link checks.

Nothing above verified that README content was re-examined. Valid links do not mean the linked information is right. Files sitting in the same repository do not mean the editor understood **impacts on users, APIs, and operations**.

The core issue is **documentation drift (docs diverging from the actual system)**. It can stem from:

- Business rules change yet Javadoc and README do not.
- A config key or default changes yet deployment guides keep the old value.
- An API changes error codes yet HTTP examples show old codes.
- Recovery steps change yet runbooks remain un-updated.
- Module names or responsibility scopes shift while architecture diagrams depict the old split.
- Owners leave or switch teams, leaving nobody knowing who should review what.
- Authors check only that "a doc page exists" without checking whether "this page answers the critical questions accurately".

**Documentation can be wrong without having a single syntax error.** That is why owners, review criteria, and verification evidence are needed.

## 4. Who Is Accountable for Documentation?

Documentation should not be something "added whenever someone has spare time". Every type of documentation needs an **explicit owner accountable for accuracy and freshness**, even though writing may be shared.

A pragmatic role model:

| Role | Primary Responsibility | Example |
| --- | --- | --- |
| **Content owner** | Ensures docs are monitored and updated when contracts or processes change. | Checkout team owns shipping policy and module README. |
| **Change author** | Identifies documentation impact and updates affected content in the PR. | Developer updating the formula and usage examples. |
| **Technical reviewer** | Verifies docs match code, contracts, and failure cases. | Reviewer compares Javadoc against code and tests. |
| **Business or ops reviewer** | Confirms policy wording or runbooks match real needs. | Product owner confirms surcharge; SRE confirms recovery steps. |
| **Doc consumer** | Reports confusing, stale, or missing parts, without bearing sole duty to fix everything. | Integration team flags an unusable API example. |

One person may wear multiple hats in a small team. **What to avoid is diffuse collective responsibility with no decision-maker**: everyone "can update it", yet nobody must give final sign-off.

### Tie Accountability to Components, Not Only Individuals

If you only write "docs handled by person A" without handoff mechanisms, docs easily rot when A goes on vacation or changes projects. Tie ownership to **the service/module owning team**, with on-call or backup coverage as needed.

Example governance table:

| Documentation | Responsible Team | When Must It Be Re-Reviewed? |
| --- | --- | --- |
| ShippingFeePolicy Javadoc | Checkout Engineering | When changing parameters, formulas, exceptions, or return semantics. |
| Checkout README | Checkout Engineering | When changing how to run, config, or main use cases. |
| Shipping fee specification | Product + Checkout | When changing thresholds, surcharges, or applicability policies. |
| Notification failure runbook | Service Operations Team | When changing alerts, dependencies, or recovery steps. |
| Pricing strategy ADR | Team's architecture decision keepers | When the decision is superseded or context shifts substantially. |

This is an illustrative assignment; each organization must define approval roles aligned with existing processes.

## 5. Java Example: Contract of a Shipping Fee Method

Suppose the confirmed policy is:

- Merchandise subtotal **subtotalVnd** must be non-negative.
- If subtotal is **under 500,000 VND**, standard fee is **30,000 VND**.
- From **500,000 VND** upward, standard fee is **0 VND**.
- If express delivery is chosen, add **20,000 VND**, even when standard fee is 0.
- The function has no side effects and returns total fee in whole VND.

Here is a Java 17 example with **Javadoc accurately describing the decision cases**:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_STANDARD_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;
    private static final long EXPRESS_SURCHARGE = 20_000L;

    private ShippingFeePolicy() {
    }

    /**
     * Calculates shipping fee in whole VND.
     *
     * <p>Orders with subtotal from 500,000 VND receive free standard
     * shipping. Express delivery always adds 20,000 VND, even for
     * orders qualifying for free standard shipping.</p>
     *
     * @param subtotalVnd merchandise value, must not be negative
     * @param express true if express delivery is requested
     * @return total shipping fee in VND
     * @throws IllegalArgumentException if subtotalVnd is negative
     */
    public static long calculate(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must not be negative");
        }

        long standardFee =
                subtotalVnd >= FREE_STANDARD_THRESHOLD
                        ? 0L : STANDARD_FEE;

        return standardFee + (express ? EXPRESS_SURCHARGE : 0L);
    }
}
~~~

With this policy, an example table can go into the README or spec:

| subtotalVnd | express | Standard Fee | Express Surcharge | Total Fee |
| ---: | :---: | ---: | ---: | ---: |
| 499,999 | false | 30,000 | 0 | **30,000** |
| 499,999 | true | 30,000 | 20,000 | **50,000** |
| 500,000 | false | 0 | 0 | **0** |
| 500,000 | true | 0 | 20,000 | **20,000** |
| 700,000 | true | 0 | 20,000 | **20,000** |

The illustrative function is simplified: it does not yet account for remote areas, promo codes, taxes, other service types, or validating amounts against a payment system. **Never extrapolate** cases absent from the spec.

### Example of Outdated Documentation

After code adds the express surcharge, the following guide sentence becomes wrong:

~~~markdown
Orders from 500,000 VND have all shipping fees waived,
regardless of delivery method.
~~~

A more accurate phrasing:

~~~markdown
Orders from 500,000 VND qualify for free standard shipping.
If express delivery is chosen, a 20,000 VND surcharge applies.
~~~

Changing a single word or line can fix major misunderstandings for customers and support teams. Catching this does not come from a Markdown linter, but from **someone comparing documentation against approved rules**.

## 6. Tests Can Make Part of Documentation Executable

Examples illustrating the contract can be verified via tests. For the policy in section 5, JUnit 5 cases:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void belowThresholdPaysStandardFee() {
        assertEquals(30_000L,
                ShippingFeePolicy.calculate(499_999L, false));
    }

    @Test
    void atThresholdStandardShippingIsFree() {
        assertEquals(0L,
                ShippingFeePolicy.calculate(500_000L, false));
    }

    @Test
    void expressSurchargeStillAppliesAtThreshold() {
        assertEquals(20_000L,
                ShippingFeePolicy.calculate(500_000L, true));
    }

    @Test
    void expressBelowThresholdPaysBothParts() {
        assertEquals(50_000L,
                ShippingFeePolicy.calculate(499_999L, true));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.calculate(-1L, false));
    }
}
~~~

These tests verify **the value table and function contract**, yet do not automatically synchronize Javadoc or the README. Tests can pass while "all fees waived" still sits in the docs.

Some documentation parts are easier to automate checks for:

- Java examples compiled or executed as part of tests.
- JSON samples checked for syntax and schema.
- Parameter names, endpoints, or error codes extracted from a single-source contract.
- CLI commands in guides tested in a sandbox environment.
- Links, headings, referenced files, and diagrams verified to exist or render.

However, points like **"what users should do on error"**, **"why this design was chosen"**, or **"which risks take priority"** still generally require human review with context.

## 7. What Can Be Automated and What Cannot?

| Check | Automatable? | What Still Needs Accountable Humans |
| --- | --- | --- |
| Markdown formatting, headings, internal links | Usually yes | Readability and semantic accuracy. |
| Compiling Java examples | Yes if examples are wired into build/test | Does the example actually teach the right behavior? |
| Matching OpenAPI to implementation schemas | Partially, depending on contract tooling | Does the HTTP contract meet user needs and compatibility? |
| Checking variable names, parameter types in Javadoc | Partially | Are precondition or exception descriptions business-accurate? |
| Reminding to update docs when related code changes | Possible via path rules | Which docs does this change actually impact and how? |
| Checking runbook file existence | Yes | Is the runbook still usable during a real outage? |
| Assigning reviewers by ownership | Possible via repository rules | Are reviewers qualified and did they actually read the content? |
| Verifying "express shipping is free" | Unreliable with syntax linters alone | Policy-aware reviewers must confirm content. |

**Green CI does not equal semantically accurate documentation.** Combine automated checks with owner reviews and real evidence.

### Avoid Creating Formalistic Bureaucracy

A process demanding "every PR must edit README" produces pointless edits. Conversely, assuming "no explanation is ever needed" quickly causes documentation drift.

A more effective approach is requiring a **documentation impact assessment**:

- Does user-visible behavior change?
- Do parameters, error codes, states, config, or operations change?
- Do dependency boundaries, business rules, or architectural decisions change?
- If no documentation update is needed, why?

For a PR renaming local variables without altering contracts, **"no doc update needed; behavior and API unchanged"** is completely reasonable.

## 8. Embedding Documentation Into the Change Lifecycle

View an accountable development workflow as a verifiable chain:

~~~mermaid
flowchart TD
    A["Change request"] --> B["Identify contract and owner"]
    B --> C["Update code and tests"]
    C --> D["Assess affected documentation"]
    D --> E{"Did usage or operations change?"}
    E -- "Yes" --> F["Update Javadoc, README, API docs, or runbooks"]
    E -- "No" --> G["State reason for no update"]
    F --> H["Automated checks and accountable review"]
    G --> H
    H --> I["Deploy and verify"]
    I --> J["Monitor feedback, fix docs when needed"]
~~~

### Before Editing Code

Identify the **source of truth** for the rule:

- Which business spec defines the 500,000 VND threshold?
- What do the API and Javadoc currently promise?
- What data, config, and operational constraints exist?
- Who has authority to decide interpretation when sources conflict?

If a spec is stale or two docs contradict, do not merely copy phrasing from a file near the code and call it the official contract.

### During the Pull Request

Update affected artifacts in sync:

1. **Code:** implement the agreed rule.
2. **Tests:** protect normal, boundary, and failure cases.
3. **Javadoc/API docs:** state preconditions, postconditions, errors, and public behavior changes.
4. **README/examples:** show consumers correct usage.
5. **Runbooks/ADRs if impacted:** document new operational steps or architectural rationale changes.

Not everything must change in every PR. What matters is **not overlooking affected doc types**.

### After Deployment

Verify docs against deployed behavior, especially with feature flags, regional rollouts, or multiple client versions running concurrently. Docs may need **version scope** so they do not describe behavior as "enabled for everyone" when it is only active for a subset of users.

If support or integrators report confusing guides, owners need a mechanism to receive and prioritize fixes rather than letting feedback vanish in private chats.

## 9. Documentation Ownership in the Review Process

Some repositories support path-based reviewer assignment. Example **CODEOWNERS** in environments supporting that mechanism:

~~~text
# Illustrative path-based ownership rules:
/checkout/README.md                     @team-checkout
/checkout/docs/                         @team-checkout
/checkout/src/main/java/                @team-checkout
/operations/checkout-runbook.md         @team-platform
~~~

This is an **illustrative configuration example**, not a command to drop into the current project. Team names, path structures, and mandatory review rules depend on your code-hosting platform and repo setup.

CODEOWNERS helps **route review requests to the right team**, yet does not by itself guarantee:

- Listed assignees are still the active owners.
- Doc content matches the newly modified policy.
- Reviewers tested examples in an appropriate environment.
- Business and technical decisions do not conflict.
- Documentation outside the repository was also updated.

Hence owners must uphold **substantive accountability**: answering questions, resolving conflicts, verifying changes, and organizing updates when feedback arrives.

## 10. One Authoritative Source, Multiple Places Needing Explanation

Some information must appear in multiple places:

- Fee reduction policy in product docs.
- Shipping function Javadoc.
- Example table in README.
- Boundary value tests.
- Answers in customer support guides.

If every place stores the same formula as independent prose, every change risks **forgetting one copy**.

Ways to reduce drift:

1. **Pick one authoritative source** for the rule or contract; clarify who approves it.
2. **Quote, link, or auto-generate docs** from an appropriate source when possible.
3. **Let each location serve its specific reader's needs**, without copying verbatim text unnecessarily.
4. **Verify key examples** through tests and consumer feedback.
5. **Tag versions or applicability scope** when multiple implementations coexist.

Not everything should be generated from code. **Code shows what the system currently does**, which may not represent **desired product rules** if the implementation has a bug. Generating docs entirely from buggy code creates a very consistent explanation of wrong behavior.

**The source of truth is a question of decision authority and intent**, not merely which file is easiest to parse.

## 11. ADRs: Preserve Rationale, Not Duplicate All Code

Architectural decisions are rarely readable from code alone. For example, why did the team separate **ShippingFeePolicy** from **CheckoutService**?

A short ADR might contain:

~~~markdown
# Decision: Separate shipping fee policy

Status: Accepted

Context:
- Multiple flows need to compute the same fee policy.
- Thresholds and surcharges may change per business needs.

Decision:
- Place the formula in ShippingFeePolicy.
- Flows call through a clear contract without duplicating formulas.

Trade-offs:
- Adds one component to maintain.
- Reduces risk of inconsistent fee calculations across flows.

When to revisit:
- When adding multiple delivery methods, markets, or custom policies.
~~~

ADRs do not need to be written for every line of code. They are useful when there are **significant design choices, alternatives, and trade-offs** future editors must understand.

ADR owners must know when a decision is **superseded**. A superseded ADR may still stay for historical value, yet must be marked and linked to the new decision. Never quietly rewrite history to rationalize the current approach.

## 12. READMEs, Javadoc, API Docs, and Runbooks Answer Different Questions

| Doc Type | Primary Question | Example Content | How to Verify |
| --- | --- | --- | --- |
| **Javadoc** | How is the class/method used and what is its contract? | VND units, threshold rules, negative-input errors. | Review with code, boundary tests. |
| **Module README** | What does the module do, how to run and basic usage? | Config, run commands, input/output examples. | Follow instructions in a clean environment. |
| **API specification** | With what data and responses do clients call endpoints? | Request/response schemas, statuses, error codes. | Contract tests, schema validation, compatibility review. |
| **ADR** | Why was this architectural decision chosen? | Context, options, trade-offs, decision status. | Decision participants confirm; link superseding decisions. |
| **Runbook** | During incidents, what to observe and steps to take? | Alerts, dashboards, checks, rollback options. | Drills, safe dry-runs of procedures. |
| **Product docs** | What behavior do end users receive? | Free standard shipping rules and express surcharge. | Confirm with policy owner, user feedback. |

These documents can cross-link without becoming **identical duplicates**. Javadoc readers do not need full operational runbooks; incident responders do not need all implementation details just to find which dashboard to check.

## 13. Documentation Must Describe Failure Cases Too

A README documenting only the happy path is rarely enough for safe integration. For an order-creation API, docs must cover:

- Which conditions cause a request to be rejected?
- What error type is returned for malformed input?
- How does out-of-stock differ from database timeout?
- After an order-creation timeout, how can callers check the outcome?
- Does resending requests require an idempotency key?
- Which error codes are stable for clients vs. display-only messages?

Likewise, runbooks must separate **technical outages** from **normal business rejections**. Seeing many 409 errors from out-of-stock items does not automatically mean the database is broken.

**Accurate documentation must help readers handle non-ideal scenarios**, not only describe what happens when everything goes smoothly.

## 14. Staleness Across Versions and Environments

In practice, you may simultaneously have:

- API v1 and v2 running in parallel.
- Feature flags enabled only for certain tenants.
- "New" docs merged before the software deploys.
- Production config differing from local environments.
- Support teams using old guides written for un-upgraded releases.

Then a statement like "express fee is always 20,000 VND" needs clear **applicability scope** if rollout is uneven. Docs can specify applicable versions, effective dates, feature-flag conditions, or link to matching pages.

Never use a generic "updated today" timestamp in place of telling **which contract applies to whom**.

### Timing Strategy for Updates

- **Before merge:** clearly describe intended changes alongside code and tests.
- **Before rollout:** ensure operators and release docs have matching guidance.
- **During rollout:** indicate rollout scope; support multiple versions if needed.
- **After rollout:** verify real behavior, update or remove transition notes.
- **On deprecation:** mark deprecated, provide migration guides, and preserve history if needed.

Ownership must span this entire lifecycle, not merely the moment a pull request is approved.

## 15. When Documentation Is Owned by Another Team

Not every document affected by a change resides in the same repository. For instance, the Checkout team updates fee policies, while customer help pages are managed by product or support ops.

Then "docs close to code" can still provide **links or handoff pointers**, while final updates require the doc owner on the other side.

Pragmatic handling:

1. Identify **which changes affect users or operations**.
2. Explicitly note **docs needing updates, recipients, and effective times**.
3. Supply **examples, boundary data, and approved rule sources** to avoid differing interpretations.
4. Track the update to completion, especially before high-impact launches.
5. Leave a feedback channel when users spot inaccurate guidance.

Do not treat sending a chat message "please update docs" as proof documentation was updated. You need observable, verifiable completion matching the team's work-tracking workflow.

## 16. Do Not Let New Doc-Generation Tools Become a New Source of Drift

Tools can help summarize code, generate Javadoc, draft READMEs, or build endpoint tables. Even when auto-generated, descriptions still require inspection:

- **Does it confuse current buggy behavior with intended behavior?**
- **Does it omit preconditions, errors, or side effects?**
- **Did it invent a policy that was never approved?**
- **Do generated examples run and match the right Java/API version?**
- **Does the output expose secrets, personal data, or unpublishable internals?**

The same holds for auto-generated diagrams: call graphs show part of a call chain, yet never explain **design rationale** or security boundaries. Context-aware humans must still review and own accepted content.

## 17. Measure Documentation Quality by Usability, Not Page Count

Some easy-to-count metrics can mislead:

| Metric | What It Shows | What It Fails to Prove |
| --- | --- | --- |
| Number of Markdown files | Volume of stored docs | Docs are accurate, helpful, or non-duplicative. |
| Valid link rate | Links resolve on check | Target content is still accurate. |
| Method Javadoc coverage | Presence of annotations | Annotations accurately state contracts and failure paths. |
| PRs touching docs | Update activity level | Critical changes were documented completely. |
| Reported doc bugs | Feedback signal | Zero reports does not mean zero bugs. |
| Time for newcomers to finish task via guide | Ability to support one real task | Other tasks are also well supported. |

To evaluate substantively, have someone unfamiliar with the module complete a task: **run tests, add a fee rule, call the API, or recover a simulated incident**. Note where they must ask colleagues or spot conflicting docs.

**Quality documentation reduces reliance on knowledge trapped in one person's head**, while letting newcomers self-verify important behaviors.

## 18. Review Process for Changes Affecting Documentation

A short checklist for code reviews:

1. **What behavior changed?** Summarize in one verifiable sentence.
2. **Who owns the content?** Is the owner clear and still appropriate?
3. **Which public contracts are impacted?** Public APIs, Javadoc, schemas, CLI, config, user guides?
4. **Must operators change procedures?** Runbooks, alerts, rollbacks, configuration?
5. **Which doc is the authoritative source?** Are there conflicting copies?
6. **Do examples or tests protect key claims?** Check both boundaries and failures.
7. **Is cross-functional review needed?** Business policy, security, operations, or user experience?
8. **Is version/rollout scope clear?** Do not describe flag-gated changes as universally live.
9. **If docs were not updated, is the reason sound?** E.g. contract-preserving internal refactor.
10. **Who handles post-rollout feedback?** Is there a path to intake and prioritize stale-doc fixes?

Example note in a pull request:

~~~markdown
### Documentation Impact

- Behavior change: added 20,000 VND express delivery surcharge.
- ShippingFeePolicy Javadoc: updated.
- README example: updated for orders >= 500,000 VND.
- Tests: added threshold and express delivery cases.
- Customer support docs: handed over to owner for pre-rollout approval.
- Operational runbook: unchanged, as incident procedures did not change.
~~~

A checklist only adds value when answers **can be checked against diffs, tests, and requirements**, not rubber-stamped.

## 19. Self-Practice Scenarios

### Scenario A — Green CI Yet Wrong README

A pull request updates express shipping policy and adds complete unit tests. The README still says "from 500,000 VND all fees waived". Markdown and link CI checks pass.

**Question:** Why is the process still inadequate? Who should act?

**Hint:** Syntax checks do not understand business policies. The author must assess doc impact; owners/reviewers cross-check against the spec; if user-facing pages sit outside the repo, hand off to the owning team.

### Scenario B — Docs Exist Yet Lack an Owner

A module has four READMEs and two runbooks, yet every incident people ask "who wrote this guide?" and nobody dares edit them.

**Question:** What should be fixed before writing more documentation?

**Hint:** Clarify team/role ownership and review processes. Then identify canonical sources, remove duplicates, and define update triggers.

### Scenario C — Javadoc Generated From Buggy Code

A tool reads the implementation and generates Javadoc describing the new formula. Yet the implementation mistakenly used a 550,000 VND threshold instead of the approved 500,000 VND policy.

**Question:** Does consistency between Javadoc and code prove the system is right?

**Hint:** No. Both can be wrong together. You need an independent business source and tests at the approved threshold.

### Scenario D — One API With Two Live Versions

Main docs describe only v2. Some clients still call v1, where error codes and payload fields differ from v2.

**Question:** What must the documentation add?

**Hint:** Version scope, paths, and compatibility rules; upgrade or deprecation guides; never present v2 behavior as applying to all clients.

### Scenario E — Purely Internal Change

A developer renames local variables and splits a long method into two smaller methods, leaving the public API and observable behavior untouched.

**Question:** Is editing the README mandatory just to create a diff?

**Hint:** No. What matters is confirming **no documentation was affected** and tests protect behavior. Making pointless edits just to satisfy a checklist increases maintenance burden.

---

**Takeaways:** **Placing documentation close to code makes it visible, co-editable, and automatable to check; yet accuracy, freshness, and suitability still require accountable people.** Assign ownership by component, tie doc updates to behavior changes, keep canonical sources clear, and verify via examples, tests, and contextual reviews. The goal is not more documentation, but documentation that helps others **understand accurately, use properly, and change safely**.
