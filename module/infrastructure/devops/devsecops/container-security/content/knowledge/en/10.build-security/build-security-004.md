# Builder Privileges and Docker-in-Docker Risks

> **Chapter:** Build Security · **Lesson:** Builder Privileges and Docker-in-Docker Risks  
> **Module context:** DEVSECOPS_CONTAINER_SECURITY — establishing container security across build, distribution, and workload execution; this lesson focuses on the privileges of the **image-building** system, where source code and build commands can directly affect the CI machine, daemon, cache, registry, and secrets.

## 1. Why Are Builder Privileges a Security Issue?

A pipeline may produce an image running as `USER 10001`, dropping Linux capabilities, enabling seccomp, and passing full vulnerability scans, yet the **image creation process** itself may still hold vast privileges. If a CI job is allowed to control a rootful Docker daemon or run Docker-in-Docker (DinD) with `--privileged`, code from the repository can act outside the bounds of the Dockerfile.

Points to distinguish:

- **Build-time:** who can execute `RUN`, create temporary containers, access the network, cache, working directory, daemon, and registry credentials?
- **Runtime:** under which UID do processes in the released image run, what capabilities are granted, and what policies constrain them?
- **Host/runner:** what privileges does the Docker daemon or BuildKit daemon hold over the kernel, filesystem, devices, and other workloads?

Merely setting `USER app` in a Dockerfile primarily constrains processes in the corresponding image layers and when the container runs. It **does not automatically turn the Docker daemon into a non-root daemon**, does not alter CI runner privileges, and does not disable a Docker socket that the job can access.

**Learning goals**

1. Accurately describe privilege boundaries among the runner, job, daemon, builder, build steps, and registry.
2. Distinguish Docker-in-Docker, mounting the host Docker socket, and rootless/remote builders.
3. Explain why `--privileged`, `/var/run/docker.sock`, and unauthenticated/unrestricted daemon APIs pose severe risks.
4. Select a build architecture according to code trust level, prioritizing least privilege and isolated, ephemeral environments.
5. Inspect actual privileges using observational commands and establish acceptance criteria for CI.

**Practice prerequisites:** familiarity with Dockerfiles, containers, CI runner concepts, and basic Linux commands. Hands-on exercises use Linux and require read access to runner metadata; the rootless build exercise requires rootless BuildKit pre-configured by an administrator. Configuration snippets explicitly state when they are structural examples only.

## 2. Privilege Model in a Build

A build typically involves multiple actors:

| Actor | Role | Privileges to evaluate |
| --- | --- | --- |
| CI control plane | Receives commit/merge request events, dispatches jobs | Who can modify pipelines and who grants secrets? |
| CI runner/agent | Picks up work and launches the execution environment | Host privileges, `docker` group, mounts, ability to spawn privileged containers |
| Job container/process | Checks out code, invokes `docker` or `buildctl` | Accessible sockets/APIs, files holding tokens, network egress |
| Docker daemon / BuildKit daemon | Creates build containers, resolves filesystems/networks, produces artifacts | Actual UID, namespaces, Linux capabilities, devices, storage, and sandbox policies |
| Build steps | Executes commands from the Dockerfile or build scripts | Can it run code controlled by the PR author? What is it allowed to read? |
| Registry / cache / artifact store | Receives images, layers, cache, SBOMs, and metadata | Read/write permissions, mutable tags, can sensitive data be pushed? |

The `docker` CLI is only a **client**. The client calls a Docker daemon. When a rootful daemon receives requests over a trusted socket, it can launch containers with mounts, network settings, or privileges that a normal shell user could not perform directly. Consequently, **permission to call the daemon API** often matters more than the UID of the process running the CLI.

```mermaid
flowchart TD
    A["Commit / Merge request"] --> B["Pipeline and CI runner"]
    B --> C["Job: docker CLI / buildctl"]
    C --> D{"Builder connection endpoint"}
    D -->|"Host Docker socket"| E["Docker daemon on host"]
    D -->|"TCP to DinD"| F["Docker daemon in DinD service"]
    D -->|"Dedicated socket / API"| G["Rootless builder or isolated builder"]
    E --> H["Build steps, cache, image"]
    F --> H
    G --> H
    H --> I["Artifact / Registry"]
```

