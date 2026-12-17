# Validate Configuration, Permission Changes, and Execution Condition Changes

In the `DEVSECOPS_PIPELINE_SECURITY` module, pipeline configurations determine what code runs, in what context, which jobs receive credentials, and which artifacts can advance to release. A minor YAML edit can cause a workflow to run on a new event type, grant extra write permissions to a token, bypass a security gate, or allow an unprotected branch to deploy to production. Therefore, CI/CD configurations must be treated as security-impacting code and checked just like source code.

This lesson focuses on three common change categories:

- **Configuration validation:** verifying syntax, schema, structure, references, defaults, and compliance with security policies.
- **Permission changes:** evaluating identities, tokens, secrets, resource access permissions, and scopes of each job before and after changes.
- **Execution condition changes:** evaluating events, branches/tags, path filters, `if` expressions, inter-job dependencies, approvals, and deployment conditions.

The goal is not merely for workflows to succeed. It must be proven that workflows run only under permitted circumstances, receive only necessary permissions, and cannot bypass control steps when configuration changes.

## 1. Pipeline configuration is part of the control plane

Workflows typically contain or reference triggers, jobs, runners, actions, scripts, secrets, environments, token permissions, and deployment steps. Anyone permitted to edit configurations can alter data paths and execution privileges. For example, adding an event trigger can cause a workflow to run from external pull requests; adding `id-token: write` can allow a job to request cloud-federated identities; modifying an `if` expression can skip an artifact verification step.

Accordingly, configurations must be governed by these principles:

1. Configurations are stored in version control with change history and independent review.
2. Workflow files, build/deploy scripts, policies, and runner definitions have clear owners.
3. Default permissions are low; additional permissions are declared on the exact jobs requiring them.
4. Execution conditions are written clearly, easily verifiable, and tested for both allowed and denied cases.
5. Security gates are enforced by verifiable mechanisms rather than relying on job names or documentation promises.
6. Configurations are checked in pull requests and re-verified before reaching sensitive environments.

```mermaid
flowchart TD
    A[Workflow / policy change] --> B[Owner review]
    B --> C[Syntax and schema validation]
    C --> D[Security policy check]
    D --> E[Trigger and permission testing]
    E --> F{All checks pass?}
    F -->|No| G[Block merge and remediate]
    F -->|Yes| H[Merge into protected branch]
    H --> I[Run pipeline under approved conditions]
    I --> J[Security gates and artifact verification]
    J --> K[Controlled approval / deploy]
```

The diagram depicts the configuration change lifecycle. Each gate must generate evidence such as lint output, policy reports, test cases, review approvals, or run logs. A "green workflow" status alone does not prove permissions and execution conditions are safe.

## 2. Inventory components requiring validation

Before writing policies, identify which files and parameters can alter security behavior. The list depends on the platform, but typically includes:

| Component | Impact of changes | Questions to check |
|---|---|---|
| Trigger / event | When and from what source the workflow runs | Who can generate this event? Does it include forks or untrusted tags? |
| Branch, tag, and path filters | Scope of source entering the pipeline | Can it run on unprotected refs? Could it inadvertently skip security checks? |
| Job condition (`if`) | Which jobs execute or get skipped | Can the condition be controlled by input data? Are there alternate execution paths? |
| Job dependency (`needs`) | Execution order and dependency conditions | Does deployment truly depend on tests, scans, and provenance? |
| `permissions` | Workflow and job token/API permissions | Do new permissions exceed need? Granted at workflow or job level? |
| Secrets and environments | Which credentials enter the job | Which jobs/events/refs can access them? Are secrets inherited? |
| Runners and containers | Isolation level and execution host resources | Does the runner have elevated privileges, internal network, or shared caches/workspaces? |
| Actions and reusable workflows | External code executed | Are references immutable? Are action sources and permissions trustworthy? |
| Artifacts and caches | Data flowing between jobs | Can they be swapped, poisoned, or misused across trust levels? |
| Environments and deploy | Permissions to modify target systems | Are approvals, separate identities, and artifact verification enforced? |

Maintain a workflow inventory with owner, repository, triggers, runner pools, permissions, secrets/environments, output artifacts, and criticality. This inventory helps reviewers understand change impact without guessing from an isolated YAML snippet.

## 3. Multi-layered configuration validation

No single tool can verify the complete safety of a workflow. Combine the following validation layers to catch flaws from syntax up to behavior.

