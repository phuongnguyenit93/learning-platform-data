# Isolating Build Jobs from the Host and Other Jobs

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Build Security  
> **Focus:** Designing and verifying security boundaries for container builds—from the CI machine to compilation processes, data, networking, cache, and outputs.

## 1. Why Is a Build a Security Boundary?

An image build command can execute arbitrary code. For instance, `RUN npm install` can run package lifecycle scripts; `RUN make` can invoke repository shell scripts; Maven, Gradle, or compiler plugins can also perform I/O operations. Pull requests from external contributors can modify `Dockerfile`, scripts, and dependencies. Therefore, **code used during a build must be treated as potentially untrusted input**, even when the pipeline's sole purpose is "compile and test."

Example: an organization runs two pipelines on the same CI machine:

- Job A builds an image from an unreviewed pull request.
- Job B creates a release image and holds a token to push images to an internal registry.

If Job A can access the Docker socket, working directories, caches holding sensitive data, or Job B's credentials, separating job names in CI YAML creates no real security boundary. Job A can leak secrets, tamper with Job B's output, or exhaust resources so Job B cannot complete.

**The goals of build isolation** cover three properties:

1. **Confidentiality:** a build cannot read host data, other jobs' data, or ungranted secrets.
2. **Integrity:** a build cannot modify the host, CI tooling, caches/artifacts of another trust domain, or release outputs.
3. **Availability:** a failing, compromised, or resource-hogging build does not paralyze the runner or neighboring builds.

Build isolation is a defensive layer across the entire container supply chain: source code → build → image/SBOM → registry → running workloads. This lesson focuses on **securing the build execution environment**. Vulnerability scanning, image signing, and runtime monitoring complement isolation, but they cannot replace it.

## 2. Trust Model: What Needs to Be Isolated from What?

### 2.1. Terminology

| Component | Role | What to protect |
|---|---|---|
| **Host** | Physical machine or VM running the runner and builder | Kernel, filesystem, network, administrative sockets, system accounts |
| **CI runner** | Receives jobs, checks out source code, invokes build tools | CI tokens, workspace, configuration, orchestration privileges |
| **Builder** | Docker/BuildKit, Podman/Buildah, or equivalent tool | Processes executing `RUN`, snapshots/layers, build cache |
| **Build context** | Set of files provided to the builder | Must not contain keys, tokens, `.env`, or unneeded internal docs |
| **Other jobs** | Concurrent or sequential jobs on the same runner | Workspace, test outputs, cache, credentials |
| **Artifact/registry** | Storage and distribution target for output images | Allow only authorized jobs to publish or modify images |

Do not confuse three levels:

- **Job isolation:** Job A cannot touch Job B's resources or credentials.
- **Builder isolation:** `RUN` processes do not automatically gain control over the host or daemon.
- **Infrastructure isolation:** if a build container is compromised or exploits a kernel bug, damage is contained to a dedicated VM/node.

Containers share a kernel with the host; namespaces and rootless mode reduce privileges, yet **do not provide the same boundary as a dedicated VM**. For untrusted code, an ephemeral VM per job or a sandbox platform with equivalent isolation is usually the stronger choice.

### 2.2. Trust Flow Diagram

```mermaid
flowchart TD
    A["Pull request / untrusted source"] --> B["CI scheduler"]
    B --> C["Short-lived runner, dedicated to job"]
    subgraph S["Sandbox boundary of a single job"]
      C --> D["Least-privilege builder"]
      D --> E["RUN process inside sandbox"]
      D --> F["Workspace and cache scoped by trust"]
      E --> F
    end
    S --> G["Image / logs / test results"]
    G --> H{"Allowed to release?"}
    H -- "No: PR" --> I["Report results only"]
    H -- "Yes: trusted branch + review" --> J["Separate release job, short-lived credentials"]
    J --> K["Registry"]
```

Key point: **publishing privileges must live in a different trust boundary**, not be handed to every job that successfully builds.