The diagram illustrates **privilege flow**, not an assumption that every path is safe by default. The exact same Dockerfile can carry vastly different risk levels depending on which builder CI chooses.

### 2.1. Why Must Code in a Dockerfile Be Treated as Executable Code?

Example:

```dockerfile
FROM alpine:3.21
RUN wget -qO- https://example.invalid/install.sh | sh
```

The `RUN` command executes in the build environment, can access the network, and inherits privileges granted by the builder. The URL above is illustrative only, not an address to execute. Beyond `RUN`, package managers, install scripts, Git hooks, or build tools can also execute dependency code. A PR modifying the Dockerfile, build scripts, or dependencies can alter execution behavior before the code is reviewed.

Practical rule: **untrusted source code entails an untrusted build process**, even if the job's purpose is merely "PR validation."

## 3. Three Architectures Often Misnamed "Docker in CI"

### 3.1. Using the Host Docker Daemon (Docker-outside-of-Docker, DooD)

The job container mounts the runner's Docker socket:

```yaml
# WARNING PATTERN: do not use for jobs running untrusted code
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

The job runs no daemon of its own; the Docker CLI inside the job instructs the **host's daemon**. If the daemon is rootful, anyone with socket access can ask it to launch a container mounting host paths and access host resources. Granting write access to `/var/run/docker.sock` is roughly equivalent to handing **host administrative control** to code inside the job when the daemon is rootful and lacks strict authorization.

Consequences:

- A job container running under a non-root UID remains dangerous if that UID can access the socket.
- Mounting the socket read-only (`:ro`) does not make the Docker API read-only: the Unix socket endpoint still accepts commands controlling the daemon.
- Adding a user to the `docker` group on the host typically equates to granting control over the rootful daemon.
- Never use `chmod 666 /var/run/docker.sock` to "fix" permission errors; that widens who can control the daemon.

If the connection is to a **rootless Docker socket**, blast radius is more bounded to the owner of the rootless daemon, yet anyone accessing the socket still controls all workloads and data on that daemon. Never share the same rootless daemon across untrusted groups.

### 3.2. Docker-in-Docker (DinD)

DinD launches a **second Docker daemon** inside a service container; the job connects to that daemon. In many traditional configurations, the DinD service requires `--privileged` mode to manage nested containers, cgroups, storage, and networking.

```yaml
# UNSAFE PATTERN — for recognition only, do not copy into production CI
image: docker:cli
services:
  - name: docker:dind
    alias: docker
variables:
  DOCKER_HOST: tcp://docker:2375
  DOCKER_TLS_CERTDIR: ""
build:
  script:
    - docker info
    - docker build -t app:demo .