### 3.1. Syntax and schema

Verify that YAML parses cleanly, keys are named accurately, and values match platform schema types. Mistakes such as bad indentation, placing `permissions` at the wrong level, misspelling event names, or using invalid values can cause workflows to fail to run or behave unexpectedly.

Basic steps:

- Use an appropriate YAML parser or linter to detect syntax and structural errors.
- Use a validator that understands the CI platform's schema to check events, jobs, steps, permissions, expressions, and reusable workflows.
- Check for duplicate keys, unsupported fields, and misleading defaults.
- Confirm files reside in the exact workflow directory or configuration path recognized by the platform.
- Verify references to scripts, actions, container images, reusable workflows, and policy files exist at the exact paths and versions.

For GitHub Actions, `actionlint` checks workflow structure, expressions, and common mistakes. `yamllint` can be paired for YAML conventions; however, YAML linting does not replace a validator that understands GitHub Actions semantics. For other platforms, use the official validator and schema for that platform.

### 3.2. Semantics and defaults

A syntactically valid file can still grant overly broad permissions. Reviews must inspect the configuration after applying defaults, inheritance, and overrides:

- Workflow-level token permissions may be inherited by jobs or overridden per job.
- Secrets may be passed explicitly, inherited from callers, or drawn from environments.
- Job conditions may depend on events, refs, prior job results, or approval states.
- `continue-on-error`, `always()`, `failure()`, `cancelled()`, and flow-control expressions can alter how security gates affect the final outcome.
- A reusable workflow or action may perform extra actions not directly visible in the caller file.

Read platform documentation and inspect effective permissions during test runs. Never infer behavior solely from job names, comments, or author intent.

### 3.3. Security checks and policy-as-code

Policy-as-code turns security requirements into automated rules. For example, policies can reject a workflow if:

- Minimal default permissions are not declared.
- A job triggered from an untrusted pull request receives secrets or write permissions.
- Critical actions or container images use mutable tags instead of immutable references.
- A deploy job lacks a protected environment or does not depend on mandatory security gates.
- A job holds `id-token: write` while trust policies fail to bind repository, ref, workflow, or audience properly.
- An untrusted job runs on a runner with internal network access or sensitive credentials.
- Artifacts are deployed without verifying digests and provenance.

Policies must have owners, versions, justifications, and exception procedures. Avoid writing rules based solely on job names like `security-scan` or `deploy-prod`; names can change without making actual behavior safer. Inspect structure, permissions, dependencies, and execution conditions.

## 4. Validating permission changes

Permissions are among the most sensitive parts of a pipeline configuration. Every pull request altering `permissions`, secrets, environments, OIDC, service accounts, or runners requires dedicated evaluation. Reviews should compare permissions before and after the change and identify which jobs, events, and resources gain the new permissions.

### 4.1. Understanding permission scope

In GitHub Actions, permissions can be set at the workflow level and overridden per job. When `permissions` is declared, unlisted permissions default to `none` per platform rules. This provides a solid basis for an explicit permission allowlist.

Permissions warranting particular scrutiny:

| Permission | Notable capability | Review question |
|---|---|---|
| `contents: write` | Write source, branches, or repo contents depending on API | Does the job genuinely need to commit, tag, or modify the repository? |
| `pull-requests: write` | Create/edit comments, labels, or PR operations | Could the job post content generated by untrusted code? |
| `packages: write` | Publish or update packages | Are package/namespace and release branches restricted? |
| `actions: write` | Manage certain Actions resources or runs | Why does the job need permission to manage workflows/runs? |
| `id-token: write` | Request OIDC tokens | Does the cloud trust policy bind the exact identity and audience? |
| `attestations: write` | Create attestations/provenance | Does the job attest only artifacts produced by trusted builds? |
| `deployments: write` | Create/update deployment records | Is this permission masking overly broad real deployment access? |
| `security-events: write` | Upload security analysis results | Which trusted scan jobs strictly need to submit results? |

Permission lists and meanings depend on platform, version, and API. Verify against your system's documentation; the table above provides review guidance for GitHub Actions, not a universal permission matrix for all CI platforms.

### 4.2. Permission diff review process

When a change adds or expands permissions, reviewers must determine:

1. Which permissions are added, elevated from `read` to `write`, or promoted from job-level to workflow-wide?
2. Which events can trigger that job: `pull_request`, `push`, tags, schedules, manual dispatch, or cross-repository events?
3. What code runs while permissions are active: pull request source, scripts on trusted branches, third-party actions, or reusable workflows?
4. Which resources are accessible, and are permissions scoped to specific repositories, packages, cloud projects, namespaces, or environments?
5. Can long-lived permissions be replaced with OIDC/workload identity or short-lived tokens?
6. What evidence proves the job strictly needs those permissions and no narrower alternative exists?
7. Are permissions revoked when the job finishes, when the workflow fails, or when ownership changes?

Do not approve permissions merely because a build step is currently failing. First identify the exact API or resource operation needed, then grant minimal permission only to the job performing it. If temporary expansion is needed for investigation, time-box it, assign an owner, and schedule revocation.

### 4.3. Example of minimal permission declarations

```yaml
name: verify-and-release

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

# Workflow defaults to read-only repository contents.
permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/test-and-scan.sh

  attest:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/build.sh
      - uses: actions/attest-build-provenance@<FULL_COMMIT_SHA>
        with:
          subject-path: dist/**

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: attest
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/verify-provenance.sh dist/
      - run: ./ci/deploy.sh dist/
```

This is an illustrative skeleton, not a complete production-ready workflow. Actions must be pinned by verified full commit SHAs; artifact handoff between jobs must be configured explicitly; `verify-provenance.sh` must enforce real policy checks; the `production` environment must have protection rules and corresponding OIDC trust policies. The example demonstrates that `id-token` and `attestations` permissions are granted strictly to the relevant jobs.

### 4.4. Controlling secrets and identities alongside permissions

Token permissions and secrets are two sides of the same boundary. When reviewing permission diffs, also inspect:

- Changes to `secrets: inherit`, secret-passing parameters, or environment variables.
- Changes to the environment referenced by a job, as environments can supply secrets and protection rules.
- Changes to OIDC trust policies, audiences, or subject claims on cloud providers.
- Changes to service accounts, roles, IAM bindings, registry credentials, or deploy keys.
- Changes to runner pools that could expose jobs to credentials or internal networks.

Log masking does not substitute for secret scoping. Code running inside a job can exfiltrate secrets over the network or write them into artifacts. The primary defense is keeping secrets out of jobs that do not need them, scoping secrets narrowly, and controlling what code runs when secrets are present.

## 5. Validating execution condition changes

Execution conditions decide what code reaches a pipeline step and in what context. A flawed condition can cause release jobs to run on pull requests, skip scans, or allow deployment when verification jobs did not succeed.

### 5.1. Checking events and trigger sources

For every event, identify the actor, source ref, checked-out commit, token permissions, and secrets provided by the platform. Events with similar names can run in different security contexts.

Questions to ask:

- Can pull requests originate from forks or untrusted contributors?
- Does the workflow accept events from other repositories, bots, releases, or deployment events?
- Does `workflow_dispatch` allow users to freely pick refs or inputs affecting deployment?
- With what permissions and source ref do scheduled workflows run if the default branch changes?
- Do tag events check who created the tag, whether it is mutable, and which commit it points to?
- Can any event trigger a privileged workflow and then execute content from an untrusted pull request or branch?

In GitHub Actions, exercise extreme caution with `pull_request_target`. This event runs in the target repository's context and may carry higher permissions or secrets than `pull_request`. Never check out and run code supplied by a pull request inside a privileged job. To inspect pull requests, use read-only workflows, appropriate runners, and keep secrets out of the job.

### 5.2. Checking branch, tag, and path filters

Branch and tag filters must align with actual protection rules. Checking only branch name strings is insufficient if users can create identically named refs in other repositories or contexts. For release jobs, verify event, repository, and specific ref, while protecting branches/tags in the source control platform.

Path filters reduce run frequency but can create operational gaps if critical files are omitted from watched paths. For example, modifying build scripts or policies without triggering a scan workflow because the path filter only watches `src/`.

When using path filters:

- Include workflows, scripts, dependency lockfiles, Dockerfiles, policies, and build configs capable of affecting artifacts.
- Define behavior when multiple paths change or files are renamed.
- Check platform limits and how path filters evaluate, especially for pull requests versus pushes.
- Ensure mandatory security checks still produce explicit status results. A workflow skipped by a filter can leave required checks pending or create a false impression that checks ran.
- Consider separating fast path-filtered workflows from always-running baseline security workflows depending on project needs.

### 5.3. Checking `if` expressions

