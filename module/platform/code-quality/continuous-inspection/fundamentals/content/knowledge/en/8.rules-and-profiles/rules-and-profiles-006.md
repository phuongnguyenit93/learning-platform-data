# Inheritance, Customization, and Configuration Reuse Across Projects

When an organization has multiple code repositories or multiple development teams, configuring analysis rules separately for every project easily creates hard-to-control divergence. One project may enable a security rule while another skips it; the same bug may be classified at different severities; when shared standards change, administrators must update many configurations manually.

**Inheritance, customization, and configuration reuse** solve this problem by building a shared base rule set, then allowing individual teams to add requirements suited to their project's language, architecture, and risks. In continuous code quality inspection, this organization keeps rules and quality profiles consistent across commits, pull requests (PRs), and CI while preserving controlled adjustability.

## 1. Distinguishing rules and quality profiles

Before designing inheritance, distinguish two foundational concepts:

- **Rule:** describes a condition or pattern to check in code, such as unused variables, unreleased resources, potentially unsafe queries, or overly complex methods.
- **Quality profile:** the set of rules selected and configured for a language or analysis scope. The profile determines which rules are activated and, depending on the tool, may specify parameters, severities, or how each rule is handled.

A rule may exist in the platform's catalog without being activated in a project's profile. Conversely, the same rule can be used in multiple profiles with different configurations or parameters if the platform supports it.

For example, the rule catalog might contain:

- `no-unused-vars`: detects unused variables.
- `avoid-hardcoded-credentials`: detects hardcoded credential patterns.
- `close-resources`: checks resource release.
- `method-complexity-limit`: alerts on methods exceeding a complexity threshold.

A base profile can enable key rules organization-wide. A profile for a team handling sensitive data can add rules on logging or validation. Another project's profile can use the same base rules while tuning parameters suited to its language or architectural specifics.

Rule names in examples are illustrative only; actual IDs, parameters, and configurability depend on the analyzer and platform in use.

## 2. Why inherit and reuse configurations?

As project count grows, independent configuration per project can cause several problems:

- **Standard drift:** teams enforce different rules even though they fall under the same engineering policy.
- **Hard to update:** when a new security rule is required, administrators have to locate and edit each profile.
- **Hard to explain:** the same finding type appears in one project but not in another due to differing configurations.
- **Duplication:** many profiles contain nearly identical rule sets, making maintenance laborious and error-prone.
- **Hard to control exceptions:** teams may disable shared rules to work around a specific situation, unintentionally lowering standards across the whole project.
- **Hard to compare quality:** coverage, issues, or compliance metrics across projects may not be comparable if rule sets differ without documentation.

Configuration reuse establishes a consistent baseline standard. Inheritance lets teams receive shared updates without duplicating entire profiles. Controlled customization still lets projects meet specific needs without losing traceability.

## 3. Profile organization models

Not every platform supports profile inheritance in the same way. Some tools have parent/child profiles; some only allow cloning or assigning profiles; others manage configurations via files in code repositories. Choose a model based on your tool's actual capabilities.

### 3.1. Single shared profile

All projects in the same language use one shared profile managed by the platform or quality team.

**Advantages:** easy to maintain, low configuration drift, and simple to roll out rule changes.

**Limitations:** may be too generic if projects differ in risk, framework, or maturity stage. A shared change can also impact many teams simultaneously.

This model works well when projects share fairly similar standards and the organization wants centralized control.

### 3.2. Parent and child profiles

The parent profile holds the baseline standard. Child profiles inherit activated rules from the parent and add or customize their own parts if supported by the platform.

```mermaid
flowchart TD
    A[Organization base profile] --> B[Service group profile]
    A --> C[Application group profile]
    B --> D[Data-processing project profile]
    B --> E[API project profile]
    C --> F[Web project profile]
```

Examples:

- Base profile: mandatory rules on potential bugs, security, and coding standards.
- Service group profile: adds rules for API handling, logging, and resource management.
- Project profile: tunes parameters or adds rules for a specific framework.

The parent/child model shares policy in layers. However, teams must understand how the platform handles inherited rules, disabled rules, parameters, and severities. Some tools only allow partial inheritance or forbid child profiles from overriding certain attributes.

### 3.3. Cloning a profile as a starting point

