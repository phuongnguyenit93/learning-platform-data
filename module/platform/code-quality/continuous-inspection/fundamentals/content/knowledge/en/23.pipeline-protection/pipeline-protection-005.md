# Protecting Source Code, Reports, and Sensitive Data in Logs

Continuous inspection pipelines frequently need to read source code, download dependencies, run tests, analyze vulnerabilities, and submit reports to quality management systems. During this process, runners can access tokens, credentials, environment variables, internal paths, source code snippets, and vulnerability details. If logs print the entire environment, artifacts are shared publicly, or jobs run untrusted pull request code with repository write privileges, the pipeline can become a data and credential leakage vector.

Pipeline protection therefore encompasses source code, analysis data, reports, logs, artifacts, secrets, and per-job permissions. This lesson falls under **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding the design of safeguards based on least privilege, trust zone separation, output control, and activity traceability in CI.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify sensitive data that may appear in source code, reports, artifacts, and logs.
- Classify data by sensitivity level and authorized audiences.
- Grant least privilege to runners, workflows, scanners, and bots.
- Manage secrets using a secret store or short-lived credential mechanisms.
- Prevent tokens, passwords, private keys, and personal data from appearing in logs.
- Protect analysis, coverage, vulnerability reports, and artifacts with appropriate access controls.
- Separate jobs processing untrusted code from jobs permitted to access secrets or write to repositories.
- Protect runners, caches, dependencies, and artifacts from cross-access or unauthorized tampering.
- Establish retention, auditing, and response procedures when credential exposure is suspected.

## 2. Identifying Assets to Protect

Secrets are not the only sensitive data. Static analysis reports can reveal system structure, file paths, dependencies, and vulnerability locations. Build logs can contain commands, environment variables, internal URLs, or test data. Proprietary source code can also leak when artifacts are mistakenly uploaded or sent to unapproved scanners.

| Asset | Examples | Risk if exposed or tampered with |
|---|---|---|
| **Source code** | Repositories, source archives, generated source, patches, and diffs. | Exposure of business logic, system architecture, IP, or undisclosed weaknesses. |
| **Credentials/secrets** | API tokens, passwords, SSH keys, signing keys, database credentials. | Unauthorized access to repositories, registries, cloud, or production systems. |
| **Build/test data** | Test fixtures, database dumps, request/response samples. | Exposure of personal data, customer data, or internal information. |
| **Quality reports** | Findings, vulnerability details, source locations, code snippets, coverage. | Reveals weaknesses and implementation details to unauthorized parties. |
| **Logs** | Build output, scanner logs, stack traces, environment and command output. | Secrets or sensitive data stored, indexed, and shared unexpectedly. |
| **Artifacts** | Binaries, packages, test reports, SARIF, coverage XML, SBOM. | Downloaded, altered, or used in releases from invalid origins. |
| **Pipeline configuration** | Workflow YAML, build scripts, scanner settings, environment mappings. | Attackers alter permissions, bypass checks, or exfiltrate data. |
| **Cache** | Dependency caches, build caches, generated outputs. | Cross-contamination across jobs/repositories or poisoned artifacts. |
| **Metadata** | Repository names, internal URLs, branch names, infrastructure paths. | Reveals internal topology and aids system reconnaissance. |

### Classifying Data Before Designing Permissions

A simple classification scheme:

- **Public:** cleared for disclosure, e.g., sanitized reports approved for sharing.
- **Internal:** restricted to employees or authorized groups, e.g., quality summaries without sensitive details.
- **Confidential:** restricted by project/team, e.g., private source code, vulnerability reports, or internal logs.
- **Restricted:** very tightly controlled access, e.g., production credentials, signing keys, sensitive personal data, or active incident details.

Classification tier names may differ by organizational policy. What matters is defining the owner, authorized viewers, storage method, transmission method, and retention period for each data category.

## 3. Pipeline Protection Principles

### Least Privilege

Each job receives only the permissions required for its task. Unit test jobs do not need package publish permissions; report upload jobs do not need source write permissions; repository read jobs do not need settings administration permissions.

