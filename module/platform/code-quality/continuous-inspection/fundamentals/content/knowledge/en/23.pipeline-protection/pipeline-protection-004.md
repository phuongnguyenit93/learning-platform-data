# Granting Code Read, Status Write, and Configuration Management Permissions as Needed

## 1. Why Must Pipeline Permissions Be Separated?

Continuous inspection connects multiple components: repositories, CI runners, scanners, analysis servers, pull request (PR) systems, artifact stores, and quality profile/quality gate configurations. Each component needs certain permissions to do its job, but no component needs full control over the entire system.

A pipeline may need to read source code to build and scan, submit reports to an analysis server, update PR check statuses, download artifacts, or read configurations. If a single administrative token is used for all steps, a buggy script or compromised job can alter configurations, read out-of-scope data, or change merge states.

Proper permission design must answer:

- Which jobs are allowed to read repositories, and which repositories?
- Which projects is the scanner allowed to submit reports to?
- Which component is allowed to update PR checks/statuses?
- Who is allowed to change quality profiles, rules, gates, and exclusions?
- How long are credentials valid, and where are they provisioned?
- Which permissions are used in PRs from forks or untrusted code?
- How do we trace who or which pipeline used a permission?

The core principle is **least privilege**: each identity holds only the permissions required for its task, in the smallest scope and for the shortest duration possible. Separate code read permissions, analysis submission permissions, PR status write permissions, and configuration administration permissions so an incident in one step does not automatically escalate into control over the entire process.

## 2. Distinguishing Permission Types in a Continuous Inspection Flow

Common permissions should not be lumped into one vague concept like "scanner permissions."

| Capability | Purpose | Example actions |
|---|---|---|
| Read repository | Fetch source and metadata needed for build/scan | Check out code, read commits, read files |
| Read pull request | Fetch diff, branch, commit, and review metadata | Read PR number, target branch, changed files |
| Execute build/test | Run build tools and tests on the runner | Compile, run unit tests, generate coverage |
| Submit analysis | Send reports or analysis requests | Upload analysis payload |
| Read analysis result | Fetch task status, findings, and measures | Poll task, read report |
| Write PR check/status | Publish CI/quality gate results | Create or update check runs |
| Write PR comment/annotation | Attach feedback to PRs | Inline annotations, summary comments |
| Read artifact | Fetch reports or build artifacts | Download XML, HTML, SBOM |
| Write artifact | Store reports or evidence bundles | Upload build artifacts |
| Manage configuration | Modify profiles, rules, gates, and exclusions | Edit thresholds, enable/disable rules |
| Manage credentials | Create, rotate, or revoke tokens | Manage secrets/service identities |
| Administer project | Change permissions, ownership, or project settings | Add members, change project settings |

A job may need multiple capabilities, but each capability should be granted individually for the exact work. For example, a scan job needs to read the repository and submit analysis; it usually does not need permission to edit quality profiles or add users to the project.

## 3. Distinguishing Code Read Permissions from Analysis Result Read Permissions

These two permissions typically belong to two separate systems:

- **Repository read permissions:** allow the runner to fetch source, commits, branches, and sometimes PR diffs.
- **Analysis read permissions:** allow a client to access findings, measures, task statuses, or reports stored on the analysis server.

A scanner can read source directly from the runner's workspace, yet still require a separate credential to submit reports to the server. A dashboard viewer can read analysis results without having permission to check out source code. Conversely, a developer with repository read access may not automatically have permission to view sensitive security findings.

Identify the actual data flow:

1. The CI identity checks out source from the repository.
2. The runner builds/tests and generates reports in the workspace.
3. The scanner uploads data using an identity authorized to submit analysis.
4. The server processes and stores results.
5. The PR integration reads the gate or writes checks using an identity with the corresponding scope.
6. Developers access the dashboard according to project permissions.

Do not grant read access to every repository just because a scanner needs to analyze one repository. Do not grant admin rights on the analysis server just to poll task status.

## 4. Least Privilege Across Layers

Least privilege must be applied across multiple layers, not only on tokens.

### 4.1. Resource Scope

Restrict permissions by:

- Specific repository or required repository group.
- Specific project key or analysis project.
- Branch or PR if supported by the system.
- Corresponding artifact path or bucket.
- Environment and release target.
- Configuration namespace or project ownership.

A token permitted to submit analysis for one project should not automatically have permission to submit to every project in the organization.

### 4.2. Action Type

Grant the exact action:

- Read instead of **write** if only viewing is needed.
- Submit analysis instead of administer project.
- Write check status instead of write source.
- Read profile instead of update profile.
- Download artifact instead of delete artifact.
- Update PR annotation instead of merge PR.

Do not grant broad write access when the platform provides narrower scopes like `checks:write` or `statuses:write`.

### 4.3. Validity Period

Credentials used in a job should last just long enough to complete the task and expire afterward if supported by the platform. Prefer short-lived, job-scoped tokens or workload identities over long-lived personal access tokens.

### 4.4. Humans and Machines

Developers, CI service accounts, scanner identities, PR update bots, and configuration administrators have distinct responsibilities. Do not use a developer's personal token as a shared pipeline credential.

Every identity needs a clear owner, purpose, scope, and revocation process.

## 5. Reference Permission Matrix by Job

Create a matrix to review permissions before configuring CI:

| Job/identity | Read repository | Submit analysis | Read result | Write PR check | Manage profile/gate |
|---|---:|---:|---:|---:|---:|
| Build/test job | Yes | No | No | No | No |
| Scanner upload job | Yes | Yes | May be needed | No | No |
| Gate evaluation job | Not necessarily | No | Yes | Yes | No |
| PR feedback bot | Not necessarily | No | Yes | Yes | No |
| Dashboard viewer | No | No | Yes | No | No |
| Quality admin | As needed | Not necessarily | Yes | No | Yes |
| Release evidence job | May need metadata | May be needed | Yes | Per policy | No |

This is an illustrative logical matrix. A product may combine scanner upload and gate evaluation into the same plugin or token, yet you should still pick the narrowest scope the platform allows.

### 5.1. Do Not Grant Permissions by Generic Role Title

A developer may need to read reports and update their PRs, but does not need to modify organization-wide quality gates. A security owner may need to view sensitive findings, but does not need permission to push source code. Grant permissions by specific task rather than using overly broad "developer" or "CI" groups.

## 6. Repository Checkout Permissions

Runners need to fetch the exact source snapshot. Scope depends on how CI checks out code:

- Checking out the current repository can use the built-in token provided by CI.
- Checking out private dependency repositories requires separate read permissions for those repositories.
- Submodules or package registries may need separate credentials.
- Fork PRs may not be permitted to receive secrets from the upstream repository.
- Checking out by commit SHA reduces the risk of analyzing the wrong branch tip.

Do not use an organization-wide token with read access to all repositories just to check out one dependency. If a build truly needs multiple private repositories, list each repository explicitly and grant read-only scope to that exact scope.

### 6.1. Reading Source Does Not Mean Trusting Code

Repository read permission lets a runner fetch source, but that source may contain build scripts, plugins, or tests modified by a contributor. When running a build, the runner executes code in the repository.

Thus, a job with a read-only token can still have malicious code in a build script attempting to steal other credentials present in the environment. Protecting secrets requires considering both file/process access rights and what code gets executed.

## 7. Permissions for Submitting Analysis and Reading Results

Scanners typically need a credential to authenticate with the analysis server. This credential should:

- Only have permission to submit or execute analysis for the assigned project.
- Only have permission to read tasks/results if a wait step needs to poll them.
- Not have permission to modify quality profiles or quality gates.
- Not have permission to manage users/groups.
- Be stored in the CI secret store.
- Be rotatable/revocable without affecting other identities.

If the scanner CLI and server API use two different token types, separate them. If the platform supports only one token, scope the token to the specific project and shortest practical validity period.

### 7.1. Do Not Put Tokens in Source or Command Logs

Avoid:

- Committing tokens into repositories.
- Placing tokens in configuration files published as artifacts.
- Printing all environment variables to logs.
- Passing tokens via command-line arguments if process lists can expose them.
- Putting tokens in URLs or query strings.
- Logging tokens in exceptions or debug dumps.

Use CI secret masking, secure environment injection, or supported credential helpers. Remember that masking does not protect every form of encoding or transforming secrets; scripts should not deliberately print secret values.

