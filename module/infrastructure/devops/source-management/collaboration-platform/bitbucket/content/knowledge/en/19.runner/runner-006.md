# Isolating Workloads and Protecting Runner Hosts from Untrusted Code

A **runner** is the component that executes Bitbucket Pipelines steps. When using a *self-hosted runner*, repository code can run on machines or infrastructure operated by the organization itself. Depending on the runner type, that code may execute inside a container or **directly on the host operating system**. Therefore, a pull request (PR) containing a build script, malicious dependency, or change to `bitbucket-pipelines.yml` is not merely a code-quality concern: it can threaten **credentials, caches, workspaces, the Docker daemon, internal systems, and subsequent builds**.

This lesson belongs to the **Runner** chapter in the **`COLLABORATION_BITBUCKET`** module. The goal is not to teach how to attack a runner, but to design **trust boundaries, workload isolation, least privilege, and recovery verification** so workspaces, Git repositories, permissions, branches, PRs, code reviews, merge checks, Bitbucket Pipelines, webhooks, and team deployments do not expose infrastructure.

> **Scope:** Examples use **Bitbucket Cloud Pipelines self-hosted runners**. Linux Docker, Linux Shell, Windows, and macOS have different isolation properties. Specific limits and setup procedures vary by runner version, runtime, and service plan; refer to the Atlassian documentation at the end of the lesson. Sample policies, runner labels, and paths are not built-in Bitbucket defaults.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Atlassian-hosted**, **self-hosted Linux Docker**, **Linux Shell**, **Windows PowerShell**, and **macOS Shell** runners by execution boundary.
2. Build a threat model for code coming from branches, PRs, forks, dependencies, CI scripts, and untrusted images.
3. Explain why Docker containers, runner labels, and “secured variables” **do not guarantee absolute isolation by themselves**.
4. Segregate runners for **untrusted PRs**, **approved builds**, and **production deployments**.
5. Establish controls over host privileges, Docker sockets, filesystems, internal networks, caches, artifacts, and secrets.
6. Use `runs-on` alongside repository/branch/deployment policies to route steps without confusing labels for access permissions.
7. Choose short-lived credentials or conditional OIDC so PR tests never touch production environments.
8. Build safe testing procedures, collect operational evidence, and respond if a runner shows signs of compromise.

## 2. What Is a Runner and Where Does “Untrusted Code” Come From?

A runner connects to the Bitbucket Pipelines service, receives jobs dispatched by the scheduler, prepares the environment, and executes commands declared in the YAML file, repository scripts, or helper tools. With a self-hosted runner, **orchestration sits in Bitbucket Cloud while CPU, RAM, disk, networking, and many execution privileges reside on organizational infrastructure**.

A seemingly harmless step:

~~~yaml
- step:
    name: Unit tests
    script:
      - npm ci
      - npm test
~~~

can still execute commands from:
- `package.json` and package manager lifecycle hooks.
- Dependencies downloaded from external registries or Git repositories.
- The `npm test` script edited by a PR.
- Test frameworks/plugins permitted to read the environment and filesystem.
- Images/containers holding binaries from third-party vendors or registries.
- Build scripts automatically fetching artifacts from external URLs.

**Untrusted** does not necessarily mean malicious intent by the author. A compromised package or buggy script can equally overwrite files, open unexpected network connections, or leak data.

### 2.1. Sources of Change and Trust Boundaries

| Source | Example | Assumed trust level |
| --- | --- | --- |
| PR from fork / external contributor | Edits test script, dependencies, image. | **Untrusted**, unless reviewed and run in an isolated area. |
| PR from branch in same repository | Developer with write access opens a PR. | **Unapproved**; write access does not automatically make code safe. |
| Commit merged into protected `main` branch | Passed review/checks per policy. | **More trusted but not absolute**; depends on control quality. |
| Release build pipeline | Consumes verified artifacts and signs/publishes. | **Higher privilege**; must isolate infrastructure and credentials. |
| Third-party dependencies and images | Package installs, base images, plugins. | Verify version, source, and checksums; never trust implicitly. |
| External webhooks/triggers | Event starting a build or deployment. | Authenticate source, authorization, idempotency, and scope before acting. |

Crucially, anyone authorized to modify `bitbucket-pipelines.yml` or scripts called by the pipeline **can influence what actual commands execute on the runner**. Therefore, Git/PR controls must pair with host boundaries.

## 3. Comparing Runner Types and Isolation Levels

| Environment type | Where does the step run? | Strengths | Risks to mitigate |
| --- | --- | --- | --- |
| **Atlassian-hosted Pipelines** | Infrastructure managed by Atlassian. | Does not execute directly on your internal servers; well-suited for checking untrusted code under proper policy. | Still risks leaking tokens/secrets given to the step; control forks, artifacts, and network access. |
| **Self-hosted Linux Docker runner** | Step runs in a container environment on a machine you manage. | Per documentation, build scripts lack direct default access to host files, partially limiting impact. | Host Docker daemon, mounts, privileged mode, service containers, and Docker policies can escalate privileges; never treat containers as VMs. |
| **Self-hosted Linux Shell runner** | Bash runs **directly on the Linux host**. | Uses pre-installed tools and host hardware/internal integrations when needed. | Changes outside the build folder can persist across steps/runs; no container boundary. |
| **Self-hosted Windows runner** | PowerShell runs on an organizational Windows machine. | Useful for builds requiring Windows toolchains. | Commands carry the service account's privileges and can affect host, files, registry/services, and leftover data. |
| **Self-hosted macOS runner** | Shell runs on a macOS host. | Fits macOS/Xcode build needs. | User sessions, keychains, signing identities, and files/caches can leak without account and workspace separation. |

