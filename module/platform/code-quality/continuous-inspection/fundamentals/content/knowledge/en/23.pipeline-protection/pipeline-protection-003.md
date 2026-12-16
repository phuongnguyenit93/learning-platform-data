# Risks of Executing Pull Request Code with Main Branch Permissions

CI pipelines often need to build, install dependencies, run tests, and analyze pull request (PR) code. These steps execute content provided by the PR: build scripts, package configurations, plugins, tests, Dockerfiles, source code, and sometimes workflows themselves. If a PR originates from an untrusted source yet the job runs with secrets, write-scoped tokens, deployment credentials, or a runner with broad access, the PR content can misuse those permissions beyond inspection purposes.

Risk does not only arise when a PR intentionally contains malicious code. A seemingly ordinary change in an install script, build plugin, or test can also run arbitrary commands in the CI environment. When a job has privileges equivalent to a trusted main-branch workflow, the boundary between "inspecting contributed code" and "performing repository actions" disappears.

For continuous code quality inspection, the key principle is that **untrusted PR code must run in an environment without main-branch privileges**. Builds, tests, and scanners need sufficient data to analyze, but they do not need permissions to publish, deploy, alter branch policies, or read unrelated secrets. Privileged actions must be separated, input-validated, and run only after the change source crosses an appropriate trust boundary.

## Why Is PR Code Considered Untrusted Input?

PRs can be created by organization members, bots, external contributors, or forks. Even a contributor with a valid account can submit unreviewed changes. Opening a PR on an internal repository does not mean every line of code in it has been approved.

When CI processes a PR, it may execute many PR-controlled components:

- Scripts invoked from `package.json`, Makefiles, Gradle, Maven, or other build tools.
- Plugins, dependency hooks, compiler plugins, annotation processors, and custom tasks.
- Unit tests, integration tests, test fixtures, and data generation scripts.
- Dockerfiles, container build steps, shell scripts, and configuration files.
- Workflows or actions referenced in the repository, depending on the event type and platform.
- Configuration files for scanners, formatters, or analysis tools.
- Artifacts produced by an earlier job and downloaded by a later job.

A command like `npm install`, `mvn test`, `./gradlew test`, or `make verify` does not merely read source code. It can download dependencies, run plugins, and execute scripts inside the repository. Thus, "just running tests" still executes PR code.

### Trust Boundary Example

Suppose a repository has a `main` branch containing a release workflow with permissions to create releases and publish packages. A PR modifies a test script. If the PR pipeline runs that script in a job with a repository write token or publish credentials, the script can read environment variables granted to the job and send data out over the network.

The code check result might still show `passed`, yet credentials have been compromised. CI simply ran the configured commands; the flaw lies in granting unnecessary privileges to untrusted code.

## Assets That Can Be Exposed or Misused

When evaluating a pipeline, list the permissions and data a job can access:

| Asset | Risk if accessible by PR code | Example protections |
|---|---|---|
| Repository secrets | Exposure of tokens, passwords, signing keys, or service credentials. | Do not grant secrets to jobs running untrusted code; separate privileged jobs. |
| CI job token | Read or write repository, create tags/releases, modify PRs or workflows. | Configure least privilege and grant write permissions only to jobs that need them. |
| Cloud credentials | Access to storage, databases, registries, or cloud resources. | Use short-lived identities, restrict audience/scope, and withhold from PR jobs. |
| Package registry token | Publish forged packages or overwrite artifacts. | Publish only after merge/release inside trusted workflows. |
| Signing key/certificate | Sign unapproved artifacts or spoof release origins. | Keep keys in a dedicated signing system; do not place on PR runners. |
| Deployment credentials | Deploy out-of-process changes or access environments. | Do not grant deploy permissions to PR validation. |
| Runner filesystem | Read workspaces, caches, config files, or leftover data from prior jobs. | Ephemeral runners, isolated workspaces, and cleanup after every run. |
| Internal network | Connect to services reachable only from the CI network. | Restrict egress and separate untrusted runners from internal networks. |
| Artifacts and caches | Inject forged data or poisoned inputs into downstream privileged jobs. | Verify origin, metadata, and contents before use; do not execute PR artifacts in trusted jobs. |

It is not only secrets stored in the CI vault that require protection. Auto-generated tokens, cloud identity credentials, Docker sockets, SSH agents, package manager configs, and metadata service access can all be sensitive assets.

## How PR Code Can Run Inside a Pipeline

Untrusted code can be executed in many steps that appear to be purely build-related:

1. **Checkout:** the runner fetches the PR's source and configuration files.
2. **Dependency installation:** package managers run lifecycle scripts or plugins declared in dependencies.
3. **Build:** build scripts, compiler plugins, tasks, or annotation processors execute.
4. **Test:** test code and fixtures run in the same process or environment able to read environment variables.
5. **Analysis:** scanners may load plugins, scripts, or configurations from the repository.
6. **Packaging:** Dockerfiles or packaging scripts can run arbitrary commands.
7. **Publishing results:** the job posts comments, uploads artifacts, or updates statuses using granted tokens.

Therefore, protection cannot rely solely on "not running `.sh` files." Treat every step consuming PR content as a potential execution point, including standard build and test commands.

## Trigger Types to Distinguish

CI/SCM platforms offer many event types. Specific names and permissions vary, but two groups must be distinguished:

- **Triggers for checking untrusted code:** run build/test/analysis with least privilege and an isolated environment.
- **Triggers running in the target repository's trusted context:** can receive permissions or secrets from the base repository; suitable only for limited metadata operations and controlled inputs.

Do not pick a trigger simply because it lets the workflow read secrets or post comments. Understand which branch the workflow is sourced from, what permissions the token receives, which secrets are available, which runner is used, and what code actually executes.

### Fork PRs and Standard Triggers

For fork PRs, many platforms restrict token permissions by default and withhold repository secrets from workflows running PR code. This is a useful safeguard, but actual organization and platform settings must be verified. Do not assume all CI providers share the same defaults.

If a PR job only needs to build, test, measure coverage, and run static analysis, use minimal read permissions or a token without write rights. Avoid placing secrets into the environment, configuration files, command-line arguments, or artifacts readable by test processes.

Internal PRs must also be handled carefully. Internal contributors can accidentally or intentionally introduce dangerous scripts; having permission to open a PR does not mean they are authorized to use release credentials. Apply least privilege to all PR validation, then expand permissions only inside controlled privileged workflows.

### Triggers with Target Repository Permission Context

Some platforms have triggers that run workflows defined on the base branch while granting permissions or secrets from the target repository. On GitHub Actions, `pull_request_target` is an example requiring special attention: the workflow takes its definition from the base branch and runs in the context of the base repository, so it can hold write permissions and secrets as configured.

This trigger is useful for metadata actions like labeling or responding to PRs, but dangerous if the workflow checks out the PR head and runs scripts, tests, builds, package installs, or PR-controlled actions. In that case, untrusted code executes inside a job carrying the base repository's privileges.

Safety rules:

- Do not check out and execute PR code in a privileged job just to get comment permissions or read secrets.
- Do not run workflows, actions, or scripts from the PR branch inside a context with write tokens.
- If metadata operations are required, read only needed PR fields from the event payload and validate inputs.
- Grant only the exact permission required for the operation, such as appropriate comment permissions; do not grant full repository permissions.
- Separate PR code validation into an untrusted trigger/job with a read-only token.

Event names and behaviors can vary by platform or version. For any trigger carrying target repository permissions, read the provider's security model carefully before use.

## Dangerous Pattern: Running PR Code with a Privileged Trigger

A risky configuration pattern typically looks like this:

```yaml
# UNSAFE PATTERN - anti-pattern illustration only, do not use in pipelines.
on: pull_request_target

permissions:
  contents: write
  pull-requests: write

jobs:
  validate:
    steps:
      - checkout: pull-request-head
      - run: install-dependencies
      - run: run-tests
```

The problem is not the job name `validate`; the problem is that the job runs code from the PR inside a context with write permissions. Dependency installation and test steps can execute scripts supplied by the PR. If the job also has secrets or credentials, the impact can extend beyond the repository.

A similar flaw can occur in another workflow if a privileged job downloads artifacts from an untrusted workflow and runs files inside them. Direct checkout is not the only vector; artifacts, caches, and outputs can also carry PR-controlled data.

## Safer Pattern: Separating Validation from Privileged Operations

The design should split into two trust zones:

1. **PR validation:** runs on PR source, without sensitive secrets, with read-only or no permissions, ephemeral runners, and restricted networking. The job generates test/coverage/analysis results and a status check bound to the SHA.
2. **Privileged metadata/release:** runs in a trusted context after conditions are met. This job does not execute scripts or binaries from the PR; it uses only verified metadata or performs publish/deploy on commits merged per policy.

High-level diagram:

```text
PR from untrusted source
        |
        v
Isolated runner / least privilege
        |
        +--> Build + test + coverage + scanner
        |             |
        |             v
        |      Status check by SHA
        |
        X No write/deploy secrets

After review and merge
        |
        v
Trusted workflow on main branch
        |
        +--> Rebuild or verify trusted artifacts
        +--> Publish / sign / deploy per policy
```

Not every organization needs two separate workflows; multiple jobs with separated permissions can be used. What matters is that any job executing PR code must be treated as untrusted and must not inherit privileges from privileged jobs.

### Example PR Validation Configuration with Least Privilege

The following example illustrates the idea in GitHub Actions. Adjust according to your actual repository, runners, and permissions:

```yaml
name: PR validation

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout PR source
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Run tests and analysis
        run: ./mvnw -B verify
```

This example grants no repository secrets or write permissions to the validation job. However, `contents: read` is still read access; if the organization requires stricter isolation, runners and tokens appropriate to policy can be used. Pin actions by commit SHA in tightly controlled environments, review used actions, and do not add steps reading secrets to this job.

Note: default `GITHUB_TOKEN` permissions, fork PR handling, and organization settings can affect actual behavior. Declare permissions explicitly and verify with a test PR. Do not treat an illustrative YAML snippet as a substitute for a workflow security review.

### Example Privileged Metadata Workflow

If automatic labeling or commenting on PRs is needed, use a dedicated job that manipulates metadata only and does not check out/run PR code. Conceptual pattern:

```yaml
# Pseudocode: metadata processing only; does not check out or run PR source.
on: trusted_pr_metadata_event

permissions:
  pull-requests: write

jobs:
  label:
    steps:
      - name: Validate event metadata
        run: validate-pr-number-and-label-policy
      - name: Apply approved label
        run: call-provider-api-for-label-only
```

This is neutral pseudocode, not a directly runnable workflow. Privileged jobs must scope permissions to the exact action, verify the PR ID/repository, and use only necessary metadata. Do not pull scripts or executables from PR artifacts to perform the task.

## Attack Surfaces Beyond Secrets

Even when a PR job holds no secrets, the runner can still be abused to attack other resources. Inspect the following surfaces.

### Self-Hosted Runners and Leftover Workspaces

Self-hosted runners may sit on internal networks, use persistent filesystems, or be reused across jobs. If a PR runs arbitrary code, that process can search for leftover files, machine credentials, Docker sockets, or access internal services.

Protections:

- Use ephemeral runners for untrusted PRs, provisioned fresh and destroyed after the job.
- Do not run external PRs on runners with access to production networks or management systems.
- Do not share workspaces, processes, Docker daemons, or credentials across jobs of different trust levels.
- Run with unprivileged users, minimal filesystems, and resource limits.
- Wipe workspaces, temporary files, and temporary credentials after each run.
- Separate runner pools for untrusted PRs and release workflows.

A single container does not automatically form a complete security boundary if the container still shares the kernel, sockets, or sensitive host mounts. Evaluate runner isolation based on your threat model and actual platform.

### Network Egress and Internal Services

PR code can initiate outbound connections or probe services visible to the runner. Restricting network egress reduces data exfiltration and unnecessary access. If builds must download dependencies, use controlled proxies or registries and open only required endpoints.

Do not place PR runners in subnets with access to databases, control planes, metadata endpoints, or production-only internal services. If integration tests are needed, use a dedicated test environment with dummy data and restricted credentials.

### Cache Poisoning

Build caches can contain dependencies, compiler outputs, or intermediate data reused across runs. If an untrusted job can write to a cache that a privileged job later reads, modified data can affect trusted workflows.

Principles:

- Do not share writable caches between untrusted PRs and privileged release/deploy jobs.
- Partition caches by repository, branch/trust level, toolchain, and lockfile where appropriate.
- Treat caches as potentially poisoned data if generated by untrusted code.
- Do not execute binaries/scripts from unverified caches inside privileged jobs.
- Skip caching for sensitive jobs if safety cannot be proven.

### Artifact Poisoning and Chained Workflows

A privileged job might download artifacts from a prior run to comment, package, or release. If the artifact came from an untrusted PR, do not treat it as trusted input merely because the system stored it in the artifact store.

Before using artifacts:

- Verify repository, workflow, run ID, commit SHA, and generation source.
- Verify expected filenames, paths, and formats; do not blindly extract into executable directories.
- Do not run scripts, binaries, plugins, or executables inside PR artifacts in privileged jobs.
- If publishing content is required, rebuild from merged commits in a trusted workflow or verify artifacts with an appropriate provenance/signature process.
- Do not allow PR artifacts to overwrite filenames or locations of release artifacts.

