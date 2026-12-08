# Defining Mandatory Levels and Handling Warnings

Static testing helps detect issues in source code, configurations, dependencies, and design documents without executing the full application. Activities such as code review, static analysis, type checking, security scanning, secret scanning, and infrastructure configuration verification can catch defects early in the development workflow.

However, if every finding is treated as critical and blocks every change, the process slows down, generates low-value alerts, and drives teams to bypass tooling. Conversely, if all results are merely logged for reference, high-impact defects may slip through unaddressed.

Therefore, the testing strategy must clearly define which level is mandatory, which findings fail the pipeline, which warnings require resolution within a deadline, and which cases may be exempted. Decisions must be based on product risk, tool confidence, severity, exploitability, and fix cost.

A sound policy helps teams share a consistent understanding of static testing results: which conditions must pass before merging code, what must be fixed before release, who can approve exceptions, and what evidence must be retained.

## 1. What Are Static Testing and Warnings?

Static testing is the activity of evaluating a product or development artifacts without executing the software under normal usage. It can be performed manually or with tools.

Common forms include:

- **Requirements and design review:** finding contradictions, missing conditions, unclear rules, or architectural risks before implementation.
- **Source code review:** checking correctness, readability, design, error handling, and potential issues.
- **Static source code analysis:** analyzing structure and data flow to detect programming errors, dangerous code patterns, or rule violations.
- **Type checking and compilation:** catching incompatible data types, invalid references, or structural errors before execution.
- **Linting and convention checks:** detecting inconsistent code patterns, suspicious constructs, or violations of agreed conventions.
- **Source code security scanning:** finding weaknesses such as unvalidated input data, insecure configurations, or secrets hard-coded in source code.
- **Dependency scanning:** identifying libraries with known vulnerabilities or licenses requiring review.
- **Configuration and infrastructure-as-code checks:** finding overly broad permissions, insecure network settings, or misdeclared resources.

Tools typically emit one or more findings. Depending on the product, a finding may be called an issue, finding, violation, or warning. In this lesson, "warning" (or alert) is used as a general term for results requiring review; some warnings may be real defects, some latent risks, and some not applicable in a specific context.

### Distinguishing warnings, defects, and policy violations

- **Warning:** a signal from a tool or reviewer indicating something needs attention.
- **Actual defect:** verified incorrect behavior or state.
- **Policy violation:** a failure to meet a quality or security rule set by the organization.
- **False positive:** a warning that does not reflect an actual issue in the context under review.
- **Accepted risk:** a real or uneliminated issue accepted by an authorized person within a defined scope and timeframe.

Do not automatically treat every warning as an actual defect. Nor should an un-reproduced warning be treated as harmless. Classify and verify before deciding to block, fix, monitor, or exempt.

## 2. Defining Mandatory Static Testing Levels

Mandatory levels are the set of checks and thresholds a change must satisfy before merging or releasing. These levels must be clear enough to automate, enforce consistently, and explain when exceptions occur.

No single level fits every system. An internal library, a payment-processing service, and a system storing sensitive data may need different policies. Still, the organization should establish a shared minimum baseline to prevent teams from picking arbitrary quality levels.

### Starting from risk and consequences

When defining mandatory levels, consider:

- Types of data processed: public data, internal data, personal data, or sensitive data.
- Impact of failure: service outage, data loss, financial damage, information exposure, or compliance breach.
- Exposure level: whether the component is accessible from the Internet, shared across multiple systems, or narrowly scoped.
- Role of the component: shared library, authentication service, payments, storage, or auxiliary feature.
- Detectability and recoverability: whether defects can be detected quickly, rolled back, or safely remediated in data.
- Contractual, legal, security, and internal standard requirements.
- Tool maturity and the team's capacity to handle results.

A component with access to sensitive data needs stricter security checks than a static content page. A shared library may need stricter compatibility and dependency checks because a single defect can propagate to many services.

### Establishing a shared minimum baseline

The minimum baseline should consist of low-cost, fast-feedback checks with stable value across most changes. Examples:

- Code must compile or pass appropriate syntax checks.
- Type checking and core lint rules must pass.
- No secrets such as passwords, private keys, or tokens committed to the repository.
- No dependencies with verified critical vulnerabilities added without a handling decision.
- Mandatory repository and CI workflow checks must complete.
- Changes must be reviewed under branch-protection rules or equivalent processes.

This baseline should be enforced automatically on all relevant changes. If an exception occurs, it must be recorded through the proper process rather than silently bypassed.

### Adding requirements by risk level