If a tool does not support dynamic inheritance, teams can clone a standard profile as a project baseline. Thereafter, the new profile is managed separately.

The advantage is independent project control. The limitation is that changes in the original profile do not propagate automatically to copies. Over time, copies can drift apart and become hard to sync.

If choosing cloning, record the origin, version or timestamp of cloning, responsible owner, and a review schedule to know when resynchronization is needed.

### 3.4. Configuration as code

Some systems allow storing analyzer, linter, or rule-set configurations inside code repositories. Then configurations can be reviewed, version-controlled, and deployed via CI just like application code.

For example, a repository might use shared config files and project-specific additions:

```text
quality-config/
  organization-baseline.yml
  language-typescript.yml
  language-java.yml
  teams/
    data-services.yml
  projects/
    orders-api.yml
```

This is an illustrative structure, not a mandatory layout. Clearly define configuration load order, how files merge, and how conflicts are resolved. If the tool does not support imports or composition, putting multiple files in the same repository does not automatically create inheritance.

## 4. Understanding inheritance relationships

In a parent/child profile model, the child profile typically receives part or all of the parent profile's configuration. Configuration parts can be divided into:

- **Inherited rules:** rules activated from the parent profile.
- **Local rules:** rules added specifically by the child profile.
- **Overrides:** changes to attributes of inherited rules, such as parameters or severities, if permitted by the platform.
- **Disabled/excluded rules:** rules turned off or excluded from scope, subject to platform permissions and policy.

Do not assume every tool fully supports all four operations. Some tools only let child profiles add rules; some allow changing parameters but forbid disabling mandatory rules; some have no parent/child concept and only offer cloning. Check documentation and test on a sample profile before designing governance workflows.

### Configuration merging example

Suppose the base profile activates the following rules:

| Rule | Base configuration |
|---|---|
| Potential bug detection | Enabled |
| Hardcoded secret check | Enabled |
| Unused variables | Enabled |
| Method complexity | Threshold 12, illustrative |

A service-group profile adds:

| Rule | Group configuration |
|---|---|
| Sensitive log data check | Enabled |
| Outbound service call timeout check | Enabled |
| Method complexity | Threshold 10 if platform allows override |

The desired outcome is that the group profile receives the base rules plus rules tailored to the group. For the complexity rule, the team changes the threshold only with technical justification and policy permission. If the platform does not support overrides, a separate profile or another configuration mechanism may be needed.

## 5. Designing the base rule set

The base profile must be stable enough for all projects to use, yet should not contain every rule available in the analyzer. A good baseline focuses on high-value rules with low dependence on project-specific context and aligned with organizational policy.

Rules can be divided by category:

| Rule group | Purpose | Scope examples |
|---|---|---|
| Correctness | Detect erroneous behavior or potential bugs | Null handling, resources, invalid conditions |
| Security | Reduce security risk | Secrets, input validation, sensitive operations |
| Reliability | Improve operational stability | Timeouts, exception handling, resource errors |
| Maintainability | Support understandability and modifiability | Complexity, duplication, code smells |
| Consistency | Standardize style and conventions | Naming, imports, formatting |

For each base rule, clearly document:

- Goal and issue the rule detects.
- Supported languages, frameworks, or versions.
- Default severity and parameters.
- Whether customization is permitted.
- How to handle false positives and request exceptions.
- Expected impact on CI runtime and finding volume.

Mandatory rules should have clear rationale and a policy owner. Do not put a noisy rule into the baseline just because the tool includes it out of the box; pilot on representative codebases before broad rollout.

## 6. Customizing per project while preserving shared standards

Every project has specific traits: language, framework, data sensitivity, deployment model, performance needs, and maturity stage. Customization should reflect those meaningful differences.

Reasonable customization cases can include:

- Projects handling sensitive data add rules on logging, encryption, and validation.
- API projects add checks for timeouts, error handling, and input contracts.
- Projects with generated code define specific exclusion scopes.
- Legacy modules need a separate baseline so old findings do not block all changes while still enforcing compliance on new code.
- Projects using specialized frameworks need corresponding plugin rules or parameters.

When customizing, apply these principles:

1. Keep organization-mandatory rules intact unless following an exception-approval process.
2. Add rules driven by identified risks or real issues.
3. Restrict overrides strictly to the projects or teams that need them.
4. Record rationale, approver, and review expiration date for every exception.
5. Avoid creating a custom profile merely to evade a specific finding.
6. Periodically diff child profiles against the baseline to detect configuration drift.

### Example: legacy project

A legacy service has many pre-existing findings for code smells and complexity. If all new rules are enabled with a quality gate blocking every finding, even small PRs may fail due to old technical debt.

The team can:

- Retain the base profile with critical correctness and security rules.
- Establish a baseline for existing findings per platform capabilities.
- Require new code not to introduce new findings in mandatory categories.
- Schedule gradual remediation of old smells by impact and change frequency.
- Review the baseline after each improvement phase so temporary exceptions do not become permanent.

A baseline does not mean ignoring known risks. Critical vulnerabilities or high-impact issues still need remediation under security and risk-management policies.

## 7. Governing rule and profile changes

A profile change can affect many projects, increase or decrease findings, and alter quality gate outcomes. Thus, a clear change-governance workflow is needed.

A reference workflow:

```mermaid
flowchart TD
    A[Propose rule/profile change] --> B[Analyze rationale and impact scope]
    B --> C[Pilot on representative projects]
    C --> D{Results acceptable?}
    D -- No --> E[Tune rule or parameters]
    E --> C
    D -- Yes --> F[Review and approve]
    F --> G[Release profile version]
    G --> H[Roll out by team/project]
    H --> I[Monitor findings, CI, and feedback]
    I --> J[Review and iterate]
```

Steps should include:

1. **Propose:** describe rules to add, remove, or change, plus the real issue addressed.
2. **Assess:** identify affected languages, projects, and teams; estimate changes in finding counts, analysis time, and gate behavior.
3. **Pilot:** apply to several representative repositories, including both new and legacy projects if applicable.
4. **Review:** have code owners and related teams verify false positives, parameters, and feasibility.
5. **Approve:** authorized owner confirms the change and rollout schedule.
6. **Release:** record version, changelog, parent profile, and related customizations.
7. **Roll out:** deploy in waves or by team, monitoring CI failures and feedback.
8. **Review:** evaluate effectiveness post-rollout and tune if rules create noise or miss issues.

Do not abruptly update a shared profile without notifying teams using it. If a change could cause many PRs to fail, announce the impact and remediation guidance in advance.

## 8. Version management and traceability

To explain why analysis results differ between two runs, you need to know which profile was applied at that time.

Store or make retrievable the following info:

| Information | Purpose |
|---|---|
| Profile ID and name | Identify which configuration was used |
| Version or changelog | Know which rules changed over time |
| Parent profile | Trace inheritance source |
| Rule IDs and states | Determine whether rules were enabled, disabled, or customized |
| Parameters and severities | Reproduce detection conditions |
| Assigned projects/teams | Identify applicability scope |
| Analyzer and plugin versions | Separate rule changes from engine changes |
| Effective timestamp | Explain results over time |

If the platform does not version profiles as needed, teams can export configurations periodically or store configurations as code in a version-controlled repository. Ensure exports can be re-applied and contain no tokens or secrets.

### Declarative configuration example

The example below illustrates profile relationships in hypothetical YAML:

```yaml
profile:
  id: data-services-typescript
  language: typescript
  extends: organization-typescript-baseline
  additions:
    - rule: no-sensitive-data-in-logs
      enabled: true
    - rule: require-request-timeout
      enabled: true
  overrides:
    - rule: method-complexity-limit
      parameter:
        threshold: 10
  exceptions: []
```

This is a conceptual example, not a universal configuration format for any specific product. Fields such as `extends`, `additions`, `overrides`, and exception representations must be replaced with the platform's actual mechanisms. If the system lacks overrides or parent profiles, achieve the equivalent via API, config files, or dedicated sync workflows.

## 9. Assigning profiles and ensuring projects use the right configuration

Having a good profile still produces inconsistent results if assigned to the wrong project. Define profile assignment by language, project key, repository, or owning team.

Principles:

- Define a default profile for each supported language.
- Assign specialized profiles by team or project when clearly justified.
- Verify new projects receive the intended profile immediately upon creation.
- When a project switches languages or frameworks, review the applied profile.
- Monitor projects with no profile, outdated profiles, or profiles incompatible with the analyzer.
- Restrict edit permissions on shared profiles; only designated owners can edit the baseline.