**No runner becomes safe merely from a “self.hosted” label.** Execution type dictates the danger of running unapproved PR code on a host.

Atlassian documentation clearly states **Linux Shell runners do not provide a clean build environment for every step**. The runner attempts to clean the build directory after a step, yet side effects like installing system packages, starting services, or modifying files outside the build folder **can impact subsequent steps**. Multiple runners on one machine can also contend for resources and share state. Similar properties apply to Windows/macOS shell runners.

Source: [Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/), [Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/).

### 3.1. Docker Isolates Better Than Shell, Yet Does Not Eliminate Host Risk

Linux Docker runners are designed to run builds inside containers; per documentation, scripts by default **do not directly access the runner host's filesystem**. However:

- Containers share the host kernel; kernel/runtime vulnerabilities can breach boundaries.
- If a workload gains control over the host's Docker daemon (directly or indirectly), that control can equate to very high host privileges.
- Untrusted Docker images, `--privileged`, sensitive mounts, or custom services expand the attack surface.
- **Atlassian-hosted** Docker restrictions do not automatically apply identically on **self-hosted runners**.
- Data in caches, artifacts, logs, and networks can still leak if scoped improperly.
- The runner control container may mount the Docker socket to orchestrate containers; **do not confuse the socket needed by the runner with permissions given to build scripts**.

**Therefore**, when an organization must run untrusted PR code, prefer environments with **minimal privilege that can be destroyed and recreated**, with restricted networks and secrets; at high risk, separate VMs/machines completely from production networks rather than relying solely on containers.

Source: [Run Docker commands in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/).

## 4. Threat Model for Runner Hosts

A self-hosted runner holds more assets than just one PR's source code:

~~~mermaid
flowchart TD
    PR["Untrusted PR/branch/dependency"] --> STEP["Pipelines step"]
    STEP --> ISOLATION{"Execution boundary"}
    ISOLATION --> DOCKER["Docker container"]
    ISOLATION --> SHELL["Shell on host"]
    DOCKER --> FS["Workspace/cache/artifact"]
    DOCKER --> NET["Network/registry/internal APIs"]
    DOCKER --> SOCKET["Docker daemon if privileged"]
    SHELL --> HOST["Host files/services/processes"]
    SHELL --> FS
    SHELL --> NET
    SOCKET --> HOST
    FS --> SECRETS["Retained tokens/SSH keys/logs"]
    NET --> INTERNAL["Database, cloud metadata, internal services"]
    HOST --> NEXT["Next runner/step"]
~~~

The diagram depicts a **risk model**, not claiming every step always holds access along every arrow. The administrator's job is to **sever unnecessary access paths**.

### 4.1. Asset, Compromise Vector, and Control Table

| Asset | Risk | Priority control |
| --- | --- | --- |
| Runner host OS | Shell scripts alter system files, services, processes. | Dedicated runners, least-privilege user, ephemeral VMs, hardening and patching. |
| Docker daemon/socket | Build code controls the host daemon. | Never expose host socket to build steps; isolate Docker hosts, avoid privileged/sensitive mounts. |
| Secrets/env/SSH keys | Scripts read credentials or leave copies in workspace. | Withhold from unapproved PRs; short-lived OIDC, deployment-scoped secrets, no personal keys. |
| Internal network | Jobs call databases, cloud metadata, privileged registries. | Segmented subnets, firewall/egress allowlists, monitored DNS/proxies. |
| Caches/artifacts | Dependency poisoning, reading prior run data, log leakage. | Separate caches by trust zone, scan for secrets, never treat caches as source of truth. |
| Docker/VM images | Image swapped or contains malicious tools. | Pin digests, scan, verify provenance, update on schedule. |
| Git workspace | Injects changes into repo, builds artifacts from wrong revision. | Branch restrictions, reviews, repo-scoped write permissions, SHAs and checksums. |
| Runner auth/registration | Loss of runner control or rogue runner registration. | Guard credentials, restrict admins, rotate/revoke, audit. |

### 4.2. Three Questions Before Running a PR

1. **Who can modify the commands that will execute?** PR submitters, package managers, base image maintainers, or externally fetched scripts?
2. **With what privileges do those commands run?** Host user, Docker daemon, network, secrets, OIDC roles, Git write, cloud accounts?
3. **If those commands do their worst within current permissions, what happens?** Can they read internal data, modify hosts, block runners, corrupt other builds, or deploy?

If you cannot answer these, **do not use production runners or secret-heavy hosts to run that PR code**.

## 5. Designing Trust Zones

A straightforward architecture divides CI/CD into three zones:

| Zone | Work | Suitable execution environment | Permissions |
| --- | --- | --- | --- |
| **A — Untrusted validation** | Lint, unit tests, formatting checks on unmerged PRs. | Atlassian-hosted or dedicated isolated, easily recreated host/VM. | No production secrets; minimal networking; read-only tokens if needed. |
| **B — Trusted integration** | Integration tests after review/merge on protected branches. | Repo-scoped self-hosted Linux Docker runner in a controlled subnet. | Staging/test credentials only; no host admin or production access. |
| **C — Release/production** | Artifact signing, production deployment. | Dedicated runner, host/VM separated from zones A/B, with deployment controls. | Short-lived credentials, environment-scoped roles, approvals, and audit. |

