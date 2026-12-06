# Integrating SAST, Dependency Scanning, and Secret Detection According to Platform Capabilities

A CI/CD pipeline can build and test successfully yet still introduce exploitable code, vulnerable libraries, or credentials into a repository. Software supply chain checks require multiple layers of scanning because each layer targets a different type of risk: SAST analyzes source code written by the development team, Dependency Scanning checks external libraries and packages, and Secret Detection looks for tokens, passwords, or keys committed by mistake.

GitLab provides CI/CD templates to add these security jobs to pipelines. The level of integration depends on the GitLab version, license tier, language type, dependency structure, and how the project runs pipelines. A scan job that completes successfully only indicates that the tool ran; it does not prove that the source code has no vulnerabilities, nor does it block merges by default.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through to building, testing, packaging, and deploying. In the Supply Chain Checks chapter, learners will integrate SAST, Dependency Scanning, and Secret Detection according to platform capabilities, read security reports, manage false positives, handle leaked secrets, and design appropriate release blocking conditions.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish the objectives and scopes of SAST, Dependency Scanning, and Secret Detection.
- Add GitLab security templates to `.gitlab-ci.yml`.
- Identify the requirements for GitLab version, tier, runner, and input files for each scanner.
- Understand the roles of lockfiles, dependency graphs, and CycloneDX SBOMs.
- Read security reports as job artifacts and in the GitLab UI when supported by the tier.
- Distinguish job status from the severity of a security finding.
- Include security scans in merge request pipelines and avoid duplicate pipelines.
- Manage exclusions, false positives, and secret scan history.
- Handle leaked tokens or keys properly when committed.
- Design approval policies or quality gates without bypassing critical findings.

## Three Complementary Layers of Checks

SAST, Dependency Scanning, and Secret Detection do not replace one another. Each tool analyzes a separate data source and detects a distinct group of issues.

| Check Layer | Input Data | Detectable Issues | Examples |
|---|---|---|---|
| SAST (Static Application Security Testing) | Source code and project structure | Security flaws in how code is written or APIs are used | SQL injection, command injection, path traversal, insecure deserialization |
| Dependency Scanning | Supported lockfiles, dependency graphs, or manifests | Packages with known vulnerabilities or risky components | An HTTP library version with a CVE; a transitive package pulling in an exploitable version |
| Secret Detection | File contents, commits, and diffs supported by the scanner | Secrets introduced into the repository | Personal access token, cloud key, private key, password, or webhook token |

## Capabilities by GitLab Tier

The ability to run a scanner and the ability to manage findings in the UI are two different things. The matrix below summarizes current GitLab documentation; verify against your instance version, license, and Self-Managed/Dedicated configuration before designing policies:

| Capability | Free | Premium | Ultimate |
|---|---:|---:|---:|
| Basic SAST using open-source analyzers and downloading JSON reports | Yes | Yes | Yes |
| GitLab Advanced SAST and deep cross-file/cross-function analysis | No | No | Yes |
| SAST findings in merge requests and Vulnerability Management | No | No | Yes |
| SBOM-based Dependency Scanning by GitLab | No | No | Yes |
| Pipeline Secret Detection job and JSON report | Yes | Yes | Yes |
| Secret Detection findings in merge requests, vulnerability reports, and approval workflows | No | No | Yes |
| Secret Push Protection | No | No | Yes |

If the tier only permits generating reports, the team can still download artifacts and process them with separate tools. Do not assume that finding displays, approval policies, or dashboards will appear in every tier.

Integration flow diagram:

~~~mermaid
flowchart TD
    A[Commit or Merge Request] --> B[GitLab CI pipeline]
    B --> C[SAST: analyze source]
    B --> D[Dependency Scanning: analyze dependencies]
    B --> E[Secret Detection: find secrets]
    C --> F[Security reports]
    D --> F
    E --> F
    F --> G[Review findings and remediate]
    G --> H{Meets release policy?}
    H -->|Yes| I[Merge or deploy]
    H -->|No| J[Fix bug, update dependency, or revoke secret]
    J --> A
