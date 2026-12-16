# Quality Profiles Are Sets of Rules Enabled for a Scope

In continuous code quality inspection, a rule describes a condition or code pattern to be detected; a quality profile specifies which rules are enabled and how they are configured for a specific code scope. Through profiles, a team can apply the same analysis standard across similar repositories, modules, or languages, while tuning inspection strictness according to product risk and goals.

A profile can enable rules for potential bugs, maintainability, security, coding conventions, or complexity. Analysis results from a profile are used to generate findings and provide evidence for pull requests (PRs), CI, and quality gates. The profile decides which issues the system looks for; the quality gate decides whether the results meet the conditions to proceed in the workflow.

## 1. What are rules and quality profiles?

### 1.1. A rule is a specific analysis check

A rule describes a code pattern, condition, or behavior that a tool needs to recognize. When analyzing code, the engine applies rules to files, syntactic structures, data flows, or project metadata to locate potential violations.

A rule typically includes the following information:

- **ID or key:** stable identifier for referencing, configuring, and tracking.
- **Name and description:** explains the issue the rule looks for.
- **Language or platform:** specifies whether the rule applies to Java, TypeScript, Python, SQL, or a specific technology.
- **Issue type:** bug, vulnerability, security hotspot, code smell, or equivalent classification group.
- **Default severity:** information supporting remediation prioritization.
- **Parameters:** thresholds or options adjusting detection behavior.
- **Documentation and remediation guidance:** explains why the code pattern is risky and how to handle it appropriately.
- **Version or support status:** indicates whether the rule is active, replaced, or deprecated.

For example, a rule may alert when a function's control complexity exceeds a threshold, when a variable is declared but unused, or when untrusted input data is concatenated directly into a SQL query.

A rule is an individual check unit. It does not determine the entire quality of a repository on its own. Its value depends on accuracy, applicability scope, the context the engine can understand, and how the team handles findings.

### 1.2. A quality profile is the set of rules enabled for a scope

A quality profile is a centralized configuration defining which rules are enabled, which parameters are used, and which customizations apply within an analysis scope.

For example, a profile for a TypeScript backend might enable:

- Rules detecting unused variables and type errors.
- Rules detecting unsafe Promise or exception handling.
- Rules detecting data queries with injection risk.
- Rules alerting on overly high complexity.
- Rules checking structure and maintainability.
- Rules detecting deprecated APIs or library usage patterns.

A frontend profile may share part of the common rules while adding rules on DOM handling, XSS, state management, and framework usage patterns. A profile for a service handling sensitive data may enable additional security rules and require stricter configuration.

A profile is not necessarily just a list of rules. It also specifies parameters, language scope, configuration version, and how changes are approved, so that the same commit is analyzed under a reproducible standard.

### 1.3. Distinguishing rules, profiles, and quality gates

| Component | Question answered | Example |
|---|---|---|
| Rule | Which problem pattern needs to be detected? | Alert when a function's cyclomatic complexity exceeds a threshold |
| Quality profile | Which rules are enabled and how are they configured for this scope? | TypeScript backend profile enables the complexity rule with a chosen threshold |
| Analysis finding | Where specifically did the tool detect an issue? | Function `calculateFee` has complexity exceeding the threshold |
| Quality gate | Do the analysis results meet agreed conditions? | Block merge if there are unresolved new critical issues |
| Quality report | Which metrics and findings are recorded? | Coverage, duplication, complexity, and list of alerts |

A profile can produce many findings, yet not every finding blocks a merge. A gate can select a set of conditions to control key risks. Separating the two configurations helps the team tune detection without confusing it with result acceptance policy.

## 2. Applicability scope of a quality profile

A profile is only useful when the system knows exactly which part of the code it applies to. Scope can be defined by language, repository, project, module, application type, or risk level.

### 2.1. Scope by language

Each language has its own syntax, libraries, frameworks, and risk patterns. A profile needs to use rules suitable for the language and supported by the analyzer.

Examples:

| Code scope | Commonly needed rule groups |
|---|---|
| Java or Kotlin backend | Exception handling, null safety, resource lifecycle, SQL access, concurrency |
| TypeScript/JavaScript frontend | Type safety, Promise handling, DOM security, XSS, framework patterns |
| Python service | Input validation, exception handling, resource management, dependency usage |
| SQL and migrations | Query construction, transactions, schema compatibility, data integrity |
| Infrastructure as Code | Public exposure, access permissions, encryption, resource configuration |

