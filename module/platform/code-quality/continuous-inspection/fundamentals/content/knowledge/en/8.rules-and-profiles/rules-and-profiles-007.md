# Testing New Rules Before Broad Rollout

A new rule can help detect bugs that the current rule set misses, yet it can also generate floods of irrelevant alerts, slow down pipelines, or block valid pull requests (PRs). If you enable a rule immediately across an entire repository and put it into the quality gate, the team may have to triage a huge volume of alerts before even knowing whether the rule is truly useful.

Therefore, new rules need controlled testing before broad rollout. Testing must demonstrate that the rule detects target cases, does not flag too many valid cases, works properly with the project's language and framework versions, and has an acceptable execution cost. Afterward, the team pilots it in a small scope, monitors impact on developers and CI, tunes the configuration, and only then promotes it to shared quality profiles or quality gates.

## Why should you not enable a new rule project-wide immediately?

A rule is a defined check to recognize code patterns that may cause bugs, hurt maintainability, or create security risks. Rules can be built into the tool or custom-authored by the team. Regardless of origin, every rule relies on certain assumptions about language, frameworks, data flow, and code structure.

An unverified rule can suffer from the following problems:

- **Increased false positives:** the rule alerts on cases that are actually safe, forcing developers to waste time investigating and gradually ignore results.
- **Remaining false negatives:** the rule misses variants of the issue the team wants to detect, creating a false sense of security.
- **Overly broad matching scope:** a general pattern may apply to generated code, tests, or non-target modules.
- **Wrong version assumptions:** the rule misinterprets syntax, APIs, or framework behavior in the version the project uses.
- **Inappropriate severity:** alerts may be assigned too high or too low a severity, distorting prioritization.
- **High execution cost:** analysis may slow down noticeably, consume CI resources, or make pipelines unstable.
- **Unexpected interactions:** the new rule may produce alerts overlapping existing rules, alter ratings, or cause quality gates to fail en masse.
- **Unclear remediation guidance:** developers see an alert without understanding the cause or how to fix it safely.

Testing upfront helps the team find these issues while the blast radius is still small. The goal is not to prove the rule is perfect in every situation, but to clearly understand its detection capability, limitations, and cost before relying on it for quality control.

## Defining the rule's goal and contract

Before running trials, the team must write down clearly what the rule is intended to detect and which cases are considered valid. The more concrete the description, the easier it is to create test data, evaluate results, and decide whether to enable the rule.

A rule contract should state:

| Component | Question to answer |
|---|---|
| Target issue | Which bug pattern, risk, or structure needs to be detected? |
| Rationale | What impact does the issue have on functionality, security, or maintainability? |
| Applicable context | Which languages, frameworks, versions, modules, and file types are in scope? |
| Detection condition | Which characteristics cause the rule to raise an alert? |
| Valid cases | Which similar-looking yet safe cases must be ignored? |
| Severity | Which consequence and confidence basis determines the assigned severity? |
| Remediation | What must developers change, and is there a correct fix example? |
| Limitations | Which cases can the rule not detect, or where is manual review needed? |
| Cost | What is the expected analysis time and resource usage? |

For example, a rule detecting SQL queries built via string concatenation must clearly state whether it tracks untrusted data from input sources to execution sinks or merely looks for string concatenation operators inside SQL expressions. The two approaches have different precision. If the rule only matches concatenation syntax, it may alert on safely constructed constant strings while missing queries assembled through helpers or intermediate layers.

This contract forms the basis for writing tests and evaluating outcomes. If the team cannot state the detection condition and exclusion cases clearly, the rule is not ready for shared profiles.

## Preparing representative test datasets

Rules need to be tested against code snippets with known expected outcomes. A good dataset includes both cases that should be detected and cases that should not, while reflecting how real code is written in the repository.

### Positive cases: the rule must detect

A positive case is a code snippet containing the pattern the rule is designed to recognize. Each case should be paired with why it belongs to the rule's scope and what the expected alert is.

Example for a rule detecting unparameterized SQL queries:

```java
String sql = "SELECT id FROM customer WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

If `email` comes from untrusted data and is concatenated directly into the query, a data-flow analysis rule should detect the path from source to execution point. This case is a positive example for the test objective.

### Negative cases: the rule should not detect

A negative case is a code snippet with a similar form that is safe or out of scope. This data is vital for measuring false positives.

```java
String sql = "SELECT id FROM customer WHERE status = 'ACTIVE'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