### Trust Zone Separation

Code from controlled internal branches, code from external forks, and protected workflows do not share the same trust level. Do not run untrusted PR code in jobs holding secrets or high-privilege write tokens.

### Data Minimization and Short Lifetimes

Collect and retain only necessary data. Limit log verbosity, bound artifact retention, and clean up secrets/temporary files once jobs finish.

### Integrity Protection

Artifacts, reports, and gate statuses must bind to the exact repository, commit SHA, and run identity. Do not use artifacts from untrusted jobs as inputs to privileged jobs without verifying origin and integrity.

### Traceability

Record who or which workflow accessed, created, downloaded, modified, or approved sensitive reports and artifacts. Audit logs must never contain the secrets being protected.

## 4. Protecting Source Code Access

Runners and scanners frequently need to check out source. Define the exact permissions required:

- Grant only repository read permissions to build/test/analysis jobs if writing is unnecessary.
- Do not use administrative tokens or broad personal access tokens solely for checkout.
- Scope tokens by repository, scope, and duration if supported by the platform.
- Separate source read permissions from permissions to publish packages, post comments, or update statuses.
- Restrict sharing source archives and reports containing source snippets outside the organization.
- Upload source only to scanners/servers that are approved and have appropriate data protection policies.
- Do not submit private source or artifacts to public analysis services without organizational authorization.

### Checkout Does Not Mean Every Job Is Trusted

A job may read source code, yet should not automatically be allowed to read secrets. A test script or build plugin in the repository can execute arbitrary commands inside the runner. Therefore, if a job checks out untrusted code, treat all code executed in that job as capable of affecting the workspace, processes, and networks granted to the job.

### Source from Forks

PRs from forks can contain changes in source code, build scripts, tests, plugins, or workflows. If a runner executes these components with sensitive credentials, the code can attempt to read or exfiltrate those credentials. Use secure events/workflows per CI provider guidance, restrict token permissions, and withhold secrets from jobs executing fork code.

## 5. Secure Secret Management

Secrets include tokens, passwords, private keys, certificates, webhook secrets, database credentials, and values capable of granting access.

### Do Not Store Secrets in Source or Pipeline Config

Do not commit secrets into:

- Source code, test fixtures, or configuration files.
- Workflow YAML, build scripts, or Dockerfiles.
- Command lines, URLs, or query strings.
- Logs, screenshots, reports, or artifacts.
- Issue/PR comments and broadly shared documents.

Pipeline configs should only reference a secret store or credential provisioning mechanism, never contain secret values.

### Using Secret Stores or Short-Lived Identities

- Store secrets in a CI secret manager or organization-approved vault.
- Provision credentials to the exact job and environment.
- Prefer short-lived credentials or identity federation/OIDC when supported by the service.
- Scope tokens and audiences to the target resources needing access.
- Do not pass secrets to jobs that do not use them.
- Rotate and revoke credentials per policy.

Short-lived credentials reduce the window in which a leaked token can be abused. However, they still require least privilege and should not be issued to untrusted code.

### Passing Secrets into Processes

Prefer secret injection mechanisms supported by the CI provider. Avoid placing secrets directly in command arguments because command lines can appear in process listings or logs. Environment variables are convenient but not automatically safe: child processes can read the entire environment, and debug commands can print them out. Expose secrets only to processes that strictly need them, avoid dumping the environment, and use temporary files with tight permissions if a tool requires a credential file.

### Conceptual Configuration Example

```yaml
jobs:
  analyze:
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: approved-checkout-action

      - name: Run scanner
        env:
          SCANNER_TOKEN: secret-store-reference
        run: scanner --report report.sarif
```

This is conceptual YAML, not a runnable configuration for a specific CI provider. Actual secret reference syntax and permissions must follow the platform in use. Only the scanner job receives the token; checkout/test jobs do not receive the token if unneeded.

## 6. Preventing Secrets from Appearing in Logs

Logs aid troubleshooting but are also a common leakage channel. Secrets can appear via command echo, debug modes, exceptions, HTTP request dumps, test failures, or tools printing the entire environment.

