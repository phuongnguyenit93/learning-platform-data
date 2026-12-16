# Managing Untrusted Runners and Secrets on Pull Requests

A pull request (PR) can contain source code, tests, build scripts, pipeline configurations, and even dependencies altered by the contributor. When CI runs those contents, the runner executes code that is not fully trusted. If the job simultaneously has access to repository write tokens, API keys, cloud credentials, or shared runners, a small change in a PR can become an access vector to resources outside the testing scope.

This lesson falls within **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**: organizing and operating test runs, preparing environments, executing tests, collecting evidence, analyzing failures, and maintaining reproducible, traceable CI/CD. The goal is to design clear trust boundaries between PR code, runners, workflows, artifacts, and secrets so automated testing never inadvertently grants production permissions to unapproved code.

After this lesson, operators can:

- Identify which parts of a PR can execute code or influence the pipeline.
- Distinguish jobs handling untrusted code from jobs with access to sensitive resources.
- Select runners, tokens, and access permissions following least privilege.
- Separate PR testing from builds, signing, and deployments that use secrets.
- Protect artifacts, caches, logs, and inputs from being exploited to cross trust boundaries.
- Investigate and respond when runners or secrets show signs of compromise.

## 1. Identifying Trust Boundaries in CI

CI does more than run a test command. A job can read the repository, install dependencies, execute scripts from source, load actions or plugins, connect to services, write artifacts, and use platform-issued tokens. Each component can affect the next.

Components to evaluate:

| Component | Why It Must Be Treated as a Security Boundary |
| --- | --- |
| Code and configuration in PR | Contributors can modify source, tests, scripts, workflows, build configs, or dependencies. |
| Workflows and actions | Workflows determine which commands run, which runners are used, and what permissions are granted; third-party actions also execute code. |
| Runner | Code running inside a job can read files, environment variables, processes, and resources accessible to the runner account. |
| Tokens and secrets | Repository tokens, cloud credentials, signing keys, and API keys can unlock read, write, or deployment capabilities. |
| Artifacts and caches | Data written by one job may be downloaded by another; untrusted contents can alter outputs or execution flows. |
| Logs and reports | Outputs can accidentally expose tokens, user data, or infrastructure details. |
| Supporting services | Registries, package managers, container registries, cloud APIs, and test systems may receive connections or credentials from the runner. |

Do not assess trust solely by who opened the PR. Fork PRs, internal-branch PRs, dependency updates, and workflow changes can all introduce unvetted content. Even a familiar contributor might inadvertently include a dangerous script or compromised dependency.

A useful operational rule is: **any job that executes PR-controlled code must be treated as a job potentially controlled by the PR author**. From this rule, predetermine what that job can read, write, connect to, and how long it persists on the runner host.

## 2. Common Leak Paths

Secrets can be exposed directly or via an intermediate step:

- Test scripts read environment variables and print values to stdout, report files, or exceptions.
- Compromised dependencies or actions read tokens from the job's environment.
- A PR edits the workflow to add a step sending config files or environment variables to an external endpoint.
- Jobs running on self-hosted runners read workspaces, caches, temp files, or leftover credentials from prior jobs.
- Repository write tokens are abused to modify branches, create releases, or alter workflows.
- PR-produced artifacts are downloaded by a high-privilege job and then extracted, executed, or fed into a release pipeline.
- Shared caches are poisoned, causing trusted jobs to restore files or binaries created by untrusted jobs.
- PR metadata such as titles, branch names, comments, or filenames are interpolated directly into shell commands, causing command injection.

Plaintext string secrets are not the only sensitive assets. Cloud metadata endpoints, Docker sockets, credential helpers, CLI config files, session tokens, signing certificates, and internal network access can also allow a job to escape its testing purpose.

## 3. Classifying Workflow Events and Privilege Levels

CI platforms support multiple workflow trigger events. Understand the context in which each workflow runs, which code is checked out, which tokens are issued, and which secrets are accessible.

With GitHub Actions, use the following reference rules; map to equivalent mechanisms on other platforms:

| Context | Characteristics and Risks | Handling |
| --- | --- | --- |
| `pull_request` | Suitable for PR checks; fork PRs typically receive no repository secrets and have platform-restricted tokens. Same-repo PRs must still be treated as untrusted code. | Use isolated runners, minimum read-only token permissions, and no deployment or cloud secrets. |
| `push` to protected branch | Represents code reviewed and merged per organizational process. | Grant only permissions needed for build or release; enforce branch reviews and required checks. |
| `pull_request_target` | Workflow executes in the context of the target repository and may hold elevated permissions/secrets compared to standard PR workflows. | Avoid checking out or executing PR-controlled code, scripts, actions, or artifacts in high-privilege jobs. Use only for safely designed metadata tasks. |
| `workflow_run` | Subsequent workflow can run with target repository permissions and receive artifacts from the prior workflow. | Treat source artifacts as untrusted data; never execute contents or scripts from PR artifacts in a privileged context. |
| Tag/release/deployment | May access signing keys, registries, or cloud credentials. | Trigger only from protected refs, enforce environment approvals, and bind credential identities. |

