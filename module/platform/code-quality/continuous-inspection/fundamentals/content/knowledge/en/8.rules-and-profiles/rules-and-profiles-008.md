# Aligning Rules Between IDE and CI

Developers often receive alerts directly in their IDE while writing code, whereas CI analyzes changes after a commit or pull request is created. Both places need to apply compatible quality rules so authors can address issues early and reviewers receive consistent results. If the IDE fails to recognize a rule enforced by CI, errors may only surface after pushing. If the IDE alerts using an outdated configuration, developers may waste time fixing things no longer part of project policy.

Aligning rules between IDE and CI means synchronizing rules, quality profiles, parameters, tool versions, and analysis scopes within what each environment can support. The goal is a continuous feedback experience: the IDE provides fast detection while coding; CI re-verifies in a shared environment and delivers the authoritative result for pull requests under the quality gate.

## 1. Roles of IDE and CI in the feedback loop

IDE and CI serve two different points in the same workflow.

| Environment | Primary role | Feedback timing | Typical output |
| --- | --- | --- | --- |
| IDE | Early detection of bugs and quality issues in code currently being edited. | While typing, saving files, or running local analysis commands. | Code line underlines, rule messages, quick fixes, or links to descriptions. |
| CI | Analyzes shared revisions, checks full mandatory scope, and evaluates integration conditions. | After commit, push, or pull request updates. | Issue reports, metrics, job status, and quality gate results. |

The IDE typically prioritizes speed and near-real-time feedback. It may analyze open files, the current module, or part of the project; some plugins use a local engine while others connect to an analysis server to fetch rules and profiles. CI typically has a clean workspace, dependencies installed from a lockfile, and commit/pull-request metadata; pipelines can run builds, tests, coverage, and full analysis.

Therefore, not every alert must appear in both places at the exact same moment. The IDE might not support a rule requiring the full dependency graph or cross-module code flow. CI might detect an issue after the build generates sufficient metadata. What must be preserved is that policy is clearly understood, differences are explained, and CI always re-checks mandatory conditions.

## 2. Components that need alignment

A configuration is only consistent when the factors determining results are intentionally managed.

| Component | Needs alignment on | Risk if misaligned |
| --- | --- | --- |
| Rule set | Rule IDs, enabled/disabled status, and rule versions. | IDE misses CI-blocking rules or raises obsolete alerts. |
| Quality profile | Profiles by language, framework, or project type. | Same code is checked against two different rule sets. |
| Parameters | Complexity thresholds, counts, patterns, or rule options. | One place flags a threshold violation while the other accepts it. |
| Severity and classification | Issue type, severity level, and mappings. | Alerts display different severities or distort remediation priority. |
| Tool versions | IDE plugin, scanner, engine, and rule-engine versions. | Algorithms or detection capabilities differ. |
| Language and framework | Runtime, compiler, SDK versions, and library models. | IDE fails to resolve types or APIs that CI understands. |
| Source/test scope | Directories, file types, inclusions, and exclusions. | IDE and CI analyze two different sets of code. |
| Suppression/exclusion | Rules for ignoring findings, rationale, and exception scope. | An alert is hidden locally yet still blocks CI, or vice versa. |
| New-code baseline | Target branch, merge base, or new-code definition. | New-code results do not match the pull request scope. |
| Build context | Dependencies, compiler flags, generated code, and project config. | IDE lacks information for accurate semantic analysis. |

Not every platform lets you share all of the above components. Identify clearly which fields sync automatically, which are partially supported by the IDE plugin, and which are evaluated only by CI.

## 3. Choosing the authoritative configuration source

Teams must identify where rule policies are managed so both IDE and CI reference the same place. Two common models exist and can be combined depending on the tool.

### 3.1. Centrally managed quality profiles

An analysis server can store quality profiles, rules, and parameters. IDE plugins connect to the server or use connected mode to fetch configurations; the CI scanner also uses the same assigned project/profile or rule set.

