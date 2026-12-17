# Risk of Modifying Pipeline Files to Alter Behavior or Escalate Privileges

In `DEVSECOPS_PIPELINE_SECURITY`, pipeline files are part of the security control plane. Workflow YAML, build scripts, deployment configuration files, and references to actions or plugins determine what code runs, which conditions are skipped, which runners are used, and which credentials can be issued. Therefore, a small change in these files can alter the entire trust level of the pipeline even when application code does not change.

The threat model must treat modifying pipeline files as an independent attack vector. An attacker may attempt to introduce malicious changes into a trusted branch, cause workflows to run in a privileged context, steal secrets, bypass security gates, substitute artifacts, or deploy unapproved content. The goal of the analysis is to identify who can alter pipeline behavior, what paths changes travel through, which permissions can be affected, and which controls prevent or detect such behavior.

## 1. Scope and assets to protect

Do not limit the survey to the workflow directory. Include in scope every file or configuration source that can affect execution decisions or pipeline privileges:

| Asset | Examples | Impact if modified without authorization |
|---|---|---|
| Workflow definitions | Workflow YAML, pipeline definitions, triggers, jobs, steps, and dependency conditions | Running unexpected jobs, skipping check steps, or triggering privileged actions at the wrong time. |
| Build scripts and configurations | Makefiles, shell scripts, build files, Dockerfiles, build arguments | Executing unreviewed commands, altering artifact contents, or reading data in the build environment. |
| Check configurations | Test rules, SAST, dependency scans, secret scans, and severity thresholds | Preventing checks from running, suppressing failures, or returning passing results despite unmet conditions. |
| Permission and identity configurations | Permission blocks, service accounts, OIDC trust policies, environment mappings | Granting repository, registry, or cloud write permissions broader than needed. |
| External component references | Actions, plugins, reusable workflows, container images, and remotely downloaded scripts | Introducing external code into the execution domain or changing behavior when references drift. |
| Release and deployment configurations | Release manifests, deploy scripts, charts, IaC, and policies | Pushing wrong artifacts, changing target environments, or expanding deployment scope. |
| Evidence and logs | Audit configurations, gate reports, attestations, and job results | Losing traceability, concealing changes, or leaving release decisions unsubstantiated. |

Protected assets are not limited to file integrity. Identify secret confidentiality, pipeline availability, artifact integrity, approver identities, and the desired state of target systems as well. A modified workflow can affect multiple assets simultaneously.

## 2. Actors, motives, and entry points

Actors can include external contributors submitting pull requests, compromised developer accounts, users with repository write permissions lacking appropriate intent or review capability, maintainers of external actions/plugins, or compromised automation accounts. Do not assume everyone with merge permissions is authorized to alter the release mechanism.

Common entry points include:

- Pull requests from forks or contributor-controlled branches that modify both application code and workflows.
- Direct commits to development or release branches due to incomplete branch protection and reviews.
- Changes to scripts, build files, container build contexts, or configuration files invoked indirectly by workflows.
- Updates to actions, plugins, reusable workflows, images, or pipeline tool dependencies.
- Input parameters from webhooks, issues, pull request titles/bodies, tags, branch names, or external metadata concatenated into shell commands or conditional expressions.
- Bot accounts, automation tokens, or code synchronization processes with broad write permissions.
- Environment configurations, secret mappings, or trust policies managed outside the repository that can be changed independently.

Analysis must capture both direct and indirect changes. For example, a workflow may remain unchanged while a script it calls is modified; a workflow file may remain unchanged while an action referenced by tag is updated at the external source.

## 3. Trust flow model

The following diagram shows how changes from the repository can affect permissions and target systems. Control points must protect both the path introducing changes and the moment workflows execute those changes.

```mermaid
flowchart TD
    Actor[Contributor / compromised account] --> Change[Pull request or commit]
    Change --> Review[Review and branch protection]
    Review --> Repo[Repository: workflows, scripts, configs]
    Repo --> Event[Trigger and orchestrator]
    Event --> Runner[Execution runner]
    Runner --> Secret[Issued tokens and secrets]
    Runner --> Gate[Build, test, scan, and security gates]
    Runner --> Artifact[Artifact and provenance]
    Gate --> Decision[Release decision]
    Artifact --> Decision
    Decision --> Publish[Publish / deploy]
    Publish --> Target[Registry and target systems]
    Repo -.-> Audit[Audit logs and evidence]
    Event -.-> Audit
    Runner -.-> Audit
    Decision -.-> Audit
```

