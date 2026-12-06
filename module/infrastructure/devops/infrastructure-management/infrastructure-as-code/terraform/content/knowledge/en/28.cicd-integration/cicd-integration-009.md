# Handling Untrusted Pull Requests and Preventing Secret Exposure to External Code

## Objectives

A pull request (PR) is a proposed source change, yet code inside a PR is not inherently trustworthy. A PR can modify HCL, test scripts, CI workflows, provider requirements, module sources, or build commands. If a pipeline executes those changes inside a job holding secrets, repository write tokens, Terraform state read access, or cloud credentials, code controlled by the PR author can abuse pipeline permissions to read or exfiltrate data.

This risk is especially significant with Terraform. `terraform init` can download provider plugins; `validate` and `plan` work with schemas/providers; data sources like `external` can execute external programs; `plan` can read state and call APIs; and `apply` can alter infrastructure and execute provisioners. A workflow merely named "validate" or "plan" can still execute code and handle sensitive data.

This lesson belongs to module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs, while helping you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. Within the `CI/CD Integration` chapter, this lesson focuses on establishing a trust boundary for untrusted PRs, protecting secrets and runner permissions, and allowing only reviewed code into pipelines with infrastructure access.

After completing this lesson, you can:

- Identify parts of a PR controllable by the author, including workflows, HCL, and scripts.
- Distinguish `pull_request`, `pull_request_target`, and `workflow_run` in GitHub Actions.
- Explain why untrusted PR code must not run inside jobs holding secrets or high-privilege tokens.
- Separate static checks, Terraform validation, trusted plan, and apply into distinct permission zones.
- Restrict `GITHUB_TOKEN`, cloud identities, OIDC, and Terraform state read access.
- Avoid artifact poisoning, cache poisoning, and runner workspace reuse.
- Design isolated runners for external code.
- Protect plans, state, logs, and data passed between jobs.
- Configure reviews, CODEOWNERS, environment approvals, and auditing for workflows altering infrastructure.

## Threat Model: A PR Is Untrusted Input

A PR can modify far more than `.tf` files:

- HCL resources, data sources, modules, and provider configurations.
- `.terraform.lock.hcl`, provider sources, and version constraints.
- Scripts invoked from workflows, Makefiles, shells, or tests.
- Workflow YAML, composite actions, and reusable workflows.
- Dockerfiles, build scripts, package manifests, and dependencies.
- Terraform test files, fixtures, and mock data.
- Output names, error messages, logging commands, or artifact uploads.

A PR author can deliberately edit workflows to print environment variables, read runner files, exfiltrate tokens over the network, tamper with caches, or craft dangerous artifacts. Even a PR coming from the same repository does not automatically prove the sender is authorized to receive production secrets. Classify trust by identity, review permissions, branch origin, and organizational policy; treat unapproved content as untrusted by default.

### Assets to Protect

| Asset | Why It Is Valuable |
|---|---|
| Repository secrets | May grant access to cloud accounts, registries, packages, or internal systems |
| `GITHUB_TOKEN` or CI job token | May read/write source, create releases, comment, or manage workflows and artifacts |
| OIDC tokens and cloud roles | Can be exchanged for cloud credentials under trust policies |
| Terraform state | May hold secrets, topology, resource IDs, and internal metadata |
| Saved plans and plan JSON | May hold state/input data and descriptions of infrastructure changes |
| Runner filesystem | May contain credentials, checkouts, caches, logs, and artifacts from prior jobs |
| Caches/artifacts | May be reused inside higher-privilege workflows |
| Internal network | May reach backends, metadata services, registries, or control planes |

The goal of CI design is ensuring untrusted code cannot obtain these assets via jobs, tokens, runners, or forwarded data.

## Understanding Pull Request Event Types Properly

In GitHub Actions, the triggering event affects which commit supplies the workflow, token permissions, and secret availability. Design around each event's actual behavior, not just job names.

### `pull_request`

`pull_request` runs workflows tied to PR activity and is usually appropriate for checking PR-proposed code. For fork PRs, GitHub restricts repository secrets by default and issues a read-only `GITHUB_TOKEN` in most standard configurations. However, PRs from branches within the same repository may access secrets depending on repository/organization settings and workflow setup.