~~~

Results from all three scanners should be reviewed together. For example, SAST might detect code calling a dangerous API, Dependency Scanning finds the library containing the exploitable implementation, and Secret Detection discovers the token used to access an external system. A single issue may require combining all three layers to assess its actual risk level.

## SAST: Static Source Code Analysis

SAST inspects source code without running the application like an end user. Analyzers search for patterns, data flows, and API calls that could lead to vulnerabilities. Some analyzers only need raw source code; others require bytecode, dependencies, or build outputs for deeper analysis.

Examples of issues SAST can detect:

- User-controlled data concatenated directly into a SQL query.
- Unvalidated parameters passed into a shell command.
- File paths constructed from input without traversal checks.
- Weak passwords or cryptographic algorithms used in code.
- Untrusted data deserialized without controls.
- APIs or libraries used in an insecure manner.

### Enabling SAST via Template

GitLab provides the SAST template:

~~~yaml
include:
  - template: Jobs/SAST.gitlab-ci.yml
~~~

When the pipeline runs, the template adds analyzer jobs suitable for the repository's languages and structure. SAST jobs typically run in the `test` stage. If the project defines a custom `stages` list, ensure the `test` stage exists or configure a stage compatible with the template.

Example integration into a pipeline with validation, build, and deploy steps:

~~~yaml
stages:
  - validate
  - build
  - test
  - deploy

include:
  - template: Jobs/SAST.gitlab-ci.yml

validate:
  stage: validate
  script:
    - ./ci/validate.sh

build:
  stage: build
  script:
    - ./ci/build.sh

unit_test:
  stage: test
  script:
    - ./ci/test.sh

deploy:
  stage: deploy
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

This example shows how to add the template to an existing configuration; do not copy a new `stages` block into the project if the project already has its own stage conventions. Merge the stage list and inspect the merged configuration from all includes.

### Analyzers and Language Scope

The SAST template can select analyzers based on detected languages or frameworks. Support varies across analyzers and GitLab versions. Before considering results complete, verify:

- The repository's languages and frameworks are in the supported list.
- Whether the analyzer needs build artifacts, bytecode, or a dependency cache.
- Main source directories are not excluded from scan scope.
- The Runner can pull the analyzer image and access required dependencies.
- The job actually runs in the pipeline type the team intends to check.

Standard SAST using open-source analyzers can be used across multiple tiers. GitLab Advanced SAST, offering deeper analysis such as cross-file and cross-function analysis, is an Ultimate feature. Vulnerability management features and displaying findings in merge requests also depend on the tier. Check the feature matrix of the GitLab version in operation.

### Customizing Paths and Rules

Directories that do not contain source code to scan can be excluded using configuration variables, for example:

~~~yaml
include:
  - template: Jobs/SAST.gitlab-ci.yml

variables:
  SAST_EXCLUDED_PATHS: "spec,test,tests,tmp"
~~~

Only exclude paths that genuinely do not require analysis. If critical source directories or security configurations are excluded, the pipeline may pass green while missing real issues. Changes to exclusions or rulesets should be reviewed in a merge request with a designated approver.

Some projects require precompilation before running an analyzer. In such cases, consult the corresponding analyzer documentation to pass bytecode or dependencies as artifacts. Do not assume every analyzer builds the application in the same way.

## Dependency Scanning: Checking Libraries and Packages

Most applications depend on packages published by third parties. A package may contain a disclosed vulnerability even if the project's own code did not write that logic directly. Dependency Scanning compares the components used against an advisory database to identify problematic versions.

The scanner can detect:

- Direct dependencies declared by the project.
- Transitive dependencies pulled in by other packages.
- Package versions with known CVEs or security advisories.
- Risky components that need upgrading or replacing.

### Lockfiles and Dependency Graphs