### 2.3. Minimal Threat Model

| Threat source | Attack path | Potential impact | Priority control |
|---|---|---|---|
| Dockerfile/scripts from unknown PR | Execute malicious commands in `RUN` | Read host data, download malware, steal tokens | Ephemeral runner; rootless builder; no secrets |
| Host Docker socket mounted into job | Call Docker API to spawn container with host volume | Can take control of rootful Docker host | Never mount `/var/run/docker.sock` into untrusted jobs |
| Builds A and B share workspace/cache | Read residual files, poison cache | Info disclosure, corrupting other builds | Fresh workspace; cache per trust domain; clean up post-job |
| `--privileged` or host namespaces | Drops multiple container boundaries | Expands host/kernel attack surface | Deny by default; review exceptions |
| Unrestricted network egress | Exfiltrate source/secrets, reach internal services | Data leak or lateral movement | Deny egress by default; open only required endpoints |
| "Fork bomb" or extreme-load build | Exhausts CPU, RAM, PIDs, disk | Disrupts other jobs and runners | cgroups, quotas, timeouts, concurrency limits |
| Reused self-hosted runner | Malicious state persists across jobs | Steals data from subsequent jobs | Ephemeral runner/VM, destroy and recreate |

## 3. Isolation Layers That Must Work Together

No single defensive layer is sufficient. Design along these axes:

### 3.1. Identity and Privileges

- Run the runner/builder under a **dedicated service account**, never a host admin account; separate identities across project groups or trust levels.
- Prefer **rootless** (user namespaces mapping container UID/GID to unprivileged host UID/GID). "Root" inside a user namespace is not host "root."
- Never automatically grant `sudo`, the Docker group, daemon sockets, `--privileged`, `CAP_SYS_ADMIN`, host PID/network/IPC, or host system mounts.
- Apply seccomp and AppArmor/SELinux where supported; disable privilege escalation; drop unnecessary capabilities.
- Distinguish a **rootless builder** from **running the Docker CLI as a normal user while controlling a rootful Docker daemon**: the latter can still control the host via the daemon.

### 3.2. Namespaces and Filesystems

- PID, mount, user, IPC, and network namespaces limit visibility into and interference with external processes, mounts, identities, and networks.
- Mount only required source directories; default to read-only whenever feasible. Use ephemeral volumes for outputs; never pass `/`, `/etc`, `/root`, `/var/run`, or host home directories into the build environment.
- Give each job its own workspace, created fresh and destroyed upon completion; **do not assume deleting directories after a job cures a compromised runner**.
- Exclude unnecessary files from the build context using `.dockerignore`/`.containerignore`; keep secrets out of context. Context exclusion reduces exposed data—it does not replace sandboxing.

### 3.3. Networking

- Distinguish **`RUN` process networking** from **builder/runner networking** used to pull base images, query dependencies, access registries, and export cache.
- Permit egress strictly as needed, e.g., only to approved package mirrors, registries, or proxies; block access to internal networks and cloud metadata endpoints when unnecessary.
- Prefer two phases: **controlled dependency fetch** first, followed by **offline build** from pinned versions and trusted cache.
- Egress policies must live at the infrastructure boundary (firewall/CNI/proxy) if you want to restrict both the daemon and runner; `--network=none` on the build command only controls networking for `RUN` instructions in Docker/Podman.

### 3.4. Resources and Lifecycle

- Enforce limits on CPU, RAM, PIDs, execution time, workspace/ephemeral storage size, and concurrent builds; monitor quota hits.
- Provision a fresh runner/VM/Pod per job in low-trust domains; when the job finishes, destroy the entire runtime and temporary disks.
- Separate runner pools for PRs, protected branches, signing/release jobs, and distinct tenants. When using shared Kubernetes nodes, still evaluate kernel-sharing risks; a Kubernetes namespace is not equivalent to a dedicated VM.

### 3.5. Cache, Secrets, and Publishing Rights