Therefore:

- Use `pull_request` for checks needing no secrets.
- Declare minimal `permissions`, typically just `contents: read` when checkout is needed.
- Never grant `id-token: write` or write rights on packages, workflows, or repositories to normal PR jobs.
- Never inject secrets into environments, commands, Terraform variables, or step outputs.
- Review repository policies for fork PRs and internal PRs; do not rely solely on platform defaults.

### `pull_request_target`

`pull_request_target` runs workflows in the context of the target/base repository branch. This event can often access repository secrets and higher-privilege repository tokens depending on settings. It is useful for metadata operations like labeling, commenting, or PR orchestration.

Severe risk arises when a workflow uses base repository privileges yet checks out or executes code from the PR branch. Dangerous example:

```yaml
on: pull_request_target

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}

      - run: ./scripts/validate-and-deploy.sh
```

Scripts in the PR can read the job's tokens/secrets and exfiltrate them. Never check out and execute PR code inside a privileged `pull_request_target` workflow. If you only need to add labels or comments, operate on metadata from the event payload without running scripts or Terraform from the PR branch. PR titles/bodies are also untrusted inputs; pass them via environment variables and handle safely, avoiding direct expression interpolation into shell commands.

### `workflow_run`

`workflow_run` can launch another workflow after an earlier workflow finishes. The downstream workflow may execute in a more trusted context with access to secrets/tokens. If it downloads artifacts generated by a PR workflow and executes, unpacks, or treats artifact contents as scripts/configuration, untrusted data can enter a privileged job.

Never treat artifacts from a PR workflow as trustworthy merely because they were downloaded through official APIs. Verify run source, commit SHA, repository, event, and artifact ownership; ideally never feed untrusted artifacts into jobs holding secrets. If displaying results is needed, parse data under a strict schema, bound size, and never execute contents.

### Event Comparison Table

| Event | Common Context | Risks to Control |
|---|---|---|
| `pull_request` | Checking PR changes | Internal PRs may get different permissions than forks; PR code can still execute |
| `pull_request_target` | Metadata actions in base repository | May have secrets/high-privilege tokens; strictly avoid running code from PR head |
| `workflow_run` | Post-workflow orchestration | Artifacts/caches from upstream workflow may be untrusted |
| `push` on protected branch | Checking or deploying merged code | Trusted only when branch protection, reviews, and workflow permissions are enforced |
| `workflow_dispatch` | Manual trigger | Must constrain branch/ref, actor, environment, and approvals |

Event names and exact behavior vary by platform or organizational settings. For GitLab CI or other platforms, apply the same principles: verify pipeline source, job token permissions, protected variables, runners, and artifacts before granting credentials.

## Why Terraform Increases PR Risk

Terraform does not merely parse HCL text. Depending on commands and configuration, the pipeline may download or run executable components:

| Operation | Security-Relevant Behavior |
|---|---|
| `terraform fmt` | Formats HCL; requires no cloud credentials and initializes no providers |
| `terraform init` | Downloads providers/modules; providers are executable plugins and module sources can contain untrusted configuration |
| `terraform validate` | Requires provider schemas; Terraform may launch provider plugins to validate configuration |
| `terraform plan` | May run providers/data sources, call APIs, read state/backend, and invoke external programs like external data sources |
| `terraform test` with `command = plan` | May use providers/data sources; test files and configs remain untrusted inputs |
| `terraform test` with `command = apply` | May create real resources and run provider operations; never run arbitrarily from PRs |
| `terraform apply` | Modifies infrastructure; may run provisioners and use write-privileged credentials |

`terraform plan` does not run provisioners as an apply step does, yet that does not make plan completely safe. Provider plugins and certain data sources can execute code or call APIs during plan. PRs can also modify provider sources, lock files, module sources, or backend-related code to alter what data the job accesses.

### Areas Requiring Special Review

