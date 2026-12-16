# Reconciling Precedence Order Between UI Configuration and CI Parameters

In a continuous code quality inspection system, a single analysis can receive configuration from multiple sources: the platform's administration UI, organization- or project-level settings, configuration files in the repository, build plugins, pipeline environment variables, and parameters passed directly to the scanner. These sources can all declare the same attribute—such as source scope, exclusions, branch, pull request, report path, or quality gate wait mode. If values differ, the tool must select one effective value according to the product's precedence rules.

Reconciling the precedence order between UI configuration and CI parameters helps teams know **which value is actually applied**, why it overrides other values, and who has permission to change it. This is especially important when operating across multiple repositories, runners, and branches. A UI setting may be overridden by CI for a specific run; conversely, a policy managed on the server may prevent the pipeline from changing it. Exact rules depend on the product, version, parameter type, and integration method.

Do not assume a single precedence order applies to all configurations. Classify each setting type, verify platform behavior, test when conflicts occur, and record the effective configuration of each analysis run. That way, teams avoid a situation where the UI displays one policy while the pipeline executes another configuration without anyone noticing.

## Why Reconcile UI Configuration and CI Parameters?

The administration UI is typically used to set centralized policies such as quality profiles, active rules, quality gates, or project defaults. CI, on the other hand, must pass specific information for each analysis run: project key, branch/PR, source/test paths, coverage reports, encoding, build output paths, scanner mode, or result wait timeout.

When the same attribute is declared in multiple places, the following situations can occur:

- The UI sets source scope to the **src** directory, while CI parameters specify **app/src**.
- A repository configuration file excludes the **generated** directory, while the pipeline adds a different exclusion.
- The UI assigns a standard quality profile, yet operators think a CI variable can select another profile.
- The pipeline sends branch or pull request metadata that does not match the revision being built.
- CLI arguments override values in a configuration file, yet logs do not show which source won.
- One runner uses a new template while another runner still uses old parameters.
- A UI change has not taken effect due to caching, permissions, or the project using another configuration.
- Tokens or sensitive parameters are passed on the command line and accidentally appear in logs.

Without knowing the effective value, teams struggle to explain why two pipelines analyzing the same repository produce different results. This directly affects coverage, duplication, complexity, findings, quality gates, and comparability across runs.

Configuration reconciliation helps:

1. Identify the authoritative source for each setting type.
2. Detect conflicts between UI, repository, build tool, and CI.
3. Ensure pipelines enforce consistent policies.
4. Reduce the risk of unintended overrides or unreviewed configuration changes.
5. Produce evidence to trace an analysis result.
6. Separate configuration errors from actual source code defects.

## Distinguishing UI Configuration and CI Parameters

In this lesson, **UI configuration** refers to settings managed through the web UI of the analysis platform or related governance system. **CI parameters** are values passed by the pipeline to the scanner, build plugin, or integration step when executing an analysis run.

The two sources have distinct roles:

| Source | Characteristics | Examples |
|---|---|---|
| Organization/server UI | Shared across multiple projects, controlled by administrators | Default rules, global policies, integration settings |
| Project UI | Bound to a specific project | Assigned quality profile, selected quality gate, project settings |
| Repository config file | Can be version-controlled alongside source code | Source/test paths, exclusions, encoding, report paths |
| Build plugin/task | Tied to the build lifecycle and metadata | Project metadata, modules, bytecode, analysis tasks |
| CI environment variables | Environment- or run-specific values, usually managed in a secret/variable store | Token, server URL, branch context, report paths |
| CLI arguments | Values passed directly when invoking the scanner | Overriding certain analysis properties, enabling gate wait mode |
| Tool default values | Used when no source specifies a value | Default encoding or default scanner behavior |

Not every product supports all sources. Some platforms disallow selecting quality profiles via CLI; some accept analysis parameters from multiple layers; some build plugin integrations have their own precedence rules. Verify documentation for the exact product and version before establishing a policy.

### Persistent Configuration vs. Run-Scoped Parameters

UI configurations usually persist over time and affect subsequent analyses until changed. CI parameters normally apply only to a single pipeline or job. However, CI variables can originate from project settings, group settings, organization variables, reusable workflows, or shared templates, so they can still have broad scope.

A parameter passed from CI is not necessarily temporary from a governance standpoint. If it lives in a shared template, it can affect hundreds of repositories. Therefore, document both **where it is declared** and its **applicability scope**.