The query string here is a constant, without concatenating input data. If the rule's goal is to detect untrusted input data entering SQL, an alert here could be a false positive. A rule that merely looks for `executeQuery` or the `+` operator without examining context can match too broadly.

### Edge cases and variants

Beyond obvious cases, create variants such as:

- Data passing through one or more intermediate methods before reaching the point of use.
- Data already validated, normalized, or constrained under a defined contract.
- The same API called in production code, test code, and generated code.
- Different syntax due to overloads, generics, lambdas, or annotations.
- Frameworks or libraries implementing custom wrappers.
- Code spanning multiple modules and differing dependency versions.
- Similar patterns that do not actually execute the behavior the rule cares about.

For complexity rules, test suites should include functions with few branches, functions right at the threshold, functions above the threshold, nested conditional expressions, and constructs counted differently across tools. For code-smell rules, include valid refactoring examples to ensure the rule does not force all code into one rigid style.

### Using both synthetic examples and real code

Small, isolated examples help test rule logic and make expected outcomes easy to verify. However, they cannot replace testing on real code. Real repositories have frameworks, helpers, naming conventions, and module layouts that synthetic examples rarely capture.

Combine:

1. **Small fixtures with deterministic outcomes:** each positive and negative case runnable automatically in the rule's tests.
2. **Representative corpus:** reviewed code sets across multiple in-scope modules, languages, or framework versions.
3. **Commit history:** earlier code revisions help show how the rule will affect backlog alerts.
4. **Recent PRs:** reveal whether the rule introduces noise in day-to-day changes.

Do not pick only a clean module or a few easy-to-analyze files and conclude the rule fits the entire project.

## Measuring detection quality with precision and recall

Once a dataset has human-verified ground-truth labels, the team can evaluate a rule's detection capability using precision and recall. These two metrics look from two complementary angles.

- **True positive (TP):** the rule detects a case that genuinely belongs to the target.
- **False positive (FP):** the rule alerts on a case that is not an issue needing detection.
- **False negative (FN):** a case genuinely belonging to the target that the rule misses.

Precision and recall are calculated as:

\[
\text{Precision} = \frac{TP}{TP + FP} \times 100\%
\]

\[
\text{Recall} = \frac{TP}{TP + FN} \times 100\%
\]

High precision means most alerts raised by the rule are genuine according to the labeled dataset. High recall means the rule finds most target cases in that dataset. A rule with high precision but low recall may miss many variants. A rule with high recall but low precision may generate too many irrelevant alerts.

For example, suppose a team tests a rule on 100 reviewed cases. The rule alerts on 30 cases: 27 genuinely belong to the target and 3 do not. The dataset has 36 target cases in total, so the rule missed 9 cases.

\[
\text{Precision} = \frac{27}{27 + 3} = 90\%
\]

\[
\text{Recall} = \frac{27}{27 + 9} = 75\%
\]

The rule has 90% precision and 75% recall on this test set. This shows most alerts are useful, yet one quarter of target cases were missed. The team needs to inspect the FN cases to decide whether to expand the rule or accept the documented limitation.

These percentages reflect only the chosen corpus and labeling method. If the corpus lacks sufficient variety or contains too many near-identical examples, numbers may look better than reality. In static analysis on large repositories, true negatives are often hard to count completely because not every unalerted line can be manually verified. Thus, precision and recall are typically estimated on curated test datasets rather than serving as absolute proof over all code.

### Do not optimize precision by making rules overly narrow

If a rule only detects one very specific syntax, false positives may drop while many dangerous variants are missed. Conversely, if a rule is broadened to match every vaguely similar case, irrelevant alerts may surge.

Teams must balance precision and recall based on the consequences of each issue class. For critical vulnerabilities, missing one case can carry severe impact; teams may accept a few extra alerts requiring manual review. For advisory code smells, low precision can make developers lose trust and ignore the rule. There is no universal precision/recall threshold for all rules.

## Testing rule correctness across multiple layers

A rule should be tested at the logic level, repository level, and workflow level. Each layer uncovers different kinds of problems.

### Testing rule logic

If the team authors custom rules or customizes rules supporting tests, write automated tests for each fixture. Verify not only whether an alert fires, but also the location, issue type, message, severity, and how the rule handles multiple alerts in the same file.

