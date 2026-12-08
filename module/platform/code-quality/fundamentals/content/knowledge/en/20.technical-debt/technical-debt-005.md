# Recording Impact via Concrete Change Scenarios or Incidents

In the **Technical Debt** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we focus on a practical skill: **turning the remark "this code is creating technical debt" into a record with context, evidence, and concrete impact on work**.

The **CODE_QUALITY_FUNDAMENTALS** module helps learners understand the attributes that make source code **reliable, understandable, and easy to change**. Technical debt connects directly to all three: a design decision may ship early today, yet add testing, bug-fixing, or coordination effort in subsequent changes.

Not every unsightly piece of code is debt needing immediate paydown. A long yet stable class may create far less friction than a short business condition copied in six places, forcing teams to edit in sync and previously causing incidents. Therefore, writing only "needs refactoring for cleanliness" is rarely enough to help a team prioritize.

> **Record technical debt using what already happened or a verifiable change scenario: which work is hindered, which design mechanism causes the friction, what the cost/risk is, and how we will know the fix improved things.**

This lesson guides you from **signal → scenario → mechanism → impact → treatment options → post-fix evidence**, using Java examples, tests, and a record template usable in issues or code reviews.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **technical debt**, **code smells**, **confirmed bugs**, and **intentional design choices**.
2. Demonstrate the impact of technical debt using **specific changes**, **past incidents**, or **grounded risk scenarios**.
3. Record separately **what was observed**, **root-cause hypotheses**, **costs**, and **evidence certainty**.
4. Create a technical debt record linking to changes, tests, incidents, or measurements instead of subjective opinions.
5. Understand how structural constraints like duplicated logic, hidden state, and coupling raise Java change costs.
6. Build regression tests and acceptance criteria before paying down technical debt that affects business logic.
7. Prioritize remediation based on **impact, recurrence frequency, risk, and fix cost**, not merely tool warning scores.
8. Evaluate post-improvement effectiveness while avoiding causal claims from contextless numbers.

## 2. What Does Technical Debt Mean in This Lesson?

A useful definition: **technical debt is the future cost or risk borne from current choices involving design, implementation, testing, configuration, or operations**. Some debt is accepted intentionally to hit timing goals; other debt forms from missing information, changing requirements, or system evolution.

The "debt" concept is often used as a comparison:

- **Principal:** the effort needed to improve the technical choice, e.g., centralizing a copied policy and protecting it with tests.
- **Recurring cost (*interest*):** time, errors, or risk incurred while continuing to change the system without addressing the cause.
- **Paydown decision:** spending effort today to reduce future cost/risk, accounting for benefits and new trade-offs.

This is a **mental model**, not an exact financial formula. Security or data-loss risks should not be converted simplistically into money. Some debt incurs negligible extra cost because that code no longer changes.

### 2.1. Distinguishing Four Types of Statements

| Statement | What Is Known | What to Do Next? |
| --- | --- | --- |
| "This method is 140 lines long." | There is a **structural signal**, possibly a code smell. | Ask about responsibilities, change frequency, and actual friction. |
| "Every threshold change requires editing four places." | There is **recurring change cost** tied to structure. | Inspect source of truth, edit history, and treatment options. |
| "Orders at the exact threshold are charged wrong." | There is a **functional bug** if contrary to spec. | Prioritize bug fix and regression tests; also check if structural debt contributed. |
| "We took the simple path for the pilot and accept reworking when a second variant arrives." | There is an **intentional trade-off** and review condition. | Document context, owner, and review trigger. |

A piece of code can contain both a bug and technical debt. In that case, **fixing correctness** and **addressing the structural cause** are two distinct workstreams to recognize, even if executed within the same plan.

### 2.2. Not Everything "Suboptimal" Needs Logging as Debt

For example: scanning a 12-item list via `List.contains` satisfies the goal, adds no maintenance cost, and shows no sign of growing scale. Not using a `HashSet` does not automatically constitute priority technical debt.

Conversely, a cache lacking an expiration policy may not have caused an incident today yet carries **stale-data risk with a clear mechanism**; you do not have to wait for user-impacting bugs to log it.

## 3. Why Is Saying "Needs Refactoring" Not Enough?

The following descriptions barely help a team decide:

- "This code is dirty."
- "Huge technical debt."
- "Class is too long, should split."
- "Low coverage, need more tests."
- "This spot slows the system down."

They lack at least one of: **affected work**, **evidence**, **cost mechanism**, **priority**, or **how to evaluate improvement**.

Compare two records:

| Vague Record | Actionable Record |
| --- | --- |
| "Duplicated SKU handling code, should merge." | "During the change to case-insensitive SKU rules, the API was updated while CSV import kept the old rule. CSV integration tests missed it, causing identical codes to be processed differently across paths. Need to confirm one shared normalization policy and test both input paths." |
| "Slow query." | "When fetching 100 orders and customer info, traces show one list query followed by 100 customer queries. If repeated querying drives latency under representative load, inspect batch fetch/join and re-measure both query count and memory." |
| "Class has too many responsibilities." | "Three unrelated requests across four recent PRs all modified `OrderManager`, frequently conflicting on the same mutable fields. Review should identify responsibility groups and shared invariants before splitting." |

