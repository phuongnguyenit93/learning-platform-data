# Protecting Pipelines and Runners Against Pull Requests from Untrusted Sources in Bitbucket Cloud

> **Chapter:** Security  
> **Module:** `COLLABORATION_BITBUCKET` — learn how to organize development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; apply merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to govern code changes and team releases.  
> **Scope:** Protecting **Bitbucket Cloud Pipelines**, Atlassian-managed runners, and **self-hosted runners** when validating code from untrusted pull requests (PRs); protecting credentials, networks, artifacts, caches, CI configuration, merge permissions, and deployment permissions. Workspace names, repositories, labels, environments, and paths in examples are fictional. Never perform real attacks or expose secrets during exercises.

A team allows developers to submit bug-fix PRs to `commerce-team/payment-api`. Meanwhile, one of the team's self-hosted runners has network access to an internal data store and holds a Staging deploy token. A PR can modify `package.json`, `Dockerfile`, `bitbucket-pipelines.yml`, and test files. If the team immediately executes PR scripts on that runner, **the PR author can directly influence the commands the runner executes** before the PR is approved. An attacker does not need merge permissions to do this; they only need a CI path allowing their code to run inside an overly privileged environment.

The solution is designing a clear **trust boundary**: unapproved code verification must run on **isolated, low-privilege resources without sensitive secrets**; privileged builds and deployments must run only in **protected, approved workflows with verified release identities**.

**Core principle:** *A PR is untrusted input; test code, dependency install scripts, Dockerfiles, and even the CI YAML inside a PR are untrusted inputs.* Secured variables, manual triggers, or containers do not turn untrusted input into safe code.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **same-repository** PRs, **fork** PRs, protected branches, and release workflows by trust level.
2. Explain `pipelines.pull-requests` behavior in Bitbucket Cloud, including the fact that **PRs from forks do not automatically trigger** this pipeline type per current docs.
3. Understand why same-repo PRs can still execute unreviewed code or pipeline YAML.
4. Draw trust boundaries across Bitbucket Cloud, CI scripts, cloud-hosted runners, self-hosted runners, secret stores, and internal infrastructure.
5. Identify risks from `npm install`/`npm ci`, package lifecycle scripts, test commands, Docker builds, Git hooks, build tools, and dependencies.
6. Contrast isolation across **Cloud Linux Docker**, **self-hosted Linux Docker**, **Linux Shell**, **Windows**, and **macOS** runners.
7. Explain why runner labels and repository/workspace permissions are not code sandboxes.
8. Configure PR pipelines to run low-privilege checks with no `deployment`, no OIDC cloud roles, and no sensitive self-hosted runners.
9. Design protected post-merge flows: build/release artifacts with provenance, staging/production gates, and dedicated runners.
10. Govern scoped API tokens, SSH keys, deployment variables, secured variables, and OIDC trust policies.
11. Understand **cache poisoning**, **artifact poisoning**, mutable images/tags, and post-review script modifications.
12. Combine branch permissions, merge checks, PR reviews, and deployment permissions for their proper purposes.
13. Plan how to handle fork PRs across Bitbucket or Jenkins/Bamboo without accidentally exposing secrets.
14. Test a secure CI policy in a sandbox repository and write an incident runbook for suspected runner/secret compromise.

**Prerequisites:** Familiarity with Git/PRs, `bitbucket-pipelines.yml` structure, and viewing Pipelines and Runner Settings. Making configuration changes requires appropriate permissions; test only on team-authorized sandbox repositories, runners, and dummy credentials. This lesson does not assume the organization has Premium.

## 2. The Concept of "Untrusted" in CI

**Untrusted** does not claim the PR author is malicious. It means **the code has not yet passed sufficient controls to be granted system privileges**.

Potentially untrusted sources:

- A PR from someone outside the organization.
- A PR from a repository fork.
- A PR from a contributor with Write access that has not yet been reviewed.
- A newly added dependency from a public package registry.
- An unvetted Dockerfile or base image.
- A Git submodule, plugin, build tool, or script fetched by the repository.
- Job input files such as scanner configurations or PR comment contents.
- A pipeline triggered via a webhook from an external integration.

Trust increases progressively through review, testing, approval, and artifact publishing, yet **never becomes absolute**. Even a protected branch can still harbor bugs or malicious dependencies.

### 2.1. Proposed Trust Zones

| Zone | Code Source | Execution Infrastructure | Allowed Secrets/Network |
| --- | --- | --- | --- |
| **Zone A — PR verification** | PR code, including unreviewed | Cloud-hosted Linux Docker or strictly isolated dedicated runner | No production secrets, no access to sensitive internal networks |
| **Zone B — Protected CI** | Policy-compliant merged code | Hosted or tightly controlled runner | Only required build/test credentials |
| **Zone C — Release packaging** | Protected commits and verified artifacts | Dedicated runner | Restricted registry publish rights |
| **Zone D — Staging** | Accepted artifact | Dedicated runner/deployment identity | Staging-only permissions |
| **Zone E — Production** | Authorized release artifact | Isolated runner/identity | Minimal, monitored production permissions |

This is a **design model**, not an automatic configuration created by Bitbucket.

### 2.2. Distinguishing Three Types of Trust

- **Submitter trust:** is the account/contributor verified and what permissions do they hold?
- **Code trust:** have the diff, dependencies, and scripts been reviewed, tested, and scanned?
- **Environment trust:** which secrets, networks, files, and permissions does the runner hold?

An employee with Write access can still accidentally introduce a dangerous dependency. **Git permissions do not automatically make code running in CI safe.**

## 3. PR Path Model and Where Code Executes

```text
Contributors / dependencies
         │
         ▼
  Source branch or fork
         │
         ▼
  Pull request into main
         │
         ├──────► Code review / branch policy / approvals
         │
         └──────► CI validation
                      │
          ┌───────────┴───────────────────┐
          ▼                               ▼
  Low-trust PR runner            High-trust internal runner
  - no prod credentials          - registry/deployment credentials
  - no private network           - private network
  - isolated workspace           - privileged tooling
          │                               ▲
          │                               │
          └──── only after policy met ────┘
                         │
                         ▼
                  Protected branch
                         │
                         ▼
              Trusted build / package
                         │
                         ▼
                Approved deployment
```

Promotion from PR to high-privilege runners **must not** be decided solely by branch names or labels. It requires combining branch protection, reviews, pipeline permissions, environment gates, IAM, and runner controls.

### 3.1. Do Not Treat a "Green CI Job" as the Only Signal

A PR can:

- Alter unit tests so they no longer check critical conditions.
- Remove a scanner from YAML.
- Modify package install scripts.
- Add build steps downloading binaries from the Internet.
- Fabricate output to pass checks.
- Tamper with the runner while still returning exit code `0`.

Therefore, CI outcomes must be paired with **diff reviews, CI config reviews, artifact provenance, and merge policies**.

## 4. Two Types of PRs: Same-Repo and From a Fork

### 4.1. Same-Repository PR

Example:

```text
Repository: commerce-team/payment-api
source branch: feature/new-checkout
target branch: main
```

Per **Pipeline start conditions** docs, `pipelines.pull-requests` triggers when matching PRs are created or updated. Bitbucket **merges the destination branch into the working branch to validate** before running; if a merge conflict prevents it, the pipeline stops.

Code from the source branch can modify:

- `bitbucket-pipelines.yml`.
- `package.json`/lockfiles.
- Scripts invoked by CI.
- Dockerfiles.
- Test files and test configurations.
- Artifacts produced by CI.

**Key takeaway:** anyone with push rights to the source branch can trigger pipelines running new edits **before the branch is merged**. Never grant sensitive secrets or special privileges to all PRs merely because they come from the same repository.

### 4.2. Fork PR

Example:

```text
Fork: contributor/payment-api
Target: commerce-team/payment-api
```

Bitbucket Cloud `Pipeline start conditions` documentation explicitly states:

