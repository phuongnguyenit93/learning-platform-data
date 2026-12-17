# Treat Pipeline Files as Code Capable of Altering Permissions and Execution Flow

In `DEVSECOPS_PIPELINE_SECURITY`, pipeline files are code that controls the software build and release process. Workflow YAML, pipeline definitions, invoked scripts, parameters, environment variables, and runner configurations determine which events trigger work, which commands are executed, which data is passed between steps, and which identities receive access permissions. Therefore, changing a single configuration file can alter the trust boundaries and permissions of the entire pipeline.

Pipeline files must not be treated as purely descriptive documentation. The orchestrator interprets configuration into actual actions: creating jobs, selecting runners, issuing tokens, downloading actions, running scripts, processing artifacts, and deploying. Misconfiguration or unauthorized modification can introduce dangerous behavior even when application code does not change. Protecting pipelines must therefore apply source code management, review, testing, access control, and auditing principles similar to those used for application code.

## 1. What is pipeline-as-code?

Pipeline-as-code is the practice of defining CI/CD workflows using files that can be version-controlled, reviewed, and executed automatically. Files may use YAML, JSON, a DSL, or scripts depending on the platform. The orchestrator reads that definition and turns it into a work graph consisting of triggers, jobs, steps, conditions, dependencies, permissions, and outputs.

A pipeline file typically controls multiple aspects:

| Configuration component | Behavior determined | Security impact |
|---|---|---|
| Triggers and event filters | Which events, branches, tags, or actions start the workflow | May allow untrusted sources to trigger high-privilege jobs. |
| Jobs and steps | Commands, actions, containers, or scripts executed | May introduce new code onto the runner and access data visible to the job. |
| Dependencies and conditions | Execution order, conditional branches, required outcomes | May bypass checks or allow privileged jobs to run when conditions are not met. |
| Runner selection | Machine or machine group receiving the job | May place untrusted code onto runners with sensitive network or host access. |
| Permissions and identity | Tokens, service accounts, roles, or API permissions granted | May expand read/write access, registry, cloud, or target environment access. |
| Environments and secrets | Which secrets are provided, when, and to which jobs | May expose credentials or allow misuse. |
| Inputs, outputs, and artifacts | Data passed between steps/jobs, caches, and release files | May create a path to inject manipulated data into privileged jobs. |
| Reusable components | External actions, plugins, templates, images, or workflows | May bring third-party code into the pipeline with the caller job's permissions. |

Indirectly invoked files also fall within the scope of pipeline-as-code. For example, a workflow calls `./ci/build.sh`; that script calls `./tools/package.sh` and reads `build.env`. All three files can alter build results and must be managed as executable code. Similarly, referencing an external action, image, or reusable workflow is an execution dependency, even if its contents do not reside in the current repository.

## 2. Why configuration can alter permissions

Permissions in a pipeline often come from multiple sources: tokens issued by the CI platform, repository or environment secrets, identities federated via OIDC, service accounts on runners, container registry credentials, and host network permissions. The pipeline file can decide which job receives those permissions or invoke steps that use them.

A seemingly minor change can escalate privileges:

- Adding repository or package write permissions to a job that only needs to read code.
- Changing a runner label so a job runs on a machine with internal network or production access.
- Moving a secret from a protected environment into a workflow-level environment variable.
- Changing conditions so a deploy job runs on any branch instead of only on release branches/tags.
- Calling a reusable workflow or external action that can receive the caller's tokens and secrets.
- Adding a step that uses runner credentials to access cloud or registry resources.
- Changing inherited permissions at the workflow level, causing multiple jobs to receive broader permissions than intended.

Therefore, when reviewing pipeline files, it is necessary to trace the effective permissions of a job after applying all defaults, inheritance, organization policies, and runner-provided permissions. Do not just read newly added permission lines; determine the actual identity under which the process runs and the resources that identity can access.

## 3. Configuration also alters execution flow

Pipeline files determine which steps run and under what conditions. Common mistakes are not only dangerous commands but also lax control logic.

### Triggers and conditions