```

In this GitLab CI-style example, runner settings outside the YAML may have enabled `privileged = true`; the lines above **do not by themselves prove** whether the runner is privileged. `2375` illustrates an unencrypted TCP connection with TLS disabled. This path must not be used over networks accessible to other parties.

A `--privileged` container is typically granted nearly all Linux capabilities, broader device access, and relaxed protections such as seccomp or LSM policies depending on the runtime. Because DinD still shares the **host kernel**, a daemon inside a container does not establish a VM-like security boundary. The kernel, drivers, cgroups, filesystem, and devices remain host-facing attack surfaces.

**Rootless DinD does not automatically mean unprivileged:** some CI setups run a rootless Docker daemon inside a service container yet still must grant `privileged` to the outer service container due to deployment constraints. You must check **both the outer container's privileges** and the inner daemon's privileges, rather than looking solely at an image name containing "rootless."

### 3.3. Dedicated, Reduced-Privilege, or Host-Daemonless Builders

Examples of architectural choices:

- **Rootless BuildKit:** daemon and workers run under a non-root Linux account using user namespaces and compatible filesystem/network backends.
- **Rootless Podman/Buildah:** rootless build workflows can operate without exposing a rootful Docker socket to the job.
- **Dedicated remote builder:** the job sends the build context to a daemon on a separate host/VM with authentication and restricted permissions.
- **Ephemeral builder VMs:** create a fresh environment per job or trust boundary, then destroy it to limit residual cache, tokens, and persistence.

"Rootless" describes only part of the privilege model. Check **which host runs the builder, who owns the socket, whether namespaces actually apply, what data is mounted, whether cache is shared, and what code is accepted**. Rootless still shares the Linux kernel and does not eliminate every kernel vulnerability attack vector.

## 4. Threat Model: From PR to Runner, Image, and Registry

Suppose an external user opens a merge request in a repository. If the pipeline runs PR content on a shared runner, grants host Docker socket access, or launches privileged DinD, the following risk paths exist:

| Asset to protect | Attack path | Potential impact |
| --- | --- | --- |
| CI host and other jobs | Controlling a rootful daemon or exploiting elevated privilege surfaces | Read/modify host files, tamper with other containers, escape job boundary |
| CI secrets and tokens | Environment variables, mounted files, metadata credentials, logs, or layers | Leak registry keys, cloud accounts, deploy tokens |
| Output image | Injecting malicious commands via Dockerfile/dependencies/build scripts | Backdoored image undetected by CVE scanners |
| Cache and artifacts | Shared writable cache, cache exports holding sensitive data | Poison subsequent builds, data leakage, non-reproducible builds |
| Registry | PR job has push credentials or overwrites tags | Replace legitimate images, publish unapproved artifacts |
| Runner availability | Build exhausts CPU, disk, inodes, network; nested daemon leaves layers behind | DoS, disk exhaustion, disruption to co-located workloads |

A concrete attack path:

1. An attacker modifies a dependency installation script invoked by `RUN` or a CI command.
2. The MR pipeline automatically executes the script on an overly privileged builder.
3. The script probes for a Docker socket, credential files, metadata endpoints, or registry tokens inadvertently exposed in the job environment.
4. If it can control a rootful Docker daemon, the attacker can instruct the daemon to spawn workloads with host mounts; otherwise, it can still steal exposed secrets and poison artifacts or cache.
5. Stolen tokens or images can impact downstream publishing and deployment.

This is a **capability model**, not an assertion that any specific runner is compromised. Assessments must prove the job's actual privileges.

### 4.1. Easily Overlooked Scenarios

- **Fork PRs vs. internal PRs:** policies granting secrets, cache, and push rights can differ; measure against actual CI events.
- **Multi-tenant runners:** a shared socket or daemon cache creates a trust boundary larger than a single job.
- **Docker CLI inside a container:** does not prove the daemon is also inside that container; check `DOCKER_HOST` and context.
- **TLS on the Docker API:** transport encryption and authentication help, yet an already fully authorized client can still control the daemon. TLS does not solve API authorization.
- **Long-lived builders:** tokens, caches, filesystems, networks, and configs lingering after a job can affect the next build.
- **BuildKit entitlements:** `security.insecure` and `network.host` can relax build-step sandboxing if allowed by the daemon and requested; do not enable them merely to bypass build failures.

## 5. Selecting an Architecture by Trust Level

| Deployment model | Key privileges and boundaries | Suitability assessment |
| --- | --- | --- |
| Job mounts `/var/run/docker.sock` from rootful host | Job can control the rootful daemon on the runner | High risk, especially with untrusted PRs and shared runners |
| DinD service running `--privileged` | Nested daemon, yet service container holds high host privileges | High risk; requires VM host isolation and restricted code sources |
| Rootless DinD where outer service remains privileged | Inner daemon is rootless; outer container privileges still apply | Does not qualify as "unprivileged" policy compliance |
| Rootless BuildKit / Podman / Buildah on dedicated host | Non-root builder, proper namespaces, dedicated socket | Suitable for medium-risk jobs; still requires secret, network, and cache isolation |
| Builder inside an ephemeral VM per source/task | Independent kernel, storage, and lifecycle boundaries | Preferred when building untrusted code or requiring strong separation |
| Multi-team shared remote builder | Depends on auth, authorization, isolation, cache, and lifecycle | Suitable only with verified tenant/job isolation |

There is no single absolute secure setup for every team. Practical decision flow:

1. **Identify who can modify executed code:** external contributors, internal developers, maintainers, or release automation.
2. **List exposed assets:** registry write access, cloud credentials, private source, SSH keys, runner filesystem.
3. **Separate build platforms:** route untrusted code jobs to ephemeral VMs/builders; release jobs consume only approved code and artifacts.
4. **Eliminate unnecessary privileges:** do not mount the host Docker socket, do not enable privileged by default, and avoid host network/hostPath unless strictly required.
5. **Verify with runtime evidence:** reviewing YAML and runner config is not enough; inspect process UIDs, sockets, Pod securityContext, token permissions, and admission policies.

## 6. Two-Tier Trust Pipeline Design

A practical design splits into two domains:

```text
Untrusted commit / PR
    |
    +--> lint, unit tests, test build
         |  ephemeral runner/VM
         |  no push tokens, production secrets, or host Docker socket
         |  isolated cache, restricted network privileges
         +--> test results, scans, experimental SBOM
                   |
          review + branch protection + valid conditions
                   |
