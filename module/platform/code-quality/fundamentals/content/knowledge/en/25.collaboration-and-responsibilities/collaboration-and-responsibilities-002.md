# Agreeing on Completion Criteria for a Change

A developer finishes coding a feature, all unit tests pass, and the pull request is merged. Yet when users try it, they discover the API docs still describe old fields, dashboards lack metrics to spot errors, the migration is incompatible with the running application version, and operations has no idea how to roll back. Every participant may believe their part is finished while the change is still unsafe to use.

This situation rarely stems from a lack of effort. It shows the team lacks a shared understanding of the question: **when is a change truly considered complete?**

A **Definition of Done (DoD)** is a shared agreement describing the minimum quality conditions a change must meet before the team calls it complete. DoD helps authors, reviewers, testers, product owners, and operations evaluate results by the same standard. It turns implicit expectations into observable, verifiable conditions.

In the **Collaboration and Responsibilities** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, aligning on DoD helps keep source code **reliable, understandable, and changeable**. A change is complete only when the outcome meets its goal, is verified proportionally to its risk, is maintainable, and is handed over with the necessary information.

After this lesson, you will be able to:

- Explain DoD and distinguish it from acceptance criteria, Definition of Ready, and finishing an individual task.
- Build shared criteria that are observable, testable, and consistently applied.
- Define responsibilities for authors, reviewers, product, testing, and operations.
- Select testing, review, and quality checks based on change type and risk.
- Include security, documentation, observability, and deployability in criteria when appropriate.
- Handle exceptions under control without turning DoD into a rubber-stamp checklist.
- Apply DoD to bugfixes, refactors, APIs, migrations, and configuration changes.
- Improve the agreement when the team sees evidence of escaped defects, excessive cost, or outdated criteria.

## 1. Definition of Done Is a Shared Quality Agreement

DoD answers the question:

> What must the team see confirmed as true before calling a change complete?

For example, for a typical software change, a team might require:

- Behavior meets the agreed goal and acceptance criteria.
- Code has been reviewed according to the team’s process.
- Appropriate tests have run and passed.
- No severe defects or unresolved quality warnings remain.
- Related contracts, documentation, or configurations have been updated.
- Security and data risks have been examined.
- Deployment, monitoring, and rollback steps are clear if the change will be released.
- No mandatory work remains unfinished without an explicitly approved exception.

This is a starting example, not a rigid list identical for every team. A Java library team, a payments service team, and an internal tooling team may need different criteria.

The core requirement is that DoD must be **understood the same way by everyone accountable for the product and its quality**. If developers treat “coding finished” as done, QA treats “manually tested” as done, and operations treats “rollback ready” as done, the team is operating with conflicting definitions.

### DoD Is Not a Slogan

A statement like “Code must be clean, maintainable, and bug-free” expresses good intent, but it does not help decide whether a specific PR meets the bar.

More verifiable criteria:

- “Relevant unit tests pass in CI.”
- “API changes include contract tests or evidence of compatibility with current consumers.”
- “No blocker/high findings remain from the agreed security checks, or an approved owner exception is recorded.”
- “If a migration is not backward-compatible, the PR states the deployment sequence and rollback steps.”

DoD must translate **quality intent** into **confirmable conditions**.

## 2. Distinguishing DoD, Acceptance Criteria, and Definition of Ready

These concepts are related, yet they answer different questions.

| Concept | Question | Scope |
| --- | --- | --- |
| **Acceptance criteria** | What must this feature or bugfix do to be accepted? | One specific requirement |
| **Definition of Done (DoD)** | What quality standards must every change meet to be considered complete? | Shared team/product agreement |
| **Definition of Ready (DoR)** | Is a work item clear enough to begin? | Pre-execution readiness |
| **Task complete** | Has the assignee finished their individual portion of the work? | One task or individual |
| **Release criteria** | Is this version ready to ship? | One release or rollout |

Example requirement: “Orders from 500,000 VND qualify for free shipping.”