Three reference levels can be used:

| Level | System or component characteristics | Suggested additional checks |
|---|---|---|
| Basic | Low-sensitivity features, small blast radius, easy rollback | Core lint, data types, code review, secret and dependency checks |
| Enhanced | Contains critical data, integrates multiple services, or significantly impacts users | Deeper static analysis, configuration checks, security scanning, and selective dependency review |
| Strict | Handles sensitive data, authentication, authorization, payments, or high-consequence functions | Mandatory security rules, specialized reviews, strict infrastructure and dependency checks, approved exception management |

Level names and check lists must be tailored to the organization. Do not apply the strict level merely because a component is labeled important; specify which exact risks make additional checks necessary.

### Clearly defining blocking points

A mandatory check must answer:

- At which stage does the check run: local machine, pull request, continuous integration, or pre-release?
- What are the pass and fail conditions?
- Which findings fail the pipeline?
- Who receives notifications and owns the fix?
- Are exemptions allowed, who approves them, and for how long?
- If the tool is unavailable, what is the fallback procedure?

Stating only "static analysis must run" leaves the policy ambiguous. Specify which rules block, what thresholds are allowed, and how unclassifiable automated results are handled.

## 3. Classifying Finding Severity

Severity describes the potential consequence if the issue is real and occurs. Levels must be defined consistently so teams do not interpret the same type of finding arbitrarily.

A four-level scale can be used:

| Level | Meaning | Examples |
|---|---|---|
| Critical | Could cause a major security breach, severe data loss, or render core systems inoperable | Exposed admin secrets; remote code execution vulnerability in an exposed service |
| High | Could heavily impact data, access permissions, transactions, or availability | Missing authorization check on a sensitive API; critical vulnerability in an active component |
| Medium | Could create notable defects or risks under specific conditions, with more limited scope or exploitability | Loose input handling on a low-exposure flow; configuration potentially exposing limited info |
| Low | Minor impact, hard to exploit, or primarily affects maintainability | Hard-to-read code pattern, type warning outside critical execution paths |

Level names may differ across tools. The organization must map levels from multiple sources into a unified classification.

### Do not equate severity with priority

Severity refers to the consequence if an issue occurs. Priority refers to the order of resolution in the current context. A critical finding in undeployed or unreachable code may need contextual verification before deciding. A medium finding in a widely accessed and frequently changed component may need early resolution.

When prioritizing, combine:

- Severity.
- Likelihood of exploitation or occurrence.
- Component exposure level.
- Detectability and mitigation options.
- Availability of patches or workarounds.
- Blast radius of the change if fixed immediately.

Do not downgrade severity simply because fixing the defect is hard or time-consuming. If it cannot be fixed immediately, record the risk and request an appropriate exception decision.

## 4. Assessing Confidence and Certainty of Warnings

Two warnings of equal severity do not necessarily carry equal confidence. One warning may pinpoint a dangerous data flow reaching a sensitive sink; another may come from a generic code pattern where the tool lacks full context.

Consider:

- Does the tool accurately support the language, framework, and version in use?
- Was the rule triggered in the right context or purely on a syntax pattern?
- Can the problematic data path or condition actually occur?
- Is the dependency used in production or only present in development tooling?
- Is the affected version within the deployment scope?
- Does the tool provide evidence such as source location, data path, or library version?
- Has the warning been verified previously, or does it frequently produce false positives?

Certainty levels can also be recorded:

| Certainty | Interpretation | Suggested handling |
|---|---|---|
| High | Specific path or concrete evidence supports the finding | Verify quickly and apply policy by severity |
| Medium | Plausible signal but requires context inspection | Further analysis, configuration check, or appropriate reproduction |
| Low | Finding based on generic pattern or lacking information | Triage to determine applicability; do not auto-dismiss if potential consequence is high |

Low certainty does not mean low risk. If a finding could cause severe consequences, verify it with appropriate priority instead of dismissing it simply because the tool lacked complete evidence.

## 5. Defining Which Warnings Block the Workflow

Not every warning should block the pipeline. Policies must distinguish findings violating mandatory thresholds from improvement recommendations.

A reference model:

| Finding type | Default handling in pull request | Follow-up |
|---|---|---|
| Mandatory compile, type, or syntax errors | Block | Fix before merging |
| Verified real secret in code | Block and remediate secret | Revoke or rotate secret, check history |
| Applicable critical vulnerability | Block or require emergency approval per policy | Update, remove, or mitigate risk |
| High vulnerability | Block per agreed threshold or set very short deadline | Track until closed |
| Medium warning | Typically does not block all changes; create owned work item | Resolve by deadline and exposure level |
| Low maintainability warning | Do not block unless violating a specific rule | Add to backlog or fix when touching related area |
| Unclear or potentially false warning | Route to triage | Verify and record decision |