### Behaviors to Avoid

- Enabling shell tracing such as `set -x` in steps holding secrets.
- Using `echo`, `Write-Host`, or `print` to inspect tokens/passwords.
- Printing the entire environment or runtime configuration.
- Running tools in verbose/debug mode without checking log contents.
- Logging URLs containing tokens in query strings.
- Printing request/response bodies containing personal data or credentials.
- Putting secrets in stack traces, assertion messages, or test fixtures.
- Uploading raw logs to public or unrestricted locations.

### Masking Is Not the Only Safeguard

CI providers often offer masking/redaction for registered secrets. This is a useful safeguard, but it does not guarantee that every encoded, transformed, or split form of a secret will be hidden. An encoded, concatenated, or unusually formatted secret may escape masking. Therefore:

- Do not deliberately print secrets and rely on masking.
- Minimize logging right at the source.
- Sanitize data before logging or publishing artifacts.
- Inspect logs from third-party tools.
- Do not use real production data in test logs unless necessary.

### What Should Safe Logs Record?

Record enough information for investigation without exposing sensitive data:

- Run ID, job ID, commit SHA, and tool version.
- Step name, status, duration, and exit code.
- Controlled internal artifact IDs/paths.
- Test/finding counts and sanitized summaries.
- Error categories and reference codes for accessing restricted detailed logs.

For example, logging "Scanner authentication failed (request ID: …)" is more helpful than dumping full HTTP headers or tokens.

## 7. Protecting Quality Reports and Security Findings

Quality reports can contain information an attacker could use to understand application architecture and locate weaknesses. Examples:

- File paths and internal packages.
- Code snippets surrounding vulnerabilities.
- Input data types and dangerous sinks.
- Dependencies with exploitable versions.
- Architecture graphs, module names, and internal endpoints.
- Test names, fixture identifiers, or sample data.
- Source locations of secrets or insecure configurations.

### Controlling Report Access

- Restrict report viewing permissions by repository, project, or team.
- Separate summary reports meant for broad audiences from raw vulnerability details.
- Do not publish raw scanner reports to public artifact storage.
- Control download permissions, link sharing, and link expiration.
- Do not attach sensitive reports to public PRs or comments accessible to outsiders.
- Link to authenticated analysis systems rather than copying full findings into logs.

### Separating Summaries and Raw Reports

Summaries can show gate pass/fail, finding counts by severity, and links to dashboards. Raw reports contain file paths, code snippets, and vulnerability details, so they require narrower permissions. Not every developer or external contributor needs to download raw reports.

### Checking Reports Before Publishing

Before uploading, verify:

- The report belongs to the exact repository, branch, commit SHA, and run ID.
- There are no tokens, passwords, private keys, or personal data.
- Source snippets and vulnerability details are shared with the right audience.
- Artifacts contain no temporary files, caches, or unrelated workspace contents.
- Metadata does not expose internal URLs or unnecessary details.

## 8. Protecting Artifacts and Output Files

Artifacts can include binaries, packages, test reports, coverage, SARIF, SBOM, scanner logs, and debug files. Artifacts require controls for both confidentiality and integrity.

### Protection Rules

- Use organization-approved artifact storage with project-based access controls.
- Set retention by purpose; do not keep sensitive logs/reports indefinitely.
- Avoid uploading the entire workspace; select only necessary files.
- Do not bundle `.env` files, credential files, local configs, or directories containing secrets.
- Bind artifacts to commit SHA, build ID, tool version, and checksums where appropriate.
- Restrict artifact write/delete permissions and audit critical operations.
- Do not use artifacts from untrusted PRs in privileged jobs without verifying source and content.

### Avoiding Artifact Substitution

If a privileged workflow downloads artifacts produced by an untrusted job, an attacker can tamper with artifact contents to influence downstream steps. Jobs consuming artifacts must verify the repository, workflow, run identity, commit SHA, and expected artifact type. For executable or release-bound artifacts, enforce clear source, integrity, and promotion controls.

### Purpose-Based Retention