**Acceptance criteria:**

- An order totaling 499,999 VND pays the standard fee.
- An order totaling exactly 500,000 VND receives free shipping.
- VIP customers still receive free shipping below the threshold.
- Calculations reject integer overflow on subtotals.

**Team DoD:**

- New behavior has tests covering boundary cases.
- Code is reviewed and CI passes.
- Pricing policy docs are updated if they serve as the authoritative guide.
- Sensitive data is not leaked in logs.
- The change is deployable under the service’s standard workflow.

**DoR:**

- Currency units and subtotal rules are confirmed.
- VIP rules and thresholds are clarified by the business owner.
- Affected modules and tests can be identified.

Acceptance criteria define **specific business outcomes**. DoD defines **generally applicable quality standards**. DoR prevents starting work while essential information is still missing.

### A Requirement Can Pass Acceptance Criteria Yet Fail DoD

Code might calculate the threshold accurately in unit tests, yet if it breaks an API contract, introduces an unsafe migration, or skips required reviews, the change is still not done under DoD.

Conversely, a PR might pass every generic quality gate yet still fail acceptance criteria because it implements the wrong business rule. Both layers of conditions are necessary.

## 3. Why Should Teams Align Ahead of Time?

When DoD lives only in each person’s head, every review turns into a fresh negotiation:

- Reviewer A demands integration tests; Reviewer B thinks unit tests suffice.
- A developer assumes updating the README is outside the ticket; users rely on that doc.
- Product thinks a feature is shipped; operations has no dashboard or failure guide yet.
- A bugfix is merged without edge-case verification because nobody considered it mandatory.

A shared agreement helps:

1. **Reduce repeated friction:** no arguing from scratch over baseline standards on every PR.
2. **Clarify accountability:** everyone knows who provides evidence, who reviews, and who approves exceptions.
3. **Improve predictability:** plans account for testing, docs, and rollout effort.
4. **Catch gaps early:** authors know requirements before opening a PR.
5. **Protect long-term quality:** standards do not depend on which reviewer picks up the PR.
6. **Learn from incidents:** escaped defects feed concrete improvements into DoD and checks.

DoD does not replace engineering judgment. It sets a **shared baseline**, while reviewers and owners still evaluate specific risks.

## 4. What Makes a Good Definition of Done?

Useful criteria typically share these traits:

### Unambiguous

Authors and reviewers interpret the condition the same way. Avoid words like “good enough,” “optimal,” or “clean” unless backed by concrete standards.

### Verifiable

Confirmed via tests, CI, reviews, docs, configurations, or other evidence. If a criterion requires manual judgment, state who evaluates it and what they look for.

### Risk-Appropriate

Changing a UI display string does not require the same verification process as changing access permissions or payment transactions. DoD can combine baseline criteria with conditional criteria triggered by change type.

### Concise Enough to Use

An overly long checklist invites skimming or mechanical ticking. Keep only high-value conditions; detailed guidance can live in linked process docs.

### Consistently Applied

Criteria must guide real work, not sit ignored inside a template. If the team routinely skips an item, investigate why and fix the practice.

### Evolvable

DoD is not an immutable contract. As technology, architecture, risks, or team maturity evolve, criteria must be revisited too.

## 5. Common Categories of Criteria

A DoD for software changes can be structured around these categories:

| Category | What Must Be Confirmed | Possible Evidence |
| --- | --- | --- |
| **Goal and behavior** | Requirements and acceptance criteria are met | Tests, demos, business checks |
| **Code and design** | Follows conventions with understandable structure | Review, formatter, static analysis |
| **Testing** | Risk-appropriate test levels executed | CI results, test reports |
| **Security and data** | Permissions, inputs, secrets, and data handled properly | Security checks, review, tests |
| **Docs and contracts** | Content relied on by consumers/users is updated | API specs, README, migration notes |
| **Operations** | Adequate observability and error handling exist | Logs, metrics, traces, alerts |
| **Deployment** | Release and rollback paths are clear when needed | Release plan, migration/rollback procedure |
| **Review and ownership** | Required parties reviewed and blockers resolved | Approvals, resolved threads, sign-offs |