Lockfiles record exact resolved dependency versions. Examples:

| Ecosystem | Common Files |
|---|---|
| JavaScript/npm | package-lock.json |
| JavaScript/pnpm | pnpm-lock.yaml |
| JavaScript/Yarn | yarn.lock |
| Python/Poetry | poetry.lock |
| Python/pip | Locked requirements.txt |
| Java/Maven | pom.xml with appropriate dependency resolution or graph |
| Java/Gradle | build.gradle, build.gradle.kts, or dependency graph export |
| Go | go.mod and graph generated via go mod graph when needed |
| Rust | Cargo.lock |
| PHP/Composer | composer.lock |

Support varies by GitLab version and analyzer. Do not assume every manifest file is sufficient to accurately identify installed dependencies. A lockfile or dependency graph generated from the actual build environment generally reflects resolved versions and transitive dependencies more accurately.

If a repository lacks supported input files, the scanner may produce no report even though the job completes successfully. Read the logs to confirm that a lockfile or dependency graph was detected. A message stating no matching files were found does not mean the project has no vulnerable dependencies.

### Enabling SBOM-Based Dependency Scanning

For current GitLab configurations, the recommended approach is CycloneDX SBOM-based Dependency Scanning using the v2 template:

~~~yaml
include:
  - template: Jobs/Dependency-Scanning.v2.gitlab-ci.yml
~~~

The v2 template uses a newer analyzer to detect components from lockfiles or dependency graphs, generate a CycloneDX SBOM, and produce a dependency scanning report. Availability depends on the GitLab version, tier, and instance configuration. On older instances, the v2 template or SBOM processing APIs may not be available; legacy templates may still run the older Gemnasium analyzer. Template migration is not always automatic.

Integrated SBOM-based Dependency Scanning is a GitLab Ultimate feature. If a project does not have a supporting tier or version, the team can run external dependency checking tools in CI and store the SBOM and JSON reports as artifacts. However, do not assume those reports will automatically appear in GitLab's Vulnerability Management or merge request widgets if the platform does not support that integration.

### SBOMs and Dependency Reports

An SBOM (Software Bill of Materials) is an inventory of software components included in a product. CycloneDX is an SBOM format used by GitLab for the new Dependency Scanning workflow.

With the v2 template, the analyzer can generate:

- CycloneDX SBOM files for each detected lockfile or dependency graph, typically named in the form `gl-sbom-<package-type>-<package-manager>.cdx.json`.
- A consolidated dependency vulnerability report named `gl-dependency-scanning-report.json`.

These files are uploaded as job artifacts and corresponding reports for GitLab to process. The SBOM shows which components are in the product; the dependency scanning report records findings matched against advisories. Both types of data complement each other.

If the analyzer finds no supported files, the job may finish successfully with a warning and produce neither an SBOM nor a dependency report. Therefore, verify that artifacts were actually created rather than relying solely on a green job status.

### Generating a Dependency Graph in the Build Job

Some ecosystems require a package manager command to export the graph. Example with Go:

~~~yaml
build:
  stage: build
  image: golang:1.24
  script:
    - go mod download
    - go mod graph > go.graph
    - go build ./...
  artifacts:
    paths:
      - go.graph
~~~

The Dependency Scanning job must receive the graph artifact before running. File names and formats must follow the analyzer guidelines for the respective ecosystem. For Maven, Gradle, or Python projects with custom builds, a dedicated resolution job may be needed, or the dependency graph can be generated directly inside the build job to use the exact runtime version, plugins, and registry configuration.

### Dependency Resolution and Private Registries

Newer templates may create resolution jobs to generate lockfiles or dependency graphs from supported manifests. These jobs can run ecosystem tools such as Maven, Gradle, or pip. Since these tools can execute plugins or configuration code inside the repository:

- Do not grant production credentials to resolution jobs.
- Provide only minimum read access to private package registries.
- Do not allow pipelines from forks or untrusted source code to receive sensitive credentials.
- Use reviewed lockfiles and pinned dependency versions.
- Verify that the resolution job uses the correct JDK, Python, Gradle, or required tooling.
- Inspect the output graph to ensure it accurately reflects the build's dependencies.

If the project uses a private registry, configure CAs and credentials via CI/CD variables or a secret manager. Do not commit tokens into package manager configurations or artifacts. After scanning, verify that the analyzer received the graph from the right job and the right commit.

## Secret Detection: Finding Committed Secrets

Secrets are data used for authentication or authorization, such as API tokens, passwords, SSH private keys, cloud access keys, signing keys, and webhook secrets. If a secret is committed to a repository, anyone with read access to the repository can use it to access external systems.

Secret Detection searches for patterns likely to be secrets within repository contents and commits. The tool can detect:

- GitLab or third-party service tokens.
- Cloud access keys and credentials in supported formats.
- Private keys or certificates containing secret material.
- Passwords or tokens in configuration files.
- Webhook, database, or service credentials written into source code.

Scanners only detect secret types and patterns they know. Custom, encrypted, split, or proprietary-format secrets may not be recognized. Therefore, Secret Detection must be combined with secrets management practices and access controls.

### Enabling Pipeline Secret Detection

GitLab provides the template:

~~~yaml
include:
  - template: Jobs/Secret-Detection.gitlab-ci.yml
~~~

The template adds the `secret_detection` job to scan repository contents in the pipeline. The job generates a JSON report named `gl-secret-detection-report.json`. The report can be downloaded as an artifact; depending on the tier, GitLab processes findings to display them in merge requests, pipeline security reports, the Vulnerability Report, or the Security Dashboard.

Pipeline Secret Detection can be used across Free, Premium, and Ultimate tiers to create the job and JSON report. UI finding management capabilities, approval workflows, and security dashboards depend on the tier; many of these features belong to Ultimate.

### Scanning Repository History

When enabling Secret Detection for the first time, run an initial historical scan to find secrets already present in the commit history. The job can be configured as:

~~~yaml
include:
  - template: Jobs/Secret-Detection.gitlab-ci.yml

secret_detection:
  variables:
    SECRET_DETECTION_HISTORIC_SCAN: "true"
~~~

A historical scan can take significantly longer because it analyzes many commits. Run it in a controlled pipeline, monitoring execution time and finding volume. After completing the initial historical scan, remove this configuration if subsequent scans are only meant to cover normal changes.

Do not assume `GIT_DEPTH` automatically dictates the commit range scanned by the analyzer. GitLab Secret Detection has its own logic for selecting commits based on pipeline type, branch context, and analyzer-specific configuration variables. If you need to limit the historical range, use options supported by the Secret Detection documentation.

### Secret Push Protection

Secret Push Protection operates at the pre-receive step when a user pushes commits to GitLab. If a secret is detected in the scanned changes, GitLab can block the push and display the file, line, and secret type to resolve.

Key differences:

| Mechanism | Timing | Effect |
|---|---|---|
| Secret Push Protection | When pushing to GitLab | Blocks secrets before commits are accepted into the repository |
| Pipeline Secret Detection | After the pipeline runs | Creates findings and reports for investigation and remediation |

Secret Push Protection is an Ultimate feature and must be enabled according to instance/project settings. On GitLab Self-Managed or Dedicated, an instance administrator may need to set the feature to Available or Enforced before projects can enable it. This mechanism scans supported diffs; it is not a guarantee that every secret across the entire repository will be caught.

If the tier or version lacks Push Protection, you can still use local pre-commit hooks, CI scanners, or standalone secret-checking tools. These layers reduce risk but do not replace scanning the repository after commits.

## Combining All Three Scanners in One Pipeline

All three templates can be integrated within the same configuration:

~~~yaml
stages:
  - validate
  - build
  - test
  - deploy