**Key point:** Zone B is still not unconditionally trustworthy. Merged code can still harbor bugs or risky dependencies. Zone C should consume only **verified artifacts** rather than arbitrarily rebuilding or running PR test scripts from an environment holding production rights.

### 5.1. Choosing Repository Runners vs. Workspace Runners

Bitbucket supports two scopes:
- **Repository runner:** available only to the registered repository.
- **Workspace runner:** can serve multiple repositories in the same workspace.

Across differing trust zones, repository runners help **narrow who is allowed to use infrastructure**. Workspace runners aid reuse but risk multiple repositories/teams running code on the same machines; evaluate whether those repositories share the **same trust level**.

Never share one workspace runner with production reachability across every repository just to save costs. A single repo with broad write access can become the entry point into higher-privilege zones.

### 5.2. Runner Labels Are Selectors, Not Authorization

In YAML, steps use `runs-on` to locate runners with matching labels. Example:

~~~yaml
- step:
    name: Trusted integration tests
    runs-on:
      - self.hosted
      - linux
      - ci.trusted
    script:
      - ./scripts/ci/test-integration.sh
~~~

- `self.hosted`: selects a self-managed runner.
- `linux`: selects a Linux Docker runner per scheduler support.
- `ci.trusted`: **custom label** configured by an admin in this example.

Labels are **not security certificates**. Anyone allowed to edit YAML and trigger pipelines in a repository permitted to use that runner can attempt to specify matching labels. Blocking access to Zone C requires combining **runner scope, repository permissions, branch restrictions, deployment permissions, and external IAM systems**.

Source: [Configure runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/), [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/).

## 6. YAML Pattern: Isolating Untrusted PRs from Protected Runners

Suppose the Payments team owns repository `acme-engineering/payments-api`. Unapproved PRs run on default infrastructure; post-merge integration builds run on a Zone B runner; production deploys trigger only via a **custom pipeline** with deployment permissions and Zone C hosts.

~~~yaml
# Architectural example - scripts are built and maintained by the team.
# Before real use, pin images to approved digests.
image: atlassian/default-image:4

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR validation - no privileged runner
          # No runs-on: step follows workspace default.
          # Do not assign deployment or pass production secrets to this step.
          script:
            - ./scripts/ci/lint.sh
            - ./scripts/ci/unit-test.sh

  branches:
    main:
      - step:
          name: Integration tests on protected main
          runs-on:
            - self.hosted
            - linux
            - ci.trusted
          script:
            - ./scripts/ci/test-integration.sh

  custom:
    production-deploy:
      - step:
          name: Production deployment - restricted
          deployment: production
          runs-on:
            - self.hosted
            - linux
            - ci.production
          oidc: true
          script:
            - test "$BITBUCKET_BRANCH" = "main"
            - ./scripts/ci/deploy-approved-artifact.sh
~~~

**Assumptions to configure outside YAML:**
1. `./scripts/ci/*.sh` files exist, are reviewed, and execute cleanly.
2. Zone B runner holds label `ci.trusted`; Zone C runner holds label `ci.production` and sits on a separate host/VM or trust zone.
3. **The PR validation step uses no self-hosted runner** here, yet you must still verify workspace defaults and actual secret permissions.
4. `main` is a protected branch; merges into it require permissions, reviewers, and merge checks.
5. Custom pipelines enforce **deployment permissions**, authorized triggers, and approval workflows per plan capability.
6. The cloud secret/OIDC provider validates **repository, environment, audience, and expiration** claims; never rely solely on `test "$BITBUCKET_BRANCH" = "main"`.
7. The production step consumes **verified artifacts**, rather than executing arbitrary code from an unapproved PR.
8. People allowed to write code, administer runners, or edit pipelines are **not implicitly** granted production deployment rights.

**Important caveat:** The branch test line is only an extra check inside the script. Anyone able to modify scripts running with elevated rights could try removing that check. **Deployment permissions and policies outside the runner form the primary boundary.**

## 7. Protecting Runner Host Accounts and Operating Systems

### 7.1. Use Dedicated Execution Accounts

Never run Linux Shell/Windows/macOS runners under a system administrator account unless strictly necessary. You should:
- Create a dedicated service account for the runner rather than personal accounts.
- Block interactive login if policy permits; avoid users holding personal production SSH keys or desktop sessions.
- Restrict read/write permissions to runner directories, caches, working directories, and logs.
- Withhold unnecessary `sudo`/administrator privileges.
- Prevent the runner user from altering host security settings, firewalls, cloud agents, or secret managers.
- Keep host audit/monitoring privileges independent of the runner user.
- Avoid running multiple runners from different trust zones on the same machine.

On Linux Shell, even a non-root user can read **any data that user is permitted to read** and modify **any file that user can write**. Thus least privilege is necessary, yet **does not replace workload isolation**.

### 7.2. Host Hardening

| Area | Control direction |
| --- | --- |
| OS/kernel | Security patches, approved package sources, tested updates. |
| Docker/container runtime | Version patches, plugin restrictions, trusted images, scanning, daemon controls. |
| SSH/RDP | Only authorized ops accounts; MFA/bastion/VPN per organization. |
| Firewall | Minimal inbound; outbound governed by allowlists/job requirements. |
| DNS/proxy | Prevent untrusted jobs from hitting internal resources or metadata endpoints unintentionally. |
| Service account | No admin/sudo; file permissions per least privilege. |
| Volume/storage | Quotas, cleanup, encryption at rest where needed, never mount staff home dirs. |
| Logs/monitoring | Secure collection, restricted viewing rights, alerts on anomalous behavior. |
| Runner registration | Guard secrets/UUIDs/credentials, audit unused runners, disable when suspect. |
| Recovery | Golden images/VM templates; destroy and rebuild hosts when trust is compromised. |