Not every change needs every form of evidence. DoD should distinguish criteria that always apply from those triggered by change type or risk.

## 6. Turning Vague Criteria Into Observable Conditions

Consider a few examples:

| Vague Criterion | More Verifiable Criterion |
| --- | --- |
| Code must be clean | Repository formatter and linter pass; new logic has reviewed names and boundaries |
| Must have thorough tests | Tests for acceptance criteria and identified risk branches are added/run |
| Must have no bugs | No known unresolved blocker/high defects remain without an explicit handling decision |
| Documentation must be good | Affected APIs or guides are updated, or no-contract-change is explicitly noted |
| Performance must be stable | Affected paths have benchmarks/metrics compared against agreed thresholds |
| Security must be safe | Security checks matching the change surface are complete and critical findings resolved |
| Ready to deploy | Migrations, config, feature flags, rollout, and rollback are reviewed when relevant |

A criterion does not always need a number. “Reviewer confirms transaction boundaries are unchanged” is qualitative yet still inspectable in code and evidence. What matters is that participants know what to verify.

### Avoid Using Coverage as a Proxy for Quality

“80% coverage” may serve as a project quality gate, but it does not prove tests verify the right behavior. A test can execute lines of code without asserting anything meaningful.

DoD should prioritize **tests that protect requirements and risks**. Coverage is a supplementary signal best read alongside branch coverage, assertion quality, mutation testing, or test review when appropriate.

## 7. Java Example: Applying DoD to a Fee Calculation Change

Requirement: orders of 500,000 VND or more get free shipping; VIP customers get free shipping at any amount. Standard fee is 25,000 VND.

A simple policy:

```java
final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 25_000L;

    long calculate(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        if (vip || subtotalVnd >= FREE_THRESHOLD_VND) {
            return 0L;
        }

        return STANDARD_FEE_VND;
    }
}
```

