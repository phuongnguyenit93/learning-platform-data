# Review Requirements for Pipeline Files and Executable Scripts

In `DEVSECOPS_PIPELINE_SECURITY`, changes to workflows, build scripts, or deployment configurations can alter which code gets executed, what permissions are granted, and which artifacts are released. Therefore, the review process must treat these files as critical security components of the system. A pull request that modifies only a few lines of YAML or shell script can still expand runner permissions, disable a security gate, leak secrets into logs, or allow deployment from an unverified source.

Review requirements must clearly define **which files require expert approval, who has approval authority, what must be inspected, and what evidence demonstrates the process was followed**. Reviews must be bound to the exact final revision of the change and enforced by the source code management platform or controlled policy. An "approved" label or confirmation in a pull request description does not by itself prove that security requirements have been met.

## 1. Defining the scope of files requiring special review

It is not only files named "workflow" that affect the pipeline. Inventory all files that directly or indirectly control execution behavior, permissions, checks, and releases.

| File group | Examples | Why expert review is required |
|---|---|---|
| Pipeline definitions | Workflow YAML, pipeline definitions, jobs/steps, triggers, and conditions | Can change triggering events, job ordering, selected runners, and executed actions. |
| Pipeline-invoked scripts | Shell, PowerShell, Python, Makefiles, task runners, and packaging scripts | Can execute commands, process inputs, read environment variables, or alter artifacts. |
| Build and container configs | Dockerfiles, build arguments, build contexts, builder configs, and toolchains | Can alter download sources, build commands, build permissions, and image contents. |
| Check configurations | SAST, DAST, dependency scans, secret scans, tests, policies, and severity thresholds | Can prevent checks from running, alter thresholds, or cause failures to be treated as success. |
| External pipeline components | Actions, plugins, reusable workflows, container images, and remotely fetched scripts | Can introduce new code onto the runner with the job's privileges. |
| Permissions and identities | Permission blocks, service accounts, OIDC trust policies, runner groups, and environment mappings | Can expand read/write permissions, secret access, or deployment reach. |
| Release and deployment | Release scripts, manifests, Helm charts, Terraform, Kubernetes YAML, and deploy policies | Can alter artifacts, environments, resources, or production change scope. |
| Evidence and exceptions | Security gate policies, allowlists, suppression files, waivers, and audit configurations | Can bypass findings, lower protection levels, or break traceability. |

The inventory must include indirectly invoked files. For example, a workflow calls `./ci/build.sh`; modifying `build.sh` can be just as critical as modifying the workflow. One script may call another script, download tools, or read configurations from another directory. Reviewers must see a broad enough dependency chain to understand the actual impact.

Policies located outside the repository also require owners and corresponding review processes. Branch protection, runner administration permissions, secret mappings, environment approvals, identity trust policies, and registry configurations can alter pipeline behavior even when they do not appear in a pull request diff. Manage such changes through an audited configuration system with equivalent approval requirements.

## 2. Classifying change sensitivity levels

Not every pipeline change carries the same risk. Use the following matrix to determine minimum reviewers and evidence. Organizations should calibrate tiers based on architecture, system criticality, and platform capabilities.

| Tier | Example changes | Suggested review requirements |
|---|---|---|
| Routine | Editing messages, job names, or documentation without affecting execution logic | One reviewer knowledgeable about the related component; basic automated checks. |
| Behavior-impacting | Adding/modifying build steps, tests, scripts, dependencies, or job conditions | Reviewer owning the pipeline or build; inspect diffs of all invoked scripts; mandatory pipeline validation. |
| Security-sensitive | Changing triggers, permissions, secret mappings, runner pools, external actions, scanners, or security gates | Security/pipeline specialist reviewer; independent review; policy checks; explicit verification of privilege and trust-boundary impacts. |
| Release-privileged | Changing publishing, artifact signing, releases, deployments, production environments, or trust policies | Independent approval from release/security owners; environment approval per policy; artifact and permission verification; full audit trail. |

When a pull request touches multiple file groups, apply the highest requirement among those groups. If the impact of a change cannot be determined, temporarily classify it at a higher sensitivity tier until the author explains the execution flow and associated permissions.

## 3. Ownership and reviewer assignment

Every critical file group needs a clear owner. The owner must understand how the component executes, what permissions it uses, and which systems are affected. Assignments can follow these roles:

| Role | Review responsibilities |
|---|---|
| Pipeline/build owner | Inspect workflow logic, dependencies, runners, scripts, and build reproducibility. |
| Security owner | Inspect permissions, secrets, trust boundaries, security gates, external components, and supply chain risks. |
| Release/operations owner | Inspect input artifacts, target environments, deployment scope, approvals, and rollback capability. |
| Application owner | Confirm changes align with the application's build/test/deploy process and do not break operational assumptions. |
| Repository administrator | Ensure branch protection, CODEOWNERS, required checks, and bypass rights are properly configured. |

One person may hold multiple roles in a small team, but for changes that can grant production privileges or alter security policies, independent approval should be required. Authors must not self-approve their own changes. Bots can run automated checks, but cannot replace accountable human reviewers assessing impact.

### Using CODEOWNERS or equivalent ownership mechanisms

A `CODEOWNERS` file maps paths to responsible teams or individuals for review. The example below uses syntax common to platforms supporting `CODEOWNERS`; team names and paths must be adapted to the actual repository.

```text
# Workflows and pipeline orchestration logic
/.github/workflows/          @platform-security @build-platform

# Build, test, and packaging scripts
/ci/                         @build-platform
/scripts/build/              @build-platform
/Makefile                    @build-platform

# Check and policy configurations
/security/pipeline-policy/   @security-engineering
/security/scanners/          @security-engineering

# Release and deployment
/release/                    @release-engineering @security-engineering
/deploy/                     @release-engineering
/infra/                      @cloud-platform

# The ownership file itself must also be protected
/.github/CODEOWNERS          @repository-admins @security-engineering
```

On many platforms, the last matching rule overrides earlier rules; check your platform's documentation to avoid accidentally dropping required reviewers. `CODEOWNERS` only enforces ownership requirements when branch protection or an equivalent rule mandates code owner approval. Protect the `CODEOWNERS` file itself, branch protection settings, and reviewer teams; otherwise, a contributor could alter the protection mechanism and self-merge.

Do not assign an overly broad group as owner of everything if that group lacks domain expertise or cannot respond. Periodically review team memberships, remove inactive accounts, and ensure backups exist when owners are away. Sensitive paths omitted from `CODEOWNERS` also represent a process gap.

## 4. Mandatory configuration to enforce reviews

Review requirements must be enforced by the platform. Typical required controls include:

- Protect main and release branches; block direct pushes or unauthorized force-pushes.
- Require an approval count matching sensitivity level; mandate code owner review for protected paths.
- Require approvals from someone other than the pull request author; do not count the author's approval.
- Dismiss or require re-approval when new commits alter previously reviewed content (dismiss stale approvals or equivalent).
- Require important review conversations to be resolved before merging.
- Require pipeline lint, policy checks, and security checks to pass before merging.
- Restrict bypass rights for admins, bots, and emergency procedures; every bypass must have a reason and an audit event.
- For deployment changes, require independent environment approval before issuing credentials or executing privileged actions.

Setting names and capabilities vary by platform. What must be verified is the end state: who can merge, who can bypass rules, whether approvals remain valid after new commits, and whether privileged jobs are genuinely blocked when required checks fail.

## 5. What reviewers need to inspect

Reviews are not just for catching syntax errors. Reviewers must understand how a change affects triggers, permissions, data, runners, security gates, and artifacts. The checklist below can be used for each pull request.

### Triggers and event sources

- Which events can trigger the workflow after this change? Push, pull request, tag, schedule, webhook, or another workflow?
- Can the workflow run from forks or unreviewed branches? If so, how are permissions and runners restricted?
- Are parameters from pull requests, issues, webhooks, tags, or branch names validated before use?
- Can branch/tag filter conditions be bypassed using ref names, expressions, or untrusted metadata fields?
- Are there manual trigger paths or reusable workflows that bypass protection conditions?

### Permissions and secrets

- Are token permissions declared with least privilege per job? Were any new write permissions added?
- Which jobs can see secrets? Are secrets passed into jobs handling untrusted code, logs, artifacts, or outputs?
- Are credentials short-lived and scoped to the right repository, workflow, ref, environment, or resource?
- Does the change expand runner permissions, service accounts, OIDC trusts, or administrative privileges?
- Can build, publish, signing, and deploy permissions be separated into independent identities?