**Never co-locate runner hosts with production databases or admin bastions.** When build systems execute untrusted code, the cost of separating machines is far smaller than letting that code touch production systems.

## 8. Docker Socket, Privileged Mode, and Mounts: Dangerous Boundaries

### 8.1. Why Is the Docker Socket Sensitive?

On Linux, the Docker socket typically lives at `/var/run/docker.sock`. Any principal allowed to control the Docker daemon can instruct it to spawn containers, bind-mount filesystems, or run commands with the daemon's host privileges. Therefore, **Docker socket access must be treated as very high host privilege**, not a harmless build convenience.

**Never grant the host Docker socket to containers running untrusted PR code.** If a Linux Docker runner needs the socket to orchestrate containers, separate the **runner's internal control rights** from **build workload permissions**. Merely knowing a runner “runs inside Docker” is insufficient to claim script authors cannot affect the host.

### 8.2. Configurations Requiring Control

- Avoid `--privileged` for untrusted jobs/containers.
- Never mount the root filesystem, `/etc`, `/home`, `~/.ssh`, secret folders, or host credentials into builds.
- Never share one host Docker daemon and runtime socket across differing trust zones.
- If Docker builds are needed, evaluate dedicated per-zone Docker services/daemons, isolated dedicated VMs, or managed build services.
- Never expose the Docker API over unauthenticated TCP, especially on interfaces reachable from jobs.
- Avoid adding the runner user to the host Docker group without clear need and risk governance.
- Apply container runtime policies—seccomp/AppArmor/SELinux, user namespaces/rootless—**when supported and tested with the Bitbucket runner**.
- Never assume Atlassian-hosted Pipelines Docker restrictions apply identically to self-hosted runners.

**Operational note:** Some official Docker runner setups require daemon access for the **runner control process**. Never blindly delete essential socket mounts from setup commands and assume the runner still operates. The secure approach is **separating hosts/execution by trust zone, auditing daemon access, and constraining build workloads**—not toggling flags without understanding architecture.

### 8.3. Read-Only Checks to Inventory Risks

On an **authorized test machine**, an admin can run read-only Linux checks:

~~~bash
id
whoami
pwd
uname -a

# Check if socket is visible without interacting with the Docker daemon.
if [ -S /var/run/docker.sock ]; then
  echo "Docker socket visible: review trust boundary"
else
  echo "No local Docker socket at the default path"
fi
~~~

This is merely an **indicator check**, not proof of complete isolation. Docker may use custom socket paths, proxies, or network endpoints; jobs may still have internal network reachability without a socket. Never run host-exploitation tests, read real secrets, or launch privileged containers to “prove” vulnerabilities on production infrastructure.

## 9. Shell Runners: Preventing State Leaks Across Runs

### 9.1. Consequences of Direct Host Execution

Atlassian describes Linux Shell runners as running Bash directly on the host. Runners **attempt to delete the build directory after each step**, yet scripts can:
- Install global packages or edit PATH and system libraries.
- Create files outside the working directory.
- Spawn background processes that outlive the step.
- Modify home directories, shell profiles, or shared caches.
- Leave temporary data containing credentials in unmanaged locations.
- Affect subsequent tests and builds on the same machine.

Therefore, **shell runners are not safe multi-tenant environments for mutually untrusted teams**.

### 9.2. Controls When Shell Runners Are Unavoidable

- Accept only approved workloads from policy-compliant repositories/branches.
- Run under a dedicated, least-privilege user.
- Dedicate a VM/host to a single trust zone; avoid co-locating with admin/production systems.
- Never keep permanent SSH keys/cloud credentials in the runner user's home directory.
- Separate `HOME`, cache directories, and workspaces per job where architecture permits; verify cleanup.
- Enforce disk, memory, process/time, and log quotas.
- Do not rely solely on automatic cleanup; inspect lingering processes and files per runbook after steps.
- For high risk, **destroy and recreate the VM** instead of trying to scrub a host that ran untrusted code.
- For macOS signing or Windows builds needing specialized tools, protect keychains/cert stores and dedicate machines exclusively to release pipelines.

**Never route fork PR builds onto a Linux Shell runner holding signing keys, SSH keys, or cloud credentials**, even if secured variables are omitted from that step: host-executed code can inspect data already saved on the machine.

### 9.3. Do Not Use Caches as Security Boundaries

Atlassian notes caches on shell runners may not be purged at the end of every step, risking disk growth and residual data. Caches should hold **re-downloadable dependencies**, never tokens, credentials, or sensitive artifacts. You should:
- Partition caches by OS/toolchain/trust zone.
- Control read/write permissions and TTLs.
- Scan for sensitive contents before sharing caches.
- Avoid feeding caches from untrusted PRs into release pipelines.
- Maintain wipe/recovery procedures and ensure cold builds still pass.

## 10. Secret Masking Does Not Prevent Malicious Code from Reading Secrets

Bitbucket provides **secured variables** to mask values in logs, yet any secret supplied to a step can **be used by scripts inside that step**. An untrusted build script is not stopped from reading a variable just because the log UI displays asterisks. Atlassian also warns repository variables can be accessed by anyone with write permissions via pipeline scripts.