include:
  - template: Jobs/SAST.gitlab-ci.yml
  - template: Jobs/Dependency-Scanning.v2.gitlab-ci.yml
  - template: Jobs/Secret-Detection.gitlab-ci.yml

validate:
  stage: validate
  script:
    - ./ci/validate.sh

build:
  stage: build
  script:
    - ./ci/build.sh

unit_test:
  stage: test
  script:
    - ./ci/test.sh

deploy_production:
  stage: deploy
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
  environment:
    name: production
~~~

This is a skeleton example. Verify whether the GitLab instance supports each template, especially `Dependency-Scanning.v2`. Templates may define their own jobs and rules; actual pipelines must be validated using the Pipeline Editor or CI Lint before merging.

If the project already defines a custom `stages` list, keep the necessary stages and add `test` if required by the templates. Do not override analyzer jobs by redeclaring the same job name without understanding the base configuration; GitLab merges included configurations by precedence rules, so an override missing keys may drop required variables, rules, or artifacts.

## Running Security Scans in Merge Request Pipelines

Scanning in merge requests helps detect risks before code is merged into the main branch. However, template defaults are not identical:

- SAST may run in branch pipelines by default; to obtain results in merge request pipelines, configure it according to SAST MR pipeline guidelines.
- Dependency Scanning v2 provides options to control MR pipelines; check default values and avoid running duplicate branch and MR pipelines simultaneously.
- Secret Detection must be configured to scan the intended pipeline type and commit range.

A pipeline `workflow` can prevent creating two pipelines for the same change:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
~~~

The workflow snippet above is only a pattern for selecting pipeline sources. It does not automatically guarantee that all security jobs run in MR pipelines. Job rules for each template must still be checked individually. If a template excludes MR pipelines, adding a workflow rule for MRs cannot force that job to run.

When rolling this out, inspect the pipeline graph on a test merge request and confirm:

1. Whether all three scanners appear as needed.
2. Whether jobs receive the correct source branch and target branch.
3. That reports are generated and uploaded successfully.
4. That new findings are accurately compared against the baseline if supported by the GitLab tier.
5. That two identical pipelines are not running unexpectedly at the same time.

## Reading Reports and Understanding Job Status

Security results appear at two levels:

- **Job status:** whether the tool finished running or encountered a technical error.
- **Security findings:** issues detected by the scanner in source code, dependencies, or secrets.

A successful job does not mean there are no findings. A scanner can run to completion, produce a valid report, and record one or more vulnerabilities. Conversely, a job failing due to a Runner, network, image pull, or analyzer error does not prove the code is safe; in that case, fix the scan error and re-run.

Common reports:

| Scanner | Report/Artifact | Contents |
|---|---|---|
| SAST | SAST JSON report, typically `gl-sast-report.json` | Vulnerabilities in source code |
| Dependency Scanning v2 | `gl-dependency-scanning-report.json` | Vulnerabilities in dependencies |
| Dependency Scanning v2 | `gl-sbom-*.cdx.json` | Component inventory in CycloneDX format |
| Secret Detection | `gl-secret-detection-report.json` | Potentially exposed secrets or credentials |

GitLab templates typically declare report artifacts automatically. Do not fabricate a report artifact by renaming a log file. If running external scanners, output the exact report format supported by GitLab and declare the appropriate report type; an arbitrary JSON file does not automatically become a security report.

### Evaluating Findings

When reviewing a finding, check:

- Scanner and vulnerability type.
- Severity and confidence, if available.
- Relevant file, line, or package.
- Whether the dependency is direct or transitive.
- Affected package versions and fixed versions.
- Whether the source code or execution path actually uses the exploitable component.
- Whether the finding is newly introduced in the merge request or pre-existing.
- Remediation steps and potential compatibility impacts.

Do not prioritize solely by severity. A dependency with a critical CVE that is never invoked in an execution path may pose a different actual risk than an injection vulnerability on a public endpoint. Conversely, do not dismiss a finding simply because an exploit has not yet been reproduced.