### Scripts and executable commands

- Which scripts are called directly or indirectly? Are all relevant scripts included in the diff and reviewed?
- Is input data interpolated directly into shell commands, PowerShell expressions, or executable paths?
- Are there commands downloading and executing code from URLs, unpinned packages, or unverified sources?
- Do scripts write files outside the workspace, modify the host, spawn background processes, or alter runner configuration?
- Are exit codes and errors from security steps handled explicitly? Can failures be swallowed or turned into success?

### Runners and external components

- Is the job moved to a different runner pool or granted new network/host access?
- Is the runner shared with lower-trust jobs or other repositories?
- Are actions, plugins, reusable workflows, and images pinned to immutable versions or verified digests?
- Does the change add privileged containers, host sockets, volume mounts, or administrative capabilities?
- Can caches and workspaces carry data from an untrusted job to a privileged job?

### Security gates and artifacts

- Which checks are added, removed, altered in threshold, or made optional?
- How are scanner failures, timeouts, or missing reports handled?
- Do exceptions/suppressions specify scope, justification, approver, and expiration?
- Are artifacts identified by digest and bound to commit, workflow, run ID, and builder identity?
- Do publish/deploy jobs re-verify provenance, signatures or attestations, and gate statuses?
- Does the change rebuild artifacts at the release step, causing contents to differ from the tested version?

### Deployment and auditing

- Are target environments and affected resources properly scoped?
- Is independent environment approval required before issuing production credentials?
- Does the job record requester, approver, execution identity, digest, and outcome?
- Can it roll back and precisely identify previous/subsequent versions?
- Can logs leak secrets or allow the job to modify/delete its own evidence?

## 6. Recommended review workflow

A consistent process helps reviewers understand changes and preserves auditable evidence.

1. **Author declares scope.** Describe the purpose, list of affected pipeline/script files, related triggers, new permissions, runners, secrets, security gates, and target environments. Explicitly call out indirect changes to scripts or external components.
2. **System routes by path.** `CODEOWNERS` or automated policies identify owner groups and review tiers based on changed files. If a pull request spans multiple domains, require all corresponding owners.
3. **Pre-review automated checks.** Run formatters/linters, workflow validation, policy-as-code, secret detection, action/image reference checks, and checks for permission or trigger changes. Results must be clearly visible and tied to the commit.
4. **Reviewer inspects diffs and execution flow.** Read indirectly invoked files as well; trace inputs, permissions, runner state, artifacts, and target systems. Request explanations for unclear changes or missing evidence.
5. **Testing in a safe context.** Run dry runs, pipeline tests, or tests with dummy data in an isolated environment. Never test unreviewed changes on runners with production secrets.
6. **Commit-bound approval.** After updates from review feedback, require fresh approvals per policy. Do not treat prior approvals as valid if the diff changed.
7. **Merge and record.** Merge only when required checks, owner approvals, and branch rules pass. Record commit, reviewers, timestamp, policy results, and any exceptions.
8. **Post-merge monitoring.** Observe the first run, granted permissions, artifact digests, and release results; verify actual behavior matches the pull request's intent.

## 7. Automated checks supporting reviews

Human reviewers cannot catch every configuration error in large diffs alone. Combine reviews with repeatable automated checks enforced as required status checks.

| Automated check | Example findings | How to use results |
|---|---|---|
| Workflow lint/validation | Schema errors, unreachable jobs, missing references, or invalid conditions | Block merge on invalid configuration. |
| Policy-as-code | Broad write permissions, disallowed triggers, misused production runners | Block policy-violating changes; require owners to handle controlled exceptions. |
| Secret scanning | Secrets accidentally added to files or scripts | Block merge and remediate potentially exposed credentials. |
| Dependency/action pinning | Actions or images using floating tags, unapproved sources, or unvetted versions | Require version/digest pinning and update reviews. |
| Static analysis for scripts | Dangerous commands, shell injection patterns, unsafe error handling | Surface findings with location and severity for reviewer evaluation. |
| Diff-aware security check | Removed security gates, relaxed thresholds, altered permissions or deploy conditions | Automatically request security reviewers or block per policy. |
| Pipeline simulation | Unexpected trigger/job graphs or privileged jobs running from invalid sources | Verify execution conditions in a test environment. |