Triggers specify which event sources can start a workflow. Events such as pull requests from forks, pushes to experimental branches, release tags, webhooks, or manual dispatches carry different trust levels. Branch or tag conditions must be evaluated together with the event source and requester identity; checking only the branch name is insufficient to prove the change source is trustworthy.

Job conditions must also be treated as security controls. For example, an expression might allow deployment when a scan job is skipped or returns an indeterminate status. Success, failure, error, cancellation, and not-run states must be clearly distinguished. For privileged actions, missing required check results must be handled according to a blocking policy or an approved exception.

### Dependencies between jobs and steps

Dependency relationships usually express execution order and conditions, but do not automatically guarantee the integrity of output data. A publish job depending on a build job does not mean the artifact produced by the build has been verified. Downstream jobs must verify source, digest, metadata, and provenance evidence before use.

In particular, continue-on-error mechanisms, always-run conditions, or custom error handling can alter the meaning of a gate. Reviewers must determine what happens when a scan step times out, fails to produce a report, is canceled, or is not scheduled.

### Inputs and expressions

Data from pull requests, issues, webhooks, tags, branch names, dispatch inputs, or external APIs may be user-controlled. If data is interpolated directly into shell commands, PowerShell, expressions, or execution paths, it can alter the command executed. Data must be passed via safe inputs/arguments, format-validated, value-bounded, and never concatenated directly into command strings.

### Reusable workflows and external components

Reusable workflows, actions, plugins, and container images standardize processes but also create additional trust boundaries. A called component may receive inputs, tokens, secrets, or permissions provided by the caller job. Pin immutable versions or digests, verify sources and permissions, review update changes, and pass only necessary permissions.

## 4. Control flow and permission model

The following diagram illustrates how a pipeline file turns an event into jobs and privileged actions. Each decision point must have appropriate policies and evidence.

```mermaid
flowchart TD
    Event[Event: push / PR / tag / webhook] --> Trigger[Trigger and source filter]
    Trigger --> Workflow[Pipeline definition]
    Workflow --> Policy[Policy: jobs, conditions, permissions]
    Policy --> Runner[Selected runner]
    Runner --> Steps[Steps / actions / scripts]
    Steps --> Results[Test, scan, and artifact results]
    Results --> Gate[Security gate and provenance verification]
    Gate -->|Pass| Privileged[Publish / deploy job]
    Gate -->|Fail or missing| Block[Block / approved exception]
    Privileged --> Target[Registry / target system]
    Workflow -.-> Audit[Audit log and policy evidence]
    Runner -.-> Audit
    Gate -.-> Audit
    Privileged -.-> Audit
```

A secure configuration must ensure that:

1. Event sources are classified before jobs are granted permissions.
2. Permissions are granted at the narrowest scope, typically per job and environment.
3. Runners are selected according to the trust level of inputs and the task to be performed.
4. Untrusted code and input data are processed in isolated environments.
5. Privileged jobs re-verify conditions, artifacts, and provenance before acting.
6. Critical decisions can be traced from configuration, commit, and run ID to the artifact or target system.

## 5. Risk categories when managing pipeline files

| Risk category | Example configuration change | Consequence | Primary control |
|---|---|---|---|
| Unsafe triggers | Allowing sensitive workflows to run from forks or any branch | Unreviewed code executes in a privileged context | Classify event sources; restrict triggers and permissions; use isolated runners. |
| Overly broad permissions | Granting write tokens or cloud roles at the workflow level | Jobs that do not need permissions can still use them | Least privilege per job; separate identities for build, publish, and deploy. |
| Bypassing security gates | Modifying conditions or turning scanner errors into success | Non-compliant artifacts get released | Required checks; policy-as-code; fail closed on missing or error states. |
| Command injection | Concatenating PR/webhook inputs into shell commands | Unintended command execution on the runner | Safe inputs, format validation, separating data from commands. |
| Unpinned external components | Using mutable tags for actions or images | External code changes behavior without a corresponding diff | Pin versions/digests; verify sources; review updates. |
| Secret leakage | Passing secrets into unnecessary jobs or logs | Loss of repository, registry, or cloud credentials | Narrow secret scope; short-lived tokens; masking and preventing sensitive logging. |
| Untrusted artifacts | Using mutable tags or artifacts from unverified jobs | Releasing wrong content or losing provenance traceability | Immutable digests; provenance; signing and pre-deploy verification. |
| Runner persistence | Reusing workspace/cache/host across jobs of different trust levels | Downstream jobs are affected by prior job state | Ephemeral runners; partitioned caches; host cleanup and recreation. |
| Loss of auditability | Failing to record policy versions, run IDs, or gate decisions | Unable to investigate who changed what and what was released | Centralized logging, audit trails, and source–build–artifact–deploy linkage. |