Conditional expressions should be simple, readable, and tested. Pay attention to:

- Conditions must explicitly specify event and ref when jobs hold release or deploy permissions.
- Never rely on an `if` expression as the sole mechanism protecting secrets or production. Target systems must still reject invalid identities.
- Inspect behavior when upstream jobs are skipped, failed, or canceled. `needs` and status functions affect whether downstream jobs run.
- Use parentheses to make `&&` and `||` precedence explicit; avoid long multi-branch conditions that are hard to review.
- Never splice user-controlled data directly into shell commands. Expression interpolation can cause command injection if data enters scripts unsafely.
- Check negated conditions. A condition like "not pull request" can inadvertently allow all other events, including unexpected ones.

Example of a tighter condition for a job restricted to pushes on `main`:

```yaml
if: github.event_name == 'push' && github.ref == 'refs/heads/main'
```

This condition checks only event and ref. It does not prove the branch is protected, the artifact is trustworthy, or the actor holds approval authority. Those controls must be configured separately and verified at their respective layers.

### 5.4. Checking dependencies and security gate statuses

Deployment jobs must explicitly depend on mandatory checks. Determine:

- Are tests, scans, policy checks, and provenance jobs in the deployment dependency chain?
- Is there any path bypassing mandatory jobs via `if`, `continue-on-error`, `always()`, or another workflow?
- If a scan errors, fails to run, or returns an indeterminate result, does the pipeline fail closed per policy?
- Does the security gate inspect actual results and severity levels, or merely check that the job exited?
- Are approvals bound to the exact commit, artifact digest, environment, and run?

Never use `always()` casually on deploy jobs. This function can allow a job to run after dependencies fail or are canceled unless expressions properly check statuses. If log collection or cleanup must run regardless of outcome, separate it from release jobs and grant zero deployment permissions.

## 6. Testing conditions and permissions with a matrix

Visual review alone cannot validate complex expressions. Build a test matrix representing both allowed and denied scenarios. Each test should define event, ref, actor, permissions, secrets, runner, and expected outcome.

| Scenario | Verification job | Build/attest job | Production deploy job |
|---|---|---|---|
| Pull request from fork | Runs with read-only permissions, no secrets | Does not run | Does not run |
| Internal pull request | Runs with least privilege | Does not release | Does not run |
| Push to feature branch | Runs per policy | Does not produce release artifacts | Does not run |
| Push to protected `main` | Runs tests/scans | Builds and attests per policy | Waits for gates and approval |
| Valid release tag | Verifies commit/tag | Builds or verifies artifact per release policy | Deploys only if tag and provenance are valid |
| Manual dispatch on disallowed ref | Rejected or runs checks only | No release permissions granted | Does not run |
| Event outside allowlist | Does not run sensitive jobs | Does not run | Does not run |
| Artifact with wrong digest or provenance | Check detects error | Blocked | Blocked |
| OIDC token with wrong audience or repository | No impact on read jobs | Cannot obtain sensitive identity | Target system rejects |

Beyond the matrix above, test scenarios where upstream jobs are skipped, failed, or canceled; actors lack approval permissions; path filters omit workflow files; and changes edit only build scripts or policies. Store results as evidence for the pull request.

### Testing permission changes

- Diff token scopes or permission sets before and after edits.
- Run test jobs in a sandbox repository with mock credentials or non-sensitive resources.
- Attempt API calls disallowed for the job and confirm the system returns denial.
- Inspect actual OIDC claims, audience, issuer, subject, and token lifetime; test tokens from unauthorized repositories/refs.
- Confirm jobs receive no secrets when triggered by untrusted events.

### Testing condition changes

- Generate test events/refs for every logical branch of `if`.
- Verify deploy jobs do not run when any mandatory gate fails or is skipped.
- Test spoofed tags, similarly named branches, external repositories, and unexpected events.
- Test path filters using edits to source files, workflows, scripts, dependencies, and policies.
- Confirm conditions cannot be manipulated via titles, bodies, branch names, or arbitrary inputs to execute shell commands.

## 7. Example configuration validation in pull requests

A review workflow can run validations in the following sequence:

```yaml
name: workflow-policy-check

on:
  pull_request:
    paths:
      - '.github/workflows/**'
      - 'ci/**'
      - 'policy/**'
      - 'Dockerfile*'
      - '*lock*'

permissions:
  contents: read

jobs:
  lint:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Validate workflow syntax
        run: actionlint
      - name: Validate YAML style
        run: yamllint .github/workflows
      - name: Check pipeline security policy
        run: ./ci/check-pipeline-policy.sh
      - name: Test workflow conditions
        run: ./ci/test-workflow-conditions.sh
```

This example illustrates structure only. Tools must be installed or supplied in the runner at locked versions. If this workflow runs only when specific paths change, other workflows or required checks must ensure critical policy changes cannot slip through. Pull requests from forks must still run on isolated runners without secrets or write permissions.

The `check-pipeline-policy.sh` script should inspect structure and security-relevant properties such as permission scopes, events, action pinning, runner labels, secret inheritance, job dependencies, and environments. Scripts should not rely on naive keyword grep; parsers understanding YAML and schemas reduce false positives and false negatives.

## 8. Risk-based change reviews

Not all workflow changes carry equal impact. Classify changes to mandate appropriate review rigor.

| Level | Examples | Required review and verification |
|---|---|---|
| Low | Renaming jobs, editing comments, adjusting non-sensitive logs | Standard review and linting |
| Medium | Adding test steps, updating dependencies, changing path filters, changing runner images | Owner review, linting, scanning, and relevant trigger tests |
| High | Adding events, editing `if`, modifying `needs`, adding secrets, changing runner pools, editing reusable workflows | Security/Platform owner review, permission diff, trigger matrix, and sandbox tests |
| Critical | Elevating write permissions, adding `id-token: write`, modifying trust policies, removing security gates, changing production deploy conditions | Independent review, policy approval, denial testing, audit verification, and rollback plan |

Risk levels must reflect actual impact. A path filter change can be critical risk if it prevents mandatory scans from running. A short `if` edit can open a path to production deployment. Conversely, a multi-line edit in a lint job does not necessarily expand permissions.

Sensitive files should use CODEOWNERS or an equivalent mechanism. Example:

```text
.github/workflows/       @platform-security
ci/deploy/               @release-owners
policy/                  @security-engineering
```

This is illustrative CODEOWNERS syntax; groups must exist and hold review privileges. CODEOWNERS assigns reviewers, but branch protection/rulesets must be configured to enforce actual approval requirements. Never assume the mere presence of a CODEOWNERS file enforces reviews.

## 9. Detecting configuration drift and out-of-band changes

Pipelines can be modified via admin UIs, APIs, bot tokens, or automated scripts without going through pull requests. Reconcile live configurations against version-controlled approved configurations.

Measures:

- Enable audit logs for changes to workflows, branch protections, runners, secrets, environments, repository permissions, and integrated apps.
- Restrict who can edit configurations directly via UI or API; prefer reviewed pull requests.
- Periodically export or query live configurations and compare them against repository policies.
- Alert when token permissions, runner labels, event triggers, environment protections, or trust policies change out of band.
- Attach owners and ticket/change records to exceptions; enforce expiration dates and post-expiration checks.
- Retain configuration version history and approval evidence to determine who changed what and which runs were affected.

When drift is detected, first determine whether the change is legitimate or unauthorized out-of-band activity. Do not blindly overwrite live configurations without understanding the impact on running pipelines. For unauthorized changes, revoke associated credentials, restore from approved versions, and audit runs during the impacted window.

## 10. Rollout and rollback of configuration changes

Changes to permissions or execution conditions can block valid releases or expose unintended privileges. Roll out in stages:

1. Open a pull request explaining intent, scope, affected jobs/events, and added or removed permissions.
2. Run linting, schema validation, policy checks, and test matrices in a non-sensitive environment.
3. Require approval from workflow owners and security/platform reviewers commensurate with risk.
4. Merge into the protected branch and observe initial runs; verify effective permissions, triggers, gates, and audit records.
5. Enable production deployment permissions or credentials only after confirming dependency conditions operate as designed.
6. If issues occur, roll back the configuration via reviewed commit or controlled revert. Revoke overly broad tokens and verify no workflow runs still use legacy permissions.

Rolling back a YAML file does not automatically revoke issued tokens, exposed secrets, or published artifacts. When changes involve credentials, perform separate revocation/rotation steps. When execution conditions were broadened, review workflow runs that occurred while that configuration was active.

## 11. Common mistakes when validating configurations