The examples in this lesson are **illustrative scenarios**, not real company incidents or actual measured results.

## 4. A Strong Evidence Chain Has Six Links

You can use this model:

~~~text
(1) Context / change scenario
                   |
                   v
(2) Verifiable observation
                   |
                   v
(3) Technical mechanism causing friction
                   |
                   v
(4) Impact and blast radius
                   |
                   v
(5) Treatment options and trade-offs
                   |
                   v
(6) Post-treatment verification criteria
~~~

### 4.1. Context: When Does the Problem Surface?

Examples: "Adding a new SKU standard across both API and CSV import," "Fixing vendor timeout errors," "Changing quota config when scaling instance count."

**The scenario must be concrete enough to reproduce or cross-check**, not merely "whenever things change."

### 4.2. Observation: What Was Actually Seen?

Examples:

- A pull request updated two out of three copies of the same rule.
- Tests for the API path pass, while identical data sent via CSV yields a different result.
- One request generates 101 queries in a captured trace.
- During an incident, two flows both confirmed reservations even though total quota was exceeded.

Record only what was truly observed, with traceable sources. If it is only a hypothetical scenario that has not happened yet, write **"could occur when..."**, never presenting it as an actual incident.

### 4.3. Mechanism: Why Does the Structure Create Cost?

Look for the technical link:

- Rule is copied so changes do not propagate everywhere.
- Request data sits in a singleton field so concurrent calls can overwrite it.
- No shared error contract exists so each client guesses outcomes.
- Logic reads system time directly so tests cannot reproduce date boundaries.
- ORM loads items one by one, generating many round trips.

Explain a **verifiable mechanism**, rather than concluding "bad code" or blaming individuals.

### 4.4. Impact: How Does That Cause Harm?

Impacts can be:

- Behavior wrong or inconsistent with the contract.
- Increased time to fix similar requirements.
- More places to edit and higher risk of missing one.
- Flaky tests requiring hard-to-set-up environments.
- Higher latency, CPU, memory, or downstream load.
- Difficult rollback, recovery, or incident investigation.
- Security risk, data leaks, or lost access control enforcement.

### 4.5. Options: What Changes Reduce the Impact?

A proposed fix must tie directly to the **mechanism**, not merely polish metrics. For instance, place the SKU policy at a responsible boundary shared by both entry points and add tests on both paths; no need to build a generic "rule engine" right away.

### 4.6. Criteria: How Do We Know Things Improved?

Separate two groups:

- **Protected behavior:** both flows produce the same normalized code, invalid input errors properly, no unintended data changes.
- **Reduced cost/risk:** the next standard update has one decision point, fewer edit sites, tests catch mismatches, and investigation time is reasonable.

Raising a quality metric score **without solving the scenario that caused friction** is weak evidence that the debt has been paid.

## 5. Two Scenario Types for Recording Impact

### 5.1. Change Scenario

Use when technical debt makes a requirement **hard to implement or error-prone**.

Template sentence:

> "When needing [business or technical change], the team must [extra work / obstacle] because of [structure or dependency]. That leads to [cost/risk], evidenced by [PR/test/evidence]."

Example: "When changing the SKU standard, the team edited two separate converters. Lacking a shared rule source caused CSV import to still return old codes, forcing follow-up fixes after discrepancies were spotted."

If no incident happened yet, write: "When adding a third promotion type, currently three clients will need editing under the same policy; no evidence of that change occurring yet."

**No need to wait for an outage to log it**, but separate **observed** impact from **projected** risk.

### 5.2. Incident Scenario

Use when design contributed to an observable issue in test, staging, or production.

Template sentence:

> "At [time/period], [wrong behavior] appeared under [conditions]. Blast radius was determined as [grounded data]. Investigation indicates [technical mechanism], while [other factors] require verification. Temporary mitigation was [action]; the related debt is [structural cause needing long-term resolution]."

Example: two SKU ingestion paths returned different outputs, causing the same item to appear under two identifiers during reconciliation.

An incident must also note **what remains unknown**. Seeing only correlation with a change does not prove causation yet.

### 5.3. Change and Incident Are Complementary Lenses

Change scenarios expose **recurring cost** before becoming bugs. Incidents provide evidence of **realized risk**. Not every debt has an incident; not every incident stems from technical debt.

## 6. Java Example: Same SKU Rule, Two Processing Paths

Suppose an application receives product codes via an **API** and an **import CSV file**.

Confirmed new business rules:

- Codes are trimmed of leading/trailing ASCII whitespace with `String.trim()` semantics.
- Codes are uppercased using a rule **independent of default locale**.
- Two inputs with identical letters differing only in case must produce the **same normalized code**.
- `null` is invalid input and must be rejected.
- This example covers only string normalization; checking SKU existence, authorization, duplicates, and DB writes live at other boundaries.

Previously, both paths only trimmed whitespace. During a requirement update, the team updated the API but missed CSV. **This is a hypothetical scenario for learning impact recording**, not real incident data.

### 6.1. Code Showing Risk After the Change

~~~java
import java.util.Locale;
import java.util.Objects;

final class ApiSkuParser {
    static String parse(String rawSku) {
        Objects.requireNonNull(rawSku, "rawSku");
        return rawSku.trim().toUpperCase(Locale.ROOT);
    }
}

final class CsvSkuParser {
    static String parse(String rawSku) {
        Objects.requireNonNull(rawSku, "rawSku");
        return rawSku.trim(); // This path has not received the new rule.
    }
}
~~~

Both methods are short, readable, and free of any "God Object." Line-length metrics might still look great. Yet **SKU normalization knowledge has two separate implementations**, so when rules change, they can diverge.

With input `" ab-12 "`:

~~~text
API:  " ab-12 " -> "AB-12"
CSV:  " ab-12 " -> "ab-12"

=> Two different normalized codes for the same SKU under the new rule.
~~~

### 6.2. Identifying the Problem Accurately

**Detected bug:** CSV does not uppercase the code per current requirements.

**Underlying potential debt:** there is no single owner for a normalization rule **expected to be shared** across both import paths; each change requires editing multiple points.

Two distinct observations:

1. Fixing only `CsvSkuParser` resolves the current bug, yet two rule copies remain and can diverge on the next change.
2. Centralizing the policy **without confirming** API and CSV must share semantics can accidentally merge two distinct business rules. For instance, CSV storing raw content for auditing must still preserve the input string in another field.

Thus, **investigating contracts before merging** is mandatory. In this example, it is confirmed both paths must return a normalized code for lookup; keeping the raw string if needed is a separate responsibility.

### 6.3. Writing a Test to Reproduce the Divergence

The JUnit 5 example below **proves the current state does not satisfy the new rule**:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SkuConsistencyRegressionTest {
    @Test
    void apiAndCsvMustProduceSameNormalizedCode() {
        String raw = " ab-12 ";

        assertEquals("AB-12", ApiSkuParser.parse(raw));
        assertEquals("AB-12", CsvSkuParser.parse(raw)); // FAILS on old version.
    }
}
~~~

This test is valuable because it checks a **meaningful shared contract**. Running against the code in 6.1, the second assertion fails deterministically.

In this lesson, the code is illustrative; there is no claim JUnit was actually executed. The goal is showing a **verifiable scenario**, unlike vaguely saying "there is duplicate code."

### 6.4. How Should the Debt Be Described?

A high-quality record might read:

> "Both product-code ingestion paths currently maintain SKU normalization separately. During the shift to case-insensitive rules, only the API parser was updated; the CSV parser still returns lowercase codes. Test `apiAndCsvMustProduceSameNormalizedCode` reproduces the mismatch. Need to confirm and place the shared normalization rule in one spot, preserve both ingestion contracts, and add tests on each path. This reduces the risk of editing multiple copies in subsequent rule changes."

It contains **change event, symptom, mechanism, impact, and verification direction**. No need to conclude any developer "writes bad code."

## 7. Remediation Option: Centralize the Rule Without Adding Needless Abstraction

After confirming both API and CSV require the same rule, a small component can be used:

~~~java
import java.util.Locale;
import java.util.Objects;

final class SkuNormalizer {
    private SkuNormalizer() {}

    static String normalize(String rawSku) {
        Objects.requireNonNull(rawSku, "rawSku");
        return rawSku.trim().toUpperCase(Locale.ROOT);
    }
}

final class ApiSkuParser {
    static String parse(String rawSku) {
        return SkuNormalizer.normalize(rawSku);
    }
}

final class CsvSkuParser {
    static String parse(String rawSku) {
        return SkuNormalizer.normalize(rawSku);
    }
}
~~~

Now a normalization change has **one place defining the rule**. The two boundary methods on API and CSV can remain if needed to represent integration responsibilities, source validation, or channel-specific error handling.

What improved **is not fewer methods**. In fact, this option adds a class; the benefit comes from **a single clear owner for the rule and no longer two drift-prone copies**.

### 7.1. Why Use `Locale.ROOT`?

Uppercasing should not depend on the server's default locale if SKUs follow a locale-independent contract. `Locale.ROOT` defines case conversion rules more predictably.

However, `String.toUpperCase(Locale.ROOT)` applies Unicode semantics; it **does not fully define the valid character set for SKUs**, does not handle all Unicode normalization needs, and does not guarantee a one-to-one mapping for every possible input. If the real contract permits only ASCII alphanumeric characters and hyphens, character-domain validation must be specified and tested separately rather than guessed from the example.