The advantage is a single place to manage policy and update profiles across many projects. However, check plugin sync timing, server access permissions, and version compatibility. Offline IDEs or unsynced plugins may continue using stale configurations.

### 3.2. Configuration managed alongside the repository

Some tools allow storing analysis configurations, custom rules, or parameters inside the repository. Configurations travel with commits so they can be reviewed, versioned, and changed via pull requests. Both IDE and CI read the same file or configuration set generated from the repository.

The advantage is Git history for policy changes and testability in pipelines. Teams must avoid manually copying the same rule set into separate IDE and CI files; duplicates easily drift over time.

### 3.3. Selection principles

- Designate one authoritative source for each type of configuration.
- Clarify which configurations are server-managed and which belong to the repository.
- Avoid independent manual edits on individual developer machines.
- Record versions or audit trails of profiles, rules, and parameters.
- Establish a notification process when configurations change.
- If the IDE cannot use the exact CI configuration, publish the gaps clearly and keep CI as final verification.

Do not assume every IDE plugin automatically uses the same profile as CI. Verify with the documentation and real behavior of the product in use.

## 4. Distinguishing policy alignment from result parity

Policy alignment means both environments share the same checking intent: the same rules to apply, the same thresholds, and the same severity conventions. Result parity means the same revision produces identical findings at the exact same locations and statuses. The second goal is hard to achieve strictly if the analysis environments differ.

An IDE may:

- Analyze only open files or the current module.
- Lack full dependencies, generated sources, or compiler metadata.
- Run a smaller rule subset to preserve response speed.
- Not yet support rules needing whole-project analysis or cross-module tracing.
- Not have pulled the new profile because the plugin is offline.

CI may:

- Analyze full source scope and test scope.
- Use dependencies locked in the lockfile.
- Have branch, pull request, and baseline metadata.
- Run expensive rules or inspect post-build artifacts.
- Evaluate metrics and quality gates on new code.

Hence, teams should target **same policy within supported scope**, while documenting which rules run only on CI. For critical rules, provide the earliest feedback the IDE supports; if the IDE cannot run a rule, offer a local scan command or pre-push verification guide.

## 5. Synchronizing rules and profiles across the change lifecycle

A solid sync workflow helps everyone know when configurations update and how to confirm their machine received the new configuration.

### Step 1: Identify the profile applied to the project

Select the quality profile by language and project type. Record mandatory rules, optional rules, parameters, and severities. If the project uses multiple languages, identify separate profiles for each language and how they apply in IDE/CI.

### Step 2: Check IDE plugin capabilities

Verify whether the plugin supports central profile connection or reading repository configs, which rules it supports, which engine version it runs, and how configurations refresh. Check offline mode and how the plugin surfaces unsupported rules.

### Step 3: Configure CI from the same authoritative source

The pipeline must use the agreed scanner and configuration. Pin tool versions where possible; pass the right project, branch, pull request, and source/test scope. If the quality profile is server-managed, verify CI analyzes with the intended profile.

### Step 4: Update and sync when the profile changes

When enabling/disabling rules or tuning parameters, record rationale, author, and effective date. Update the authoritative configuration, have IDE plugins sync or upgrade versions as needed, then test on a representative commit. Notify the team about new rules and how to remediate findings.

### Step 5: Verify using the exact same revision

Pick a representative commit and run analysis in both IDE and CI with the new configuration. Compare findings within the intersection of supported scope. Document known differences such as CI-only rules, files not yet analyzed by the IDE, or results dependent on build metadata.

### Step 6: Maintain traceability

Record profile version, scanner version, plugin version, and configuration commit in reports or project documentation. When discrepancies arise, this info helps pinpoint whether the cause lies in code, configuration, or environment.

## 6. Conceptual synchronized configuration example

The example below illustrates how a project can record shared analysis configuration. This is an illustrative structure, not the syntax of a specific scanner or IDE.