> Pull requests from a forked repository don't trigger the pipeline.

Meaning **`pull-requests` Pipelines in the target repository do not automatically run for PRs originating from a fork** per currently documented behavior. This is a default boundary/limitation, **not a guarantee that fork code will never execute**.

Fork code can still execute if:

- An administrator manually checks out fork code into another workflow.
- Jenkins/Bamboo or external CI enables fork PR discovery.
- A custom/manual/API workflow is configured to build source code.
- Someone copies a patch and runs it on a privileged machine/runner.
- Product or organizational automation changes in the future.

Never base security architecture solely on "fork PRs don't auto-trigger."

### 4.3. Changes to Cross-Workspace Forks

Atlassian announced changes regarding forks across workspaces in 2026. Because PR creation rights and fork relationships can vary by workspace scope, check **current product behavior** and repository origins before deploying workflows. The security rule remains unchanged: **evaluate source code trust rather than relying on whether a Fork button exists.**

### 4.4. Scenario Comparison Table

| Case | Auto PR Pipeline? | Primary Risk | Recommended Decision |
| --- | --- | --- | --- |
| PR from same-repo source branch | Can run under `pull-requests` | PR alters scripts/YAML and runs in CI context | Low-privilege CI only, no prod secrets |
| PR from a fork | Does not auto-trigger `pull-requests` per docs | External/manual jobs may fetch fork code | Run only on isolated infrastructure |
| Direct push to `main` | `branches.main` if configured | Unprotected push/bypass permissions | Branch restrictions + review |
| Manual pipeline on source branch | Depends on triggerer's rights | Runs unreviewed YAML or code | Never use production permissions |
| External CI discovers forks | Depends on Jenkins/Bamboo config | PR scripts may access CI credentials | Isolated PR jobs, zero secrets |
| Release from protected tag | `tags`/custom pipeline | Tags or artifacts alterable if policy weak | Protected source + immutable digest + IAM |

## 5. Distinguishing Events, Triggers, and Execution Rights

`bitbucket-pipelines.yml` supports multiple triggers:

- `default`: runs on pushes when no specific rule matches.
- `branches`: runs on pushes to matching branches.
- `pull-requests`: runs on matching PR source branches.
- `tags`: runs on Git tags.
- `custom`: runs manually, on schedule, via API, or supported orchestration.

**A trigger is not an authorization boundary.** A `custom` pipeline can still be triggered by an authorized user even when the source branch lacks review; `branches: main` still needs branch permissions to prevent direct-push bypasses.

### 5.1. The Same Commit Can Trigger Multiple Pipelines

Atlassian notes `pull-requests` runs **in addition to** `branches`/`default` if matching conditions overlap. For example, pushing to a source branch with an open PR can trigger both a branch build and a PR build.

If a branch/default pipeline holds secrets or uses a trusted runner while the PR pipeline does not, audit **both trigger paths**. Do not lock down `pull-requests` while forgetting `default` runs on the very same PR branch.

### 5.2. `[skip ci]` Is Not Approval to Merge

Commit messages can include `[skip ci]` or `[ci skip]` to bypass supported triggers. When merge policy requires CI checks, reviewers must confirm builds actually ran and passed on the **latest commit**, never accepting a green status from an earlier commit.

### 5.3. YAML and Build Files Editable in PRs

Files demanding scrutiny:

```text
bitbucket-pipelines.yml
scripts/ci.sh
scripts/deploy.sh
Dockerfile
package.json
pnpm-lock.yaml
yarn.lock
gradle files
pom.xml
.github or other CI metadata
```

These files determine **which commands run**, **where they run**, and **which credentials they receive**. Never treat a one-line YAML diff as lower risk than hundreds of lines of application code.

## 6. Analyzing the CI Attack Surface

| PR Input | Behavior Affected | Risk if CI Is Over-Privileged | Defense |
| --- | --- | --- | --- |
| `bitbucket-pipelines.yml` | Selects scripts/image/`runs-on`/`oidc` | Redirects job to sensitive runner/credentials | Review YAML, separate trust zones, restrict permissions |
| `package.json` | `preinstall`/`postinstall`/test scripts | Script executes with env secrets | No secrets in PR jobs, pin dependencies |
| Dockerfile | `RUN` commands, base image | Abuses privileged Docker host | Build isolated, pin images |
| Shell scripts | Any command in job | Writes host files, makes network calls | Limited OS user, isolated runner |
| Dependency lockfiles | Versions/URLs/transitive deps | Supply-chain compromise | Lockfile review, registry policy |
| Test fixtures | Parser inputs/file processing | Resource exhaustion/exploits | Timeouts, memory limits |
| PR metadata | Branch name/PR title/comment | Injection when CI interpolates into shell/URLs | Quoting, validation, no `eval` |
| Build artifacts | Binaries/reports used downstream | Poisons release or scanner | Provenance, checksums, rebuild in trusted zone |
| Cache | Dependency/build directories | Executes tampered cached code | Separate cache trust boundaries |
| Webhook payload | External event fields | Job trigger/trust confusion | Signature verification, allowlist |
| Runner labels | Runner selection | PR runs on internal host | Prevent PRs from routing to trusted labels |

**Malicious scripts do not always look obvious in diffs:** they can be invoked indirectly via `npm test`, Maven plugins, Makefiles, or build tooling.

## 7. Secrets in Pipelines: Secured Variables Are Not a Sandbox

Bitbucket Cloud supports variables across tiers:

```text
Pipeline variable
      >
Deployment variable
      >
Repository variable
      >
Workspace variable
```

Per **Variables and secrets** docs, `Secured` encrypts/hides values in the UI and masks certain forms of the secret in logs. It **does not stop a running script from using an injected credential**.

### 7.1. What Happens When PR Code Receives a Secret

```text
Unreviewed PR script
       │
       ▼
Pipeline process has API_TOKEN in environment
       │
       ├── Legitimate use: publish, download, deploy
       └── Unauthorized use: access resources beyond PR's purpose
```

Even if logs hide the token string, the running process holds full power to execute anything that token permits.

### 7.2. Three Common Mistakes

1. **"The variable is marked Secured, so the PR cannot steal it."** False: log masking does not isolate the value from executing scripts.
2. **"We don't `echo` the token in YAML, so it's safe."** Insufficient: code inside dependencies or test scripts can still read and use it.
3. **"The token only lives for a few minutes, so there's no risk."** Short-lived tokens still cause damage while valid if overly privileged.

### 7.3. Secret Policy by Trust Zone

| Zone | Credentials Granted |
| --- | --- |
| PR untrusted | Zero deployment, registry publish, or cloud IAM secrets |
| Protected CI | Read-only artifacts or test registry only when truly required |
| Release build | Publish token scoped strictly to specific package/repository |
| Staging | Staging-only service account / OIDC role |
| Production | Production-only identity behind approval gates and tight IAM |

**Never store production credentials in workspace variables** if they can be injected into unrelated jobs or repos. Use deployment-specific variables or controlled secret management, and still restrict which flows can reach deployment environments.

## 8. Data Exfiltration Happens Outside Logs Too

Exfiltration paths to evaluate:

- Outbound HTTP requests.
- Build artifacts and test reports.
- Cache uploads and shared variables.
- Docker image layers, build history, and build args.
- Process environments or `.npmrc`, `.pypirc`, `.m2/settings.xml` files.
- CI service/container logs.
- PR comments or commit statuses posted by bots.
- Package registry uploads or external endpoints.
- Self-hosted machine disks, home directories, and cloud metadata endpoints.

**Masking protects only part of log output**, not arbitrary outbound traffic. The strongest defense is **never injecting secrets into untrusted steps**, reinforced by network and filesystem restrictions.

### 8.1. Secrets Inside Artifacts

A PR job generating test reports could accidentally include `.env` or sensitive configs via broad `artifacts: - ...` globs. Never upload the entire project directory if it could hold tokens or private data.

Save only necessary files; use path allowlists, inspect contents, configure short retention, and scrub secrets.