Do not treat a "no findings" result as sufficient evidence if the scanner failed to run or did not produce a report. Pipelines must distinguish between `pass`, `fail`, `error`, and `not run`; for mandatory gates, an indeterminate state must block privileged actions or require an approved exception.

## 8. Example of a permission change requiring review

Suppose a pull request adds package write permission to a verification job. Reviewers should ask why the `verify` job needs that permission, which packages are written, whether the job processes code from forks, and whether the permission could be used to overwrite official packages.

The example below is a conceptual configuration, not syntax for a specific platform:

```yaml
jobs:
  verify:
    permissions:
      repository: read
      package: none
    runner: isolated-untrusted

  publish:
    needs: [verify]
    permissions:
      package: write
    runner: isolated-publisher
    environment: release
```

Reviewers must verify that the platform actually enforces per-job permissions, that `verify` does not inherit excess permissions at the workflow level, and that `publish` only runs when source, artifact, security gates, and approvals satisfy policy. A plausible-looking YAML snippet is insufficient if platform settings or actual tokens still grant broader permissions.

## 9. Handling exceptions and emergency changes

Occasionally, emergency pipeline fixes are needed to restore service or mitigate an actively exploited vulnerability. Emergency procedures must be defined upfront, specifying who can invoke them, permitted change scope, how reasons are logged, and review deadlines.

Principles to apply:

- Only designated individuals/groups may use break-glass mechanisms; do not grant general bypass rights to all maintainers.
- Record the ticket or incident, commit, executor, approver, scope, justification, and timestamp.
- Keep changes minimal in scope and shortest in duration; avoid long-lived privilege expansions to solve temporary incidents.
- If prior review is impossible, require independent post-change review within a defined timeframe; explicitly log it as an exception.
- Re-verify security gates, runner permissions, secrets, and artifacts after recovery.
- Revoke bypass privileges and close exceptions once no longer needed; monitor to ensure no temporary configurations remain.

Exceptions must be tied to an accountable owner and evidence. An exception without an expiration date or follow-up review becomes a permanent shortcut around protection processes.

## 10. Review evidence and auditing

To prove pipeline changes were properly reviewed, retain at least:

| Evidence | Required contents |
|---|---|
| Pull request/merge request | Purpose, file list, impact description, linked ticket/incident, and final commit. |
| Review record | Reviewers, role/owner, comments, approvals or change requests, and timestamps. |
| Required checks | Results from lint, policy, secret scan, workflow validation, and security gates tied to the commit. |
| Protection configuration | History of `CODEOWNERS`, branch protections, bypass rights, required reviewers, and environment approvals. |
| Exceptions | Reason, scope, approver, expiration, compensating controls, and follow-up review results. |
| Post-merge results | Workflow run ID, runner identity, granted permissions, artifact digest, provenance, and deployment actions. |

Logs must be stored in a system with restricted access and tamper protection against the jobs being reviewed. Use audit logs from the SCM platform, CI system, and target environments to link the change author to the final artifact. Retention periods must satisfy investigative needs and organizational policies.

## 11. Checklist for reviewers and repository owners

- [ ] Relevant workflow files, indirectly called scripts, and release configurations are identified.
- [ ] Every sensitive path has an appropriate owner and genuinely qualified reviewers.
- [ ] `CODEOWNERS` or an equivalent mechanism is enforced by branch protection; the ownership file itself is protected.
- [ ] Authors cannot self-approve; approvals are refreshed when the diff changes per policy.
- [ ] Triggers, event sources, and input data are evaluated for trustworthiness.
- [ ] Token permissions, secrets, runners, network access, and identities are strictly least-privilege.
- [ ] Scripts do not interpolate untrusted data into commands; errors and exit codes are handled explicitly.
- [ ] Actions, images, and reusable workflows are pinned to immutable versions or verified digests.
- [ ] Security gates, thresholds, and exceptions are reviewed; scanner errors are not treated as success.
- [ ] Artifacts are bound to digests, commits, run IDs, and provenance; publish/deploy jobs re-verify before acting.
- [ ] Environment approvals and deployment permissions are enforced independently.
- [ ] Required checks, review records, bypasses, and post-merge results are retained for auditing.

Review requirements are only valuable when they cover the entire execution path and are consistently enforced by the platform. Whenever a change can affect permissions, secrets, runners, security gates, or target systems, reviewers must understand that impact and leave evidence bound to the exact commit being released.