This table is illustrative. Actual policy must rely on risk, compliance requirements, and tool confidence. A medium warning can become a blocking condition if it violates a mandatory rule on a sensitive component. A high warning may require an emergency workflow if the system is actively being exploited.

### Avoid setting thresholds purely by count

A rule stating "no more than ten warnings allowed" does not clearly represent risk. One critical warning cannot be offset by hundreds of low warnings. Conversely, hundreds of old warnings can obscure new findings.

Use conditions based on severity and context, for example:

- Zero unresolved or unapproved new Critical findings.
- Zero new High findings within deployment scope without a decision.
- Mandatory checks must execute successfully.
- Medium findings have owners and resolution deadlines.
- Low findings are logged or addressed alongside related changes.

## 6. Handling Warnings Through a Unified Process

A warning-handling workflow should take results from tool detection through to closure, exemption, or risk acceptance.

### Step 1: Intake and normalization

Collect finding ID, tool, rule, location, version, severity, certainty, and evidence. If multiple tools report the same issue, link them to avoid duplicate work items.

### Step 2: Deduplication and scoping

Determine whether the finding is pre-existing or new, and which branches, environments, and versions it affects. Check whether the code or dependency is actually deployed and used.

### Step 3: Triage and verification

Someone with domain expertise reviews whether the warning applies, possible paths, and consequences. Triage outcomes can be:

- Real issue requiring a fix.
- Real issue with temporary mitigation.
- Warning not applicable in this context.
- False positive due to tool limitations.
- Insufficient evidence, requiring further investigation.

Do not mark false positive solely because the defect has not been reproduced. State technical rationale and supporting evidence.

### Step 4: Choosing an action

Depending on results, the team may:

- Fix code or configuration.
- Upgrade, replace, or remove a dependency.
- Revoke and rotate exposed secrets.
- Add checks or constraints to prevent dangerous conditions.
- Add dynamic or integration tests to verify behavior.
- Accept the risk for a controlled time period.
- Mark the finding not applicable with verifiable rationale.

### Step 5: Verification and closure

After fixing, re-run the tool or appropriate check to confirm the finding is resolved. For security issues, verify both exploitability and mitigations. For code changes, ensure the fix introduces no regressions.

Close a finding only with evidence. If accepted or exempted, the status must clearly reflect a risk management decision rather than a fixed defect.

## 7. Distinguishing False Positive, Not Applicable, and Accepted Risk

These three statuses are often confused, yet carry distinct meanings.

- **False positive:** the tool reports an issue, yet inspection shows the condition described by the rule does not exist in the actual code or context. For example, a tool flags a string resembling a secret key when it is a documented dummy value.
- **Not applicable:** the rule may hold generally, yet does not apply to the specific component or configuration. For example, a library is flagged with a vulnerability in a function the product does not use; however, indirect calls and exploit conditions must be checked before concluding.
- **Accepted risk:** the issue is real or cannot be ruled out, yet an authorized person decides temporarily not to address it for a documented reason. For example, a patch risks breaking compatibility and requires deployment preparation time.

Do not use false positive to dodge fixing a hard issue. Do not use not applicable without verifying configurations and usage paths. Do not use accepted risk as an indefinite state.

### Required information when excluding a warning

An exclusion decision should record:

- Finding ID and related rule.
- Exclusion scope: line of code, file, component, version, or environment.
- Specific technical rationale.
- Supporting evidence.
- Reviewer and timestamp.
- Expiration date or re-review condition.
- Link to related work item or decision if applicable.

Exclusion scope must be as narrow as possible. If one line does not apply, do not disable the entire rule across the repository. If a warning depends on a configuration, limit the exception to that configuration.

## 8. Managing Baselines and Backlogged Warnings

In legacy systems, enabling static analysis for the first time can surface many old warnings. Blocking everything immediately may halt merges and demotivate improvement.

A baseline is the set of existing findings at a defined point in time. Baselines separate old findings from new ones so teams improve gradually without ignoring new risks.

An implementation approach:

1. Run the tool on the main branch and save the existing findings list.
2. Triage critical findings, especially security and secrets.
3. Enforce conditions preventing new findings above the threshold.
4. Create backlog items for old warnings with owners and risk-based deadlines.
5. Resolve old warnings when modifying related areas or on a dedicated schedule.
6. Update the baseline when policy or tool versions change, with documented rationale.
7. Periodically review to prevent the baseline from becoming a permanent warning graveyard.

A baseline is not a license to ignore old problems. Critical findings, exposed secrets, or exploitable risks must be handled via emergency procedures even if they predated the baseline.

### Preventing new warnings from being obscured

Display new findings, pre-existing findings, and exempted findings separately. Pull requests must focus on new changes, while security owners still need visibility into all existing risks.

If tool versions or rule sets change, warning counts can rise or fall without source code changes. Record tool versions, configurations, and update timestamps so comparisons remain meaningful.

## 9. Placing Static Testing Across Stages of the Development Workflow

Not every check needs to run at every stage. Tiered execution delivers fast feedback to developers while retaining deep checks before release.

| Stage | Suitable checks | Objective |
|---|---|---|
| Local development | Fast lint, data types, formatting, local secret checks | Immediate feedback while coding |
| On pull request creation | Mandatory checks, static analysis, policy-based security and dependency scans | Prevent new issues from entering the main branch |
| Post-merge or scheduled | Deep analysis, full repo scan, configuration checks, and trend reports | Detect broad issues or new findings from rule updates |
| Pre-release | Dependency and deployment configuration checks, reviewing active exceptions | Confirm release readiness |
| Post-deployment | Operational checks, configuration reconciliation, and monitoring related alerts | Verify real environment and detect drift |

### Fast feedback in pull requests

Pull request checks should be fast enough not to disrupt feedback loops. Only rules with clear blocking value should serve as mandatory gates. Findings must display location, reason, severity, and remediation guidance.

### Deep checks on a schedule or pre-release

Time-consuming analyses or those needing broad access can run on a schedule or in release pipelines. Results still require owners and resolution deadlines. Running checks nobody reviews provides no real control.

### Handling tool unavailability

Policies must specify how to proceed if a static analysis service goes down, runs out of licenses, or cannot fetch rule data. For critical security checks, merging may need to pause until results return or an approved fallback check runs. For low-risk quality checks, conditional continuation with retroactive scanning may be allowed.

"Unable to run" must never be mistaken for "passed." Pipelines must clearly distinguish passed, failed, skipped, and unavailable.

## 10. Designing an Operable Warning Policy

A good policy must be concrete enough for tools and humans to apply consistently.

### Policy contents

At minimum, specify:

- Mandatory check types by product or risk level.
- Tool versions and rule sets used.
- Severity thresholds and blocking conditions.
- How certainty and applicability are assessed.
- Resolution deadlines by priority level.
- People or teams responsible for triage and fixes.
- How false positive, not applicable, and accepted risk are recorded.
- Approval process, duration, and scope for exemptions.
- How baselines and old findings are managed.
- How tool failures or incomplete results are handled.
- Where evidence is stored and how reporting works.

### Example resolution deadlines

| Priority | Suggested action | Reference deadline |
|---|---|---|
| Urgent | Isolate, revoke secrets, or deploy mitigations immediately | Upon verification |
| High | Fix before release or obtain short-lived exception approval | Within current cycle |
| Medium | Assign owner, schedule, and track | Per agreed plan |
| Low | Fix when touching related area or during maintenance | Per backlog |

Actual deadlines must adjust to exposure, exploitability, compliance requirements, and response capacity. Do not treat reference timelines as universal standards.

## 11. Controlled Exemption Workflow

There are cases where an immediate fix creates greater risk, such as incompatible patches or changes affecting live systems. In such cases, a clear exemption mechanism is needed.

An exemption request should state:

1. Finding and affected scope.
2. Reason it cannot be fixed immediately.
3. Consequence if the issue occurs.
4. Interim mitigation measures.
5. Accountable person monitoring it.
6. Authorized approver.
7. Expiration date or mandatory re-review condition.
8. Long-term remediation plan.

For example, a dependency has a high-severity vulnerability without a compatible patch. The team can restrict the affected feature, block external access paths, increase monitoring, and schedule an upgrade. This decision must include an expiration date, approver, and conditions ending the exception.

Exemptions should not apply to exposed unrevoked secrets or actively exploited risks without adequate response measures. Those require incident handling and emergency mitigation per security policy.

## 12. Example: Setting Mandatory Levels for a Payment Service

Suppose a payment service processes transaction details, communicates with external providers, and updates order statuses. The team wants to establish static testing rules for every pull request.