Key caveat on `pull_request_target`: the workflow pulls its definition and permissions from the target branch. If that workflow checks out the PR commit and runs `npm test`, `make`, build scripts, or PR-modified actions, untrusted code executes in a privileged context. Simply renaming a job or adding a confirmation step does not make this boundary safe. When handling PR metadata, never check out PR code, never run scripts from the PR, and never download PR artifacts to execute them.

`workflow_run` also demands careful scrutiny. Artifacts from untrusted workflows may contain spoofed filenames, abnormal paths, scripts, or payloads crafted to exploit extraction and processing. If a privileged workflow must read an artifact, validate its origin, format, size, and paths; handle it strictly as raw data, never executing it or passing it into a shell.

## 4. Designing Runners for Untrusted Code

The runner is where PR code actually executes. Its permissions and persistence determine the blast radius if a job is compromised.

### Ephemeral Single-Use Runners

Prefer runners provisioned fresh for each job and destroyed upon completion. For self-managed infrastructure, spin up virtual machines or isolated environments from a clean base image containing no shared credentials, then destroy everything after one job. Resetting only the workspace directory is insufficient if background processes, filesystem changes, caches, containers, accounts, or disk state persist.

### Self-Hosted Runners

Self-hosted runners may be necessary for testing specialized hardware, internal networks, or custom systems, yet they should not accept untrusted PRs if they can reach internal corporate resources. PR code could read local files, access the Docker daemon, probe internal networks, leave background processes running, or tamper with the environment for the next job.

If PRs must run on self-managed infrastructure, enforce these minimum controls:

- Dedicated runner pool for untrusted workloads, separated from deployment runners and privileged internal runners.
- Ephemeral machines or VMs rebuilt from a clean standard image and destroyed after every job.
- Never mount host directories, the Docker socket, credential stores, or volumes containing sensitive data into the job.
- Unprivileged OS user accounts without administrative rights or access beyond test needs.
- Restrict network egress; allow only registries, test services, and required endpoints.
- Never share workspaces, caches, home directories, or daemons between untrusted and trusted jobs.
- Enforce CPU, memory, disk, runtime, and process-count limits to curb faulty or intentionally abusive jobs.
- Log operational telemetry and decommission runners upon detecting image drift or anomalous behavior.

Never place privileged runner labels where PRs can select them freely. Runner selection must be controlled by trusted workflows on protected branches; if a PR workflow can request an internal runner, a PR author can turn CI into an entryway into the corporate network.

### Containers Do Not Automatically Create Security Boundaries

Running jobs inside containers standardizes environments, yet containers share a kernel with the host and can be configured overly permissively. Avoid `privileged` mode, sensitive host directory mounts, Docker socket mounts, host PID/network namespaces, and write access to system paths. When risk is high, use VMs or stronger sandboxes rather than relying solely on standard containers.

## 5. Granting Tokens and Secrets Following Least Privilege

Routine PR validation jobs do not need deployment permissions. Default to zero secrets, granting only the read access needed to check out code or fetch dependencies.

Core principles:

1. **Never put deployment secrets into jobs running PR code.** Separate PR builds/tests from release or deployment jobs.
2. **Restrict token permissions.** Declare explicit permissions at workflow and job levels; enable write scopes only when justified and running in a trusted context.
3. **Use short-lived credentials.** Prefer short-TTL, narrowly scoped, revocable tokens; avoid long-lived shared static credentials.
4. **Separate secrets by environment.** Credentials for test, staging, and production must be distinct; test jobs must lack read access to production secrets.
5. **Never pass secrets via command lines or URLs.** Systems often record process arguments, command logs, or URLs in reports. Use platform-supported secret stores and injection mechanisms.
6. **Never print the full environment.** Avoid `env`, `printenv`, unnecessary debug traces, or logging request headers containing authorization tokens.
7. **Rotate and revoke.** When secret exposure is possible, revoke or rotate immediately per incident procedures; deleting a log line does not revoke a copied credential.

Log masking is only a secondary mitigation. Masking can miss encoded, split, transformed, or concatenated secrets. Prevent secrets from entering jobs and artifacts by design.

### Repository Tokens