~~~yaml
inspection:
  project: billing-service
  policy:
    profile: backend-service
    profile_version: profile-v7
    ruleset_revision: 4

  analysis:
    source_scope:
      - src/main
    test_scope:
      - src/test
    excluded:
      - build
      - generated

  rules:
    - id: resource-must-be-closed
      enabled: true
      severity: major
    - id: method-complexity-limit
      enabled: true
      parameters:
        max_complexity: 12
    - id: legacy-style-rule
      enabled: false

  environments:
    ide:
      mode: connected
      fast_feedback: true
    ci:
      full_analysis: true
      quality_gate_required: true
~~~

In real implementations, you do not necessarily store a single config file. What matters is identifying the actual profile, rules, and parameters used by each environment. Fields like `mode`, `full_analysis`, or `quality_gate_required` in the example merely describe operational intent.

A pipeline can be conceptually described as:

~~~text
Pull request / commit
        |
        v
CI checks out exact revision
        |
        v
Build + test + coverage
        |
        v
Scanner uses standard profile/ruleset
        |
        v
Full analysis and quality gate evaluation
        |
        v
Report findings and status back to pull request
        |
        v
Developer compares findings with IDE
~~~

CI must re-run analysis on the checked-out revision. IDE results help developers fix early but do not replace CI reports, as CI can have fuller scope and metadata.

## 7. Developer workflow

A practical workflow might proceed as follows:

1. Open the repository and confirm the IDE uses the right project configuration, plugin version, and quality profile.
2. Edit code; observe alerts appearing in the editor and open rule descriptions to understand conditions.
3. Run required local checks, including formatter, lint, tests, and local scan if supported by the project.
4. Fix verifiable findings; if suspecting a false positive, gather context and document rationale for review.
5. Commit and push the working branch.
6. CI runs the scanner on the exact commit using the project's profile and source scope.
7. Compare CI findings with IDE results. Handle CI-only findings according to rule scope and evidence.
8. Push fix commits and confirm CI re-runs; check the quality gate before merging.

If the IDE shows a finding that CI does not, verify whether the rule is enabled in the CI profile, whether the finding falls inside source scope, and whether CI analyzed the right revision. Do not automatically ignore an alert simply because it did not show up in CI.

If CI reports a finding that the IDE does not, check whether the plugin supports the rule, whether configuration has synced, whether the IDE loaded full project context, and whether the finding belongs to files/paths analyzed only during a full scan.

## 8. Troubleshooting mismatched results

| Symptom | Possible causes | How to check and resolve |
| --- | --- | --- |
| No IDE alert, CI reports finding | Rule only runs in full scan; outdated plugin; IDE lacks dependencies or build metadata; file outside IDE scope. | Check rule ID, plugin/engine version, profile, source scope, and scanner logs. Use local scan if needed. |
| IDE alerts, CI has no finding | CI profile disabled rule; file excluded from CI scope; IDE using old profile; finding in uncommitted code. | Compare profile version, revision, exclusions, and rule state. Verify which policy is authoritative. |
| Same finding, different severity | Different severity mapping or profiles; one place uses stale metadata. | Compare severity mappings and profile versions. Update authoritative source and re-sync. |
| Different complexity threshold | Rule parameter configured separately in IDE or CI. | Check rule parameter in the profile and re-run on the same revision. |
| Flickering findings across runs | Revision, dependency graph, cache, or analysis config changed; rule depends on build context. | Pin commit, lockfile, and tool versions; clear faulty analysis cache per tool docs and re-run. |
| IDE has not received new rule | Plugin not refreshed, incompatible version, or missing profile access permissions. | Re-sync configuration, verify login/permissions, and upgrade plugin if needed. |
| CI gate fails despite clean IDE | Gate has conditions on metrics, new code, dependencies, or full-scan-only issues. | Open the gate report, inspect specific conditions and evidence sources. |

When comparing, use the same commit SHA. Comparing IDE results on unsaved files against CI running on an older commit leads to wrong conclusions. Also distinguish job status, analysis status, and quality gate status: successful scanner upload does not mean the gate passed.

