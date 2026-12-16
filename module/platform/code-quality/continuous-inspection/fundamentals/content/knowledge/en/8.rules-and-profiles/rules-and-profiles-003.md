# Distinguishing Quality Profiles and Quality Gates

## 1. Why distinguish these two concepts?

In a continuous code quality inspection workflow, code analysis tools need to answer two different questions:

1. **What should be checked and how should issues be detected?**
2. **What kind of analysis results are considered acceptable by the team?**

The first question is primarily addressed by the **quality profile**. A quality profile defines which rules are activated for a language or code scope, along with the parameters and classifications supported by the tool.

The second question is addressed by the **quality gate**. A quality gate sets conditions on the analysis results, such as the number of new bugs, new-code coverage percentage, or maximum duplication level. The system evaluates measures against configured conditions to produce a pass or fail status.

The two components are related but do not replace each other. The quality profile decides which issues the tool looks for and classifies; the quality gate decides whether the results satisfy quality policy. A profile can generate many findings while the gate still passes if the gate conditions are satisfied. Conversely, a gate can fail due to low coverage even when no rule reports an issue.

Understanding both concepts properly helps teams configure analysis consistently, set reasonable thresholds, and explain why a pull request (PR) is blocked or accepted.

## 2. Related components in an analysis run

Before comparing, it helps to distinguish several terms commonly appearing in reports:

- **Rule:** a specific inspection rule describing a code pattern or behavior to detect. Examples: unused variable, improper exception handling, or untrusted data concatenated directly into a query.
- **Quality profile:** the set of rules selected and configured for a language or code scope.
- **Issue/finding:** a problem detected by the tool when applying rules to source code.
- **Measure:** a numeric metric computed from analysis or test data, such as coverage, duplication, complexity, or issue counts by type.
- **Quality gate:** a set of conditions used to evaluate measures and analysis results.
- **Analysis result:** the output of an analysis run tied to a project, branch, commit, or PR.

The processing chain can be pictured as follows:

~~~text
Source code + build/test data
            |
            v
     Quality profile
       (active rules)
            |
            v
       Code analysis
            |
       +----+-----+
       |          |
       v          v
    Issues     Measures
       |          |
       +----+-----+
            |
            v
       Quality gate
      (conditions)
            |
            v
     Passed / Failed
~~~

The quality profile influences the set of findings generated. The quality gate reads findings and measures provided by the platform, then evaluates them against policy. Implementation details may vary across products, but the distinction in purpose remains the same.

## 3. What is a quality profile?

A quality profile is a configuration specifying the rules applied when analyzing code belonging to a certain language or scope. Profiles help teams standardize issue detection across members and CI runs.

A profile typically contains:

- List of enabled rules.
- Language or code type the profile applies to.
- Parameters for each rule if the rule supports configuration.
- Severity or issue type according to the tool's classification.
- Inheritance or parent profile info if supported by the platform.
- Version, last updated timestamp, and responsible maintainer.

For example, a team can use a Java profile with rules detecting logic bugs, code smells, and security issues. Another JavaScript profile can have its own rule set suited to that language's ecosystem and conventions.

### 3.1. Activating and configuring rules

A rule may exist in the tool's rule library without being activated in a project's profile. When a rule is inactive, the tool usually does not generate issues for that rule in the corresponding analysis run.

When activating a rule, the team needs to understand:

- Which pattern does the rule detect, and does it apply to the language version in use?
- Which parameters does the rule have, such as maximum branch count or length limit?
- Which issue type does the rule generate, and what is its default severity?
- Does the rule support the frameworks or libraries the project uses?
- Does the rule produce many false alerts in the current code structure?

Do not enable a rule just because its name sounds useful. Read its description, examples, limitations, and remediation guidance to determine whether the rule fits the team's goals.

### 3.2. Profiles by language and project

A repository may contain multiple languages. Therefore, platforms typically allow assigning profiles by language, project, or an equivalent selection mechanism.

Examples:

| Code scope | Applicable profile |
|---|---|
| Java backend | Java service profile |
| TypeScript frontend | TypeScript application profile |
| Python script | Python automation profile |
| IaC or configuration | Specialized profile if supported by the tool |

Profile names and assignment mechanisms depend on the product. Teams need to confirm analyzed files received the intended profile, especially when a project has multiple modules or inherited configurations.

### 3.3. Rule severity is not quality gate status

A rule can assign a severity to an issue, such as blocker, critical, major, or minor. Severity helps readers understand the importance of each finding under the tool's model.

Issue severity does not automatically determine the gate. The quality gate is only affected when there is a corresponding condition, such as new blockers must equal 0 or the security rating must meet a set threshold.

A high-severity issue can appear in the report without failing the gate if the gate does not check a related condition. That does not mean the issue should be ignored; it shows that gate policy and issue-handling policy must be considered together.

## 4. What is a quality gate?

A quality gate is a set of conditions evaluating analysis results against thresholds set by the team or organization. A gate translates quality objectives into checks that can be verified automatically in CI or PRs.

A gate may include conditions such as:

- No new blocker or critical issues.
- New bug count does not exceed an allowed threshold.
- New-code coverage meets at least a given percentage.
- New-code duplication does not exceed a given percentage.
- Reliability, security, or maintainability rating meets the required level.
- Number of new security vulnerabilities or high-risk findings equals 0.

Not every product supports all of these conditions. Use the measures and comparators actually provided by the platform.

### 4.1. What makes up a gate condition?

A condition usually has three parts:

1. **Measure:** the metric being checked, e.g., new-code coverage.
2. **Comparator:** the comparison operator, e.g., greater than or equal to, less than or equal to, equal to 0.
3. **Threshold:** the value to meet, e.g., minimum 80% coverage.

Illustrative examples:

| Measure | Comparator | Threshold | Meaning |
|---|---|---:|---|
| Coverage on new code | >= | 80% | New code needs to be tested at the chosen level |
| Duplicated lines on new code | <= | 3% | Limit new code duplication |
| New blocker issues | = | 0 | Do not accept new blockers |
| New critical vulnerabilities | = | 0 | Do not accept new critical vulnerabilities |

These numbers are examples only. Actual thresholds should be based on product goals, baseline, testability, and risk level.

### 4.2. Gates can evaluate new code and overall code

Some platforms allow setting conditions on:

- **New code:** new or changed code according to the baseline definition.
- **Overall code:** all code within the analysis scope.

Gates on new code help PRs avoid introducing additional quality debt while the team gradually improves legacy code. Gates on overall code can be useful for new projects or critical components that already have a stable baseline.

Understand how the platform determines new code: by date, by version, by target branch, by commit, or by another reference point. If the baseline is wrong, the gate may misclassify old findings as new or miss actual changes.

### 4.3. What do gate passed and gate failed mean?

- **Passed:** all applicable gate conditions passed on the evaluated analysis result.
- **Failed:** at least one gate condition was not met.
- **No gate / not evaluated:** no gate is configured, it does not apply to the analysis type, or results are unavailable for evaluation; handle according to CI policy.

Gate passed does not prove the code has no bugs. It only proves the configured conditions were met. Gate failed also does not necessarily mean the scanner errored; the analysis may have succeeded and found results failing the thresholds.

## 5. Comparing quality profiles and quality gates

| Criterion | Quality profile | Quality gate |
|---|---|---|
| Goal | Define what needs to be checked | Define which results are acceptable |
| Question | Which rules will run? | Do measures meet thresholds? |
| Main inputs | Rules, parameters, language, scope | Issues, measures, and baseline |
| Output | Active rule set and detected issues | Passed, failed, or unevaluated status |
| When it acts | During rule analysis | After required results and measures are available |
| Maintainer | Engineering team, coding-standards owner | Engineering team and quality-policy owner |
| Common changes | Enable/disable rules, adjust parameters, update profile | Change measures, comparators, thresholds, or scope |
| Example | Enable SQL injection detection rule | Reject new high-severity vulnerabilities |