- Caches can retain layers, dependencies, source code, or build artifacts. Never share **writable** caches from untrusted PRs with release builds.
- Scope cache keys/namespaces by project, trusted branch, and access level; govern write permissions, TTLs, and dependency verification. For particularly sensitive jobs, disable cache or use vetted read-only caches.
- PR jobs must not hold registry write credentials, signing keys, cloud keys, or high-privilege CI tokens.
- In trusted builds requiring secrets, use short-lived, narrowly scoped secret mounts; never pass secrets via `ARG`/`ENV` or `COPY`. **Secret mounts do not protect secrets from a malicious `RUN` command authorized to read that secret.**
- Separate "build/test" and "publish/sign" jobs; publishing requires branch controls, change review, and minimally scoped, short-lived tokens.

## 4. Choosing the Right Isolation Boundary

| Model | Actual isolation | Benefits | Limits and use cases |
|---|---|---|---|
| Job on shared host, shared rootful Docker daemon | Weak if the job can touch socket/daemon | Easy to deploy | Consider only for trusted code with tight permissions |
| Rootless Podman/Buildah or rootless BuildKit with dedicated user | Reduces host privilege; relies on shared kernel | Lightweight, easy build integration | Needs user namespaces/OS setup; does not stop all kernel exploits |
| Containerized builder in Kubernetes Pod, Pod Security Restricted | Reduces Pod privileges and caps resources | Manages jobs at scale | Nodes still share kernel; build tools must support restricted settings |
| Ephemeral VM/runner per job | Independent VM boundary from host | Suited for untrusted PR code | Startup time/resource overhead; still requires locking down access and secrets |
| Specialized sandbox (microVM or stronger isolation runtime) | Shrinks blast radius upon compromise | Suited for multi-tenant environments | Must verify the product's actual mechanisms and limits |

**Decision rule:** untrusted code + co-located with secrets/critical artifacts → choose an ephemeral runner/VM and **do not grant those credentials** to the job. Rootless, seccomp, quotas, and network policies remain necessary as additional defensive layers.

## 5. Sample Pipeline Design by Trust Level

An approach for a DevSecOps team handling community PRs and internal releases:

1. **Receive PR:** trigger in the "untrusted" domain; read-only source token; no secrets; enforce timeouts and egress limits.
2. **Provision dedicated runner:** ephemeral VM or isolated node/Pod; empty workspace; updated OS and builder; no host daemon socket mount.
3. **Controlled fetch:** verify image/dependency origins; pin digests and lockfiles; download via approved registries/mirrors. For builds needing no internet, drop egress during the build step.
4. **Build + test:** unprivileged builder; constrained filesystem, processes, RAM/CPU, and cache. Output only logs and reports back to the PR.
5. **Destroy runner:** delete VM/Pod, workspace, and short-lived credentials; retain metadata needed for auditing.
6. **Separate release:** run only from reviewed code on protected branches/tags. Rebuild or verify artifacts in a trusted environment; generate SBOM/signatures/attestations and push to the registry with a dedicated release identity.

Mandatory questions before letting a job run:

- Who controls the Dockerfile, scripts, and dependencies? Can outsiders modify them?
- Can the job control a daemon capable of host mounts?
- Does any data/secret exist on the runner before, during, or after the job?
- Can other jobs read/write the same cache, workspace, registry, or socket?
- If resource usage spikes or network access is attempted, which layer enforces the limit?
- If compromised, is the worst-case blast radius contained to one job, one Pod, one VM, or the entire CI node?

## 6. Practice A — Building with Rootless Podman and Verifying Isolation

**Objective:** build a simple image on Linux using a non-root account; run a `RUN` step without network connectivity; confirm neither the default Docker socket nor files outside the build context are visible.

**Prerequisites:** a Linux lab machine with Podman installed and rootless/user namespace support; network connectivity for pulling the base image; running as a regular user. Do not run lab commands with `sudo`. The example uses Alpine 3.24 (a supported branch at the time of writing) for easy practice; in real systems, pin images by verified digests and update bases regularly.