Trusted branch / commit
    |
    +--> release build in dedicated environment
         |  controlled dependencies, Dockerfile, build tools
         |  short-lived build secrets, scoped strictly when needed
         +--> scan, SBOM, provenance, signing/verification
                   |
            publish with narrowly scoped credentials
                   |
            controlled deployment
```

Key principles:

- **Never grant registry push or cloud deploy tokens to jobs running untrusted PR code.** Both CI scripts and Dockerfiles can execute code from the PR.
- **Never automatically "promote" an untrusted PR artifact to a release artifact.** If using artifacts built in a lower-trust environment, bind and verify them against commits, provenance, and release policies; the common pattern is rebuilding from the approved commit.
- **Never share writable caches** between untrusted PRs and release builds. For read-only cache usage, evaluate cache poisoning vectors and metadata sources.
- **Separate build and publish roles:** the builder only needs read access to dependencies/base images; the publish job receives write access to the target repository and short-lived tokens.
- **Pair builder security with supply-chain security:** pin digests of base images and build tools, verify dependency origins, generate SBOMs, scan contents, record provenance, and verify signatures per organizational policy.

Example GitLab CI structure for a runner **already configured** with rootless BuildKit and a job-dedicated socket:

```yaml
# Illustrates a non-publishing build flow; replace tags, UID, and paths
# with verified values from your real runner.
stages:
  - build

build_check:
  stage: build
  tags:
    - ephemeral-rootless-builder
  variables:
    BUILDKIT_HOST: "unix:///run/user/1000/buildkit/buildkitd.sock"
  script:
    - test -S /run/user/1000/buildkit/buildkitd.sock
    - buildctl --addr "$BUILDKIT_HOST" debug workers
    - buildctl --addr "$BUILDKIT_HOST" build --frontend dockerfile.v0 --local context=. --local dockerfile=. --output type=oci,dest=image.oci.tar
  artifacts:
    paths:
      - image.oci.tar
    expire_in: 1 day
```

**Mandatory assumptions:** the runner is an ephemeral machine/VM; the BuildKit daemon already runs under the corresponding non-root UID; the socket belongs strictly to the job or a single trust domain; runner policies do not grant privileged mode, host Docker sockets, or release secrets. If the job runs inside a container, verify how the socket is passed into the job, socket permissions, and cross-job access possibilities. The tag name `ephemeral-rootless-builder` does not by itself guarantee these properties.

`--output type=oci` only exports an OCI image layout to an artifact; it does not push to a registry. Artifact uploads must also enforce read access controls and retention limits.

## 7. Linux and Kubernetes Privilege Controls for Builders

### 7.1. Protective Layers to Evaluate Together

| Control | Effect | Limits to remember |
| --- | --- | --- |
| Non-root daemon/build worker | Reduces Linux privileges if the builder is exploited | Rootless still shares the host kernel |
| User namespaces | Maps UID 0 inside the namespace to a non-root UID on the host | Must verify mappings and kernel policies; container UID alone does not reflect host privileges |
| Minimal capabilities | Restricts permitted kernel operations | `--privileged` can break least-privilege models |
| `allowPrivilegeEscalation: false` | Blocks certain privilege escalation paths via exec/setuid in containers | Does not fix host socket exposure or an overly privileged daemon |
| Seccomp / AppArmor / SELinux | Reduces syscalls and sensitive actions | Depends on runtime, kernel, profiles, and compatibility |
| No sensitive hostPath mounts | Prevents exposing host sockets, filesystems, or credentials | Must also check volumes, mount propagation, and devices |
| Restricted network egress | Reduces secret exfiltration and unintended outbound traffic | Builds may still need registries/package mirrors |
| CPU, memory, disk quotas | Mitigates DoS from builds or caches | Must be enforced across cgroups, VMs, and actual storage |

In Kubernetes, Pod Security Admission at the `restricted` level blocks many privileged configurations, though some legacy build tools cannot run under those constraints. When a build fails, **never enable `privileged` or `seccompProfile: Unconfined`** just to "make it run"; switch to a policy-compliant builder or use a dedicated VM builder with controlled privileges and lifecycle.

Illustrative `securityContext` orientation for an unprivileged Pod (not a manifest guaranteeing every rootless builder will work inside it):

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 1000
  runAsGroup: 1000
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: build-client
    securityContext:
      privileged: false
      allowPrivilegeEscalation: false
      capabilities:
        drop:
          - ALL
```

