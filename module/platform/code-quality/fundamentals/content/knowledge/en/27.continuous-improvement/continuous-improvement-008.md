# Keeping, Adjusting, or Retiring Rules Based on Evidence

## 1. Lesson Objectives

In the **Continuous Improvement** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to manage software quality rules across their lifecycle: **proposing, piloting, enforcing, re-evaluating, adjusting, or retiring**. A rule that helps at one point can become too strict, too loose, or mismatched as architecture, tooling, and workflows evolve.

The module aims to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. Coding conventions, static analysis, architecture tests, and quality gates all exist to reduce risk. Yet if a team only adds rules without measuring effectiveness, the system accumulates false warnings, permanent exceptions, and painful bureaucracy. Conversely, deleting rules solely because they feel annoying can let previously prevented defects return.

After this lesson, you can:

- Define the goal, scope, and risk a quality rule is meant to control.
- Collect evidence on effectiveness, compliance cost, false positives, and workflow impact.
- Decide to **keep, adjust, or retire** rules based on data and context.
- Design time-boxed trials before broad enforcement.
- Manage exceptions with owners, rationales, and review dates.
- Use a Java 17 exception-handling example to illustrate narrowing an overly broad rule.
- Document decisions and monitor post-change outcomes so rules do not turn into obscure legacy artifacts.

## 2. Why Do Quality Rules Need Re-evaluation?

A rule typically enters a team's workflow to prevent a specific risk:

- Never swallow exceptions because errors can be hidden.
- Prevent application code from depending directly on infrastructure adapters.
- Block new high-severity security issues.
- Protect coverage thresholds on newly written code.
- Prevent dependency cycles between modules.
- Enforce consistent formatting so diffs stay readable.

These goals carry real value, yet **a rule's phrasing or enforcement mechanism can be flawed**.

For example, a team introduces the rule "Never catch `Exception`." Over time, code reviews reveal:

- Some code catches broad exceptions and ignores truly dangerous errors.
- Some boundary handlers must catch broad exceptions to log them, translate them into controlled responses, and close requests per contract.
- Some legacy libraries throw only generic exceptions.
- Static analyzers flag cases that already preserve causes without hiding failures.

Keeping the rule unchanged forces constant suppressions. Deleting it outright risks bringing back swallowed errors. Revisit the **original goal** and evidence to narrow the rule toward what actually needs protection.

### Rules Are Means to Protect Quality

A rule should help the team:

1. Prevent a clearly describable defect or risk category.
2. Preserve agreed contracts, architectural boundaries, or code properties.
3. Catch problems early enough for low-cost fixes.
4. Provide consistent, actionable feedback.
5. Avoid creating costs exceeding the benefits delivered.

When context changes, re-verify **whether the rule still protects the right goal**, **whether tools measure the right thing**, and **whether a better enforcement mechanism exists**.

## 3. Lifecycle of a Quality Rule

Not every proposal should become mandatory enforcement immediately. A controlled lifecycle can include:

```mermaid
flowchart TD
    A["Propose rule and risk to prevent"] --> B["Define scope, owner, and measurement"]
    B --> C["Pilot / report-only"]
    C --> D{"Evidence good enough?"}
    D -->|Not yet| E["Adjust rule or data"]
    E --> C
    D -->|Yes| F["Enforce within approved scope"]
    F --> G["Monitor effectiveness and cost"]
    G --> H{"Still suitable?"}
    H -->|Yes| I["Keep and review periodically"]
    H -->|Needs tuning| J["Adjust scope/threshold/reporting"]
    H -->|No| K["Retire systematically"]
    J --> C
    K --> L["Update docs and configuration"]
```

### States Worth Distinguishing

