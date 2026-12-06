# Protecting the Docker Daemon When Running Untrusted CI Workloads

A pull request from a fork can modify a `Dockerfile`, dependency installation scripts, tests, or workflows. When CI builds/tests that PR, **the PR author's code can be executed**, not merely read as data. If the runner can access a rootful Docker daemon via `/var/run/docker.sock`, whoever controls the build code can turn an "application test" job into **control over every resource managed by that daemon**. Risk does not stop at the job's container: other containers, the host filesystem, images, volumes, caches, credentials, and internal networks all belong in the threat model.

In the **CI/CD Integration** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, learners already understand Docker Engine architecture, images/containers, Dockerfiles, BuildKit, Compose, and security/deployment concerns. This lesson focuses on **protecting the Docker daemon when running untrusted CI workloads**—meaning **drawing the right privilege boundaries across PR source, CI runners, build daemons/builders, registries, and production servers**. The Docker socket is a critical control point, though not the only one: untrusted build scripts, container privileges, mounted credentials, build caches, and artifact publishing paths can create additional attack vectors.

**Learning objectives:** After this lesson, you can:

- Explain why the Docker Engine API/socket grants sweeping power, even when the CI shell runs non-root or mounts the socket `:ro`.
- Distinguish Docker-outside-of-Docker (host socket mount), Docker-in-Docker (DinD), remote daemons, dedicated BuildKit builders, and rootless Docker by their **actual privilege boundaries**, not by name.
- Design execution for untrusted PRs/forks using **isolated, single-use** runners/builders without publishing/deploy secrets or production access.
- Separate validation jobs from trusted release jobs, manage `GITHUB_TOKEN`/OIDC/registry credentials, and prevent `pull_request_target` and artifact/cache poisoning incidents.
- Inspect Docker contexts, endpoints, socket permissions, security options, volumes, and CI configurations using **read-only checks or a lab VM you own**.
- Build checklists, review rules, evidence records, and an incident runbook when a Docker daemon/runner is suspected compromised.

> **Core Principle:** For untrusted CI code, **never grant control over a Docker daemon holding critical assets**. Prioritize isolation at **a per-job or per-trust-zone VM/runner/builder boundary**, restrict credentials, networking, and shared state, and verify artifacts before publishing. A single privilege-reduction flag helps, but does not replace isolation.

## 1. Defining "Untrusted CI Workloads"

Untrusted does not mean only "public code". Any input must be treated as **untrusted relative to the pipeline's privileges** if its author has not been authorized to execute code inside that environment.

| Input Source | Why Must It Be Classified? | Typical Appropriate Privileges |
| --- | --- | --- |
| Pull request from fork/external repo | Submitter can modify source, Dockerfile, scripts, and packages | Validate on isolated runner, no release secrets |
| Pull request from unmerged internal contributor | Write access to source may be lower than deploy/registry access | Limited tests, separated from release |
| Dependency installer/`postinstall`/build plugin | Third-party code executes automatically at build/test time | Run inside PR trust zone with reduced network/secrets |
| Building Dockerfile from unreviewed branch | `RUN` steps execute inside the builder | No privileged daemon or sensitive tokens |
| Generated artifacts/caches from untrusted CI | Contents may be altered or disguised | Never promote straight into trusted releases |
| Issue/PR title, branch name, workflow inputs | Can inject dangerous characters into shells/paths | Treat as data with validation and quoting |
| Protected branch/release post-approval | Has review controls, though compromised dependencies remain possible | Trusted builder and scoped publish credentials |

**Key point:** Not every commit inside a private repo is trusted to run with cloud-admin keys. Those permitted to open PRs may **differ** from those permitted to merge, administer runners, or publish images. Review/branch rules must define when a revision transitions from untrusted to trusted.

### 1.1. Data Flow and Boundary Diagram

```mermaid
flowchart TB
    PR["Fork / untrusted PR<br/>Dockerfile, scripts, deps"] --> VALID["PR validation job"]
    VALID --> RUNNER["Isolated ephemeral runner"]
    RUNNER --> BUILDER["Ephemeral builder / daemon<br/>contains no host secrets"]
    BUILDER --> REPORT["Tests / scan report<br/>not a release image"]
    REPORT --> REVIEW{"Review + protected merge?"}
    REVIEW -->|No| FIX["Fix or reject"]
    REVIEW -->|Yes| MAIN["Approved commit SHA"]
    MAIN --> RELEASE["Trusted release runner / builder"]
    CREDS["Short-lived scoped credentials"] --> RELEASE
    RELEASE --> IMAGE["Verified image digest + evidence"]
    IMAGE --> REG["Release registry"]
    REG --> DEPLOY["Deployment gate"]
```

**There is no arrow** from the PR runner to production's Docker socket, writable trusted release caches, deploy credentials, or privileged APIs of hosts running live services.

### 1.2. Three Distinct Risk Categories

1. **Host/daemon compromise:** CI code seizes Docker control or exploits the kernel/runtime to manipulate the host.
2. **Credential/data compromise:** CI code reads PATs, cloud tokens, SSH keys, private source, volumes, caches, or other jobs' data.
3. **Artifact compromise:** CI code alters images, tags, SBOMs/provenance, caches, or artifacts consumed by trusted jobs.

Even when isolation prevents affecting production hosts, **an untrusted job can still tamper with its own outputs**. Promote outputs into releases only after an explicit trust transition and verification.

## 2. The Docker Daemon and Docker Socket Are Powerful Control Planes

The Docker CLI does not create containers itself; it sends requests to the **Docker Engine API**, commonly over the Unix socket `/var/run/docker.sock` on rootful Linux Engines. The daemon can create containers, networks, bind mounts, manage images/volumes, and choose runtime privileges. If the Docker daemon runs as root on the host, anyone permitted to call the full API typically holds **capabilities equivalent to host root**.

```mermaid
flowchart LR
    JOB["CI job process<br/>UID 10001 or host user"] --> SOCK["Docker API socket"]
    SOCK --> DAEMON["Rootful dockerd on host"]
    DAEMON --> C1["Create new container"]
    DAEMON --> M["Request host bind mounts"]
    DAEMON --> V["Read/modify volumes, images"]
    DAEMON --> N["Networking, privileges, lifecycle"]
```

The request-sending process inside the CI container **need not run as UID 0**; the issue is **the privileges with which the daemon acts on the API caller's behalf**. Consequently, Docker API access is a **separate security boundary** from the CI container's user and Linux capabilities.

### 2.1. Four Dangerous Misconceptions

| Claim | Reality |
| --- | --- |
| "The runner is non-root so it cannot take over the host" | If the runner accesses a rootful Docker socket/API, the daemon still runs as host root |
| "Mounting the socket `:ro` means read-only container viewing" | `:ro` restricts filesystem modifications on the mount per FS semantics; **it does not filter HTTP requests sent over an opened Unix socket** |
| "Only `docker build`, no `docker run`, so it's safe" | Dockerfile `RUN`, install scripts, and BuildKit workers still execute code; if the job holds Docker API access, it can call other APIs too |
| "The Docker daemon is on another machine so localhost is safe" | A remote Docker API still holds full privileges on **the daemon host**; SSH/TLS secures transport/auth without applying per-endpoint least privilege |

### 2.2. A Read-Only Bind Mount of the Socket Is Not a Read-Only API

Configuration **not recommended for untrusted CI**:

```yaml
# RISKY EXAMPLE — do not deploy on shared or production hosts.
services:
  ci-job:
    image: example/ci-image:1.0
    user: "10001:10001"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Process UID 10001 might lack permission to connect to the socket due to file mode/group/ACLs; however, **if it can connect**, the `:ro` suffix **does not make the Docker API "read-only"**. A Unix socket is a communication channel; requests such as create/start/remove are messages sent to the daemon, not filesystem edits to the socket mount.

**Never attempt to exploit a Docker socket** on someone else's machine to prove this point. You can demonstrate the risk level via **auditing configuration, socket ownership, Docker context, and API permissions**.

### 2.3. The `docker` Group Differs from Rootless Mode

On Linux, a host user can run `docker ps` **without `sudo`** because membership in the `docker` group grants access to the rootful Docker socket. Docker Docs emphasize that this group grants root-equivalent privileges. This is **not Rootless Docker**.

```bash
# READ-ONLY on an authorized Linux host to inspect:
id
ls -l /var/run/docker.sock
docker context show
docker info --format '{{json .SecurityOptions}}'
```

If `docker info` lists rootless in Security Options (on a supporting daemon), that indicates the **daemon runs Rootless**, not merely a non-root CLI user. Conversely, a context named `rootless` is only a label; verify the actual endpoint and daemon.

### 2.4. Impacted Assets Extend Beyond the CI Container

When **sharing a daemon** with other applications, the API can manage:

- Other containers/services on the host, including production apps.
- Named volumes/bind mounts and data used by other daemons/containers.
- Local image stores and caches potentially containing private code or build outputs.
- Networks, container connectivity, port publishing, and runtime options.
- Credential/mount sources associated with privileged workloads on that daemon.

Thus one cannot claim "CI runs inside a container so it only affects that container" while CI controls the Docker API. **Separating Docker daemons from production and separating jobs by trust zone** is the starting point, not an optional performance tweak.

## 3. Distinguishing Host Root, Container Root, and Docker API

| Setting | What Risk Does It Reduce? | What Does It Still Fail to Solve? |
| --- | --- | --- |
| Dockerfile `USER 10001` / `docker run --user` | Container process does not default to UID 0 | **Does not** make a rootful daemon rootless; does not restrict API once socket access exists |
| Drop Linux capabilities | Reduces process/container capabilities | Does not turn an accessible Docker API into read-only |
| `no-new-privileges` | Restricts kernel privilege escalation via `execve` | Does not revoke daemon API access or present credentials |
| `read_only: true` on rootfs | Reduces writable image filesystem | Does not block writable binds/volumes or Docker API requests |
| `userns-remap` | Maps container UID 0 away from host UID 0 for certain operations | Docker daemon **still runs rootful** |
| Docker **Rootless mode** | Daemon and containers run without host root via user namespaces | Anyone controlling the socket still controls all resources of that user daemon; jobs sharing it are not isolated |
| SSH/mTLS for remote Docker API | Secures transport and authenticates client per config | Authenticated clients may still hold **very broad API rights** |
| Authorization plugin/broker | Can restrict a subset of requests/operations | Only as strong as enforced policy without bypass paths |
| Dedicated VM/runner/daemon per untrusted job | Isolates host resources/daemon state across jobs | Job can still trash its own environment and exfiltrate any secrets/network granted to it |

**A single hardening flag does not replace a trust boundary.** Ideally, untrusted jobs run inside disposable sandboxes, share no data/credentials/builder state with critical jobs, and cannot reach privileged daemons in other environments.

## 4. Docker API Paths a CI Job Might Reach

Do not look only for `/var/run/docker.sock`. A CI container/job can connect to Docker Engine through:

- Unix socket bind mount (Docker-outside-of-Docker).
- **Host user in the `docker` group** allowed to open the local socket.
- `DOCKER_HOST` pointing to `tcp://...` or `ssh://...`; CLI/SDK sends commands to a **remote daemon**.
- A Docker CLI context set as default or passed via `--context`.
- Client certificates/keys in `DOCKER_CERT_PATH`, tokens/SSH agents, and credential helpers.
- A Docker API proxy or build broker forwarding a subset of requests.
- Rootless daemon sockets typically at `/run/user/<UID>/docker.sock`.
- Buildx builders with `docker-container`, `remote`, or cloud drivers; the **BuildKit executor** has its own security boundary to inspect.