At each arrow, ask what data or permissions are transferred, which party controls the input, how the receiving party verifies it, and what evidence exists for investigation. Reviewing a pull request is an input control; checking permissions and event sources when the workflow runs is an execution control; verifying artifacts before deployment is an output control. These layers complement each other.

## 4. Representative threat scenarios

| Scenario | How pipeline behavior is altered | Potential consequences | Key controls |
|---|---|---|---|
| Bypassing security gates | Modifying job conditions, removing scan steps, making gates optional, or turning scanner errors into success status. | Vulnerable code or risky dependencies are released. | Mandatory review for CI configs; independently protected policy gates; mandatory status checks on the release side. |
| Stealing secrets via jobs | Adding steps to read environment variables, changing token permissions, or running untrusted scripts in jobs with secrets. | Exposure of tokens, signing keys, registry credentials, or cloud access info. | No secrets for untrusted jobs; per-job permissions; short-lived credentials; runner isolation; secret access monitoring. |
| Privilege escalation | Altering permissions, runner labels, environments, or trust conditions so jobs receive write/deploy rights. | Writing to repositories, publishing packages, or modifying resources out of scope. | Least privilege; two-person review; out-of-workflow policies; binding federated identities by repository/ref/workflow. |
| Code execution from inputs | Passing pull request or webhook data into shells, expressions, or executed paths. | Command injection, running unexpected code inside the runner. | Avoid interpolating untrusted data into commands; pass via safe inputs; validate and encode data; run in sandbox. |
| Substituting pipeline components | Changing actions/plugins/images or reusable workflows to unverified versions. | External malicious code runs with job permissions. | Pin immutable versions or digests; verify sources; review updates; allowlist approved components. |
| Tampering with artifacts | Modifying build commands, download sources, packaging steps, or artifact paths. | Artifacts do not match reviewed commits or contain injected content. | Reproducible builds where appropriate; digests; provenance; checking artifacts on the publish/deploy side. |
| Concealing evidence | Altering log, report, or attestation upload steps; deleting traces in the workspace. | Unable to prove what ran or who released. | Centralized logs; append-only write rights; configuration audits; reconciling logs across repository, orchestrator, and target. |

### Scenario A: pull request modifies a workflow

A pull request adds a new step to a validation workflow and alters token permissions. If reviewers only inspect application code, the workflow change may be merged unnoticed. When the workflow runs, the new step inherits the job's permissions and can access resources meant only for trusted pipelines.

Analysis must determine: who can edit workflows; who reviews changes; whether changes trigger on forks; which tokens and secrets appear in the job; what network permissions the runner has; and what actions can be performed with those credentials. Appropriate controls include protecting workflow paths with CODEOWNERS or equivalent mechanisms, independent review, read-only default permissions, withholding secrets from untrusted pull requests, and isolated runners.

### Scenario B: modifying a script called by a workflow

A workflow might only invoke `./ci/build.sh`, while the script resides in another directory. A pull request modifies the script to download additional tools, alter outputs, or execute unexpected commands. Reviewers looking only at the workflow will miss this change in execution behavior.

Trace the full dependency chain from the workflow to scripts, configuration files, container images, and invoked tools. Reviews must cover files affecting build/deploy; runners must restrict network and permissions; output artifacts must be identified by digest and tied to the inspected commit.

### Scenario C: release conditions are weakened

A configuration change causes a publish job to run on all branches or ignores scan results when the scanner is unresponsive. The pipeline may still complete and give the impression of a successful process, yet release conditions have been undermined.

Critical conditions should be verified at the boundary holding release privileges, using independently managed policies where platform support exists. Missing or errored results must fail closed for privileged actions, unless an approved, time-bound, and fully logged exception exists.

### Scenario D: external action or workflow reference is altered