### 7.2. When Merging Rules Would Be Wrong

If the CSV parser exists solely to store **raw historical data** while the API parser creates new canonical codes, the two functions may require different semantics. Merging them simply because both call `trim()` would be a mistake.

Therefore, the precondition for addressing this debt is that **both boundaries genuinely share one normalization contract**. This must be confirmed before refactoring.

## 8. Post-Change Testing: Protecting the Scenario That Caused Debt

JUnit 5 suite for Section 7's solution:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class SkuNormalizationTest {
    @Test
    void bothEntryPointsUseTheSameContract() {
        for (String raw : List.of(" ab-12 ", "Ab-12", "AB-12")) {
            assertEquals("AB-12", ApiSkuParser.parse(raw));
            assertEquals("AB-12", CsvSkuParser.parse(raw));
        }
    }

    @Test
    void rejectsNullConsistently() {
        assertThrows(NullPointerException.class,
                () -> ApiSkuParser.parse(null));
        assertThrows(NullPointerException.class,
                () -> CsvSkuParser.parse(null));
    }

    @Test
    void doesNotChangeAlreadyNormalizedCode() {
        assertEquals("SKU-100", SkuNormalizer.normalize("SKU-100"));
    }
}
~~~

This suite verifies behavior at the **two Java entry points**; if real CSV ingestion also involves file parsing, character encoding, columns, or DB persistence, **integration tests** are needed to protect the full path.

A helpful extra check is testing that **raw data is preserved properly if required by contract**, while the lookup value is normalized. Never add logic that discards historical information just to remove duplication.

### 8.1. Distinguishing Bug Fix from Debt Paydown

In the example:

- **Bug fix:** ensuring the CSV path obeys the new normalization policy.
- **Debt paydown:** preventing the rule from being duplicated and diverging again in the next change.
- **Validation:** consistency tests; if the ingestion path actually hits a database, corresponding integration tests are required.
- **Future benefit:** one edit point for the rule; lowers risk of omission, though it should be observed over subsequent changes rather than claiming specific saved hours before measuring.

Both parts can share a clearly reviewed PR, or split into steps to lower risk. **Never label an intentional business change a "behavior-preserving refactor."**

## 9. A Ready-to-Use Technical Debt Record Template

A record should be short enough to maintain, yet detailed enough for others to understand and prioritize.

~~~markdown
# [Technical Debt] <Short name tied to mechanism and impact>

## Context / Scenario
When needing <change> or when <incident> occurs, the system requires <expected behavior>.

## Evidenced Observations
- Current state: <observed behavior or obstacle>
- Source: <traceable PR/commit/test/trace/issue/incident>
- Scope: <module/user flow/environment/timeframe>
- Unconfirmed: <if any>

## Technical Mechanism Hypothesis
<Which design or dependency makes changes hard/wrong; how to test the hypothesis>

## Impact
- Already occurred: <grounded time cost/risk/bugs>
- Likely to recur when: <specific scenario>
- Blast radius: <users, data, operations, or maintaining team>

## Options and Trade-Offs
- Option A: <how to reduce root cause>
- Option B: <controlled retention or alternative>
- Change cost/risk: <tests, compatibility, migration, rollback>

## Completion Criteria
- Behavior: <tests/contracts that must pass>
- Change quality: <target reduction in risk/effort>
- Post-fix check: <how and when to measure>

## Tracking
Owner: <team or role>
Priority: <rationale>
Status: <investigating/confirmed/planned/in progress/verified>
Review date: <date or trigger event>
~~~

**Not every field must be a mandatory form.** For a small risk, a few clear paragraphs and a test link can suffice. For debt touching payments or multiple services, data boundaries and rollback plans may require more detail.

### 9.1. Filled Record for the SKU Example

| Field | Example Content |
| --- | --- |
| Name | SKU normalization rule duplicated between API and CSV. |
| Scenario | Policy shifted to case-insensitive matching. |
| Current state | API returns `AB-12`, CSV returns `ab-12` for identical input. |
| Evidence | Test `apiAndCsvMustProduceSameNormalizedCode` fails on old version. |
| Mechanism | Two parsers maintain the same rule in two places. |
| Current impact | Two ingestion paths disagree under the new specification. |
| Future risk | On the next standard update, one point may again be missed. |
| Treatment direction | One shared `SkuNormalizer` across flows needing canonical codes. |
| Behavior protection | JUnit tests for both inputs and import integration where needed. |
| Verification criteria | One policy, both paths return consistent results; tests pass. |

This table is a **hypothetical record built from the example**, not representing production data.

## 10. Attaching Concrete Evidence Without Leaking Sensitive Data

A technical debt record needs traceable sources; however, do not paste raw production logs, tokens, customer emails, or payment payloads into issues for convenience.

Usually suitable sources:

- **PR/commit:** which change exposed the problem and how many sites needed edits.
- **Regression test:** inputs and expected outputs reproducing the divergence.
- **Incident report:** time, scope, impact, and verified findings.
- **Trace/metrics:** error rate, query count, latency under specific measurement conditions.
- **Review discussion:** why maintainers struggled to identify boundaries or had to edit multiple places.
- **ADR/design doc:** intentional constraints under which the debt was originally accepted.

Prefer **access-controlled links or reference IDs** with minimal descriptions over copying sensitive data across tools.

### 10.1. Weak Evidence Must Be Labeled as Weak

Remarks like "seems slow," "everyone hates this class," or "people say it's hard to change" can be **starting signals**. They should prompt verification questions, not be presented as exact measurements.

Example phrasing:

> "Hypothesis: most processing time is spent inside the repository call loop. No confirming trace yet. Need to measure query count and latency distribution for the 100-order report scenario before deciding on optimization."

This wording preserves certainty levels and avoids architectural decisions on untested assumptions.

## 11. Measuring Debt Impact: Pick Metrics by Question

Technical debt impact does not always translate to "hours lost." Usually start with an actionable question:

> "How is this debt making change X harder, and which signals will look different after fixing it?"

### 11.1. Cost of Making Changes

You can track:

- Number of edit sites for **a single rule**.
- Review rounds needed because ownership was unclear.
- Effort writing identical fixes across multiple modules.
- Wait time caused by hard-to-build integrations and tests.
- Follow-up fix counts from missing a branch.
- Time from receiving a requirement to tests confirming behavior.

However, these metrics are affected by **requirement difficulty and change size**. Never carelessly compare a small change today with a complex project last year and claim refactoring saved a specific number of hours.

### 11.2. Bug Risk and User Impact

Look at:

- Types of bugs occurred and reproduction conditions.
- Scope of affected users/requests or data, when backed by evidence.
- Rollback or hotfix counts linked to the debt mechanism.
- Recovery time and diagnostic difficulty.
- Potential failure or data-loss scenarios supported by technical reasoning.

**One severe incident** can suffice for high priority even if frequency is low. Conversely, never having an incident yet does not prove a design carries no risk.

### 11.3. Performance and Resources

When debt concerns performance, use fitting measurements:

- Database queries per request.
- CPU or memory allocation per scenario.
- p95/p99 latency under comparable load patterns.
- Retry counts, queue backlogs, or timeout rates.
- Operational cost per unit of load when reliable data exists.

A "long method" warning does not conclude higher memory usage. **Evidence must match the suspected technical mechanism.**

## 12. A Quantitative Example — and Its Limits

Suppose in a **purely illustrative** exercise, a team logs three policy-change requests before centralizing the rule, and several comparable ones afterward.

| Illustrative Observation | Before Treatment | After Treatment |
| --- | --- | --- |
| Places holding SKU normalization formula | 2 | 1 primary responsible place |
| Entry points requiring verification | API and CSV | API and CSV |
| How many algorithm locations edited per rule change? | 2 | 1 |
| Test proving both paths use same standard | None | Tests at both entry points |
| Edit cost in subsequent changes | Insufficient reliable data | Needs monitoring, inconclusive yet |

The table illustrates only a **structural and verifiability improvement**, without claiming code editing time dropped by a specific percentage.

### 12.1. Why Not Claim "Saved 40% Time"?

A post-refactor change may be faster because:

- The requirement was simpler.
- The author already knew the code.
- Tests or CI environments improved.
- There were no infrastructure incidents.
- The refactor genuinely eliminated multiple edit sites.

To measure time impact, pick sufficiently comparable requests, record changing factors, and avoid attributing all improvement to one cause. **Before–after correlation does not prove causation.**

### 12.2. Estimation Formulas Are Only Prioritization Aids

When data exists, a rough estimate can be used:

\[
\text{Expected recurring cost}
\approx
\text{Change frequency}
\times
\text{Extra effort per change}
+
\text{Expected incident risk}
\]

Here, **expected incident risk** must share the same units if summed into one number; you cannot add "hours" directly to "severity." Nor can reliable incident probability be estimated from a single occurrence.

In practice, a table of **impact – frequency – certainty – treatment cost** can be more honest and helpful than a pseudo-precise "debt interest" figure.

## 13. Prioritizing When the Backlog Holds Many Debt Items

A list of 50 static analysis warnings does not mean doing 50 refactor tasks before building new features. Priority order should depend on context.

| Factor | Priority Question |
| --- | --- |
| **Impact** | If a bug occurs or edits are blocked, how large is the effect on users/data/ops? |
| **Likelihood of recurrence** | Will this rule or module change often in the near future? |
| **Current evidence** | Have incidents, multi-site PRs, hard tests, or slow measurements already occurred? |
| **Risk of inaction** | Is there security, consistency, data-loss, or cascading-failure risk? |
| **Improvement cost** | What are blast radius, migrations, tests, and deployment time? |
| **Refactor risk** | Could it alter behavior or break compatibility? |
| **Favorable intervention point** | Is an upcoming requirement touching that code, lowering fix cost? |
| **Certainty** | Is root cause verified or still needing investigation? |