| State | Meaning | Transition condition |
| --- | --- | --- |
| **Proposed** | Suggested, not yet active | Has goal, owner, and benefit hypothesis |
| **Pilot** | Trialing, typically report-only or narrow scope | Has trial results and practitioner feedback |
| **Enforced** | Mandatory gate within defined scope | Has sufficient evidence and clear remediation guidance |
| **Adjusted** | Scope, threshold, or detection changed | Has fresh decision, updated config, and updated docs |
| **Exception** | Specific case exempted under control | Has reason, owner, scope, and review date |
| **Retired** | Rule no longer applied | Has retirement rationale and updated dependents |

These states are a suggested governance model, not mandatory status names in any specific tool. Teams may use different labels as long as everyone knows **where a rule stands and what is permitted**.

## 4. Start from the Goal, Not Rule Syntax

Before keeping or changing a rule, describe:

- **Risk:** what can happen without the rule?
- **Impact:** how are users, data, security, operations, or maintenance affected?
- **Scope:** does it cover production code, tests, generated code, adapters, or the whole repo?
- **Behavior to prevent:** can it be stated as a verifiable condition?
- **Valid exceptions:** which cases are permitted and why?
- **Evidence:** what data shows the rule catches real problems?

For example, "code must be clean" is too vague to enforce as a rule. A concrete goal is:

> "In application services, never catch an exception and return a success result or default value when the operation failed; when translating error types, preserve the root cause so callers and observability can diagnose failures."

This goal describes **dangerous behavior** and maps cleanly to tests or static analysis rules. It also leaves room for boundary handlers to catch broad exceptions intentionally without hiding failures.

## 5. What Evidence Guides Decisions?

Never keep or delete a rule just because a few people like or dislike it. Examine multiple forms of evidence:

| Evidence category | Question to answer | Example data |
| --- | --- | --- |
| **Detection effectiveness** | Which real issues did the rule catch? | Confirmed bugs, incidents, security findings, architecture violations |
| **Precision** | How many alerts proved valid? | Reviewed findings, false positives, later-discovered false negatives |
| **Handling cost** | How much team time does the rule cost? | Triage, fixing, explaining, and managing suppressions |
| **Compliance friction** | Can the team understand and follow it? | Recurring violations, frequent questions, bypasses |
| **Workflow impact** | Does it slow CI or block valid work? | Pipeline time, rerun counts, wrongly blocked PRs |
| **Architectural fit** | Does it fit current code structure? | Dependency graphs, new modules, generated code, new frameworks |
| **Long-term outcomes** | Did risk fall after enforcement? | Recurring bugs, escaped defects, issue trends, fix times |

### Define Certain Rates Carefully

If measuring alert precision, define the denominator:

- **False-positive rate among reviewed findings** = confirmed false positives / total triaged findings.
- **Confirmed finding rate** = findings confirmed as real issues / total triaged findings.

Both ratios describe only the **reviewed sample**, not all warnings or the entire codebase. If the team reviews only critical alerts, the sample is skewed. Tool blind spots (false negatives) must also be caught via bugs, incidents, reviews, or other tests.

Hypothetical example: a team reviews 40 findings from a rule, confirming 30 real issues and 10 false positives. False-positive rate in the reviewed sample is 25%. That warrants investigation, not automatic deletion—weigh **the severity of the 30 real issues**, handling cost, and ways to narrow scope.

## 6. Three Decisions: Keep, Adjust, or Retire

### 6.1. Keep When the Rule Still Delivers Value

Keep when:

- The rule catches risks with significant impact.
- Alerts are reasonably accurate within the defined scope.
- Compliance cost is reasonable compared to consequences of omission.
- The team understands how to fix violations consistently.
- Context changes have not invalidated the rule's goal.

Example: a rule banning hardcoded secrets still catches real credentials in production source PRs; findings are accurate, and secret-manager docs are clear. Keep enforcing and monitoring it.

**Keeping does not mean never revisiting.** Record review dates, evidence, and owners so decisions can be reassessed as context evolves.

### 6.2. Adjust When the Goal Holds Yet Execution Misses the Mark

Adjust when:

- The rule is too broad and flags valid cases.
- Thresholds clash with module type or risk level.
- Syntax-based detection misses equivalent variants.
- Newer tooling enables more accurate checks.
- Developer friction outweighs gains in a specific scope.

