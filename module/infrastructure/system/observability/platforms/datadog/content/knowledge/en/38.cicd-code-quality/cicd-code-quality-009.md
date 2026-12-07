# Relationship with Code Security, SAST, and SCA When Expanding

A successful pipeline run indicates configured steps completed under pipeline conditions. It does not prove the application has no vulnerabilities in code or dependencies. Conversely, a security finding does not automatically prove users are impacted or the system was exploited.

When expanding from CI/CD observability into code quality and security, understand which question each data source answers. Datadog Code Security encompasses capabilities such as SAST, SCA, and runtime analysis, connecting repository context with running services as configured. [Code Security](https://docs.datadoghq.com/security/code_security/).

This lesson explains the relationship among CI pipeline data, tests, SAST, SCA, and operational telemetry. The goal is choosing a useful expansion scope, reading findings accurately, and verifying remediation using data with clear identities. The lesson does not require turning on every feature for every repository.

## 1. Start from a Question Lacking Evidence

Several questions frequently arise after observing pipelines:

| Question | Additional Source to Consider |
| --- | --- |
| Does new code contain suspicious input-handling patterns? | SAST and appropriate review |
| Does a dependency version fall within an advisory scope? | SCA |
| Which dependencies are inside a released artifact? | Appropriate inventory/build metadata |
| Which libraries is a production service loading? | Supported runtime inventory or runtime SCA |
| Did fixing a dependency break behavior? | Tests and operational data |
| Should a PR be blocked per policy? | Findings paired with gate mechanism and repo rules |
| Are there signs of active exploitation? | Relevant runtime security signals, not scan results alone |

Do not use a single chart to answer every question. CI Visibility can show whether a scan job failed or how long it took; to understand findings, open data from the scan tool.

A concrete way to state a need:

> The team already monitors build and test pipelines. We need to add detection for dependencies with advisories, tied to repository/commit, and identify which services still run affected artifacts.

This need may lead to static SCA, artifact context, and runtime SCA if the environment supports them. It does not automatically require enabling every scanner type or automation.

## 2. Separate Types of Evidence in the Release Process

| Layer | What It Can Support | What It Does Not Automatically Prove |
| --- | --- | --- |
| Pipeline status | Whether configured steps completed or errored | All necessary checks exist |
| Functional tests | Tested behaviors meet expectations | Code is free of all security bugs |
| Coverage | Which code executed per measurement method | Assertions are strong enough or zero vulnerabilities exist |
| SAST | Problem patterns in code per analysis capabilities | Every finding is exploitable in production |
| SCA | Dependencies and advisories per recognized inventory | Every component was fully detected |
| Runtime telemetry | Behavior observed in running environment | Rare or zero-traffic paths are safe |
| Attack signals | Notable activity per detection source | All scan findings were exploited |

For example, a test verifying "order created successfully" may not check how a special input format is handled. SAST might detect a noteworthy data-flow pattern in that handling code.

Conversely, fixing a code pattern for a finding still requires tests to confirm business logic was not unintentionally altered. The layers complement each other because their observation scopes differ.

## 3. What Does SAST Analyze?

SAST is Static Application Security Testing. Datadog Static Code Analysis analyzes code prior to production without executing the program, identifying security and code quality issues per supported capabilities. It can run in CI or via Datadog-hosted scanning. [Static Code Analysis](https://docs.datadoghq.com/security/code_security/static_analysis/).

An SAST finding should typically be read via these components:

```text
Analyzed repository and commit.
Rule or issue type.
File and location.
Data flow or relevant code snippet if provided by tool.
Severity and explanation.
Remediation guidance.
Analysis limitations.
```

This list is a record-reading approach, not a mandatory API schema.

Hypothetical example: a scanner flags constructing a query from an input string. The investigator must verify whether input is properly constrained before use, which library mechanisms exist, and what that call path means in the application.

Do not merely rewrite string syntax so the scanner stops warning. The fix must address the underlying condition while preserving correct behavior.

## 4. What Are SAST's Limits in Drawing Conclusions?

OWASP describes static analysis as useful during development and CI, yet subject to false positives and unable to easily prove a finding is a real vulnerability. Categories like access control or configuration also carry analysis limitations. [OWASP Source Code Analysis Tools](https://owasp.org/www-community/Source_Code_Analysis_Tools).

Therefore, read both outcomes cautiously:

| Outcome | Appropriate Interpretation |
| --- | --- |
| Findings present | Evaluate conditions, impact, and remediation |
| Zero findings | Nothing detected within that scan's scope, rules, and data |

"Zero findings" does not mean the scanner analyzed every language, file, framework, and business flow.

When a finding is deemed a false positive, record evidence: which condition makes the assessment inapplicable, which code enforces the check, and which version/config was verified. Do not simply write "cannot reproduce" if the test environment differs from where the risk applies.

Nor should lack of runtime traffic dismiss a confirmed code issue. A rarely used endpoint may still require fixing per product policy.

## 5. What Does SCA Analyze?

SCA is Software Composition Analysis. Datadog supports static detection from dependency manifests/lockfiles and runtime detection from libraries loaded by services via supported instrumentation. The two methods have different coverage. [Software Composition Analysis](https://docs.datadoghq.com/security/code_security/software_composition_analysis/).

A dependency finding must answer:

| Component | Question |
| --- | --- |
| Package identity | Exact library and which ecosystem? |
| Version | Specific version or an unresolved range? |
| Location | Which manifest, lockfile, module, or service? |
| Dependency path | Direct or pulled transitively via another library? |
| Advisory | Affected conditions and version range? |
| Fix | Available patched version or suitable mitigation? |
| Context | Is the component in build, test, or runtime of which service? |
| Freshness | When were inventory and advisory last known? |

Do not conclude from package name alone. Two ecosystems can share identical names; the same library can exist at multiple versions across modules.

For transitive dependencies, fixing may require updating a parent library or dependency resolution. Editing one direct declaration line does not prove the artifact removed the affected version.

## 6. Manifests, Lockfiles, Artifacts, and Runtime Are Not One Single List

You can picture four layers:

```mermaid
flowchart LR
    M[Manifest: dependency intent] --> L[Lockfile or resolution]
    L --> B[Build and artifact]
    B --> D[Deployment]
    D --> R[Observed runtime]
```

Each step can change the component set:

- A dependency used only for building or testing.
- A module not packaged into the deployed artifact.
- An artifact retaining another transitive version.
- Production still running an older artifact.
- A library present in the artifact yet not loaded within the observed scope.

Therefore, when asking "are we affected?", specify whether you mean repository, artifact, or service.

Datadog static SCA maintains a list of supported languages and files, such as `gradle.lockfile`, `pom.xml`, and other common lockfiles. Scanning depends on supported input formats. [Set up Static SCA](https://docs.datadoghq.com/security/code_security/software_composition_analysis/setup_static/).

Do not assume a file named "dependencies" will be fully understood by the tool. Check support for your package manager, file format version, and how the project resolves dependencies.

## 7. Distinguish Present, Loaded, Reachable, and Exploited Libraries

These four statements carry different levels of evidence:

```text
Library X is declared in the repository.
Version X was observed in the service.
The affected function has a matching reference path.
There is evidence of related exploitation activity.
```

Do not treat them as interchangeable.

A loaded library does not prove the affected function was called with dangerous input. A "no call path seen" result also does not prove no call path exists under another config or traffic pattern.

In Datadog SCA prioritization, severity can combine CVSS with runtime context and exploitability, including signals like reachability or exploit availability per supported data. [SCA Prioritization](https://docs.datadoghq.com/security/code_security/software_composition_analysis/#review-and-prioritize-vulnerabilities).

When documenting conclusions, preserve each source's semantics:

> Repository inventory shows the affected version. Runtime confirmed service A loads that version in production. There is no evidence in this record of exploitation.

Or:

> Library not yet seen in collected runtime inventory scope. Check coverage and artifacts before removing the service from the list.

Do not convert "no evidence of exploitation" into "zero risk".

## 8. Runtime Context Aids Prioritization Without Erasing the Need to Fix

Observability supplies useful context:

| Context | How Can It Help? |
| --- | --- |
| Service and environment | Identify where it operates |
| Version/deployment | Locate artifact and release |
| Dependency/runtime inventory | Identify observed components |
| Traffic | Understand active execution paths |
| Errors and traces | Inspect post-change impact or behavior |
| Ownership | Route work to the right team |
| Service criticality | Order remediation alongside security team |

This data must be linked with consistent identities. A finding in a monorepo does not automatically apply to every service in that repository.

Teams may prioritize an internet-facing service with a runtime-confirmed affected library and relevant exposure over an unreleased test utility. Yet deprioritization must have a documented reason per policy, never turning into indefinite ignoring.

Context also guides how fixes are rolled out. A widely used library may need staged upgrades and testing per service group, accompanied by behavior and latency checks. Observability verifies operational health after changes; scans verify the component or code pattern was addressed.

## 9. Connect Findings to Commits, Artifacts, and Services

A traceability chain to build:

```text
Finding
→ scanned repository + commit
→ pipeline run
→ built artifact
→ deployment
→ service + version + environment
```

This is a context model, not a guarantee that every link appears automatically after enabling one integration.

Information to include in records:

| Object | Suitable Identifier |
| --- | --- |
| Scan | Scan/run ID and timestamp |
| Source | Repository, branch, commit |
| Pipeline | Run URL and attempt if any |
| Artifact | Immutable ID, digest, or version per system |
| Deployment | Target and rollout timestamp |
| Runtime | Service, env, version, instance scope |
| Finding | Rule/advisory, package/version, or code location |

If using only a branch name like "main", it is hard to know which commit the scan read after the branch moves on.

If the artifact was built from commit A while the service runs an artifact from commit B, record both. A clean scan on A does not prove runtime B is fixed.

This mismatch often explains why findings persist after a PR merges.

## 10. Choose Where to Run Scans Based on Needs

Datadog SAST offers hosted scanning and CI scanning; setup guides cover credentials and source-code integration for each option. [Set up SAST](https://docs.datadoghq.com/security/code_security/static_analysis/setup/).

Static SCA likewise supports choosing hosted or CI via Code Security settings and Manage Repositories per provider. [Set up SCA in Repositories](https://docs.datadoghq.com/security/code_security/software_composition_analysis/setup_static/).

Deployment design comparison:

| Option | What the Team Needs to Decide |
| --- | --- |
| Hosted scanning | Connected repository scope, data handling, and trigger sources |
| CI scanning | Tooling, config, credentials, runtime overhead, and output |
| Existing tools | What to retain, canonical finding source, and supported integration |
| Combining paths | Avoid duplicates and understand result identifiers |

You do not necessarily need to replace an existing scanner if it meets needs. First identify what you want to add: centralized data, runtime context, PR feedback, or uncovered finding types.

If using third-party data, verify formats and result types supported by Datadog. Do not rename a report file extension and assume the system interprets identical semantics.

## 11. Scope Permissions Per Feature

Pipeline read permissions, code read permissions, and PR feedback write permissions serve different purposes.

For GitHub in SAST setup, docs specify `Content: Read` for code snippets and `Pull Request: Read & Write` for corresponding feedback or PR creation capabilities. [SAST Source Code Integration](https://docs.datadoghq.com/security/code_security/static_analysis/setup/#select-your-source-code-management-provider).

A permission design table:

| Feature Needed | What Must Be Specified |
| --- | --- |
| Run scanner in CI | Tool credentials and required source read access |
| Upload results | API/site/scopes per official documentation |
| Hosted scan | Repository installation and SCM permissions |
| Display code snippets | Code read permission and eligible viewers |
| PR comments | PR write permission and repository scope |
| Merge gates | Check rules and SCM policies |
| Runtime SCA | Instrumentation, enabled services, and config permissions |

Do not use one broad-privilege token for everything merely because setup is faster. Nor should you add PR write permissions when the current goal is solely viewing scan results.

If CI executes code from external contributors, secret injection and triggers must align with SCM/CI policies. Do not alter triggers to expose stronger credentials without knowing who controls the executed content.

Here, the goal is clarifying required permissions for expansion, not creating an approval workflow for every data read operation.

## 12. Design a Small-Scope Pilot with Clear Evidence

A pilot can comprise:

```text
Repository: one service with a clear owner.
Language/package manager: within supported scope.
Scan: choose SAST or static SCA based on priority question.
Output: repository + commit + reopenable finding.
Initial mode: observation and triage under agreed scope.
Runtime: add when needed to identify affected services.
```

Pilot completion criteria:

- Scan actually runs on a known commit.
- Key files/modules sit inside scope.
- Results arrive in the right organization/site.
- Findings or zero-finding outcomes are read alongside scan status.
- An owner receives outcomes.
- A method exists to verify fixes.
- Unsupported or unscanned gaps are known.

Do not use total finding count as the sole metric. A scan targeting the wrong directory may return very few findings and look "clean" while missing what needed checking.

## 13. Read Scan Status Before Reading Finding Counts

A scan run must be evaluated at two levels:

```text
Collection level:
Did the scanner run, read the right scope, and upload results successfully?

Analysis level:
Within that scope, what did the scanner detect?
```

Example table:

| Result | Interpretation |
| --- | --- |
| Scan succeeded, findings present | Read and triage findings |
| Scan succeeded, no findings | Nothing detected per that scope/rules/data |
| Scan errored before analysis | No conclusion yet for this commit |
| Scan finished yet upload failed | Local output and platform data may differ |
| Scan skipped | Check skip condition; do not call it passed |
| Scan read only one module | Conclusion bounded to that module |

A green CI job might result from a script not failing when the scanner errored. Operational error handling for scanners must be designed explicitly rather than inferred from pipeline color.

When reporting, state:

> SCA scan for the selected commit completed and results were received. Scope covers supported manifests in module A. Module B lacks suitable data to conclude.

Scope information matters more than a standalone aggregate count.

## 14. Triage an SAST Finding

For a code finding, the recipient should walk through:

1. Confirm exact repository, commit, and location.
2. Read the stated rule and issue type.
3. Identify relevant input data or conditions.
4. Read existing checks/constraints.
5. Determine expected application behavior.
6. Evaluate the fix and tests to preserve.
7. Record conclusion with evidence.

A record template:

```text
Finding:
Source and timestamp:
Commit/file:
Issue type:
Condition flagged by scanner:
Inspected code context:
Assessment: needs fix / needs more evidence / not applicable with reason.
Owner:
Next step:
Verification method:
```

If a finding is a maintainability issue rather than a vulnerability, record the target category clearly. Do not escalate every code-quality warning into a production security incident.

If a fix alters input handling, add tests for both valid inputs and rejected inputs per expected behavior. Clearing a scanner warning is insufficient if the fix accidentally rejects all valid requests.

## 15. Triage an SCA Finding

For a dependency, start from the exact package and version. Hypothetical example:

```text
Package: example-parser
Ecosystem: per example
Detected version: 1.4.2
Advisory: ADV-EXAMPLE-001, illustrative only
Fixed version in example: 1.4.3
Dependency path: checkout → report-helper → example-parser
```

This is fictional data to explain the method, not a real advisory or upgrade recommendation.

Questions:

| Question | Why Needed |
| --- | --- |
| Was the version resolved accurately? | Declared ranges and actual versions can differ |
| Are multiple versions of the same package present? | Fixing one path may not remove all versions |
| Direct or transitive dependency? | Choose the right place to upgrade |
| Which module uses it? | Avoid applying conclusions to all services |
| Present in artifact/runtime? | Determine deployment scope |
| Are advisory conditions relevant? | Understand impact and priority |
| Is a fix or mitigation available? | Plan remediation |
| Are there compatibility requirements? | Prepare change testing |

If a parent library still pulls the old version, adding a new version line to a manifest may not suffice. Check resolution output and the post-build artifact.

If no suitable upgrade exists yet, record next options and an owner; do not mark fixed simply because an immediate upgrade is unavailable.

## 16. Severity and Remediation Priority Are Two Related Tasks

Severity helps organize findings by degree. Actual remediation order also needs verified context.

A team prioritization table can include:

| Dimension | Question |
| --- | --- |
| Finding accuracy | Do package, version, or code flow match? |
| Production scope | Which services are actually affected? |
| Usage conditions | Is the relevant feature or config active? |
| Criticality | What data or transactions does the service protect? |
| Impact likelihood | Any exploit info or relevant exposure? |
| Fixability | Is there a fix, test window, and release plan? |
| Existing controls | Are verified controls in place, and where are their limits? |
| Data freshness | How recent are inventory, scan, and runtime data? |

This table is a suggested decision model, not a Datadog formula.

Do not interpret "lower severity" as "no owner needed". Do not interpret "production" as "every finding requires identical immediate emergency action".

A grounded conclusion:

> Finding confirmed in a runtime library of a critical service. Team prioritizes updating the dependency and compatibility testing. No data in this record proves exploitation occurred.

This sentence separates a risk needing remediation from a confirmed attack incident.

## 17. Manage Exceptions with Context

In some cases, a team may decide a finding does not apply, needs more time, or is accepted per policy. Preserve concrete reasons.

Record template:

```text
Finding and scope:
Commit/package/version/service:
Decision:
Supporting evidence:
Conditions under which decision remains valid:
Owner:
Review date:
Events triggering re-evaluation:
```

Examples of conditions requiring review:

- A test-only dependency moves into runtime.
- A feature flag activates the relevant code path.
- The service begins accepting new input types.
- The artifact or deployment changes.
- New advisory details emerge.
- Prior compensating controls cease to apply.

Do not let an exception for version A automatically apply to all future versions. Do not mark every finding of a rule irrelevant just because one case had an exclusion rationale.

For license findings, coordinate under organizational dependency policies. A license signal and a technical vulnerability are two different types of decisions; do not equate their impact merely because both appear in SCA.

## 18. PR Comments Give Feedback; PR Gates Enforce Conditions

Code Security provides inline or summary PR comments; comments are described as diff-aware, focusing on new issues in changed code. They can be configured by scan type and severity within supported scope. [Pull Request Comments](https://docs.datadoghq.com/security/code_security/dev_tool_int/pull_request_comments/).

Comments help authors read findings directly in review. They do not automatically mean the PR is blocked from merging.

PR Gates use findings from compatible products to evaluate conditions, focusing on new violations introduced by the PR rather than the entire pre-existing backlog. The source product must be configured for the repository. [PR Gates](https://docs.datadoghq.com/pr_gates/).

To block merges, configure SCM-side settings per provider docs, such as marking checks required on platforms supporting that mechanism. Datadog also describes non-blocking rules for observing behavior when rolling out new rules. [Set up PR Gate Rules](https://docs.datadoghq.com/pr_gates/setup/).

Therefore, three outcomes need verification:

| Part | Question |
| --- | --- |
| Scan | Were findings generated for the exact commit? |
| Gate | Did the rule evaluate the right scope and conditions? |
| SCM policy | Is that check required before merge? |

A PR with warning comments that still merges may match an observation-only configuration. A failing check that is not required does not yet enforce the desired blocking policy.

## 19. Roll Out Gates Based on Concrete Questions

A pilot design:

```text
Repository: a service with active scanning.
Source: SAST or SCA.
Criteria: finding types and severities defined by the team.
Scope: PRs and branches per actual support.
Initial phase: observe outcomes.
With sufficient evidence: configure enforcement per team workflow.
```

Do not apply a single organization-wide rule before knowing true-positive rates, scan coverage, and team capacity to handle findings.

Test these cases:

| Case | What to Verify |
| --- | --- |
| PR adds no findings | Gate reflects new data accurately |
| PR has finding matching criteria | Rule detects and returns expected outcome |
| Finding pre-exists in baseline | Understand distinction from new findings |
| Scan lacks results yet | Not mistaken for a clean scan |
| Wrong repository scope | Rule does not affect outside intended scope |
| Viewer lacks permissions | Clear path exists to view relevant findings |
| Fix finding and rerun | Result attaches to updated commit |

Use a learning repository or approved test changes. Do not introduce a real vulnerability into production flows just to test a gate.

Describing behavior when scanners or uploads fail is part of gate design. Handling depends on team needs; what matters is never letting a tool failure be interpreted as a safe result.

## 20. Scan Results Can Change When Knowledge Changes

An unchanged dependency can still receive a new advisory. In Datadog SCA, new advisories are matched against known library inventories; the commit-level repository view and the vulnerabilities view have different time contexts. [SCA Detection and Advisory Matching](https://docs.datadoghq.com/security/code_security/software_composition_analysis/#how-it-works).

When seeing "yesterday's scan was clean, today there's a finding", check:

- Did commit or scope change?
- Did rulesets or scanner versions change?
- Was a new advisory or version info published?
- When was inventory last observed?
- Are you viewing repository commit or service/runtime?
- Was an old finding's status updated, or is it a new finding?

Do not immediately conclude the pipeline broke or the app just added that dependency.

Record two separate timestamps:

```text
When component inventory data was collected.
When issue information was published or updated.
```

Freshness of both sources affects conclusions. Stale inventory may not reflect the current service; a new advisory can change assessments of an unchanged inventory.

## 21. Expand Runtime SCA When Needed to Identify Running Services

Runtime SCA requires the Agent, compatible SDK, and application telemetry per prerequisites. Docs state the SDK sends web traces and carries language compatibility; it can be enabled in Code Security or via supported SDK configs. [Set up Runtime SCA](https://docs.datadoghq.com/security/code_security/software_composition_analysis/setup_runtime/).

In supported languages, documented configuration can use:

```text
DD_APPSEC_SCA_ENABLED=true
```

This setting does not replace prerequisites. Check compatibility and service-specific config before applying in a learning environment.

An expansion plan can be:

1. Select a service with clear priority need.
2. Identify language/SDK and telemetry path.
3. Confirm service/env/version tags are attached accurately.
4. Enable per environment mechanism and permissions.
5. Generate or observe needed valid traffic.
6. Inspect inventory data and observation timestamps.
7. Cross-check against artifacts/deployments.

Do not use "environment variable set" as proof runtime detection works. The outcome must be real data for the right service and version.

Do not assume runtime SCA covers all OS packages or every binary inside an image. Library vs. infrastructure coverage must be read per the corresponding product type.

## 22. Verify Fixes in Both Source and Runtime

A PR upgrading a dependency can pass through several milestones:

```mermaid
flowchart TD
    A[Fix code or dependency] --> B[Rescan exact commit]
    B --> C[Tests confirm behavior]
    C --> D[Build new artifact]
    D --> E[Deploy per workflow]
    E --> F[Cross-check runtime version and inventory]
    F --> G[Observe errors, latency, and user outcomes]
```

Each step establishes a different conclusion:

| Step | What Is Confirmed |
| --- | --- |
| PR merge | Change entered target branch |
| Post-fix scan | Finding addressed per scan data and scope |
| Tests pass | Tested behavior meets expectations |
| Build | Specific artifact created |
| Deployment | Artifact applied per deployment source |
| Runtime inventory | Component observed in corresponding service |
| Observability | Post-change operational behavior within measured scope |

If production has not deployed the new artifact yet, the runtime finding may still be accurate. If the new rollout covers only part of the fleet, record the scope still running the old version.

With SAST, a fix can clear a finding while causing unintended business behavior changes. With SCA, a version bump can alter APIs, performance, or configs. Use tests and telemetry to verify that behavior.

Do not look solely at aggregate error rate; check endpoints or business flows tied to the change.

## 23. Comprehensive Scenario: Dependency Fixed in Repo Yet Present in Production

A hypothetical scenario:

```text
Repository checkout-service uses example-parser 1.4.2.
Illustrative advisory identifies 1.4.2 as within affected range.
PR updates dependency path to use 1.4.3.
Scan on new commit no longer shows the illustrative finding.
Tests for data-processing flow pass.
Artifact A is built from the new commit.
Production still has instances running old artifact B.
```

At that point, the accurate statement is:

> Source at the new commit has a clean scan outcome and artifact A has been built. Replacing artifact B across the full target scope has not yet completed deployment.

Do not record "production remediated" simply because the PR merged.

After rollout, verify:

| Question | Evidence |
| --- | --- |
| Is it artifact A? | Deployment record and artifact identifier |
| Do service/version match? | Telemetry/runtime metadata |
| Are old versions still running? | Inventory or appropriate audit source |
| Is behavior right? | Tests, errors, and user outcomes |
| Any latency regressions? | Metrics/traces on relevant flows |
| Which scope lacks observation? | Note instance groups or traffic |

If runtime telemetry is insufficient, use another verified audit source and record limits. Do not pursue a "clean" screen by dropping filters or renaming services.

## 24. When Expanding to Other Component Types

SAST and SCA do not cover every issue in a system.

| Need | Capability Type to Explore |
| --- | --- |
| Secrets committed to repository | Secret scanning |
| Infrastructure configuration in code | IaC security |
| OS packages or container images | Infrastructure-appropriate vulnerability management |
| Application paths at runtime | Runtime code analysis or matching application protection |
| Attack behavior | Appropriate runtime detection sources |
| Cloud permissions or deployment configs | Posture/configuration assessment for that scope |

This table guides question selection, not a mandate to turn on all products.

Do not use application library SCA results to conclude container images have no vulnerabilities. Do not use SAST to conclude live cloud configurations are sound merely because the repository contains some infrastructure code.

Every expansion needs redefining target, coverage, permissions, data sources, and owners. A sound observability program states which parts have evidence and which do not, rather than using one word "security" for the whole system.

## 25. Manage Data and Costs by High-Value Scope

Code findings can contain file paths, code snippets, and sensitive context. Dependency inventories can also reveal application architecture.

When designing expansion, decide:

- Which repositories/services need to participate.
- Who needs to read findings and code snippets.
- Where tools run.
- Which data is sent or stored.
- Scan duration and pipeline impact.
- Owners of credentials and integrations.
- Who triages findings and confirms fixes.
- Product usage/billing under actual configuration.

Do not infer Code Security costs from CI Visibility or Log Management pricing models. Check current terms and organizational scope before broad rollout.

A pilot is valuable when both data and data consumers exist. Generating thousands of unowned findings does not constitute improving remediation workflows.

Prioritize actionable metrics:

| Governance Metric | What It Helps Decide |
| --- | --- |
| Repositories with valid scans | Actual coverage |
| Triaged findings | Intake capacity |
| Findings tied to owners/services | Remediation path |
| Time to verified fix | Process effectiveness |
| Recurring findings | Fix and deployment quality |
| Failed scans or missing scope | Data gaps |
| Runtime still on old versions | Incomplete rollout |

Total finding counts rising can reflect expanded coverage or new advisories, not worsening code quality. Total counts dropping can reflect missing scan data, not completed fixes.

## 26. Exercise: Choose One Verifiable Expansion Need

Use a permitted learning repository or dataset. You do not need to introduce a real vulnerability into production.

### Step 1: Write the Question

Pick one question: pattern in first-party code, dependency with an advisory, or service still running an old version.

### Step 2: Choose the Right Source

Explain why SAST, static SCA, or runtime SCA applies. Note which source cannot fully answer the question.

### Step 3: Define Scope and Compatibility

Record repository, commit, language/package manager, or service/SDK. Verify supported input data.

### Step 4: Build a Permission Table

Distinguish reading source, uploading results, PR comments, and merge policies. Include only features within exercise scope in the plan.

### Step 5: Read One Result

Use an existing finding or a tool-supported sample result. Record scan status, scope, and evidence; do not copy only severity.

### Step 6: Build the Traceability Chain

Link finding to commit, run, and artifact/service where data permits. Unlinked gaps must be flagged.

### Step 7: Propose Remediation

State planned change, tests to verify, and verification criteria. For transitive dependencies, inspect resolution paths; for SAST, preserve valid behavior.

### Step 8: Write Completion Criteria

Separate "source fixed", "artifact built", "deployment applied", and "runtime verified". If performing analysis only, clearly note unexecuted steps.

The exercise deliverable is an expansion decision record and a triage example another person can review.

## 27. Conclusions That Need Adjustment

| Overbroad Conclusion | Better Phrasing |
| --- | --- |
| "Pipeline is green so code is secure" | Configured steps passed; check which check types actually exist |
| "SAST has a finding so we were attacked" | Issue needs triage; exploitation requires separate evidence |
| "Zero findings means zero vulnerabilities" | Nothing detected within that scan's scope/rules/data |
| "Dependency in repo is definitely in production" | Must link to artifact and deployment |
| "Not seen in runtime so ignore it" | Check coverage and loading conditions before concluding |
| "Bumped one version line so old version is gone" | Check resolution, artifact, and runtime |
| "PR comment will automatically block merge" | Active gate and SCM policy are required |
| "Scan errored but pipeline is green so it passed" | No scan conclusion exists for that commit |
| "PR merge means production remediation complete" | Verify deployment and scope still running old versions |
| "Severity is the sole remediation order" | Combine accurate finding with context and policy |
| "Fewer findings is always better" | Check coverage, advisory freshness, and data status |
| "Turning on all scanners finishes expansion" | Requires owners, triage, and outcome verification criteria |

The relationship between observability and Code Security is useful when each source keeps its role: scans locate issues within analysis scope, CI ties checks to changes, tests guard behavior, and runtime confirms active components and operational outcomes. Expanding around a clear question and preserving that evidence chain helps teams resolve findings on solid ground instead of merely generating another alert list.