The snippet above only highlights **fields to inspect**. A complete Pod still needs an image, volumes, resource policies, service account, and matching configuration. Cluster policies may impose additional rules on volumes, write access, and user namespaces.

### 7.2. Prerequisites for Rootless Deployment

Rootless BuildKit can depend on user namespaces, UID/GID mappings in `/etc/subuid` and `/etc/subgid`, runtime directories, compatible overlay or FUSE drivers, and kernel settings. Support varies across distros, runners, and clusters.

An `operation not permitted` error when mounting or creating user namespaces is **not a sufficient reason to enable runner-wide privileged mode**. Investigate the underlying limitation and choose a supported option: rootless on a suitable VM, a remote builder, or pipelines using prebuilt images. Modes that drop process sandboxing or enable unsafe entitlements must be treated as trust boundary changes, not harmless workarounds.

## 8. Build Secrets, Cache, and Publish Permissions

Builders need to download private dependencies or push images, and how tokens are delivered determines exposure risk.

**Never pass secrets via `ARG`, `ENV`, `COPY`, or hardcode them in Dockerfiles.** Values can appear in image history, layers, logs, cache exports, or metadata depending on usage. Deleting a file in a subsequent `RUN` does not guarantee the secret is gone from older layers. Never put an entire home directory or `.env` into the build context.

Example Dockerfile using a BuildKit secret mount for private npm configuration:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --ignore-scripts

FROM deps AS build
COPY . .
RUN npm run build

FROM deps AS prod-deps
RUN npm prune --omit=dev

FROM node:22-alpine
ENV NODE_ENV=production
WORKDIR /app
RUN addgroup -S app && adduser -S -G app app
COPY --from=build --chown=app:app /app/dist ./dist
COPY --from=prod-deps --chown=app:app /app/node_modules ./node_modules
USER app
CMD ["node", "dist/server.js"]
```

From a trusted job with the proper builder selected:

```bash
# /secure/ci/npmrc is provisioned short-lived by the secrets system,
# outside the repository or build context.
docker buildx build \
  --secret id=npmrc,src=/secure/ci/npmrc \
  --tag app:local-check \
  --load .