### Analysis Execution Configuration vs. Quality Policy

Distinguish two major groups:

- **Analysis execution configuration:** tells the scanner where to find code, which reports to read, which branch/PR metadata to use, and how to connect to the server.
- **Quality policy:** determines which rules apply, severity levels, quality profiles, quality gates, new code definitions, and evaluation conditions.

The first group often takes parameters passed from the repository or CI. The second group is usually governed centrally on the platform via the UI or controlled APIs. Some products support overriding parts of policy via analysis parameters, but never assume that applies to every product.

## There Is No Universal Precedence Order for All Attributes

A common illustrative model for analysis parameters is:

1. Scanner default values.
2. Global server settings.
3. Project-level server settings.
4. Configuration files in the repository.
5. Parameters from build plugins or environment variables.
6. Command-line arguments passed directly.

This model only illustrates how multiple layers can compete. **It is not a universal standard across all products.** Some platforms rank environment variables differently, some products prioritize project UI over configuration files, some attributes cannot be overridden from CI, and some are fetched solely from the server after the scanner authenticates.

Therefore, teams must build a dedicated precedence table per setting type and per product. If vendor documentation is unclear, test in a sandbox environment with intentionally differing values and inspect the effective configuration.

### Determining Precedence per Setting

For each setting, answer:

1. Is the setting execution configuration or quality policy?
2. Which sources are allowed to declare this setting?
3. When multiple values exist, which source wins according to product documentation?
4. Is the value inherited from the organization level down to the project?
5. Can the setting be locked so CI cannot override it?
6. If a value is invalid or conflicting, does the pipeline fail, warn, or fall back?
7. Is there a log or API showing the effective value and its provenance?

If the answers for a critical setting cannot be determined, do not use that setting as a gate condition until it is verified.

## Classifying Settings Before Comparing

A classification table helps avoid comparing two attributes with different roles by mistake.

| Setting group | Examples | Possible management sources | Questions to verify |
|---|---|---|---|
| Project identity | Project key, organization, project ID | UI, repository config, CI | Which value identifies the analyzed project? |
| Server connection | Server URL, endpoint, certificate | CI, runner config, integration UI | Can any source override the endpoint? |
| Source scope | Source roots, test roots, inclusions/exclusions | UI, config file, build/CLI | Are scopes merged or does one value replace another? |
| Build metadata | Bytecode, compile database, module paths | Build tool, CI | Does the scanner require a prior build or infer it? |
| Coverage/reports | Report path, format, test reports | Config file, build tool, CI | Which report is read and does it match the exact revision? |
| SCM/branch/PR | Branch name, PR key, base/head revision | CI integration, scanner parameters, SCM | Which metadata is treated as the primary source? |
| Rules/profiles | Active rules, profile assignment, parameters | Usually UI/server | Is CI allowed to override? |
| Quality gate | Gate assignment, conditions, thresholds | Usually UI/server | Does the pipeline just wait for results or can it choose the gate? |
| New code definition | Reference branch, version, date | Usually project/server policy | Can CI pass a different baseline? |
| Execution behavior | Wait for gate, timeout, fail-on-error | CI/CLI/plugin | Which value controls job waiting and exit codes? |
| Authentication | Token, client secret, certificate | Secret store / CI secure variable | Can it leak in logs or command history? |

The word "usually" in the table is not a guarantee across all products. Verify via documentation and concrete testing.

## Common Precedence Patterns for Analysis Parameters

For pure analysis parameters, some tools allow a more specific layer to override a more general layer. For example, a parameter set in a repository config file may be replaced by an argument passed directly in the scanner command. A project-level UI setting may override a global value. However, some settings merge as lists—such as multiple path exclusions—or are inherited hierarchically.

Thus, distinguish combination semantics:

- **Override:** a value from a higher-precedence source completely replaces one from a lower source.
- **Merge/append:** values from multiple sources are combined.
- **Inheritance:** a project receives defaults from the organization level if no project value is set.
- **Immutable/server-managed:** only an authoritative server source can change it.
- **Computed:** the tool derives the value automatically from the CI provider or repository metadata.
- **Fallback:** if a higher-precedence source provides no valid value, the tool uses the next source or default.

Do not infer from two lists appearing in logs that they were merged. Some scanners log only the final value after replacement, while others log only input values. Use documentation or controlled experiments to confirm semantics.