Do not enable one language's rules across an entire repository if the engine cannot accurately analyze those file types. A polyglot repository may need multiple profiles or component-level profile configuration.

### 2.2. Scope by repository, module, and system type

Even within the same language, modules can have different risk levels. Services handling payments, authentication, or sensitive data generally require tighter security checks than an internal reporting module.

Scope can be organized as follows:

- **Organization-wide:** mandatory baseline rules, common conventions, and minimum security policies.
- **Repository:** profile tailored to the project's languages, frameworks, and structure.
- **Module:** supplementary configuration for areas with special requirements, if the tool supports sub-scopes.
- **Code type:** production code, test code, generated code, migration scripts, or examples may be handled differently.

Avoid letting the same file be analyzed by conflicting profiles without clear precedence rules. If profiles are inherited or combined, the system must declare how it resolves cases where a rule is enabled in one profile but disabled in another.

### 2.3. Scope by new code and existing code

Long-lived repositories may contain a large backlog of alerts. If a new profile enables too many rules and the gate blocks the entire repository, the team may have to resolve a huge amount of technical debt before continuing development.

A practical rollout approach is:

- Run the profile across the entire repository to establish a baseline.
- Apply strict gates to new findings or changed code.
- Track legacy alerts and schedule remediation by risk.
- When modifying a legacy module, bring that section into the improvement scope.
- Re-evaluate the baseline when rules or the engine change significantly.

This approach applies new quality standards immediately to current changes while creating a controlled path to pay down legacy debt.

## 3. Configuration components of a quality profile

An easily operable profile needs a structure clear enough for administrators to understand its contents, rationale, and scope of change.

### 3.1. Profile metadata

Metadata typically includes:

- **Profile key:** stable identifier.
- **Display name:** for example, TypeScript Backend Standard.
- **Language:** language or code type analyzed.
- **Purpose:** coding standards and risks the profile aims to control.
- **Owner:** team responsible for updates.
- **Version:** configuration version or revision.
- **Base profile:** default or parent profile if inheritance is used.
- **Assigned scope:** repositories, projects, or module groups where it applies.
- **Effective date and changelog notes:** supports traceability.

Metadata helps distinguish profiles with similar names and clarifies who has authority to modify them. Do not use the display name as the sole unique identifier because names may be changed for clarity.

### 3.2. Rule list and status

Each rule in a profile needs a clear status and configuration:

| Field | Meaning |
|---|---|
| Rule key | Rule identifier in the engine |
| Enabled | Whether the rule is executed in the profile |
| Parameters | Specific parameters for the rule |
| Severity override | Custom priority level if supported by the tool |
| Scope/filter | Applicable file or component scope |
| Rationale | Reason for enabling, disabling, or changing configuration |
| Review date | Date when the configuration needs to be re-examined |

Do not enable all rules without evaluation. A profile with too many unsuitable rules creates noisy alerts, increases analysis time, and causes developers to ignore important findings.

### 3.3. Rule parameters

A rule may expose parameters to tune detection behavior. Examples:

- Function complexity threshold.
- Maximum allowed lines in a function.
- Nesting depth.
- Maximum number of parameters.
- List of prohibited APIs or packages.
- Applicable naming or path patterns.
- How to handle specific frameworks or internal wrappers.

Parameter values should include units, range, and rationale for selection. When changing thresholds, the team needs to know how it affects finding counts and whether it risks missing issues or creating too many alerts.

For example, a complexity rule set to a threshold of 15 may alert on functions scoring above 15. This number is illustrative only; actual thresholds must be based on the tool's calculation method, language, and codebase characteristics.

### 3.4. Illustrative configuration example

The structure below is a conceptual model, not a required configuration format for any specific tool:

~~~yaml
profile:
  key: typescript-backend-standard
  name: TypeScript Backend Standard
  language: typescript
  owner: platform-quality
  revision: 4
  purpose: >
    Control programming bugs, security, and maintainability
    for TypeScript backend services.