```

Checkpoints:

- `/root/.npmrc` is mounted only into **that RUN instruction** and does not enter the layer produced by the mount. Privileged scripts running in that step can still **read** the secret during the mount; therefore, use only with trusted code and dependencies.
- `npm ci --ignore-scripts` reduces dependency install scripts if the application allows it; projects requiring native scripts must assess risk and pin dependencies.
- Avoid printing `.npmrc` contents or running debug scripts that expose tokens; inspect logs and image history before release.
- `--load` imports the image into the image store of the Docker daemon the CLI connects to. If the goal is avoiding a rootful Docker socket altogether, use `buildctl` with rootless BuildKit and OCI output as shown in the lab; **the buildx command itself does not prove rootless execution**.
- The `node:22-alpine` and `alpine:3.21` tags in this lesson are illustrative only. In release pipelines, pin appropriate versions and verified digests; update in a controlled manner.
- Add `.dockerignore` rules for `.git`, `.env`, private keys, credentials, and unneeded artifacts; verify no legitimate build input is accidentally excluded.
- Issue separate tokens per action: pull dependencies, push images, sign artifacts, deploy. Do not grant all permissions with a single omnipotent token.

Example inspection commands when leakage is suspected (using only dummy values or authorized data):

```bash
docker history --no-trunc app:local-check
docker image inspect app:local-check
```

These two commands can catch some mistakes like tokens in `ARG`/`ENV`, yet they **do not conclusively prove there are no secrets in filesystem layers, cache, or artifacts**. Also inspect build context, cache exports, SBOM/provenance, logs, and dedicated secret scanner results.

## 9. Practice 1: Investigating Who Controls the Builder

**Objective:** Map the privilege flow on the current Linux runner using read-only commands. Run on a test runner or an environment you are authorized to inspect; do not attempt container escapes.

### Step 1 — Identify the User and Docker Endpoint

```bash
id
id -nG
docker context show
docker context inspect
docker info --format '{{json .SecurityOptions}}'
```

Interpretation:

- If `id -nG` includes the `docker` group and the Docker daemon is rootful, treat that access as high privilege.
- `docker context inspect` shows the endpoint the client uses; it may be a Unix socket, SSH, or TCP. `DOCKER_HOST` and related variables can override context behavior; inspect them per non-disclosure policies.
- `SecurityOptions` may show rootless, userns, and seccomp info; cross-check with the daemon process and host. Do not infer rootless solely from the job UID or Dockerfile.

### Step 2 — Inspect Sockets and Processes (When Authorized on the Linux Host)

```bash
stat -c '%A %U:%G %n' /var/run/docker.sock
ps -eo user,pid,args | grep -E '[d]ockerd|[b]uildkitd|[r]ootlesskit'
```

If the socket does not exist, it may be a remote endpoint or a non-Docker builder. If `stat` returns permission denied, document the observation gap and ask the runner administrator for evidence; do not change socket permissions.

Record in the review report: **who owns the socket, which UID runs the daemon, which host/VM hosts the daemon, and which jobs can connect**.

### Step 3 — Check for Signs of DinD, Host Sockets, and Privileges

For a specific pipeline, read the job/runner configuration within authorized scope; look for:

- `docker:dind`, `DOCKER_HOST`, ports `2375`/`2376`, `DOCKER_TLS_CERTDIR`.
- `privileged`, `/var/run/docker.sock`, `hostPath`, `/dev/fuse`, `hostNetwork`, `security.insecure`, `network.host`.
- Secret variables and push tokens granted to merge requests; shared vs. dedicated runner tags.

If the job runs in Kubernetes and you have read access to the Pod:

```bash
kubectl -n "$NS" get pod "$POD" -o jsonpath='{range .spec.containers[*]}{.name}{" privileged="}{.securityContext.privileged}{" escalation="}{.securityContext.allowPrivilegeEscalation}{"\n"}{end}'
kubectl -n "$NS" get pod "$POD" -o yaml
```

In Kubernetes output, an omitted `privileged` field normally defaults to false, yet **an absent field is not proof that all protections are enabled**. Inspect volumes, Pod- and container-level securityContexts, service accounts, host namespaces, and admission policies. If there is a DinD sidecar, inspect **the sidecar too**, not just the job container.

### Findings Recording Template

| Question | Evidence | Acceptance criteria |
| --- | --- | --- |
| Where does PR code run? | CI event, runner ID, environment type | Clear execution path, separated trust domains |
| Who is the actual daemon? | Endpoint, socket owner, daemon UID/PID | PR jobs cannot control a host rootful daemon |
| Is the service privileged? | Runner config, Pod spec, runtime inspect | No privileged mode in environments receiving untrusted code |
| What secrets does the job hold? | CI policy and permission list, without printing values | No publish/deploy tokens in PR jobs |
| Are cache and registry separated? | Cache namespace, IAM/token scope | No shared writable cache from PRs into releases |
| Is the host reused after the job? | VM/runner lifecycle, cleanup logs | Destroyed or reset to trusted state after the task |

**Passing outcome:** documented evidence of endpoint, daemon UID, privilege level, secret scope, and runner isolation. If an item cannot be verified, mark it "unverified"—never assume "safe."

## 10. Practice 2: Building an Image via Rootless BuildKit

This exercise **does not require mounting a rootful Docker socket** and does not require DinD. It demonstrates a client submitting a build to a rootless BuildKit daemon pre-configured by an administrator.

### Prerequisites

- A Linux runner or dedicated VM with `buildctl` and rootless BuildKit running under a regular user.
- User namespaces, filesystem driver, and runtime directory configured compatibly with the distro.
- Current user's BuildKit socket exists at `$XDG_RUNTIME_DIR/buildkit/buildkitd.sock` (the exact path may differ on real systems).
- Do not grant `--privileged`, host Docker socket, `security.insecure`, or release tokens just to complete the lab.

Create a temporary test directory **on the lab VM** with a Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
USER app
CMD ["sh", "-c", "id; echo build-ok"]
```