Tests should cover:

- Positive cases the rule must detect.
- Negative cases the rule must ignore.
- Boundary cases at thresholds or transition conditions.
- Regression cases for previously fixed false positives.
- Supported syntax or framework versions.

When modifying rule implementation or configuration, re-run the entire test suite to avoid fixing one case while breaking another.

### Replaying on a representative corpus

Run the rule on a copy or snapshot of the repository to observe alert counts and exact locations. Compare results against the current rule set to identify new alerts, overlapping alerts, and changes in analysis duration.

Choose a corpus covering key modules, production code, tests, generated code, and active frameworks. If a rule applies to only one module, the test scope can be narrower, but document why that module represents the target cases.

### Manual review of results

Do not look only at alert counts. Specialists should sample both alerted cases and unalerted cases to verify:

- Does the alert truly satisfy the rule's condition?
- Does the message accurately explain the issue and location?
- Were any safe cases mistakenly flagged?
- Were any target variants missed?
- Is the remediation guidance safe and architecturally appropriate?

When sampling, prioritize high-severity alerts, critical modules, new patterns, and case groups recently touched by the rule. Record reasons behind conclusions so they can be reused as fixtures.

### Measuring performance and stability

Run trials on the same environment and same commit multiple times when needed to measure variance. Record analysis duration, resource utilization if available, pipeline failure rates, and result reproducibility. A rule should not cause timeouts or make pipelines flakily pass and fail due to unstable conditions.

## Refining rules and profile configurations

When trial results fall short, pinpoint the root cause before editing. The problem may lie in rule logic, file scope, parameters, severity, framework recognition, or analyzer input data.

### Tuning applicability scope

You can constrain a rule by language, module, source root, or file type. However, scope must reflect real technical boundaries. Do not exclude an entire large directory just to cut down alerts if it still contains important production code.

### Tuning parameters

Some rules allow configuring thresholds, API lists, packages, or patterns. Parameter changes should have examples proving impact. For instance, if a complexity rule alerts on functions exceeding a threshold, the team should examine the distribution of complexity and function types in the project before choosing a value.

### Tuning severity

Severity should reflect consequence and finding confidence per tool definitions. If a rule is merely a maintainability recommendation, setting it to blocker can cause inappropriate gate blocks. If a rule detects an exploitable security weakness, too low a severity can leave the issue overlooked.

Do not use severity as a substitute for priority. An alert can retain its rule severity while the team schedules remediation differently depending on exposure and business impact.

### Refining messages and remediation guidance

Messages should state the specific issue, relevant location or expression, and why it matters. Remediation guidance must be clear enough for developers to fix without creating another bug. For complex rules, linking to internal docs or standard examples helps cut down triage time.

### Checking interactions with the existing profile

A quality profile is the set of rules and configurations applied to a language or scope. Before adding a new rule to a shared profile, check whether another rule already detects the same pattern, whether severities conflict, or whether multiple duplicate alerts fire on the same code snippet.

If two rules detect the same issue with different messages and classifications, the team must decide which to keep, whether to combine them, or how to adjust scopes. Profiles also need versioning or change history so before-and-after results remain explainable.

## Piloting in a small scope before broad deployment

After logic testing and corpus replay, roll out in stages. You can use report-only mode or a trial profile to observe impact without blocking merges yet.

### Stage 1: Offline trial

Run the rule on fixtures and repository snapshots. Confirm positive cases, negative cases, edge cases, estimated precision/recall, and execution duration. Fix obvious defects before moving to CI.

### Stage 2: Report-only on CI

Enable the rule in report-only mode for several representative repositories or modules. Results are saved for team inspection without failing the quality gate. This stage shows whether the rule works in a real build environment with full bytecode and dependencies, and whether developers understand the messages.

### Stage 3: Small-team pilot

Choose a team owning a suitable module or repository. Clearly communicate goals, trial duration, how to report false positives, and how to log issues. Gather feedback from people fixing the alerts directly: do they understand the rule, can they reproduce the issue, and is the remediation guidance sensible?

### Stage 4: Limited gate enforcement

Once the rule is stable, add conditions to the quality gate for new code or a small scope. Monitor blocked PR counts, failure reasons, resolution times, and requested exceptions. If the rule causes unwanted disruption, revert to report-only or the previous profile per the defined workflow.