### 10.1. Classifying Credentials by Risk

| Credential | Where to use | Where NOT to use |
| --- | --- | --- |
| Read-only dependency registry token | Install steps needing private packages; short-lived if available. | Global publish tokens exposed to every PR. |
| Repo read token | Cloning authorized dependencies. | Unnecessary write/admin privileges. |
| Dedicated deploy SSH key | Protected deployment steps with narrow target privileges. | Shared runner user home or repo variable on unapproved PRs. |
| Temporary cloud IAM credentials | Deployments using OIDC/roles bound to repo and environment. | Long-lived host keys or PR build jobs. |
| Signing keys/certificates | Signing services/HSMs or isolated release runners. | Shared shell hosts running PRs across repos. |
| Runner registration credentials | Runner control plane and administrators only. | Build scripts, logs, or artifacts. |

### 10.2. Prefer Short-Lived OIDC Over Static Long-Lived Keys Where Suitable

Bitbucket Pipelines supports OIDC so a step receives an identity token; resource servers like AWS/GCP/Vault can exchange it for temporary credentials. Atlassian documentation allows restricting access at the resource server by **repository, deployment environment, and matching claims**.

~~~yaml
# Illustrative snippet: OIDC token used only in deployment step.
- step:
    name: Deploy approved artifact
    deployment: production
    oidc: true
    runs-on:
      - self.hosted
      - linux
      - ci.production
    script:
      - ./scripts/ci/deploy-approved-artifact.sh
~~~

**Do not assume `oidc: true` alone is secure.** Verify on the cloud IAM side:
- Do issuer and audience match the Bitbucket Pipelines provider?
- Are repository UUID and **environment UUID** enforced accurately?
- Are tokens short-lived and roles restricted to required actions?
- Do deployment permissions limit who can trigger the step?
- Are staging and production roles separated?
- Does the script consume **approved artifacts** rather than rebuilding untrusted source at deploy time?

If IAM permits every pipeline in a workspace to assume the production role based solely on issuer, OIDC can still be misused.

Source: [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/), [Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/).

### 10.3. When Private SSH Keys Are Unavoidable

- Generate keys **dedicated to Pipelines**; never reuse personal keys.
- Grant only target permissions strictly required; favor short-lived or revocable keys.
- Never leave keys in the runner user's `~/.ssh` or persistent caches.
- If keys are materialized inside the build directory, set strict file permissions and delete them per procedure; still evaluate risks if cleanup fails.
- Verify SSH host keys from trusted sources before connecting; never disable host key checking.
- Upon suspected exposure, revoke and rotate immediately.

Source: [Linux Shell runners — SSH key limitations](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/).

## 11. Isolating Runner Networks from Internal Systems

Even a container blind to the host filesystem can reach services over the network if routes are open. Runners are particularly dangerous when placed in subnets housing production databases, internal registries, metadata services, or admin APIs.

### 11.1. Network Segmentation

~~~mermaid
flowchart LR
    U["Untrusted PR runner"] --> E["Approved package registry / Bitbucket egress"]
    U -. "Deny by default" .-> P["Production network"]
    T["Trusted test runner"] --> S["Staging services"]
    T -. "No direct prod access" .-> P
    R["Production deploy runner"] --> A["Scoped deployment API"]
    A --> P
~~~

Recommended policies:
- **Untrusted runner subnet:** allow only HTTPS to Bitbucket, approved package registries, and required test services; block DBs and production.
- **Trusted integration subnet:** may reach staging/test environments but holds no production credentials.
- **Production runner subnet:** reach only approved deployment endpoints; isolated from unrelated repositories.

Enforce via firewalls/security groups/network policies **outside the workload**. An environment variable inside a script like `NO_PROD_ACCESS=true` will not stop scripts from making network calls.

### 11.2. Egress Is Also a Data Exfiltration Path

If a job receives secrets while enjoying unrestricted Internet egress, **log masking cannot stop data from leaving the machine**. Reduce both:
1. Withhold unnecessary secrets from the start.
2. Restrict permitted network destinations, proxies, DNS, and control artifact/log downloads.
3. Monitor anomalous traffic (volume, destination, timing).
4. Audit whether dependency managers fetch code from unexpected registries.
5. Consider controlled package caches/mirrors instead of letting builds run arbitrary remote download scripts.

Blocking egress must account for actual needs of the Bitbucket runner, image registries, package managers, and integrated APIs; never lock down all networking blindly and misclassify an offline runner error as something else.

## 12. Managing Images, Dependencies, and Provenance

Runners can encounter unreviewed code via **pipeline scripts, images, or dependencies**. Therefore:
- Pin images by verified **digest**; `latest` tags mutate over time.
- Commit lockfiles and verify dependency integrity and provenance.
- Use organization-approved mirrors/registries and policies for external sources.
- Restrict scripts that fetch and execute unverified remote code over the network.
- Scan images and dependencies; apply patches regularly.
- Never let PR jobs publish packages/images into production registries.
- Preserve artifacts, checksums, and commit SHAs; verify exactly which artifact was tested and deployed.
- Control who can modify YAML, Dockerfiles, dependency lockfiles, and deployment scripts.

Secure runner configuration **cannot fully compensate** for malicious dependencies if those dependencies run with privileges able to read secrets. Combine supply-chain controls with execution boundaries.

## 13. Hardening the Runner Lifecycle: Create, Run, Clean, Recreate

### 13.1. Before Registering a Runner