## 8. PR Status and Comment Write Permissions

Writing PR status is a capability separate from reading source or submitting analysis.

PR feedback can include:

- Check runs or commit statuses.
- Quality gate results.
- Inline annotations by finding.
- Summary comments.
- Links to dashboards/reports.

If a bot only needs to update checks, do not grant permissions to write repository contents or merge. If the bot needs to create comments, grant only the exact issue/PR comment permission per the platform. Avoid using tokens with source-push permissions just to write a status.

### 8.1. Separating Check Status from Merge Permission

A bot can report a failed or passed gate without having merge permissions. Branch protection should be configured separately to require mandatory checks before merging.

Do not give the bot auto-merge rights simply because it publishes results. If automated merging exists, it is a separate function with distinct conditions, owners, and audits.

### 8.2. Binding Status to the Exact Commit

Bots must update checks for the exact commit that was analyzed. If a PR receives a new commit, old checks must not be treated as results for the new commit.

Metadata should include commit SHA, PR number, analysis ID, and pipeline run ID. Before publishing results, verify whether the publish status still matches the current head SHA.

### 8.3. Idempotency When Updating Feedback

If a job reruns, the bot should update existing checks/comments using a stable identifier instead of creating duplicate comments. Write permissions should suffice for upserting feedback without expanding into code modification or PR management rights.

## 9. Managing Quality Profiles and Gates Is a Separate Administrative Permission

Quality profiles, rule parameters, quality gates, baselines, and exclusions can affect results across many repositories. Anyone or any job able to modify them must be treated as holding policy administration privileges.

Separate the roles:

- **Viewer:** views profiles, gates, and results.
- **Project analyst:** runs analysis and reads results within a project.
- **Project quality owner:** proposes or manages configurations within project scope if delegated.
- **Organization quality admin:** manages shared profiles/gates and organization-wide policies.
- **Platform administrator:** administers users, integrations, instances, and system permissions.

Not every platform has these exact roles. Map them to the actual permission model and avoid granting permissions broader than responsibilities.

### 9.1. Configuration Changes Require Review

Changing rules, thresholds, exclusions, or baselines can flip a gate pass/fail even when source code is unchanged. Therefore:

- Require a change request and rationale.
- Review by an appropriate owner.
- Record who made the change and when.
- Test impact on representative projects.
- Maintain configuration versions or snapshots if supported.
- Have a rollback plan.
- Notify affected teams.

Do not let regular PR pipelines modify gates on their own to make that PR pass.

## 10. Separation of Duties

Separation of duties reduces the risk of one identity creating, approving, and hiding critical changes.

Examples:

- The code author does not grant admin permissions to the pipeline token.
- The scanner upload job cannot edit profiles/gates.
- The PR bot only writes statuses/comments, cannot merge.
- The quality admin modifies gates but needs no source-push permission.
- The release approver reviews evidence and approves per policy without altering original reports.

For high-impact changes, require another person to review or approve. Processes do not need to be overly complex for every change; control rigor should be proportional to impact scope.

## 11. Managing Secrets in CI

Secrets can be scanner tokens, repository tokens, webhook signing secrets, or artifact store credentials.

Required practices:

1. Store secrets in a secret manager or CI secret store.
2. Expose secrets only in jobs/steps that truly need them.
3. Do not use secrets in jobs running untrusted code.
4. Mask logs and avoid environment dumps.
5. Rotate on schedule or upon signs of exposure.
6. Revoke tokens that no longer have an owner or purpose.
7. Periodically audit permissions and last-used metadata.
8. Separate secrets by project/environment where appropriate.

Do not use a single shared secret for all repositories and environments. If one token leaks, the blast radius becomes far greater.

### 11.1. Short-Lived Credentials and Workload Identity

If the platform supports OIDC or workload identity, CI can exchange a job's identity for short-lived credentials. This avoids storing long-lived tokens in repositories or CI secret stores.

Restrict trust policies by:

- Repository.
- Branch or tag.
- Workflow/job identity.
- Environment.
- Token audience.
- Provider/issuer.
- Validity duration.