## 9. Managing suppressions and exceptions consistently

Suppression is a mechanism to ignore a finding or inspection scope. It can be useful when a finding does not apply or has an accepted technical reason, yet suppression practices between IDE and CI must be clearly managed.

Common forms include:

- Annotations or comments at the code line.
- File- or directory-level exclusion configs.
- Marking findings as false positive or accepted risk on the analysis platform.
- Exception rules inside profiles or scanner configuration.

Not every mechanism is shared between IDE and CI. A comment might be understood by the IDE plugin yet unsupported by the CI scanner; an accepted status on the server might not immediately hide the alert in the IDE.

For accepted exceptions, record:

- Related rule ID or finding ID.
- Location and applicability scope.
- Technical rationale, with evidence.
- Approver or accountable owner.
- Creation timestamp and review expiration date if applicable.

Prefer narrow, traceable exceptions. Avoid disabling a rule project-wide just to silence a single finding. After adding a suppression, re-run both local and CI checks to confirm the impact scope matches intent.

## 10. Managing profile versions and changes

IDE plugins, CI scanners, and analysis servers may release independently. Teams must track vendor-supported compatibility matrices, especially when upgrading engines or changing configuration formats.

A profile change should go through review:

1. State rules added, removed, or parameter-changed.
2. Explain rationale and affected code groups.
3. Pilot on several representative commits.
4. Compare IDE and CI results in the shared scope.
5. Inspect analysis duration and false-positive counts.
6. Record profile version and effective date.
7. Notify developers how to update plugins or local configs.

If a rule change surfaces many legacy issues, separate new issues from code changes from issues uncovered by the new rule. You can apply a new-code policy to improve gradually, while keeping quality gate conditions clear and never masking critical issues.

## 11. Consistency checks in CI

CI can perform configuration checks before or during the analysis step:

- Confirm the scanner version is an approved version.
- Verify project key, profile, or ruleset revision matches the project.
- Confirm source/test scope and exclusions match standard configuration.
- Ensure dependencies are installed from the lockfile and build metadata is available.
- Verify coverage reports were generated from the exact commit.
- Log rule/profile version and analysis ID in logs or artifacts.
- Ensure required checks reflect the quality gate of the latest revision.

A conceptual pipeline:

~~~yaml
jobs:
  quality:
    steps:
      - checkout_exact_commit
      - install_locked_dependencies
      - build_and_test
      - export_coverage
      - verify_analysis_configuration
      - run_full_static_analysis
      - wait_for_analysis_result
      - evaluate_quality_gate
      - publish_pull_request_check
~~~

This is a logical example, not a runnable config. Step names and profile validation methods depend on the CI provider and scanner. Never let a pipeline automatically pull an uncontrolled configuration and apply it without versioning, as results could shift between two runs on the same commit.

## 12. IDE and CI alignment checklist

- [ ] Project has an authoritative configuration source for rules and quality profiles.
- [ ] IDE plugin and CI scanner are compatible with the active profile/rule versions.
- [ ] Rule IDs, enabled/disabled states, and parameters are aligned.
- [ ] Severity mappings and issue types have clear conventions.
- [ ] Source/test scope and exclusions are interpreted properly in each environment.
- [ ] Rules running only in full CI scans are clearly documented.
- [ ] IDE has synced the latest configuration and can display the version in use.
- [ ] CI analyzes the exact commit, dependency graph, and build metadata.
- [ ] Results are compared on the same revision when investigating discrepancies.
- [ ] Suppressions have rationale, scope, and an accountable owner.
- [ ] Profile changes are reviewed, piloted, and communicated.
- [ ] Quality gates are evaluated from completed CI results and linked to the right pull request.

When rules and profiles are managed consistently, the IDE can alert early within local analysis capabilities while CI validates thoroughly on shared revisions. Remaining differences are documented by cause and support scope. Consequently, developers receive understandable feedback during development, reviewers have reliable evidence before merging, and the team maintains a stable quality policy across changes.