Tests for behavior and boundaries:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(25_000L, policy.calculate(499_999L, false));
    }

    @Test
    void waivesFeeAtExactThreshold() {
        assertEquals(0L, policy.calculate(500_000L, false));
    }

    @Test
    void waivesFeeAboveThreshold() {
        assertEquals(0L, policy.calculate(500_001L, false));
    }

    @Test
    void vipReceivesFreeShippingBelowThreshold() {
        assertEquals(0L, policy.calculate(100_000L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.calculate(-1L, false));
    }
}
```

This example illustrates a small change, yet DoD still considers the broader context. If the policy is used by multiple consumers, all call sites must be verified. If fees are persisted on invoices, historical record preservation must be checked. If public APIs change, contracts and consumers must be updated.

### Mapping DoD to This Change

| Criterion | How It Is Confirmed |
| --- | --- |
| Acceptance criteria met | Tests below, at, and above threshold plus VIP case |
| Valid input enforcement | Negative-value test |
| Conforms to project standards | Formatter/linter and review |
| Correct integration | Tests in relevant service or consumers |
| Contracts unbroken | API/schema check if affected |
| Operable | Monitor fee-calculation errors if on a critical path |
| Review completed | Reviewer confirms logic and risks |

Not every item requires creating a separate test. A criterion may be satisfied through code review, CI checks, or operational evidence.

## 8. Choosing Test Levels Based on Change Risk

A useful DoD does not demand every PR run every kind of test. It specifies the **minimum verification matching the impact**.

### Unit Tests

Best suited for pure rules, calculations, validation, and state transitions testable in isolation.

Examples: fee policies, limit checks, enum mapping.

### Integration Tests

Needed when changes interact with databases, transaction managers, filesystems, message brokers, or adapters.

Examples: repository persists state correctly, migration creates constraints, outbox writes events in the same transaction.

### Contract Tests

Valuable when changes affect producers/consumers, APIs, or message schemas.

Example: does a new JSON field remain compatible with legacy clients?

### End-to-End Tests

Used for a small number of critical journeys spanning multiple components. E2E suites can be slow and brittle; do not turn every minor business rule into an E2E test.

### Non-Functional Testing

When changes affect performance, security, scalability, or reliability, provide matching evidence such as benchmarks, security tests, load tests, or fault injection.

DoD can state: “Tests proportional to the change’s risk have run; changes at data or external integration boundaries require corresponding integration/contract evidence.” That is far more practical than demanding “every PR must include all four test types.”

## 9. Code Review Is Part of DoD

Review does more than verify syntax or style. Reviewers must check:

- Does the logic satisfy requirements and handle boundaries properly?
- Do names, structure, and abstractions help maintainers understand the code?
- Are side effects, transactions, concurrency, or error handling altered?
- Do tests verify outcomes and risk scenarios?
- Are secrets, personal data, or internal details exposed in logs?
- Are APIs, schemas, configs, and docs consistent?
- Is the PR scope focused enough to evaluate?

DoD should state the team’s review rules—such as requiring at least one approval from an authorized reviewer, or specialist sign-off when touching sensitive areas. Avoid inventing arbitrary universal approval counts; rules should match repository policy and risk.

### Approval Does Not Replace Author Responsibility

Reviewers can miss things. The author remains responsible for inspecting their own diff, running tests, providing context, and addressing comments. Quality is a team responsibility; never treat an approval checkmark as sole proof that all risks are handled.

## 10. Security and Privacy in Completion Criteria

Changes touching authentication, authorization, inputs, personal data, secrets, or external communication must be examined by risk surface.

Key questions:

- Do new endpoints enforce authorization server-side?
- Is user input validated at trust boundaries?
- Do logs record tokens, passwords, payment details, or personal data?
- Are secrets stored in source code or committed config files?
- Are dependencies updated or introduced with critical security advisories?
- Do errors leak stack traces or internal details to clients?
- Is data stored and deleted under current policies?

DoD should not simply say “secure” and check a box. Instead, specify: “Changes affecting authentication, authorization, sensitive data, or external input must pass appropriate security reviews/checks with no unresolved critical findings lacking approved exceptions.”

A minor CSS tweak does not require the same security review as an access-control change. Activation triggers must be clear so the team applies them properly.

## 11. Documentation and Contracts Are Part of the Deliverable

Documentation must be updated whenever a change alters how others must understand a contract or workflow.

Examples:

- An API changes fields, status codes, or semantics.
- A message schema adds a required property.
- A new configuration requires default values and deployment instructions.
- Changed business rules need explanation for users.
- Operational or recovery procedures gain new steps.
- A public method or library behavior changes.

Not every internal refactor requires editing the README. DoD can use the criterion: **“Affected documentation, API specs, and operational guides are updated; if unaffected, no doc changes are required.”**

Outdated documentation is its own form of risk: integrators may wire systems wrong, operators may take the wrong recovery steps, or new developers may rely on obsolete contracts.

## 12. Observability and Operability

A change may pass all tests yet remain hard to diagnose when it fails in production. On critical paths, DoD should consider:

- Do logs contain enough context for investigation without sensitive data?
- Can metrics detect errors, timeouts, retries, or stuck states?
- Can traces correlate steps across services where needed?
- Do alerts have clear owners and actionable thresholds?
- Do existing dashboards need updates?
- Are troubleshooting steps or runbooks needed if operational behavior changes?

For example, adding retries to payments requires visibility into retry counts, final outcomes, transactions awaiting reconciliation, and duplicate detection. Adding a retry loop without metrics can actually make incidents harder to spot.

For fixing a typo in a notification string, adding a new dashboard makes no sense. Observability criteria should trigger based on impact.

## 13. Migrations, Compatibility, and Rollout

When schemas or contracts change, “code merged” is rarely enough to call the whole effort complete.

Clarify:

- Does the migration run cleanly against existing data?
- Does it introduce locks or significant downtime?
- Can old and new application versions coexist during rollout?
- Are any external consumers not yet updated?
- Is rollback safe once data is written under the new schema?
- Is data backfill or reconciliation required?
- Is there a feature flag or canary phase?

Many changes follow an expand–migrate–contract strategy:

```text
Expand:
  Add new structures while preserving backward compatibility.