In CI pipelines, analysis results should record the profile or configuration version used. This helps reviewers understand why a rule appears on one PR and not another.

## 10. Impact on quality gates and quality metrics

Quality profiles decide which rules are activated. **Quality gates** decide which conditions analysis results must meet to pass. Both configurations are linked yet do not replace each other.

When a profile changes, finding counts may increase or decrease. This can also change metrics such as:

- Counts of detected bugs, vulnerabilities, security hotspots, or code smells.
- New findings on new code.
- Duplication or complexity if related rules or analyzers change.
- Quality gate status if gate conditions depend on finding types or severities.
- Analysis duration and report size.

Coverage is typically collected from testing tools and separate coverage reports; profile changes do not automatically raise or lower coverage. However, a gate can combine coverage conditions with findings from a profile. When reading results, distinguish which metrics the analyzer measured, which the test tool produced, and which conditions the gate evaluated.

When a rule change raises finding counts, do not immediately conclude code quality just dropped. The analyzer may simply be detecting pre-existing problems. Separate new findings caused by code changes from new findings caused by changes in profile, analyzer version, or scan scope.

## 11. Monitoring configuration consistency and quality

Governance teams can track:

- Percentage of projects using approved base profiles.
- Number of custom profiles and nearly duplicate profiles.
- Number of overrides or exceptions per project, with rationale and expiration dates.
- Number of rules disabled in child profiles despite being required by base policy.
- Time from releasing a new profile until projects adopt it.
- False-positive rates and team feedback per rule.
- Impact of profile changes on CI duration and quality gates.
- Projects no longer compatible with current analyzer or rule-set versions.

These metrics help detect configuration fragmentation or baselines that are too hard to adopt. Do not optimize merely by shrinking profile counts or finding counts; maintain coverage of each project's risks and technical needs.

## 12. Common mistakes

| Mistake | Consequence | Good practice |
|---|---|---|
| Cloning profiles without syncing | Projects gradually drift from standards | Use inheritance if available, or track origins and sync schedules |
| Forcing one identical config regardless of context | Unsuitable rules or missing specialized checks | Keep a shared baseline and allow controlled extensions |
| Letting any team disable base rules | Loss of critical controls | Classify mandatory vs optional rules and govern override permissions |
| Creating separate profiles per PR | Fragmented configuration, hard to trace | Use stable profiles by team or project |
| Changing profiles without piloting | CI may fail en masse or generate noise | Pilot on representative projects and roll out in waves |
| Not versioning profiles | Hard to explain differences between runs | Store history, metadata, and reproducible configurations |
| Treating quality profiles as quality gates | Confusion between rule selection and pass conditions | Manage profiles and gates as two separate configuration layers |

## 13. Checklist for designing profile inheritance and reuse

- [ ] A rule catalog and owners exist for key rule groups.
- [ ] Base profiles are built by language and organizational standards.
- [ ] Verified how far the platform supports inheritance, overrides, cloning, or config-as-code.
- [ ] Child profiles only add or customize with concrete technical rationale.
- [ ] Mandatory rules are never disabled outside the approval workflow.
- [ ] Exceptions specify scope, rationale, owner, and review expiration date.
- [ ] Profile changes are piloted on representative projects before broad rollout.
- [ ] History exists for versions, parent profiles, rules, parameters, and assigned projects.
- [ ] New projects receive the proper profile by language and owning team.
- [ ] CI records profile/analyzer versions so results are explainable and reproducible.
- [ ] Impacts on findings, quality gates, and CI runtime are monitored after changes.
- [ ] Obsolete, duplicated, or unused profiles are reviewed periodically.

## Conclusion

Rules describe what to check; quality profiles select and configure the applied rules. Inheritance establishes the relationship between base standards and team or project extensions; customization addresses specific contexts; reuse avoids duplication and drift. To make this structure sustainable, teams must govern mandatory rules, limit overrides, store versions, pilot changes, and monitor impacts on findings and quality gates. When profiles are assigned properly and CI results record the applied configuration, projects maintain shared standards while improving continuously based on risk and real evidence.