## 6. Managing pipeline files as source code

Pipeline files should reside in version control alongside the application or in a controlled configuration repository. Every change should have a clear diff, author, commit, reviewer, and merge history. Avoid editing live configurations directly via an administration UI unless those changes are exported back to the authoritative source and audited.

Foundational controls include:

- Protecting release branches and directories containing workflows, scripts, policies, and deployment manifests.
- Using CODEOWNERS or an equivalent mechanism to require review from pipeline/security owners.
- Mandating independent approvals for sensitive changes; approvals must bind to the current commit/candidate.
- Requiring linting, schema validation, policy checks, and secret scanning as required checks.
- Invalidating approvals and content-dependent check results when commits or merge candidates change.
- Limiting bypass permissions; every exception must have an approver, justification, scope, expiration, and evidence.
- Managing out-of-repo changes such as runner pools, secret mappings, branch protections, and OIDC trust policies through an audited process.

Reviews must cover indirect changes as well. When a workflow invokes a script, reviewers must inspect that script and the configurations it reads. When an action version is upgraded, reviewers need to understand what changed, what permissions are granted, and the release source. A small diff does not necessarily mean a small impact.

## 7. Validating configuration before execution

Pipeline files must be checked before merge and continue to be evaluated at runtime. These two stages serve different purposes: pre-merge checks catch configuration errors in changes; runtime checks verify actual conditions such as event source, identity, ref, permissions, environment, and artifacts.

| Check layer | Scope | Required recorded output |
|---|---|---|
| Syntax/schema validation | YAML/JSON/DSL structure, required fields, references, and data types | Parse/validation result bound to the commit. |
| Workflow lint | Problematic triggers, job graphs, conditions, variables, and parameters | Specific error locations and warnings. |
| Policy-as-code | Whether permissions, runners, triggers, secrets, actions, and deploy conditions violate policy | Pass/fail decision and policy version. |
| Secret scanning | Credentials accidentally appearing in files or scripts | Findings, locations, remediation, and credential revocation confirmation if needed. |
| Dependency/action verification | Versions, digests, sources, and signatures of external components | List of accepted components and verification evidence. |
| Runtime authorization | Event source, ref, identity, approval, and environment at runtime | Authorization decision and identity used. |
| Artifact verification | Digest, provenance, signature, and gate status | Pre-publish/deploy verification result. |

Syntactically valid configuration must not be assumed secure. A YAML file can parse cleanly while still granting broad write permissions, running from untrusted sources, or bypassing security gates. Policy checks must understand configuration semantics and apply rules in context.

## 8. Conceptual configuration example

The following example illustrates separating permissions per job. Field names are conceptual; actual syntax depends on the CI/CD platform.

```yaml
workflow:
  triggers:
    pull_request:
      trust_tier: untrusted
    protected_release_tag:
      trust_tier: release

jobs:
  verify:
    runs_on: isolated_untrusted_runner
    permissions:
      source_repository: read
      release_package: none
      production: none
    steps:
      - checkout_source
      - build_test_and_scan
      - upload_candidate_artifact

  authorize_release:
    needs: [verify]
    runs_on: controlled_verification_runner
    permissions:
      source_repository: read
      release_evidence: read
    checks:
      - protected_source_ref
      - required_security_gates_passed
      - artifact_digest_and_provenance_valid

  publish:
    needs: [authorize_release]
    environment: release
    runs_on: isolated_publisher
    permissions:
      release_package: write
    credential: short_lived_publish_identity
    input: verified_artifact_digest

  deploy_production:
    needs: [publish]
    environment: production
    requires: independent_environment_approval
    runs_on: isolated_deployer
    permissions:
      production_target: deploy_only
    credential: short_lived_production_identity
    input: published_artifact_digest
```