### 8.2. Secret Scopes to Audit

- Workspace variables can span multiple repositories.
- Repository variables in a PR repo may expose more than intended.
- Deployment variables belong strictly to steps/stages tagged with matching environments.
- Pipeline variables outrank lower tiers; prevent runtime user inputs from overriding deployment targets unchecked.
- OIDC tokens can be minted if steps enable it and cloud trust allows; never view OIDC as "no secret" if the role holds broad rights.

## 9. Runners Are Critical Trust Boundaries

Bitbucket Pipelines offers two main execution models:

- **Cloud-hosted runner:** Atlassian manages ephemeral infrastructure per step.
- **Self-hosted runner:** the organization runs the host/VM/agent and allocates jobs to it.

A self-hosted runner may hold network routes to internal Git servers, databases, registries, or Kubernetes clusters. Running PR code on that runner places untrusted execution **much closer to sensitive assets** than cloud-hosted CI without private routes.

### 9.1. Runner Type Comparison Table

| Type | Where Steps Run | Isolation | Policy for Untrusted PRs |
| --- | --- | --- | --- |
| Cloud Linux Docker | Docker container on Atlassian infrastructure | Container and resource controls per product | Preferred for low-privilege checks |
| Self-hosted Linux Docker | Container on self-managed Docker host | Partial container isolation; org manages host | Only if dedicated runner, zero secrets/private net |
| Self-hosted Linux Shell | Bash directly on Linux host | No per-step Docker container isolation | **Never share with sensitive hosts** |
| Self-hosted Windows | PowerShell directly on Windows host | Host shell | Dedicated isolated machine/VM if unavoidable |
| Self-hosted macOS | Bash directly on Mac host | Host shell | Dedicated host/VM without sensitive signing keys |
| Self-hosted ARM64 Linux Docker | Container on ARM64 host | Depends on supported runner/runtime | Only when architecture required and isolation verified |

**Do not conclude Cloud-hosted is "100% immune."** Running code still has outbound network egress, fetches dependencies, and can abuse any secret injected into that step. Cloud-hosted reduces internal network exposure and host-cleanup burden.

### 9.2. Never Mix All Workloads on One Host

A host running both PR lint jobs and production signing/deployments can accumulate lingering files, processes, or credentials. Even without direct env tokens, host volumes or network paths may allow unintended access.

**Separate runners by security trust boundary, not merely by build language.**

## 10. Self-Hosted Linux Shell, Windows, and macOS: Persistent State Risks

Atlassian explicitly notes that shell-based runners execute scripts **directly on the host** without default Docker isolation, and cleaning the build directory does not remove all side effects.

Examples of persistent side effects:

- Installing packages into system-wide paths.
- Modifying user/home files, `PATH`, or shell profiles.
- Spawning background processes or scheduled jobs.
- Altering file permissions outside the build directory.
- Modifying system services or toolchain configs.
- Writing token files or generated credentials to disk.
- Poisoning caches or home directories for subsequent jobs.

### 10.1. Why Cleaning Only the Working Directory Falls Short

```text
Job A: unreviewed PR
      │
      ├── Build directory (runner tries to clean)
      └── System/user locations (may persist)
                         │
                         ▼
Job B: trusted release
      │
      └── May be affected by state left outside build directory
```

This is **cross-job contamination risk**. Use dedicated machines/VMs or accounts and **re-image/restore clean environments** before trusted releases.

### 10.2. Baseline Host Defenses

- Never run unreviewed PRs on shell runners with production access.
- Run under a minimal-privilege OS account; avoid admin/root unless strictly required.
- Isolate machines/VMs at the network and data layers.
- Monitor host integrity and process/network activity.
- Lock down filesystem permissions and credential stores.
- Never store SSH private keys or signing keys on shared runners.
- Keep runner agents, OSes, Git, Java, PowerShell, and Xcode patched to supported versions.
- Rebuild hosts from trusted images on any sign of contamination.

### 10.3. Do Not Treat PowerShell Execution Policy as a Sandbox

Windows runners execute generated PowerShell scripts per host policy. Setting `RemoteSigned` or similar modes only governs how PowerShell checks script signing; it **does not replace sandboxing, RBAC, or antivirus**. Never broadly disable execution policies just to execute untrusted PR code.

## 11. Self-Hosted Linux Docker: Bounded Isolation

Linux Docker runners are generally preferable to shell hosts for container/toolchain workloads. Still, the organization manages the Docker daemon and underlying host.

### 11.1. Critical Warnings

- Access to the Docker socket effectively grants high control over the host.
- Privileged containers, host mounts, and Docker-in-Docker require strict risk review.
- Containers may still reach internal host networks.
- Unverified base images or dependencies can execute malicious code.
- A runner shared across multiple repositories lets workloads of differing trust share infrastructure.

**Do not automatically allow PRs onto a Linux Docker runner simply because it uses Docker.** Use it only when the host sits in an isolated zone, outbound network egress is restricted, sensitive secrets/volumes are absent, and cleanup plans exist.

### 11.2. Recommended Docker Host Controls

| Area | Defense |
| --- | --- |
| Docker daemon | Never mount the socket into untrusted containers; restrict user/permissions |
| Images | Pin digests where feasible, scan for vulnerabilities, pull from approved sources |
| Network | Block private production subnets and cloud metadata endpoints |
| Volumes | Never mount host secrets or service configs |
| Filesystem | Ephemeral working storage, cleanup, and disk quotas |
| Logs | Never capture tokens or raw credential configs |
| Runner agent | Patch regularly; isolate registration tokens |
| Scheduling | Dedicate runners per trust zone and repository scope |

Docker isolation lowers some risks, without eliminating container escapes or misconfigurations.

## 12. Runner Labels: A Scheduling Tool, Not a Security Control

Steps select self-hosted runners using `runs-on`, for example:

```yaml
- step:
    name: Internal build
    runs-on:
      - self.hosted
      - linux
      - ci.internal
    script:
      - echo "Run on internal Linux Docker runner"
```

All requested labels must match an available runner. **The label `ci.internal` is not an authorization policy**; it does not check whether code was reviewed.

### 12.1. A PR Editing YAML Can Redirect Execution

```text
PR author edits bitbucket-pipelines.yml
  │
  └── changes runs-on labels
             │
             ▼
  Scheduler may select a matching runner if allowed by scope/settings
```

Never rely on "developers promising not to change labels." Defenses must live **outside the PR's edit scope**:

- Register sensitive runners only in the matching repo/zone scope.
- Repositories accepting untrusted PRs must not have access to runners with prod connectivity.
- Host networking and IAM must prevent PRs from reaching production.
- CI configs and security-sensitive scripts require review.
- Production credentials belong exclusively inside protected deployment workflows.

### 12.2. Repository Runners vs. Workspace Runners

- **Repository runner:** available only to the linked repo per permissions and labels.
- **Workspace runner:** can serve multiple repositories across the workspace as configured.

A workspace runner with strong internal network access creates broad risk if multiple repos with varying contributor bases can route jobs to it. Before sharing, audit all repos and branches authorized to schedule onto that runner.

### 12.3. Example of Two Trust Zones

```text
Runner group pr.sandbox
  - isolated network
  - no deployment tokens
  - low-privileged CI identity
  - temporary working environment

Runner group release.trusted
  - protected repo only
  - controlled registry access
  - deployment credentials bounded to environments
  - reviewed build configuration
```

For untrusted PRs, the safest choice is usually **omitting self-hosted `runs-on`** and using low-privilege cloud-hosted steps.

## 13. Secrets on Runner Hosts: Three Storage Locations to Distinguish

| Location | Example | Risk |
| --- | --- | --- |
| Bitbucket secured variables | `STAGING_TOKEN` | Any script in a step granted the variable can use it |
| Runner host/OS user profile | `~/.ssh`, credential helpers | Persistent state readable across jobs |
| Cloud metadata / network services | Instance role, metadata credentials | Processes with network access can acquire privileges outside YAML |