- Provider sources and `.terraform.lock.hcl`: ensure sources are approved, checksums reviewed, and versions locked.
- `data "external"`: invokes external programs while reading data sources; never run with secrets or internal access on untrusted code.
- `terraform_remote_state`: accesses backend state; state read access can be broader than reading a single published output.
- Provider configuration: may inherit credential chains or identities supplied by the runner.
- Backends: can read/write state and locks; never grant backend credentials to PR jobs.
- Provisioners: `local-exec`/`remote-exec` can execute during apply; never apply unreviewed PR configurations.
- Test files: inspect `command = apply`, setup/teardown, and invoked scripts; apply tests can create real resources.

## Dividing the Pipeline into Trust Zones

Never use a single full-privilege job for all stages. Split the workflow into at least three zones:

<table>
  <thead>
    <tr><th>Zone</th><th>Input</th><th>Permissions</th><th>Outcome</th></tr>
  </thead>
  <tbody>
    <tr><td>Untrusted PR</td><td>Unmerged PR commit</td><td>No secrets, minimal read-only token, no state/cloud credentials</td><td>Static checks, linting, and safe reports</td></tr>
    <tr><td>Trusted plan</td><td>Commit merged into protected branch</td><td>Short-lived OIDC/credentials, minimal state read and cloud read access</td><td>Protected plan for review</td></tr>
    <tr><td>Trusted apply</td><td>Approved plan from trusted commit</td><td>Scoped resource/state write permissions, mandatory approval</td><td>Infrastructure changes and audit records</td></tr>
  </tbody>
</table>

This boundary allows PRs to be checked without receiving state read access or production access. Once a PR merges, the trusted pipeline creates a fresh plan from the reviewed commit, enforces approval gates, and applies.

## Designing Safe PR Validation

### Grant No Secrets or Cloud Identity

PR jobs should operate without:

- Cloud access keys, service principal secrets, or kubeconfigs.
- Backend credentials or Terraform state read rights.
- Secrets to access private production registries/modules whenever avoidable.
- OIDC token permission (`id-token: write`).
- Tokens with repository, package, release, or workflow write permissions.
- SSH keys, deploy keys, or runner-resident credentials.

If checks require a private dependency, consider an accessible mirror/package needing no secrets, or move that check to a trusted post-merge job. Never hand out broad credentials merely so a PR can finish `init` or `plan`.

### Restricting Token Permissions

Example PR workflow granting only source read access:

```yaml
name: Terraform PR checks

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  static-checks:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout PR source
        uses: actions/checkout@<PINNED_FULL_COMMIT_SHA>

      - name: Check formatting
        run: terraform fmt -check -recursive
```

`<PINNED_FULL_COMMIT_SHA>` is a placeholder in the example; real workflows must substitute the full commit SHA vetted by the organization for the action. Never use mutable tags for third-party actions in privileged pipelines.

This example runs only a format check. If adding `init`, `validate`, or Terraform tests, understand that providers/modules/plugins and test configs may be downloaded or executed. Run only on ephemeral runners with zero secrets, zero state/cloud access, and controlled network egress and dependency sources. Never add backend-access credentials to PR jobs.

### Which Terraform Checks Fit PRs?

| Check | Safe on PRs? | Security Conditions |
|---|---|---|
| `terraform fmt -check` | Yes | Ephemeral runner, no secrets; only parses/formats source |
| HCL/static linting | Yes | Vetted tools and plugins; no secrets; network restricted |
| `terraform init -backend=false` | Conditional | No backend credentials; controlled provider/module sources; isolated runner |
| `terraform validate` | Conditional | No credentials/state; treat provider plugins as executable code |
| `terraform test` with mocks and plan | Conditional | Review test files; no real credentialed providers; isolated runner |
| `terraform plan` with remote state/cloud | Avoid for untrusted PRs | Move to trusted plan post-merge or use tightly scoped sandbox environments |
| `terraform test` with apply | Avoid for untrusted PRs | Run only in isolated test accounts from trusted pipelines with budgets/cleanup |
| `terraform apply` | No | Run only from trusted commits after review and approval |

Even secret-free jobs require isolated runners and network restrictions, because PR code can attempt to read the filesystem or call internal endpoints. Never use long-lived self-hosted runners holding credentials or company data to execute untrusted PRs.

## Do Not Use pull_request_target to Run Terraform from PRs

`pull_request_target` may require write permissions for labeling or commenting. Keep such workflows minimal:

- Never check out PR head.
- Never run `terraform init`, `validate`, `plan`, `test`, or scripts inside the PR.
- Never build Dockerfiles, packages, or actions supplied by the PR.
- Never execute artifacts or caches produced by PRs.
- Never interpolate title/body/branch name directly into shell expressions.
- Use tokens with minimal metadata rights and strictly for needed actions.

When PR code needs checking, use a separate low-privilege `pull_request` workflow on ephemeral runners. Metadata workflows can inspect the payload, yet the payload remains attacker-controlled data. Use safe libraries/APIs or environment variables to handle it, avoiding shell injection.

## Trusted Plan After Merge

Once a PR is reviewed and merged into a protected branch, a trusted pipeline can generate a plan using short-lived identities. Before issuing credentials:

1. Verify the event is `push` on a protected branch or an allowlisted trusted trigger.
2. Check out the exact merged commit SHA; never pull code from PR head or PR artifacts.
3. Verify the workflow and used actions have been reviewed.
4. Grant OIDC permissions only in trusted jobs needing to assume roles.
5. Use a cloud role with strictly required read access for planning and backend state in the exact environment.
6. Use the reviewed lock file and approved provider/module sources.
7. Generate the plan, store the artifact in an access-restricted store, and review diffs before applying.

Plans can hold sensitive data from state and inputs. Never post raw plans or `terraform show -json` to public PR comments. Reviewer reports should display resource addresses, actions, and sanitized diffs.

### OIDC Alone Does Not Secure a Pipeline

OIDC avoids storing long-lived cloud access keys in CI. However, if an untrusted job holds `id-token: write` and the trust policy accepts that repository/ref, PR code can request a token and assume the role. Grant `id-token: write` only to jobs running reviewed code from protected branches/environments; trust policies must bind repository, branch, environment, and audience per platform capability.

Never grant OIDC workflow-wide simply because one trusted job needs it. Scope permissions at the job level and prevent PR jobs from inheriting them.

## Trusted Apply and Approval Gates

The apply job holds rights to alter cloud resources and state. Allow it to receive plans only from the matching trusted plan job:

- The plan's commit SHA must match the approved commit.
- The plan artifact must originate from a trusted workflow run, not a PR run.
- Verify run ID, repository, branch, environment, and artifact provenance.
- Never use colliding artifact names or names easily overwritten by untrusted workflows.
- Keep plan artifacts in restricted-read storage with short retention.
- Require environment approvals or risk-appropriate reviewers.
- Use a dedicated apply identity with write permissions scoped to the right account/project and resources.
- Enforce backend locking and concurrency to prevent parallel applies.

If state, configuration, or inputs change after planning, create a new plan and re-review. Never apply an outdated saved plan simply because it was approved earlier.

## Protecting Artifacts and Inter-Job Data

Artifacts form a data channel across workflows/jobs. For Terraform, saved plans, plan JSON, state exports, test reports, and debug logs can all contain sensitive data.

Rules:

- Never download artifacts from a PR run into jobs holding secrets or cloud write permissions.
- Never execute scripts, binaries, module packages, or Docker images from untrusted artifacts.
- If reading an artifact to format reports, parse against a strict schema, bound size, and strip unneeded fields.
- Verify run ID, source repository, event type, commit SHA, and actor before trusting an artifact.
- Never rely solely on artifact name or PR number to prove provenance.
- Store trusted plan artifacts in private, encrypted storage with restricted downloads.
- Never store raw state or secrets inside PR artifacts.
- Set appropriate retention and purge caches/artifacts per policy.

### Avoiding Cache Poisoning

PR-created caches can contain modified binaries, dependencies, generated files, or scripts. If a trusted job later restores that cache and executes its contents, an attacker can pivot malicious code from the PR zone into the privileged zone.

- Use separate cache keys between untrusted PRs and trusted branches.
- Never let privileged jobs restore caches written by untrusted workflows.
- Never cache credentials, `.terraform` folders holding untrusted provider plugins, or state files.
- If caching providers/modules, key by lock file, CLI version, OS/architecture, and trust domain.
- Consider disabling caches in sensitive jobs to reduce exposure.

A hashed cache key alone does not guarantee safe contents; if a PR controls cache inputs, it can plant malicious payloads under a valid key.