### 13.1. Priority Should Not Rely Only on Occurrence Count

If a mechanism can leak customer data across requests, evaluate and handle it through security processes even with zero historical incidents. Conversely, an 80-line helper that is clear, rarely modified, and reliably tested need not top the list.

### 13.2. Do Not Use "ROI" to Ignore Mandatory Risks

For security, data, or compliance requirements that are **non-negotiable constraints**, teams must not bargain by saying "low probability so not worth fixing yet" without authorized risk sign-off and an appropriate owner.

Time-savings estimates suit **maintainability improvement choices** once mandatory requirements are protected.

## 14. Considering Multiple Options, Including Controlled Retention

An evidenced debt item does not automatically have only one treatment.

### 14.1. Common Options

1. **Fix bug first, refactor later:** when function must be restored fast, separate behavior fixes from risky structural changes.
2. **Local refactor:** rename, narrow state, consolidate a rule, extract one clear responsibility.
3. **Add tests and docs:** when architecture cannot be changed safely yet, raise mismatch detection and clarify contracts.
4. **Temporary compatibility layer:** when legacy clients must stay supported during migration.
5. **Larger architectural change:** when evidence shows the issue sits in ownership, data, versions, or service boundaries.
6. **Monitored acceptance:** when the code is retiring soon or refactor benefit falls short of current cost.

### 14.2. Options Table for the SKU Example

| Option | Benefits | Limitations/Risks |
| --- | --- | --- |
| Fix only CSV parser | Fast behavior recovery, small diff. | Two rule copies can still diverge in the future. |
| Use shared `SkuNormalizer` | Reduces duplication of one policy; centralized tests. | Must confirm both paths share contract and deploy consistently. |
| Build generic rule engine | Could support many complex policies later. | High upfront cost; likely over-abstraction for one rule. |
| Do not fix | Zero immediate effort. | Unacceptable if CSV path violates spec; structural work can only wait after the bug is fixed. |

**The right action is not always "delete code smells."** It is choosing to address the root cause with commensurate complexity and risk.

## 15. When an Incident Occurs: Connect the Incident to the Debt

A good incident report focuses on service restoration, blast radius, and root causes. A related technical debt record focuses on **structural or process issues making that incident type prone to recur**.

Both records should **link together**, without duplicating everything.

### 15.1. Example Structure of Two Linked Records

**Incident (hypothetical):**

- A CSV import batch had SKU identifier mismatches compared to the API.
- Condition: input codes contained lowercase letters and whitespace.
- Reproducible via test; API returns `AB-12`, CSV returns `ab-12`.
- Need to identify what data passed through real imports and how to remediate safely; lesson example has no production numbers.

**Related debt item:**

- Mechanism: two parsers independently own the same normalization rule.
- Risk: the next policy change can again yield two different results.
- Option: single rule definition point and tests at both boundaries.
- Completion criteria: regression tests pass, appropriate integration paths checked; unnecessary copies removed.
- Long-term outcome: monitor subsequent normalization changes; do not claim all import bugs are automatically solved.

### 15.2. Avoid "Single Root Cause" Before Investigating Enough

In real incidents, divergence might also stem from:

- Requirements not communicated to the import team.
- Missing tests along the CSV import path.
- Non-representative data in test environments.
- Deployed version skew across services.
- Release processes not checking inter-component contracts.

Structural technical debt may be **a contributing factor**, not the whole explanation. Separate proven causes from hypotheses under investigation.

### 15.3. Resolving the Incident May Not Pay Off the Debt

A hotfix can patch the CSV parser right away. That is vital to restore correctness. Yet if the rule stays duplicated, change-cost debt persists.

Conversely, centralizing logic without correcting previously mis-stored data **does not finish incident remediation** either. Each piece has its own purpose and completion criteria.

## 16. Another Scenario: N+1 Queries in Reporting

Suppose users complain the order report runs slowly. The team spots a Java loop calling a repository to fetch the customer for each order.

~~~java
List<Order> orders = orderRepository.findRecent(100);
for (Order order : orders) {
    Customer customer = customerRepository.findById(
            order.customerId());
    // Build each report row.
}
~~~

This is **sketch code**; `Order`, `Customer`, and repositories represent a hypothetical system, not a standalone compilable snippet.

### 16.1. Initial Signal

Saying "there is a loop calling a repository" signals potential N+1 queries, yet does not prove the exact query count: the repository might cache, batch, or access elsewhere.

Measure **actual query count**, latency, and data size on a defined scenario.

### 16.2. Recording Once Measurements Exist

The sample record below holds **illustrative numbers to replace with real traces in a project**:

~~~text
Scenario: Generate a 100-order report with customer names.
Hypothetical observation: One query for orders and 100 queries for customers.
Hypothesis: Repository call loop causes 101 round trips.
Impact: Latency scales with order count and increases DB load.
Required evidence: SQL trace, query count, p95 duration by report size.
Option: Batch fetch or suitable join; check for duplicate rows.
Criteria: Report keeps exact content and order; query count drops on sample.
Trade-off: Joins may increase returned payload size and memory.
~~~

### 16.3. Do Not Conclude from One Isolated Measurement

Even if query count drops, measure overall latency and resources. A huge join can spike memory and duplicate data. If real reports average three orders, impact may differ from a 100-order scenario.

Evidence must connect to **real load, representative data, and report correctness**, not merely a number "from 101 down to 1" blind to other costs.

## 17. Another Scenario: Hidden State Making Bugs Hard to Reproduce

A service stores `currentCustomerId` in a mutable field even though the service object is shared across requests. Even with no logged incident, the technical mechanism creates risk:

~~~java
final class CustomerContextService {
    private String currentCustomerId;

    String handle(String customerId) {
        currentCustomerId = customerId;
        return loadSummary(currentCustomerId);
    }

    private String loadSummary(String id) {
        return "Summary for " + id;
    }
}
~~~

If two threads call `handle` concurrently, the first thread may read the value just written by the second thread. The example simplifies customer lookup; in a real system, returning sensitive data to the wrong person is a **severe security risk** needing evaluation under appropriate procedures.

### 17.1. Record with Accurate Certainty

Do not write: "Customer data has leaked" without evidence. Write:

> "Service holds a mutable field for per-request customer ID inside a shared instance. Under interleaved calls, `handle(A)` can use B's ID. No production incident detected yet; need to assess instance sharing scope, reproduce via concurrency test, and remove unneeded request state."

### 17.2. Small, Clear Fix

~~~java
final class CustomerContextService {
    String handle(String customerId) {
        return loadSummary(customerId);
    }

    private String loadSummary(String id) {
        return "Summary for " + id;
    }
}
~~~

Now request state passes directly. In this illustrative logic, no mutex or cache is needed. However, if `loadSummary` queries a database, verify authorization at the right boundary; **removing a field does not prove the entire system enforces security properly**.

This scenario shows debt can be logged via an **identifiable risk scenario**, without waiting for a damaging incident to act.

## 18. Common Mistakes When Recording Technical Debt

### 18.1. Using the "Technical Debt" Label Instead of Evidence

> "God Class — high priority."

The label only hints at a structural shape. Add: which changes had to edit unrelated responsibilities, where testing hurts, who is blocked, and what the consequence is?

### 18.2. Writing Overly Precise Cost Estimates Without Measurement

> "Losing 37.5% productivity because of this class."

Without measurement design, comparisons, and reliable data, that can be an **invented number**. Better to cite checkable examples: "Three recent PRs edited both parsers; one missed the CSV path," with links.

### 18.3. Blaming Individuals Instead of Mechanisms

> "Debt caused by developer X writing sloppy code."

This framing fails to yield solutions and encourages hiding problems. Focus on requirements, decisions, ownership boundaries, and testing/release mechanisms.

### 18.4. Treating Every Bug as Technical Debt

A typo or boundary bug can be a defect without representing long-term structural debt. After fixing it, if no mechanism creates recurring costs, do not add a technical debt label that bloats the backlog.

### 18.5. Confusing "Debt Paid" with "Prettier Code"

A PR that deletes duplication while coupling two independent policies can reduce lines yet **increase future change cost**. Check whether the original impact target was actually addressed.

### 18.6. Logging Debt Without an Owner or Review Condition

An issue sitting for years saying "TODO refactor" helps nobody decide. Record when to review, triggers raising priority, and who is authorized to confirm changes.

### 18.7. Failing to Update Records When Hypotheses Are Disproved

If measurements show latency sits in the network rather than the Java loop, update or close the disproved hypothesis. The technical debt backlog is an **evolving decision log**, not a permanent judgment vault.

## 19. Practical Workflow When Spotting Debt in a PR

**Step 1 — State the symptom neutrally.** "Identical SKU normalization logic appears in both API and CSV paths."

**Step 2 — Identify the affected scenario.** "During the standard-update requirement, both paths needed identical results and one update was missed."

**Step 3 — Check the contract.** "Do both paths truly share the same standard, or must one preserve the raw value?"

**Step 4 — Find or create evidence.** Reproduction test, linked PRs, traces, or concurrency conditions. Use synthetic data when sharing publicly.

**Step 5 — Assess risk and scope.** Does it affect stored data, compatibility, security, or users? Is it a bug needing immediate fixing?

**Step 6 — Propose options and trade-offs.** Local fix, centralized policy, tests first, or deferring structural work after restoring behavior.