Migrate:
  Sync or transform data and verify results.

Switch:
  Move applications/consumers to the new path and monitor.

Contract:
  Remove legacy structures after confirming no consumers remain.
```

DoD for a given stage might require “compatibility for this phase is verified and the rollout plan is documented.” You do not need to delete legacy structures in the same PR if they must remain until all consumers migrate.

### Distinguishing Code Complete from Rollout Complete

A PR may satisfy DoD for merging without meaning the feature is live for all users. Teams should distinguish:

- **Code complete:** built, tested, and reviewed under DoD.
- **Ready to release:** satisfies release criteria.
- **Released:** deployed according to plan.
- **Enabled/available:** turned on and usable.
- **Verified in production:** post-deployment behavior observed against defined criteria.

Exact status names vary across organizations, but avoid using the single word “done” for all of them.

## 14. Responsibilities by Role

DoD is a team agreement, yet each role contributes different evidence.

| Role | Typical Responsibilities |
| --- | --- |
| **Author/developer** | Understand requirements, implement, self-review diff, add tests, update docs, provide check results |
| **Reviewer** | Evaluate logic, design, risks, tests, and adherence to conventions |
| **Product owner/business owner** | Clarify acceptance criteria, confirm business outcomes when needed |
| **QA/test engineer** | Support test strategy, test data, and risk scenarios |
| **Security specialist** | Evaluate changes with significant security surface |
| **Operations/SRE** | Review deployability, monitoring, recovery, and runbooks |
| **Whole team** | Maintain DoD, handle exceptions, and improve based on incidents |

Not every PR requires direct participation from every role. DoD should state **when specialist involvement is required**—for instance, authorization changes requiring security review under team policy.

### Quality Responsibility Should Not Be Pushed Onto QA

Developers must verify their code and tests before handoff. QA helps uncover risks and validate behavior, but QA is not a “final gate” solely responsible for quality. Likewise, reviewers cannot substitute for automated tests or business validation.

Quality emerges from how the team works together, not from a final inspection stage at the end.

## 15. Integrating DoD Into CI and Tooling Without Bureaucracy

Criteria that can be automated should execute close to where changes are created:

- Compile/build.
- Appropriate unit and integration tests.
- Formatters/linters.
- Static analysis.
- Dependency/security scans.
- Schema/API compatibility checks where tooling exists.
- Coverage or mutation thresholds if the team has defined how they are used.
- Migration or generated-file checks.

A generalized pipeline:

```text
Developer creates change
        |
        v
Self-check and open PR
        |
        v
CI: build + tests + static checks
        |
        v
Review and verify manual criteria
        |
        v
Merge once blockers are resolved
        |
        v
Release/rollout under separate criteria
        |
        v
Observe production outcomes as needed
```

CI should report specific failures and point to remediation. A gate that only says “pipeline failed” without naming the failing test or rule turns DoD into a frustrating obstacle.

### Do Not Automate Every Criterion

Some things require human judgment:

- Do names and models express business semantics accurately?
- Are abstractions justified?
- Do tests assert what truly matters?
- Is rollback genuinely safe for newly written data?
- Does the operational guide actually help an on-call responder handle an incident?

Use automation for repeatable checks; preserve expert review for context-dependent decisions.

## 16. Exceptions: When Are They Acceptable and What Must Be Recorded?

Sometimes a criterion cannot be satisfied immediately: an integration environment is down, a legacy test is unstable, a dependency scan flags a vulnerability that cannot yet be upgraded, or a migration must wait for a maintenance window.

An exception should never be a box marked “N/A” without explanation. A controlled exception must state:

1. **Which criterion is unmet?**
2. **Why can it not be met now?**
3. **What is the actual risk?**
4. **What temporary mitigation is in place?**
5. **Who has authority to approve it?**
6. **When and under what condition will it be resolved?**

Example:

```text
Exception:
  Integration tests against the payment sandbox could not run.