| Artifact type | Suggested storage approach |
|---|---|
| Short-term build logs | Retain long enough for CI debugging and per general repository retention. |
| PR test/coverage reports | Retain for the review and required audit period. |
| Raw vulnerability reports | Restrict access and retention per security policy. |
| Release packages | Store in official registries with versioning and integrity metadata. |
| Debug dumps/test data | Store only when necessary, sanitize data, and set short lifetimes. |

Specific retention periods are determined by the organization and legal obligations; no single timeframe fits all artifact types.

## 9. Handling Pull Requests from Forks and Untrusted Code

PRs from forks or external sources can modify any file in the repository, including build scripts, tests, workflows, and dependency configurations. When CI executes that code, the runner must be treated as executing untrusted input.

### Safety Principles

- Do not grant repository write tokens, deployment credentials, or production secrets to jobs executing fork code.
- Use minimal read permissions to check out and analyze source.
- Do not run privileged workflows on the same runner/workspace after executing untrusted code.
- Use ephemeral runners or fresh workspaces per job when possible.
- Restrict network egress for untrusted jobs if supported by the platform.
- Do not allow PRs to modify protection rules or trusted workflows and run themselves with high privileges.
- Carefully verify CI provider trigger mechanisms that carry special privileges.

Some platforms have PR-specific events and target-repository-privileged events. If using a privileged event to read PR metadata, never check out and directly execute PR code in the same job holding secrets or write rights. Separate safe metadata reading from untrusted code execution, and follow official provider security guidance.

### Separating Workflows by Trust Level

| Workflow/job | Input source | Appropriate permissions |
|---|---|---|
| PR validation | Source/patch from PR, possibly from fork. | Read-only, no deployment secrets or write tokens. |
| Trusted branch CI | Commits on protected branches. | Only permissions needed for build/test/analysis. |
| Publish/release | Verified and approved artifacts. | Dedicated publish/deploy permissions, only after gate and approval. |
| Security reporting | Reports from authenticated scanners. | Write reports to the appropriate system; no source write needed if unused. |

Do not reuse runners or credentials from untrusted PR jobs for release jobs. Separating trust boundaries is critical to reducing privilege escalation risks.

## 10. Protecting Runners and Workspaces

Runners are the execution environment for code, tools, and scripts. If a runner is shared long-term, data from prior jobs can persist in the filesystem, processes, caches, or credential stores.

Measures:

- Prefer ephemeral runners or clean per-job rebuilds.
- Separate runner pools by repository, trust level, or environment.
- Do not run untrusted and privileged jobs on the same host without strong isolation.
- Delete workspaces and temporary credentials after job completion.
- Restrict process filesystem and network permissions.
- Update OS images, runner agents, build tools, and scanner plugins.
- Do not run containers in privileged mode or mount host sockets without an approved reason.
- Restrict access to metadata services and cloud credentials from runners.
- Monitor runner image drift and unapproved configurations.

Self-hosted runners must be protected like internal infrastructure. They may possess network access or resource permissions unavailable to hosted runners. Do not use self-hosted runners with production privileges for public PRs or unreviewed code.

## 11. Protecting Caches and Dependencies

Caches speed up pipelines but can become channels for data sharing or artifact poisoning.

### Cache Risks

- Untrusted jobs writing caches later used by privileged jobs.
- Caches containing unexpected config files or credentials.
- Overly broad cache keys causing multiple branches/repositories to share data.
- Replaced dependencies or cache contents mismatched with lockfiles.
- Caches persisting long after dependencies or runner images changed.

### Cache Controls

- Partition caches by repository, branch/trust level, and appropriate dependency keys.
- Never cache secrets, tokens, or files containing credentials.
- Avoid letting untrusted jobs write into caches trusted by privileged jobs.
- Use lockfiles, checksums, and dependency verification where supported by the ecosystem.
- Restrict cache write/delete permissions and lifetimes.
- Purge or rotate caches if poisoning is suspected.
- Do not treat caches as authoritative sources for release artifacts.

Caches must be treated as input data capable of influencing build outcomes. If integrity is unverified, pipelines can run code or analyze artifacts from the wrong origin.