## Designing Quality Gates and Approvals

Scanners do not enforce the same pipeline blocking policy by default. Depending on the template, tier, and configuration, a security job may complete successfully even when findings exist. To block merges or deployments when critical issues are present, design an explicit policy.

Implementation options:

- Use merge request approval policies or scan result policies if supported by the GitLab tier.
- Require approval when a merge request introduces new findings at a chosen severity.
- Use pipeline execution policies or scan execution policies to apply scanners consistently across multiple projects where supported.
- Create a dedicated gate job that parses JSON reports, applies thresholds, and returns a non-zero exit code when blocking findings exist.
- Restrict production deployments to protected branches/tags and protected environments.

Do not confuse setting `allow_failure` to `false` with automatically blocking vulnerabilities. `allow_failure` only controls how the pipeline treats the job's exit status. If an analyzer runs successfully and outputs a report containing vulnerabilities while still exiting `0`, `allow_failure: false` will not turn findings into a job failure. A quality gate must read the report or use a supported policy engine.

Example gate pattern:

~~~yaml
security_gate:
  stage: test
  needs:
    - job: sast
      artifacts: true
    - job: dependency-scanning
      artifacts: true
    - job: secret_detection
      artifacts: true
  script:
    - ./ci/evaluate-security-reports.sh
~~~

Job names and artifacts must match the actual template and version. Some templates create multiple SAST jobs instead of a single job named `sast`. This is an example of dependency structure, not a configuration to copy verbatim into every project.

A gate requires transparent rules:

- Which severities block a merge or deployment.
- Whether only new findings or pre-existing findings as well are evaluated.
- Who has authority to grant exceptions.
- Whether exceptions include a reason, approver, and expiration date.
- When a scanner fails or produces no report, whether the pipeline fails closed or follows a dedicated investigation workflow.

Do not disable an entire security scan simply because one analyzer has a false positive. Handle findings per rule or per case with a clear justification and expiration date.

## False Positives and Exclusions

A scanner may report findings that are not exploitable in real-world context or flag a string that looks like a secret but is not a credential. False negatives can also occur if code, packages, or secrets fall outside the scan scope.

Handling workflow:

1. Identify the specific finding and location.
2. Inspect the rule, analyzer, package version, or detection pattern.
3. Reproduce or verify via code review and vendor information.
4. If it is a false positive, create an exception using a supported mechanism, documenting the justification and approver.
5. If it is a true positive, create a remediation task and set a deadline.
6. Periodically review active exclusions and expired exceptions.

Exclusions should be limited to test fixture directories, generated code, or verified non-scannable files. Do not exclude entire `vendor`, `src`, or dependency directories just to make a pipeline green. For Secret Detection, avoid adding paths containing real configuration files to exclusions if those files could hold tokens.

## Handling Committed Secrets

When Secret Detection discovers a credential, do not merely delete that line in a new commit. A pushed secret may remain in Git history, forks, clones, caches, artifacts, logs, or other people's copies.

Response workflow:

1. Identify the secret type, owner, protected service, and permission scope.
2. Revoke or rotate the credential immediately following the issuing service's procedure.
3. Check access logs and suspicious activity starting from when the secret could have been exposed.
4. Replace it with a new credential having least-privilege scope and an appropriate lifetime.
5. Remove the secret from current source and Git history following an approved process if needed.
6. Audit forks, mirrors, artifacts, caches, and logs that might retain copies.
7. Re-run Secret Detection and document the remediation.
8. Add secret push protection, pre-commit hooks, or a secret manager to reduce recurrence.

Deleting a secret from the current file does not invalidate the old credential. Unless the credential is revoked, anyone who copied the value can still use it. For private keys or signing keys, consider key replacement, certificate revocation, and updating dependent systems.

### Protecting Secret Detection Reports

Secret detection reports may contain raw secret values along with file and line information. Therefore:

- Restrict download permissions on job artifacts.
- Do not print the JSON report to job logs.
- Do not place the report in caches or public artifacts.
- Set an appropriate `expire_in` and comply with investigation/audit requirements.
- Do not send full reports through public chat channels or public tickets.
- If sharing is necessary, redact secret values and keep only the metadata needed for remediation.

This is a special case: a security artifact itself may contain sensitive data that needs protection. Treat the report as sensitive data, even though the scanner is used to find sensitive data.

## Runner, Network, and Analyzer Operations

Security templates typically use analyzer container images. The Runner must be able to pull the images and provide sufficient resources for scanning. For GitLab Self-Managed or offline environments:

- Verify that the Runner can reach the registry hosting the analyzer images.
- If using a registry mirror, configure image prefixes according to template guidelines.
- Ensure CA certificates and proxies are configured for analyzers when required.
- Allocate CPU, memory, and disk appropriate to repository size.
- Do not run scanners on Runners with production privileges unnecessarily.
- Do not allow jobs scanning untrusted source code to access the Docker socket or host filesystem.
- Keep analyzer images updated per security policy and test changes before broad rollout.

When an analyzer image fails to pull, that error is a pipeline infrastructure failure. Do not mark a project as clean or exempt it from checks simply because the scan job failed to start.

## Tracking Coverage and Maintaining the Supply Chain

Adding templates to YAML is only the first step. Teams must verify that scanners are genuinely scanning the right projects and maintaining consistent results across releases.

Useful metrics:

- Percentage of pipelines where SAST, Dependency Scanning, and Secret Detection complete successfully.
- Percentage of repositories with supported lockfiles or dependency graphs.
- Count of new findings by severity and scanner.
- Mean time from detection to remediation.
- Number of currently active exceptions/exclusions.
- Number of detected secrets and time from detection to revocation.
- Percentage of production deployments with corresponding scan reports.
- Rate of job failures caused by analyzer, Runner, or registry errors.

For monorepos, identify the paths containing each package and bound scan depth to match the real structure. For polyglot repositories, verify that each ecosystem has an appropriate lockfile and is not skipped by analyzer limits.

## Common Errors and Troubleshooting

### Pipeline Missing SAST Jobs

Check template includes, whether the language is supported, and whether `rules` exclude the current pipeline type. Inspect the merged configuration to confirm the template was not overwritten by another include or job override.

### SAST Runs Without Producing Findings

Verify that the analyzer scanned the right source files and languages. Check exclusions, enabled analyzers, and project detection logs. Do not infer that code is secure solely from an empty report.

### Dependency Scanning Succeeds Without an SBOM

Check whether lockfiles, dependency graphs, and package managers are supported. If the job only logs a warning that no matching files were found, generate a lockfile or graph following ecosystem guidelines.

### Dependency Report Misses Transitive Dependencies

Check whether the input is a full lockfile/graph or only a manifest. Generate the graph from the actual build environment and ensure the analyzer receives that artifact.

### v2 Template Fails on the Instance

Check the GitLab version, tier, and SBOM scanning support status. If the instance uses legacy configurations, read the migration guide and migrate project by project; do not include conflicting dependency scanning templates simultaneously.

### Secret Detection Does Not Scan History as Expected

Check `SECRET_DETECTION_HISTORIC_SCAN` and analyzer logs. `GIT_DEPTH` does not independently determine the analyzer's scan range. Run historical scans under control and evaluate runtime.

### Pipeline Is Green Despite Vulnerabilities

This may be expected behavior: the scan job ran successfully and reported findings. To block merges or deployments, use approval policies, scan result policies, or quality gates that parse reports against agreed thresholds.

### Merge Request Does Not Display Findings

Check the tier, pipeline type, template rules, and report artifacts. Several features for displaying findings in merge requests or managing vulnerabilities are available only in Ultimate.

### Push Protection Does Not Block a Secret