Reason:
  The sandbox environment is experiencing an outage outside the team's control.

Compensating evidence:
  Policy unit tests, contract tests with verified fixtures,
  and adapter tests simulating timeouts.

Residual risk:
  Live interaction with the sandbox on the current API version is unverified.

Approver:
  Service owner under team policy.

Next action:
  Run integration tests once sandbox recovers prior to full rollout.
```

This example does not automatically authorize release. If the change affects live payments, the authorized decision-maker must decide whether the risk is acceptable or whether rollout must be blocked.

**Exceptions must never be used to legitimize skipping a critical safety requirement without proper authorization and controls.** If the risk is unacceptable, the change does not meet completion criteria.

## 17. DoD Varies by Change Type

A shared criteria set should include rules that apply to every change and rules triggered by work type.

| Change Type | Additional Criteria Typically Needed |
| --- | --- |
| **Bugfix** | Regression test reproducing the bug, expected behavior verified, related regressions checked |
| **Refactor** | Evidence behavior is preserved, existing tests run, no unrelated functional changes mixed in |
| **API/contract** | Consumer compatibility, spec docs, versioning/deprecation if needed |
| **Database migration** | Migration test, legacy data handling, transaction/lock behavior, rollout and rollback |
| **Security change** | Threat/risk review, authorization/input tests, scans, sensitive-data checks |
| **Performance change** | Baseline and post-change measurements under an appropriate workload |
| **Dependency update** | Compatibility, security/license review as needed, call-path tests |
| **Configuration/feature flag** | Defaults, validation, change permissions, behavior when missing or invalid |
| **Generated code** | Generator source, generator version, and reproducibility |
| **Documentation-only** | Content accuracy, links, and examples verified within scope |

A minor bugfix should not require running a full-system load test if performance is unaffected. Yet if a bugfix alters the primary query of a high-traffic service, benchmarks or query-plan inspection may be completely reasonable.

## 18. Building DoD Together as a Team

A DoD only works when the people using it understand and accept it. A short alignment session can follow these steps:

### Step 1 — Gather Past Pain Points

Ask the team about escaped production bugs, bounced PRs, incident-causing migrations, stale docs, or reworked tasks. Focus on real team examples rather than copying a generic checklist from the internet.

### Step 2 — Define Minimum Baseline Quality

Select conditions needed for most changes: build/tests, review, resolving critical findings, and updating affected contracts.

### Step 3 — Define Risk-Based Triggers

Add specific requirements for security, data, performance, migrations, APIs, or rollouts. Clearly state which triggers activate each criterion.

### Step 4 — Choose Evidence and Verifiers

For each criterion, specify the tool, test, document, or role that checks it. Avoid criteria nobody knows how to verify.

### Step 5 — Dry-Run Against Recent Changes

Pick a bugfix, a refactor, a migration, and an API change. Apply the draft DoD to see what feels vague, redundant, or missing.

### Step 6 — Publish and Use in Daily Work

Place DoD where the team looks when opening PRs or finishing tickets. Document how exceptions work and who can approve them.

### Step 7 — Review Periodically

Refine using CI data, escaped defects, review cycle times, rollout incidents, and team feedback. Avoid constantly changing criteria based on individual opinions without evidence.

## 19. Adaptable Definition of Done Template

The template below is a starting point. Teams should tailor it to their repository, risk profile, and release workflow.

```markdown
# Definition of Done — Software Change