### Step 1. Check Privileges and Prepare Context

```bash
id -u
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
```

Expected: `id -u` is non-zero, and the rootless property is `true`. The UID map explains why UID 0 inside the container does not inherently equal UID 0 on the host. If rootless commands fail, inspect user namespace support, `/etc/subuid`, `/etc/subgid`, and Podman configuration; do not switch to `sudo podman` just to bypass the lab error.

```bash
mkdir -p "$HOME/lab-build-isolation/context"
cd "$HOME/lab-build-isolation"
printf 'PRIVATE-HOST-DATA\n' > host-only.txt
printf 'Hello from an isolated build\n' > context/message.txt

cat > context/Containerfile <<'EOF'
FROM docker.io/library/alpine:3.24
WORKDIR /work
COPY message.txt ./message.txt
RUN test ! -S /var/run/docker.sock \
    && test ! -e /host-only.txt \
    && cat message.txt > /result.txt
CMD ["cat", "/result.txt"]
EOF
```

`host-only.txt` resides **outside** `context/`. It is not automatically sent into the build context; this is data-scope control, not proof a container resists every host exploit. `test ! -S /var/run/docker.sock` verifies no socket was exposed to the lab's `RUN` environment.

### Step 2. Pull the Base First, Then Build Offline

```bash
podman pull docker.io/library/alpine:3.24

podman build \
  --pull=never \
  --network=none \
  --no-cache \
  -f context/Containerfile \
  -t localhost/lab-build-isolation:v1 \
  context

podman run --rm --network=none localhost/lab-build-isolation:v1
```

Expected: the build succeeds and the container prints `Hello from an isolated build`. Here:

- `--pull=never` forces the build to use the base image already in local storage; if missing, it **fails** instead of silently pulling from a registry.
- `--network=none` restricts network connectivity for `RUN` instructions; the preceding `podman pull` still needed networking.
- `--no-cache` ensures the lab genuinely re-runs `RUN` for verification; it is not a complete isolation mechanism.
- `context/` is normal input-file scoping; controlling host privileges requires rootless execution, mount permissions, and proper sandboxing.

### Step 3. Negative Verification: Attempt Network Access Inside RUN

Create a separate Containerfile in the **lab directory** to explicitly test egress blocking:

```bash
cat > context/Containerfile.network-test <<'EOF'
FROM docker.io/library/alpine:3.24
RUN wget -T 3 -qO- https://example.com
EOF

if podman build \
     --pull=never --network=none --no-cache \
     -f context/Containerfile.network-test \
     -t localhost/lab-network-should-fail:v1 context; then
  echo "FAIL: kiem tra lai network namespace / cau hinh builder"
else
  echo "PASS: RUN khong truy cap duoc dich mang trong bai thu"
fi
```

Expected: `RUN wget` fails because networking/DNS is unavailable. **Read the logs to confirm the exact reason**; other errors like a missing base image or syntax mistake do not prove network isolation. In production, `--network=none` does not block traffic from the runner or daemon to registries, remote caches, or other services; additional firewall/CNI policies are required.

### Step 4. Clean Up the Lab Environment

```bash
podman rmi localhost/lab-build-isolation:v1
rm -rf "$HOME/lab-build-isolation"
```

Run cleanup commands only against the exact lab directory you created. Never run `podman system prune` on a shared machine because it can affect other tasks' images/caches.

### Acceptance Criteria for Practice A

| Verification item | Passing evidence | If failing |
|---|---|---|
| Build runs under unprivileged account | Non-zero `id -u`, Podman reports rootless | Fix rootless setup; never escalate privileges to "pass" |
| No default Docker socket exposed | `RUN test ! -S ...` succeeds | Check volume mounts, builder config, sockets |
| No network access during `RUN` | Build attempting `wget` fails due to no network | Check `--network` flag and builder networking |
| Inputs restricted to context | Only `context/` sent to builder | Narrow context, add ignore files, audit data |
| No lab files left after cleanup | Lab directory and test image deleted | Clean up exact resources created in the lab |