Simply removing secured variables from PR jobs **is not enough** if the runner host keeps credentials on disk or attaches a privileged instance role.

### 13.1. Restrict Access at the Cloud/Registry Layer Too

Even a compromised trusted runner should never hold full cloud-account admin rights. Enforce:

- IAM roles scoped strictly to specific resources/environments.
- Short-lived credentials wherever possible.
- Registry tokens restricted to publishing specific namespaces/packages.
- Network policies constraining targets.
- Audit logs for sensitive operations.
- Separate identities across Test, Staging, and Production.

### 13.2. Do Not Use "Are Secrets Present?" as the Only Check

A PR pipeline lacking production tokens can still read sensitive data if its host can reach unauthenticated internal services. Secure both **network connectivity and machine identity**, not just environment variables.

## 14. Sample YAML Config: Low-Privilege PR Verification

The example below assumes the sandbox repository contains `README.md`. `pull-requests` specifies no `deployment`, `runs-on`, `oidc`, or credentials:

```yaml
image: alpine:3.20

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR verification - low trust sandbox
          max-time: 10
          script:
            - echo "Review code from a pull request only"
            - echo "Commit $BITBUCKET_COMMIT"
            - test -f README.md
            - echo "No secrets, no deployment, no private runner"

  branches:
    main:
      - step:
          name: Protected-branch validation example
          max-time: 10
          script:
            - echo "Protected branch checks belong here"
            - test -f README.md

  custom:
    approved-release-simulation:
      - step:
          name: Verify protected release intent
          script:
            - echo "Review source and artifact before deployment"
      - step:
          name: Manual staging simulation
          trigger: manual
          deployment: staging
          script:
            - echo "Sandbox only; no real deployment"
```

**Mandatory preconditions before copying:**

1. `main` must be guarded by branch permissions and review policy.
2. Workspace/repository **must not inject sensitive secrets into PR contexts**; the YAML sample alone cannot disable pre-existing variables.
3. Every PR job executes solely in a genuinely low-privilege environment.
4. `staging` must exist as a matching deployment environment to run the simulated custom pipeline.
5. The manual trigger follows an automated step rather than acting as the first step.
6. Scripts only run `echo`/`test`, performing zero real deployments.
7. If the repo uses a different branch name or lacks `README.md`, adjust for your sandbox.

### 14.1. Why Omit `runs-on` in the PR Step?

Without self-hosted `runs-on`, the job uses standard cloud-hosted infrastructure per configuration/entitlement. This avoids accidentally targeting internal runners, **provided no other sensitive credentials or access paths are exposed to the job**.

### 14.2. Why Omit `deployment: test` on PRs?

`deployment` injects matching deployment variables and records activity on the Deployments dashboard. Pure lint/unit-test PR steps do not need deployment identities. A real test environment can be used for controlled code, provided it has its own trust boundary and is strictly isolated from production.

### 14.3. Do Fork PRs Run This YAML?

Per current documentation, **Pipelines do not auto-trigger** under `pull-requests` for fork PRs. If the team tests fork code with external CI, run it in a dedicated low-privilege infrastructure/trust zone rather than granting target-repo privileges.

## 15. Node.js Example: Test Code Can Execute PR Scripts

In a Node.js repository, a practical PR pipeline often needs:

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Untrusted PR - Node checks
          max-time: 15
          script:
            - npm ci
            - npm run lint --if-present
            - npm test --if-present
```

**Assumptions:** the repository has a valid `package.json` and lockfile; `npm ci` installs dependencies, and scripts inside `package.json`/dependencies execute. Without a real `test` script, `--if-present` lets the step turn green even when **no tests ran**.

### 15.1. Key Reminders About `npm ci`

- `npm ci` honors the lockfile, yet **does not prove packages are benign**.
- Package lifecycle scripts can execute during installation.
- `npm test` runs scripts directly from the **PR's source branch**.
- A newly added dependency can bundle native binaries or unvetted code.
- `npm run lint --if-present` does not require a lint script to exist.

**Switching blindly to `npm ci --ignore-scripts` is not a full fix.** Depending on the project, it may break legitimate builds or only skip install-time hooks while test/build scripts still run PR code. The true safeguard is **running in a secret-free sandbox without internal network access**.

### 15.2. When to Use `--ignore-scripts`

Use it in dedicated jobs checking dependency metadata or when the project supports skipping lifecycle hooks. Example:

```bash
npm ci --ignore-scripts
npm audit --omit=dev
```

Verify lockfile behavior, package manager flags, network egress, and output handling. `npm audit` contacts registries and does not replace code inspection; a build without tests is still insufficient for merging.

### 15.3. Maven, Gradle, and Python Carry Similar Risks

- Maven plugins and lifecycle goals execute code.
- Gradle build scripts and plugins are executable code.
- Python build backends and setup hooks can run during builds/installs.
- Makefiles, CMake, and shell helpers carry identical execution power.

Never rely on assuming one language ecosystem is "low risk." Secure the environment before running any project build tool.

## 16. Docker Builds and Image/Host Risks

A PR Dockerfile contains `RUN` instructions. `docker build` executes those commands inside build containers, pulling base images, OS packages, and external scripts.

### 16.1. Safer Options

- Run PR builds on isolated infrastructure without Docker sockets or sensitive host volumes.
- Never grant registry publish tokens or cloud deploy credentials.
- Never enable `--privileged` or mount host secrets merely for convenience.
- Pin base image digests and run vulnerability scans where appropriate.
- Restrict BuildKit secrets strictly to trusted workflows under policy and keep them out of artifacts.
- Never let PRs push images into shared production registry namespaces.
- Use temporary tags/namespaces with cleanup if PRs require preview images.

### 16.2. Distinguishing Two Docker Contexts

| Concept | Role | Risk |
| --- | --- | --- |
| Step running inside a Docker container | How CI isolates step execution | Still holds network/secrets; not an absolute sandbox |
| Step using Docker daemon to build images | Creates containers and build contexts | Docker socket/privileges can compromise the host |

Even a Cloud Docker step can act dangerously if granted excessive credentials. A self-hosted Docker step additionally requires guarding the Docker daemon and host network.

## 17. Cache Poisoning Between PRs and Trusted Builds

**Caches** exist for speed, not as unconditionally trusted data sources.

Example:

```text
PR job downloads dependencies
       │
       ▼
Cache stores build/compiled files
       │
       ▼
Trusted branch job restores same cache
       │
       ▼
Trusted job may consume unreviewed contents
```

If a cache is writable by PRs and reused by trusted releases, teams must evaluate **cache poisoning** risk. Exact cache-sharing boundaries depend on the CI engine, cache keys, repo/runner scope, and runtime; never assume caches are either always global or always strictly isolated.

### 17.1. Cache Rules

1. Never store tokens or credential files inside cached paths.
2. Never treat a restored cache directory as verified release output.
3. Key caches on lockfiles/runtimes and segregate across trust levels where architecture allows.
4. Never share caches of executable binaries/scripts between PRs and production workflows without integrity checks.
5. Consider disabling cache writes on untrusted PRs when integrity is hard to guarantee.
6. Perform clean installs/builds in trusted stages with integrity verification.
7. Never rely on caches for reproducibility; pin dependencies cleanly.
8. Include cache clearing/rotation in incident response when tampering is suspected.

### 17.2. Do Not Confuse Caches with Artifacts

| Cache | Artifact |
| --- | --- |
| Speeds up runs using reusable data | Passes outputs between steps |
| May persist across builds per config | Scoped to a pipeline run and retention window |
| Should not be treated as a source of truth | Usable downstream but requires provenance |
| Typically holds downloaded/compiled dependencies | Typically holds test reports, binaries, packages |
| Does not replace versioned registries | Does not replace long-term trusted release registries |

Both caches and artifacts are **job-produced data**; if the producing job is untrusted, its outputs are untrusted too.

## 18. Artifact Poisoning and the Build-Once-Promote Flow

A dangerous mistake is treating an unreviewed PR artifact as a valid production release candidate.

```text
PR build (untrusted)
     │
     ▼