### 4.1. Inspect Contexts/Endpoints Without Mutating State

```bash
docker context ls
docker context show
docker context inspect "$(docker context show)"
docker version
docker info --format 'server={{.ServerVersion}} name={{.Name}}'
docker buildx ls
```

**Note:** `docker context inspect` may reveal host endpoints, TLS/config paths, or internal metadata. Do not paste raw output into public issues. `docker buildx ls` lists configured builders, but does not by itself prove which backend a workflow uses if the workflow overrides builder or context.

### 4.2. Environment Variables That Can Redirect the Target Daemon

```bash
# Print only variable names or whether they are set; avoid printing secret values:
for name in DOCKER_HOST DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH; do
  if printenv "$name" >/dev/null; then
    printf '%s=set\n' "$name"
  else
    printf '%s=unset\n' "$name"
  fi
done
```

This example uses Bash on a POSIX host with `printenv`. When `DOCKER_HOST`/`DOCKER_CONTEXT` is set, verify precedence rules for your CLI version and exact job environment; **do not assume `docker context show` reflects every per-command override**. Build scripts may also use SDKs or set endpoints directly.

### 4.3. Risks of Exposing TCP Docker API

Docker Docs warn against exposing an unprotected TCP Docker API. **Never configure `dockerd -H tcp://0.0.0.0:2375`, `chmod 666 docker.sock`, or disable TLS to "fix CI permission errors".** Remote daemons should be administered over SSH or mutual TLS per policy and network allowlists, yet that **still grants strong daemon control**.

Port `2376` is conventionally used for TLS; anyone holding a valid client certificate accepted by the daemon **can wield broad API power**. Protect private keys/certs as privileged credentials, rotate on suspected exposure, manage the CA, and never expose them to untrusted jobs.

## 5. Docker-outside-of-Docker (DooD): Convenient, Not a Sandbox

**DooD** runs the Docker CLI/build scripts inside a job container while **using an external daemon**, commonly by mounting the host's `/var/run/docker.sock`.

```text
Linux CI host (rootful dockerd)
  |
  +-- Docker Engine socket /var/run/docker.sock
  |         |
  |         +---- Docker API: creates containers/mounts/networks on HOST
  |
  +-- CI job container
            |
            +-- Docker CLI -------------+
                                      |
                   (socket mounted) ---+
```

### 5.1. Configuration Pattern Prohibited with Untrusted PR Code

```yaml
# ANTI-PATTERN EXAMPLE, read for review only; DO NOT deploy.
services:
  runner:
    image: example/ci:latest
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /home/runner/.docker:/root/.docker:ro
```

Risks include **both** the high-privilege Docker socket **and** Docker CLI credentials (`config.json`, registry auth, context cert paths), plus Docker daemon state from other jobs. Changing to `:ro` or `user: 10001` does not suffice if the API remains reachable.

### 5.2. When Is DooD Acceptable?

Some trusted operational automation requiring Docker host management may use the socket under security policy, with **explicit administrative intent, approved principals, logs/audits, restricted networks, and host separation**. However, when a task accepts **Dockerfiles/shell code from untrusted PRs**, that is a **different trust tier** and must have no path to a privileged daemon.

**Rule:** If a job runs untrusted source, hide privileged host sockets from it; if a job must access the daemon, that job must never execute untrusted code and must accept only validated inputs through a narrow interface.

## 6. Docker-in-Docker (DinD): Separates the Daemon, Yet Host Privileges Matter

**DinD** runs a separate Docker daemon inside another environment, typically a service container, so the job's Docker CLI talks to that daemon over a dedicated socket or secured TCP. The difference is that the API manages a **per-job Docker daemon**, not the host daemon via direct socket bind. However, **classic DinD usually requires a privileged container or elevated kernel/mount/network rights**, and therefore **is not by itself a malware sandbox**.

```mermaid
flowchart TB
    HOST["CI host / outer Docker Engine"] --> DIND["DinD service container<br/>inner dockerd"]
    HOST --> JOB["Job container<br/>Docker CLI"]
    JOB -->|Docker API inside trust zone| DIND
    DIND --> BUILDS["Build containers / layers"]
    DIND -.-> KERNEL["Host kernel and shared host resources"]
```

### 6.1. Why Can `privileged: true` Be Dangerous?

On rootful host Docker, privileged DinD gains broader capabilities, device access, and filesystem reach than normal containers. If an attacker compromises the DinD environment and exploits the kernel/runtime or special privileges, the host boundary is threatened. **Never run untrusted PRs in privileged DinD on a machine hosting production or multi-tenant critical jobs.**

Classic GitLab CI examples using `docker:dind` on privileged runners may fit certain trusted CI environments, **but should never be copied verbatim to run arbitrary pull requests on shared runners**.

### 6.2. Is Rootless DinD Automatically Safe Enough?

Rootless DinD aims to reduce daemon privileges, yet rootless service constraints depend on the runner, kernel, cgroups, security profiles, and CI implementation. Some runners require `services_privileged` for allowlisted rootless images; that is **relaxing a boundary** that must be evaluated, not proof of "zero remaining risk".

**More trustworthy architecture for untrusted builds:** run both the runner and the daemon/build service inside a **dedicated ephemeral VM**, with no host production directory/socket mounts, no release credentials, and strict egress/resource controls; destroy the entire VM after the job.

### 6.3. DinD vs. DooD: Do Not Compare Speed Alone

| Aspect | DooD (host socket) | DinD (daemon in job/service) | Daemon/Builder in Dedicated VM |
| --- | --- | --- | --- |
| Controlled Docker API | Usually host daemon | Job's daemon | Dedicated VM's daemon/builder |
| Shared daemon state | Yes if sharing host daemon | Possibly no, depending on DinD persistence/volumes | Can be completely destroyed after job |
| Privilege risk | Very high with rootful host socket | High with privileged DinD on shared host | Reduces lateral movement when VM properly isolated |
| Secrets/caches | Easily leaked across jobs sharing daemon | Depends on volumes/cache/runner | Can be fully isolated or receive controlled cache only |
| Kernel boundary | Shared host | Usually shared host kernel | Separate VM kernel |
| Fit for untrusted PRs | **No** on privileged/shared daemons | **Not by default**; requires strict isolation | **Preferred** when infrastructure supports |

**The word "inside" in Docker-in-Docker is not a security certification.** Ask: is DinD privileged, what workloads live on the parent host, which sockets are mounted, can the network reach production, and what state/cache is reused?

## 7. Rootless Docker and `userns-remap`: Reduce Privileges Without Mixing Trust Zones

**Rootless Docker Engine** runs both daemon and containers under an unprivileged host user via user namespaces. **`userns-remap`** remaps container UIDs while the daemon **remains rootful**. **`USER` in a Dockerfile** sets only the application process user.

### 7.1. What If a PR Controls a Rootless Daemon?

An untrusted job allowed to control a rootless daemon can still:

- Create/delete containers, images, and volumes owned by that daemon.
- Read/modify host paths accessible to **the user running the rootless daemon**, per namespace/mount permissions.
- Exhaust resources, corrupt cache, and tamper with outputs of other jobs sharing that daemon.
- Read registry credentials, CI artifacts, or private source if permitted in the same user/workspace.

It typically **does not gain host root**, yet can **compromise everything owned by that rootless user**. Therefore, sharing one rootless daemon between PRs and production/publish jobs **is not sufficient isolation**.

### 7.2. Where Should Rootless Be Deployed as a Layer?

Better model:

```text
Untrusted PR #101
  -> ephemeral isolated runner/VM #101
  -> rootless daemon/builder #101
  -> no privileged secrets, separate cache

Untrusted PR #102
  -> ephemeral isolated runner/VM #102
  -> rootless daemon/builder #102
  -> no shared daemon credentials

Protected main release
  -> separate trusted runner/VM
  -> trusted daemon/builder
  -> short-lived publish identity
```

Rootless is **defense in depth** inside a separated environment, not a way for PR #101 and production to share control over one daemon.

### 7.3. Verify Rootless Rather Than Trusting Context Names

```bash
docker context show
docker context inspect "$(docker context show)"
docker info --format '{{json .SecurityOptions}}'
docker info --format 'cgroup={{.CgroupVersion}} driver={{.CgroupDriver}}'
```

Docker Rootless Docs highlight limitations depending on distro/kernel: storage/network backends, privileged host ports, user namespace policies, and cgroup v2/systemd delegation. **Never weaken sysctls, AppArmor, or `/etc/subuid` just to make a PR pipeline run**; harden hosts according to security policy.

## 8. Docker API Transport, Authorization, and the Boundary Between Both Layers

### 8.1. SSH or TLS Protects Transport, Not Request Safety

Docker supports remote daemon connections over SSH or **mTLS**. These authenticate and encrypt the channel per config; if the authenticated client is allowed full Docker API access, it still wields broad daemon control.

```text
Untrusted CI job --(SSH/TLS, authenticated)--> Rootful production dockerd
                                              |
                                              +--> privileged daemon actions
```

**Transport encryption is not per-operation API authorization.** Never place SSH private keys or mTLS client keys authorized to manage a production daemon inside jobs running untrusted source.

### 8.2. What Do Docker Authorization Plugins Help With, and Where Are Their Limits?

Docker Engine supports **authorization plugins** to allow/deny requests by principal and policy. This can serve as a control layer for trusted automation needing API access, **but is complex to configure and should not be the sole isolation layer for arbitrary untrusted build code**.

Per Docker documentation, authorization plugins govern **HTTP API requests**; special paths/protocols such as gRPC and HTTP upgrades have coverage caveats. Verify **which exact endpoints and versions are covered** and check for bypass paths; never claim "all Docker operations are read-only" just because a proxy filters a few URL paths.

### 8.3. Narrow Broker APIs with Server-Side Policy Enforcement

An alternative design: untrusted jobs hold **no Docker credentials/sockets**, sending only **validated data requests** to a dedicated build service:

```text
PR validation --> request {repository, exact_commit, build_profile}
            --> policy broker (identity, allowlist, quotas)
            --> isolated builder/VM
            --> scan/test report + untrusted artifact digest
```

The broker must never accept raw shell commands or arbitrary Docker flags passed straight to a privileged daemon. Enforce allowlists for repos/commits, build profiles, network egress, quotas, and output scopes; any privileged service executing user-supplied code must itself be isolated.

**Important:** A broker narrows **API exposure**, yet arbitrary `Dockerfile RUN` steps still execute untrusted code. The broker must provision an isolated builder sandbox rather than sitting in front of a single privileged Docker daemon holding secrets.

## 9. Binding Privileges to CI Workflow Trust Levels

| Trust Zone | Allowed Source | Docker Daemon/Builder | Credentials | Allowed Outputs |
| --- | --- | --- | --- | --- |
| PR/fork validation | Untrusted PR code, Dockerfile, dependencies | Ephemeral sandbox, no host production socket | Read-only repo or none | Test/scan report and untrusted-labeled artifact |
| Unmerged internal integration | Internal source under review | Separate from release builder; project policy | Minimal permissions, no prod deploy | CI feedback |
| Protected branch release | Exact approved merge commit | Trusted isolated builder, no shared writable cache with PRs | Short-lived publish/sign OIDC or token | Signed/digest-pinned release artifact |
| Deployment | Verified release artifact digest | No need to build arbitrary source | Deploy-only scoped identity | Monitored deployment |
| CI runner maintenance | Reviewed administrative automation only | Admin-only management plane | Separate privileged credentials, audited | Patching/rotation/policy updates |

**Trust promotion rule:** A PR build result **does not automatically become a release image** when someone clicks "merge". Build the release artifact **from the protected merged commit** on a trusted builder, binding the digest to commit, workflow identity, and evidence before deployment.

## 10. GitHub Actions: PRs vs. `push` to Protected Branches

GitHub Actions is a common Docker CI integration example. The same risks occur in GitLab CI, Jenkins, Buildkite, and other systems: **which runner context executes untrusted code, which credentials are exposed, and who owns the builder/daemon?**

### 10.1. Minimal Least-Privilege Pull Request Workflow

```yaml
# .github/workflows/pr-validation.yml — illustrative skeleton, NOT yet checking out/building.
name: PR validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    steps:
      - name: Explain the trust boundary
        shell: bash
        run: |
          echo "PR job: no production Docker socket."
          echo "PR job: no registry push or deploy secrets."
```

This is a **one-step illustrative workflow** not yet testing source. When adding checkout and build/tests:

- Use a **separate hosted/ephemeral runner** or dedicated PR VM sandbox; if the runner has a Docker Engine, it must be **that disposable VM's local daemon**, never a production socket.
- Review third-party action versions/identities; in strict pipelines, **pin verified full commit SHAs** instead of mutable tags.
- Keep `permissions` read-only; withhold cloud, registry push, deploy, or signing secrets from PRs.
- Understand how the platform handles fork PRs (read-only tokens, secret withholding, approval policy) and never relax default protections.
- Never run untrusted external code on persistent privileged self-hosted runners.

Do not copy a placeholder `uses: actions/checkout@<SHA>` expecting YAML to run; choose the **real full commit SHA** of an audited action release. The example omits action dependencies to keep focus on privilege boundaries.

### 10.2. Can PR Builds Use the Docker Engine on Hosted Runners?

**Yes**, provided the runner is a **freshly provisioned isolated VM per job** with no production Docker socket, privileged shared assets, or sensitive secrets. When a PR controls the Dockerfile, assume the job can control **that runner VM's Docker Engine** as part of the sandbox; that is no reason to ban all Docker commands in CI.

Distinguish:

```text
Acceptable after assessment:
  Untrusted PR -> disposable hosted VM -> VM-local Docker Engine
               -> no sensitive secrets -> destroy VM after job

Risky model:
  Untrusted PR -> persistent shared runner -> rootful Docker socket
               -> production/internal containers, volumes, credentials
```

**With the exact same `docker buildx build` command**, risk differs completely depending on **which daemon and host** it targets.

### 10.3. Special Warning About `pull_request_target`

The `pull_request_target` event runs the workflow in the **context of the base repository** and may receive different privileges/secrets than `pull_request`. If that workflow checks out and **executes code from the PR/fork head**, a PR submitter can exploit the privileged context.

```yaml
# CONCEPTUAL ANTI-PATTERN — do not deploy.
# on: pull_request_target
# steps:
#   - check out code at fork-controlled head ref
#   - build/test checked-out code with write-scoped token
```

If you only need to comment/label on a PR, run steps **processing validated metadata** in the privileged workflow **without checking out and executing untrusted source**. When chaining workflows, `workflow_run` must likewise validate artifacts from prior runs: **an untrusted artifact does not automatically become trusted input**.

**GitHub features/policies evolve over time and vary with org settings**; verify live event configurations, fork policies, permissions, and repository rulesets rather than assuming uniform token behavior across repos.

### 10.4. Separating Release Jobs from PR Test Jobs

```yaml
# .github/workflows/release-policy-example.yml
# PERMISSION SKELETON: login/push omitted pending approved registry setup.
name: Trusted release policy example

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-24.04
    environment: production
    timeout-minutes: 30
    steps:
      - name: Explicit trust boundary
        run: |
          echo "Release from protected main only."
          echo "Add reviewed checkout/build/sign/push in this trusted job."
```

In practice, **protect `main` with rulesets/reviews/status checks**; the `push` event alone does not prove a commit was reviewed. A trusted release workflow should add `packages: write` or `id-token: write` only in steps that truly require them, and verify token permissions per provider/registry.

**Never publish artifacts/images uploaded directly by a PR job to production** without strong attestation/identity verification architecture and explicit policy acceptance. A clearer, easier-to-audit approach is **rebuilding from the post-merge commit** inside a trusted builder.

### 10.5. Job Permissions and Artifact Promotion

| Setting | PR Validation | Trusted Release |
| --- | --- | --- |
| `contents` | `read` | `read` if checkout-only |
| `packages` | No write rights | `write` only when pushing target packages/images |
| `id-token` | Withheld by default | `write` only when OIDC attestation/exchange needed |
| Deployment environment | None | May require approvals and protected branches |
| Docker host | Ephemeral untrusted runner | Trusted isolated runner/builder |
| Registry credentials | No push token | Scoped short-lived identity |
| Cache write | Separate or restricted | Trusted cache namespaces only |
| Artifact trust | Validation output only, never promoted directly | Digest/provenance tied to approved commit |

**Remember:** a post-merge job **can still be compromised via dependencies or build scripts**. Trusted means authorized by the organization to run with specific privileges, not "guaranteed benign"; continue protecting builders, secrets, and registries.

## 11. BuildKit and Buildx: The Builder Is an Entity to Isolate

Docker Buildx is a CLI driving BuildKit to run builds. BuildKit supports multiple drivers/builder backends (e.g., `docker`, `docker-container`, and remote backends); where the builder runs need not match where the CLI runs. A job can use **Docker context A** while selecting **builder B** via `--builder` or environment configuration.

### 11.1. Three Questions When Auditing `docker buildx build`

1. **Where does the BuildKit daemon/worker actually run?** Host VM, Docker container builder, remote service, or cloud?
2. **Where are source and secrets sent?** Local contexts can stream files to a remote builder; `--secret` injects secrets into a `RUN` step.
3. **Which trust zone owns the builder/cache?** Is it shared with release jobs or private repositories?

```bash
# Read-only, does not run a build:
docker context show
docker buildx ls
docker buildx inspect
docker info --format '{{json .SecurityOptions}}'
```

`docker buildx inspect` checks the configured builder instance; read its output for driver/endpoint details. Adding `--bootstrap` can **start the builder**, so do not treat `inspect --bootstrap` as read-only. Never boot a remote production builder merely for study.

### 11.2. The `docker-container` Driver Is Not an Automatic Strong Sandbox

BuildKit runs inside a container on the host Engine, yet the **host daemon still manages that builder container**, build steps execute code, and BuildKit runs with administrator-chosen privileges/config. If a PR job already has access to the **host Docker socket**, using `docker-container` does not remove the job's ability to call the Docker API outside the builder.

Separating builder names/containers on one daemon helps manage caches and performance, **not isolate an adversary with full Docker API access on that daemon**.

### 11.3. Build Contexts and Dockerfiles Are Untrusted Input Regions

```dockerfile
# Example Dockerfile that must be treated as executable code in the builder.
FROM alpine:3.23
RUN apk add --no-cache ca-certificates
COPY app.sh /app.sh
RUN sh /app.sh
```

If a PR can modify `app.sh`, `RUN sh /app.sh` executes **PR code** at build time. Even without explicit `RUN` instructions, consider build plugins, package install hooks, remote sources, and Dockerfile frontends. Never give host secrets, sensitive mounts, or private network access to an untrusted builder.

### 11.4. Entitlements and Elevated Privileges

BuildKit supports entitlements such as `security.insecure` and `network.host` when enabled in builder/Buildx frontend config. These widen build process network/security privileges. **Never enable `--allow security.insecure`, host networking, or privileged builders for untrusted PRs just to "fix a failing build"** without a threat assessment and strong sandbox isolation.

When source demands unusually high privileges, inspect why, review dependencies/toolchains, and select a **dedicated trusted workflow** or alternative build approach rather than defaulting to production host rights.

## 12. Build Secrets: Supply Only to Required Steps in the Right Trust Zone

BuildKit supports **`RUN --mount=type=secret`** and **`RUN --mount=type=ssh`**. They are preferable to `ARG`/`ENV` for credentials because they prevent secrets from being saved **automatically** into image layers/history/provenance under intended usage.

### 12.1. Proper Secret Mount Syntax

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

RUN --mount=type=secret,id=read_only_repo_token,required=true \
    sh -eu -c 'test -s /run/secrets/read_only_repo_token && echo "token-mounted"'