Workflows triggered after another workflow completes must also verify origin. A trigger like `workflow_run` can execute with permissions different from the initial workflow; downloading and executing untrusted artifacts in that workflow recreates the risk of running code with high privileges.

## Managing Tokens and Secrets Under Least Privilege

Tokens should have only minimum permissions, for the minimum duration, and in the narrowest possible scope.

### Do Not Grant Secrets to Steps That Do Not Need Them

- Do not set secrets at the workflow level if only one trusted job needs them.
- Do not pass secrets via shared environments to test runners.
- Do not place tokens in command-line arguments that may appear in logs or process lists.
- Do not write secrets into artifacts, caches, test reports, or debug outputs.
- Do not use production credentials for PR tests.
- Use separate, restricted, revocable credentials for test environments.

### Restricting Token Permissions

For automatic CI tokens, declare permissions per job if supported by the platform. Analysis jobs typically only need checkout/read; comment jobs may need PR comment permissions; publish jobs need dedicated package or release permissions. Do not grant `write-all` or repository administration rights to an entire workflow just so one step can update status.

If cloud access is required, prefer short-lived identity mechanisms conditionally bound to trusted workflows/refs. Do not store long-lived access keys on runners or in repository secrets shared across all PRs.

### Handling Logs and Output

Some CIs mask secret values in logs, but masking should not be relied upon as the sole protection. Code can encode, split, or transmit data over the network. Avoid enabling broad debug environments on jobs holding secrets. Restrict read access to logs and artifacts, as they may contain paths, accidentally printed tokens, or sensitive data.

## Protecting Workflows and Quality Gate Configurations

A PR can modify the policies used to evaluate it: editing workflows, changing rules, loosening coverage thresholds, altering exclusions, or changing status aggregation scripts. Therefore, CI and scanner configuration files must be treated as security-critical components.

Appropriate measures:

- Require Code Owners or platform/security reviewers for changes to workflows and scanner configs.
- Use branch protection to prevent merges if required checks do not run or fail.
- Keep release workflows and critical policies on protected branches or separate governance repositories where appropriate.
- Do not allow PRs to modify token permissions or skip required checks without review.
- Inspect changes in path filters, `if` conditions, reusable workflows, and action references.
- Pin critical actions/plugins to verified versions or commits.
- Keep audit logs for changes to branch protection, secrets, runner groups, and environment permissions.

Quality Gates must evaluate data generated from the exact commit and trusted workflow. Do not let a script inside a PR write a `passed` result file that a trusted aggregation check accepts without verification. Status checks should be emitted by a protected aggregation step that reads job results from the CI platform and confirms the run belongs to the current head SHA.

## Dividing Pipelines by Trust Level

A clear design is to layer workflows:

| Layer | Trigger source | Can execute PR code? | Appropriate permissions |
|---|---|---|---|
| **PR validation** | PR opened/updated, including forks if policy allows. | Yes. That is this layer's purpose. | No sensitive secrets; minimal read tokens; isolated runners. |
| **PR metadata** | PR event in trusted context. | Does not run PR source/scripts. | Narrow permissions to label/comment or read metadata. |
| **Post-merge validation** | Push to protected main branch. | Can build/test merged commits. | Grant only permissions needed for checks; avoid deploy secrets if unneeded. |
| **Release/publish/deploy** | Tag/release or approved workflow on trusted ref. | Executes only source/artifacts from trusted processes. | Dedicated credentials, approval/environment protection, and auditing. |
| **Scheduled audit** | Periodic schedule on trusted branch. | Can run full scans on defined snapshots. | Least privilege; do not grant publish permissions if only scanning. |

Trust boundaries must be reflected in runners, tokens, secrets, artifacts, and triggers—not merely in job names. A job named `secure-check` is still unsafe if it checks out and executes PR code in an environment with write permissions.

## Checklist for Reviewing a PR Workflow

Before enabling a workflow on a repository, review these questions:

- [ ] Does the workflow run code, scripts, dependencies, or tests controlled by the PR?
- [ ] Does the trigger run in the permission context of the base branch or target repository?
- [ ] Does the job receive secrets, write tokens, cloud credentials, or signing keys?
- [ ] Are `permissions` or equivalents declared minimally and separated per job?
- [ ] Are privileged triggers like `pull_request_target` or follow-up workflows used? If so, do they check out/run PR code or execute PR artifacts?
- [ ] Are runners ephemeral, isolated, and without access to production/internal networks?
- [ ] Are caches and artifacts shared between untrusted and privileged jobs?
- [ ] Are actions/plugins/dependencies pinned and source-reviewed?
- [ ] Are workflow configs, path filters, and Quality Gates reviewed by Code Owners?
- [ ] Are fork PRs and internal PRs handled under the same least-privilege principle?
- [ ] Are status checks bound to the exact commit SHA and prevented from passing when reports are missing or jobs are improperly skipped?
- [ ] Could logs, test reports, or artifacts contain secrets or sensitive data?
- [ ] Do releases/deploys run only after refs and artifacts are verified as trusted?
- [ ] Is there a way to revoke tokens, clean runners, and investigate if workflow abuse is detected?

## Response Process When Pipeline Abuse Is Suspected

If a PR job is discovered to have accessed secrets or shows signs of unintended execution, treat it as a CI environment security incident:

1. **Stop the execution source:** cancel related runs, temporarily disable workflows or runner groups if needed to halt ongoing activity.
2. **Isolate runners:** stop reusing runners that may be affected; preserve necessary logs and metadata for investigation.
3. **Revoke credentials:** rotate/revoke tokens, secrets, keys, or cloud identities that may have been accessed.
4. **Determine scope:** check PRs, commit SHAs, run IDs, jobs, environment variables, artifacts, caches, and network logs.
5. **Assess impact:** identify which repositories, packages, cloud resources, or environments may have been accessed/altered.
6. **Restore trust:** provision clean runners, fix workflows and permissions, purge affected caches/artifacts per procedure.
7. **Re-run checks:** analyze commits in a secure environment, verify required checks and Quality Gates.
8. **Document and improve:** update incident records, ownership, policies, and protective tests to prevent recurrence.

Do not merely delete logs or close the PR and consider the incident over. Preserve appropriate evidence, evaluate potentially exposed credentials, and verify systems accessible to the tokens.

## Comprehensive Example: PR Modifying a Test Script

A contributor opens a PR from a fork to fix billing logic. The PR also modifies a test script called during the `verify` step. The current workflow uses a PR trigger, but the job has a repository write token and a secret used to upload test packages. The runner is a self-hosted machine shared with the release workflow.

A security review notes that the test script is PR-controlled content. Even though the job's goal is only running tests and the scanner, that process can read tokens/secrets and interact with the runner. The team revises the design:

1. PR validation runs on dedicated ephemeral runners without publish secrets and with only necessary read permissions.
2. Build, tests, coverage, and scanner run in this job; status checks are aggregated by source SHA.
3. A separate metadata job uses narrow permissions to update labels/comments and does not check out PR code.
4. Package publishing moves to a post-merge or release workflow on a protected ref using dedicated credentials.
5. Caches from PR validation are not used as executable inputs in the publish job.
6. Code Owner review is required for workflow, runner, and Quality Gate changes.

After the change, PRs still receive necessary build/test and Quality Gate feedback. Once merged, the trusted workflow builds and publishes artifacts per release policy. The team maintains automation without granting release privileges to unreviewed code.

## Common Misconceptions

- **"PRs come from employees, so they are trusted."** Internal accounts do not make every change approved code; least privilege is still required.
- **"It only runs tests, not deploy, so it is safe."** Tests, builds, and dependency installs can all execute arbitrary code.
- **"The token is masked in logs."** Masking does not stop a process from using the token or sending data over the network.
- **"The runner is a container, so it cannot affect the host."** Containers may be given overly broad sockets, mounts, or networks; evaluate the actual configuration.
- **"Artifacts created by CI are trusted."** Artifacts can be produced by PR code; origin and content must be verified.
- **"Only privileged workflows need protection."** PR workflows frequently execute untrusted code and need the strictest boundaries.
- **"Green required checks prove the pipeline is safe."** Checks reflect configured logic; the workflow itself and status-generation sources must be protected.

## Conclusion

Pull request code must be treated as untrusted input until it passes proper review and merge processes. Every build, dependency install, test, and analysis step can execute PR-controlled content. Run them with least privilege, isolated runners, no sensitive secrets, and no unnecessary internal network access. Actions such as commenting, publishing, signing, and deploying belong in separate privileged workflows that do not execute unverified PR scripts or artifacts. When tokens, triggers, runners, caches, artifacts, and status checks adhere to the same trust boundaries, pipelines can deliver continuous quality inspection without granting main-branch privileges to untrusted code.