Place the Dockerfile above in the current directory and run:

```bash
id -u
test -n "$XDG_RUNTIME_DIR"
test -S "$XDG_RUNTIME_DIR/buildkit/buildkitd.sock"

# Identify the daemon: actual UID must be the configured non-root user.
ps -eo user,pid,args | grep '[b]uildkitd'

# Prove the client connects to the intended BuildKit socket.
buildctl --addr "unix://$XDG_RUNTIME_DIR/buildkit/buildkitd.sock" debug workers

# Export output as an OCI archive; no registry push rights needed.
buildctl --addr "unix://$XDG_RUNTIME_DIR/buildkit/buildkitd.sock" build \
  --frontend dockerfile.v0 \
  --local context=. \
  --local dockerfile=. \
  --output type=oci,dest=image.oci.tar

test -s image.oci.tar
tar -tf image.oci.tar
tar -xOf image.oci.tar index.json
```

**Verification:**

1. `id -u` is a non-root UID; the owner and PID of `buildkitd` are verified on **the host running the daemon**, not only inside the job namespace.
2. `buildctl ... debug workers` connects to the expected endpoint. Verify there is no hidden connection to `/var/run/docker.sock` and no shared rootful daemon.
3. The build finishes, `image.oci.tar` is non-empty, and `index.json` is valid OCI metadata. This proves artifact creation, **not that the image is free of vulnerabilities**.
4. Runner/VM review confirms no privileged mode, sensitive hostPath, publish tokens, or shared cache with untrusted sources.
5. To verify the runtime process runs non-root, you can load the OCI archive into a safe runtime in the lab environment and run the image to observe `id`; `USER app` in the Dockerfile governs runtime only.

Rootless BuildKit **is not achieved simply by running `buildctl`**. `buildctl` is a client; actual security depends on how the daemon is launched and constrained by the kernel, user namespaces, and runner.

### Common Troubleshooting Table

| Symptom | Possibilities to check | Controlled remediation |
| --- | --- | --- |
| `no such file or directory` on BuildKit socket | Daemon not running, wrong `XDG_RUNTIME_DIR` or path | Verify endpoint and user process, start service properly configured |
| `permission denied` on socket | Mismatched owner/UID, improperly shared socket | Fix ownership and per-job socket design; never chmod world-writable |
| `operation not permitted` on mount | User namespace, seccomp, storage driver, or kernel lacks support | Collect logs and move to a supported rootless environment; do not enable privileged |
| Missing network rights or cannot pull base image | DNS, proxy, registry policy, egress rules | Allow only specific endpoints via allowlist and narrow credentials |
| Artifact fails to load | Incompatible export format/runtime capability | Check `--output`, OCI layout, import tool |
| Build succeeds yet still shares a rootful daemon | Runner configuration and endpoint lack isolation | Treat lab as failing the security goal; fix architecture and re-verify |

## 11. Controls to Automate in CI and Clusters

**Configuration layer:**

- Scan CI/IaC policies to detect `privileged: true`, Docker socket bind mounts, sensitive `hostPath`, unauthenticated Docker TCP, and unsafe entitlements.
- Enable appropriate admission/policies to block privileged Pods, host namespaces, allowPrivilegeEscalation, and unnecessary capabilities in builder namespaces; track exceptions with owners.
- Manage runners as code; restrict who can edit runner tags, executor settings, and secret policies.
- Require authentication and encryption for remote builders; restrict with network policies/firewalls; never expose the Docker API on open networks.

**Build artifact layer:**

- Allow only base and dependency sources covered by trust policies; pin digests and use trusted mirrors when appropriate.
- Control build context, keep secrets out of layers and cache; inspect image history and scan for secrets before publishing.
- Generate SBOMs, scan for vulnerabilities and image policy compliance; sign or verify provenance if supported.
- Use separate repositories/tags for test and release environments; grant push rights solely to valid release jobs.