In GitHub Actions, set default permissions to empty (`{}`) and grant `contents: read` to the PR validation job. Never grant `contents: write`, `pull-requests: write`, release permissions, or admin permissions unless genuinely required. Also inspect repository/organization default permission settings, as platform defaults affect effective privileges.

Illustrative PR validation workflow example:

```yaml
name: Pull request validation

on:
  pull_request:

permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      # Pin actions to a verified full commit SHA.
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Install dependencies
        run: npm ci
      - name: Run tests
        run: npm test
```

`<FULL_COMMIT_SHA>` is a placeholder to replace with a verified full commit SHA for the action before use. The sample workflow declares no secrets, grants no write permissions, and uses a platform-managed runner. In real repositories, also review default permissions, fork policies, artifact access, and runner configurations. Dependency installation and test scripts remain untrusted code, so the job must execute in an isolated environment.

### Credentials for Cloud and External Services

When cloud credentials are required, prefer workload identity federation such as OIDC to exchange for short-lived tokens rather than storing long-lived access keys. However, OIDC is not secure by default: jobs can request tokens whenever workflows and trust policies permit. Cloud-side trust constraints must validate repository, branch or tag, event, workflow, audience, and approved environment. Never allow fork PRs or untrusted refs to assume deployment roles.

## 6. Separating PR Testing from Privileged Work

A common pattern splits the pipeline into two domains:

- **PR domain:** checks out PR code, installs dependencies, runs linters/tests, and produces reports. Uses ephemeral runners, read-only tokens, no deployment secrets, and no access to production resources.
- **Trusted domain:** runs only after changes are reviewed and merged into a protected branch, or after a release is approved. Only this domain signs artifacts, publishes packages, or deploys, using environment-scoped permissions and credentials.

Illustrative flow:

```mermaid
flowchart TD
    A[Pull request] --> B[Secretless PR job]
    B --> C[Ephemeral runner, read-only token]
    C --> D[Lint and tests]
    D --> E[Required checks and reviews]
    E --> F[Merge to protected branch]
    F --> G[Build from trusted commit]
    G --> H[Environment approval]
    H --> I[Deploy job with short-lived credentials]
```

Never transfer outputs verbatim from the PR domain into the trusted domain and assume they are safe. If artifacts must be reused to save time, verify provenance and integrity, restrict formats, validate paths, and handle strictly as data. For release-affecting artifacts, rebuilding from the merged commit inside the trusted workflow is generally far more reliable.

Deployment jobs need explicit run conditions—such as triggering only on pushes to protected main branches or protected release tags. Production environment configurations should require independent reviewers, restrict deployable branches, and preserve audit logs. Never allow a PR to modify conditions to grant itself secrets or deployment permissions.

## 7. Protecting Workflows Against Injection and Unapproved Edits

PR contents and event metadata are untrusted inputs. Never interpolate PR titles, branch names, comments, filenames, or user-controlled values directly into shell commands.

Unsafe example:

```yaml
- name: Show pull request title
  run: echo "${{ github.event.pull_request.title }}"
```

If the title contains shell syntax, direct interpolation can alter the executed command. A safer approach passes the value via an environment variable with proper shell quoting:

```yaml
- name: Show pull request title
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
```

Environment variables prevent direct interpolation into shell script text, yet you still must sanitize contextually when passing data into SQL, HTML, expressions, file paths, or external tools. Never use `eval` or string concatenation to construct commands from PR metadata.

Additional workflow safeguards:

- Require reviews on changes to `.github/workflows/`, build scripts, dependency manifests, and runner configs via CODEOWNERS or equivalent policies.
- Protect main branches, require independent reviews and required checks; block force pushes or unauthorized rule bypasses.
- Pin third-party actions to full commit SHAs; vet publishers, requested permissions, and version changes.
- Lock dependency versions, validate lockfiles and package sources; restrict install scripts from untrusted origins.
- Never fetch and execute scripts from dynamic URLs inside high-privilege jobs.
- Prevent PRs from editing configs to route jobs onto privileged runners or expand permissions.

## 8. Protecting Artifacts, Caches, and Logs

### Artifacts

Artifacts produced by PRs must be treated as untrusted content even when CI passes. Before another job consumes an artifact:

- Verify `run_id`, repository, commit, and originating workflow.
- Validate file types, sizes, names, and paths; prevent path traversal or writes outside the target directory during extraction.
- Never execute scripts, binaries, plugins, or macros from PR artifacts inside privileged jobs.
- Never ship PR artifacts as release packages without rebuilding and verifying inside the trusted domain.
- Enforce retention limits and download permissions; never include secrets or user data in artifacts.

### Caches