## 7. Practice B — A Privilege- and Egress-Restricted Kubernetes Job

**Objective:** observe basic privilege restrictions on a Pod simulating a builder. The example uses `busybox` to test environment policies—**it does not perform an actual image build**. When substituting rootless BuildKit/Buildah, you must test user namespace, storage driver, temporary volume, and seccomp compatibility for that specific builder.

**Prerequisites:** access to a lab cluster, permissions to create Namespace/Job/NetworkPolicy, Pod Security Admission enabled, and a CNI supporting NetworkPolicy. The template below creates a dedicated `ci-build-sandbox` namespace; never impose policies onto production namespaces.

Save as `isolation-lab.yaml` in your lab environment:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ci-build-sandbox
  labels:
    pod-security.kubernetes.io/enforce: restricted
---
apiVersion: batch/v1
kind: Job
metadata:
  name: build-isolation-check
  namespace: ci-build-sandbox
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sandbox
          image: docker.io/library/busybox:1.36
          command: ["/bin/sh", "-ec"]
          args:
            - |
              id
              test ! -S /var/run/docker.sock
              test ! -e /host-root
              echo "isolation checks passed"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "1"
              memory: "128Mi"
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: ci-build-sandbox
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Deploy and verify:

```bash
kubectl apply -f isolation-lab.yaml

kubectl wait -n ci-build-sandbox \
  --for=condition=complete job/build-isolation-check \
  --timeout=120s

kubectl logs -n ci-build-sandbox job/build-isolation-check

kubectl get pod -n ci-build-sandbox
kubectl get networkpolicy -n ci-build-sandbox
```

Expected: logs show `isolation checks passed`, Pod runs under UID `10001`, no Docker socket is mounted, and the default policy denies ingress/egress for selected Pods. Pod Security `restricted` blocks many inappropriate privileged configurations. To verify actual egress enforcement, create a separate test Pod in the namespace, attempt TCP/DNS connections, and observe the result; **the existence of a NetworkPolicy object in the API does not prove the CNI enforces it**.

Component breakdown:

- `automountServiceAccountToken: false` prevents automatically mounting a Kubernetes API token for processes that do not call the API.
- `runAsNonRoot`, `runAsUser`, `allowPrivilegeEscalation: false`, dropping all capabilities, and `seccompProfile: RuntimeDefault` reduce container privileges.
- `readOnlyRootFilesystem` prevents writing to the container's root filesystem; a real builder needs bounded temporary volumes for workspace and cache.
- CPU/RAM limits partially mitigate DoS impact; ephemeral storage/PID quotas and build timeouts at the runtime/node layer are also required.
- A default-deny `NetworkPolicy` also blocks DNS egress; when dependency downloads are needed, add narrow exceptions for DNS and approved proxies/registries. Standard Kubernetes NetworkPolicy is not a complete firewall for node-level or host-network traffic.
- Namespaces/Pods do not eliminate kernel-sharing risks across workloads on the same node. For high-risk malicious PRs, use dedicated VMs/nodes or stronger sandboxes.

Clean up the lab after saving needed logs:

```bash
kubectl delete namespace ci-build-sandbox
```

This command deletes **the entire lab namespace**; run it only when you created this namespace exclusively for the lab.

## 8. CI Example — Separating Pull Request Builds from Releases

The following example runs a **build check** on pull requests using a standard GitHub-hosted VM runner. It does not push images, passes no secrets, and gives the workflow read-only repository permissions:

```yaml
name: isolated-pr-build

on:
  pull_request:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - uses: docker/setup-buildx-action@v3

      - name: Build without publishing
        run: |
          docker buildx build \
            --network=none \
            --no-cache \
            --progress=plain \
            --file Dockerfile \
            --tag local/pr-build:check \
            .
```