```

```bash
# ONLY ON A DEDICATED LAB VM with a DUMMY token or trusted read-only credential:
# docker buildx build \
#   --secret id=read_only_repo_token,src=./dummy-token.txt \
#   -t ci005-secret-lab:local --load .
```

**Most critical point:** `--secret` **does not render an untrusted `RUN` command harmless**. Processes inside `RUN` can read the secret file and still print it, write it to outputs, or send it over the network. Therefore **never grant secrets to arbitrary PR Dockerfiles**, even though a secret mount exists for only a single build step.

### 12.2. Mistakes with `ARG`, `ENV`, and Credential Files

```dockerfile
# ANTI-PATTERNS — DO NOT APPLY:
ARG PRIVATE_TOKEN
ENV MY_TOKEN=placeholder
COPY .docker/config.json /root/.docker/config.json
```

Build arguments can surface in image history or provenance (especially `mode=max`); `ENV` persists in image config; `COPY`ing credentials bakes a layer distributable via images/caches even if deleted in a later layer. **Use secret mounts only in trusted build steps**, rotate leaked credentials, and never assume `.dockerignore` is a complete secret-management mechanism.

### 12.3. Secret Scopes

| Need | Appropriate Mechanism | Strictly Avoid |
| --- | --- | --- |
| PR tests with public deps | No tokens, or separately assessed read-only token | Registry push/admin tokens |
| Trusted build needing private packages | BuildKit secret mount with short-lived read-only token | `ARG PRIVATE_TOKEN=...` |
| SSH access to private Git repo | BuildKit SSH mount, `known_hosts`, and commit pinning | `COPY`ing private keys into image |
| Pushing release image | Trusted CI OIDC/scoped registry identity | Push token inside PR job |
| Runtime app secret | Runtime secret manager/per-service mount | Baking credentials into image |
| Signing/attestation | Identity granted only at trusted release step | Signing keys on PR runners or shared workspaces |

### 12.4. Caches and Secrets Are Intertwined

BuildKit **does not normally include secret values in cache keys**; rotating a secret can still cache-hit a step. Cache mounts/build outputs can retain sensitive data if build scripts deliberately or accidentally write secrets. Separate caches by trust zone, review build commands, and never export caches from builders handling sensitive data into namespaces readable by PRs.

## 13. Build Cache and Artifacts: Never Let Untrusted Jobs Write Trusted Inputs

Protecting CI's Docker daemon goes beyond blocking the API socket. A job lacking a production socket can still **poison artifacts/caches** if a trusted release job trusts an output writable by a PR job.

### 13.1. Easily Overlooked Storage Areas

| Component | Where Stored | When Does It Become an Attack Vector? |
| --- | --- | --- |
| Docker image cache | Local daemon/builder state | PRs and releases share a daemon/cache without trust separation |
| BuildKit cache mount | Builder filesystem | Untrusted installer writes package/binary reused by trusted builds |
| Registry-backed cache | Registry tag/ref for cache | PR has permission to push/overwrite the ref used by release `cache-from` |
| CI platform cache | Provider cache keys/scopes | Untrusted workflow writes cache restored by trusted workflow |
| Cross-workflow artifacts | CI artifact store | Release workflow loads executable/tarball from untrusted job without verification |
| Docker volumes/workspaces | Persistent self-hosted runner | Subsequent job sees prior job's files/credentials/processes |
| Image tags | Registry namespace | PR can push mutable release tag or swap deployed digest |

"Fast builds via cache" does not prove **the builder used the right dependencies**. Cache is an **input with a trust tier**, requiring its own read/write permissions, source identity, digests, and retention.

### 13.2. Recommended Cache Policy

- **PR:** per-PR/fork/run cache or read-only access to safely curated cache. Never allow writes to cache consumed as a trusted input by releases.
- **Release:** cache comes strictly from trusted jobs/namespaces with controlled write rights; verify outputs with tests, digests, and provenance.
- **Shared builders:** by default, never share a daemon or volume mount holding caches/write credentials between PRs and releases.
- **Cross-project:** isolate namespaces and prevent leaking private packages/source via cached layers or metadata.
- **Cache exporters:** keep secrets out of layers and cache mounts; `--cache-to mode=max` can export many intermediate layers.

Syntax example (**do not execute without a dedicated registry**):

```bash
# ILLUSTRATES a trusted release job; REGISTRY/... is a placeholder.
docker buildx build \
  --cache-from type=registry,ref=REGISTRY/TEAM/APP:trusted-cache \
  --cache-to type=registry,ref=REGISTRY/TEAM/APP:trusted-cache,mode=max \
  -t REGISTRY/TEAM/APP:RELEASE --push .
```

**Never grant a PR job `--cache-to` permission on `trusted-cache`**. Supported cache backends depend on builder driver, registry, and Buildx version; GitHub Actions `type=gha` also imposes event-based scope/access restrictions. Consult your version's docs and **never grant cache write tokens just to "fix permission denied" on untrusted PRs**.

### 13.3. `workflow_run` and Artifact Promotion

A privileged workflow triggered after PR validation finishes should never download and **execute an arbitrary PR artifact** as a trusted program. Separate:

```text
UNTRUSTED: PR run -> test logs / linter report / result data
                       |
                       v
             Validate schema, source run, size, digest
                       |
                       v
TRUSTED: review/merge -> rebuild trusted commit -> verify -> publish
```

Even with signed artifacts, verify **who signed, job identity, source commit, subject digest, and policy**. A signing tool callable by a PR does not turn outputs into trusted releases.

## 14. Isolate Runners by Trust Zone, Not by Shared Linux Users

When CI runs on self-managed hosts, the question is not just "container or shell?"—it is **what assets live on that host and what can the job reach?**

### 14.1. Recommended Architecture

```mermaid
flowchart TB
    IN["Untrusted PR queue"] --> POOL["Ephemeral VM provisioner"]
    POOL --> VM1["VM A / isolated kernel<br/>Docker Engine A<br/>PR #101"]
    POOL --> VM2["VM B / isolated kernel<br/>Docker Engine B<br/>PR #102"]
    VM1 --> DESTROY1["Destroy VM A + disk after job"]
    VM2 --> DESTROY2["Destroy VM B + disk after job"]
    MAIN["Approved main commit"] --> RELVM["Trusted release VM<br/>separate daemon, cache, network"]
    RELVM --> RELEASE["Digest + attestations<br/>scoped registry push"]
```

A **disposable VM** forms a stronger security boundary than two Docker containers sharing a host kernel and rootful daemon. Even VMs still carry hypervisor, host, network, metadata, and credential risks; administrators must patch and enforce appropriate security policies.

### 14.2. Checklist for Self-Hosted Runners

1. Is a fresh runner provisioned for **each job**, with the entire VM/disk destroyed afterward?
2. Can PR jobs route to the production VPC, metadata/cloud credentials, or internal secrets services?
3. Is a **shared host** Docker socket present in the runner environment, nested container, or bind mount?
4. Can the job access SSH agents, PATs, keyrings, registry credentials, or cloud service accounts on the host?
5. Do caches/workspaces/logs persist after the job? Who can read/write them?
6. Does the runner accept jobs from **multiple repositories/trust levels** under one Linux user?
7. Can the CI controller execute commands on the job's behalf, alter image/container privileges, or change daemon options?
8. Are egress, CPU, memory, PIDs, storage, and job duration bounded?
9. After job completion, is there validation proving the VM was **destroyed/re-provisioned from a trusted image**?
10. Are there monitoring/alerts for runner API abuse, anomalous network connections, and cost spikes?

**Running `rm -rf workspace` does not prove a host is clean:** background processes, mounts, cron/systemd user units, Docker images, volumes, privileged socket state, or credential caches can persist. For arbitrary code, **recreating the VM** is far more trustworthy than "cleaning folders".

### 14.3. Are Separate Linux Users Enough?

Creating `ci-user-1` and `ci-user-2` on one host helps POSIX file separation, yet:

- If both belong to the `docker` group controlling **the same rootful daemon**, isolation is effectively broken.
- If they share one rootless daemon/socket/user, jobs can manipulate each other's state.
- If the runner is privileged or containers mount broad host paths, UID separation fails to protect.
- If both reach shared networks/secrets, data can still be read/exfiltrated.

**User separation is only one layer**; combine it with daemon isolation, FS ACLs, namespaces, sandboxes/VMs, network restrictions, credential scoping, and cleanup.

## 15. Restricting Privileged Operations and Network Egress

### 15.1. Flags Requiring Strict Review

| Docker/Runtime Option | Why Sensitive? | Policy for Untrusted CI |
| --- | --- | --- |
| `--privileged` / `privileged: true` | Relaxes multiple container isolation layers | Never on shared privileged hosts; requires review/sandbox |
| `--pid=host` / `--network host` | Shares host namespaces | Never grant by default, especially alongside production |
| `--userns=host` | Bypasses certain user namespace protections | Never use as a reflexive permission fix |
| `--cap-add SYS_ADMIN` | Very broad capability in many contexts | Avoid; evaluate in detail if workload needs it |
| Bind mount `/`, `/etc`, `/var/lib/docker` | Can read/modify host resources | Never grant to untrusted jobs |
| Bind `docker.sock` / privileged TCP API | Controls Docker daemon | Never grant when daemon holds critical resources |
| `--device` / host devices | Exposes hardware/kernel interfaces | Never grant arbitrarily |
| BuildKit `security.insecure` | Relaxes build sandbox | Never grant to untrusted source |
| Direct internet/internal VPC egress | Exfiltration/SSRF and internal infra access | Block metadata/internal endpoints, allowlist where feasible |

**Never fix builder environment errors by "adding another capability"** without identifying which dependency demands it. If a build legitimately needs nested containers or special networking, pick an appropriate runner VM type rather than relaxing a host serving other workloads.

### 15.2. Not All Outbound Networking Is Bad

CI must download base images, OS packages, and dependencies from managed registries. Realistic design:

- Allow **explicitly designated** package registries, mirrors, and build services.
- Block untrusted runners from production Docker APIs, databases, secret services, or cloud metadata endpoints.
- Control DNS/proxies and prevent bypasses via `host` network namespaces.
- Enforce timeouts, quotas, and anomaly logging; never disable TLS verification to "fix CI".
- For offline builds, maintain verified dependency mirrors and a CVE update process.

Never rely on a firewall alone to stop exfiltration from a build environment **already holding production service accounts**: compromised code can send credentials to allowed destinations. **Never grant credentials the job does not need.**

### 15.3. Resource Quotas and Denial of Service

An untrusted PR can spawn numerous containers/processes, flood logs, fill disk with image layers, and exhaust CPU/RAM. Even Rootless daemons or sandbox VMs need:

- Bounded **job duration**, concurrency, and compute budgets.
- Per-VM/job CPU/memory/PIDs/storage quotas; verify cgroup enforcement.
- Network egress rate/connection limits where needed.
- Artifact/cache size limits, retention, and cost alerts.
- Automatic VM/runner termination on policy breach instead of leaving runaway state.

**Never run stress tests, prunes, or privilege-escape tests on shared runners to prove theory.** Inspect resource configs and security policies with read-only commands.

## 16. Image Signing and Provenance Cannot Fix a Shared Host

After building, Docker/BuildKit can generate SBOMs/provenance and the pipeline can sign the image digest. This supports **artifact traceability**, yet cannot undo running a PR on a privileged daemon:

- If the builder is compromised, an attacker can build a malicious image.
- If the signing identity is available to that same job, the malicious artifact can receive a **valid signature**.
- If provenance is metadata never verified against identity/trust policies, it is not real assurance.
- If registry tags are mutable, deployers must verify **manifest/index digests** and signer/subject.
- Even a clean image scan does not prove absence of backdoors or leaked build-time tokens.

**Correct workflow:** build releases from approved commits on a trusted isolated builder, withhold signing identities from PRs, generate attestations bound to the image digest, and verify source/builder/workflow identity and policy **before deployment**.

### 16.1. Why Does `--provenance` Still Need Builder Isolation?

BuildKit provenance records source, materials, and builder metadata per attestation scope. However, an assertion self-generated inside an attacker-controlled builder does not make that builder trustworthy. **Provenance + trusted builder identity + isolation + verification** form a chain; provenance alone is just data.

## 17. Defense in Depth

```text
Layer 1: Source/CI policy
  protected branch, code review, workflow owners, event permissions