**Operational layer:**

- Audit who creates runners, who grants privileges, which jobs connect to daemons, which images are exported/pushed, and which tokens are used.
- Collect build and daemon logs securely with automatic secret masking; sensitive logs must have retention limits and restricted read access.
- Enforce CPU/memory/disk quotas and clean up VMs/caches per job lifecycle; restrict persistent cross-tenant data.
- When an anomalous job is detected, isolate the runner, revoke/rotate related tokens, collect evidence per procedure, destroy and rebuild the build environment, and audit published images and provenance before recovery.

## 12. Evaluation and Decision Scenarios

### Scenario A — "The job container doesn't run as root, so it's safe?"

**Facts:** The Docker CLI inside the job runs as UID 1000, yet `/var/run/docker.sock` from a rootful host is mounted in.

**Assessment:** Not safe. Controlling a rootful daemon via the socket far exceeds the CLI's UID 1000. Remove the mount, move the job to an isolated dedicated builder, and audit who can access the socket.

### Scenario B — "Is DinD inside a rootless service sufficient?"

**Facts:** The service image is named rootless, yet the runner executor sets `privileged = true`.

**Assessment:** Does not satisfy unprivileged requirements. You must check the outer service's privileges, devices/LSMs, inner daemon UID, host access capabilities, and runner isolation. If this architecture is unavoidable, enforce a dedicated VM boundary and accept only code matching the accepted risk level.

### Scenario C — "Is enabling TLS on the Docker API port 2376 enough?"

**Facts:** Runners connect to a remote rootful Docker daemon, and every job receives a client certificate with full permissions.

**Assessment:** TLS mitigates eavesdropping and unauthenticated access, yet any job holding a valid credential still has full daemon control. Enforce per-job/tenant authentication, scope restrictions, dedicated sockets or builders, and short credential lifetimes.

### Scenario D — "A PR has no secrets, yet shares a writable cache with releases?"

**Facts:** Rootless builder, no registry tokens in the PR, yet the PR can export cache to the same key that release builds import.

**Assessment:** Cache poisoning and integrity risks still exist. Separate writable cache namespaces; import cache only from trusted sources and verify release outputs.

### Scenario E — "The Dockerfile ends with `USER app`?"

**Facts:** `RUN` steps before `USER app` install dependencies and pull tokens from CI; a rootful daemon runs on a shared runner.

**Assessment:** `USER app` makes the runtime image non-root, yet it does not protect the builder host or prevent tokens from being read during build steps. Fix daemon privileges, CI architecture, and secret delivery; inspect layers, history, and cache.

## 13. Lesson Completion Checklist

Check items only after collecting concrete evidence, not merely based on tool names.

- [ ] Mapped the path of code from PR to job, client, daemon, worker, cache, and registry.
- [ ] Clearly distinguished DinD, host Docker sockets, and rootless/remote builders.
- [ ] Verified the daemon UID, socket/API type, and service/sidecar privileges on actual runners.
- [ ] Jobs receiving untrusted code cannot control a host rootful Docker daemon, do not use privileged mode, and hold no release secrets.
- [ ] Build and publish are separated by trust level; push credentials have minimal scope and lifetime.
- [ ] Cache and artifacts have strict permissions; PRs cannot overwrite data trusted by releases.
- [ ] Build secrets use temporary injection mechanisms; Dockerfiles, history, layers, cache, and logs are inspected.
- [ ] When using a rootless builder, proved the daemon actually runs non-root in a user-namespace-enabled environment—not just by checking the CLI.
- [ ] Policies exist to detect/block host sockets, privileged mode, unsafe entitlements, and exposed network APIs.
- [ ] Capability exists to trace, isolate, rotate tokens, and rebuild runners after an incident.

## 14. Takeaways

**Privileges are determined at the builder boundary**, not by the "Docker-in-Docker" label, a "rootless" image name, or the `USER` of the produced image. For untrusted code, never grant control over a host rootful Docker daemon and never enable `--privileged` as a default. Choose non-root builders or ephemeral VMs based on risk; separate CI build/publish stages, govern secrets and caches, and then **verify against the real runner, daemon, and artifact evidence**. This is what gives meaning to downstream vulnerability scans, SBOMs, image signing, and registry protection in the DevSecOps chain.