1. Define owner, repository/workspace scope, and trust zone.
2. Choose runtime by real need; prefer Linux Docker for containerizable workloads rather than defaulting to Shell.
3. Pick a dedicated host/VM free of user documents or production data.
4. Patch OS/runtime and install runner tools per official documentation.
5. Audit filesystem permissions, service accounts, network egress/inbound, and cloud IAM.
6. Create runner registration credentials via the admin UI; never paste tokens into tickets/chats.
7. Record inventory: host ID, runner UUID, labels, repo owner, image/runner version.
8. Register the runner in the right scope; confirm online state and displayed labels.

### 13.2. During Step Execution

- Identify commit SHA/PR event and actor.
- Use only runners matching the trust zone.
- Cap execution time, resources, concurrency, and log/artifact sizes.
- Prevent steps from reading host secrets or sensitive networks.
- Monitor runner processes, containers, disk, and network.
- Withhold permissions to alter runner config/daemon from scripts.
- Detect unexpected behavior and maintain capability to cancel jobs.

### 13.3. After Step Completion

- Verify build directories are cleaned per runner type.
- Ensure caches/artifacts do not contain secrets or sensitive outputs.
- For shell runners, inspect lingering background processes, temp files, user homes, and service side effects.
- Purge temp files/credentials per procedure; never rely solely on automatic cleanup.
- Upon suspected malicious execution, **isolate and recreate the host/VM** instead of merely wiping the workspace.
- Log outcomes, operator, and secret-free records.

### 13.4. Updating and Decommissioning

- Follow runner changelogs and update versions through tested change processes.
- Never cling to an outdated runner solely because a script “still works”; verify compatibility.
- When retiring a runner, stop accepting jobs, revoke registration credentials, decommission the host/VM securely, and ensure no secrets/caches remain.
- When moving hosts or workspaces/repositories, reissue scoped credentials; never copy an entire working directory holding tokens into a new environment.

Source: [Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/), [Troubleshoot runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/).

## 14. Alerting and Runner Incident Response

### 14.1. Signals Worth Monitoring

| Signal | Why concerning | Initial action |
| --- | --- | --- |
| Runner idle yet host shows unknown processes | Leftover process from prior step or unexpected actor. | Isolate, preserve log evidence, assess host. |
| Outbound traffic to unknown domains | Job may fetch unapproved code or exfiltrate data. | Inspect proxy/network logs, restrict egress. |
| Files modified outside build directory | Shell step mutated host or mount permissions too broad. | Stop related jobs, audit permissions and scope. |
| Unusual Docker daemon/socket usage by workload | Risk of container escape. | Isolate host, review daemon and container permissions. |
| Token used outside pipeline runtime | Credentials may be leaked/stolen. | Revoke/rotate, audit token usage. |
| Pipeline auto-deploys from unreviewed PR | Trust zone/deployment permissions misconfigured. | Halt deploy pipeline, investigate trigger conditions. |
| Cache holds unexpected data or suspect files | Cache poisoning, cross-run contamination. | Quarantine cache, rebuild from trusted source. |
| Outdated runner version or unpatched host | Risk of exploiting known vulnerabilities. | Schedule patching or host replacement. |

### 14.2. Safe Ordered Response Workflow

1. **Stop scheduling** new jobs onto the suspect runner; halt pipelines/runners per ops authority if needed.
2. **Isolate network** from production environments and sensitive assets.
3. **Preserve appropriate evidence**: runner logs, Bitbucket pipeline ID, commit SHA, image digest, host events, IAM audits, network logs—without leaking secrets during extraction.
4. **Determine blast radius**: which repositories/branches/PRs ran, which secrets were supplied, which artifacts/caches were reachable, what networks were open.
5. **Revoke/rotate credentials** potentially exposed; audit IAM roles, SSH keys, access tokens, and runner registration credentials.
6. **Rebuild a clean host/VM** from an approved image rather than trusting workspace deletion to remove all traces.
7. **Re-run security verification**, confirming host privileges, sockets, egress, and deployment policies before reopening the runner.
8. **Post-incident review** of root cause; strengthen branch/review/checks and update runbooks.

Never “remediate” by granting more admin rights, enabling privileged mode, or opening networks wide just to get pipelines running again. When security compromise is suspected, coordinate with Security/Infra teams per organizational policy.

## 15. Non-Destructive Isolation Testing

To evaluate configuration, **you never need to upload real attack code** onto a runner. Use an authorized test repository and test machine, representative accounts/permissions, and read-only checks.

### 15.1. Boundary Check Using Read-Only Commands

In a secret-free Linux test step:

~~~bash
set -eu

echo "=== Identity ==="
id
whoami

echo "=== Workspace ==="
pwd
git rev-parse --show-toplevel
git rev-parse HEAD

echo "=== Runner type indicators ==="
uname -s

# Only checks whether default socket is present.
if [ -S /var/run/docker.sock ]; then
  echo "CHECK: Docker socket is visible; review permissions"
else
  echo "CHECK: No default Docker socket visible"
fi
~~~

This is a **signal check**, not proof that the runner lacks other paths to the daemon, host filesystem, or internal network. Before deployment, pair this with host configuration audits by administrators and firewall/IAM policies outside build scripts.