Layer 2: Runner isolation
  ephemeral VM, no shared host kernel/socket/secrets with production

Layer 3: Builder isolation
  per-job daemon/rootless when supported, no privileged host mounts

Layer 4: Credentials and network
  no secrets for PR, read-only scope, short-lived identities, egress policy

Layer 5: Cache/artifact boundaries
  separate cache write namespaces, verify digests, rebuild trusted source

Layer 6: Release verification
  scan/tests, approved commit, SBOM/provenance/signature + policy enforcement

Layer 7: Response and audit
  record principal/job/daemon/builder identity, isolate and rotate on incident
```

No single layer suffices alone. A workflow with `permissions: contents: read` running on a production rootful Docker host is still vulnerable; an isolated VM handed a cloud-admin key can still cause damage outside the VM; a signed release lacking source/builder identity checks can still violate policy.

## 18. Lab 1 — Non-Mutating Inventory of Daemon and Builder

**Goal:** Identify which Docker daemon the CLI controls, what permissions exist, which builder is selected, and whether signs of rootless mode appear. **Do not run builds, create containers, stop daemons, or read other containers' data.**

**Prerequisites:** Authorization to inspect the corresponding Docker Engine/CI runner. Commands target Bash/POSIX shells on Linux, macOS, or a Linux VM; on PowerShell use equivalent commands where syntax differs.

### Step 1. Identify User, Docker Context, and Endpoint

```bash
id
docker context ls
docker context show
docker context inspect "$(docker context show)"
docker version
```

Record:

- Shell user/groups and Docker CLI context.
- Whether Engine endpoint is a Unix socket, SSH, TLS/TCP, or Desktop backend.
- Server address (keep internal only), server identity/version.
- Any configured client credentials/certificate paths.

**Never assume a context named `default` means a safe personal machine.** Context is merely an endpoint selection; CI environments can override via `DOCKER_HOST` or `--context`/`--host`. Never post outputs containing hostnames/paths/certs to public issues.

### Step 2. Inspect Daemon Security Options

```bash
docker info --format 'name={{.Name}} server={{.ServerVersion}}'
docker info --format '{{json .SecurityOptions}}'
docker info --format 'cgroup_driver={{.CgroupDriver}}'
```

**Interpretation:**

- Presence of `rootless` in security options (if supported by daemon reporting): Rootless daemon, reducing host-root privileges.
- Seeing only `name=rootless-test` in a context name: **insufficient proof of Rootless**.
- No `rootless`: daemon may be rootful with other security features; avoid claiming every container process holds host root.
- Presence of `userns`/`userns-remap`: recognize the daemon **may still be rootful**.

### Step 3. Inspect Docker Socket on a Native Linux Host

```bash
# Only when a real Linux host has this socket:
if test -S /var/run/docker.sock; then
  ls -l /var/run/docker.sock
else
  echo "No rootful Unix socket at the usual path"
fi
```

Socket mode/group reveals who can connect, yet **never chmod/chgrp** to fix lab errors. Docker Desktop, remote contexts, and rootless daemons use different endpoints; absence does not prove no Docker Engine exists.

### Step 4. Inspect Active Builder

```bash
docker buildx version
docker buildx ls
docker buildx inspect
```

Omit `--bootstrap` on `buildx inspect` to avoid starting a builder. Record driver/endpoint and evaluate whether PRs and releases could share **the same builder state**.

### Step 5. Summarize in a Table

| Question | Observed Evidence | Still Missing |
| --- | --- | --- |
| Which daemon does CLI target? | Context/endpoint, `docker version` | Per-step CI overrides |
| Is daemon rootful or rootless? | Security Options, endpoint | Host UID/service identity if needed |
| Can user open Docker socket? | `id`, socket owner/group/ACLs | Possible authz proxy/other policies |
| Where does builder actually run? | `buildx ls/inspect` | Builder runtime config and trust zone |
| Is it safe for untrusted PRs? | **Cannot conclude from CLI alone** | Runner isolation, secrets/network/cache, VM lifecycle |

**Core answer:** A successful `docker info` cannot replace a runner security review. Verify **daemon, host, credentials, and CI code source** before letting arbitrary code run.

## 19. Lab 2 — Review a CI Config Mounting the Docker Socket

**Goal:** Classify a risky configuration directly from text without running it.

### 19.1. Configuration Under Review

```yaml
# ILLUSTRATIVE CI configuration: do not deploy.
services:
  pipeline:
    image: example/ci-runner:latest
    user: "10001:10001"
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /srv/ci-cache:/cache
      - /home/ci/.docker:/home/ci/.docker:ro
    environment:
      BUILD_MODE: "pr"
      DOCKER_HOST: "unix:///var/run/docker.sock"
```

Assume this job reads source from a public fork PR and runs `docker buildx build .` and `npm ci`. The host running the pipeline also runs application containers and production volumes.

### 19.2. Identify at Least Eight Risks

| Indicator | Why Dangerous? | Root Remediation |
| --- | --- | --- |
| Untrusted PR source | Dockerfile/installers/tests can run arbitrary code | Isolated PR runner |
| `privileged: true` | Weakens container isolation; unsafe on shared host | Remove privileged or use isolated VM |
| Rootful host socket | Grants host daemon management | Never mount host socket |
| Socket mounted `:ro` | Does not restrict Docker API calls once connected | Remove API path or use authz broker + sandbox |
| Registry client config mount | Can expose Docker credentials/contexts | Withhold secrets from PRs |
| Shared host cache | Risk of poisoning/reading other jobs' data | Split caches and write permissions by trust |
| Host runs production | PR abusing daemon can impact live services | Separate hosts/VMs completely |
| `image: ...:latest` | Mutable runner base, hard to audit | Pin/mirror/review runner image |
| `DOCKER_HOST` points to privileged socket | Targets sensitive daemon directly | Point to disposable VM daemon |
| Runs `npm ci` | Lifecycle scripts/dependencies execute code | Run in untrusted secret-free environment |

**One correction:** "Just change `:ro` to `:ro,Z` or add `user: 10001` and it's safe." False: Linux filesystem permissions or SELinux labels can affect opening the socket, yet **create no read-only API role** once connected.

### 19.3. Alternative Architecture

```text
PR source (untrusted)
  -> short-lived clean VM, no production routes
  -> VM-local Docker daemon / isolated BuildKit
  -> no privileged credentials or shared Docker socket
  -> cache namespace per PR / verified read-only cache
  -> test report and untrusted image digest
  -> destroy VM

Approved merge commit
  -> trusted builder/VM (separate)
  -> verified source + dependencies
  -> scoped registry push and attestation
  -> deploy only after policy verification
```

The alternative **does not mandate** a single runner technology; hosted VMs, managed isolated builders, or self-managed ephemeral VMs all work. The essential rule is **never share a privileged Docker Engine** between untrusted jobs and critical assets.

## 20. Lab 3 — BuildKit Secret Mount with a Dummy String on an Isolated VM (Optional)

**Run this lab only on a dedicated VM/runner Docker Engine you own or are authorized to test**, never a production/shared daemon. The goal is observing a secret mount's build-step lifecycle without concluding untrusted build code can safely receive real secrets.

### 20.1. Lab Directory Layout

```text
ci005-secret-lab/
├── Dockerfile
├── .dockerignore
└── dummy-token.txt
```

Create the directory and dummy token in Bash:

```bash
mkdir -p ci005-secret-lab
cd ci005-secret-lab
printf 'NOT-A-REAL-SECRET-005\n' > dummy-token.txt
```

Never place real PATs, cloud keys, or SSH keys here. `dummy-token.txt` is strictly **dummy data** illustrating the mount.

### 20.2. `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

RUN --mount=type=secret,id=demo,required=true \
    sh -eu -c 'test -s /run/secrets/demo && echo secret-was-mounted'

CMD ["sh", "-ec", "test ! -e /run/secrets/demo && echo no-secret-in-runtime"]
```

### 20.3. `.dockerignore`

```dockerignore
dummy-token.txt
.git
.env
*.pem
*.key
```

`.dockerignore` excludes the dummy token from the **normal build context**. `--secret src=...` passes the token **explicitly to BuildKit**, independent of its exclusion from the context. Never treat `.dockerignore` as protection if a user can pass files through another channel.

### 20.4. Test Missing Secret

```bash
# Expected failure because required=true and no secret is supplied.
docker buildx build --progress=plain --load \
  -t ci005-secret-lab:local .
```

When BuildKit supports the Dockerfile frontend, the build fails reporting a missing secret. That error is expected in this lab; never change to `required=false` to mask missing dependencies in production.

### 20.5. Supply the Fake Token via Secret Mount

```bash
docker buildx build --progress=plain --load \
  --secret id=demo,src=./dummy-token.txt \
  -t ci005-secret-lab:local .