A pipeline file can keep the same tag-based reference line while the content at that tag changes. When the workflow calls the external component, new code can execute with the job's tokens and secrets. This is a supply-chain risk originating from pipeline configuration.

Pin actions, reusable workflows, and images to immutable versions or verified digests; inspect release sources and component permissions; update through a controlled review process. Use only necessary components and restrict permissions granted to them by the job.

## 5. Analysis using STRIDE

STRIDE is a threat classification approach to avoid missing risk categories. When applying it to pipeline files, link each category to specific assets, entry points, and controls.

| Category | Pipeline example | Assessment questions |
|---|---|---|
| Spoofing | Commits, tags, webhooks, or workflow identities forged; job impersonating a trusted source. | By what mechanism does the system verify identity and event origin? |
| Tampering | Workflows, scripts, gates, artifacts, or deploy configurations altered. | How are changes reviewed, detected, and integrity-verified? |
| Repudiation | Modifier denies commit or release action; logs lack correlation. | Can requester, approver, commit, run, and digest be traced? |
| Information disclosure | Secrets read from jobs or written into logs/artifacts. | Which jobs see secrets? How are log data masked and access-controlled? |
| Denial of service | Workflows modified to create loops, consume runners, or block releases. | Are concurrency, timeout, quota, and safe termination mechanisms in place? |
| Elevation of privilege | Validation job receives publish/deploy permissions or broad write tokens. | Which permissions are granted per job, environment, and identity? Who can change permission grant policies? |

STRIDE helps categorize threats, but does not replace attack-path analysis. A single workflow change can simultaneously represent Tampering, leading to Information disclosure and Elevation of privilege. Record the event chain and ultimate impact rather than forcing each scenario into a single label.

## 6. Threat modeling process for pipeline files

Follow these steps when assessing a repository or a CI/CD system:

1. **Define scope.** List workflows, invoked scripts, build/deploy configs, actions/plugins, runners, secrets, artifact stores, and target environments. Distinguish components inside the repository from those managed externally.
2. **Identify assets and owners.** For each critical file, identify who can edit, who reviews, who approves, and which system executes its content. Mark assets capable of releasing or granting permissions.
3. **Map data and identity flows.** Trace pull requests, commits, webhooks, parameters, tokens, secrets, caches, artifacts, provenance, and deployment decisions. Mark every point where untrusted data enters a privileged job.
4. **Identify actors and trust assumptions.** Consider external users, compromised accounts, bots, third-party maintainers, and misconfigurations. Document assumptions such as "only protected branches can publish" and verify that assumption at the enforcement point.
5. **Develop attack scenarios.** For each entry point, describe prerequisites, attacker actions, achievable permissions, affected assets, and observable evidence. Include both direct edits and changes via scripts or dependencies.
6. **Assess risks.** Estimate exploitability, achievable privilege levels, blast radius, and detectability. Prioritize scenarios that can steal secrets, bypass gates, swap artifacts, or deploy to production.
7. **Select controls and owners.** Pair each risk with preventive, detective, and response controls; assign owners along with verification evidence. Avoid generic controls like "code review" without specifying paths and change types requiring review.
8. **Verify and update.** Test safe scenarios in a test environment, confirm gates reject properly, inspect logs, and update the model when workflows, runners, permissions, or external components change.

A minimal risk register can use the following structure:

| Field | Content to record |
|---|---|
| ID / scenario | Identifier and brief description of abused pipeline change. |
| Asset / entry point | Related files, secrets, runners, artifacts, or environments; source introducing the change. |
| Actor / conditions | Who can perform it, what permissions or conditions are required. |
| Attack path | Steps from change to affected action or asset. |
| Impact | Secret exposure, artifact substitution, gate bypass, unauthorized publish, deploy, or service disruption. |
| Controls | Prevention, detection, response, and accountable owner. |
| Evidence | Review records, policy results, audit events, run IDs, commits, digests, and test results. |
| Residual risk | Unaddressed conditions, priority level, and remediation deadline. |

## 7. Preventive, detective, and response controls

### Preventing unauthorized changes