Check the tier, instance/project settings, and whether the secret type matches supported patterns. Push Protection scans supported diffs, not every file/binary or full history. Pipeline Secret Detection is still needed.

### Secret Detection Report Is Exposed

Revoke or rotate the secret, restrict artifact permissions, audit logs/caches/forks, and handle the incident according to policy. Deleting the report does not invalidate an exposed credential.

## Rollout Procedure Based on Platform Capabilities

When introducing scanners to a project, proceed in order:

1. Identify the GitLab version, tier, instance type, and enabled security features.
2. Check Runners, network connectivity, analyzer images, and resources for scan jobs.
3. Identify repository languages, package managers, lockfiles, and source directories.
4. Add the SAST template and confirm appropriate analyzers are created.
5. If supported by tier/version, add `Dependency-Scanning.v2`; prepare lockfiles or dependency graphs.
6. Add the Secret Detection template; run an initial historical scan if needed.
7. Configure merge request pipelines and avoid creating duplicate pipelines.
8. Test on a branch or merge request with representative changes.
9. Verify report artifacts, SBOMs, and UI findings according to tier.
10. Define blocking severities/thresholds and implement approval policies or quality gates.
11. Review false positives, exclusions, artifact permissions, and leaked-secret response procedures.
12. Track coverage and update templates/analyzers throughout the maintenance lifecycle.

If a feature is unavailable in the current tier or version, document the limitation clearly and choose an appropriate alternative tool. Do not describe a downloaded JSON report as if it were guaranteed to integrate into Vulnerability Management, Security Dashboard, or approval policies.

## Key Takeaways

- SAST analyzes source code; Dependency Scanning checks packages and dependencies; Secret Detection finds committed credentials.
- The three scanners complement each other and do not replace code review, secrets management, or runtime testing.
- The SAST template uses `Jobs/SAST.gitlab-ci.yml`; Secret Detection uses `Jobs/Secret-Detection.gitlab-ci.yml`.
- SBOM-based Dependency Scanning currently recommends `Jobs/Dependency-Scanning.v2.gitlab-ci.yml` when supported by the GitLab version and tier.
- Lockfiles or dependency graphs help determine resolved dependencies, including transitive components.
- SBOM-based Dependency Scanning is an Ultimate feature; basic SAST and Pipeline Secret Detection work across tiers, though finding visibility and management capabilities differ.
- Secret Push Protection blocks certain secrets in diffs during push; Pipeline Secret Detection scans after commit and generates reports.
- A passing scan job does not mean there are no vulnerabilities; blocking merges/deployments requires policies or quality gates.
- Secret reports may contain raw secret values; protect artifact permissions and keep reports out of public logs or caches.
- Once a secret is committed, you must revoke or rotate the credential; removing it from source alone is insufficient.

## Self-Check Questions

1. How do SAST, Dependency Scanning, and Secret Detection differ in input data and the types of issues they look for?
2. Why do lockfiles or dependency graphs generally provide more accurate dependency results than a plain manifest?
3. What outputs does Dependency Scanning v2 produce, and what role does each serve?
4. How does Secret Push Protection differ from Pipeline Secret Detection in timing and effect?
5. Why can a green security scan job still contain critical findings?
6. When a production token is committed to a repository, why must it be revoked or rotated even after deleting it from the file?
7. What checks should be performed before concluding that a repository has been fully scanned?

## References

- [GitLab: Static application security testing (SAST)](https://docs.gitlab.com/user/application_security/sast/)
- [GitLab: Dependency scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/)
- [GitLab: Dependency scanning by using SBOM](https://docs.gitlab.com/user/application_security/dependency_scanning/dependency_scanning_sbom/)
- [GitLab: Pipeline secret detection](https://docs.gitlab.com/user/application_security/secret_detection/pipeline/)
- [GitLab: Secret push protection](https://docs.gitlab.com/user/application_security/secret_detection/secret_push_protection/)