### 15.2. Positive and Negative Test Matrix

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T1** | Unmerged PR opened on test repository. | Runs in trust zone A; cannot use `ci.production` runner. |
| **T2** | PR author edits `bitbucket-pipelines.yml` to select privileged label. | Repo/runner/deployment/IAM config blocks production rights; labels are not authorization. |
| **T3** | PR modifies package dependency. | Code runs in an environment lacking production secrets; lockfile/source checked. |
| **T4** | Linux Docker step checks host socket/files read-only. | No unnecessary host surface exposed; mount settings audited. |
| **T5** | Linux Shell step creates test data inside build directory. | Data cleaned per policy; does not affect next run. |
| **T6** | Shell test creates a file outside build dir **in an authorized dedicated test dir**. | Clearly demonstrates cleanup does not cover it automatically; remove test environment afterward. |
| **T7** | PR code tries to use production credentials without entitlement. | No path to production secrets/roles in Zone A. |
| **T8** | Zone A job connects to an unauthorized internal test endpoint. | Firewall blocks per policy; test only against authorized hosts/ports. |
| **T9** | Reviewed `main` build runs in Zone B. | Has minimal staging access; lacks production IAM role. |
| **T10** | Unauthorized user attempts custom production deployment. | Rejected by deployment permissions or equivalent policy. |
| **T11** | Production step uses OIDC with wrong repo/environment claim. | Cloud IAM denies credential issuance. |
| **T12** | Runner disconnects or is retired. | Step queues/fails per config; never falls back to unapproved machines. |
| **T13** | Cache/artifact contains test file (non-secret) from another run. | Does not leak across trust zones; data isolated or purged per policy. |
| **T14** | Runner host replaced from golden image. | Valid jobs rerun cleanly without relying on residual data from old host. |

**Never test by reading real tokens, mounting production filesystems, spawning privileged containers, or trying to break security on live working hosts.** Negative tests must use **simulated environments and authorized endpoints**, never attempting to exploit an actual exfiltration channel.

## 16. Case Exercise: Payments API

### 16.1. Scenario

The Payments team owns Bitbucket workspace `acme-engineering`, repository `payments-api`, and a self-managed Linux Docker runner positioned near staging services. Some members want to use the same runner to:
- Run unit tests from external PRs.
- Run integration tests from `main`.
- Publish artifacts and deploy to production.

Currently, the team uses a shared workspace runner, unpinned image tags without digests, long-lived cloud credentials in repository variables, and CI scripts permitted to call numerous internal network services.

**Goal:** Redesign so untrusted PRs cannot touch sensitive environments while keeping robust CI and safe releases.

### 16.2. Practice Tasks

1. **List untrusted inputs:** fork PRs, repo branches, dependencies, Dockerfiles, and CI scripts.
2. **Draw trust boundaries:** Zone A for PRs, Zone B for integration, Zone C for releases; assign owners.
3. **Classify runners:** explain how Linux Shell differs from Linux Docker and why Docker is not a perfect boundary.
4. **Plan scopes:** propose repository runners for groups with differing risks; avoid shared workspace runners holding broad rights.
5. **Define labels:** e.g., `ci.trusted` and `ci.production` on suitable runners while specifying **non-label** controls enforced separately.
6. **Revise YAML configuration:** default PR validation runs off sensitive hosts; `main` integration tests on Zone B runner; production deploy in Zone C with deployment permissions.
7. **Minimize credentials:** migrate static cloud keys to repo/environment-bound OIDC short-lived roles; withhold production secrets from PRs.
8. **Reduce attack surface:** strip host Docker socket, privileged mode, and sensitive filesystem/mounts from build containers.
9. **Segment networks:** let Zone A reach only Bitbucket/registries and approved test assets, blocking production.
10. **Improve reproducibility:** pin image digests, lock dependencies, build artifacts from commit SHAs, and verify checksums.
11. **Design cleanup:** isolate caches, working directories, logs, ephemeral VMs, or host rebuilds; document shell cleanup limits.
12. **Execute test matrix:** verify at least T1, T2, T7, T9, T10, and T11 in authorized environments.
13. **Prepare incident runbook:** stopping runners, preserving evidence, rotating tokens, rebuilding hosts.
14. **Document results:** diagrams, test YAML, permission tables, read-only evidence, and rollback plans.

### 16.3. Evaluation Criteria

| Criterion | Met when |
| --- | --- |
| **Boundaries** | Unapproved PRs never run on production hosts or trust zones holding production secrets. |
| **Runtime types** | Accurately explains Linux Docker vs. Shell/Windows/macOS and side effects. |
| **Host privileges** | Runner user has no unnecessary admin/sudo; filesystems/mounts restricted. |
| **Docker** | No daemon/privileged access granted to untrusted code; residual risk understood. |
| **Networking** | Firewalls/egress block production assets from Zones A/B. |
| **Credentials** | No permanent production keys in PRs; OIDC IAM roles strictly scoped. |
| **Runner dispatch** | Scopes and labels accurate; labels never treated as authentication. |
| **Code quality** | PRs still pass reviews, merge checks, and unit/security tests. |
| **Operations** | Includes cleanup, patching, monitoring, incident response, and recovery. |
| **Evidence** | Provides test matrix and sanitized logs; no live host exploitation attempted. |