- Protect release branches, require independent review, and prohibit force pushes or direct merges by policy.
- Use CODEOWNERS or equivalent mechanisms for workflows, build scripts, deploy configurations, policies, and pipeline dependency files.
- Require re-review when changes touch sensitive paths; disallow self-approval by the change author when policy requires independence.
- Restrict repository write permissions, branch protection administration rights, and secret/environment edit permissions.
- Pin external actions, reusable workflows, images, and tools to immutable versions or verified digests.
- Separate validation permissions from publish/deploy permissions; do not issue privileged secrets to workflows processing untrusted code.

### Detecting changes and anomalous behavior

- Monitor changes in workflow directories, build scripts, scanner configurations, job permissions, and deployment manifests.
- Alert when permissions, runner groups, environments, triggers, or external component references change.
- Reconcile repository history with actual orchestrator configurations and external policies.
- Centrally store logs of modifiers, reviewers, commits, workflow runs, runner identities, secret access events where supported, and artifact digests.
- Periodically audit unused workflows, unapproved actions, excessive permissions, and runners accessible to untrusted jobs.

### Responding when unauthorized pipeline file edits are detected

1. Halt or disable workflows/jobs at risk of releasing; lock associated publish/deploy permissions per incident response procedures.
2. Preserve commits, pull requests, workflow runs, runner logs, audit events, artifacts, and provenance for investigation.
3. Determine which secrets, tokens, and identities may have been accessed; revoke or rotate affected credentials.
4. Verify artifacts created or deployed during the suspected window; isolate or roll back per operational procedures.
5. Restore files from a verified version, re-review the entire script and dependency chain, then run security gates.
6. Re-enable release permissions only when owners confirm the root cause is resolved with verification evidence.

Rolling back a workflow file does not automatically revoke exposed tokens, nor does it make already published artifacts trustworthy. Response must cover configurations, credentials, artifacts, and target system state.

## 8. Example of workflow change controls

Suppose a repository contains `ci/`, `scripts/build/`, and `deploy/` directories. The team can establish dedicated review policies for these paths, requiring at least one reviewer responsible for the pipeline, while applying automated checks to detect permission changes or unpinned action references.

The configuration example below illustrates file ownership control concepts only; syntax must be adapted to the source code management platform:

```text
# Illustrative ownership rules
/.github/workflows/       @platform-security
/ci/                      @build-platform
/scripts/build/           @build-platform
/deploy/                  @release-engineering
/security/pipeline-policy/ @security-engineering
```

Ownership rules are only effective when the platform enforces corresponding review requirements and administrators cannot arbitrarily bypass them. Inspect changes to the ownership rules file itself, branch protection, and reviewer groups. If the same person can edit policy, disable review requirements, and merge changes, the control boundary can still be bypassed.

An automated check can detect indicators such as new write permissions, new triggers, added deploy jobs, actions using floating tags, or removed security scans. Check results should be enforced as required status checks with an owner; generating alerts alone is insufficient if the pipeline still permits publishing.

## 9. Threat model validation criteria

The model is considered actionable when the team can answer the following questions with corresponding evidence:

- [ ] Listed all workflows, scripts, configurations, and external components capable of altering pipeline behavior.
- [ ] Identified who can modify, review, approve, and alter protection policies for those files.
- [ ] Described the path from pull request/commit to runners, secrets, artifacts, and target systems.
- [ ] Analyzed risks of bypassing gates, stealing secrets, escalating privileges, swapping artifacts, and concealing evidence.
- [ ] Jobs processing untrusted inputs receive no release permissions or production credentials.
- [ ] Changes to sensitive workflows and scripts have mandatory review and independent checks.
- [ ] Release conditions are verified on the privileged job side, bound to source and artifact digests.
- [ ] External pipeline components are pinned and verified for provenance.
- [ ] Logs can link modifier, approver, commit, run, execution identity, and artifact.
- [ ] Procedures exist to halt the pipeline, revoke credentials, verify artifacts, and recover after an incident.

The threat model must be updated when adding workflows, runners, permissions, triggers, external components, or deployment environments. Modifying pipeline files is a change to the execution mechanism and privilege boundaries; therefore, every sensitive change must be reviewed, verified, and backed by evidence commensurate with its impact.