**Step 7 — Define completion criteria.** Preserve contracts and lower the exact cost mechanism. Do not close merely when complexity scores drop.

**Step 8 — Assign owner and review point.** If deferred, set a clear trigger (e.g., next time a SKU input channel is added) and accountable owner.

**Step 9 — Re-check after fixing.** Behavior tests pass; are rule copies gone? When a similar requirement arrives, do edits actually get easier in practice?

### 19.1. Actionable Code Review Comment

> "I noticed both the API and CSV parsers define SKU normalization separately. Under the new case-insensitive rule, only API was updated so the two paths return different results for `" ab-12 "`. Can we confirm both entry points share one rule and add tests for both? If so, a small `SkuNormalizer` will lower omission risk on the next standard update. CSV's raw field, if needed for audit, should stay separate."

The comment focuses on **scenario and impact**, avoiding negative labels on the author.

## 20. Self-Assessment Exercises

### Scenario A: Long Class

A 350-line reporting class changes once a month, has reliable tests, and has zero logged bugs. A tool reports high cognitive complexity.

**Question:** is there enough evidence to push refactoring to the top of the backlog?

**Hint:** not yet. Look for practical difficulties or upcoming change scenarios: do edits touch unrelated responsibilities, why is review time high, are tests hard to write? Tool scores are signals, not substitutes for impact.

### Scenario B: Three Edits to the Same Policy

A team updates shipping thresholds across three modules on every policy change. Once they forgot the invoice export module, causing wrong displayed amounts.

**Question:** what two records should be written and how do they relate?

**Hint:** log the wrong-invoice bug/incident to restore correctness, alongside the structural debt of policy duplication forcing multi-place synchronization. Prioritize a single source of truth if modules share the contract; keep tests for business effective-time behavior.

### Scenario C: Optimization Lacking Data

A developer proposes rewriting the whole pipeline with a cache because "database reads are too slow."

**Question:** what evidence is needed before prioritizing?

**Hint:** which query is slow, under which load pattern, where does time go? Need traces, query counts, latencies, resource usage, and consistency constraints. Caches can introduce new technical debt from stale data or insufficient keys.

### Scenario D: Shared State

A singleton holds `currentUserId` per request. No incident yet, but the service can be invoked concurrently.

**Question:** can debt/risk be logged without an incident?

**Hint:** yes, if you clearly describe the race condition mechanism and verification condition. If data leakage is possible, assess security priority right away; do not wait for incident counts.

### Scenario E: Intentional Debt Decision

A team uses manual handling for a two-week pilot without building a general engine. They have tests for active behavior and plan to review once more than three policy variants appear.

**Question:** is every un-generalized choice bad debt?

**Hint:** no. This can be a reasonable trade-off bounded by assumptions and review triggers. Expand the design only when demand and impact prove the benefit.

## 21. Checklist Before Reporting and Addressing a Debt Item

- [ ] I describe a concrete **change scenario, incident, or risk scenario**.
- [ ] I clearly distinguish **what already happened** from **what could happen**.
- [ ] There is traceable evidence: tests, PRs, traces, reports, or technical reasoning.
- [ ] I identified the **design mechanism** causing cost/risk, not just naming a code smell.
- [ ] I know which users, maintainers, data, or processes are affected.
- [ ] Quantitative costs state clear units, scope, and measurement conditions.
- [ ] I do not fabricate savings percentages or incident probabilities without data.
- [ ] I separate bugs needing fixes from structural debt that can cause recurrence.
- [ ] For security/data-loss risks, I do not downgrade priority with "no incident yet."
- [ ] I verified whether two similar code snippets genuinely share the same responsibility.
- [ ] The treatment targets the root cause rather than merely silencing tool warnings.
- [ ] I weighed new costs and risks from refactoring, caching, abstractions, or moving logic.
- [ ] Tests protect outputs, exceptions, boundary values, and relevant side effects.
- [ ] Completion criteria include **correctness** and **improved impact**.
- [ ] The record has an owner, status, review point, and unverified assumptions.
- [ ] If a hypothesis is disproved, I update or close the record instead of keeping a wrong conclusion.
- [ ] Shared evidence contains no unnecessary secrets or sensitive data.

## 22. Conclusion

**Recording technical debt impact via concrete change scenarios or incidents** moves the conversation from "this code looks ugly" to "what obstacle has this design created, what risk could it cause, and what fix is worth the effort."

A useful record states **context, observation, mechanism, impact, options, and verification criteria**. Past incidents, slowed changes, or well-reasoned risk scenarios can all serve; stay honest about evidence strength and never turn hypotheses into assertions.

In **CODE_QUALITY_FUNDAMENTALS**, this perspective supports building source code that is **reliable, understandable, and easy to change**. When teams document real cost sources, prioritize by impact, and verify after improvements, technical debt becomes a **manageable engineering problem**, not a blanket label slapped on every imperfect snippet.