## Isolated Runners for Untrusted PRs

Runners processing PRs must be treated as executing external code:

- Prefer hosted ephemeral runners or ephemeral self-hosted runners destroyed after a single job.
- Never retain cloud credentials, SSH keys, tokens, or personal config files on runners.
- Never mount Docker sockets or sensitive host directories into PR jobs.
- Restrict network egress to backends, metadata services, control planes, and internal networks.
- Never share workspaces, processes, writable caches, or volumes with trusted jobs.
- Clean filesystems and credentials after jobs; do not rely solely on checkout cleanup.
- Separate runner labels/groups for untrusted PRs and deployment jobs.
- Monitor runner usage, base images, and tool versions.

Long-lived self-hosted runners are especially hazardous if PRs can run arbitrary commands. Malicious code can persist after the job finishes, read files from earlier jobs, or wait for credentials injected into a later job. If self-hosted runners are required, implement ephemeral isolation and verify cleanup before allowing external PRs.

## Protecting Workflows and Dependency Sources

CI workflows are executable code and require review rigor matching applications:

- Enforce branch protection, required reviews, and CODEOWNERS on `.github/workflows/**`, Terraform backend/provider configs, CI scripts, and lock files.
- Pin GitHub Actions and reusable workflows to vetted full commit SHAs.
- Restrict workflow/job `permissions`; avoid broad default write rights.
- Limit third-party actions; review source, releases, and requested token scopes.
- Never pass secrets to actions that do not need them.
- Inspect changes to provider sources, module sources, `.terraform.lock.hcl`, and CLI configs.
- Protect environment secrets with branch/ref restrictions and required reviewers.
- Never allow a PR to modify a workflow and immediately grant itself new permissions.
- Audit who edited workflows, who approved, and who deployed.

CODEOWNERS and required reviews do not replace sandboxing, yet ensure changes touching trust boundaries receive accountable scrutiny.

## Avoiding Shell Injection from PR Metadata

Even if a workflow merely reads titles, branch names, or bodies, that data remains controlled by the PR author. Never interpolate expressions directly into shell commands:

```yaml
# Avoid interpolating PR data directly into shell commands.
- run: echo "PR title: ${{ github.event.pull_request.title }}"
```

Instead, pass via environment variables and treat as data:

```yaml
- name: Read PR metadata
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
```

This example only shows avoiding direct expression interpolation into shell syntax. If data feeds into other commands, SQL, HTML, JSON, or APIs, escape/encode for that exact context. Never use PR metadata to construct command names, file paths, or executable expressions.

## A Reference Workflow Architecture

```text
                 Pull request (untrusted)
                           |
                           v
              PR checks: no secrets / no state
              - fmt and static analysis
              - isolated validate with no credentials
              - mock-based Terraform tests
                           |
                    Review / merge
                           |
                           v
              Protected branch (trusted commit)
                           |
                           v
              Trusted plan job
              - OIDC read-only role
              - read state / refresh resources
              - create protected plan artifact
                           |
                    Human approval
                           |
                           v
              Trusted apply job
              - verify commit and plan provenance
              - OIDC scoped write role
              - backend lock / concurrency
              - apply approved plan
                           |
                           v
                    Audit and report
```

PR jobs only check code inside a sandbox without accessing state or cloud secrets. Plan and apply execute from merged, reviewed commits using separate identities and approval. If an organization needs pre-merge plans, use a sandbox containing no production secrets/state or a dedicated review design with strict trust boundaries; never simply hand production credentials to PRs for early plans.

## Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Fork PR cannot access secrets | Platform restricts secrets/tokens for fork PRs | Design checks needing no secrets; never enable secret sharing just to pass jobs |
| Internal PR can read repository secrets | Same repository or settings permit secret access | Classify contributors; separate secret-free workflows and restrict environment/secret access |
| `pull_request_target` exploited | High-privilege workflow checks out/runs PR head | Remove PR head checkout/execution; handle metadata only in minimal workflow |
| `workflow_run` executes code from PR artifact | Privileged workflow downloads and runs untrusted artifact | Never execute artifacts; verify provenance and parse strict schemas |
| PR Terraform plan accesses production state | PR job was granted backend/cloud credentials | Move planning to protected branches; revoke state access from PR jobs |
| OIDC role assumed from PR | Untrusted job has `id-token: write` or broad trust policy | Remove OIDC from PR jobs; bind trust policies to branch/environment/repository |
| Trusted job runs binary from PR cache | Shared cache keys or trust domains | Isolate caches, stop restoring from PRs, or use verified caches only |
| Self-hosted runner retains credentials post-PR | Runner/workspace reused | Use ephemeral runners, cleanup, and separate networks/identities |
| Plan artifact exposes secrets | Raw plan/state/inputs stored unsafely | Enforce access control, encryption, short retention; never post to PR comments |
| `terraform validate` invokes providers without apply | Terraform needs provider schemas/plugins | Run on secret-free, state-free runners with restricted network and reviewed dependencies |
| PR alters `.terraform.lock.hcl` or provider source | Dependencies fall inside PR code scope | Require CODEOWNERS review, pin sources/versions/checksums, and deny credentials during init |
| Workflow comment hits shell injection | PR title/body interpolated directly into shell | Use environment variables, treat as untrusted input, and escape per context |

## Pre-CI PR Security Checklist

- [ ] Determine whether the PR originates from a fork, internal branch, or automation; never assume internal means trusted.
- [ ] PR workflows receive zero repository secrets, cloud credentials, or backend credentials.
- [ ] `GITHUB_TOKEN` holds only minimum required permissions, typically read-only.
- [ ] PR jobs lack `id-token: write` or unneeded write rights.
- [ ] Never use `pull_request_target` to check out or execute PR head.
- [ ] Never execute artifacts or caches created by untrusted workflows.
- [ ] PR runners are ephemeral, isolated, and retain no credentials across jobs.
- [ ] Terraform init/validate/test run without secrets/state and with reviewed dependencies.
- [ ] Never run plans against production backends or apply from unmerged PRs.
- [ ] `data.external`, provider plugins, apply tests, and scripts are treated as executable code.
- [ ] Trusted plans run only on protected branches/reviewed commits.
- [ ] OIDC trust policies bind matching repositories, branches, and environments.
- [ ] Plan artifacts are protected and tied to specific commits/run IDs.
- [ ] Apply requires approval, scoped write rights, and backend locking.
- [ ] Workflows/actions/lockfiles/provider sources are protected via reviews/CODEOWNERS.
- [ ] Logs, outputs, artifacts, and caches contain no secrets or out-of-scope raw state.
- [ ] Audit trails cover reviews, approvals, plans, and applies.

## Self-Check Exercises

1. Why can PRs from the same repository still be considered untrusted input?
2. How does `pull_request_target` differ from `pull_request` in permission context and risk?
3. Why should PR head never be checked out inside a `pull_request_target` workflow?
4. `terraform plan` does not run provisioners, yet which components can it still execute?
5. Why should PR jobs not hold read access to production Terraform state?
6. How can OIDC be abused if a PR job is granted `id-token: write`?
7. When do artifact poisoning and cache poisoning occur?
8. Why are long-lived self-hosted runners unsuitable for untrusted PRs?
9. Which commits, artifacts, and approvals should trusted plans and applies bind to?
10. Which files and changes must be protected via CODEOWNERS or required reviews?

You have completed this lesson when you can design a PR code-check workflow without exposing secrets or state, clearly explain the boundaries of each event, and build a trusted post-merge pipeline to plan/apply using short-lived identities, approvals, and artifact provenance.

In the Terraform module, any unreviewed PR may contain author-controlled code or workflows. Keep secrets, state, and cloud permissions outside the PR zone; use isolated runners for checks; never execute PR code via `pull_request_target` or untrusted artifacts; and grant OIDC/plan/apply permissions only to reviewed commits in protected environments. Trust boundaries must be enforced through actual permissions, runners, artifacts, and audits—not merely workflow names.

## References

- [GitHub Actions: Events that trigger workflows](https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows)
- [GitHub Actions: Secure use reference](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)
- [GitHub Actions: Using secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions)
- [Terraform: CLI commands](https://developer.hashicorp.com/terraform/cli/commands)