## 12. Protecting Scanners and Analysis Services

Scanners may send reports to servers or SaaS platforms to store findings, source snippets, and metrics. When integrating, evaluate:

- Is the service approved by the organization?
- In which region are source/reports transmitted and stored?
- Who has access to projects and raw findings?
- Do scanner credentials have minimal scope and appropriate duration?
- Do connections use TLS with endpoint verification?
- Are retention, deletion, and incident response policies in place?
- Does the scanner send telemetry or upload source unexpectedly?
- Do plugins/actions/container images have trusted origins and versions?

If a scanner only needs to upload results, do not grant source repository write rights. If an analyzer requires source upload, confirm data processing policies and project scope before enabling.

### Protecting Plugins, Actions, and Container Images

- Pin versions or immutable digests when supported by the platform.
- Use actions/plugins/containers only from approved sources.
- Review permissions and scripts executed by third-party actions.
- Track security advisories and update per process.
- Limit passing tokens unnecessarily across multiple actions.
- Avoid mutable tags for high-privilege steps if actual contents cannot be controlled.

## 13. Log Masking, Redaction, and Log Storage

Logs must be detailed enough for debugging without becoming a secret repository.

### Designing Safe Logs

- Use structured logging with defined fields instead of arbitrary object dumps.
- Redact tokens, passwords, authorization headers, private keys, and personal data before writing.
- Avoid logging request/response bodies by default.
- Do not print commands containing secrets or URLs with credentials.
- Limit verbose/debug log levels in production CI.
- Inspect outputs of test frameworks, compilers, scanners, and dependency tools.
- Use correlation IDs instead of sensitive payloads during investigation.
- Restrict who can read logs and set retention per data classification.

### Safe Log Example

```text
run_id=ci-4821
commit=7a91c2d
step=static-analysis
status=error
reason=authentication_failed
request_id=req-83f1
```

This log suffices to trace the run and request in an authorized system without recording tokens or request headers.

### When Secrets Are Found in Logs

1. Restrict access or remove logs/artifacts per incident procedure.
2. Determine who may have accessed or downloaded the secret.
3. Revoke or rotate the credential immediately according to risk level.
4. Check audit logs of services the secret could access.
5. Identify the source: command, debug output, test, scanner, or action.
6. Fix the pipeline and re-test using dummy data.
7. Record the incident and notify the owner per policy.

Deleting a string from logs does not make the old secret safe again. If a credential might be compromised, evaluate revoking/rotating it; deleting log entries may require coordination with admins and retention policies.

## 14. Protecting Reports and Annotations in Pull Requests

Reports may be displayed as PR summaries, check runs, annotations, or comments. Before publishing, determine the audience:

- Is the internal PR visible only to repository members or external contributors too?
- What check summaries and annotations can fork PRs see?
- Are raw vulnerability details exposed publicly?
- Which repositories is the bot allowed to comment on or update statuses for?
- Do report links require authentication and permission checks?

### What to Put in a PR

Summaries can display gate status, finding counts by group, metrics, and remediation guidance. Exploitability details, source snippets, or internal paths can reside in access-restricted dashboards.

Do not put secrets or customer data into inline comments. For sensitive findings, use minimal descriptions and link to an authorized security system. Bots should hold only necessary check/comment write permissions, never admin tokens.

## 15. Authorization and Separation of Permissions by Job

A pipeline can have multiple jobs with differing needs. Granting one broad token to the whole workflow increases the blast radius if a single step is compromised.

| Job | Typically needed permissions | Permissions to avoid if unneeded |
|---|---|---|
| Checkout/build | Read repository, read dependency registries. | Repository write, release/deploy, production access. |
| Unit/integration test | Read source, mock or sandboxed test services. | Production databases, production API keys. |
| Static analysis | Read source/build outputs, upload reports to scanner. | Write source repository or deploy. |
| Publish check status | Minimal check/status update permissions. | Admin repository or delete branches. |
| Publish package | Publish only the right package/repository after gate. | Organization-wide administration. |
| Deploy | Credentials for approved environment and scope. | Sharing with PR or untrusted test jobs. |