### Stage 5: Broad expansion and monitoring

Expand to other modules or repositories after the pilot meets criteria. Document profile, rule version, scope, and effective date. Continue monitoring alert quality after expansion because new modules may use frameworks differently from the initial corpus.

```mermaid
flowchart TD
    A[Define rule goal and contract] --> B[Create positive, negative, and boundary fixtures]
    B --> C[Logic tests and corpus replay]
    C --> D{Trial criteria met?}
    D -->|No| E[Analyze FP, FN, scope, and performance]
    E --> B
    D -->|Yes| F[Report-only on CI]
    F --> G[Small-team pilot]
    G --> H{Impact acceptable?}
    H -->|No| E
    H -->|Yes| I[Limited gate enforcement]
    I --> J[Monitor and gradually expand]
```

## Criteria for deciding a rule is ready

Do not decide based solely on one percentage or alert count. Evaluate correctness, usefulness, operability, and impact on the development team together.

| Criterion | Required evidence | Signs of unreadiness |
|---|---|---|
| Accurate targeting | Positive cases detected properly | Misses basic committed patterns |
| Low false alerts | Negative cases and real alert samples reviewed | Many false positives or conclusions rely on guesswork |
| Key variant coverage | Corpus includes real frameworks, versions, and patterns | Works only on one narrow syntax |
| Appropriate severity | Level tied to consequence and confidence | Minor alerts set to blocking or high risks downgraded |
| Clear remediation | Developers understand and can apply fixes | Vague messages or fix guidance causes regressions |
| Stable performance | Duration and resources within CI limits | Timeouts, high variance, or flaky errors |
| Compatibility | Works with supported language and framework versions | Mis-parses syntax or fails on missing modules |
| Clear ownership | Someone maintains the rule, profile, and handles feedback | Nobody accountable when the rule errs or needs updates |
| Rollout plan | Has report-only, pilot, monitoring, and rollback plan | Enabled everywhere at once without trial data |

Acceptance thresholds should be set before the pilot and match the rule category. For instance, security rules may prioritize high recall and accept some hotspots needing review; style or maintainability rules need high enough precision not to create noise in every PR. Teams should record why a threshold was chosen rather than applying one uniform ratio to all rules.

## Monitoring impact after enabling the rule

Verification does not end after rollout. A rule can lose accuracy when frameworks upgrade, codebases evolve, or teams adopt new patterns.

Metrics to monitor include:

- **Alert volume over time:** separate new alerts, backlog alerts, and reopened alerts.
- **Confirmed false-positive rate:** indicates whether the rule is generating noise.
- **Confirmed true-issue rate:** reflects how useful alerts remain after triage.
- **Blocked PR count:** checks whether the rule causes unusual disruption or mass gate failures.
- **Triage and remediation time:** measures the cost the rule imposes on developers and reviewers.
- **CI analysis duration:** determines whether the rule noticeably slows down pipelines.
- **Exception count:** spots modules or patterns repeatedly exempted to find shared root causes.
- **Developer feedback:** records confusing messages, missing fix steps, or real cases mishandled by the rule.

When false positives rise, analyze by rule, module, framework version, and file type to locate the root cause. Do not turn off a rule project-wide as soon as one team hits a special case. You may need to fix logic, adjust scope, or create a narrow justified exception.

## Managing exceptions during the pilot phase

During a pilot, valid cases may surface that the rule cannot recognize yet. Teams need a tracking workflow to prevent temporary exceptions from turning into uncontrolled configuration.

An exception should contain:

- ID or link to the issue and code location.
- Related rule and profile version.
- Technical reason why the alert does not apply in that context.
- Verification evidence, such as a data contract or control at another layer.
- Narrowest possible exclusion scope.
- Approver and owner.
- Time or condition for re-review.

If determined to be a false positive, document evidence and use the tool's specific issue-handling status if available. If the issue is real yet deferred, log it as accepted risk or won't fix under the appropriate workflow. Never use the false-positive label just to pass a quality gate without verification.

## Safe profile rollout and rollback

Before expanding a rule, save the current profile configuration, rule version, parameters, severity, scope, and active quality gate. This lets the team identify which change caused an impact and restore the previous configuration if needed.

When rolling out:

1. Change the profile through the configuration review process.
2. Document the new rule, reason, scope, and whether it is report-only or gate-enforced.
3. Notify module owners and PR reviewers.
4. Monitor results during the agreed pilot period.
5. Expand only after acceptance criteria are met.

When needing to roll back:

1. Identify the impact triggering rollback, such as widespread false positives, analyzer crashes, or CI runtime exceeding limits.
2. Restore the saved profile version or parameters, or switch the rule back to report-only if supported.
3. Re-run several representative PRs to verify the pipeline operates normally.
4. Record the root cause, affected scope, and missing test data to add.
5. Attempt re-rollout only after the rule is fixed and test suites are updated.

Rolling back configuration does not erase issue history or previously recorded decisions. Keep that data to explain why the rule was disabled and avoid repeating the same rollout mistake.

## Example: testing a rule detecting unsafe path-handling APIs

A team wants to add a rule detecting the use of input data to construct file paths. The goal is to catch cases where users could supply paths escaping the permitted directory.

The team starts by identifying data sources, file manipulation APIs, and path-checking conditions. The fixture set includes:

- Positive case: path from a request used directly to open a file.
- Negative case: filename chosen from a fixed list controlled by the application.
- Boundary case: data passing through a helper, normalized, or checked against the root directory before use.
- Framework case: paths built by internal abstractions and library wrappers.

Logic tests confirm the rule finds the positive case and ignores the negative case. Next, the team replays the rule on modules handling file uploads, downloads, and imports. Manual review of alerts shows some cases were already validated via an allowlist, yet the rule did not understand the internal helper. The team updates the helper recognition model and adds regression fixtures.

Running report-only on CI, the team logs alert counts, false positives, analysis time, and developer feedback. After the pilot, the rule is enabled for new code in the upload module first, with clear review guidelines. Once results stabilize, the team expands to other modules. Whenever frameworks or helpers change, test suites and the corpus must be updated before altering the rule.

This example shows a security rule needs to understand data sources, usage sinks, and protective controls in context. Finding a single sensitive API call alone is rarely enough to conclude a vulnerability exists.

## Mistakes to avoid

- **Enabling a rule directly across the entire profile:** lacks data on false positives, performance, and gate impact.
- **Testing only positive cases:** shows the rule catches target examples without revealing how often it misfires.
- **Testing only on tiny fixtures:** overlooks real frameworks, modules, and repository patterns.
- **Using alert count as the sole metric:** many alerts do not mean a good rule; few alerts do not mean an accurate rule.
- **Ignoring false negatives:** misses important variants while concluding the rule passes simply because trivial positive cases were caught.
- **Tweaking severity to reduce gate failures:** changing severity does not fix a flawed rule condition.
- **Excluding broad directories:** hides both valid code and real bugs instead of fixing detection conditions.
- **Not recording profile versions:** makes it hard to reproduce why results shifted between runs.
- **Having no rule owner:** developer feedback goes unaddressed and the rule becomes stale.
- **Having no rollback plan:** when a rule causes disruption, the team lacks a safe recovery path.

## Checklist before broad rule rollout

- [ ] Rule goal, scope, assumptions, and limitations are clearly described.
- [ ] Positive, negative, boundary, and regression fixtures exist.
- [ ] Rule has been run on a representative corpus and critical modules.
- [ ] Alerted and unalerted samples have been manually reviewed.
- [ ] Precision/recall estimated on a suitably labeled dataset where possible.
- [ ] Severity, messages, and remediation guidance fit the issue's nature.
- [ ] Compatible with the project's language, framework, and build versions.
- [ ] Analysis duration and CI stability stay within acceptable bounds.
- [ ] Interactions with existing rules, profiles, and quality gates have been checked.
- [ ] Report-only phase, pilot, expansion criteria, and rollback plan exist.
- [ ] Owner, false-positive intake workflow, and review schedule exist.
- [ ] Profile version and rollout decision are documented.

## Conclusion

New rules must be evaluated with labeled test data, a representative corpus, and feedback from real development workflows. Positive cases show whether the rule catches target issues; negative cases uncover false positives; variants and manual reviews expose false negatives. Precision, recall, severity, performance, and CI impact provide complementary perspectives. Once a rule passes logic tests, replay, report-only, and pilot stages, teams can gradually expand it through quality profiles and quality gates while maintaining configuration versions, ownership, and rollback plans for long-term trust.