## Goal and Behavior
- [ ] Acceptance criteria are met.
- [ ] Boundary behavior and key failure cases have been considered.
- [ ] Out-of-scope changes have been removed or explained.

## Code and Design
- [ ] Code conforms to repository formatters/linters and conventions.
- [ ] Naming, structure, and abstractions are clear enough to maintain.
- [ ] No unintended debug code, secrets, or sensitive data remain.

## Testing
- [ ] Appropriate unit tests are added/updated and passing.
- [ ] Integration/contract/E2E tests are added when required by risk.
- [ ] CI and required quality gates pass.
- [ ] Failing or flaky tests are investigated, not hidden.

## Review
- [ ] PR diff and description are clear enough to evaluate.
- [ ] Required reviews are completed.
- [ ] Blockers are resolved or covered by a valid exception decision.

## Security and Data
- [ ] Permissions, inputs, secrets, and sensitive data are reviewed.
- [ ] Migration/schema/API compatibility is verified where relevant.

## Documentation and Operations
- [ ] Affected API specs, READMEs, or guides are updated.
- [ ] Logs/metrics/traces/alerts are reviewed when changing critical paths.
- [ ] Rollout, feature flags, and rollback are prepared as needed.

## Exceptions
- [ ] Any unmet criterion includes reason, risk, approver, and next action.
```

You do not need to force every item into a checkbox on every PR. You can group them into:
- **Always applies:** build, appropriate tests, review, clear diff.
- **Triggered by change:** migration, security, API, performance, observability, rollout.
- **Controlled exceptions:** unmet criteria backed by a documented decision.

Keep templates short enough for authors and reviewers to use daily.

## 20. Evaluating Whether DoD Is Actually Helping

A good DoD is not judged by its checkbox count. Observe real outcomes:

- Are defects from missing tests or missed reviews decreasing?
- Do PRs bounce back less often over omitted basics?
- Are migrations and rollouts producing fewer surprises?
- Are docs and API contracts updated more reliably?
- Do exceptions have clear owners and get resolved later?
- Does CI catch problems early enough with actionable messages?
- Is the team ticking boxes mechanically without checking evidence?

Never make “100% checkboxes ticked” an individual KPI—that encourages rubber-stamping. DoD quality shows in **fewer defects, clearer accountability, and safer handoffs**.

### When DoD Is Too Heavy

If fixing a typo has to wait for security review, load testing, and operations sign-off despite touching none of those areas, DoD is probably too broad. Separate criteria by risk triggers.

### When DoD Is Too Light

If changes repeatedly merge without tests, docs, or safe migrations, DoD may fail to reflect real operational costs. Review incidents and add verifiable conditions.

### When a Criterion Cannot Be Measured Directly

Items like “understandable design” require qualitative review. Support them with concrete prompts: are responsibilities clear, who owns which data, where do side effects live, can tests isolate behavior? Do not force every quality attribute into a false numeric metric.

## 21. Common Mistakes

**“Done means coding is finished.”** Code is only part of the deliverable. Tests, reviews, documentation, and operability may still be missing.

**“Acceptance criteria are the DoD.”** Acceptance criteria belong to one requirement; DoD is a shared quality standard applied across changes.

**“Every PR needs the exact same test suite.”** Verification depth must match change type and risk.

**“An approval means quality is guaranteed.”** Reviews can miss defects; appropriate tests and quality gates are still needed.

**“Passing the coverage threshold is enough.”** Coverage does not prove assertions are meaningful or that critical behavior is verified.

**“No known bugs means no risk.”** Unverified assumptions, dependencies, or blind spots may remain; state limitations clearly.

**“Exceptions only need ‘N/A’.”** Exceptions must record reason, risk, approver, and follow-up action.

**“Longer DoDs are always better.”** Long lists get ignored; keep high-value conditions and clear evidence.

**“DoD is QA’s job.”** Quality is a shared team responsibility; authors, reviewers, product, and operations all contribute.

**“Merged means released.”** Merged, ready to release, rolled out, and verified in production are distinct states.

**“Agreeing once is enough forever.”** Technology, risks, and products evolve; DoD must be reviewed against evidence.

**“Passing the checklist means no judgment is needed.”** Checklists support decisions; unusual risks still require expert evaluation.

## 22. Scenario Exercises

### Scenario A — Bugfix Passed Unit Tests

A bugfix updates a refund condition. New unit tests pass, yet there is no integration test with the repository; the team discovers refund status and audit records occasionally diverge.

Identify which acceptance criteria and DoD conditions should be added. Which integration tests verify consistency? Which role should confirm transaction boundaries?

### Scenario B — Behavior-Preserving Refactor

A PR extracts `OrderPricingPolicy` from `CheckoutService`. The author says “just a refactor,” so no tests need updating.

Define the minimum evidence showing behavior is preserved. Should DoD require new tests for every refactor? If existing tests fail to protect an important rule, what should the team do?

### Scenario C — API Changed Without Updating Docs

An endpoint changes the HTTP status code returned for invalid input. CI and unit tests pass, yet the API spec still lists the old status code.

Explain why the change is incomplete under DoD. Who needs to update or confirm the contract? Are contract tests needed?

### Scenario D — Non-Rollbackable Migration

A migration adds a new column and migrates data. New code runs fine, yet rolling back the application version leaves it unable to read post-migration data.

Identify the rollout, backward-compatibility, and rollback criteria needed in DoD. When should a change be split into expand–migrate–contract phases?

### Scenario E — Security Scan Reports a Finding

A PR adds an admin endpoint. CI flags a high-severity vulnerability in a dependency, though it is not yet clear whether the dependency lies on an execution path.

Propose how to triage the finding, what evidence to inspect, who holds authority to accept risk, and conditions for merging or blocking rollout.

### Scenario F — DoD Has Too Many Checkboxes

A team requires unit, integration, E2E, load tests, security sign-off, documentation, and a runbook for every change. A typo-fix PR waits for days.

Separate always-applied criteria from risk-triggered criteria. Propose how to streamline without sacrificing necessary quality.

### Scenario G — Everyone Checks Boxes Yet Incidents Continue

A dashboard shows 100% of PRs have all checkboxes ticked. Still, outages from timeouts, duplicate retries, and missing alerts keep happening.

Analyze why tick rates fail to reflect quality. Propose evidence, metrics, or review questions to add and how to update DoD post-incident.

### Scenario H — Who Decides Exceptions?

An integration test cannot run due to an external environment outage. The developer wants to merge; the reviewer wants to wait; the product owner needs an early release.

Identify required information, residual risk, compensating evidence, who holds decision authority, and mandatory post-merge actions. Distinguish the decision to merge from the decision to enable the feature for users.

For each scenario, trace: **requirement → acceptance criteria → relevant DoD criteria → evidence → verifier → exception/risk → completion state**.

## 23. Key Takeaways

**Agreeing on completion criteria for a change** helps the team know precisely what must be true before calling work done.

- Acceptance criteria describe the outcome of one requirement; DoD describes shared quality standards.
- DoD must be unambiguous, verifiable, risk-appropriate, concise, and consistently used.
- Address behavior, code, tests, review, security, data, docs, operations, and deployment within appropriate scope.
- Authors are accountable for providing evidence; reviewers and specialists verify necessary areas; quality is a shared responsibility.
- Automate repeatable checks and preserve expert judgment for context-sensitive decisions.
- Exceptions must state reason, risk, approver, and next action.
- Distinguish code complete, ready to release, released, and verified in production.
- Review DoD using incident data, escaped bugs, review cycle times, and team feedback; never treat checkboxes as performance metrics.

A change is truly complete when **the outcome satisfies requirements, quality is verified proportionally to risk, and whoever receives it has enough information to maintain or operate it**. DoD helps the entire team stay jointly accountable for that outcome.