If the CI provider only grants permissions at the workflow level, split workflows or jobs according to the platform's permission granularity. Verify the actual token each job receives rather than solely reading declarative config.

## 16. Artifact Promotion and Release Integrity

CI results are meaningful only if the released artifact is the artifact that was inspected. Do not rebuild with different configurations after a gate passes without re-running the corresponding checks.

A secure promotion process can:

1. Build the artifact from an identified commit.
2. Attach commit SHA, build ID, dependency metadata, and checksum.
3. Run tests, scanners, and quality gates on the exact artifact/source revision.
4. Store the artifact in a registry with access and integrity controls.
5. After approval, promote the exact verified artifact to the next environment.
6. Record who approved and which artifact digest was released.

If rebuilding is unavoidable, verify build reproducibility or re-run required checks. Do not use matching filenames as proof that two artifacts are identical.

## 17. Retention, Data Deletion, and Access Rights

Logs, reports, and artifacts may be copied across multiple systems: CI providers, object storage, scanner servers, log aggregators, and issue trackers. Map out where data is stored.

For each data type, define:

- Owner and authorized groups.
- Collection purpose and fields to retain.
- Storage location, encryption, and download permissions.
- Retention period and deletion conditions.
- Whether backups/replicas follow the same policy.
- Handling of legal holds or incident investigations if any.
- How to revoke access links/tokens.

Do not keep raw reports indefinitely merely because storage has space. Conversely, logs supporting audits or investigations may require policy-mandated retention. Let security, legal, and data owners define requirements for sensitive data.

## 18. Auditing and Pipeline Activity Monitoring

An audit trail helps answer who ran a workflow, which credentials were used, which artifacts were produced, and who approved exceptions.

Events worth recording:

- Workflow/job started, finished, canceled, or retried.
- Repository/commit/run identity processed.
- Credential identity or role used, without logging secret values.
- Artifacts/reports created, downloaded, replaced, or deleted.
- Repository permissions, secrets, runners, or environments modified.
- Quality gate overridden or accepted risk approved.
- Runner images, actions/plugins, or policy versions upgraded.

Audit logs must resist unauthorized modification, restrict access, and avoid storing sensitive payloads. Monitor for anomalies such as PR jobs accessing secrets, artifacts downloaded by unexpected actors, or tokens used outside workflow runtimes.

## 19. Example Pipeline Design by Trust Zone

A repository accepts PRs from external contributors and has a package release workflow. It can be split into three groups:

```mermaid
flowchart TD
    A[External or internal PR] --> B[Untrusted validation job]
    B --> C[Read-only checkout]
    C --> D[Build and tests without secrets]
    D --> E[Sanitized test and quality summary]
    E --> F[PR status / annotations]

    G[Protected branch commit] --> H[Trusted CI job]
    H --> I[Build and full analysis]
    I --> J[Quality gate]
    J --> K[Verified artifact + digest]

    K --> L[Approved release workflow]
    L --> M[Short-lived publish identity]
    M --> N[Package registry]
```

### Explanation

- PR validation runs untrusted code with minimal read permissions and no production secrets.
- Summaries are sanitized before publishing to PRs.
- Protected branch CI runs full checks per policy and produces commit-bound artifacts.
- The release workflow receives only verified artifacts, with approval and short-lived identity.
- Publish credentials never appear in PR jobs or test jobs.

This is a reference architecture. Event configuration, permissions, artifact transfers, and approvals must conform to the actual CI platform.

## 20. Secret or Data Exposure Incident Handling

When secret, source, or report exposure is suspected, prioritize limiting impact and preserving needed evidence.

Reference workflow:

1. **Incident triage:** data type, privilege level, potentially accessed systems, and time window.
2. **Containment:** revoke/rotate credentials, disable related workflows or access when necessary.
3. **Evidence preservation:** keep audit metadata and incident logs per procedure; avoid copying secrets into public tickets.
4. **Scope determination:** inspect run IDs, actors, artifact downloads, log accesses, and services reachable by the credentials.
5. **Cleanup:** delete or restrict logs/artifacts containing sensitive data per policy; check copies and retention.
6. **Root cause remediation:** fix scripts, permissions, masking/redaction, runner isolation, or workflow triggers.
7. **Verification:** test with dummy secrets, inspect new logs/artifacts, and confirm old credentials no longer work.
8. **Lessons learned:** update runbooks, alerts, and review processes.

If a credential might have been accessed, do not merely wipe logs and move on. Evaluate and revoke the credential per the organization's security incident process.

## 21. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using broad-permission tokens across all jobs. | A compromised script can access many resources. | Separate jobs and grant least privilege by task. |
| Treating masking as a guarantee against secret leaks. | Transformed or differently formatted secrets can enter logs. | Prevent logging at the source, redact, and inspect artifacts. |
| Running fork PRs with secrets. | Untrusted code can access credentials. | Use read-only workflows, no secrets, and isolated runners. |
| Uploading the entire workspace as an artifact. | Can include `.env`, caches, keys, or unrelated data. | Pick specific output files and scan before upload. |
| Publishing raw vulnerability reports publicly. | Reveals weakness locations and details. | Restrict raw report permissions; publish only sanitized summaries. |
| Using long-lived runners for both trusted and untrusted jobs. | Workspaces/processes/caches can cross-contaminate. | Use ephemeral runners and separate trust pools. |
| Sharing caches between untrusted PRs and release jobs. | Cache poisoning or data leakage across jobs. | Separate caches by trust level and verify integrity. |
| Using PR artifacts for releases without verification. | Artifacts can be tampered with or mismatch checked commits. | Check run identity, SHA, digest, and approvals. |
| Retaining logs/reports indefinitely. | Increases duration and scope of data exposure. | Set retention by classification and purpose. |
| Deleting secrets from logs without rotating credentials. | Old credentials can still be used. | Revoke/rotate and check audit access. |

## 22. Checklist for Protecting Source Code, Reports, and Logs

### Data and Access Rights

- [ ] Source, reports, logs, artifacts, and metadata are classified.
- [ ] Each data type has an owner, audience, and retention period.
- [ ] Source and raw vulnerability reports are shared only with authorized personnel.
- [ ] Public summaries are sanitized and contain no sensitive details.
- [ ] Report links require authentication and appropriate permission checks.

### Secrets and Logs

- [ ] No secrets exist in source, workflow configs, commands, URLs, or fixtures.
- [ ] Secrets are retrieved from a secret store or short-lived identity.
- [ ] Only jobs that need them receive credentials.
- [ ] Shell tracing or environment dumps are disabled in jobs holding secrets.
- [ ] Logs are redacted; masking is only an additional layer.
- [ ] Sensitive request/response bodies or customer payloads are not logged.
- [ ] A revoke/rotate procedure exists when secret leakage is detected.

### Runners, Artifacts, and Untrusted Code

- [ ] Fork PRs run without secrets and write tokens.
- [ ] Untrusted jobs do not share runners/workspaces with privileged jobs.
- [ ] Runners are cleaned or ephemeral per trust level.
- [ ] Caches are separated and not shared from untrusted to privileged jobs.
- [ ] Artifacts are selectively collected, bound to SHA/run identity, and integrity-checked.
- [ ] Releases promote only verified and approved artifacts.

### Operations and Auditing

- [ ] Scanners/plugins/actions are approved and properly version-pinned.
- [ ] Audits record runs, actors, artifacts, and permission changes without logging secrets.
- [ ] Logs/reports have clear retention and access policies.
- [ ] Alerts or procedures exist to investigate unusual access.
- [ ] Runbooks exist for handling secret leaks and data exposure.

Protecting continuous inspection pipelines means protecting the entire data path, from source checkout to scanners, reports, logs, and artifacts. When data is classified, each job has only necessary permissions, secrets do not appear in outputs, untrusted code is isolated, and artifacts are bound to exact revisions, pipelines can deliver quality evidence without expanding leakage or privilege abuse risks.