Adjustment options:

- Narrow or split scope.
- Change severity or enforcement conditions by risk tier.
- Add structured, time-bounded exceptions.
- Shift from syntax rules to architectural/contract checks.
- Run report-only in new scopes before blocking.
- Tune thresholds using data rather than reacting to one blocked PR.

Example: instead of banning every `catch (Exception)`, focus on **swallowed exceptions**, returning success on failure, or dropping causes during translation. Allow boundary handlers to catch broadly if they log properly, emit controlled errors, and preserve failure state.

### 6.3. Retire When the Goal Is Obsolete or Costs Outweigh Gains

Retire when:

- The rule measures a property irrelevant to current architecture or language.
- Another check protects the same goal better, avoiding redundant gates.
- Tools cannot detect reliably with no reasonable path to improve.
- The rule imposes heavy cost with no evidence of meaningful risk reduction.
- Assumptions behind the rule were replaced by a new contract or mechanism.

Before retiring, ask:

- Does the original risk still exist?
- Does a replacement mechanism protect that risk?
- Do existing findings or exceptions depend on this rule?
- Which docs, pipelines, dashboards, or guides need updating?
- Is a transition window needed for the team to adapt?

**Retiring a rule does not mean abandoning the quality goal it protected.** If the risk persists, define the replacement protection or explicitly document risk acceptance.

## 7. Java 17 Example: Adjusting an Exception-Catching Rule

Suppose a team starts with the rule:

> "Never use `catch (Exception)` in Java code."

The original goal was preventing hidden errors. After enforcement, reviews reveal:

1. One service catches broad exceptions, logs, and returns `true` as if it succeeded.
2. An HTTP boundary handler catches errors to map them into standard responses, logs with a request ID, and ends the request per contract.

The current rule flags both identically. An absolute ban fails to distinguish dangerous error-hiding from intentional boundary handling.

### 7.1. The Case That Truly Must Be Prevented

```java
// OrderSubmissionServiceBefore.java — swallows failure and reports success.
public final class OrderSubmissionServiceBefore {
    private final OrderGateway gateway;

    public OrderSubmissionServiceBefore(OrderGateway gateway) {
        this.gateway = gateway;
    }

    public boolean submit(Order order) {
        try {
            gateway.submit(order);
            return true;
        } catch (Exception exception) {
            // Failure is hidden; caller thinks submission succeeded.
            return true;
        }
    }
}
```

The problem is not merely catching broad `Exception`. The service **turns failure into success**, letting callers record an order as submitted even though the gateway failed. The rule should target this behavior.

### 7.2. The Intentional Boundary Case

An HTTP boundary may need to convert various failures into a unified error response. Condensed example:

```java
// RequestBoundaryHandler.java — illustrates handling at a boundary.
public final class RequestBoundaryHandler {
    public ApiResponse handle(Request request) {
        try {
            return dispatch(request);
        } catch (Exception exception) {
            logFailure(request.requestId(), exception);
            return ApiResponse.internalError(request.requestId());
        }
    }

    private ApiResponse dispatch(Request request) {
        // Dispatch request per application contract.
        throw new UnsupportedOperationException("example");
    }

    private void logFailure(String requestId, Exception exception) {
        // Log with context without leaking secrets.
    }
}
```

This illustrates a boundary handler, not a complete logging framework. Broad catching makes sense only when:

- It sits at the boundary responsible for mapping errors to responses.
- Failure state remains accurately represented without returning success.
- Failures are logged with context without exposing sensitive data.
- Errors needing retries, rollbacks, or propagation are not mishandled.
- Critical runtime errors are not suppressed if the platform requires them to propagate.

### 7.3. The Adjusted Rule

A clearer target version:

> "Never swallow exceptions or turn failures into success results. When translating an expected exception to another error type, preserve the cause. Broad exception catching is permitted only at designated boundaries responsible for final error mapping, with appropriate logging/responses and without masking failure state."