rules:
  - key: unused-variable
    enabled: true

  - key: unsafe-sql-construction
    enabled: true
    severity: critical

  - key: function-complexity
    enabled: true
    parameters:
      max: 15

  - key: legacy-api-usage
    enabled: false
    rationale: >
      Rule is generating false positives with internal wrapper;
      will revisit after adding model.

scope:
  repositories:
    - order-service
    - identity-service
  paths:
    include:
      - src/**
    exclude:
      - generated/**
      - vendor/**
~~~

In real systems, field structure, rule names, and profile assignment depend on the analysis product. Save configurations in the format supported by the tool and verify the profile is actually loaded by the engine before using it for gate conditions.

## 4. How to select rules for a profile

A profile should be built around project risks and goals. A large number of rules does not automatically make a profile better.

### 4.1. Start from the categories of issues to control

Rules can be grouped into categories:

| Rule group | Goal | Examples |
|---|---|---|
| Bug correctness | Detect logical errors that may cause incorrect behavior | Wrong type comparison, unreachable branch, unclosed resource |
| Security | Detect patterns with exploitation risk | SQL injection, XSS, untrusted data handling |
| Reliability | Increase fault tolerance | Exception handling, timeouts, retries, and resource management |
| Maintainability | Reduce cost of understanding and modifying code | Overly complex functions, code smells, unclear naming |
| Duplication | Detect copied logic | Similar code blocks exceeding criteria |
| Testing | Support test quality evaluation | Missing tests for critical branches or changes |
| Convention | Maintain team conventions | Naming rules, imports, and code structure |

Not every group is handled by a single tool or profile. For instance, coverage usually comes from the test runner and coverage tool; duplication and complexity may come from a static analyzer; dependency vulnerabilities may come from SCA. Identify metric sources and where corresponding configurations are managed to avoid assuming one quality profile covers all checks.

### 4.2. Prioritize by risk

When choosing rules, teams can evaluate by:

- Severity of consequences if the issue occurs.
- Exploitability or likelihood of causing bugs.
- Reachability of the code or dependency.
- Exposure level of the functionality.
- Rule confidence and evidence provided by the tool.
- Change frequency and defect history of the module.
- Cost of handling alerts and analysis runtime.

Security rules with clear evidence involving untrusted data paths usually deserve high priority. Style rules can help consistency, but if a formatter already handles them, there is no need to generate duplicate alerts.

### 4.3. Evaluate rule quality before broad rollout

Before applying a rule across many repositories, test it on a representative code set:

1. Choose a repository with language, frameworks, and structure similar to the target scope.
2. Run the rule against the current baseline.
3. Inspect samples of true findings, false positives, and known missed cases.
4. Evaluate runtime and impact on PRs.
5. Tune parameters or framework models if needed.
6. Record pilot results and approvers.
7. Roll out gradually to remaining repositories.

A good rule should produce verifiable findings and appropriate remediation guidance. If a rule generates too many irrelevant results, investigate configuration or scope causes before enabling it as a blocking condition.

## 5. Distinguishing default rules, custom rules, and inherited profiles

Depending on the tool, teams can use vendor-provided rules, custom-defined rules, or profiles built from a base profile.

### 5.1. Default rules

Default rules are usually developed and updated alongside the engine. Advantages include documentation, testing across many codebases, and receiving fixes when the tool is upgraded.

Teams need to track changes across engine versions because rules may be added, reclassified, have parameters changed, or be deprecated. An upgrade can cause new findings to appear even when source code has not changed.

### 5.2. Custom rules

Custom rules fit when a project has internal conventions or APIs that generic rule sets do not understand. Examples:

- Prohibiting direct calls to a deprecated internal data-access API.
- Requiring a standard wrapper when calling external services.
- Checking logging practices against data policy.
- Requiring specific annotations or structures in business modules.

Custom rules must be tested like software code. Include valid code samples, invalid code samples, edge cases, and false-positive checks. Rules should not rely on simple text search expressions if they need to understand syntax, types, or data flow; in those cases, use the analyzer's AST mechanisms or appropriate extension APIs.

### 5.3. Inherited profiles

Some systems allow child profiles to inherit rules from a parent profile. This helps share common standards:

- Base profile enables mandatory rules for all projects.
- Backend profile adds rules related to services and data access.
- High-security profile adds strict rules for sensitive areas.
- Framework profile adds rules understanding framework-specific APIs.

If using inheritance, clearly specify whether child profiles can enable/disable parent rules or only add rules. Also avoid overly deep inheritance chains that make it hard to tell which configuration caused a final rule to be enabled.

A simple organization keeps the base profile short and stable, while specialized profiles only add justified differences.

## 6. Severity, issue types, and finding handling

Rules may carry a default severity, but teams need to distinguish finding severity from the decision to block a merge.

### 6.1. Finding classification

Depending on the tool, findings may be categorized as:

- **Bug:** code pattern likely to produce incorrect behavior.
- **Vulnerability:** weakness that can be exploited.
- **Security hotspot:** piece of code requiring specialist review to determine if a real risk exists.
- **Code smell:** structure that may increase maintenance cost or cause future bugs.
- **Duplication finding:** duplicated code block exceeding criteria.
- **Metric finding:** metric such as complexity or coverage failing a configured threshold.

These types should not be lumped into a single status. A security hotspot may need manual review before concluding; a critical bug may need immediate blocking; a minor code smell may go into the backlog.

### 6.2. Severity is not a quality gate

Severity describes the consequence level or priority of a finding in the tool's model. A quality gate is the set of conditions applied to analysis results.

For example, a team can set a policy:

- New confirmed critical security findings must be resolved before merge.
- Security hotspots require review and a resolution conclusion.
- New low-severity code smells may be logged without blocking.
- New-code coverage must meet the target.
- New duplication must not exceed the agreed threshold.

This classification helps the team respond proportionally to risk. Do not assume every low-severity finding is unimportant; a minor alert on an authentication or authorization path may need earlier attention than a high-scoring alert that does not apply to the real environment.

### 6.3. Managing false positives and exceptions

A finding can be marked as a false positive when evidence shows the rule misidentified it or misunderstood the context. Some findings can be conditionally accepted if the team understands the risk and has an appropriate governance decision.

An exception should record:

- Finding ID and rule key.
- Location or applicable scope.
- Technical evidence and rationale.
- Status: false positive, accepted risk, or the tool's equivalent status.
- Responsible owner or approver.
- Creation date and review expiration date.
- Conditions under which the exception must be reopened.

Avoid disabling a rule across the entire profile just because of a few false positives. If the issue stems from an internal wrapper or framework, consider adding a model so the analyzer understands proper usage.

## 7. Building and operating profiles across the lifecycle

A quality profile must be managed as a configuration affecting the entire development workflow. Every change can alter finding counts, affect CI duration, and change merge conditions.

### 7.1. Initial creation workflow

A workflow can include:

1. **Define scope:** language, repository, framework, module, and risk level.
2. **Choose goals:** bugs, security, maintainability, duplication, or conventions to control.
3. **Select rules:** prioritize rules with clear confidence and remediation guidance.
4. **Configure parameters:** set thresholds matching the codebase and team policy.
5. **Run baseline pilot:** collect findings on current code.
6. **Tune:** inspect false positives, runtime, and known missed issues.
7. **Approve:** specify owner, revision, and effective date.
8. **Assign profile:** link the profile to the defined project scope.
9. **Monitor:** observe finding quality and impact on PR/CI.

Do not enable a strict profile across all repositories immediately after creation. Piloting on a representative set helps catch unsuitable rules before widespread impact.

### 7.2. Controlled profile changes

When enabling additional rules, changing severities, or adjusting parameters, record:

- Which rules were added, removed, or changed.
- Reason for the change.
- Expected increase or decrease in findings.
- Affected repositories and modules.
- How new findings emerging from the baseline will be handled.
- Approver and effective time.

Profiles should be stored in a configuration management system or appropriate version control mechanism. If the tool only stores profiles on the server, maintain an export, backup, or revision-logging process so the configuration can be reproduced.

### 7.3. Versioning and reproducibility

An analysis report should be tied to:

- Source code commit or revision.
- Engine/analyzer version.
- Profile key and revision.
- Rule set version if applicable.
- Analysis parameters and scope.
- Execution timestamp and environment.

If the same commit is analyzed with two different profile revisions, results may differ. Recording metadata helps the team tell whether changes came from source code or configuration.

When upgrading the engine, review new rules, changed rules, and removed rules. Do not silently modify a profile used by many projects if that change flips gate statuses en masse without evaluation.

## 8. Assigning profiles and integrating with commits, PRs, and CI

Profiles must be explicitly assigned to projects so results do not depend on random runner choices.

### 8.1. Application flow

~~~mermaid
flowchart TD
    A[Repository or module registered] --> B[Identify language and risk]
    B --> C[Select quality profile]
    C --> D[Engine loads rules and parameters]
    D --> E[Analyze code and generate findings]
    E --> F[Attach findings to commit or PR]
    F --> G[Quality gate evaluates results]
    G --> H{Conditions met?}
    H -- Yes --> I[Allow next step]
    H -- No --> J[Display findings and remediation guidance]
    J --> K[Fix code or handle exceptions]
    K --> E
~~~

Profiles can be selected manually per project or auto-assigned based on language and repository type. If auto-assigned, mapping rules must be clear and auditable. A polyglot repository may need multiple profiles running simultaneously on their corresponding code parts.

### 8.2. Pre-commit

On developer machines, a fast subset of rules or local linting can run for early feedback. Expensive rules or those requiring project-wide info can be left to CI.

Local configuration should be compatible with the central profile. If everyone uses a different set of rules, bugs may only surface when the PR runs on CI, undermining trust in the process.

### 8.3. In pull requests

PRs are the right place to analyze changed code and attach findings to relevant lines. Reports should show:

- Which rule detected the issue.
- Location and relevant code snippet.
- Why the code pattern is risky.
- Finding severity and type.
- Fix guidance or documentation links.
- Whether the finding is new or pre-existing from the baseline.
- Whether the quality gate passed or failed and which conditions were violated.

Reviewers can use the profile to understand the quality standard the change must meet. When a profile changes, the PR needs to know which revision was used to avoid unexplainable results.

### 8.4. In CI on the main branch

CI typically runs a broader scope than PRs to evaluate the overall integration state. It may run additional rules needing a full call graph, cross-module checks, or dependency analysis.

Results should be stored by commit/build. If the main branch gets new critical findings, the team must identify the causing change, restore passing status, and update the profile if the issue stemmed from misconfiguration.

## 9. Combining quality profiles with quality metrics

A profile can enable rules analyzing code structure and detecting issues. Some metrics are produced by other tools, so data sources must be distinguished.

| Metric | Common source | How profile or configuration relates |
|---|---|---|
| Coverage | Test runner and coverage collector | Configure measurement scope, coverage type, exclusions, and gate thresholds |
| Duplication | Static analyzer or clone detector | Enable clone rules/analysis, set scope and thresholds |
| Complexity | Static analyzer | Enable complexity rules and configure alert thresholds |
| Bugs and code smells | Static analyzer | Enable rules by language and issue group |
| Vulnerabilities | SAST, SCA, or specialized security tools | Select appropriate rules and severity policy |
| Secrets | Secret scanner | Configure patterns, paths, and exception handling |

A quality profile can control complexity rules, whereas coverage usually requires configuration in the test runner and report collection step. A quality gate can read results from multiple sources if the platform supports integration.

For example, a PR can be evaluated using these conditions:

- Required tests succeed.
- New-code coverage meets the threshold.
- No new critical vulnerabilities.
- New duplication does not exceed the threshold.
- New functions do not exceed the complexity level requiring additional review.

These conditions are the gate policy. The profile provides the rules and parameters that generate part of the evidence for those conditions.

## 10. Example: building profiles for backend services

Suppose a team has two TypeScript repositories: `order-service` and `identity-service`. Both share the same baseline standard, but the identity service handles authentication and sensitive data and thus needs extra security rules.

They can design:

| Group | Base backend profile | Identity supplementary profile |
|---|---|---|
| Correctness | Enabled | Inherited |
| Promise/exception handling | Enabled | Inherited |
| Complexity | Enabled, team-standard threshold | Inherited or adjusted with rationale |
| SQL/input handling | Enabled | Enabled more strictly if appropriate |
| Authentication/session | General rules | Additional framework and policy rules |
| Secret handling | Appropriate checks enabled | Additional checks for sensitive areas |
| Logging sensitive data | General rules enabled | Additional rules on identity data |
| Test coverage | Read report from test runner | Gate may set dedicated targets for auth code |

Rollout process:

1. Run the base backend profile on both repositories to collect a baseline.
2. Pick a representative set of findings and verify rules behave properly.
3. Pilot the supplementary profile on `identity-service`.
4. Review false positives, internal wrapper APIs, and runtime.
5. Tune parameters and record the revision.
6. Assign the official profiles to the repositories.
7. Connect results to PRs and quality gates.
8. Monitor new findings, exceptions, and quality trends.

You do not need to create a brand-new profile for every repository. If differences only lie in a few rules, a base profile combined with supplementary configuration reduces duplication. If two systems have vastly different architectures and risks, independent profiles may be easier to manage.

## 11. Governing change permissions and profile ownership

Profiles affect numerous PRs and merge decisions. Therefore, edit permissions must be controlled like permissions to change engineering policies.

An ownership model can include:

- **Platform/quality owner:** manages base profiles, mandatory rules, and upgrade processes.
- **Security owner:** advises on or approves changes to critical security rules.
- **Repository maintainer:** proposes adjustments suited to repository specifics.
- **Developer:** reports false positives, proposes new rules, and resolves findings.
- **Reviewer:** verifies exception rationales and the impact of profile changes.

High-impact changes should go through review and advance notice. Avoid letting individual repositories turn off mandatory security rules without recording a reason or obtaining approval.

Profiles need a periodic review schedule. Obsolete rules, replaced rules, or rules frequently causing noisy alerts should be re-evaluated. When frameworks or architectures change, profiles must also be updated to maintain coverage.

## 12. Common mistakes when managing quality profiles

| Mistake | Consequence | How to improve |
|---|---|---|
| Enabling all default rules | Many irrelevant alerts, hard to prioritize | Select rules by language, framework, and risk |
| Using one profile for all repository types | Rules do not fit structure or business domain | Maintain a base profile and specialized profiles when needed |
| Not saving revisions | Hard to explain why the same commit produced different results | Version profiles and record analysis metadata |
| Changing profiles directly without review | Gates may flip status en masse | Review, baseline-test, and announce beforehand |
| Disabling a rule over isolated false positives | Loses ability to detect real issues | Adjust scope, parameters, or framework models |
| Confusing profile with quality gate | Unclear which rules find issues and which conditions block merges | Separate analysis configuration from gate policy |
| Not assigning profiles clearly | Repositories may use inconsistent configurations | Assign by scope and verify the effective profile |
| Not reviewing rules after an engine upgrade | Findings change without clear cause | Inspect new, changed, and removed rules |
| Having no owner | Stale profiles and lingering exceptions | Assign an owner and review schedule |

## 13. Checklist for building and operating a quality profile

- [ ] Each profile has a key, name, language, purpose, owner, and revision.
- [ ] Repository, module, and code-type scopes are clearly defined.
- [ ] Rules are selected by risk, framework, and tool detection capability.
- [ ] Each rule has a recorded enabled/disabled state and parameters.
- [ ] Custom rules have tests for valid code, invalid code, and edge cases.
- [ ] The profile is pilot-tested on a baseline before broad adoption.
- [ ] False positives are analyzed and handled in narrow scope.
- [ ] Base and specialized profiles have clear inheritance relationships if used.
- [ ] Profile changes have reviews, revisions, and release notes.
- [ ] Analysis reports record commit, engine, and profile revision.
- [ ] Profiles are clearly assigned to repositories or modules.
- [ ] Findings are classified by issue type and severity.
- [ ] Quality gates are configured separately and explain failing conditions.
- [ ] Coverage, duplication, and complexity have clear measurement sources and scopes.
- [ ] Exceptions include rationale, owner, and review date.
- [ ] There is a schedule to review rules, profiles, and impact after tool upgrades.

A quality profile is the foundation for applying a consistent analysis standard to each code scope. When rules are selected by risk, parameters are justified, profiles are versioned, and results are connected to PR/CI, teams can catch issues early while keeping noise under control. Clearly separating rules, quality profiles, findings, and quality gates helps everyone understand what the system checks, what the results mean, and what conditions must be met before changes proceed.