A brief way to remember:

- Profile decides **what is detected**.
- Gate decides **whether results satisfy policy**.

## 6. How do the two components work together in CI?

A common workflow:

~~~mermaid
flowchart TD
    A[Commit or pull request] --> B[CI builds and runs tests]
    B --> C[Scanner analyzes source and data]
    C --> D[Apply quality profile]
    D --> E[Generate issues and measures]
    E --> F[Server stores analysis results]
    F --> G[Evaluate quality gate]
    G --> H{All conditions met?}
    H -->|Yes| I[Quality gate passed]
    H -->|No| J[Quality gate failed]
    I --> K[CI proceeds per policy]
    J --> L[CI reports unmet conditions]
~~~

Detailed ordering may differ if the scanner performs part of the work on the client and the server processes asynchronously. Even so, gate decisions must be based on the results of the exact analysis run and commit.

### 6.1. Example: a PR has an issue yet the gate still passes

Suppose the Java profile enables a rule detecting a major-level code smell. A PR introduces one new issue under that rule. The current gate only requires:

- No new blockers.
- At least 80% new-code coverage.
- No more than 3% new-code duplication.

If the major issue violates no gate condition and the remaining measures pass, the gate can pass. The team should still review and handle the major issue according to workflow, since a gate does not necessarily govern every issue.

### 6.2. Example: the gate fails even with no new issues

Suppose a PR introduces no new bugs or vulnerabilities, yet new-code coverage is only 62% while the gate requires at least 80%. The gate will fail because the coverage condition is unmet.

This shows a gate can inspect measures other than issues. A quality profile cannot replace a gate because enabling more rules does not automatically raise or lower coverage.

## 7. Profile changes can alter gate results

Profiles and gates are separate in purpose but connected through analysis data.

When a team enables additional rules or changes parameters, the next analysis may produce more or fewer issues. If the gate checks issue counts, ratings, or related finding types, gate status can change even when source code does not change.

For example:

- Before enabling a new rule, the scanner reported no issues for that rule and the gate passed.
- The team enabled a new security rule.
- The next analysis run detected a vulnerability.
- Because the gate rejects new vulnerabilities, it switched to failed.

Changing the gate can also flip passed/failed status without editing source or profile. For instance, raising the coverage threshold from 70% to 80% causes a 75% result to go from passing to failing.

Therefore, when comparing results between two runs, record the commit, scanner version, profile, active rules, gate, and baseline. Looking only at gate status can cause teams to mistake policy changes for code quality changes.

## 8. Designing an appropriate quality profile

A useful profile needs to be strict enough to catch important issues and well-suited enough for the team to act on alerts.

### 8.1. Select rules by goal and risk

Rules can be grouped by:

- Correctness: logic bugs and unintended behavior.
- Reliability: code patterns that may cause failures or instability.
- Security: weaknesses that may create vulnerabilities.
- Maintainability: code smells, hard-to-understand or hard-to-change structures.
- Convention/style: naming conventions, formatting, and coding style.

Not all rules need the same priority. Teams should prioritize rules directly tied to product risks, languages, frameworks, and operational processes.

### 8.2. Start from a standard profile and customize under control

If the platform provides a default or recommended profile, teams can use it as a starting point. Then:

1. Review the list of active rules.
2. Identify missing critical rules.
3. Inspect noisy or unsuitable rules.
4. Tune parameters to internal standards.
5. Pilot on a representative branch or code set.
6. Assess finding volume and handling capacity.
7. Publish the profile version and effective date.

Do not change many rules at once without recording the reason, as it becomes hard to determine which change altered the results.

### 8.3. Avoid overly loose or overly strict profiles

An overly loose profile may miss issues the team needs to catch. An overly strict profile can produce too many false alerts or low-value alerts, wasting team time and eroding trust in the scanner.

Monitor:

- Rate of confirmed findings.
- False positives per rule.
- Triage and remediation time.
- Real issue types that the profile failed to detect.
- Impact of new rules on CI runtime and review volume.

When a rule creates noise, review the context, parameters, or tool support before removing it broadly.

## 9. Designing an enforceable quality gate

A gate should turn quality objectives into clear, measurable, and explainable conditions.

### 9.1. Set conditions on new code

For repositories with existing technical debt, gates on new code usually help teams improve incrementally without blocking every PR over historical issues.

Illustrative examples:

- No new blockers or critical vulnerabilities.
- New-code coverage meets the threshold agreed upon by the team.
- New-code duplication stays below the limit.
- No increase in specific identified issue categories.

Conditions must tie to measures the tool can compute. If you want to control a risk for which the tool provides no corresponding measure, add another check step or appropriate review process.

### 9.2. Choose thresholds based on data

Do not copy thresholds from another project without considering the baseline and current capability. You can follow this sequence:

1. Measure the baseline on the main branch.
2. Inspect distributions of coverage, duplication, and issues on recent PRs.
3. Choose thresholds linked to quality goals.
4. Run a pilot and observe gate failure counts and causes.
5. Adjust when evidence shows a threshold is too loose or unfeasible.
6. Document the reason and timestamp of changes.

A gate that is too strict from the start may push teams to bypass checks. A gate that is too loose may create an illusion of control without preventing key risks.

### 9.3. Do not use one gate to represent all aspects of quality

High coverage does not prove code is secure. Low duplication does not prove good design. Zero bug findings does not prove every business flow is correct.

A gate should combine appropriate measures and be complemented by testing, reviews, SAST, SCA, secret scanning, and operational checks according to risk level. Avoid turning a single number into a target that causes teams to optimize the metric instead of improving the product.

## 10. Governing changes to profiles and gates

Both profiles and gates are configurations affecting CI decisions. Changing them requires clear ownership and history.

### 10.1. Governing quality profiles

Record:

- Profile name, language, and applicability scope.
- Rules enabled/disabled and rationale.
- Customized parameters.
- Modified severity or classification if supported by the tool.
- Approver, maintainer, and effective date.
- Expected impact on findings and analysis duration.

When upgrading the analyzer or syncing default profiles, review new rules, deprecated rules, and behavior changes in existing rules. Pilot on representative code before broad rollout.

### 10.2. Governing quality gates

Record:

- Measure being checked.
- Comparator and threshold.
- New-code or overall-code scope.
- Baseline or new-code definition.
- Reason for choosing the threshold and risk objective.
- Owner, approver, and effective time.
- How to handle missing measures or unevaluated gates.

If a gate is modified, test the impact on several known analysis results. This helps predict which PRs will flip status and avoids unexpected CI disruptions.

### 10.3. Track configurations as part of engineering workflow

If the platform supports exporting or version-controlling configurations, store profiles and gates under change management. If configurations can only be edited in an admin UI, maintain change documentation and periodically audit the actual configuration.

Do not let someone change a rule or threshold without notifying teams that depend on CI results. Configuration changes can fail a pipeline on an unchanged commit.

## 11. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Profile passed means the project meets quality standards | A profile is a set of rules; gate status evaluates configured quality conditions |
| The gate decides which rules run | The profile decides active rules; the gate evaluates post-analysis results |
| Enabling more rules always makes the gate stricter | New rules may create more findings, but the gate only changes if related conditions are violated |
| Gate passed means there are no bugs | The gate only checks the configured measures and thresholds |
| Gate failed means the scanner crashed | Analysis may have succeeded while results failed the conditions |
| High-severity issues always fail the gate | Only when the gate has a matching condition or another policy blocks that issue |
| High coverage proves good tests | Coverage measures executed code; it does not by itself prove assertions and test scenarios are high quality |
| Changing thresholds does not affect old results | The same measure may pass or fail depending on the threshold and how the platform re-evaluates |

## 12. Comprehensive example: setting up a profile and gate for a service