Caches speed up builds but also serve as data channels across runs. Scope cache keys and access boundaries by trust level, branch, and platform. Never allow untrusted jobs to write to caches that deployment or release jobs trust and restore. Never store `.env` files, credentials, home directories, tokens, CLI configs, or sensitive data in caches.

Cache keys should bind to lockfiles, runtime versions, OS, and appropriate workflow scope. If cache poisoning is suspected, invalidate or purge affected caches per procedure and rebuild from verified sources.

### Logs and Reports

Logs should capture enough detail to reproduce failures without recording credentials. Avoid enabling global debug mode without assessing impact; filter authorization headers, cookies, sensitive query strings, and user data. Screenshots, videos, traces, and reports also require appropriate access controls and retention windows. Before attaching evidence to defects, check whether contents contain secrets, personal info, or production data.

## 9. Operational Process and Periodic Reviews

An implementation workflow can begin with the following steps:

1. **Inventory resources.** List workflows, trigger events, runner pools, tokens, secrets, artifacts, caches, and endpoints accessible to each job.
2. **Classify jobs.** Label PR-executing jobs as untrusted; separate them from post-merge, signing, release, or deployment jobs.
3. **Establish least privilege.** Default to zero secrets and zero write permissions; grant additional access only to specific trusted jobs.
4. **Isolate runners.** Use ephemeral single-use runners for PRs; never share hosts, caches, or credentials with privileged jobs.
5. **Audit workflows and actions.** Inspect triggers, checked-out refs, third-party actions, shell expressions, and any external fetch-and-execute steps.
6. **Secure artifact flows.** Verify provenance, inspect contents, and prevent PR artifacts from executing in high-privilege jobs.
7. **Test boundaries.** Use simulated PRs with malformed inputs to confirm jobs cannot read secrets, write to the repository, or reach internal runners.
8. **Monitor and review.** Periodically audit effective permissions, runner reuse, secret lifetimes, workflow edits, and access logs.

Operational metrics to track include PR jobs running on self-hosted runners, jobs holding secrets or write permissions, runners not destroyed post-job, secrets detected in logs/artifacts, actions not pinned to SHAs, and caches shared between trusted and untrusted jobs. Every alert needs an owner, priority, and remediation SLA.

## 10. Responding to Suspected Runner or Secret Compromise

When secrets appear in logs, jobs exhibit anomalous behavior, or a runner shows signs of compromise, trigger organizational security incident response:

1. Halt or isolate affected jobs/runners; prevent the runner from picking up new jobs.
2. Revoke or rotate potentially accessed tokens, API keys, cloud credentials, and signing material. Prioritize credentials with write or production access.
3. Preserve logs and forensic evidence per security team guidance; do not continue sharing secrets in tickets or chats.
4. Determine blast radius: which repositories, workflows, runners, artifacts, caches, packages, cloud accounts, and environments may be impacted.
5. Audit for unexpected changes across branches, releases, workflows, runner images, accounts, and audit logs.
6. Rebuild runners from clean images, invalidate suspicious caches/artifacts, and verify CI security before re-enabling.
7. Document root cause, exposure window, revoked credentials, and preventive actions.

Never merely delete a secret from logs or patch a workflow and keep running. Credentials printed in output may already be copied; evaluate and revoke across everything they could access. Until a runner is confirmed clean, never reuse it for trusted jobs.

## 11. Pre-Enablement Checklist for Pull Request CI

- [ ] All PR-controlled code, tests, scripts, and dependencies are treated as untrusted.
- [ ] PR jobs execute on ephemeral or dedicated isolated runners.
- [ ] PR jobs receive no deployment secrets, signing keys, or production credentials.
- [ ] Repository tokens have minimum permissions, typically read-only for needed contents.
- [ ] No `pull_request_target` or `workflow_run` flow executes PR-controlled code or artifacts in a privileged context.
- [ ] PR runners have no access to Docker sockets, host volumes, internal networks, or other jobs' credentials.
- [ ] Workflows never interpolate PR metadata directly into shell commands.
- [ ] Third-party actions are vetted and pinned to full commit SHAs.
- [ ] Artifacts and caches are segregated by trust level, origin-verified, and free of secrets.
- [ ] Logs, reports, screenshots, and traces are inspected before sharing.
- [ ] Workflow and runner changes require appropriate reviews; release branches are protected.
- [ ] Procedures exist to revoke secrets, isolate runners, and investigate incidents.

When runners, workflows, and credentials are designed around trust boundaries, CI can validate PRs frequently without handing deployment privileges to unapproved code. Keeping test results, artifacts, and evidence isolated per run also supports debugging and reproducibility without weakening pipeline security.