The example demonstrates several principles: pull requests run in an untrusted domain; publish and deploy permissions are granted separately; artifacts are handed off by digest; a verification job checks gates and provenance; production requires environment approval. In actual implementations, verify that the platform enforces these boundaries properly. Do not assume custom fields like `trust_tier` or `requires` provide security unless the orchestrator actually enforces them.

## 9. Questions to answer when changing a pipeline

Before merging a change, the author and reviewer should be able to answer the following questions:

**Regarding source and triggers:** Which events trigger the workflow? Who can control the source? Are there pull requests from forks or webhook payloads? Are branch/tag conditions verified on the orchestrator side?

**Regarding execution:** Which commands does the job run, which scripts/actions does it call, and on which runner does it run? Is untrusted data interpolated into commands? Which host or network resources can the runner access?

**Regarding permissions:** Which identity executes the job? What permissions does the token have? Which secrets are provided? Are any permissions inherited or expanded due to configuration changes? Are credentials short-lived and scoped by environment?

**Regarding controls:** Which security gates are mandatory? How are error states or missing reports handled? Do exceptions have an approver and an expiration? Can it be proven that publish/deploy jobs re-verify conditions?

**Regarding outputs:** Which artifacts are produced, identified by which digest, and bound to which commit/run ID? How are provenance or signatures verified? Under what policy does the target system accept artifacts?

**Regarding auditing:** Can it be traced who modified the configuration, who reviewed it, which policy version was applied, which runner executed it, and which artifact was deployed?

If any question lacks an answer, the change does not yet have sufficient basis to grant permissions or open the corresponding execution path.

## 10. Handling out-of-band configuration changes

Some platforms allow administrators to modify workflow settings, runner groups, secrets, environments, or branch protections directly through the UI. These changes can make the pipeline behave differently from what is defined in the repository. They must be managed like configuration code changes:

1. Identify the systems and identities permitted to modify configurations.
2. Store authoritative configurations or version-controlled representations where supported by the platform.
3. Require review/approval for changes to permissions, secret mappings, runner pools, environments, and bypasses.
4. Record audit events with actor, timestamp, before/after values, and justification.
5. Periodically reconcile actual configuration against the authoritative baseline; alert on drift.
6. Revert configuration to an approved state if unauthorized changes are detected, and assess impacted jobs/artifacts.

In particular, CI platform administrator privileges may allow modifying both repository protection policies and runners. Separate administrative privileges, restrict break-glass accounts, and monitor administrative actions independently of pipeline-generated logs.

## 11. Checklist for protecting pipeline-as-code

- [ ] All workflows, indirectly invoked scripts, and related configurations are version-controlled.
- [ ] Pipeline changes are reviewed by appropriate owners with approvals bound to the current commit.
- [ ] Triggers and event sources are classified by trust level.
- [ ] Token permissions, secrets, identities, and runners are granted at least privilege per job.
- [ ] Dependency conditions do not allow bypassing gates when results are missing, errored, or canceled.
- [ ] Untrusted inputs are passed safely and never concatenated directly into execution commands.
- [ ] Actions, plugins, reusable workflows, images, and tools are pinned to verified versions/digests.
- [ ] Untrusted jobs are isolated from runners, caches, and credentials with release privileges.
- [ ] Artifacts are identified by digest and linked to commit, workflow, run ID, and provenance.
- [ ] Publish/deploy jobs re-verify gates, provenance, approvals, and environment before acting.
- [ ] Out-of-repo configurations such as runner groups, secret mappings, and branch protections have auditing and change control.
- [ ] Sufficient logs exist to trace from configuration changes to jobs, identities, artifacts, and deployments.

Treating pipeline files as executable code helps teams recognize that every configuration change can alter permissions and workflows. When these files are reviewed, checked against policy, executed in appropriate privilege domains, and linked to build/release evidence, the pipeline can maintain trust boundaries from source code to target systems.