### Illustrative Override Example

Suppose a repository has this configuration:

~~~properties
analysis.sources=src/main
analysis.tests=src/test
analysis.exclusions=**/generated/**
~~~

The pipeline invokes the scanner with:

~~~text
scanner \
  -Danalysis.sources=services/orders/src \
  -Danalysis.exclusions=**/generated/**,**/fixtures/**
~~~

If the product specifies that CLI arguments override properties of the same name in the config file, the effective source root will be **services/orders/src**. Exclusions may be replaced by the new list or merged, depending on product semantics. Do not assume `generated` remains excluded merely because it is in the repository file; check how the parser handles lists and delimiters.

This example only illustrates a conflict. Property names and precedence order must be replaced with the real syntax of the scanner your team uses.

## Distinguishing UI Policy from CI Parameters

A common mistake is assuming every setting visible in the UI can be changed via CI parameters, or that every CI parameter can alter server-side policy.

### Quality Profile and Rule Activation

A quality profile determines the rule set applied to a language or project. Rules can have severities, parameters, and active/inactive states. These settings are usually managed centrally on the server to ensure project analyses follow the same policy.

CI may pass certain information so the scanner knows the project, branch, or analysis mode. That does not mean the pipeline is allowed to swap profiles or disable rules. If a product supports selecting profiles via parameters, document permissions, precedence, and audit trails. Otherwise, profile changes must go through the UI or administrative API.

### Quality Gate and Evaluation Conditions

A quality gate holds conditions such as coverage on new code, count of new issues, or other metrics. Distinguish:

- **Gate assignment:** which quality gate the project is assigned to.
- **Gate conditions:** thresholds and metrics used for evaluation.
- **Gate evaluation:** pass/fail/error outcome of an analysis run.
- **CI wait behavior:** whether the pipeline waits for the gate result, max wait time, and how exit codes are handled.

CI parameters can control waiting or how the pipeline reacts, but do not necessarily have permission to change gate assignment or conditions. For example, a flag requesting to wait for the quality gate only instructs the job to wait for results; it does not alter the project's coverage threshold.

### New Code Definition

The new code definition determines which portion of code is used to evaluate certain quality gate conditions. This is typically part of project policy. If CI passes different baseline or branch metadata, know which value the platform uses and whether it alters how new code is computed.

Do not alter the baseline just to make a quality gate pass. Baselines must reflect agreed policy and be governed under control.

### Comparison Table

| Question | UI/Server configuration | CI parameters |
|---|---|---|
| Which profile does the project use? | Usually where the profile is assigned | Only override if explicitly supported by the product |
| Which rules are enabled? | Usually managed in the profile | Do not assume CI can toggle rules arbitrarily |
| Which quality gate does the project use? | Usually where the gate is assigned | CI usually receives results or controls waiting |
| What is the gate's coverage threshold? | Usually where gate conditions are managed | Do not assume scanner CLI can change thresholds |
| Which source directory does the scanner read? | May have defaults or project settings | CI/config files typically provide build-specific scope |
| Where is the coverage report located? | May have a project default | Build/CI typically knows the exact artifact path |
| Does the pipeline wait for the gate? | UI may have integration settings | CI/CLI typically controls wait behavior |

## Building a Formal Precedence Matrix

Do not just write a single line saying "CLI has highest precedence." Build a matrix for each attribute, because precedence and override permissions can vary.

| Setting | Global UI | Project UI | Repository config | Build plugin | CI variable | CLI | Authoritative source |
|---|---|---|---|---|---|---|---|
| Project identity | Default | Can set | May exist | Can pass | Can pass | Can pass | Per product rules; must match registered project |
| Source scope | May exist | May exist | Commonly used | Can pass | Can pass | Can pass | Verify merge/override behavior per product |
| Coverage report path | Rarely sole source | May exist | Can set | Usually known from build | Can pass | Can pass | Build/CI of the current revision |
| Quality profile | Usually has default | Usually assigned here | Should not assume | Should not assume | Should not assume | Only if product supports | Server-side policy or governed API |
| Quality gate assignment | May have default | Usually assigned here | Should not assume | Should not assume | Should not assume | Only if product supports | Server-side policy or governed API |
| New code baseline | May have default | Usually configured at project | Can declare some metadata | Can pass branch context | Can pass branch context | Can pass branch context | Per product's server/SCM semantics |
| Wait for gate | May have integration | May have integration | Can set | Can set | Can set | Usually has control flag | CI invocation per pipeline config |
| Authentication token | Should not store in broad-view UI | Should not store in plain text | Do not commit to repo | Avoid hardcoding | Secret store | Secret injection | Secret manager / CI secure variable |

"May" cells must be converted into verified states for the specific product: **Supported**, **Not supported**, **Overrides**, **Merges**, **Inherited**, **Computed**, or **Unknown**. Do not leave Critical settings as Unknown in production deployments.

### Precedence Registry Template

Teams can maintain a configuration registry as follows:

~~~yaml
configuration_registry:
  product: quality-platform
  verified_version: "version-tested-by-team"
  settings:
    - key: analysis.sources
      category: analysis-scope
      authoritative_source: repository-or-ci
      precedence:
        - scanner-default
        - organization-ui
        - project-ui
        - repository-config
        - ci-parameter
        - cli-argument
      resolution: override
      conflict_action: warn-and-record
      owner: build-platform

    - key: quality.profile
      category: server-policy
      authoritative_source: project-ui
      precedence:
        - organization-default
        - project-assignment
      resolution: inheritance
      conflict_action: reject-unsupported-override
      owner: code-quality-governance

    - key: quality.gate
      category: server-policy
      authoritative_source: project-ui
      precedence:
        - organization-default
        - project-assignment
      resolution: inheritance
      conflict_action: reject-unsupported-override
      owner: code-quality-governance
~~~

This is an illustrative internal schema. Do not copy the order in this example to a product before verifying it. The registry should record reference documentation version, test date, test environment, and verifier. Re-verify documented precedences when upgrading the scanner or server.

## Choosing an Authoritative Source for Each Configuration Group

Configuration is easier to govern when each setting has a pre-defined primary source. Other sources should supply values only for a clear purpose.

### Centralized Policy on UI/Server

Typically appropriate for:

- Quality profiles and rule activation.
- Quality gate assignment and gate conditions.
- New code definitions if centrally managed by the platform.
- Access permissions, project governance, and audit.
- Organization-wide policies.

The advantage is administrators can update policy uniformly without editing numerous repositories. The risk is UI changes can impact many projects at once without code-level review. Permissions, change history, approvals, and policy version traceability are needed.

### Repository-Based Configuration

Typically appropriate for:

- Source/test roots tied to project structure.
- Exclusions for generated code or non-source directories.
- Reproducible encoding and report paths.
- Module configuration and build metadata.

Placing settings in the repository keeps configuration tied to the revision, reviewed via pull requests, and reproducible on both developer machines and CI. However, do not store tokens or secrets here. Also avoid letting every repository alter centralized security policies if the organization wants a shared baseline profile.

### CI Parameters and Shared Templates

Typically appropriate for:

- Environment-specific server endpoints.
- Tokens injected from a secret store.
- Branch/PR metadata provided by the CI provider.
- Post-build artifact paths.
- Quality gate wait modes and timeouts.
- Parameters that must vary by job or runner.

CI templates standardize how scanners are invoked. However, if templates contain many overriding parameters, repositories may struggle to understand why results differ from UI settings. Provide secret-filtered effective logs, precedence documentation, and drift checks.

### Avoid Declaring the Same Setting in Multiple Places Unnecessarily

If a project key is declared in a repository file, a CI template, and the CLI, the three values can diverge. It is better to pick one primary source and pass the value only from there. If multiple layers are unavoidable, specify precedence and check for conflicts before running the scanner.

## Configuration Conflict Resolution Process

When discovering differences between UI and CI settings, do not arbitrarily edit one side. Follow these steps:

1. Identify the setting key and setting category.
2. Gather all sources that can provide a value.
3. Check inheritance scopes: global, organization, project, repository, branch, or job.
4. Consult precedence rules for the exact product/version.
5. Determine the effective value and winning source.
6. Check whether the winning value aligns with goals and policy.
7. If the winning source is inappropriate, fix it at the authoritative source.
8. Remove duplicate declarations or clarify why an override is needed.
9. Re-run on the same commit and confirm effective configuration.
10. Record the result, owner, and change in the audit trail.

If precedence cannot be determined, do not guess. Create a sandbox test project, intentionally set differing values, and verify via logs/APIs or analysis results. For settings affecting security policies, quality gates, or source scope, pause promotion to production until resolved.

## Example 1: UI and CI Set Different Source Scopes

A project has a default source root of **src** in the UI. The repository config file specifies **src/main**. The pipeline passes **services/payment/src**.

Before concluding the scanner missed files, the team should determine:

- Is the setting supported across all three sources?
- Is the UI value a default or a project override?
- Is the repository config read from the current working directory?
- Does the CLI override or merge path lists?
- Is the scanner running from the repository root or a module directory?
- Do logs show how many files were indexed and which files were excluded?

If the CLI overrides the config file, the effective source root may be **services/payment/src**. If values are merged, the scope may be broader than intended. The actual outcome must be confirmed via effective config or the list of files indexed by the scanner.

After verification, pick a single primary source for source scope. In monorepos, module-specific source roots can be passed from build/CI, provided each module's value is clearly documented.

## Example 2: UI Assigns Quality Profile While CI Passes a Profile Parameter

A project is assigned the **secure-default** profile in the UI. The pipeline passes a hypothetical parameter **quality.profile=legacy-profile**.

There are three possibilities:

1. The product does not support that parameter; the CI value is ignored or causes an error.
2. The product allows profile overrides; the CI profile may be applied for that run.
3. The parameter is only valid in a specific mode or edition.

Results cannot be inferred from the variable name alone. The team must read version-specific documentation and test in a sandbox project. If profiles are centralized policy, remove unsupported parameters from CI templates and verify the effective profile in analysis metadata.

## Example 3: Quality Gate Assignment and Result Wait Flag

A project is assigned the **new-code-policy** gate in the UI. The pipeline enables a flag requiring it to wait for the quality gate before completing the job.

These two settings have different purposes:

- The UI determines which gate evaluates the project and what the gate conditions are.
- CI determines whether the job waits for the gate result and how to handle the returned status.

If the pipeline does not wait, the job may finish before the gate is evaluated, depending on the integration. That does not mean the project passed. If the pipeline waits and the gate fails, the job should reflect failure per policy. Verify timeout behavior, connection errors, and pending states to avoid turning "no result received" into a pass.

## Example 4: CI Parameters Alter the Baseline

The UI defines new code relative to reference branch **main**, yet the pipeline passes incorrect branch metadata or an old base SHA. The scanner may compute the diff incorrectly, leading to unexpected new code finding counts and new code coverage.

The team should check:

- Did CI check out the exact head commit?
- Were the base branch and merge base supplied accurately?
- Did a shallow clone omit SCM history?
- Was PR metadata leaked from another job's variables?
- Did the server use the configured reference branch or the value passed by CI?

Never alter the baseline arbitrarily to make the quality gate pass. Fix the metadata, re-run on the exact commit, and record head, base, and analyzed revisions.

## Example 5: Parameters Differ Between Two Runners

Two runners use the same repository and scanner version, yet one runner reads CI variables from an organization-level group while the other reads project-level variables. Exclusion values or report paths differ.

To find the root cause:

- Compare template/job definitions.
- Check variable inheritance and protected variable scopes.
- Record non-sensitive values after resolution.
- Compare working directories and artifact paths.
- Inspect the actual normalized scanner command.
- Cross-check analyzed file counts and imported reports.

Create a versioned shared template and a preflight step to detect missing or policy-violating overrides of required variables.

## Verifying Precedence Through Controlled Experiments

When documentation is unclear or behavior changes across versions, run a small experiment instead of testing directly on a production project.

### Experiment Design

1. Create a test project with minimal source code and no sensitive data.
2. Pick an observable setting, such as source root or exclusions.
3. Set value A in the UI.
4. Set value B in the repository config.
5. Set value C via CI variable or build plugin.
6. Set value D via CLI if supported by the product.
7. Run the scanner and collect effective configuration, logs, and actually indexed files.
8. Vary one source at a time to determine override/merge/inheritance relationships.
9. Repeat on the exact server/scanner version and pipeline type to be used.
10. Record findings in the precedence registry.

Do not change multiple sources simultaneously and infer the winner from the final outcome. Vary only one variable per test so relationships can be isolated.

### Sample Test Matrix

| Test | UI | Repository | CI | CLI | Objective |
|---|---|---|---|---|---|
| T1 | A | Unset | Unset | Unset | Determine UI/default value |
| T2 | A | B | Unset | Unset | Test UI vs. config file |
| T3 | A | B | C | Unset | Test CI vs. previous two sources |
| T4 | A | B | C | D | Test CLI vs. CI |
| T5 | A | B | C | Unset | Test whether lists merge or override |
| T6 | Unset | Unset | Unset | Unset | Determine default/fallback |

For server-managed settings such as quality profiles or gates, only test overrides if documentation permits them. Do not intentionally pass unsupported parameters into production pipelines.

## Inspecting Effective Configuration and Provenance

Analysis results should be accompanied by information showing which configuration was applied. Depending on the product, this may come from:

- Scanner logs in debug mode.
- Analysis run summaries.
- APIs returning project/analysis metadata.
- CI job summaries.
- Pipeline-generated report manifests.
- Server-side configuration audit logs.

Not every scanner prints the source of each value. If the tool does not provide provenance, the team can generate a manifest beforehand, record resolved CI values, and reconcile against server settings. Ensure tokens and secrets are never logged.

### Effective Configuration Manifest

An internal manifest may record:

~~~yaml
analysis_run:
  id: ci-run-1842
  repository: commerce-platform
  revision:
    head: 8f4c2a1
    base: 91d0b73
  scanner:
    name: scanner-cli
    version: 6.x-tested
  configuration:
    project_key:
      effective_value: commerce-payment
      source: ci-template
      precedence_rule: verified-for-product-version
    sources:
      effective_value:
        - services/payment/src
      source: ci-module-parameter
      precedence_rule: verified-cli-over-repository
    quality_profile:
      effective_value: secure-default
      source: project-server-assignment
      precedence_rule: server-managed
    quality_gate:
      effective_value: new-code-policy
      source: project-server-assignment
      precedence_rule: server-managed
    wait_for_gate:
      effective_value: true
      source: ci-template
  inputs:
    coverage_report_status: complete
    scm_metadata_status: complete
  secrets:
    token: "[REDACTED]"
~~~

This is an example manifest, not a standard scanner format. Record only values necessary for traceability. For secrets, record only the variable name or injection status; never record actual values, even in private artifacts.

### Record Both Value and Source

Saving only the effective value is insufficient when explaining why it was chosen. Record:

- Setting key.
- Sanitized effective value.
- Supplying source.
- Verified precedence rule.
- Applicability scope.
- Tool/server version.
- Resolution timestamp.
- Responsible person or pipeline.

If a value is merged from multiple sources, record the list of sources and merge order. This is especially important for exclusions, rule parameters, or path lists.

## Detecting Configuration Drift

Configuration drift occurs when projects or pipelines meant to share the same policy differ in practice. Drift can arise from:

- Administrators editing the UI directly without updating standard configurations.
- A repository keeping an outdated configuration file.
- A CI template being forked and missing updates.
- Environment variables differing across runners.
- Different scanner versions parsing settings differently.
- New projects not being assigned the right profile/gate.
- Branch or PR pipelines using different parameters than the main branch pipeline.

### Useful Drift Checks

- Compare profile/gate assignments across projects of the same type.
- Compare hashes or versions of repository configs.
- Compare scanner versions and CI template versions.
- Inspect effective config of representative pipelines.
- Detect critical settings declared in multiple places.
- Detect CI variables that are unused or ownerless.
- Check for projects lacking a clear baseline or scope.

Not every difference is drift. A module may legitimately need custom source scope or exclusions. Valid differences require justification, an owner, and documentation; unexplained differences are signals that need action.

## Permissions and Configuration Change Controls

Because the UI can affect multiple projects and CI templates can affect multiple repositories, change permissions must be clearly separated.

| Role | Responsibilities |
|---|---|
| Platform administrator | Manage servers, permissions, integrations, and global configs |
| Quality governance owner | Manage quality profiles, gates, rule policies, and new code standards |
| Repository maintainer | Review configuration files tied to code and module structure |
| CI/platform engineer | Manage templates, environment variables, runners, and scanner invocations |
| Security owner | Approve security policies, secret handling, and risky exceptions |
| Developer/team owner | Confirm project scope, remediate findings, and flag unsuitable configs |

Do not grant global admin privileges to all developers just so they can change a source path. Likewise, do not give pipelines credentials with policy-editing rights if the pipeline only needs to submit analysis results.

### UI Changes Require Auditing

When changing a quality profile, gate, or project assignment, record:

- Before and after values.
- Actor who made the change.
- Reason and related ticket/PR.
- Scope of affected projects.
- Effective timestamp.
- Rollback plan.
- Post-change verification results.

If the product has an administrative API, changes can be routed through Infrastructure-as-Code workflows or reviewed administrative jobs. Do not use APIs to bypass audits or approval gates.

### CI Parameter Changes Require Review

Changes in templates or scanner parameters can alter analysis scope and gate outcomes. Review them like critical build changes:

- Who requested the change?
- Which settings are affected?
- Does the source precedence change?
- Does it impact all repositories using the template?
- Was it tested on a sandbox project?
- Can it be rolled back quickly?

## Protecting Secrets When Passing CI Parameters

Tokens and credentials are a special case. Do not place secrets in widely viewable UIs, repository config files, or command lines in ways that expose them in process logs.

Practices to apply:

- Store tokens in a secret manager or CI secure variable store.
- Use least privilege needed for analysis submission.
- Do not commit tokens to repositories.
- Avoid echoing full command lines if they contain secrets.
- Use masking mechanisms and inspect logs after runs.
- Rotate tokens according to policy.
- Revoke tokens when pipelines or projects are retired.
- Exclude secrets from effective configuration manifests.

If the scanner supports reading tokens from environment variables or secure files, prefer the vendor-recommended approach. Passing tokens via CLI can expose them in process listings or logs in some environments; evaluate your exact deployment setup.

## Handling Errors and Conflicts by Severity

Not every configuration conflict should fail the pipeline. Responses should match impact severity:

| Situation | Suggested response |
|---|---|
| Project key does not match permitted project | Fail early, avoid analyzing the wrong project |
| Scanner cannot determine winning source for source scope | Fail or require verification in a test environment |
| Quality profile/gate altered against policy | Block promotion or raise governance error |
| Coverage report path does not exist | Mark missing/error; do not treat coverage as 0 or pass |
| Branch/PR metadata missing | Raise error or run in a clearly defined fallback mode |
| Optional CI variable missing | Use approved fallback and log it |
| Scanner version outside supported range | Fail preflight or warn per policy |
| Non-critical style setting duplicated | Warn and schedule configuration cleanup |

For settings that could omit code or weaken security policies, prefer failing closed or requiring verification. For settings that do not affect result trustworthiness, you can warn and continue using an approved fallback.

## Configuration Preflight Process in CI

Before invoking the scanner, the pipeline can execute a preflight step to verify required values and their sources.

Preflight should:

1. Verify project/repository identity.
2. Verify scanner version and endpoint.
3. Check branch/PR metadata and revision.
4. Read repository config file from the correct working directory.
5. Resolve required CI variables.
6. Determine which settings are overridden and which source won.
7. Validate source/test paths and report paths.
8. Confirm quality profile/gate assignment via API or metadata if available.
9. Verify secrets are injected without printing their values.
10. Write a sanitized manifest with sensitive data removed.
11. Halt the pipeline if unresolved critical conflicts exist.

### Preflight Pseudocode Example

~~~text
load repository configuration
load approved CI template parameters
load server-managed project policy metadata

for each required setting:
    candidates = collect values from allowed sources
    rule = lookup verified precedence for this product version
    effective = resolve(candidates, rule)

    if effective is missing or invalid:
        fail preflight with setting name and source details

    if conflict violates governance policy:
        fail preflight and report the conflicting sources

    record sanitized effective value and winning source

verify project, revision, scope and required reports
write sanitized analysis manifest
start scanner
~~~

This pseudocode describes governance logic, not runnable commands. Implement it using scripts or existing CI features while ensuring logs contain no tokens or secrets.

## Handling Precedence Changes During Tool Upgrades

Upgrading a scanner, server, or plugin can change:

- Parameter names or syntax.
- Supported configuration sources.
- Override order.
- List merge behavior.
- How branch/PR metadata is inferred.
- Default values.
- How invalid parameters are handled.

Before upgrading:

1. Record current scanner/server/plugin versions.
2. Save the precedence registry and manifests of representative pipelines.
3. Read release notes and migration guides.
4. Run the conflict matrix on a sandbox project.
5. Compare effective configuration between old and new versions.
6. Check scope, findings, coverage, and quality gates on the same commit.
7. Update templates/configs if behavior changed.
8. Review and approve the updated precedence registry.
9. Pilot on a few repositories.
10. Expand after results and audits are confirmed.

Do not verify merely that the scanner exited successfully. The scanner may run using a different source scope or ignore an old parameter without failing the job.

## Common Mistakes

- **Assuming CLI always takes highest precedence:** overlooks server-managed settings or product-specific rules.
- **Assuming UI always beats CI:** fails to realize analysis parameters can override project settings.
- **Applying one order to all settings:** fails to distinguish overrides, merges, inheritance, and computed values.
- **Confusing quality gate with the wait flag:** waiting for results does not mean the pipeline chooses or modifies the gate.
- **Confusing profile assignment with scanner mode:** a runtime parameter does not necessarily swap rule policies.
- **Declaring the same setting in multiple places:** creates hard-to-trace conflicts.
- **Not checking working directory:** scanner reads the wrong config file or report path.
- **Ignoring inherited variables:** group/project variables give runners unexpected values.
- **Not saving effective configuration:** unable to explain results weeks later.
- **Printing full command lines:** can expose tokens or credentials.
- **Treating missing reports as zero metrics:** quality gates can evaluate wrongly.
- **Skipping post-upgrade testing:** precedence or defaults change silently.
- **Editing UI directly to force a pipeline pass:** alters policy without review.
- **No owner for CI templates:** repositories gradually drift out of alignment.
- **Not distinguishing valid differences from uncontrolled drift:** either blocks needed customization or misses dangerous deviations.

## Practical Precedence Governance Workflow

A concise workflow to keep configurations consistent:

1. **Inventory settings:** list attributes across UI, repository, build tool, and CI.
2. **Classify:** identify each as execution config, server policy, secret, or metadata.
3. **Choose authoritative source:** assign an owner and scope to each setting.
4. **Verify precedence:** read docs and test on the exact product version.
5. **Document in registry:** record precedence, override/merge semantics, conflict action, and evidence.
6. **Standardize declarations:** remove duplicates or establish deliberate override mechanisms.
7. **Add preflight:** catch missing, invalid, and conflicting settings before the scanner runs.
8. **Save effective config:** log sanitized values, winning sources, and analysis ID.
9. **Audit for drift:** periodically compare UI policies, repo configs, and CI templates.
10. **Review changes:** require approvals when altering scope, profiles, or gates.
11. **Re-test after upgrades:** re-run the precedence matrix and compare on the same commit.
12. **Review permissions:** restrict who can edit policies, templates, and secrets.

## UI and CI Reconciliation Checklist

- [ ] Confirmed exact product, server version, scanner version, and plugin version.
- [ ] Inventoried critical settings declared across UI, repository, build tool, and CI.
- [ ] Classified every setting as execution config, server policy, secret, or metadata.
- [ ] Assigned an authoritative source and owner for each setting.
- [ ] Verified precedence via documentation or controlled experiments.
- [ ] Distinguished override, merge, inheritance, computed, and fallback behaviors.
- [ ] Verified active quality profile and rule activations.
- [ ] Verified quality gate assignment and gate conditions.
- [ ] Distinguished gate assignment from CI gate-waiting behavior.
- [ ] Confirmed source/test scope, exclusions, and report paths match the analyzed repository.
- [ ] Verified branch, PR, base/head SHA, and new-code baseline.
- [ ] Eliminated duplicate parameters and unexplained overrides.
- [ ] Configured preflight to catch missing required settings or critical conflicts.
- [ ] Stored effective configuration alongside analysis ID and winning sources.
- [ ] Verified manifests and logs contain no tokens, passwords, or secrets.
- [ ] Established ownership, review, and auditing for UI and CI template changes.
- [ ] Scheduled drift checks across projects, runners, and branch pipelines.
- [ ] Re-verified behavior when upgrading scanners, servers, or plugins.

## Conclusion

Reconciling precedence order between UI configuration and CI parameters tells teams which value actually governs each analysis run and who is authorized to change it. Distinguish execution settings—such as source scope, report paths, and branch metadata—from server-side policies such as quality profiles, rule activation, quality gates, and new code definitions. Precedence can vary by attribute and by product; values can be overridden, merged, inherited, computed, or managed exclusively on the server. Therefore, verify behavior via documentation and controlled experiments, maintain a precedence registry, designate authoritative sources, check for conflicts pre-run, and save secret-sanitized effective configuration along with run provenance. With preflight checks, audits, and drift detection, pipelines apply policies more consistently, and coverage, duplication, complexity, findings, and quality gate outcomes can be clearly explained and traced.