The new rule protects **error-handling semantics** while permitting controlled valid cases. It also improves reviews because reviewers check behavior rather than scanning keywords.

### 7.4. Implementation Preserving Error Cause

```java
import java.io.IOException;

interface OrderGateway {
    void submit(Order order) throws IOException;
}

record Order(String id) {}

final class OrderSubmissionException extends RuntimeException {
    OrderSubmissionException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class OrderSubmissionService {
    private final OrderGateway gateway;

    public OrderSubmissionService(OrderGateway gateway) {
        this.gateway = gateway;
    }

    public void submit(Order order) {
        try {
            gateway.submit(order);
        } catch (IOException exception) {
            throw new OrderSubmissionException(
                    "Unable to submit order " + order.id(), exception);
        }
    }
}
```

Here the service catches the checked failure declared by the gateway contract, translates it into a use-case exception, and preserves the cause. If callers need retryability or finer error categories, enrich the contract rather than flattening every error into one type.

### 7.5. JUnit 5 Tests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class OrderSubmissionServiceTest {
    @Test
    void translatesExpectedFailureAndPreservesCause() {
        IOException original = new IOException("connection reset");
        OrderGateway failingGateway = order -> {
            throw original;
        };
        var service = new OrderSubmissionService(failingGateway);

        OrderSubmissionException result = assertThrows(
                OrderSubmissionException.class,
                () -> service.submit(new Order("ORD-17")));

        assertEquals("Unable to submit order ORD-17", result.getMessage());
        assertSame(original, result.getCause());
    }

    @Test
    void completesWhenGatewaySucceeds() {
        OrderGateway successfulGateway = order -> {};
        var service = new OrderSubmissionService(successfulGateway);

        service.submit(new Order("ORD-18"));
    }
}
```

Tests verify the service does not convert failures into success and preserves the cause for diagnosis. Real projects also test boundary handlers to verify error responses, logs/traces, and transaction behavior against system contracts.

## 8. Measuring Rule Effectiveness After Adoption

After adjusting a rule, do not merely verify whether pipelines stay green. Track:

| Metric / observation | Interpretation |
| --- | --- |
| **Confirmed findings** | Does the rule continue catching target behaviors? |
| **False positives in reviewed sample** | How many alerts are non-issues within checked scope? |
| **New findings blocked pre-merge** | How early does the rule catch problems? |
| **Escaped production errors of same class** | Are rules or other checks missing key cases? |
| **Finding resolution time** | Do developers understand and fix alerts? |
| **Suppressions / exceptions** | Is the rule too broad, hard to satisfy, or missing valid exemptions? |
| **Bypass rate** | Do teams frequently override gates—for emergencies or rule mismatch? |
| **CI cost** | Does the rule add noticeable runtime or resource cost? |

### Question Causality

If incidents drop after enabling a rule, you cannot conclude the rule alone caused it. The team may also have added tests, changed APIs, or tightened reviews simultaneously. Credit **likely contribution**, not sole causation, without stronger measurement design.

Similarly, if false positives jump after upgrading an analyzer, possible reasons include:

- Newer detection algorithms changed behavior.
- Rule profiles expanded.
- Scanned code scope grew.
- New code uses patterns the rule handles poorly.

Check configurations and sample issues before declaring the rule ineffective.

## 9. Piloting a Rule Before Broad Enforcement

A low-risk way to roll out is a **pilot**:

1. Pick one or a few representative modules.
2. Run the rule in report-only mode for a preset timeframe or PR count.
3. Triage findings: valid, false positive, needs clarification, or out of scope.
4. Measure handling time, recurrence, and CI cost.
5. Gather feedback from authors, reviewers, and architecture owners.
6. Tune rule, documentation, and remediation examples.
7. Decide to enforce, extend a targeted pilot, or stop.

### Promotion Criteria from Pilot to Enforcement

Before starting a pilot, define exit criteria, such as:

- In-scope findings are triaged.
- No critical unresolved false positives remain.
- Fix guidance and valid exceptions are documented.
- CI runs stably on target modules.
- Owners and failure-handling workflows are clear.

Never leave report-only running indefinitely. Warnings nobody reviews or acts on create **alert fatigue** and erode trust in quality tooling.

## 10. Managing Exceptions Responsibly

Not every flagged case can be fixed immediately. Exceptions may be warranted when:

- Frameworks or generated code produce patterns the rule misreads.
- A legacy API must remain during a migration window.
- Boundary handlers have sound technical reasons for broad error handling.
- An external dependency cannot be changed in the current cycle.

Exceptions should record:

- Specific rule and issue.
- Exact file, symbol, or scope.
- Technical rationale and evidence.
- Accountable owner.
- Tracking ticket or compensating mitigation.
- Expiration / next review date.

Illustrative metadata example:

```yaml
exception:
  ruleId: ERR-004
  scope: "RequestBoundaryHandler.handle"
  reason: "Boundary maps errors to standard responses; never returns success on failure"
  owner: "team-api"
  trackingTicket: "QUALITY-218"
  reviewBy: "2027-02-01"