**Conditions for this example to succeed:** the Dockerfile does not need to download packages over the network inside `RUN`, or dependencies have already been prepared via a controlled mechanism. `--network=none` does not block pulling base images or runner/builder traffic. If the Dockerfile needs `npm install`, `apt-get`, or package registry queries inside `RUN`, design a separate fetch phase and verify inputs before running an offline build.

Notes when adapting to real environments:

- Standard GitHub-hosted VM runners are provisioned per job; **do not generalize** this property to self-hosted runners or arbitrary runner labels. Never use persistent self-hosted runners for untrusted PRs without strong isolation and post-job environment destruction.
- The example workflow uses Action version tags for readability. Production systems should pin actions to **vetted full commit SHAs** and update on a schedule.
- Avoid combining the `pull_request_target` trigger with checking out/executing untrusted PR code when the workflow has elevated tokens or secrets.
- `docker/setup-buildx-action` itself does not guarantee a "rootless" runner; the Docker CLI can control a privileged daemon inside the runner VM. **The primary boundary here is the ephemeral VM/job plus credential policy**, in addition to `RUN` network restriction.
- Separate the publish job: trigger only from protected branches/tags, use short-lived least-privilege registry tokens, and never directly release unverified artifacts produced by a PR job.

## 9. Frequently Misunderstood Configurations

### "The build container is isolated from the host because it's a container"

False if the container mounts a rootful daemon's Docker socket or runs `--privileged`. Controlling a rootful Docker daemon generally enables manipulating the host filesystem via bind mounts. Even when a builder runs **inside a container** (such as Buildx's `docker-container` driver), you must evaluate the privileges of the daemon that created that builder.

### "Running rootless means absolute security"

Rootless reduces daemon/container privileges relative to the host using user namespaces, yet processes still rely on a shared kernel and shared resources. You still need kernel/runtime updates, seccomp/LSMs, quotas, secret isolation, and to decide whether a job needs a dedicated VM. Some rootless BuildKit setups have specific networking and storage behaviors; never assume rootless automatically blocks egress.

### "Setting --network=none means there is no network egress"

For `docker buildx build` and `podman build`, this flag applies to `RUN`. Image pulls, registry access, caching, and actions executed by the runner/daemon require separate controls. Moreover, if `network.host` exceptions or privileged mode are enabled, the policy is relaxed and requires review.

### "Jobs separated by Kubernetes namespaces cannot affect each other"

Kubernetes namespaces partition API objects and API permissions; Pods may still share the same node/kernel, resources, CNI, and sometimes storage. Enforce Pod Security, RBAC, NetworkPolicy, admission policies, node isolation, and resource limits.

### "Shared caches are always safe because they only store dependencies"

Caches can hold build metadata/layers and be influenced by prior jobs' inputs. An untrusted job with write access to a cache consumed by release builds creates integrity risks. Design cache permissions around **trust domains and write capabilities**, not speed optimization alone.

### "Not passing secrets via ENV is enough"

Secrets can still leak if mounted into an untrusted `RUN` step, or if tokens sit on the runner filesystem, in command logs, or in caches. Prefer excluding secrets from PR builds; for trusted builds, scope per step, limit permissions and TTL, and keep secrets out of images/layers.

## 10. Verification Criteria Before Production CI Rollout