Do not accept every workflow in the organization merely because the token comes from the same CI provider. Trust policies must pinpoint the exact allowed workloads.

### 11.2. Rotation and Revocation

Every credential needs an owner, creation date, scope, and rotation/revocation procedure. When developers leave teams, pipelines are replaced, or projects are retired, review associated credentials.

If token compromise is suspected:

- Revoke or disable the token.
- Issue new credentials with appropriate scope.
- Inspect audit logs and anomalous usage.
- Identify jobs, artifacts, and logs that might contain the secret.
- Handle copies per incident procedures.
- Confirm pipelines use the new credentials.

## 12. Fork PRs and Untrusted Code

Fork PRs can be opened by external contributors or untrusted workflows. Builds/tests can run arbitrary scripts from the PR repository. If the job also receives write-scoped secrets, scripts can attempt to exfiltrate secrets or use tokens to alter resources.

Safe structure:

- Use secretless jobs for building/testing untrusted code whenever possible.
- Grant only necessary read-only checkout tokens.
- Separate write-privileged feedback publishing steps from steps running PR code.
- Do not pass secrets via artifacts that other jobs can arbitrarily read.
- Require approval before running privileged jobs on fork PRs.
- Restrict default workflow permissions.
- Use isolated runners and separate workspaces for untrusted code.
- Do not run privileged workflows on unreviewed source.

### 12.1. Separating Build/Scan and Publish

A model can be:

1. Job A checks out source, builds, tests, and generates reports; holds no PR write tokens.
2. Job B receives verified artifacts from Job A, reads analysis results with necessary permissions, and writes checks/statuses.
3. Job C with separate approval performs release/deploy if the gate passes.

Job B should not execute arbitrary scripts taken from artifacts. It should only parse data against validated schemas and call permission-scoped APIs.

If the scanner needs a secret to upload, separate the upload step from the build part running untrusted code, or use short-lived tokens issued after approval per CI capabilities. Evaluate carefully because even scanner steps can be affected by repository plugins/scripts.

## 13. Protecting Runners and Execution Environments

Narrowly scoped tokens can still be abused if the runner is compromised. Protecting runners is part of the permission model.

You should:

- Use ephemeral runners or clean workspaces for sensitive jobs.
- Do not share processes/workspaces across untrusted repositories.
- Restrict network egress where appropriate.
- Keep runner images and build tools updated.
- Separate runners for untrusted PRs and releases.
- Clean credentials from workspaces after use.
- Do not run privileged jobs on machines holding shared data or tokens.
- Record job identity and runner identity in audits.

If using self-hosted runners, manage host patching, OS permissions, container isolation, and secret access. A long-lived runner can retain credential files or artifacts from prior jobs if not properly cleaned.

## 14. Artifact and Report Store Permissions

Reports and artifacts can contain source paths, issue details, dependency versions, or code snippets. Separate artifact read/write permissions from repository management permissions.

Examples:

- Build jobs can upload reports to a run-specific staging area.
- Analysis jobs can read reports for that run.
- Developers can download reports in projects they are permitted to access.
- Release evidence services can store bundles in archives.
- Only retention services or administrators can delete artifacts per policy.

Avoid buckets or artifact stores with public read access. Use paths tied to projects/runs and validate metadata before granting access.

If Job A uploads an artifact and Job B reads it, verify the artifact came from a trusted workflow run and the expected commit SHA. Do not rely solely on filenames supplied by a PR contributor.

## 15. Protecting Configuration Changes with Version Control and Approvals

If quality profiles or pipeline configurations can be managed as files in a repository, use pull requests to review changes. If configurations live solely on a server, enforce equivalent auditing and approval mechanisms.

A change process can include:

1. Proposing the change and affected project scope.
2. Describing the rationale and expected outcome.
3. Review by quality/security owners.
4. Testing on a pilot project or sample analysis.
5. Approval and application.
6. Recording revision, actor, and timestamp.
7. Monitoring impact on findings and gates.
8. Rollback if the change produces unintended results.

Do not let PR pipeline credentials have permissions to modify protected policy files or update server configurations outside the review process.

## 16. Branch Protection and Merge Conditions

Quality gates are only effective if the repository platform enforces required checks against the exact commit.

Configure:

- Continuous inspection checks as required checks if policy mandates.
- Checks bound to the exact head SHA.
- Only authorized identities able to write the corresponding checks if supported by the platform.
- Branch protection preventing bypassing checks outside approved processes.
- Audited and narrowly scoped admin bypasses.
- Merge queues or auto-merge re-checking the state of the commit being merged.
- Pushing new commits invalidating old checks so stale checks are not treated as current.

Do not grant merge permissions to a scanner just so it can report a gate. The repository platform is responsible for enforcing merges; the scanner/CI supplies check results.

## 17. Controlling API Permissions and Rate Limits

An integration bot may call multiple APIs to read tasks, write checks, create annotations, or fetch artifacts. Identify which APIs are actually required.

Practices:

- Select narrow permissions per endpoint/action.
- Do not use admin APIs for routine read operations.
- Respect rate limits and retry policies.
- Do not retry 401/403 errors indefinitely.
- Log request IDs and correlation IDs, never tokens.
- Distinguish permission errors from service errors.
- Revoke unused scopes.

When an API returns 403, do not solve it by immediately granting full permissions. Identify the denied endpoint, principal, and action; then add only the exact minimum scope if that action is genuinely required.

## 18. Auditing and Permission Monitoring

You must be able to answer who did what, with which identity, and on which resource.

Audit events can record:

- Actor/user/service account.
- Repository/project/resource.
- Action and permission used.
- Pipeline run, job, and commit SHA.
- Token identity or credential reference (never secrets).
- Timestamp and outcome.
- Request/correlation ID.
- Before/after configuration changes where applicable.

Activities to monitor:

- Tokens created, rotated, or revoked.
- Permission scopes expanded.
- Pipelines writing status to out-of-scope PRs.
- Profiles/gates/exclusions modified.
- Suppressions or baselines updated.
- Repeated access denials.
- A token used from an unexpected repository or runner.
- A bot attempting to merge or modify source outside its function.

Audit logs must be protected against tampering/deletion by the monitored identities themselves. Audit retention follows governance and incident response policies.

## 19. Example: Splitting Permissions for a Java PR Pipeline

Suppose a Java repository has a pipeline consisting of build/test, scanner upload, gate wait, and PR feedback.

One way to split responsibilities:

| Step | Identity | Required permissions | Unneeded permissions |
|---|---|---|---|
| Checkout/build/test | CI checkout identity | Read repository, read needed dependency registries | Write source, admin profiles |
| Upload analysis | Scanner identity | Submit analysis for corresponding project | Merge PRs, manage users |
| Wait/read gate | Analysis reader | Read task/result/gate | Modify profiles/gates |
| Publish PR check | PR status bot | Write check/status and needed annotations | Push source, merge PRs |
| Change quality policy | Quality admin via approval process | Update profiles/gates within assigned scope | Build job runtime token |

If the platform merges upload and read-result into a single token, scope the token to the specific project. If the PR is from a fork, build/test runs with read-only permissions or without secrets; write-privileged steps run only after verifying artifacts and trust conditions.

## 20. Example Workflow Permission Configuration Under Least Privilege

The example below is illustrative pseudo-YAML to demonstrate the concept, not a schema directly usable on a specific CI provider:

~~~yaml
permissions:
  repository:
    contents: read
    pull_requests: read

jobs:
  build_and_test:
    permissions:
      repository_contents: read
    secrets:
      scanner_token: unavailable

  submit_analysis:
    permissions:
      repository_contents: read
      analysis_project: submit
    secrets:
      scanner_token: scoped_project_token

  publish_feedback:
    permissions:
      analysis_result: read
      pull_request_checks: write
    secrets:
      pr_status_token: short_lived_token

  manage_quality_policy:
    trigger: approved_configuration_change
    permissions:
      quality_profile: write
      quality_gate: write
    approval: quality_owner
~~~

Field names are purely conceptual. In real CI, use the permission syntax and token scopes supported by the provider. Do not copy this illustrative configuration into a pipeline without checking platform documentation.

The key takeaway is that build/test needs no PR write token; the scanner needs no policy admin permission; the feedback bot needs no source push permission; policy changes go through separate approval.

## 21. Common Errors