| Mistake | Consequence | Detection or remediation |
|---|---|---|
| Running YAML lint only | Syntactically valid file with dangerous permissions or logic | Add schema validation and security policy checks |
| Overly broad workflow-wide permissions | Every job can inherit unnecessary privileges | Default to read-only and scope per job |
| Adding `id-token: write` without updating trust policies | Multiple workflows may request cloud identities | Bind issuer, audience, repository, ref, workflow, and environment |
| Checking only branch name in conditions | May miss event type or repository context | Check event, repository, ref, and identity together |
| Using `pull_request_target` and checking out PR code | Untrusted code runs in a privileged context | Split workflows; never run PR code in jobs holding secrets/high permissions |
| Using `always()` on deploy jobs | Deployment may run after gate failures or skips | Check dependency status explicitly; reserve `always()` for unprivileged cleanup/logs |
| Path filters omitting policy files | Security changes fail to trigger checks | Include workflows/scripts/policies/dependencies and test file renames/paths |
| `continue-on-error` on security scans | Pipeline still turns green when scan fails | Enforce fail-closed behavior and time-bound approved exceptions |
| Actions using mutable tags | Executed code changes outside review | Pin full SHAs and update via PRs |
| Reviewing without checking reusable workflows | Actual permissions reside in files outside the reviewed diff | Trace workflow sources, versions, and caller/callee permissions |
| Rolling back YAML without revoking tokens | Legacy credentials remain usable | Revoke/rotate credentials and inspect access logs |

## 12. Reviewer checklist

Before approving pipeline changes, use the following checklist. Every "yes" or "no" answer should be backed by evidence commensurate with risk.

- [ ] Do new triggers have clearly defined sources and actors?
- [ ] Are pull requests from forks or untrusted code restricted in permissions and secrets?
- [ ] Are permitted branches/tags protected in the source control platform?
- [ ] Do path filters cover workflows, scripts, policies, and critical dependencies?
- [ ] Do `if` expressions accurately verify event, repository, ref, and dependency statuses?
- [ ] Do deploy jobs depend on all mandatory test, scan, policy, and provenance gates?
- [ ] Is the permission diff itemized, justified, and scoped strictly to required jobs?
- [ ] Are secrets, OIDC, service accounts, and runners controlled alongside token permissions?
- [ ] Do actions, container images, and reusable workflows use immutable references?
- [ ] Are artifact digests and provenance verified prior to deployment?
- [ ] Do tests cover both allowed and denied cases?
- [ ] Does the change have an owner, approvals, audit logs, and a rollback/credential revocation plan?

## 13. Measuring configuration control effectiveness

Metrics should reflect the ability to detect and prevent dangerous changes:

- Percentage of workflows automatically linted and policy-checked before merge.
- Percentage of workflows declaring minimal permissions and scoping permissions per job.
- Number of write, OIDC, or trust policy permission changes receiving independent review.
- Percentage of sensitive workflows with owners/CODEOWNERS and enforced branch-protection approvals.
- Percentage of triggers and conditional expressions covered by denial test cases.
- Number of configuration drifts or out-of-band changes detected and time to remediate.
- Percentage of production deployments with valid security gates, approvals, and artifact provenance.
- Time to revoke credentials after misconfigurations or permission incidents.

Do not optimize solely for workflow success rate. A workflow may succeed because it was granted overly broad permissions or because security gates were bypassed. Measurements must combine availability with evidence of effective permissions, execution conditions, policy results, and ability to reject unauthorized access.

## 14. Self-assessment questions

1. When a pull request modifies `permissions`, does the system clearly highlight newly added permissions, jobs receiving them, and events capable of triggering those jobs?
2. If a deploy `if` condition is modified, which tests prove pull requests, unprotected branches, and invalid events remain blocked?
3. Is there any way a deploy job can execute when scan or provenance jobs are skipped, failed, or canceled?
4. Could a path filter prevent changes to workflows or build scripts from running security checks?
5. Can a job with `id-token: write` obtain a cloud role from another repository or environment?
6. If an action or reusable workflow is updated, who reviews its new permissions and behavior?
7. If configurations are modified directly via API, how does the organization detect drift and identify the actor?
8. When rolling back a permission-granting change, what process revokes already issued tokens or secrets?

A sound configuration validation process must prove both directions: valid changes still allow pipelines to complete their work, while invalid changes or contexts are rejected at the right layer. Lint results, policies, test matrices, review approvals, and audit logs form the evidence needed to preserve pipeline trust boundaries across every change.