Suppose a team develops a Java service with an API receiving customer data and a TypeScript frontend.

### Step 1: Select profiles

- Assign the Java profile to the backend.
- Assign the TypeScript profile to the frontend.
- Enable key rules for correctness, security, and maintainability.
- Check rules against the frameworks in use and tune parameters when necessary.

### Step 2: Analyze and read findings

The scanner runs on PRs, applies the corresponding profiles, and generates issues. The team reviews new findings, triages false positives, and identifies issues to fix.

### Step 3: Set the gate

The team configures a gate on new code, for example:

| Condition | Illustrative threshold |
|---|---:|
| New blocker issues | 0 |
| New critical vulnerabilities | 0 |
| New-code coverage | >= 80% |
| New-code duplication | <= 3% |

Thresholds must be confirmed against the team's baseline and policy.

### Step 4: Interpret PR results

Suppose a PR has one major code smell, 86% coverage, 2% duplication, and no new blockers or critical vulnerabilities. The gate can pass because all conditions are met. The code smell is still displayed so reviewers decide how to handle it per policy.

If another PR has 65% coverage while all other conditions pass, the gate will fail because coverage is below the threshold. The team needs to add appropriate tests or re-examine the threshold's reasonableness if evidence shows the gate is measuring the wrong target.

This example demonstrates how profiles and gates collaborate: the profile generates findings, while the gate applies conditions to the results to make consistent decisions.

## 13. Workflow when a gate fails

When CI reports a failed gate, do not just look at the overall status. Open the list of failing conditions and handle each type:

1. Confirm the analysis belongs to the right commit and PR.
2. Inspect which gate condition failed and what the current measure is.
3. If the condition is issue-based, open the corresponding findings and check rule, location, severity, and confidence.
4. If the condition is coverage- or duplication-based, inspect the detailed report and new-code scope.
5. Determine whether the root cause lies in code, tests, profile, baseline, or gate configuration.
6. Fix the code or tests; if configuration is unsuitable, propose a justified change with an approver.
7. Re-run the pipeline and confirm the results on the new commit.
8. Record an exception if the risk is accepted under policy.

If a gate fails because an issue was generated after a profile change, verify whether the profile change was intentional and properly scoped. If a gate fails because a threshold was just raised, confirm the team was notified and prepared for that change.

## 14. Checklist for setup and usage

### Quality profile

- [ ] Correct language and applicability scope identified.
- [ ] Descriptions and goals of active rules read.
- [ ] Parameters and severities configured to internal standards if needed.
- [ ] False positives and finding-handling capacity evaluated.
- [ ] Profile owner and change history established.
- [ ] Impact checked when upgrading the scanner or rule set.

### Quality gate

- [ ] Conditions tied to meaningful measures supported by the tool.
- [ ] Comparators and thresholds clear.
- [ ] Determined whether the gate applies to new code or overall code.
- [ ] Baseline and new-code definition verified.
- [ ] Thresholds grounded in data and risk objectives.
- [ ] Handling defined for missing measures or unevaluated gates.
- [ ] Gate owner and change history established.

### When operating CI/PR

- [ ] Results belong to the right commit, branch, and PR.
- [ ] Analysis task completion distinguished from quality gate passed.
- [ ] Individual failed conditions read instead of only overall status.
- [ ] Issues outside gate scope not ignored simply because the gate passed.
- [ ] All exceptions include rationale, approver, and expiration date.
- [ ] Analysis re-run after fixes to verify.

## 15. Conclusion

Quality profiles and quality gates are two complementary configurations in continuous inspection. Profiles specify which rules are applied to detect issues in code. Gates specify the conditions analysis results must satisfy before CI or the team accepts a change.

A sound workflow manages profiles as the standard for issue detection and manages gates as the policy for result acceptance. When both are clearly configured, have owners, and are reviewed based on evidence, teams can deliver consistent feedback across commits, PRs, and CI, track new-code quality, and improve the system over time.