docker run --rm ci005-secret-lab:local
docker history --no-trunc ci005-secret-lab:local
```

Expect `secret-was-mounted` during build and `no-secret-in-runtime` when running the container. The secret value **is not printed** by the lab Dockerfile. `docker history` checks metadata for suspicious commands/values; **it does not guarantee every other layer/cache/output is completely secret-free**.

### 20.6. Key Takeaways

1. BuildKit `--secret` is better than `ARG`/`ENV` for passing credentials to **trusted** build steps.
2. **Untrusted Dockerfile `RUN` can still read the secret** if mounted and exfiltrate it over the network.
3. Hence **PR jobs must never receive production tokens even via proper `--secret` mounts**.
4. Build outputs and caches can be tainted by Dockerfile code; never automatically promote lab artifacts to releases.
5. Running in a **disposable VM** limits collateral impact on other jobs if build code is compromised.

### 20.7. Scoped Cleanup

```bash
# Only after confirming this is a dedicated VM and the exact lab tag:
docker image inspect ci005-secret-lab:local --format '{{.Id}}'
docker image rm ci005-secret-lab:local
```

Never run `docker system prune` or delete another daemon's volumes/caches. Remove `ci005-secret-lab` via file manager or a path-verified command when finished; this lab creates no Docker runtime secrets.

## 21. Lab 4 — Audit a CI Pipeline Before Enabling It for Fork PRs

This lab only reads configuration and makes design decisions; **do not create live workflows or run fork code**.

### 21.1. Context

```text
Repo: team/backend
Public: yes, any user can open a fork PR
Runner: self-hosted persistent Linux, serving multiple repositories
Host: also hosts staging database and private artifact cache
Docker: rootful dockerd, runner in docker group
Workflow: runs npm ci and docker buildx build from PR head
Credentials: GITHUB_TOKEN, registry push PAT, OIDC cloud identity
Cache: type=registry ref=registry/team/backend:buildcache
Release: downloads PR image tar then pushes tag stable
```

### 21.2. Identify Violated Boundaries

| Audit Question | Current Scenario | Recommendation |
| --- | --- | --- |
| Is PR source executed? | Yes, via installer and Dockerfile | Only inside isolated sandbox |
| Shared rootful host daemon? | Yes, runner in `docker` group | Block PRs from using that daemon |
| Other job/host data present? | Staging DB and private cache | Separate hosts/VMs, networks, storage |
| Registry push PAT present? | Yes | Remove from PR; push only from trusted release |
| Cloud OIDC capability present? | Yes | Prevent PR from minting privileged credentials |
| Untrusted writers to cache? | Yes | Split caches; never promote PR cache |
| Artifact trust transition? | None; PR image tar pushed as `stable` | Rebuild approved commit, verify digest/evidence |
| Runner fully recreated after job? | No | Ephemeral VM/re-provisioning |
| Workflows/permissions reviewed? | Unclear | Protected branch, CODEOWNERS, permissions |

### 21.3. Architectural Changes to Meet Minimum Conditions

- Run PRs on **disposable runners/VMs** with each VM's own Docker daemon and no internal network/privileged host socket.
- Job receives only `contents: read` per platform policy, with no push/deploy/privileged OIDC identities.
- PR artifacts serve solely as validation reports; never download/execute them on privileged runners.
- Protected branch enforces approvals and workflow owners; a separate release runner reads the **exact merged commit SHA**.
- Release uses short-lived scoped credentials, image digests, and attestation/source/builder policy before push/deploy.
- Isolate caches per trust zone; no shared writable cache between PRs and releases.
- Audit principal, runner VM ID, Docker context/endpoint, Buildx builder, and registry events.

### 21.4. Completion Goal

Redraw paths so **no privileged connection exists from untrusted code to any trusted daemon**. Then inspect every edge: even without `docker.sock`, could `DOCKER_HOST`, SSH keys, GitHub tokens, artifact APIs, registry caches, or private networks form **a bypass path**?

## 22. Lab 5 — Compare "Different Privilege" Configs Without Exploiting a Host

Read the four configurations and select the appropriate trust posture:

### Model A

```text
User: non-root
Container: unprivileged
Docker socket: bind-mounted :ro, group permissions allow connection
Daemon: rootful production
Source: fork PR
```

**Assessment:** Unsafe for untrusted PRs. A non-root/unprivileged container does not restrict Docker API privileges if the socket is connectable; `:ro` does not make the API read-only.

### Model B

```text
User: root in container
Runner: fresh disposable VM
Docker: VM-local rootful daemon
Source: fork PR
Secrets: none
Network: deny production/internal, allow package mirrors only
VM lifecycle: destroyed after job
```

**Assessment:** Potentially acceptable for untrusted PRs after verifying VM/hypervisor/network isolation, quotas, and policies. Root inside a **disposable VM** is vastly different from a rootful daemon on a **shared production host**; still secure the VM platform.

### Model C

```text
User: non-root
Docker: rootless daemon of shared CI user
Jobs: PR and release share socket/cache
Release secret: exists in shared user's workspace
```

**Assessment:** Insufficient. Rootless limits host-root exposure, yet the PR can access all state/host files accessible to the shared user, including reading/altering caches, release artifacts, and secrets.

### Model D

```text
PR runner: ephemeral, no trusted secrets, isolated builder
Trusted release: separate clean runner, protected commit
Registry identity: short-lived and write only to expected namespace
Image: digest + signed provenance, verify before deploy
Docker API: no access from PR to release/production daemon
```

**Assessment:** Better architecture. Verify actual implementation (network rules, host metadata, artifact store, audit logs) rather than trusting paper policy alone.

### Exercises

1. Which models are flawed despite using a non-root UID? **A and C**.
2. Which model may still permit creating privileged containers, yet **inside a VM destroyed after the job**? **B**, with proper boundaries.
3. Which model demonstrates trust transitions and release evidence? **D**.
4. Can B or D be called "100% secure"? **No**; dependency, image, hypervisor, credential, and network risks remain.

## 23. Incident Response Runbook When a CI Job Is Suspected of Compromising a Docker Daemon

When signs indicate a Docker API/runner was compromised, **never simply delete the job container and restart the runner**. If an attacker controlled a rootful daemon or held privileges on a shared host, treat **the host, images, volumes, containers, tokens, and every job on that daemon** as potentially compromised.

### 23.1. Indicators Worth Investigating

- Unexpected containers/images/volumes/networks unmatched to authorized CI runs.
- Unusual requests/endpoints in Docker daemon/runner logs, privileged containers, or abnormal mount paths.
- PR builds accessing `docker.sock`, Docker TCP APIs, host networking, or unauthorized private VPCs.
- Registry tags/digests/caches changing without a trusted release run.
- Processes/containers lingering after jobs, or abnormal disk/network usage.
- Tokens/certificates/private keys in CI outputs/logs; anomalous cloud account activity.
- Altered builder config/driver/endpoint, or caches exported to an unexpected registry.
- A privileged workflow executing PR source via `pull_request_target` or an unvalidated `workflow_run` chain.

**No alerts does not prove no compromise.** Daemon logs, CI telemetry, and network monitoring may be incomplete; investigate root causes and exposure windows.

### 23.2. Step-by-Step Procedure

1. **Stop scheduling new jobs** on the suspect runner/daemon and block pipeline publish/deploy paths from it; coordinate with system owners.
2. **Isolate networking/credentials** per incident plan, taking care not to destroy evidence or disrupt unrelated resources.
3. **Collect evidence:** runner/job IDs, PR commit/actor, source/workflow revisions, daemon identity/version, Docker events/containers/images/mounts, registry logs, cache refs, and network traces.
4. **Assume any accessible credentials were exposed** if present on the host/runner/CI job: revoke/rotate registry PATs, GitHub/CI tokens, SSH/mTLS keys, cloud credentials, and signing identities per scope.
5. **Determine daemon blast radius:** which workloads, volumes, or data paths exist on the rootful/shared daemon? Are co-hosted services affected?
6. **Quarantine artifacts and caches** built/written during the suspect window, blocking promotion; preserve hashes/metadata for investigation.
7. **Re-provision the VM/runner/daemon from trusted images** and reviewed config rather than assuming removing one container/volume suffices.
8. **Rebuild release artifacts** from approved commits with verified dependencies on a clean trusted builder; generate new digests and appropriate SBOM/provenance/signatures.
9. **Verify/redeploy/roll back** per release policy and inspect production data/volumes/certificates; assess data exfiltration.
10. **Postmortem:** root cause, affected run IDs, detection gaps, privilege reduction, cache isolation, code review policy, and incident drills.

### 23.3. Never Wipe All State to "Clean Up"

```text
Wrong: run docker system prune -a --volumes on a shared host.
Wrong: chmod 666 docker.sock for rescue access.
Wrong: only restart dockerd and resume trusted releases.
Wrong: only delete the PR container and assume the host is clean.
Right: isolate, collect evidence, rotate, re-provision from trusted base, verify.
```

Pruning can destroy forensic evidence, caches, or volumes holding needed data. If a host/daemon suffered a rootful compromise, quick scans/replays are rarely enough; operations and security must decide on **rebuilding the host** and restoring data per runbook.

### 23.4. When Socket Credentials Leak

If a Docker mTLS client key or SSH key granting Docker host access enters a PR, log, or image:

- Revoke/rotate the credential and audit all clients using that identity.
- Inspect daemon/API access logs and CA/policy validity, not just one rotated filename.
- Remove secrets from CI PR jobs, narrow endpoint access, and tighten networking.
- If rootful Docker API access to a production host was exposed, assume **host integrity is lost** until evidence disproves it.

### 23.5. When Only a Rootless Daemon Was Abused

Do not mislabel it a "host root compromise", yet still investigate **every dataset/container/volume of that rootless user**, tokens in home/workspaces, registries/caches, and co-located jobs under the same user. Rootless mitigates escalation to host root, not data theft or output tampering within that user's scope.

## 24. CI/Docker Diagnostic Table by Privilege Layer

Permission errors must never be fixed by opening the Docker daemon to everyone. Determine **where the command ran, under which identity, and which rule was violated**.

| Symptom | Likely Cause | Non-Destructive Check | Remediation |
| --- | --- | --- | --- |
| `permission denied` on `/var/run/docker.sock` | UID/GID/ACLs lack access to rootful socket | `id`, `ls -l`, context, job identity | Never `chmod 666`; adopt properly isolated builder/runner architecture |
| CI shell runs Docker without `sudo` | Runner belongs to `docker` group | `id`, socket owner/group, daemon info | Treat as strong daemon power; never run untrusted PRs on critical hosts |
| Socket mounted `:ro` yet API mutations still work | Read-only bind does not filter socket protocol | Review Compose/CI mounts | Remove socket or use authz broker + isolated builder |
| Docker CLI targets wrong daemon | `DOCKER_HOST`, `DOCKER_CONTEXT`, explicit `--host` | `docker context inspect`, env names, logs | Target right VM sandbox endpoint; do not rename production contexts |
| `docker buildx ls` shows multiple builders | Job may pick unintended remote/trusted builder | Build flags/`--builder`/environment | Expose only isolated builder to PRs; select backend explicitly |
| `docker buildx inspect --bootstrap` creates state | `--bootstrap` initializes builder | Review CLI flags | Use plain `inspect` for read-only audits |
| PR job needs private package yet lacks token | Security policy intentionally withholds secrets | Job event/trust, package source | Separate validation or trusted test path; never give release tokens to PRs |
| `pull_request_target` checks out PR head | Privileged workflow runs untrusted code | Workflow event/ref/checkout | Never run PR code in privileged contexts |
| `workflow_run` downloads and runs PR artifact | Unverified trust transition | Artifact provenance/run/source, release steps | Treat artifacts as data; rebuild approved commits |
| Self-hosted runner retains old containers | Persistent shared state | Runner lifecycle, local Docker state, node audit | Recreate VM/runner; do not rely on folder cleanup |
| CI uses `privileged` DinD on shared host | DinD is not a VM boundary | Runner config, Docker service privileges | Isolate VMs; evaluate rootless/least-privileged builders |
| Rootless job reads another job's cache | Shared user/socket/cache | `docker info`, ownership/cache scope | Per-job daemon/user/VM, cache trust separation |
| `userns-remap` enabled yet socket stays rootful | Daemon itself remains root | Docker Security Options, host daemon identity | Deny Docker API to untrusted code |
| Docker socket exposed over TCP | Endpoint reachable unexpectedly | Daemon listener/config, firewall, TLS policy | Never plaintext; SSH/mTLS + allowlist + privilege review |
| Valid mTLS client cert holds excessive rights | Authenticated without fine-grained authz | API authz policy, certificate scope | Broker/authorization + isolated builder |
| Remote builder sees private source | Context sent to remote backend | Builder endpoint and context scope | Minimize build context, approved backends, no extra secrets |
| Dockerfile `RUN` makes unexpected requests | Installer/PR code executing at build time | Build logs, egress metrics, Dockerfile/scripts | Isolate builder, restrict egress, investigate |
| `--secret` still leaks token | Untrusted `RUN` reads/prints/sends secret | Source review, logs, egress, token audit | Revoke token, withhold from PRs, scope secrets |
| `ARG` absent from container yet token leaked | History/provenance metadata or build logs | Image history, authorized attestations | Rotate, switch to secret mounts, rebuild cleanly |
| PR cannot write GitHub cache | Event policy/permissions restrict cache write | Workflow event, provider cache policy | Do not grant cache writes beyond trust tier; use read-only/separate cache |
| Trusted release reads PR cache | Misconfigured namespace/read/write policy | `cache-from`/`cache-to` refs, access controls | Isolate caches, rebuild trusted |
| Image tag changed without CI release report | Registry token/tag mutation | Registry audit, digest, CI run IDs | Rotate credentials, lock release namespace, verify digests |
| Container runtime non-root yet host abused | Daemon API or privileged mount | Socket access, Docker API audit | Fix isolation architecture; `USER` alone does not solve it |
| CI builder lacks cgroup/network feature | Kernel/rootless limits | Docker info, runner VM backend | Pick properly configured runner; never enable `--privileged` blindly |
| Job timeouts, disk/CPU full | PR resource exhaustion/DoS | Runner metrics, job quotas, cache growth | Enforce limits, ephemeral teardown, autoscaling policy |
| Artifact signed yet source untrusted | Signing key exposed too early | Attestation identity, workflow run, commit | Sign only inside trusted releases; verify policy |

### 24.1. Four Questions When Hitting `permission denied`

1. **Which daemon is the client connecting to?** Host socket, remote TLS/SSH, or rootless user socket?
2. **Should this account/job control that daemon?** For untrusted PRs and production daemons, the answer must be **no**.
3. **Is the real need building/testing or host administration?** If only building, choose an isolated runner/builder rather than adding to the `docker` group.
4. **Is a disposable VM or narrow API broker available?** If so, that is usually a better architectural fix than changing socket ACLs.

**Error messages may mean a protection control is working.** Never force a Docker command to "just work" by opening a path to critical assets.

## 25. Acceptance Checklist for Runners Executing Untrusted Docker Builds

### 25.1. Source and Workflows

- [ ] Repo/PR/fork trust tiers classified; private repos are not blindly treated as trusted.
- [ ] Reviews required for `Dockerfile`, CI workflows, dependency files/lockfiles, and scripts.
- [ ] `pull_request_target` and `workflow_run` never check out/execute untrusted code with elevated privileges.
- [ ] PR workflows use minimal `permissions` and never publish or deploy.
- [ ] PR titles/bodies/branch names are never interpolated directly as shell code.
- [ ] Release workflows run from protected approved commits with verification gates.

### 25.2. Runners and Daemons

- [ ] PR runners are **ephemeral VMs/isolated environments**, sharing no production host.
- [ ] No rootful host Docker socket mounts, privileged `docker` group access, or production Docker API credentials.
- [ ] Rootless/`userns-remap` are understood as defense in depth, not replacements for isolation.
- [ ] Privileged DinD, if present, is confined inside isolated/reviewed VMs rather than shared multi-tenant hosts.
- [ ] Docker CLI contexts/`DOCKER_HOST`/Buildx builders never point unexpectedly to trusted daemons.
- [ ] Builder/daemon state, images, volumes, workspaces, and caches are isolated per job/trust zone.
- [ ] Persistent runners touched by PRs are never reused for trusted releases.
- [ ] VM/container runtimes, kernels, Docker Engine, BuildKit, and actions are patched per policy.
- [ ] Teardown/re-provisioning mechanisms exist with evidence the runner was destroyed post-job.

### 25.3. Credentials and Networking

- [ ] PRs receive no deploy/signing/registry-push/cloud-admin secrets.
- [ ] Necessary tokens are **short-lived**, scoped, and issued strictly per job and resource.
- [ ] BuildKit secret/SSH mounts appear only in trusted build steps requiring credentials.
- [ ] Docker sockets/TCP endpoints enforce authentication/authorization; no `chmod 666`, no plaintext TCP API.
- [ ] No Docker mTLS/SSH client keys enter build contexts, images, or PR workspaces.
- [ ] PR egress cannot reach production networks, metadata services, or secret endpoints.
- [ ] No `--privileged`, host namespaces, extra capabilities, or host mounts without dedicated review.
- [ ] VM/job CPU/RAM/PIDs/disk/timeouts/egress quotas are enforced.

### 25.4. Artifacts, Cache, and Deployment

- [ ] PRs cannot write to registry cache namespaces read by trusted releases as trusted inputs.
- [ ] PR images/artifacts/scan reports are labeled untrusted with separate retention.
- [ ] Trusted releases **rebuild approved commits** or verify strict attestations per policy.
- [ ] Base images/dependencies are pinned and updated via review; never rely solely on mutable tags.
- [ ] Release images carry digests, SBOM/provenance/signatures verified at deployment.
- [ ] Signing identities are withheld from PR builders.
- [ ] Docker API, builders, runner IDs, CI job IDs, registry changes, and source commits are audited.
- [ ] Runbooks exist for revocation/rotation, VM isolation, cache quarantine, and clean rebuilds.

### 25.5. Go/No-Go Decision Template

| Condition | PASS When | NO-GO When |
| --- | --- | --- |
| Daemon scope | Dedicated VM/tenant sandbox only | Shared production/rootful Docker daemon |
| Runner lifecycle | Ephemeral/clean with teardown evidence | Untrusted persistent shared runner |
| Credentials | No privileged PR secrets | Cloud/registry/signing write tokens in PR |
| Builder privileges | Minimal rights, no host secrets | Privileged shared DinD or broad host socket |
| Cache | Separate trust namespaces/provenance | PR has write access to trusted release cache |
| Network | Scoped egress, no internal prod reach | Reaches production/metadata services |
| Release | Approved commit and digest verification | Unverified direct promotion of PR artifacts |

**If any critical NO-GO criterion remains, do not run a "Docker escape" exploit to prove a fix is needed.** Architectural proof that untrusted code holds improper privileges is already sufficient.

## 26. Self-Check Questions and Exercises

**Q1.** Why is running a CI container with `user: "10001:10001"` insufficient to protect the host if the container can open a rootful Docker socket?

**Q2.** What is `/var/run/docker.sock`? Where does `docker ps` send its request?

**Q3.** Why does a Linux user in the `docker` group not need `sudo` yet potentially wield root-equivalent power?

**Q4.** Does mounting `/var/run/docker.sock:/var/run/docker.sock:ro` make the Docker API read-only?

**Q5.** Name three types of data/resources affected if untrusted CI can call a shared daemon.

**Q6.** Distinguish `Dockerfile USER`, `userns-remap`, and Docker Rootless mode by **daemon** privileges.

**Q7.** If CI uses one rootless Docker daemon under the same user as release jobs, are PRs and releases safely isolated?

**Q8.** What is Docker-outside-of-Docker (DooD) and what is its typical risk?

**Q9.** Is Docker-in-Docker (DinD) always safe merely because the daemon sits inside another container?

**Q10.** Why does `privileged` DinD on a shared host differ from DinD inside a dedicated disposable VM?

**Q11.** If a remote Docker daemon uses mTLS, is a user with a valid client cert automatically restricted to read-only access?

**Q12.** Can a Docker authorization plugin replace full VM isolation for arbitrary untrusted Dockerfiles? Why or why not?

**Q13.** Is a Docker context named `rootless` sufficient proof that the daemon is Rootless?

**Q14.** When investigating Docker commands in CI, what must you inspect to find the actual endpoint?

**Q15.** Why should `docker buildx inspect --bootstrap` not be considered a state-free read-only audit command?

**Q16.** In a PR job, a Dockerfile has `RUN npm ci`. Why is this untrusted code execution even though the final image drops build scripts?

**Q17.** What does `RUN --mount=type=secret` guarantee, and what does it not guarantee?

**Q18.** Why should private registry PATs never be passed via `ARG` or `ENV`?

**Q19.** Should a fork PR receive a registry push token just because it pulls a public base image?

**Q20.** Why is `pull_request_target` risky when checking out and running PR head code?

**Q21.** `workflow_run` runs after PR validation. Can a trusted workflow directly execute a binary artifact produced by the PR?

**Q22.** How do GitHub-hosted ephemeral VMs and self-hosted persistent runners differ regarding cross-job compromise persistence?

**Q23.** If a self-hosted runner belongs to the `docker` group without mounting the socket into PR containers, is that automatically safe?

**Q24.** Why does the `docker-container` Buildx driver not eliminate API exposure when CI still controls a rootful host daemon?

**Q25.** How should BuildKit's `--allow security.insecure` or `--network host` be treated for PRs?

**Q26.** Why must a registry cache writable by PRs never be unconditionally used as `--cache-from` for releases?

**Q27.** When is an artifact/digest trusted enough to deploy?

**Q28.** An image has a valid SBOM/signature, yet was signed directly on a PR runner holding the production signing identity: what is the architectural flaw?

**Q29.** A non-root runner can route to the production VPC and access a cloud service account. Does VM isolation prevent data exfiltration from the VM?

**Q30.** Why is separating Linux UIDs on one host insufficient if every user can call the same Docker daemon?

**Q31.** On encountering `permission denied` when a PR calls `docker.sock`, what is the safe architectural fix?

**Q32.** Why is running `docker system prune -a --volumes` immediately upon suspected compromise wrong?

**Q33.** If a registry token leaked via image history/provenance, is deleting the tag and resuming CI enough?

**Q34.** When a CI runner is suspected compromised, why re-provision the VM instead of only wiping the workspace?

**Q35.** Name three privileges a PR job must normally **never receive**.

**Q36.** List at least five pieces of evidence to verify before letting a runner handle arbitrary PR Docker builds.

### Answer Hints

1. The CI process UID does not restrict requests the rootful Docker daemon executes once the process can call the API; the daemon retains full host power.
2. A Unix socket speaking the Docker Engine API; the CLI sends HTTP API requests to `dockerd` rather than creating containers directly.
3. Calling a rootful Docker API permits creating containers and mounting sensitive host paths, equivalent to host root operations.
4. No. `:ro` is a filesystem mount flag, not read-only authorization on the Docker API protocol.
5. Other containers, host bind mounts, volumes, images, networks, Docker caches, registry credentials, or concurrent jobs.
6. `USER` sets process UID; `userns-remap` remaps container UIDs while the daemon remains rootful; Rootless runs daemon and containers without host root.
7. No. Controlling the rootless socket controls all resources of that user/daemon; PRs can read/alter caches, volumes, and secrets under that user.
8. Job's Docker CLI uses the **host daemon** via mounted socket; risk of giving untrusted code control over the rootful host daemon.
9. No. Classic DinD often needs `privileged` and shares the host kernel; inspect the parent host/VM.
10. A disposable VM has its own kernel/host boundary and is destroyed post-job; privileged DinD on a shared host threatens co-hosted workloads.
11. No. TLS authenticates and encrypts transport; an authenticated client can hold full API rights without fine-grained authorization.
12. Do not treat it as a full replacement. Authorization must cover all API paths/protocols and still does not contain arbitrary build execution inside the builder.
13. No. Context is a name. Inspect daemon `SecurityOptions`, endpoint, and host identity.
14. Docker context, `DOCKER_HOST`/`DOCKER_CONTEXT`, explicit flags, Buildx builder selection, credential/SSH/TLS paths, and CI job env.
15. `--bootstrap` can start a builder and create state; read-only audits should use plain `inspect`.
16. Package lifecycle scripts or build tooling from the PR/dependencies execute inside the builder at build time and can access granted resources.
17. The secret is mounted temporarily in `RUN` and excluded from final layers automatically; `RUN` code with the mount can still read/print/exfiltrate it.
18. `ARG` can leak via history/provenance, `ENV` persists in image config; use BuildKit secret mounts in trusted builds.
19. No. Public base images require no push credentials; PRs need at most minimal read permissions if required.
20. The privileged workflow can receive base-repo secrets/write tokens while the PR head contains fork-controlled code.
21. No. PR artifacts are untrusted input; validate schema/identity and typically rebuild the approved commit in a trusted job.
22. Ephemeral VMs limit persistence/cross-job contamination; persistent self-hosted runners can retain processes, disks, sockets, and tokens across jobs.
23. No. Host `docker` group membership is powerful if jobs can reach the socket/API; audit the runner host and all access paths.
24. A builder container driver does not stop the CLI from sending other Docker API requests to the same rootful daemon.
25. Dangerous entitlements requiring review and sandbox isolation; never enable blindly to make PRs pass.
26. PRs can poison cached binaries/intermediate outputs, causing cross-trust contamination; isolate write scopes and verify.
27. Built from an approved commit on a trusted builder; digest verified against signer/builder/source/workflow policy, tests/scans, and deploy approval.
28. Granting signing identity to an untrusted job lets PR authors get their own artifacts signed legitimately; sign strictly inside trusted releases.
29. No. The job can still access production resources via granted networks/credentials; restrict network egress and identities.
30. All users still control the same rootful daemon and everything it manages; UID separation does not isolate the Docker API.
31. Never widen permissions; use an isolated PR VM/daemon or a build service with proper trust boundaries while keeping protected host sockets unreachable.
32. It can destroy other jobs' data/caches/forensic evidence without proving the host is clean; isolate, gather evidence, and re-provision per runbook.
33. No. Revoke/rotate token, audit image layers/cache/provenance/logs/registry usage, rebuild cleanly, and fix secret injection.
34. Arbitrary code can leave background processes, images, mounts, system/user persistence, or credential caches outside the workspace; a fresh VM provides a clean baseline.
35. Production Docker socket/API, deploy/registry-push/signing credentials, and access to production/internal networks.
36. Runner VM identity/lifecycle, Docker context/server/backend, socket/access permissions, builder driver/endpoint, secret/network scopes, cache rights, workflow triggers/permissions, and teardown evidence.

## 27. Comprehensive Case Studies

### Case A — "Read-Only Docker Socket"

A maintainer adds `:ro` to a Docker socket volume mount and claims public PRs can now only view containers on the production host.

**Analysis:** False. If the PR process can connect to the socket, it can still send mutating Docker API requests; mount mode does not define API authorization. **Remove the access path** to the production daemon—do not "prove" it by sending destructive requests.

### Case B — "Rootless Shared by Everyone"

A team sets up one rootless daemon under one host user shared by PRs and releases. PRs lack host root, yet can read image caches and CI credential files inside the user's workspace.

**Analysis:** Rootless limits daemon privileges relative to host root, yet **does not isolate tenants sharing one user/daemon**. Separate users/sockets/workspaces—or better, separate VMs/builders for PRs—and keep release secrets off PR hosts.

### Case C — "DinD Is Already Inside a Container"

A self-hosted GitLab runner enables privileged Docker-in-Docker on a machine also running an internal database, accepting external contributor PRs.

**Analysis:** Still dangerous because privileged nested execution can impact the shared host/kernel. Move PR jobs to isolated ephemeral VMs with no production connectivity/secrets; allow DinD only under assessed policy.

### Case D — "No Socket, Just a Remote Docker Cert"

A CI workflow mounts no `docker.sock`, yet receives an mTLS client certificate connecting to the rootful Docker daemon managing production services.

**Analysis:** Still privileged API access via a **remote endpoint**. TLS protects transport and identity without making the API read-only. Remove that credential from PR jobs, isolate builders, and rotate the credential if exposure is possible.

### Case E — "PR Cache Speeds Up Releases"

Untrusted PRs push cache to `registry/team/app:release-cache`, and the `main` release job pulls that exact ref via `--cache-from` and pushes images after minimal tests pass.

**Analysis:** Cache crosses a trust boundary. Revoke PR cache write rights, split namespaces, inspect materials/build outputs, and rebuild trusted artifacts if poisoning is suspected.

### Case F — "Base-Repo GitHub Actions Holds Secrets"

A `pull_request_target` workflow checks out a fork commit and runs `npm ci`/`docker buildx build` with a publishing token. No production Docker socket is present.

**Analysis:** Even without a privileged host socket, **secrets and release rights were exposed to untrusted code**. Move build/test to an isolated secret-free `pull_request` workflow; privileged workflows should process only validated metadata or post-merge releases.

### Case G — "Tag Is Signed So It Must Be Valid"

A PR runner holds a registry push token and signing key, builds an image with a malicious payload, signs it, and pushes a release tag.

**Analysis:** A signature cannot compensate for misplaced signing authority. Grant signing identities only to trusted release builders operating on approved commits, and verify provenance/source/builder and digest at deployment.

## Official and In-Depth References

These sources define terms, limitations, and security recommendations. **Docker, GitHub, GitLab, and runner provider documentation changes across versions**, so verify against your live environment when turning examples into production policy.

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon/API privileges, namespaces, and container isolation layers.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): SSH, mTLS, client certificates, and securing daemon endpoints.
- [Docker Docs — Configure remote access for Docker daemon](https://docs.docker.com/engine/daemon/remote-access/): broad API privileges and risks of exposing TCP, TLS/SSH.
- [Docker Docs — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): root-equivalent privileges of the `docker` group.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): running daemon and containers under an unprivileged host user.
- [Docker Docs — Rootless troubleshooting/limitations](https://docs.docker.com/engine/security/rootless/troubleshoot/): feature support, cgroup, network, and kernel restrictions.
- [Docker Docs — Isolate containers with userns-remap](https://docs.docker.com/engine/security/userns-remap/): UID remapping while the daemon remains rootful, and its limits.
- [Docker Docs — Access authorization plugin](https://docs.docker.com/engine/extend/plugins_authorization/): API authorization and endpoints/protocols not fully covered.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): selecting the right daemon and distinguishing endpoints.
- [Docker Docs — Docker Buildx builders](https://docs.docker.com/build/builders/): builder architecture and drivers.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret and SSH mounts.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/): `ARG`, `ENV`, and why never to use them for secrets.
- [Docker Docs — Build cache backends](https://docs.docker.com/build/cache/backends/): cache exporters, intermediate layers, and sensitive data.
- [Docker Docs — Cache management with GitHub Actions](https://docs.docker.com/build/ci/github-actions/cache/): `type=gha`, cache scopes, and event-based write rights.
- [Docker Docs — Docker Build GitHub Actions](https://docs.docker.com/build/ci/github-actions/): Buildx, workflows, and publish pipelines.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance per image digest and exporter.
- [GitHub Docs — Secure use reference for Actions](https://docs.github.com/en/actions/reference/security/secure-use): untrusted PRs, self-hosted runners, `workflow_run`, and action pinning.
- [GitHub Docs — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): privileged base-repo context and risks of running fork code.
- [GitHub Docs — Disabling or limiting GitHub Actions for your organization](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization): controlling self-hosted runner usage.
- [GitLab Docs — Using Docker-in-Docker with GitLab CI](https://docs.gitlab.com/ci/docker/using_docker_in_docker/): DinD runners, TLS, and privileged service trade-offs.
- [GitLab Runner Docs — Security](https://docs.gitlab.com/runner/security/): Docker socket/privileged runner risks and CI isolation.
- [OpenSSF — SLSA Specification](https://slsa.dev/spec/): build platform evidence, provenance, and trust models.

**Conclusion:** **Protecting the Docker daemon against untrusted CI is a privilege-separation problem, not just tweaking file permissions on a socket.** On rootful daemons, anyone controlling the Docker API effectively holds host-root-equivalent capabilities; `:ro` mounts, non-root processes, TLS, or separate builder containers **do not reduce already-granted API authority**. Docker Rootless and `userns-remap` reduce specific risks without replacing isolation between PRs and releases/production. Run PR code inside **ephemeral VMs/runners with dedicated daemons or builders**, free of production secrets/rights, with restricted egress and separated caches. Release images strictly from **approved commits on trusted builders**, using short-lived credentials and verified digests/provenance. When an incident occurs, investigate **the daemon, host, runner, secrets, volumes, caches, and artifacts** rather than merely deleting a CI job container.