```

This illustrates information to govern, not a specific tool's schema. Broader exceptions are harder to verify; prefer **one specific issue or symbol** over suppressing an entire package.

### Exceptions Are Not Permanent States

By the review date, the owner must confirm:

- Does the valid justification still hold?
- Has the updated rule eliminated the need for suppression?
- Can the behavior be refactored cleanly to the right boundary?
- Is the debt ticket resolved?
- Does renewal have fresh justification and approval?

When an exception is no longer needed, remove the suppression and confirm the rule activates again. Never leave `TODO remove later` comments without an owner or timeline.

## 11. When to Adjust Thresholds, Scope, or Detection Method?

### Thresholds

Consider a rule capping method complexity at 10. If many valid methods cross the cap due to unavoidable business branching, examine:

- How does the tool compute complexity?
- Are those methods genuinely hard to understand or test?
- Can responsibilities split without fragmenting logic?
- Does a different threshold fit that module type?

Never raise thresholds to 20 just to turn pipelines green, nor drop to 5 just to make dashboards look strict. Base thresholds on **code samples, risk, and realistic maintainability**.

### Scope

A rule suited to production code may clash with generated code or test fixtures. Adjusting scope requires:

- Naming exact paths/source sets added or excluded.
- Confirming production code stays covered.
- Recording rationale and approver.
- Checking impact on baselines and trend charts.

Never exclude a whole broad directory just because a few files inside are generated.

### Detection Method

A syntactic rule may flag all `catch (Exception)` blocks when the real goal is stopping swallowed errors. Replace it with:

- Rules flagging ignored or un-rethrown exceptions.
- Rules detecting success returns inside catch blocks.
- Rules verifying cause preservation when wrapping exceptions.
- Reviews or architecture tests at designated error-handling boundaries.

Static analysis cannot enforce every goal completely. When tooling catches only part of a risk, note what still relies on reviews or tests.

## 12. Example Decisions: Keep, Adjust, or Retire

Suppose a team reviews three rules after one quarter:

| Rule | Hypothetical evidence | Sensible decision to discuss |
| --- | --- | --- |
| **SEC-001: No hardcoded secrets** | Caught a real credential in a past PR; alerts are accurate with clear remediation docs | **Keep** enforcing; consider history scanning if needed |
| **ERR-004: Ban all `catch (Exception)`** | Many false positives in boundary handlers; real goal is preventing swallowed errors; tests verify boundary behavior | **Adjust** into rules on swallowing errors, preserving causes, and scoped boundary handlers |
| **STYLE-009: Mandatory comment format on all private methods** | No clear benefit; comments repeat method names and go stale; IDE and naming already convey intent | Consider **retiring** or turning into guidance to comment only for non-obvious context |

These are illustrative scenarios. Real decisions depend on repository structure, language, tooling, and requirements.

### Short Decision Table

| Question | If answer is "yes" | Direction to consider |
| --- | --- | --- |
| Risk goal still important and rule catches well? | Yes | Keep |
| Goal still right yet scope/threshold/reporting misses? | Yes | Adjust |
| Alternative mechanism protects same goal better? | Yes | Consider retiring old rule after verification |
| No evidence of benefit and high compliance cost? | Yes | Trial narrowing or controlled retirement |
| Severe risk persists yet rule triggers false positives? | Yes | Design replacement check; never delete the goal |

Never turn this table into an automated formula. Decisions need accountable owners and readable rationale.

## 13. Documenting Decisions So Rules Can Evolve

A rule-governance decision should capture at minimum:

```text
Rule ID / name:
Risk objective:
Applicable scope:
Owner:
Current status:

Evidence:
- Confirmed findings:
- False positives in reviewed sample:
- CI/workflow impact:
- Related incidents or defects:

Decision:
- Keep / Adjust / Retire:
- Rationale:
- Config or detection changes:
- Exceptions and mitigations:

Follow-up:
- Effective date:
- Next review date:
- Success evaluation criteria:
- Owner and ticket:
```

Store decisions where the team tracks engineering policies or architecture decision records. Never leave rationale buried in chat threads or inline suppression comments.

### Versioning Rules

When a rule changes, record:

- Whether Rule ID stays intact; if the goal changed, does it need a new ID?
- Enforcement start date.
- Affected modules/scopes.
- Severity, threshold, or exception updates.
- Handling plan for existing findings.
- Fix guidance and before/after examples.

This explains why findings appear or vanish after policy updates. Changing rule profiles without version history breaks trend comparability.

## 14. Avoiding Fake Improvements

**Disabling a rule because CI turns red often.** This blinds detection of new bugs. Triage findings and refine alert conditions instead.

**Relaxing thresholds without evidence.** When a method trips a threshold, read its logic and responsibilities; never bump caps automatically just to unblock PRs.

**Suppressing entire packages.** Broad waivers hide unrelated new issues; scope to specific issues/symbols with review dates.

**Adding a new rule for every incident.** An incident may call for better tests, architecture, or ops rather than another lint rule. Too many rules breed noise.

**Keeping rules "because we always have."** Tradition is context, not proof of current value.

**Deleting rules solely over false positives.** A rule may still stop critical risks even if it needs tuning. Weigh precision, severity, and alternatives.

**Judging rules purely by alert counts.** Rising findings may reflect wider scanning or smarter analyzers; falling findings may hide suppressions or exclusions.

**Letting pilots run forever.** Unowned report-only rules without end dates produce ignored noise.

**Skipping validation after rule edits.** Updated configs can drop valid findings or break pipelines; test against representative code samples.

## 15. Periodic Review Process

Teams can review rules periodically or upon anomaly signals:

1. **Pick rules to review:** triggered by false positives, rising suppressions, CI time, incidents, or architecture shifts.
2. **Re-read original goal:** which risk was this created to prevent?
3. **Collect scoped data:** findings, triage outcomes, fix times, bypasses, and related defects.
4. **Inspect real code samples:** check true positives, false positives, and likely false negatives.
5. **Consult owners and practitioners:** developers, reviewers, and security/architecture owners as needed.
6. **Choose keep, adjust, or retire:** document rationale and replacement safeguards if risk remains.
7. **Test changes:** run report-only or narrow scope; check both valid and violating code.
8. **Enforce on announced date:** update docs, configs, and remediation guides.
9. **Monitor post-rollout:** verify effectiveness and cost against set criteria.
10. **Archive decision:** owner, next review date, and evidence.

Do not wait for scheduled reviews if a rule causes severe false negatives or blocks urgent security fixes. Handle urgently via emergency change workflows, while still documenting and reviewing afterward.

## 16. Self-Check Exercises

### Exercise 1 — Keep or Adjust?

A rule caps method complexity at 10. Over three months, 80% of reviewed findings were valid orchestration methods; however, 5 truly complex methods had confirmed branch bugs and were hard to test.

**Question:** Should the rule be deleted due to high false positives? What evidence should be checked next?

**Hint:** Do not delete immediately. Inspect how the analyzer computes complexity, method types, and scope-narrowing options; assess whether true positives justify the cost. Consider distinct thresholds or scoping between orchestration and domain logic, then pilot.

### Exercise 2 — Retiring Duplicate Rules

An internal dependency-vulnerability rule overlaps with a standardized scanner, yet both tools report differing results and one pipeline runs slowly.

**Question:** Can the internal rule be deleted immediately?

**Hint:** Compare vulnerability databases, versions, dependency scopes, transitive handling, and severity mappings. Once the standard scanner demonstrably covers the goal, retire the old rule after verifying pipelines and reporting.

### Exercise 3 — Expiring-Less Exceptions

A package carries an architecture-rule suppression from two years ago; the owner left the team and the ticket no longer exists.

**Question:** What should the team do before deleting or renewing the suppression?

**Hint:** Inspect current boundaries and dependencies, reconstruct original rationale if possible, assign a new owner, and assess risk. Do not delete blindly if builds break, nor renew indefinitely without a decision.

### Exercise 4 — Exception-Catching Rule

A rule banning all `catch (Exception)` triggers false positives in boundary handlers yet once caught a service swallowing errors and returning success.

**Question:** Which goal should stay? What needs adjusting?

**Hint:** Keep the goal of preventing hidden failures and preserving causes; adjust to allow scoped broad catching at responsible boundaries with proper error responses/logging. Test services and boundaries separately.

### Exercise 5 — Pilot Without Exit Criteria

A new rule runs report-only for six months. Nobody triages alerts and no enforcement decision date exists.

**Question:** Why is this not an effective experiment? What is missing?

**Hint:** Lacks triage data, owner, and decision criteria; warnings turn into noise. Pick review sample, accountable owner, pilot window, pass/fail criteria, and end date.

### Exercise 6 — Data-Driven Rule Decision

A rule has 50 reviewed findings: 40 valid, 10 false positives. Of valid ones, 8 were severe defects fixed pre-merge. Average false-positive triage took 3 minutes each.

**Question:**

1. What is the false-positive rate in the reviewed sample?
2. Is this metric alone enough to retire the rule?
3. What other benefits and costs should be recorded?

**Hint:** False-positive rate is 10/50 = 20%. Insufficient to retire because 8 severe issues were stopped pre-merge. Consider risk severity, false negatives, fix time for valid findings, CI cost, narrowing possibilities, and alternatives.

## 17. Checklist Before Changing a Rule

- **Does the original goal still matter?** Does the prevented risk still exist in current architecture?
- **Is evidence representative?** Reviewed valid findings, false positives, and potential misses?
- **Are scope and measurement clear?** Where does the rule run, and under which version/config?
- **Are compliance costs tracked?** Triage time, fix time, CI cost, and exception counts?
- **Is the decision type clear?** Keep, adjust, or retire; replacement protection defined if needed?
- **Are exceptions bounded?** Scoped to issue/symbol, owner, reason, ticket, and review date?
- **Do pilots have exit criteria?** Who triages, how long, and what permits enforcement?
- **Is the new config tested?** Catches real violations while sparing valid patterns?
- **Are docs and history updated?** Rule ID, scope, severity, fix examples, and decision record?
- **Is there a re-measurement plan?** When will you confirm the updated rule actually improved quality?

## 18. Key Takeaways

**Keeping, adjusting, or retiring rules based on evidence** is core to continuous improvement. Rules need clear risk objectives, measurable scopes, and accountable owners. Weigh confirmed findings, false positives, compliance cost, escaped defects, and architectural shifts. Keep rules delivering value; adjust scope, thresholds, or detection when goals hold yet execution misfires; retire rules only after verifying the goal is obsolete or covered by a replacement. Criteria-driven pilots, time-bounded exceptions, and recorded decisions help **quality controls evolve alongside the codebase while preserving essential guarantees**.