| Criterion | Verification method | Passing result |
|---|---|---|
| Privilege partitioning by code source | Inspect workflow events, branch protection, runner labels | External PRs cannot obtain publish tokens or run on sensitive runners |
| No exposure to host rootful daemon | Audit volume mounts, sockets, Docker group, runner privileges | No path to control host daemon in untrusted jobs |
| Least privilege | Check effective UID/GID, capabilities, seccomp, Pod Security | Rootless/non-root as designed; no privileged mode, no escalation |
| Dedicated workspace per job | Run two jobs with separate "canary" files, observe subsequent job | Job B cannot read/write Job A's canary |
| Cache isolated by trust domain | Check cache exporter/importer settings and write permissions | PR cannot alter cache consumed by trusted releases |
| Egress on need-only basis | Test connections to allowed and denied targets, inspect firewall/CNI logs | Denied targets unreachable; allowed targets work |
| Resource limits | Test quotas, timeouts, and behavior under excessive load | Job is throttled/terminated while other CI services stay healthy |
| Secrets and credentials | Audit mounts, env, logs, token scopes, TTL | PR jobs hold no secrets; publish jobs hold only matching tokens |
| Post-job state cleanup | Verify VM/Pod destruction, temporary volumes, session tokens | No leftover runner or storage can be reused illicitly |
| Traceability | Retain job ID, source revision, builder version, check results | Reproducible evidence and incident investigation support |

**Simple canary test:** run Job A writing a random string into its private workspace; run Job B under a different identity without shared mounts and verify it cannot see that string. Repeat with cache under the real configuration. If unintended data can be read, isolation criteria are not met. Never use real secrets as canaries.

### Scenario Analysis

**Scenario:** a team uses shared self-hosted runners. Partner PRs can modify `Dockerfile`. The workflow runs `docker build` and the job container mounts `/var/run/docker.sock`; after the PR, the same runner executes a release job holding a registry push token. The team plans to add `--network=none` and consider it secure.

**Assessment:** critical risks remain: the rootful daemon socket can grant strong host control; the reused runner retains state across two trust levels; release secrets are endangered. `--network=none` applies only to `RUN` and cannot restore trust to an already compromised host.

**Remediation design:** move PRs to ephemeral VMs/runners with no release credentials and no sensitive host socket mounts; give the builder least privilege and restricted egress; block PR caches from writing to release caches; publish on a dedicated pool after review using short-lived tokens. Add canary checks, policy enforcement, and audit logs before re-enabling the pipeline.

### Self-Check Questions

1. Why can `RUN make test` be regarded as executing untrusted code?
2. If a job runs with a non-root UID yet has access to a rootful daemon's `/var/run/docker.sock`, has it truly restricted host privileges?
3. Why must cache write permissions be isolated between PRs and release jobs?
4. Which network flows does `--network=none` block during a build, and which does it not block?
5. If CI has multiple tenants sharing a kernel, when should VMs or stronger sandboxes be considered?

**Suggested answers:** (1) scripts/tests/dependencies can run arbitrary commands; (2) no, the daemon still holds high privileges; (3) to prevent poisoning build data; (4) restricts networking inside `RUN`, does not replace egress policies for the runner/daemon; (5) when builds are untrusted, handle sensitive data, or require stronger tenant isolation than container namespaces provide.

## 11. Technical References

- [Docker Engine Security — Docker daemon attack surface](https://docs.docker.com/engine/security/): risks of granting daemon control and host bind mounts.
- [Docker Rootless mode](https://docs.docker.com/engine/security/rootless/): running daemon/containers as non-root and user namespace requirements.
- [Docker Buildx build reference](https://docs.docker.com/reference/cli/docker/buildx/build/): meaning of `--network`, `--cache-*`, and build options.
- [Podman build reference](https://docs.podman.io/en/latest/markdown/podman-build.1.html): `--network=none`, `--pull=never`, and build modes.
- [BuildKit rootless documentation](https://github.com/moby/buildkit/blob/master/docs/rootless.md): setup and limits of rootless BuildKit.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): requirements of the `Restricted` profile.
- [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): default-deny, CNI prerequisites, and enforcement limits.
- [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): self-hosted runner risks and reducing workflow privileges.
- [GitHub Actions — Choosing the runner for a job](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job): characteristics of GitHub-hosted runners by label.

**Takeaway:** The security boundary of a build system is defined by **the privileges build code can reach, the data it can touch, and the effects that can persist after the job**. Verifying those three things through real tests matters far more than simply seeing the word "container" in CI configs.