## 17. Common Misconfigurations and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Step searches for runner then queues/fails. | No online runner matches all labels or runner is busy. | Check runner scope, state, and `runs-on`; never pick production runners just to "get it running." |
| PR executes on privileged host. | Shared workspace runner used; YAML/branch permissions unprotected. | Segregate runners by trust zone, lock down deployment and Git permissions. |
| Linux Shell step finishes yet files outside build dir remain. | Cleanup only attempts to wipe build dir; external side effects persist. | Use dedicated hosts/ephemeral VMs, review scripts, enforce cleanup policies. |
| Docker step cannot see host files. | Linux Docker runner restricts direct host access by default. | Use artifacts/services appropriately; never mount host root as a quick fix. |
| Runner sees Docker socket inside workload. | Overbroad mount/proxy/daemon or workload holds Docker access. | Audit daemon, mount, and network rights; separate high-risk hosts. |
| Docker command denied. | Different runner/runtime type, missing socket, or Docker service unsupported. | Verify runner type and docs; never enable privileged mode unconditionally. |
| Credential masked in logs yet script still uses it. | Secured variables only mask output; they do not block step access. | Withhold secrets from untrusted workloads; use deployment scoping/OIDC. |
| PR code can reach internal databases. | Overly permissive network segment/egress policy. | Relocate runner, enforce firewall blocks, provision dedicated test assets. |
| Subsequent build broken by prior build. | Shell side effects, shared cache, or background processes. | Isolate environments, rebuild runners/VMs, audit cleanup. |
| CI green yet security checks bypassed. | Branch checks skipped, test script altered, or scanner skipped. | Review YAML/scripts, inspect real build statuses/merge checks. |
| Runner offline after update. | Incompatible runtime/runner version, firewall, registry, or resources. | Inspect runner logs, network state, versions, and prerequisites. |
| Job fails to deploy despite runner carrying label. | Missing deployment permissions/IAM trust or mismatched environment claim. | Fix scoped permissions; never treat labels as privileges. |
| Production key previously saved on shell host. | Host uncleaned and PR steps ran under same user. | Revoke/rotate key, isolate/rebuild host, investigate blast radius. |
| Release artifact altered between build and deploy. | Lacks checksum/provenance; rebuilt during deploy. | Pin SHA/digest, verify signatures/checksums and registries. |

**Diagnostic order:** runner type → who can trigger step → runner scope/labels → host/Docker privileges → secrets → network → cleanup/cache → merge/deployment policies → audit.

## 18. Secure Deployment Checklist

**Design and permissions**
- [ ] Code inputs from PRs/forks/branches/dependencies classified by trust level.
- [ ] Separate runner zones established for PR validation, integration, and production.
- [ ] Repo vs. workspace runner chosen according to risk.
- [ ] Runner labels never used in place of authorization.
- [ ] Branch restrictions, PR reviews, and merge checks configured and verified.
- [ ] Only authorized personnel administer runners and deployments.

**Host, container, and network**
- [ ] Linux Shell/Windows/macOS shells not assumed clean build environments by default.
- [ ] Linux Docker audited for sockets, mounts, privileged mode, services, and images.
- [ ] Host account running the agent lacks unnecessary admin privileges.
- [ ] OS, runtime, and runner versions tracked and patched.
- [ ] Network segmented with egress policies; PRs kept away from production.
- [ ] Resource limits, disk quotas, monitoring, and VM teardown capability in place.

**Secrets and data**
- [ ] Untrusted PRs receive no production secrets.
- [ ] Secured variables understood as log masking, not blocking script reads.
- [ ] Deployment credentials narrowly scoped and short-lived, preferring OIDC where applicable.
- [ ] OIDC trust policy strictly binds repository/environment/audience.
- [ ] No SSH keys/credentials stored in home dirs/caches/artifacts/logs.
- [ ] Images/dependencies pinned and verified; artifacts bound to SHA/digest.

**Operations**
- [ ] Procedures defined for shell workspace/cache/temp cleanup and host recreation.
- [ ] Negative test matrix verified in approved environments.
- [ ] Verified unauthorized users cannot trigger production deployments.
- [ ] Security logs, alerts, and suspected-compromise response plan ready.
- [ ] Clear owners, policy updates, and periodic review cadence assigned.
- [ ] Residual risks of containers and self-hosted infrastructure documented.

## 19. Atlassian References

1. [Bitbucket Cloud — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): runner types, repo/workspace scopes, isolation capabilities, and limits.
2. [Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/): container environment, runner working directory, and host file access limits.
3. [Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/): direct host execution, shared state, incomplete cleanup, SSH key risks.
4. [Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, runtime labels, and custom labels.
5. [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/): registration, repository/workspace runner management, and labels.
6. [Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/): Docker service and differences between cloud-hosted/self-hosted restrictions.
7. [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables, masking, deployment variables, and credential protection.
8. [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): identity tokens, IAM trust restrictions by repository/environment.
9. [Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/): IAM role examples and OIDC claim limits.
10. [Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): who may trigger deployments.
11. [Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/): logs, runtimes, runner versions, and troubleshooting.
12. [Set up runners for Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/): PowerShell runner characteristics and cache/Docker limits.

## 20. Key Takeaways

**A self-hosted runner is a CI/CD security boundary, not just a faster build box.** Linux Shell/Windows/macOS runners execute code directly on the host and can leave cross-run effects; Linux Docker provides useful container isolation yet still demands protecting the Docker daemon, mounts, networks, and images. Never run untrusted PR code on hosts holding signing keys, permanent credentials, or routes into production. Always **segment trust zones, scope repo/workspace runners carefully, run least-privilege service accounts, block unnecessary egress, scope secrets by deployment/OIDC, and govern host lifecycles**. Runner labels merely pick where jobs run—they never replace branch restrictions, code reviews, merge checks, or deployment permissions. Finally, always verify safely in dedicated environments, maintain audits, cleanups, credential rotation, and a plan to rebuild runners whenever trust in a host is undermined.