| Error | Risk | Remediation |
|---|---|---|
| Using a developer's personal access token for CI | Token tied to an individual, scope may be overly broad, hard to rotate | Use service/workload identities |
| One admin token used across all jobs | Compromise in one job affects the entire system | Separate identities and scopes |
| Scanner token has gate-editing permission | Code running in the pipeline can alter policies | Grant only submit/read result |
| PR bot has push and merge permissions | Feedback bot can edit or merge source code | Grant only write check/comment |
| Secrets exposed in fork PRs | Untrusted code can steal secrets | Do not expose secrets prior to approval |
| Using a token able to read all repositories | Expands source access surface | Scope strictly to required repositories/dependencies |
| Writing tokens to logs or artifacts | Credentials can leak via stored outputs | Secret stores, masking, and output checks |
| Failing to rotate old tokens | Forgotten credentials remain valid | Inventory, expiry, and revocation |
| Granting admin rights to fix 403 errors | Creates excessive privileges and hinders auditing | Identify the missing endpoint/action |
| Build job can edit quality configs | PRs can lower thresholds to pass themselves | Separate policy admin and approvals |
| Sharing runners between untrusted PRs and releases | Risk of credential or workspace leakage | Isolate runners/workspaces |
| Checks not bound to the exact commit | Stale gates can apply to new code | Correlate SHA, task ID, and run ID |

## 22. Permission Granting and Pipeline Protection Checklist

### Identity and Scope

- [ ] Each job has an identity matching its exact task.
- [ ] Personal tokens are not used as shared pipeline credentials.
- [ ] Repository scope and project scope are restricted.
- [ ] Read, submit, status write, and admin are separated.
- [ ] Tokens have owners, purposes, and expiry/rotation policies.
- [ ] Short-lived credentials/workload identities are preferred where supported.

### Secrets and Runners

- [ ] Secrets reside in a secret manager/CI secret store.
- [ ] Secrets are exposed only to jobs/steps needing them.
- [ ] Secrets are not logged, committed, or uploaded.
- [ ] Fork PRs do not receive write or admin secrets.
- [ ] Runners for untrusted code are isolated.
- [ ] Workspaces and credentials are cleaned up after jobs.

### PR Feedback and Branch Protection

- [ ] Bots have only required check/status/comment permissions.
- [ ] Bots lack merge rights unless explicitly required separately.
- [ ] Checks bind to the exact commit SHA.
- [ ] Required checks are configured on the repository platform.
- [ ] Reruns update existing feedback using stable identifiers.
- [ ] Stale checks do not substitute for new commit results.

### Quality Policy and Auditing

- [ ] Profiles, rules, gates, and baselines have owners.
- [ ] Policy changes require review/approval.
- [ ] Scanner runtime tokens lack policy admin permissions.
- [ ] History exists showing who changed configurations and when.
- [ ] Audits cover token creation, scope changes, and revocations.
- [ ] Permissions are periodically reviewed and revoked when no longer needed.

## 23. Long-Term Operational Principles

Pipeline permissions must be treated as part of continuous inspection architecture. When adding repositories, modules, scanners, or PR integrations, update the permission matrix and verify that new identities have only necessary permissions.

Periodically review active tokens, bot permissions, runners, webhook receivers, and quality administrators. When switching CI providers or migrating from long-lived tokens to workload identities, verify trust policies, audiences, repository/branch conditions, and validity durations.

In particular, separate code execution from write-privileged actions. Code inside a PR can modify build scripts; therefore, never let a job running untrusted code simultaneously hold secrets able to write statuses, alter configurations, or deploy. Establish clear boundaries across build/test, analysis submission, feedback publishing, and policy administration.

## 24. Conclusion

Granting permissions as needed lets continuous inspection operate without expanding blast radius if a job, token, or integration fails. Separate permissions for reading source, submitting analysis, reading results, writing PR statuses, managing artifacts, and administering profiles/gates; bind each permission to a specific identity, resource, and duration.

Use secret stores, short-lived credentials, isolated runners, branch protection, approvals for policy changes, and audit logs to protect the entire flow. When scanners can only analyze, PR bots can only publish feedback, and only quality admins can alter policies, pipelines become easier to govern and quality gate results carry higher trustworthiness.