An illustrative policy can be structured as follows:

| Check category | Mandatory level | Finding handling |
|---|---|---|
| Compile, types, and core lint | Mandatory on every change | Block if failed |
| Secrets and access keys | Mandatory on every change | Block verified real secrets; revoke if exposed |
| Source code security analysis | Mandatory, applying rules suited to the service | Block verified critical findings; high findings per policy threshold |
| Dependencies | Mandatory when adding/upgrading dependencies and re-checked pre-release | Verify applicability, upgrade, or time-bound exemption |
| Infrastructure configuration | Mandatory for related infrastructure changes | Block overly broad permissions or policy-violating settings |
| Code review | Mandatory before merging | Reviewers verify logic, error handling, and data impact |
| Low maintainability warnings | Monitored, does not auto-block every change | Route to backlog and address on schedule |

A secret alert must be verified quickly. If it is a real key, deleting it from the current line of code is insufficient because it may remain in history or already have been used. The team must revoke or rotate the key and audit potentially accessed resources.

A dependency alert must be checked for version, deployment configuration, and whether the vulnerable function is used. If no compatible patch exists, record the risk, mitigations, and review date.

This example shows mandatory levels are more than a tool list. They encompass thresholds, owners, release decisions, and residual risk management.

## 13. Monitoring the Quality of the Warning Workflow Itself

The warning policy itself requires evaluation. An overly strict workflow generates false positives and slows development; an overly loose workflow lets serious issues pass.

Trackable metrics include:

- New findings by severity and rule type.
- Percentage of findings verified as real issues.
- False positive and not applicable rates by tool or rule.
- Time from detection to triage and closure.
- Number of active exemptions and overdue exemptions.
- Number of unowned old findings.
- Pipeline failure rate due to tool or configuration errors.
- Number of static issues leading to post-release defects or incidents.
- Turnaround time of mandatory checks.

Do not optimize a single metric. Lower warning counts might only mean the team disabled rules; shorter triage time might mean marking false positives too hastily; higher defects found might reflect better tools. Interpret metrics alongside verification quality and real-world outcomes.

Periodically review rules generating low-value alerts, update tool versions, tune thresholds, and train the team on handling them. Any changes to blocking policies must be clearly communicated with an effective date.

## 14. Common Mistakes

- **Blocking on every warning:** creates noise, lengthens feedback loops, and erodes team trust in tooling.
- **Blocking on no warnings:** critical findings may be ignored or lack follow-up owners.
- **Using tool severity without context:** can misjudge applicability or actual consequences.
- **Equating false positive with accepted risk:** a false alarm and a real risk require different management.
- **Disabling a rule repo-wide to silence one alert:** weakens detection across other areas.
- **Granting indefinite exemptions:** exceptions become permanent states.
- **Handling only new warnings:** serious legacy debt continues posing risks.
- **Marking skipped checks as passed when tools fail to run:** distorts quality evidence.
- **Not verifying after fixing:** findings may persist or new defects may appear.
- **Measuring success by declining warning counts:** low numbers do not prove risks are controlled.

## 15. Decision Template for a Warning

The following template can standardize triage and resolution:

~~~text
FINDING ID:
TOOL / RULE:
LOCATION / VERSION:
DESCRIPTION:

SEVERITY:
CERTAINTY:
APPLICABILITY:
POTENTIAL CONSEQUENCE:

TRIAGE OUTCOME:
- Real issue
- False positive
- Not applicable
- Insufficient evidence
- Accepted risk

EVIDENCE AND RATIONALE:

ACTION:
- Fix code or configuration
- Upgrade or remove dependency
- Add mitigation measures
- Investigate further
- Time-bound exemption

OWNER:
APPROVER (IF REQUIRED):
DEADLINE:
REVIEW DATE:

POST-RESOLUTION VERIFICATION RESULT:
EVIDENCE LINK:
FINAL STATUS:
~~~

This template preserves decision rationale. Future reviewers can understand why a warning was blocked, fixed, excluded, or accepted for a set period.

## Conclusion

Defining mandatory static testing levels is a decision about risk, quality thresholds, and accountability. A shared baseline ensures every change passes minimum checks; additional requirements apply based on component sensitivity and consequences. Warnings must be evaluated by severity, certainty, and applicability before deciding to block, fix, monitor, or exempt.

When policies clearly specify blocking conditions, triage workflows, owners, deadlines, and closure evidence, static testing delivers early feedback without letting the development workflow lose control. Policies must also be reviewed periodically to maintain balance among safety, quality, and development speed.