Build output / artifact X
     │
     ├── Code review? (maybe later)
     │
     ▼
Publish/deploy X with trusted credentials  ← risky if X not verified
```

**Stronger workflow:**

```text
PR build (isolated, no secrets)
     │
     ▼
PR review + branch protections + merge checks
     │
     ▼
Protected main commit
     │
     ▼
Trusted build → immutable artifact digest D
     │
     ▼
Scan/attest/verify D
     │
     ▼
Deploy staging D → approved production D
```

### 18.1. Build Once in a Sufficiently High Trust Zone

**Build once, promote the same digest** works properly when the artifact is built from protected source by a controlled pipeline. It never justifies promoting an arbitrary PR artifact into production.

### 18.2. Verifying Provenance

For release artifacts, record:

- Git commit SHA.
- Repository/branch or approved release ref.
- Pipeline run ID.
- Toolchain/image and dependency lockfile.
- Package/image digest.
- Scanner and test outcomes.
- Publishing identity.
- Authorized target environments.

Releasing an artifact without verifiable provenance creates risk even when the PR author is trusted.

## 19. Branch Permissions and Merge Checks Are Essential Control Layers

Bitbucket Cloud provides branch restrictions and merge checks according to plan and permissions.

### 19.1. Protecting Target Branches

For `main` or `release/*`:

- Restrict direct pushes and require changes via PR per policy.
- Restrict who can merge.
- Require designated reviewers and approvals.
- Require successful CI builds on the latest commit.
- Require resolution of open tasks and security findings per policy.
- Prevent bypasses via branch renaming or arbitrary force pushes.
- Govern who can edit branch restrictions and CI settings.

### 19.2. Premium and Enforcement Capabilities

Some merge checks are advisory warnings on plans lacking enforcement. **Bitbucket Cloud Premium** enforces configured checks per product capabilities. Never treat a warning badge in the UI as proof that merging is blocked.

### 19.3. Green CI Remains Insufficient

A malicious PR can modify test scripts to report green. Reviewers must still check:

- Diffs in `bitbucket-pipelines.yml`.
- Edits to `runs-on`, `deployment`, `oidc`, `image`, `services`, and `caches`.
- Commands like `curl`, `wget`, binary downloads, or package lifecycle hooks.
- Accessible repo rights and network endpoints.
- Artifact and data flows.
- Why any tests were skipped or faked green.

Effective merge governance relies on **defense in depth**, never a single condition.

## 20. Deployment Permissions: Lock Environments, Don't Just Set `manual`

Bitbucket Deployments support Test, Staging, and Production. Setting `deployment: production` binds the environment, yet **does not enforce permissions by name alone**.

### 20.1. What Does `trigger: manual` Mean?

A manual step requires a user with repository Write access to click Run. It **does not prove** that user received QA or security sign-off.

### 20.2. Custom Deployment Permissions on Premium

Atlassian documents custom deployment permissions exclusively for **Bitbucket Cloud Premium**. Repository Admins can restrict allowed users/groups and branch/permission conditions; automatic/scheduled deployments can also pause awaiting authorized operators.

For Production, require:

- Policy-approved source branch/ref.
- Authorized deployer identity.
- Approved artifact/digest.
- Secrets or OIDC roles granted exclusively to the production step.
- Cloud IAM blocking deployments from non-production users or runners.
- Post-deploy health checks and rollback plans.

**Never place production tokens in repository-wide variables** reachable by PR workflows, even if the production step is marked manual.

## 21. OIDC: Short-Lived Credentials Can Still Be Abused

Bitbucket Pipelines supports **OpenID Connect (OIDC)** so steps can request an identity token when configured, avoiding static cloud keys inside Bitbucket.

Declaratively safe example:

```yaml
pipelines:
  custom:
    inspect-trusted-oidc:
      - step:
          name: OIDC trust placeholder
          deployment: staging
          oidc: true
          script:
            - echo "No token is printed"
            - echo "No cloud role is assumed in this lab"
```

**Do not assume `oidc: true` grants safety on its own.** You must configure a strict trust policy on the resource server constraining exact identities.

### 21.1. Conditions to Constrain

Depending on your cloud/identity provider, policies should verify:

- Bitbucket workspace Issuer/Audience.
- Repository UUID.
- Deployment environment UUID for deployment steps.
- Branch/ref or matching claims supported by the resource server.
- Role permissions and resource scope.
- Token lifetime and session/step context.

Atlassian documents that the OIDC `sub` claim includes the repository UUID and can include deployment environment UUID and step UUID. If a cloud role validates only the **workspace issuer** without checking repository/environment, an untrusted PR could obtain overly broad roles if allowed to run an OIDC-enabled step.

### 21.2. Separate OIDC from PR Jobs

- PR validation: omit `oidc: true` unless genuinely required.
- Protected deployments: enable OIDC solely on authorized steps.
- Cloud trust policies must reject role assumptions from unexpected repositories or environments.
- Never log `BITBUCKET_STEP_OIDC_TOKEN`.
- Never grant broad permissions to edit cloud role trust policies.

**OIDC eliminates static secret storage, not the need for pipeline trust boundaries.**

## 22. `runs-on`, `deployment`, `oidc`, and `script`: Review All Four

A PR introducing:

```yaml
runs-on:
  - self.hosted
  - linux
  - release.trusted
oidc: true
deployment: production
script:
  - echo "Example only"
```

**The appearance of the first three attributes demands intense scrutiny**, even when `script` currently just runs `echo`. If executed in a privileged context, delayed review cannot undo actions already triggered.

### 22.1. CI YAML Review Checklist

| YAML Field | Questions to Ask |
| --- | --- |
| `pipelines.pull-requests` | Which PRs trigger it; are forks excluded? |
| `pipelines.default` | Does it run on all non-PR source branches? |
| `pipelines.branches` | Which rules access trusted credentials? |
| `runs-on` | Which runner labels; what networks/secrets exist on those hosts? |
| `deployment` | Which environment; what variables/permissions attach? |
| `oidc` | Which cloud roles can be assumed? |
| `image` | Which registry source; is the digest pinned? |
| `services` | Which sidecar containers/privileges run? |
| `caches` | Is cache shared across trust zones? |
| `artifacts` | Are paths tightly scoped and scrubbed of secrets? |
| `script` | Where does code/download come from; any lifecycle hooks? |
| `trigger` | Are auto/manual/API paths protected? |

Never dismiss a small YAML edit as "just CI cleanup."

## 23. Separating Release Flows from PR Validation

The minimal template below simulates releasing from a protected branch with zero real deployment commands.

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Protected source checks
          max-time: 15
          script:
            - echo "Run reviewed tests before release"
            - echo "Commit $BITBUCKET_COMMIT"

      - step:
          name: Publish release identity (simulation)
          script:
            - mkdir -p release
            - printf '%s\n' "$BITBUCKET_COMMIT" > release/commit.txt
          artifacts:
            - release/commit.txt

      - step:
          name: Staging deployment gate (simulation)
          deployment: staging
          trigger: manual
          oidc: true
          script:
            - test -f release/commit.txt
            - echo "No actual deployment"

      - step:
          name: Production deployment gate (simulation)
          deployment: production
          trigger: manual
          oidc: true
          script:
            - test -f release/commit.txt
            - echo "No actual deployment"
```

**Note:** Do not enable `oidc: true` even in a real sandbox if the account already configures broad cloud trust roles; in labs, you can **remove both `oidc: true` lines** to guarantee no OIDC tokens are minted. They remain in the example purely to show where OIDC *would sit* in a release architecture, not as an instruction to grant privileges.

**Production requirements:** protected `main`, deployment permissions/approvals, IAM role constraints, release artifact digests, and health checks must all be implemented. `release/commit.txt` tracks only commit identity, not proof the package was built from trusted source.

### 23.1. Should Self-Hosted Runners Attach to Production Steps?

If internal network connectivity is genuinely required for deployment, target `runs-on` strictly to a dedicated Production runner never shared with PR jobs. Still, **runner labels alone provide no protection**. Infrastructure and IAM must prevent unapproved CI from accessing production credentials or targets.

### 23.2. Reducing Time-of-Check to Time-of-Use (TOCTOU)

Risk scenario:

```text
Reviewer approved commit A
Contributor pushes commit B
Build status A is green
Manual release starts from wrong ref
```

Before promoting, verify the **exact latest source SHA/digest** and confirm approvals/checks apply to that exact version. Never verify only a branch name while ignoring commit changes.

## 24. Webhooks and External CI: Jenkins/Bamboo Must Also Isolate PRs

If the organization runs Jenkins or Bamboo alongside or instead of Pipelines, Bitbucket webhooks can trigger external CI—creating another path for PR code to reach different environments.

### 24.1. Common Mistakes

- Multibranch Jenkins discovers fork PRs and runs the PR's `Jenkinsfile` with privileged credentials.
- Bamboo PR plans execute on shared agents storing release credentials.
- Unauthenticated webhook endpoints accept spam triggers.
- External CI clones fork code onto hosts carrying SSH keys or production routes.
- A bot posts `SUCCESSFUL` to Bitbucket without running real checks.

### 24.2. Defenses

1. Inspect fork/PR discovery rules in Jenkins Branch Source or Bamboo.
2. Never inject secrets into builds from untrusted sources.
3. Dedicate isolated agents/nodes for PR jobs.
4. Protect `Jenkinsfile` / Bamboo Specs and restrict who can edit trusted CI definitions.
5. Enforce webhook signature verification and event allowlists where supported.
6. Use tokens restricted strictly to reading source and posting statuses.
7. Block PR jobs from running production deploys or publishing to production registries.
8. Reconcile the built commit SHA with PR source HEAD.
9. Use stable status keys and merge checks targeting the last commit.
10. Audit network paths from external CI to internal services.

**Never assume that because Bitbucket Cloud skips fork PR Pipelines, Jenkins/Bamboo cannot run fork code.** Each CI system has its own trigger and trust model.

## 25. Network Segmentation for Self-Hosted Runners

An in-network runner can reach internal services invisible to cloud-hosted runners. Running untrusted PR code on such a runner sharply increases exposure.

### 25.1. Suggested Network Zones

```text
Internet / Bitbucket Cloud
          │
          ▼
   PR runner subnet
   - outbound to approved package registries
   - no route to prod cluster
   - no cloud instance metadata access
   - no internal customer DB
          │
          │   NO direct trust
          ▼
   CI/release subnet
   - reviewed source only
   - limited registry access
          │
          ▼
   Deployment subnet
   - scoped role to staging/production
   - approvals + audit
```

Avoid opening unnecessary inbound ports to runner hosts to receive jobs; self-hosted runner agents initiate outbound connections to Bitbucket Cloud. Webhooks to Jenkins/Bamboo are a **separate** inbound path needing separate governance.

### 25.2. Restricting Outbound Egress

- Permit only required Bitbucket/registry endpoints per docs and network policy.
- Block routes from PR sandboxes to production subnets.
- Block cloud metadata endpoints when unneeded.
- Retain DNS/proxy logs for forensics.
- Apply bandwidth/rate limits against network abuse.
- Never disable TLS verification.
- Route external dependency fetches through audited proxies/repository mirrors.

Do not rely solely on stale static IP lists; Atlassian updates ranges and endpoints over time.

## 26. Least Privilege for Pipeline Identities

### 26.1. Separate Human Users from Service Identities

Developer accounts use MFA, whereas CI service accounts require dedicated governance:

- Read-only Git token for PR checks.
- Package-publish-only token for release jobs.
- Status-update-only token without workspace admin rights.
- Deployment IAM roles scoped strictly to target environments.
- Clear owners for token expiry and rotation.

### 26.2. Never Use Personal Admin Accounts for Long-Lived CI

If a personal admin token leaks, access can spill into unrelated repositories or workspace settings far beyond CI needs. Use scoped API tokens or short-lived auth, auditing the actor's effective permissions rather than token scopes alone.

### 26.3. Auditing Tokens in PR-Exposed Environments

If CI uses `BITBUCKET_PACKAGES_TOKEN`, registry tokens, or SSH keys, verify:

- Token scope covers only the exact package/repo.
- Which PR branches can trigger steps receiving that token.
- Whether the token leaks into artifacts, caches, or logs.
- Whether "off-YAML" host credentials exist on the runner.
- Whether the service account can push back into the PR's source branch.
- How quickly the token can be revoked and rotated if compromised.

**Never grant `write:repository:bitbucket` or package publish rights merely to run lint or unit tests.**

## 27. Defending Against Resource Abuse and Limiting Impact

Untrusted PRs can trigger:

- CPU/RAM exhaustion.
- Disk exhaustion via massive logs/artifacts.
- Heavy outbound network egress.
- Fork bombs / excessive subprocesses.
- Registry hammering.
- Retry/parallel job storms.
- Runner starvation delaying real releases.

### 27.1. Mitigations

- Set sensible `max-time` limits on every step.
- Cap parallelism and concurrent jobs per policy.
- Enforce CPU/RAM/disk quotas on PR sandboxes.
- Limit artifact and log sizes.
- Apply network egress policies and rate limits.
- Separate PR runner capacity from trusted release runners.
- Expire caches/artifacts automatically per retention rules.
- Monitor queue depths, failure spikes, and anomalous runtimes.
- Prevent PR YAML from scaling up step sizes or selecting privileged runners without external boundaries.

### 27.2. Do Not Treat Timeouts as Complete Security

`max-time: 10` bounds job duration, yet **does not stop** secret theft or infrastructure probing within the first 10 minutes. Quotas and timeouts merely reduce blast radius.

## 28. Auditing and Investigation Readiness

To detect anomalies, log at least:

| Data Point | Why It Matters |
| --- | --- |
| PR ID, source repo/branch | Identifies untrusted source code |
| Commit SHA | Pinpoints exact executed revision |
| Pipeline run/step ID | Links logs and artifacts |
| Runner ID, type, labels | Identifies which host executed the job |
| Trigger (push/PR/manual/API) | Confirms how execution started |
| CI config version | Identifies exact YAML/scripts used |
| Secrets/roles **by name only** | Assesses exposure without logging secrets |
| Network/destination logs | Detects suspicious outbound connections |
| Artifacts/cache metadata | Tracks downstream consumption |
| PR review/merge history | Verifies policy compliance |
| Deployment/change records | Confirms production impact |

Never store raw secrets or OIDC tokens to "make debugging easier." Logs need sufficient metadata behind restricted access.

### 28.1. Correlate Build Success with the Current Commit

A PR receiving a new commit requires checks on the **last commit** per policy. If a PR modified YAML or scripts yet only displays a green status from an earlier commit, never treat that as valid current evidence.

### 28.2. When Runner Status Shows `UNHEALTHY`

The Bitbucket glossary notes a runner enters `UNHEALTHY` when cleanup fails and requires intervention. Treat this as an **operational security signal worth investigating**, especially on Shell runners that retain host state. Never simply restart the runner and resume releases without finding the cause.

## 29. Incident Response When a PR May Have Compromised a Runner

Incidents often start with subtle clues: odd CI duration, credentials in logs, unfamiliar outbound connections, stray host files, or unauthorized production activity.

### 29.1. First 10 Steps

1. **Stop or disable** the affected pipeline/runner per authority; keep trusted jobs off suspected hosts.
2. **Quarantine runner scheduling/permissions** so no further jobs land there.
3. Record PR ID, commit SHA, pipeline ID, runner ID, timestamps, and status.
4. Preserve logs and metadata securely without exposing sensitive data.
5. Inventory every credential, role, and network target reachable by that runner.
6. Revoke/rotate all suspected exposed tokens, keys, and sessions—including host and cloud metadata credentials.
7. Inspect artifacts, caches, and registries written or consumed after the job.
8. Cross-check IAM, network, and audit logs for unauthorized access.
9. **Rebuild the runner from a trusted image** on any sign of compromise rather than merely wiping the working directory.
10. Review runbooks, merge policies, CI scripts, and trust zones before restoring workloads.

### 29.2. Why Rotating One Token Is Insufficient

If the host itself was compromised and retains internal network routes or cloud instance identities, rotating a single token fails to close the attacker's foothold. Address **root cause and every credential class**, audit registry/deployment/data impacts, and never inject fresh secrets onto an unverified host.

### 29.3. Never Destroy Evidence Before Investigating

When compromise is suspected, never wipe logs, build histories, or artifact metadata before capturing evidence per incident response procedures. Consider legal/compliance obligations if customer data may be exposed.

## 30. Troubleshooting: From PRs to Runners and Permissions

| Symptom | Possible Cause | Check | Resolution |
| --- | --- | --- | --- |
| Fork PR doesn't auto-run Pipelines | Default `pull-requests` behavior | Fork vs. same-repo source | Use dedicated review/CI sandbox if needed |
| Same-repo PR runs two pipelines | Overlap between `pull-requests` and `default`/`branches` | Trigger rules | Separate checks/trust levels; avoid duplicate privileged runs |
| PR pipeline receives prod token | Over-broad workspace/repo vars or OIDC/host creds | Scope/runner/IAM | Revoke and redesign secret boundaries |
| PR job runs on internal runner | YAML `runs-on`/runner scope permits it | Runner labels and repo scope | Segregate runners/zones; never rely on labels alone |
| Linux Shell job leaves stray files | Script altered host outside workdir | Host integrity/logs | Quarantine and rebuild host |
| Windows runner job modifies profile | Host shell execution | Windows account/files | Isolate host and clean up per policy |
| Docker runner container hits host | Privileged/socket/volume/network config | Docker daemon/mounts | Strip privileges, isolate host |
| Tests pass despite not running | `--if-present` or tampered scripts | CI logs, package scripts | Enforce real test suites and reviews |
| PR build uses wrong variable | Precedence/override collision | Pipeline/deployment/repo/workspace vars | Separate scopes; eliminate collisions |
| Build fails lacking OIDC | `oidc` disabled or overly strict trust policy | YAML/trust policy | Enable only on trusted steps; align policy |
| PR job lacks OIDC need yet gets token | YAML/CI enables OIDC | `oidc` and IAM trust | Remove PR OIDC rights; audit cloud logs |
| Cache after PR breaks trusted job | Poisoned/shared cache | Cache keys/provenance | Purge/segregate caches; clean rebuild |
| Prod image differs from Staging | Mutable tags/rebuilds | Digests/provenance | Promote immutable digests |
| New PR shows green status from old commit | Latest SHA unverified | PR HEAD/build SHA | Rebuild on current commit |
| Manual deploy from unreviewed branch | Manual trigger isn't a review gate | Source ref/permissions | Require protected branch + IAM |
| Premium deployment pauses | Custom permissions | Environment allowlist | Authorized user handles release |
| Repo lacks required merge check | Plan/config mismatch | Repository settings | Check enforcement and branch rules |
| Runner offline/busy | No matching runner or capacity exhausted | `runs-on`, status, queue | Fix infra; never weaken trust boundaries |
| Fork code runs in Jenkins though Pipelines didn't | Different external PR discovery | Jenkins/Bamboo settings | Use isolated agents with zero secrets |
| Secret masked yet still abused | Secured masking covers logs only | Runtime access paths | Revoke, enforce least privilege, sandbox |
| Sudden CI cost spike | Job spam or resource exhaustion | Pipeline triggers/usage | Rate-limit, set quotas, kill stale jobs |
| Expired token breaks trusted deploy | Unmanaged rotation | Token expiry/audit | Rotate per policy; never widen scopes |
| PR script makes weird outbound calls | Dependency/plugin/config change | Logs/network/proxy | Review, isolate, investigate |
| Runner status `UNHEALTHY` | Cleanup failure | Agent logs/host state | Investigate before reusing |
| Green build yet merge blocked | Unmet reviews/tasks/merge checks | PR policy | Satisfy policy; never bypass security |

### 30.1. Debugging Sequence Without Breaking Trust Boundaries

1. Identify **source repo**: same-repo or fork?
2. Identify **trigger**: PR, push, default, custom, or external webhook?
3. Inspect YAML/CI config **of the exact commit**.
4. Identify whether the runner is cloud or self-hosted; check OS, labels, and scope.
5. List variables/credentials **by name only**, never printing values.
6. Inspect network routes, host state, volumes, and instance identities.
7. Inspect executed build commands (including dependency lifecycle hooks).
8. Inspect cache and artifact consumers.
9. Reconcile status on **PR HEAD SHA**, branch permissions, and merge checks.
10. If compromise is suspected, trigger incident response rather than hitting retry.

## 31. Safe Defensive Lab Exercises

### Exercise A — Classify Trust Zones

Given five jobs:

1. PR from an external repo contributor needing unit tests.
2. Same-repo PR modifying `bitbucket-pipelines.yml`.
3. Building a container image from protected `main`.
4. Deploying Staging after review.
5. Production deployment requiring IAM rights and approval.

Choose the runner, permissions, and secrets for each job. Also evaluate where caches, artifact provenance, and runtime audits apply.

### Exercise B — Testing a Secret-Free Pipeline

In a **sandbox repository**:

1. Add the YAML from section 14.
2. Confirm the PR step has **no** `runs-on`, `deployment`, or `oidc: true`.
3. Confirm no sensitive credentials are exposed to PRs at repo/workspace level.
4. Open a PR from a same-repo branch with a harmless README edit.
5. Observe the PR pipeline and logs.
6. Match the commit SHA; do not run external deployments.
7. Confirm the `main` branch pipeline remains a separate flow.
8. Never attempt to extract secrets or probe internal networks.

### Exercise C — Fork PR Scenario

A contributor opens a PR from a fork, yet Bitbucket `pull-requests` does not auto-run.

Answer:

- Is this a bug in `bitbucket-pipelines.yml`?
- Why shouldn't you enable external Jenkins jobs to run fork PRs on trusted agents?
- If testing fork code is desired, what runner, credentials, and network controls are required?
- When building a fork source branch, which exact SHA must be verified?
- How do reviewers inspect results without granting merge/production access?

### Exercise D — Reviewing High-Risk YAML

A PR adds:

```yaml
runs-on:
  - self.hosted
  - linux
  - release.trusted
deployment: production
oidc: true
script:
  - echo "Run validation"
```

**Task:** list at least five security questions to raise before allowing execution. Do not execute the snippet. Explain why the script currently running only `echo` does not prove the runner or identity is safe.

### Exercise E — Protecting Caches and Artifacts

A PR build populates a dependency cache; after merge, the release job reuses that cache and publishes an image.

Tasks:

1. Determine whether the cache crosses a trust boundary.
2. Propose clean installs/rebuilds from the protected commit.
3. Verify lockfiles and package integrity.
4. Emit an image digest tied to source SHA and pipeline ID.
5. Block untrusted PR jobs from publishing production images directly.
6. Design cache retention/clearing steps if poisoning is suspected.

### Exercise F — Linux Shell Runner with Production Network

A `linux.shell` runner sits inside a data center holding credentials in the service account's HOME directory. A team wants to run fork PRs on it because cloud tests take several minutes.

Redesign:

- Keep PRs off that host entirely.
- Use cloud-hosted or isolated PR runners.
- Separate networks/identities and remove unnecessary host credentials.
- Rebuild runners from clean images before trusted releases.
- Enforce resource quotas and logging/audits.
- Handle CI queue slowdowns through policy without weakening security.

### Exercise G — OIDC Trust Policy

A cloud role currently allows any step from the workspace to assume it. Answer:

- Why isn't `oidc: true` safe by itself?
- What do repo UUID and deployment environment UUID constrain?
- Why must staging and production roles be separated?
- Which roles could PR code access if trust is overly broad?
- How should the IAM policy and deployment permissions be tightened?

### Exercise H — Paper Incident Drill

A PR build runs on an in-network runner; afterward, odd outbound connections appear and the runner enters `UNHEALTHY`.

Write an incident checklist covering:

- Halting job scheduling to the runner.
- Preserving logs and IDs.
- Inventorying exposed credentials, roles, and network routes.
- Revoking/rotating potentially exposed secrets.
- Checking caches, artifacts, and registry outputs.
- Rebuilding the host from a trusted source.
- Auditing production activity.
- Verifying policy before returning any runner to service.

**Never craft a PR that actually attempts to steal secrets to test the process.** Use mock events and paper simulations.

## 32. Self-Assessment Questions

1. Why are PRs considered untrusted code prior to review?
2. Which files in a same-repo PR can alter CI behavior?
3. Do fork PRs automatically trigger `pipelines.pull-requests` per documentation?
4. Why doesn't the answer on fork triggers guarantee external CI is always safe?
5. Can `pull-requests` and `default` pipelines run simultaneously?
6. Does `[skip ci]` mean code has been reviewed?
7. What does a Secured variable protect in Bitbucket?
8. Does Secured log masking stop scripts from using a secret?
9. Why is storing a production token in a workspace variable dangerous for PRs?
10. How do deployment variables differ from repository variables?
11. Can a pipeline variable override a deployment variable?
12. Contrast Cloud Linux Docker with self-hosted Linux Docker runners.
13. Why do Linux Shell, Windows, and macOS runners carry cross-job state risks?
14. Do `runs-on` labels automatically block unreviewed code?
15. Why keep PR jobs off runners with production network connectivity?
16. What risks come with Docker sockets and privileged containers?
17. Is container isolation an absolute sandbox?
18. Why can `npm ci` execute code from dependencies?
19. Is `--ignore-scripts` enough to protect all PR jobs?
20. What can a `RUN` instruction in a Dockerfile do during a build?
21. What is cache poisoning?
22. Why shouldn't caches be treated as trusted release sources?
23. How does artifact poisoning differ from cache poisoning?
24. Why never deploy an artifact produced by an unreviewed PR?
25. In which trust zone should build-once/promote-same-digest begin?
26. Does OIDC eliminate all risks from PR code?
27. Which claims should cloud trust policies validate?
28. Why must branch restrictions pair with merge checks?
29. Is manual deployment equivalent to review approval?
30. Which plan provides custom deployment permissions?
31. When a PR edits pipeline YAML, which fields demand close review?
32. Why does a Git commit SHA differ from an image digest?
33. Why is a green build on an older commit insufficient after new PR commits?
34. How does Jenkins/Bamboo fork execution differ from default Bitbucket Pipelines triggers?
35. If a runner goes `UNHEALTHY`, is simply restarting it enough?
36. When a token leaks, is changing an account password sufficient?
37. Why log CI config versions and runner identities?
38. What role do network egress policies play on PR runners?
39. Do job timeouts prevent all malicious actions?
40. What conditions must pass before a production release?

**Passing criteria:** Learners explain same-repo vs. fork PR differences; design low-privilege PR pipelines avoiding trusted runners/secrets; harden runner hosts, caches, artifacts, and OIDC; combine branch/merge/deployment policies; and write incident runbooks for suspected CI compromise.

## 33. Repository and Runner Assessment Checklist

### Untrusted Input Handling

- [ ] Distinguished same-repo vs. fork PR flows.
- [ ] Audited `pull-requests`, `default`, `branches`, `custom`, and external CI triggers.
- [ ] Understood fork PRs do not auto-trigger Pipelines per current docs.
- [ ] Required reviews on CI YAML, scripts, and dependency updates.
- [ ] Never treated user/repo roles as absolute proof of code safety.

### Secrets and Identities

- [ ] Zero production secrets injected into PR jobs.
- [ ] Workspace/repository variables audited for exposure scope.
- [ ] Secured variables not mistaken for execution sandboxes.
- [ ] No secrets leaked into artifacts, caches, or logs.
- [ ] API tokens minimally scoped and rotated.
- [ ] OIDC enabled only on required steps; IAM trust locked to repo/environment.
- [ ] No out-of-YAML host instance identities granting PR runners prod access.
- [ ] Signing keys never shared with PR jobs.

### Runners

- [ ] PR jobs run on Cloud-hosted or isolated runners.
- [ ] Sensitive self-hosted runners unreachable by PRs regardless of label edits.
- [ ] Shell/Windows/macOS host-execution runners modeled accurately for threats.
- [ ] Docker socket mounts, host volumes, and privileged mode restricted.
- [ ] PR runner networks blocked from production routes.
- [ ] Runners use minimal OS accounts with cleanup/rebuild procedures.
- [ ] Workspace runners audited for which repos can schedule onto them.
- [ ] Monitoring covers `UNHEALTHY` states, queues, disk, and outbound traffic.

### Release Pipeline

- [ ] `main`/release refs enforce branch restrictions and code reviews.
- [ ] Merge checks enforced per plan where needed.
- [ ] Builds verified on the latest commit.
- [ ] Release artifacts built from trusted sources with digests/provenance.
- [ ] PR caches never treated as trusted production artifacts.
- [ ] Staging/production permissions and IAM separated.
- [ ] Manual gates do not replace deployer authorization.
- [ ] Health checks, rollback plans, and incident runbooks maintained.

### Operations

- [ ] CI logs free of printed credentials.
- [ ] Triggers, runners, commits, and run IDs tracked.
- [ ] Alerts configured for anomalous token access or network egress.
- [ ] Ability to rapidly disable compromised runners.
- [ ] Ability to rotate all potentially exposed credentials.
- [ ] Ability to rebuild runners from trusted images.
- [ ] Team periodically audits dependencies, base images, and permissions.
- [ ] Incident response practiced via simulated drills without live exploits.

## 34. Official References

These references prioritize **Atlassian Bitbucket Cloud**—do not confuse with Bitbucket Data Center/Server:

- [Pipeline start conditions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Variables and secrets — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Step options (`runs-on`, `oidc`, `trigger`, `max-time`) — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Configure bitbucket-pipelines.yml — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/configure-bitbucket-pipelinesyml/)
- [Bitbucket Cloud Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Runners comparison — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/)
- [Set up Linux Shell runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/)
- [Set up Windows runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/)
- [Set up macOS runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/)
- [Configure a runner in YAML](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/)
- [Custom deployment permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Set up and monitor deployments — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Use branch permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Cache dependencies — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Use artifacts in steps — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Use Docker images as build environments](https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/)
- [Bitbucket Cloud Pipelines glossary](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-glossary/)
- [Fork a repository (2026 cross-workspace policy changes)](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/)
- [Jenkins Bitbucket Branch Source plugin — user guide](https://github.com/jenkinsci/bitbucket-branch-source-plugin/blob/master/docs/USER_GUIDE.adoc)
- [Docker Engine security](https://docs.docker.com/engine/security/)

**Remember:** **PRs from unverified sources are untrusted code, even when only editing tests or CI YAML**. Bitbucket Cloud does not auto-trigger `pull-requests` Pipelines on fork PRs per current docs, yet same-repo PRs and external CI can still execute unreviewed code. Run PR tests **without secrets, with minimal rights, and isolated from internal networks/runners**, preventing `runs-on`, deployment variables, or OIDC from bridging into trusted runners. Only after review and merge should you build provenance-backed artifacts from protected commits and promote exact digests through permission-gated environments. Secured masking, Docker, manual triggers, and runner labels must all be reinforced by branch protections, IAM, auditing, and incident response.
