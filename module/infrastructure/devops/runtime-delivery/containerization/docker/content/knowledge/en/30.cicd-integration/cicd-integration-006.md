# Distinguishing Host Socket Binding from Docker-in-Docker

## 1. Why Does a Containerized CI/CD Pipeline Need Access to Docker?

An application build pipeline often runs inside a **CI job container** for a consistent environment. Inside the job, developers run:

```bash
docker build -t example/app:ci .
docker image inspect example/app:ci
docker run --rm example/app:ci --version
```

However, a job container having the `docker` command **does not necessarily contain a Docker daemon**. The Docker CLI is a **client** sending requests to the Docker Engine API; the daemon is what actually manages images, containers, networks, volumes, and build workers.

Two common ways a CI job talks to a daemon:

1. **Binding the host's Unix socket** (Docker socket binding, often called *Docker-outside-of-Docker*, abbreviated DooD): the CI container uses the Docker daemon **already running on the host machine**.
2. **Running Docker-in-Docker (DinD)**: a **separate** Docker daemon runs inside a container, and the CI client connects to it over a socket or secured TCP.

Both can make `docker build` look nearly identical, yet **system privileges, where artifacts/caches live, bind mount paths, networking, security, and data lifecycle differ completely**.

Illustrative scenario: a GitLab Runner using the Docker executor runs a `build-image` job. With a host socket, `docker ps` inside the job can see containers across **the runner host's entire Docker Engine** if permitted. With a properly configured DinD sidecar, the same command sees only containers managed by the **DinD daemon**, not the host daemon's containers by default. Still, rootful DinD using `--privileged` introduces **major kernel/host risks** and must not be treated as a malware sandbox.

This lesson belongs to the **CI/CD Integration** chapter of module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, connecting Docker Engine, images/containers, volumes/networks, Dockerfiles, BuildKit, Compose, build optimization, and release supply-chain security.

After this lesson, you can:

- Explain the **Docker CLI → Engine API → daemon → images/containers** architecture and why installing the Docker CLI alone is insufficient.
- Identify whether a job controls a **host daemon** or a **DinD daemon**, even when both report `DockerRootDir=/var/lib/docker`.
- Compare host socket binding and DinD across **isolation, privileges, security boundaries, caching, performance, state, networking, and cleanup**.
- Understand why mounting a socket with `:ro` **does not make the Docker API read-only**.
- Understand `DOCKER_HOST`, `DOCKER_TLS_CERTDIR`, `DOCKER_TLS_VERIFY`, `DOCKER_CERT_PATH`, and TCP ports 2375/2376.
- Choose the appropriate runner model for trusted code, untrusted pull requests, multi-platform builds, or environments restricting privileged containers.
- Design illustrative GitLab CI configs for both mechanisms with explicit warnings about runner configuration, secrets, registry auth, and never mixing them.
- Run two labs **strictly on an isolated lab host**: observing a host socket and standing up a TLS-enabled DinD daemon on a private network.
- Troubleshoot common errors such as `Cannot connect to Docker daemon`, `permission denied`, TLS handshake failures, DinD startup failures, wrong bind mount paths, and unshared cache.
- Evaluate alternatives such as **remote builders, rootless BuildKit, and managed builders** without assuming any is inherently immune to risk.

## 2. Foundational Model: Docker CLI Does Not Equal Docker Daemon

### 2.1 Docker Engine Operates as Client–Server

```mermaid
flowchart LR
    JOB["CI job / terminal running docker CLI"] --> API["Docker Engine API"]
    API --> DAEMON["dockerd / Engine backend"]
    DAEMON --> BUILD["BuildKit / image build"]
    DAEMON --> IMAGES["Image store / containers"]
    DAEMON --> VOLUMES["Networks / volumes / logs"]
```

Ways the CLI selects a daemon endpoint:

- Local Unix socket: `unix:///var/run/docker.sock`, typically default on rootful Linux Docker Engine.
- TCP with TLS: `tcp://builder.example.invalid:2376` when configured and secured accordingly.
- SSH-based context: `ssh://user@builder-host` via Docker CLI mechanisms.
- Selected Docker context via `docker context use` or `--context`.
- Rootless environments often use a Unix socket under the user's runtime directory, e.g., `/run/user/<uid>/docker.sock`, rather than `/var/run/docker.sock`.

**The socket path or TCP address points to the daemon**, not necessarily where the Dockerfile source lives. These syntax examples are illustrative; never expose a Docker API directly to the public Internet merely so CI can build images.

### 2.2 Core Question: Which Daemon Does the CLI Control?

Inside the exact machine/container running Docker CLI:

```bash
docker context show
docker version
docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

`docker version` can print Client details even when the Server is unreachable. Therefore:

- **Client version output** does not prove a daemon exists or is reachable.
- `docker info` requires reaching the Server API; its output identifies daemon name, data-root, and storage driver.
- `docker context show` does not capture the full picture if environment variables like `DOCKER_HOST` or `DOCKER_CONTEXT` are set; verify CLI precedence rules.
- A CI job may accidentally set `DOCKER_HOST`, redirecting the CLI to an unintended daemon.

Before building, pruning, deploying, or deleting resources, always confirm the **host/daemon ID and trust boundary**. Targeting the wrong daemon can mean building into the wrong cache or deleting another system's containers/volumes.

### 2.3 Identical Command Syntax, Different Storage Locations

When CI invokes:

```bash
docker build -t registry.example.invalid/team/app:ci .
```

With **host socket binding**, images/caches live on the CI host's daemon. With **DinD**, images/caches live on the daemon inside DinD. The same tag `app:ci` across two daemons **does not mean the two stores share an image**.

Building a new image in a job does not automatically make it appear on production daemons; distributing across machines usually requires **pushing the image to a registry and deploying by digest**.

### 2.4 "Running Docker in a Container" Means Different Things

Distinguish these models:

| Phrasing | What Actually Happens |
| --- | --- |
| Container has the `docker` binary | CLI only; **no daemon present** |
| Container mounts host `docker.sock` | CLI talks to the **host daemon** (DooD) |
| Container runs its own `dockerd` | **DinD daemon** with its own image store |
| Client connects to remote Docker Engine via SSH/TLS | Daemon sits on another machine, not necessarily DinD |
| Daemonless/rootless BuildKit or managed builder | Builds images without granting full host Docker API to the job |

Do not call every case of "running `docker` commands inside a container" DinD. Accurate naming clarifies who manages the daemon, caches, and privileges.

## 3. Model A: Binding the Host's Docker Socket into the CI Container

### 3.1 Host-Socket Binding Architecture

```mermaid
flowchart TD
    subgraph HOST["CI Runner Host / Docker Host"]
        D["Host dockerd / Docker Engine API"]
        SOCKET["/var/run/docker.sock"]
        JOB["CI job container\nwith docker CLI"]
        APP["App container created by job"]
        OTHER["Containers of other jobs/owners"]
        STORE["Host images / volumes / networks / build cache"]
        JOB -->|"Unix socket mount"| SOCKET
        SOCKET --> D
        D --> APP
        D --> OTHER
        D --> STORE
    end
```

The CI job is **a container created by the host daemon**, and any containers created by `docker run` inside that job are **peer containers managed by the host daemon** (often called *sibling containers*), not nested containers running inside a child daemon inside the job.

This explains why:

- The job can see images/containers **not belonging exclusively to it** unless restricted by other mechanisms.
- Deleting, truncating, or stopping resources can affect other workloads on the host.
- Newly created containers can use host networking/ports, named volumes, and the host daemon's shared image store.
- When the job exits, **it does not automatically delete containers, networks, or volumes it created**.
- Image cache can be reused across jobs on the same Engine, yet also causes contention and growth.

### 3.2 Host-Socket Binding Example in a Lab Environment

On a **dedicated rootful Linux Docker Engine for lab use**, using a trusted Docker CLI image:

```bash
docker run --rm \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock \
  docker:cli \
  docker info --format '{{.Name}} | {{.DockerRootDir}}'
```

Here the container holds the Docker CLI and **starts no `dockerd` of its own**. It connects over the Unix socket to the host daemon. `.Name` normally matches the daemon name reported by `docker info` on the lab host.

**Never run this on production Docker or shared runners** just to experiment: granting the Docker socket to a container gives high-privilege API access to that container's image/entrypoint. `docker:cli` is illustrative; production should use an approved image/digest after supply-chain review.

### 3.3 Socket Mounted Without Docker CLI

An `alpine:3.x` container may see the mounted socket file yet **lack the `docker` command**:

```text
/var/run/docker.sock present ≠ docker CLI installed
docker CLI installed ≠ Docker daemon reachable
Docker daemon reachable ≠ safe permissions
```

Do not install an entire Docker daemon inside the job when the goal is solely using the CLI against another daemon; that muddies configuration and caching. Yet installing only the CLI **does not reduce risk** if the CLI receives a raw host socket.

### 3.4 Is `:ro` on the Docker Socket Safe?

Operators sometimes write:

```bash
# NOT a read-only Docker API sandbox.
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  docker:cli docker info
```

Bind-mount `:ro` restricts normal filesystem operations on the mounted inode/mountpoint; **it does not make the Docker Engine API protocol read-only**. A process can still send **mutating HTTP API requests** over the Unix socket if connection permissions permit.

Hence `:ro` **is not a defense** against a job asking the daemon to start privileged containers, mount host filesystems, modify/delete containers, or read data via Engine APIs.

### 3.5 Socket File Permissions Do Not Equal API RBAC

On many Linux hosts, `/var/run/docker.sock` is owned by root and the `docker` group. A non-root job may fail with `permission denied` if its UID/GID cannot open the socket.

Adding the user to the `docker` group or running the job as root **makes the command work**, yet on a rootful Engine simultaneously grants control nearly equivalent to host root.

**Never treat `usermod -aG docker ...` as a harmless permission tweak on multi-tenant runners.** Select an appropriate builder/runner architecture rather than `chmod 666`ing the socket.

### 3.6 Client Bind-Mount Paths Can Resolve Wrong on the Daemon

Suppose a CI job mounts host source into `/workspace` inside the job container, then runs:

```bash
# Illustrates the mechanism; /workspace need not exist on the host daemon.
docker run --rm \
  --mount type=bind,source=/workspace,target=/app,readonly \
  alpine:3.21 ls /app
```

**The host Docker daemon** resolves `source=/workspace`, not the **job container's** virtual filesystem. If `/workspace` does not exist on the host, the command fails on missing bind source even though the job container has that directory.

With `-v /workspace:/app`, the daemon may silently create an empty host directory, making the bug harder to notice. Never work around it by creating random directories on a production host. Understand **actual host paths**, runner volume mappings, and how builders stream build contexts.

Remember: **`docker build` streams a build context to the builder; `docker run -v` references paths on the Docker daemon's side. Never conflate the two.**

## 4. Model B: Docker-in-Docker with an Isolated Daemon

### 4.1 What Is DinD?

**Docker-in-Docker (DinD)** runs a new `dockerd` inside a container spawned by the outer Docker/container runtime. A CI job can either:

- Run client and daemon inside **the same DinD container**; or
- Run a **Docker-CLI-only CI job container** connecting to a **DinD service/sidecar container** over a provisioned network.

In CI, the **client container + DinD service** variant is usually easier to separate and reason about.

```mermaid
flowchart TD
    subgraph HOST["CI Runner Host / Outer Engine"]
        OUTER["Host Docker Engine"]
        JOB["CI job container\ndocker CLI"]
        DIND["DinD service container\ndedicated dockerd"]
        OUTER --> JOB
        OUTER --> DIND
        JOB -->|"TCP 2376 + TLS on private network"| DIND
        DIND --> INNERSTORE["DinD image store/cache/volumes"]
        DIND --> INNER["Containers created by DinD daemon"]
    end
```

This **separates Docker management namespaces**, not absolute kernel isolation. Rootful DinD containers need elevated privileges to run a nested daemon and spawn containers/networks, increasing host exposure.

### 4.2 Most Visible Difference: Daemon and Image Store

When the job points to DinD:

```bash
docker info
docker image ls
docker ps -a
docker volume ls
```

These commands reflect the **DinD daemon** instead of the host daemon. Host images do not automatically appear in DinD. Volumes created by DinD do not automatically become host-daemon volumes under the same name.

This reduces **resource name collisions** across jobs when each job genuinely receives its own DinD daemon. Yet it does not make DinD safe against malicious code, because the boundary still depends on outer container privileges and the shared kernel.

### 4.3 Rootful DinD Usually Requires `--privileged`

**Practice pattern for an isolated lab host only:**

```bash
docker run -d \
  --name dind-daemon-lab-006 \
  --privileged \
  docker:dind
```

This command lacks client networking/certificates and **is not a complete lab**. It highlights privileges: `--privileged` broadly expands container capabilities, device access, and default constraints, significantly weakening containment.

**Never deploy rootful privileged DinD on a multi-tenant runner accepting untrusted pull requests and claim "it's safe because the daemon is separate".** Malicious job code controlling DinD or exploiting the privileged container can still threaten the host/kernel.

### 4.4 Why DinD Also Needs Proper Overlay/Cgroups/Networking

The inner daemon relies on kernel/storage features supported by the host:

- Namespaces/cgroups for containers.
- Compatible storage driver and filesystem, typically `overlay2`.
- Network bridge/NAT/iptables or configured alternative.
- Disk/inodes and mount permissions for the inner data-root.
- Permissions to create nested containers and network interfaces.

A DinD service may fail with `failed to mount overlay` or iptables errors when the runner disallows needed operations. Never blindly add `--privileged` across all runners to bypass errors without evaluating the threat model and security posture.

### 4.5 Rootless DinD Is a Conditional Option

Docker offers **rootless DinD** variants and rootless daemon modes depending on version, host kernel/user namespaces, and drivers. They can reduce risks from running the daemon as host root, however:

- Rootless DinD **does not guarantee** privileged containers are avoided in every CI setup; some rootless DinD patterns still need privileged services due to seccomp/AppArmor/mount limits.
- Constraints exist around networking, storage, cgroups, performance, or host platforms.
- Malicious code authorized against a rootless daemon can still control everything that daemon can reach.
- Rootless does not replace runner isolation policies, TLS/secret management, or artifact scanning.

**Compare based on how the runner actually executes**, not on the word "rootless" in an image tag.

### 4.6 Image and State Lifecycle in DinD

DinD usually has its own data-root, commonly `/var/lib/docker` **inside the DinD container's filesystem namespace**. Depending on image/config, this may reside on a container writable layer, anonymous volume, or explicit named volume/bind mount.

If a fresh DinD sidecar is spun up per pipeline:

- Image store and build cache are **lost between jobs**, making subsequent builds slower.
- Automatic volumes may **linger unintentionally** depending on runner cleanup policy.
- Sharing a persistent writable DinD data-root across jobs reintroduces concurrency conflicts, secret/data leaks, and metadata corruption.
- To reuse cache safely, use **remote/registry BuildKit caches** with proper ACLs rather than sharing raw `/var/lib/docker` across independent daemons.

**Never mount the same writable Docker data-root into multiple concurrent DinD daemons.** That is not a supported cache-sharing model.

## 5. Comparison: Host Socket vs. Docker-in-Docker

| Criterion | Host Socket (DooD) | Dedicated DinD Daemon |
| --- | --- | --- |
| Docker daemon used by job | **Host daemon** | **Daemon inside DinD container/sidecar** |
| Job needs `docker` CLI? | Yes | Yes, if client runs in separate job container |
| Job runs its own `dockerd`? | No | Yes, handled by DinD service |
| Common API endpoint | `unix:///var/run/docker.sock` | `tcp://docker:2376` with TLS or dedicated Unix socket |
| Image store | Shared with host daemon | Isolated to DinD |
| Created containers | Managed by host Engine | Managed by inner daemon |
| "Nested" daemons? | No nested daemon | Yes, nested daemon |
| Cross-job build cache | Potentially reused on host | Typically ephemeral when DinD resets |
| Host impact risk | **Very high** with raw rootful host socket | **Still high** with privileged/rootful DinD; different mechanism |
| Privileged container required? | Not to use socket, though API remains powerful | Usually yes for rootful DinD |
| Socket/API auth | Unix socket permissions/GID | TLS certificates or internal socket |
| Client misdirected to wrong daemon | Can hit wrong host resources | Can hit wrong DinD/host |
| Bind mount source | Path on **host daemon** | Path inside **DinD daemon** filesystem/mounts |
| Named volumes | Owned by host daemon | Owned by DinD daemon |
| `docker compose up` | Creates host sibling containers | Creates containers under DinD daemon |
| Port publishing | Can occupy host ports | Inner ports in nested network; requires topology/NAT design |
| Networking/iptables | Mostly host Docker networks | Nested Docker networks/NAT, possible extra overhead |
| Daemon lifecycle | Tied to runner host | Can be created/destroyed per job |
| Cleanup | Job may leave host resources behind | DinD/service/storage cleaned per runner lifecycle |
| Debugging caches/images | Inspect host daemon | Inspect inner daemon |
| Safe on shared hosts? | **No** for untrusted code | Also **no** for unisolated privileged DinD |
| Standard fit for untrusted PRs? | Never grant raw socket | Never unisolated privileged DinD; consider sandbox/managed builder |
| Registry push | Needs registry auth | Also needs registry auth |
| Multi-platform builds | Depends on Buildx/builder support | Depends on Buildx/builder support |
| Supply-chain security | Review Dockerfiles/secrets/caches | Also review, plus daemon/container privileges |

**Table summary:** Host sockets are **simpler to wire and reuse cache**, yet expose the host Engine. DinD **isolates image/container namespaces**, yet consumes more resources and typically requires broad privileges for the nested daemon. **Neither mechanism is secure merely by its name.**

## 6. Security Boundary of the Host Socket: Why It Approaches Root

### 6.1 Docker Engine API Is an Infrastructure Control API

With a rootful host Engine and full API access, a client can request:

- Containers with host bind mounts.
- Elevated capabilities or privileged mode.
- Host network/PID namespaces where policy permits.
- Reading/writing files through mounts, including sensitive host data.
- Creating/deleting volumes, networks, images, and containers.
- Inspecting other containers' environment/configs.
- Stopping workloads or altering host resource usage.

A compromised job holding a raw host socket enables **lateral movement** into other workloads or host files. That is why operational guidance treats `docker` group membership on rootful Linux as near-equivalent to host admin.

**No exploit demonstration is needed.** Simply understanding what the Engine API allows suffices to evaluate the threat model.

### 6.2 Why `docker.sock:ro` Is Not Privilege Reduction

Read-only bind mounts restrict filesystem operations on the mountpoint, not Docker API verbs. Any client connected to the socket can send create/delete requests permitted by the socket.

If you truly need **read-only metadata**, consider an API proxy/authorization plugin or internal service exposing **strictly permitted fields**. Even then, test the proxy carefully, restrict endpoints/verbs, and block container creation, mounts, exec, and secret inspection; **never label a TCP proxy "read-only" merely because a URL path mentions "metrics".**

### 6.3 Untrusted Pull Requests and Fork CI

A pull request can edit Dockerfiles, shell scripts, package install hooks, or CI configuration to execute arbitrary code inside the job. If that job receives a raw host socket, it controls the host daemon rather than merely building PR code.

Design rules:

- **Never pass a raw Docker host socket into pipelines running untrusted source** on shared runners.
- Never grant production registry tokens, cloud credentials, or signing keys to untrusted jobs.
- Use properly isolated ephemeral runners executing only secret-free tests/fixtures for PRs.
- Grant publish/deploy permissions only after approval, branch protection, and policy gates.
- Prefer registry OIDC/short-lived credentials or a secret manager over hardcoded tokens.
- Separate runner pools for trusted releases vs. untrusted validation.

Even a signed Docker CLI image cannot save a pipeline if a PR's Dockerfile or `RUN` step instructs the Engine to perform unauthorized actions.

### 6.4 Mitigations If Host-Socket Binding Is Unavoidable

- Restrict to **dedicated, trusted, short-lived runners** never shared across unrelated tenants.
- Control who can modify workflows/Dockerfiles, job permissions, and approval gates.
- Restrict network egress, cloud IAM, secrets, and artifact access on the runner.
- Never mount unnecessary host filesystem paths.
- Monitor Docker API calls, spawned images/containers, and runner cleanup.
- Enforce disk budgets, build limits, resource quotas, and job timeouts.
- Destroy/re-image the runner host systematically after higher-risk jobs.
- Protect Docker Engine endpoints and keep production Docker daemons unreachable from build jobs.
- Prefer managed remote builders or builders that withhold full host API access whenever possible.

These are **mitigations**; they do not turn a raw rootful Docker socket into a narrow capability.

## 7. Security Boundary of DinD: Daemon Separation Is Not an Absolute Sandbox

### 7.1 Why Is `--privileged` High-Risk?

Rootful DinD typically requires extra privileges to run the inner daemon and containers. Running a `--privileged` DinD container relaxes/removes many default container confinements and grants broad device and capability access.

This model **is not a trusted sandbox for attacker-controlled code**:

```text
untrusted PR code
   -> Docker CLI inside job
      -> privileged DinD daemon
         -> nested containers, shared host kernel
```

Although the job does not mount host `/var/run/docker.sock`, privileged DinD still shares the host kernel. **Boundary-escape/host-impact risks must be taken seriously** rather than saying "it has its own image store so it's safe".

### 7.2 Runner Isolation Responsibilities

If an organization must build untrusted code:

- Prefer running builders/runners inside **per-job disposable VMs/microVMs/isolation boundaries** where feasible.
- If using DinD, constrain networking, secret access, registry scope, and host interfaces.
- Isolate runner pools, registry credentials, cache namespaces, and artifacts by trust tier.
- Consider rootless BuildKit/Buildah/managed build services with sound policies while still treating build steps as remote code execution.
- Never reuse a builder holding sensitive caches/secrets for untrusted code.
- Audit host kernel, user namespace support, cgroup limits, LSMs, and OS hardening.

No single Docker flag replaces **tenant isolation**.

### 7.3 Docker Daemon over TCP: Why Port 2375 Must Not Be Used Carelessly

Two ports common in DinD examples:

- `tcp://docker:2375`: **unencrypted non-TLS** Docker Engine API in many non-TLS DinD configs.
- `tcp://docker:2376`: conventionally TLS-enabled Docker Engine API when configured on the daemon with matching client certs.

**2375/2376 are conventions, not automatic security.** Running an unauthenticated Docker daemon reachable over TCP by other containers/hosts lets anyone reaching it take control of the daemon.

Never publish `2375` to the Internet or an untrusted network. For DinD services, use TLS client authentication on a network/namespace reachable only by the authorized job, or an internal Unix socket with strict file permissions.

### 7.4 Key TLS Environment Variables

In official Docker DinD images/CI recipes:

```bash
DOCKER_HOST=tcp://docker:2376
DOCKER_TLS_CERTDIR=/certs
DOCKER_TLS_VERIFY=1
DOCKER_CERT_PATH=/certs/client
```

Explanation:

- `DOCKER_HOST` points the Docker CLI to service hostname `docker` on API port 2376 inside the CI network.
- `DOCKER_TLS_CERTDIR` is used by the **DinD image** entrypoint to generate/manage TLS daemon certificates; verify behavior per image/version. It is not a magic flag enabling TLS on arbitrary custom daemons.
- `DOCKER_TLS_VERIFY=1` instructs Docker CLI to verify TLS connections against the configured CA/certs.
- `DOCKER_CERT_PATH` points to client cert/key/CA files shared by the runner via a managed volume.

Setting these four variables in the job when the daemon **lacks matching certs** will fail to connect. Ensure the daemon listens on the right endpoint, DNS resolves the hostname, certs are generated, and the client mounts and can read them.

### 7.5 Certificate Management Is Part of Isolation

- Client private keys in `/certs/client` are **secrets**.
- Share via a runner-managed volume between the DinD service and job; never bake them into images or CI artifacts.
- Avoid sharing certificate directories across unrelated jobs without strict isolation/rotation.
- DinD cert generation takes time and can race: a job calling `docker info` too early may fail before the daemon is ready.
- Never disable TLS verification as a temporary fix when traffic crosses a network.
- Avoid long-lived shared certificates on shared runners; clean up per lifecycle and secret policy.

### 7.6 Rootless DinD and TLS Are Orthogonal

Rootless limits daemon/process privileges in specific ways, whereas TLS secures **transport and client/server identity**. A rootless daemon can still expose an API if an unauthenticated TCP port is left open; a TLS-protected daemon remains risky if running privileged with malicious code executing against it.

**Evaluate all three:** container privileges → API authorization/networking → data/secrets/caches accessible to the builder.

## 8. Build Context, Bind Mounts, Volumes, and Path Differences

### 8.1 Build Context Travels via the Docker Client/Builder

When a CI job sits in `/work/repo` and runs:

```bash
docker build -t example/app:test .
```

The Docker client/BuildKit packages and sends the **build context** from that directory per builder mechanics, honoring `.dockerignore` and transferring needed files. Files copied with `COPY` must belong to the context or supported sources.

Thus a job can build source without a matching `/work/repo` bind mount existing on the daemon host. **However, do not infer that files/paths inside the job container are visible to the daemon during `docker run -v`.**

### 8.2 Bind Mounts Are Always Resolved by the Daemon

Example:

```bash
docker run --rm \
  --mount type=bind,source=/work/repo,target=/src,readonly \
  alpine:3.21 ls /src
```

- With **host socket**: the host Docker daemon looks up `/work/repo` on the host filesystem.
- With **DinD**: the DinD Docker daemon looks up `/work/repo` inside the DinD container's filesystem/mount namespace.
- If the client job has `/work/repo` while the daemon does not, the source path may be missing.
- If both have a path with the same name yet different contents, the mount can **read the wrong data**.

In GitLab CI, the job container and DinD service are **two separate containers**. Bind mounts for nested containers do not automatically see the job container's filesystem. To share source, use an explicit **volume/artifact/copy mechanism** between job and daemon, or bake files into an image via build context rather than guessing paths.

### 8.3 Docker Compose Inside a Host-Socket Job

A CI job running:

```bash
docker compose -p ci-demo up -d
```

against a host socket creates containers, networks, named volumes, and published ports **on the runner host**. Those resources can persist after the CI job container disappears. If multiple jobs share the same Compose project name, they can **overwrite or collide with** each other's resources.

Ensure:

- Unique per-job/runner project names (e.g., from a sanitized CI job ID).
- Conditional cleanup in `after_script`/finalizers.
- Never run `docker compose down -v` carelessly if volumes hold data to preserve.
- Clarity on which daemon, host ports, and external networks are targeted.
- In DinD, Compose creates resources inside the DinD daemon with its own lifecycle; port mappings/networking back to the job container may require extra setup.

### 8.4 Host Volumes Are Not DinD Volumes

| Command and Target | Host Socket | DinD |
| --- | --- | --- |
| `docker volume create cache` | Creates `cache` volume on host Engine | Creates `cache` volume on DinD Engine |
| `docker run -v cache:/cache` | Mounts host Engine volume | Mounts DinD Engine volume |
| `docker volume ls` | Lists host Engine volumes | Lists DinD volumes |
| `docker volume inspect cache` | Source/storage on host daemon | Source/storage on DinD daemon |
| After job ends | Host volume can persist | DinD volume depends on lifecycle/data-root/runner cleanup |

Never assume volumes sharing the name `cache` share data across daemons. BuildKit registry cache is yet another **cache space with its own lifecycle and ACLs**.

### 8.5 Bugs from Relative Paths and Non-Root Users

- `$PWD` inside a CI job is a path in the **client container**, not guaranteed on the daemon.
- `docker run -v "$PWD:/src"` with a host socket can mount an unintended host path.
- Unix socket permissions may reject non-root jobs.
- DinD may run as root inside the daemon namespace, creating files with UIDs/GIDs differing from the CI job.
- Rootless mode uses distinct user namespaces and storage paths, changing ownership behavior.
- SELinux/AppArmor/Windows file sharing/remote daemons can add further constraints.

Solve with **explicit path mappings** and sound workload design rather than reflexively applying `chmod -R 777` or `--privileged`.

## 9. Image Cache, BuildKit Builders, and CI/CD Performance

### 9.1 Host Socket: Shared Cache, Higher Collision Risk

Advantages:

- Image layers and build cache on the runner host can be reused across jobs.
- No startup overhead for an inner daemon per job.
- Fewer nested network/storage layers for many tasks.
- Convenient for local integration tests requiring Docker Engine.

Trade-offs:

- Multi-project cache growth can fill host disk.
- One job running `docker system prune -a` disrupts other jobs.
- Cache poisoning or sensitive data in exported layers if builds are unclean.
- Concurrent builds contend for CPU, RAM, I/O, ports, and filenames.
- The runner host becomes a concentrated blast radius for privileges/incidents.

**Better cache speed never justifies giving a raw host socket to untrusted code.**

### 9.2 DinD: Isolated Image Namespaces, Cold-Build Cost

A fresh DinD daemon starts without prior image layers/cache. Jobs may have to:

- Re-pull base images.
- Re-download language dependencies.
- Rebuild CPU/IO-intensive layers.
- Set up nested networking/iptables.
- Wait for daemon startup and TLS cert generation.

The upside is a **cleaner** per-job environment at the DinD daemon state level. To cut cold-build cost, consider **registry-backed BuildKit caches** scoped and permissioned by repo/branch/trust tier.

### 9.3 Buildx Also Has Separate Builders

`docker buildx` supports drivers including `docker`, `docker-container`, and remote/Kubernetes drivers depending on setup. A CLI can:

- Point at the host daemon while running a BuildKit builder container on the host.
- Point at a DinD daemon while running a BuildKit builder container inside DinD.
- Point at a separately managed remote BuildKit builder.

```bash
docker buildx version
docker buildx ls
docker buildx inspect
```

**Using `buildx` does not change the trust boundary of the Docker socket.** If a job receives a raw host socket to create builders, it retains full corresponding host Engine rights even when using the `docker-container` driver.

### 9.4 `--load` Differs from `--push`

```bash
# Illustrates syntax; requires a valid Dockerfile/image and suitable builder.
docker buildx build --load -t example/app:local .
```

`--load` imports the output into the **daemon's image store linked to the builder/CLI** per driver and format capabilities. It does not push to a registry or populate other daemons.

```bash
# Placeholder registry example; do not run against real registries without permission.
docker buildx build --push \
  -t registry.example.invalid/team/app:ci \
  .
```

`--push` sends the image to a registry when credentials/permissions and builder support allow. That is the standard release bridge between build runners and production clusters, recording/verifying the **image digest**, signatures/attestations, and deploying separately.

### 9.5 Remote Cache Must Be Governed Like an Artifact

Example BuildKit registry cache:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.invalid/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.invalid/team/app:buildcache,mode=max \
  --tag registry.example.invalid/team/app:ci \
  --push \
  .
```

This conceptual snippet requires registry auth, exporter support in the builder, and a cache policy. `mode=max` can export many intermediate build results. If a build step accidentally embeds tokens into layers, **remote cache can distribute secrets**. Use BuildKit `RUN --mount=type=secret`, avoid `ARG`/`ENV` for credentials, and restrict cache read/write rights.

Never let untrusted PRs overwrite a trusted release cache ref where that could affect released artifacts; enforce separate cache scopes and verification policies.

### 9.6 Build Outputs Should Be Independent of Daemon State

A trustworthy pipeline should:

1. Identify the source commit and Dockerfile/lockfile.
2. Build using an approved builder.
3. Test the actual image.
4. Scan SBOM/dependencies and check for secret leaks.
5. Push the image to a registry and capture its **immutable digest**.
6. Attach provenance/signatures per policy.
7. Deploy the **tested digest**, independent of whether local daemon cache persists.
8. Clean up CI resources by ownership rather than pruning the entire host.

This lets the pipeline switch between host sockets, DinD, and remote builders **without losing artifact traceability**.

## 10. Networking: CLI, Daemons, Nested Containers, and Ports

### 10.1 Host Sockets Need Only the Unix Socket—Never Open 2375

On rootful Linux hosts, a job's CLI can use the mounted Unix socket; **there is no need to enable a TCP Docker daemon API** on the host. Opening `tcp://0.0.0.0:2375` for convenience turns the Docker API into an exposed endpoint if unauthenticated/unencrypted.

When a remote daemon is needed, prefer **SSH or strictly authenticated TLS**, network allowlists, and explicit governance. Avoid public Docker API endpoints.

### 10.2 DinD Service Hostnames Must Resolve

In container-service CI executors, clients often set:

```bash
DOCKER_HOST=tcp://docker:2376
```

Here `docker` is typically a **service alias** on the job's network, not a universal hostname for every Docker daemon. If the alias differs or the job sits on another network, you get:

```text
dial tcp: lookup docker: no such host
```

This is a **DNS/network issue between job and DinD service**, not a Dockerfile, image tag, or registry problem.

### 10.3 Port 2376 Differs from Published Application Ports

DinD exposes its daemon API on `2376` over the internal service network. Containers spawned by DinD publish ports **inside DinD's network namespace**. Do not assume those ports appear on the runner host, laptop, or external load balancer.

Example integration test:

```bash
docker run -d --name test-web -p 18086:80 nginx:stable-alpine
```

With a host socket, `-p 18086:80` binds on the host daemon (per network setup). With DinD, the mapping applies to the **DinD container/daemon network namespace and nested forwarding**, so the client job may not reach `localhost:18086` as expected.

Design networking explicitly: shared CI service networks, valid ports/aliases, or running test requests via container/service names from another container on the same inner daemon's network.

### 10.4 `localhost` Always Depends on the Network Namespace

- `localhost` inside the **CI job container** is the job's network namespace.
- `localhost` inside the **DinD service container** is DinD's network namespace.
- `localhost` on the **runner host** is the host network namespace.
- `localhost` inside a **nested app container** is that app's network namespace.

Therefore `curl http://127.0.0.1:8080` from the CI job does not automatically reach an app container started inside DinD. Track exact port forwarding and DNS/service networks.

### 10.5 MTU and Nested Network Layers in DinD

DinD creates its own bridge/NAT inside the container, adding network encapsulation and netfilter paths. When CI runners sit inside cloud/Kubernetes/VPN overlays with lower MTUs, Docker pulls, `apt`/`npm` installs, or integration tests can time out solely on larger packets.

Investigate:

- Client ↔ DinD connectivity and TLS.
- DinD ↔ registry/network egress.
- Daemon-side DNS and proxy settings.
- Inner bridge MTU/cgroups/iptables and underlying host networking.
- HTTP timeouts and packet captures in authorized environments.

**Never disable TLS or drop network security controls** to mask an unverified DNS/MTU defect.

## 11. Deciding Which Model Fits Your Trust Tier and Requirements

### 11.1 Choose by Trust Boundary, Not Shortest Command

```mermaid
flowchart TD
    START["CI needs to build/test images?"] --> TRUST{"Does job run untrusted code/PRs?"}
    TRUST -->|"Yes"| ISOLATE["Prefer ephemeral VM/microVM / managed build / sandbox"]
    TRUST -->|"No"| PRIV{"Are privileged services permitted?"}
    PRIV -->|"Yes"| CHOOSE{"Need isolated daemon per job?"}
    PRIV -->|"No"| ALT["Rootless/remote BuildKit or trusted policy-governed remote builder"]
    CHOOSE -->|"Yes"| DIND["DinD with TLS, dedicated runner, scoped caches"]
    CHOOSE -->|"No"| HOST{"Dedicated trusted host runner accepting socket power?"}
    HOST -->|"Yes"| SOCK["Controlled host socket"]
    HOST -->|"No"| ALT
    ISOLATE --> POLICY["Review secrets, cache, egress, image digest, and provenance"]
    ALT --> POLICY
    DIND --> POLICY
    SOCK --> POLICY
```

### 11.2 Typical Scenarios

| Requirement | Approach to Evaluate |
| --- | --- |
| Trusted local dev build, dedicated runner host | Host socket can be simple yet still needs policy |
| CI build on trusted protected branch needing persistent cache | Dedicated host runner or secured remote builder |
| Shared multi-project/multi-tenant CI host | Avoid raw host sockets; use isolated builders/runners |
| Fork PRs or unreviewed code | Never grant host sockets or shared-host privileged DinD; choose sandbox/managed builds |
| Needs Docker API for integration tests | Dedicated daemon/runner; consider DinD, ephemeral hosts, or scoped test containers |
| Runner forbids privileged containers | Consider remote builders or suitable rootless BuildKit; rootful DinD may fail |
| Needs multi-platform builds | Multi-arch-capable Buildx builder, per-platform tests, registry manifests |
| Needs cross-runner cache | ACL-protected registry/remote caches instead of raw shared data-root |
| Needs production deployment | Build/push digest then deploy via separate identity; never mount prod Docker socket into build jobs |
| Needs host-path mounts for nested apps | Design daemon-side paths explicitly; host socket and DinD differ |
| Needs to protect registry signing keys | Tiered build/publish trust; secrets strictly in approved release steps |
| Wants smaller attack surface | Avoid full Docker API if only image building is needed; sandbox/managed remote builder |

### 11.3 Three Mandatory Questions Before Approval

1. **How trusted is the job code?** Can it execute fork PRs, unreviewed Dockerfiles, package install hooks, or arbitrary shell scripts?
2. **What host/data access does the daemon hold?** Rootful host socket, privileged DinD, rootless remote worker, or isolated VM?
3. **After the job ends, what state remains and who can read it?** Images/caches/containers/volumes, TLS certs, secrets, logs, registry artifacts.

If you cannot answer these three questions, do not approve a runner setup merely because the pipeline ran green.

## 12. GitLab CI Example: Runner Providing Host Socket to a Trusted Job

### 12.1 Runner Configuration and Pipeline File Live in Separate Places

In GitLab CI using the **Docker executor**, runner administrators can bind the host Unix socket into CI job containers via `config.toml`. **Reference runner-level config**:

```toml
# Sample excerpt, not a complete config.toml.
[[runners]]
  name = "isolated-trusted-socket-runner"
  executor = "docker"

  [runners.docker]
    image = "docker:cli"
    privileged = false
    volumes = [
      "/var/run/docker.sock:/var/run/docker.sock",
      "/cache"
    ]
```

**Warning:** apply through your organization's runner management process; do not paste this block verbatim into a live `config.toml`. It omits runner registration, auth, and deployment-specific executor settings. `privileged = false` only means **the job container itself does not run privileged**; it **does not make raw host Docker API access safe**.

Docker socket paths on rootless Runners, Desktop, or remote Engines can differ. Mounting a non-existent or mismatched `/var/run/docker.sock` fails. Never create fake sockets or enable plaintext TCP Docker APIs as a "fix".

### 12.2 Pipeline Checking Daemon and Building an Image

Illustrative `.gitlab-ci.yml`:

```yaml
stages:
  - build

build-with-host-socket:
  stage: build
  tags:
    - trusted-host-socket-runner
  image: docker:cli
  script:
    - docker context show
    - docker version
    - docker info --format '{{.Name}} | {{.DockerRootDir}}'
    - docker build --tag "example/app:$CI_COMMIT_SHORT_SHA" .
```

This assumes the repo contains a **valid Dockerfile**, a runner is registered with that tag, and administrators approved the job. `docker:cli` is convenient for illustration; production should **pin tested versions/digests** with scheduled updates rather than trusting a mutable tag.

`docker build` leaves images/caches on the **host runner daemon**. No automatic cleanup runs here to avoid deleting shared resources accidentally. On dedicated runners, configure retention/cleanup by owner and schedule.

### 12.3 Why Not Use This Runner for Every Branch?

If a pipeline runs on untrusted PRs or open branches, submitters can modify `Dockerfile` or shell scripts to abuse the Docker API. Mounting the raw host socket lets them ask the daemon to act far beyond building images.

In GitLab, review simultaneously:

- Is the runner **protected**, accepting jobs strictly from protected refs?
- Do runner tags and project registration prevent unrelated groups/projects from grabbing it?
- Who has permission to modify `.gitlab-ci.yml`, Dockerfiles, and build scripts?
- Do jobs run on ephemeral hosts or hosts retaining other pipelines' data?
- Is there an approved build mechanism needing no rootful Docker API?
- Are registry credentials, deployment credentials, and signing keys kept out of build jobs?

If a pipeline can execute untrusted code, **never use a host socket** merely for speed and cache convenience.

### 12.4 Cleanup Is a Separate Runner Responsibility

A host-socket job building `example/app:abc123` does not automatically delete that image when the job container exits. Similarly, containers started with `docker compose up -d` keep running, holding ports and volumes.

**Never** drop `docker system prune -a --volumes` into `after_script` to force host cleanliness. First isolate runners per job, tag resources with unique labels/names, and enforce lifecycle policies with clear IDs and owners.

Helper commands can be designed to delete **only images/containers created by that job**, while respecting release/rollback windows and protecting data. On shared CI hosts, global cleanup causes severe incidents.

### 12.5 Comparing Host-Socket Runners with the Shell Executor

GitLab's **shell executor** runs jobs directly on the host under the runner's OS account. If that account has Docker daemon access, the job can invoke the host Docker CLI directly without any socket mount in YAML. In trust-boundary terms, **host Engine control remains powerful**, and shell jobs also hold direct filesystem/process access under that account.

Never assume "no socket mount in YAML" proves a pipeline cannot control host Docker. Inspect the executor type, account privileges, and where `DOCKER_HOST` points.

## 13. GitLab CI Example: Docker-in-Docker Service with TLS

### 13.1 Docker Executor + DinD Service Model

A typical DinD CI setup includes:

- **CI job container** running a Docker CLI image.
- **Service container** running a Docker DinD image hosting `dockerd`.
- DNS alias `docker` for the service.
- Shared client-cert directory provided by the runner.
- `DOCKER_HOST=tcp://docker:2376` with client TLS verification.
- Runner configured to allow the service to run with required privileges.

This pipeline **differs** from a host-socket runner. **Never also bind host `/var/run/docker.sock` into the job when testing true DinD**, or the Docker CLI may target the wrong daemon or clash with network/cert settings.

### 13.2 Illustrative Runner Configuration

Runner config excerpt dedicated to DinD:

```toml
# Excerpt solely to illustrate cert sharing; requires admin configuration.
[[runners]]
  name = "isolated-dind-runner"
  executor = "docker"

  [runners.docker]
    image = "docker:cli"
    privileged = true
    volumes = [
      "/certs/client",
      "/cache"
    ]
```

Key points:

- Rootful DinD typically requires a privileged service in many Docker executor setups.
- With `privileged=true`, executor/runner scope can allow **multiple containers to run with elevated privileges**, not only the DinD service; understand the implementation and security policy.
- Dedicated runners, trusted branches, and host isolation remain essential.
- `/certs/client` must be shared properly between the DinD service and job so the CLI has client certificates.
- Never share anonymous/persistent cert volumes across unrelated untrusted jobs.
- The snippet above **is insufficient to register/provision a live runner**; it explains only the relevant fields.

Some GitLab Runner versions support restricting privileged services and allowlisting service images, narrowing exposure compared to privileging all containers. Check your **runner version and administrator policy** rather than copying old tutorial settings.

### 13.3 TLS-Enabled Pipeline

```yaml
stages:
  - build

build-with-dind:
  stage: build
  tags:
    - isolated-dind-runner
  image: docker:cli

  services:
    - name: docker:dind
      alias: docker
      variables:
        HEALTHCHECK_TCP_PORT: "2376"

  variables:
    DOCKER_HOST: "tcp://docker:2376"
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "/certs/client"

  script:
    - docker version
    - docker info --format '{{.Name}} | {{.DockerRootDir}}'
    - docker build --tag "example/app:$CI_COMMIT_SHORT_SHA" .
```

Explanation:

- `docker:cli` provides the client; `docker:dind` runs the inner daemon.
- `HEALTHCHECK_TCP_PORT` can assist service healthchecks depending on image/runner behavior, yet **does not replace waiting until the TLS daemon is genuinely ready**.
- Client certs must be generated and mounted before `docker info` succeeds.
- `DOCKER_TLS_CERTDIR` does not create certs if the DinD image/entrypoint lacks support or volume permissions fail.
- `docker:cli` and `docker:dind` tags in the sample are **mutable**. In practice, pin **compatible CLI/DinD version pairs** and scan/pin digests per policy to prevent silent drift across builds.
- The build step creates only a **local image inside DinD**, without pushing or deploying.
- Never place production credentials or private signing keys inside untrusted jobs.

### 13.4 Non-TLS Port 2375: Common in Old Recipes, High Risk

Older examples often set:

```text
DOCKER_HOST=tcp://docker:2375
DOCKER_TLS_CERTDIR=""
```

In some setups this configures the DinD daemon **without TLS**, connecting on port 2375. **Never adopt this as default advice**, especially where other containers share networks or service aliases. Anyone reaching an unauthenticated daemon API gains sweeping control.

If a legacy environment requires non-TLS connections, that must be a **documented security architecture decision with risk acceptance and strict network isolation**, not a trick to "fix certificate errors". This lesson recommends 2376 + mutual TLS or an access-controlled socket.

### 13.5 Watch Differences Across Executors

GitLab Runner supports Docker, Kubernetes, shell, custom, and other executors. Service DNS, volume mounts, privilege escalation, and TLS cert sharing **do not work identically across them**.

A `.gitlab-ci.yml` working on the Docker executor will not automatically run unchanged on the Kubernetes executor. When switching executors, redesign:

- Service/sidecar networking and DNS.
- Privileged/rootless security contexts.
- Shared cert/cache/workspace volumes.
- Nested storage drivers and cgroups.
- Pull/registry authentication.
- DinD daemon health/readiness.
- Resource requests/limits and isolation policies.

**Conclusion:** runner configuration is part of CI architecture, not something inferable solely from the job YAML file.

## 14. Lab A — Identifying the Host Docker Daemon via Socket

**Goal:** Prove a Docker CLI inside a container talks to **the same host daemon** without spawning an inner daemon. This lab only reads daemon metadata; it **does not build or launch containers through the API from inside the job**.

**Prerequisites:** An **isolated rootful Linux Docker Engine dedicated to lab use**, holding no user/production data, with Docker CLI access and permission to pull the Docker CLI image. Never run on shared CI runners or production clusters. Do not run on Docker Desktop/Windows without checking VM/socket behavior separately.

### 14.1 Preflight on the Lab Host

```bash
docker context show
docker version
docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

Note the host daemon name and `DockerRootDir` for comparison. Keep details non-sensitive and avoid posting raw outputs publicly if they expose internal info.

### 14.2 Docker Client Inside a Socket-Mounted Container

```bash
docker run --rm \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock \
  docker:cli \
  docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

If the socket exists and the container can connect, `.Name`, `.DockerRootDir`, and `.Driver` normally match **the exact host daemon** observed earlier.

**What not to conclude:** even though the container ran only `docker info`, it **was granted socket access**. If the image or command changes, it can call any Engine API. Run only on an isolated lab host with an approved image.

### 14.3 Testing `:ro` Solely to Observe Mount Semantics (Not Hardening)

```bash
docker run --rm \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock,readonly \
  docker:cli \
  docker info --format '{{.Name}}'
```

This read-only observation still connects to the daemon when file/host permissions allow. The accurate conclusion is **read-only bind mounts do not restrict the Docker API to read-only**. Never run mutating API commands to "prove" this on unauthorized systems.

### 14.4 Post-Lab Questions

- Was a separate `dockerd` started inside the CI client container? **No**.
- Which daemon's images does `docker image ls` list from the client? **The host daemon's**.
- If the client runs `docker rm` on the wrong ID, what is the blast radius? **The host daemon**, potentially disrupting other workloads.
- When the CI job container exits, are host images/volumes automatically deleted? **Not automatically**.
- Does `:ro` on the socket mount block create/delete API calls? **No—it is not that kind of security boundary**.

### 14.5 Cleanup

`--rm` cleans up the lab's Docker CLI container. **Do not prune** host image caches, containers, or volumes. If `docker:cli` was pulled for the lab, it can remain in the local image store per policy; deleting it is optional.

## 15. Lab B — Dedicated DinD with TLS on a Test Network

**Goal:** Show a Docker CLI job controlling a **separate DinD daemon** over TCP + TLS with an image store distinct from the host's. This **lab carries risk because the DinD container runs privileged**; execute strictly on a **dedicated disposable VM/host running no untrusted code**.

**Prerequisites:** Rootful Linux Docker Engine in a lab VM/host supporting privileged containers, nested daemons/storage, Docker CLI, permission to pull `docker:dind`/`docker:cli`/`alpine:3.21`, and a few GB of free disk for image layers. Use a POSIX shell; verify lab resource names do not already exist. **Never run on production CI runners/hosts or multi-tenant environments.**

### 15.1 Resources Created and Access Boundaries

The lab creates:

```text
Docker outer host
├── Docker network: dind-net-lab-006
├── Named volume: dind-state-lab-006
├── Named volume: dind-certs-lab-006
└── Container: dind-engine-lab-006 (privileged)
    ├── dockerd / TLS port 2376 on private network
    ├── /var/lib/docker <- dind-state-lab-006
    └── /certs/client <- dind-certs-lab-006

Temporary docker:cli container
    -> DOCKER_HOST=tcp://docker:2376
    -> client certs mounted read-only
```

**Never publish port 2376 from DinD to the host.** The client job communicates strictly over the lab's user-defined Docker bridge network. Never put any real credentials into this demo.

### 15.2 Verify Names Before Creating

```bash
docker context show
docker network inspect dind-net-lab-006
docker volume inspect dind-state-lab-006
docker volume inspect dind-certs-lab-006
docker container inspect dind-engine-lab-006
```

On a clean lab host, these inspect calls should report "not found"—that is **expected to verify no name collision**, not an error to fix by deleting existing resources. If any name already belongs to someone else, pick new lab names and update all commands.

### 15.3 Create Dedicated Network and Volumes

```bash
docker network create dind-net-lab-006
docker volume create dind-state-lab-006
docker volume create dind-certs-lab-006
```

- `dind-state-lab-006` stores the inner daemon's data-root for the lab; **never share this writable volume with a second DinD daemon**.
- `dind-certs-lab-006` stores client certificates for TLS CLI access.
- These volumes live in the **lab's outer host Engine**; they are separate from volumes created by the inner daemon.

### 15.4 Start Rootful DinD in a Controlled Container

```bash
docker run -d \
  --name dind-engine-lab-006 \
  --privileged \
  --network dind-net-lab-006 \
  --network-alias docker \
  -e DOCKER_TLS_CERTDIR=/certs \
  -v dind-state-lab-006:/var/lib/docker \
  -v dind-certs-lab-006:/certs/client \
  docker:dind
```

What happens:

- The **outer Docker daemon** starts a privileged container.
- `docker:dind`'s entrypoint starts the **inner `dockerd`** per image/version behavior.
- `DOCKER_TLS_CERTDIR=/certs` instructs the image to generate/configure TLS certificates where supported.
- `--network-alias docker` provides DNS name `docker` on the **private lab network** so temporary clients reach `tcp://docker:2376`.
- `/certs/client` is shared via volume; keys/certs remain sensitive credentials even in a lab.
- **Omit `-p 2376:2376`** so the daemon API stays unreachable outside the network.
- `--privileged` is the risk hotspot and must remain in your threat model.

**Host compatibility varies**: some kernel/storage/cgroup/security policies prevent DinD from starting even with `--privileged`. Do not strip host-wide hardening just to force the lab to run.

### 15.5 Verify Daemon from a TLS Client

DinD takes a moment to generate certificates and start `dockerd`. Once ready, run a **temporary Docker CLI container** from the lab host:

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli \
  docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

If connection fails right after `docker run -d`, inspect daemon logs and status—**never jump straight to disabling TLS**:

```bash
docker ps -a --filter name=dind-engine-lab-006
docker logs --tail 80 dind-engine-lab-006
```

Wait until the daemon is ready, then retry `docker info`. If logs reveal internal paths/certificates, do not paste raw logs publicly. **Never save certificate private keys as CI artifacts.**

### 15.6 Compare Both Daemons

On the outer host:

```bash
docker info --format '{{.Name}} | {{.DockerRootDir}}'
docker image ls
```

From the DinD client (using the same network/TLS/volume flags as Step 15.5):

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli docker image ls
```

The image lists **differ by daemon**. Even if both report `DockerRootDir=/var/lib/docker`, that **does not mean they share one store**: identical path strings live inside separate namespaces and mounts.

### 15.7 Run a Test Container Inside the Inner Daemon

Run a simple command printing a static message and removing the nested container on exit:

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli \
  docker run --rm alpine:3.21 sh -c 'printf "%s\n" "hello-from-dind-daemon"'
```

The **outer** `docker run` spawns the temporary Docker CLI container; the **inner** `docker run` tells the DinD daemon to spawn a nested application container.

Expected result:

```text
hello-from-dind-daemon
```

This is **expected output**, not live-executed during writing. It verifies the client reaches the inner daemon; it **does not** prove kernel isolation or security of a privileged container.

### 15.8 Controlled Lab Cleanup

After confirming all resources belong strictly to your lab and no nested workloads need keeping:

```bash
docker stop dind-engine-lab-006
docker rm dind-engine-lab-006

docker network rm dind-net-lab-006

docker volume rm dind-state-lab-006
docker volume rm dind-certs-lab-006
```

**Order matters:** stop and remove the DinD container before removing its attached network and volumes. Volume removal is **destructive** to lab data; verify exact names and ensure nothing should be retained. Never run `docker system prune`, delete another job's volumes, or run `docker swarm leave` to clean up a DinD lab.

### 15.9 Interpreting the Results

| Observation | Host Socket Lab | DinD Lab |
| --- | --- | --- |
| CLI inside a container? | Yes | Yes |
| Which daemon does client control? | Host daemon | DinD daemon |
| New daemon started in a container? | No | Yes |
| Privileged needed in rootful DinD pattern? | No in job client | Yes for daemon container |
| Image stores mixed? | Job uses host image store | DinD has its own image store |
| Fully safe against malware? | No | Also no |
| Job exit guarantees cache deletion? | No | Depends on DinD/volume lifecycle |
| Where do published ports take effect? | Host Docker networking | Inner daemon/network and nested topology |

## 16. Lab C — Proving Build Context Differs from Bind-Mount Source

**Goal:** Observe the containerized Docker CLI **streaming a build context to the DinD daemon**, even though the source directory is mounted only inside the client container. This clears up a common confusion when moving from host sockets to DinD.

**Scope:** Continue on the Section 15 DinD lab **before cleanup**, never on a production host/runner. If DinD was already cleaned up, recreate it only when authorized for a dedicated lab.

### 16.1 Secret-Free Dockerfile

In a dedicated lab directory, create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG LAB_REVISION=fixture
RUN printf '%s\n' "$LAB_REVISION" > /revision.txt

CMD ["cat", "/revision.txt"]
```

And `.dockerignore`:

```dockerignore
.git
.env
.env.*
secrets/
backups/
*.pem
*.key
```

The lab data holds no real credentials. `ARG LAB_REVISION` is a non-sensitive dummy value; **never pass tokens/passwords into BuildKit via `ARG`**.

### 16.2 Mount Project into Docker CLI Container, Build on DinD

From the directory containing `Dockerfile`, on the Linux lab host:

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -v "$PWD":/workspace:ro \
  -w /workspace \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli \
  docker build --tag dind-build-lab-006:fixture .
```

The Docker CLI container reads source at `/workspace`. **The Docker build context is transferred to the DinD builder**, even though the DinD container has no `/workspace` bind mount. This differs from `docker run --mount type=bind,source=/workspace,...`, where the daemon looks up the path on its own filesystem.

### 16.3 Verify Image Exists in the Right Store

Inside DinD:

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli \
  docker run --rm dind-build-lab-006:fixture
```

Expected output:

```text
fixture
```

On the outer host:

```bash
docker image inspect dind-build-lab-006:fixture
```

The outer host command is expected to report **No such image** because that tag was built inside DinD and never pushed/loaded into the host daemon. That is **proof of separate stores**, not a build failure.

### 16.4 Key Distinctions for Learners

- **`COPY file .` in Dockerfile:** takes files from the build context, independent of nested runtime container bind-mount source paths.
- **`docker run --mount type=bind,source=...`:** the source path must exist and be permitted on the **target daemon host**.
- **`docker compose up`:** uses whichever daemon the CLI connects to when creating containers/volumes/networks; app ports depend on that daemon's network topology.
- **`docker build --push`:** distributes artifacts through a registry so other daemons can pull by digest, without transferring volumes or test state.

Switching between DinD and a host socket requires reviewing build contexts, volume paths, port bindings, cleanup, and runner trust boundaries.

## 17. Alternatives Beyond Raw Host Sockets and Rootful Privileged DinD

### 17.1 Separating Image Building from Docker Engine Control

Many pipelines only need to:

1. Read source.
2. Build an OCI image.
3. Run tests.
4. Push the image/manifest to a registry.

They **do not need permission to spawn arbitrary privileged containers on a shared CI host**. In such cases, the full Docker Engine API grants **broader power than needed**.

Alternative architectures include:

- **BuildKit daemon/rootless workers** with dedicated policies and namespaces.
- **Remote builders** over TLS/SSH or managed build services.
- **Buildah/Podman** or other OCI build tools inside properly configured runners.
- **Isolated VMs/microVMs** spun up fresh per build.
- **Managed CI image build services** with clear identity/log/cache isolation.
- **Remote registry caches** avoiding dependence on local host/DinD caches.

These differ in Dockerfile compatibility, caching, privileges, and sandboxing. **Never assume a "daemonless" tool is automatically malware-proof**; Dockerfiles and build scripts still execute code and access networks/secrets.

### 17.2 Rootless BuildKit: Lower Privileges, Still Requires Auditing

Rootless BuildKit can build OCI images without a rootful host Docker daemon in environments with supporting kernels, user namespaces, and filesystems. Setups may require policies for `unprivileged_userns_clone`, FUSE/overlay, seccomp, network helpers, and cgroup limits.

Items to verify:

- Is it a remote worker or a local rootless builder?
- Which OS privileges does the process hold?
- How isolated are build steps?
- How are secret mounts and SSH agents provisioned?
- Are registry caches shared across trust tiers?
- Do multi-platform builds rely on emulation/binfmt or native workers?
- Does the builder support `--push`, SBOM/provenance, and signing per policy?

Never treat "rootless" as an excuse to skip auditing source, network egress, and credential scopes.

### 17.3 Remote Docker Engine vs. Remote BuildKit-Only Builder

**Remote Docker Engine**: CLI drives a distant Docker daemon. With full API rights, the risk of controlling remote host resources **remains**—merely relocated.

**Remote BuildKit-only builder**: CI may receive only a build API/worker rather than the full Docker Engine API, depending on deployment. This narrows the attack surface, yet still requires protecting the builder host/kernel, network, secrets, and artifact pipeline.

When using Docker contexts over SSH, secure SSH identities/host keys and restrict account rights. When using TCP Docker APIs, require TLS client auth, network ACLs, and audits. **Never expose an unencrypted TCP Docker Engine port 2375** as a host-socket workaround.

### 17.4 Buildx `docker-container` Driver Does Not Guarantee Isolation

```bash
docker buildx create --name example-builder --driver docker-container
```

This asks a Docker Engine to create a BuildKit builder container. If the CI client talks over a **raw host socket**, creating that builder **does not revoke the job's full access to the host Engine**. This is a common confusion between **builder storage/isolation** and **Engine API permission boundaries**.

### 17.5 When Is the Docker API Still Needed?

Some integration tests must create networks, launch database/test containers, or verify Docker-specific semantics. A daemon may be needed, ideally with:

- A daemon/VM isolated per job or tenant.
- No production secrets/volumes on the runner.
- Lifetime, resource, and egress limits.
- Cleanup/teardown tied to job IDs.
- Reset/re-imaging capability after running untrusted test code.
- Controlled image digests and test logs.

**Needing integration tests does not justify giving CI a production Docker socket.**

## 18. Supply-Chain Security: Every Builder Must Be Governed

### 18.1 A Dockerfile Is an Executable Program

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl
RUN ./install-dependencies.sh
```

`RUN` steps can reach networks, execute package hooks, or run build plugins. If untrusted PR code receives secrets, a host socket, or privileged DinD, an attacker can exploit the build step itself.

**Never base trust on "it only runs `docker build`, not `docker run`".** The build itself executes Dockerfile commands and build tools.

### 18.2 Never Pass Secrets via `ARG`/`ENV` for CI Convenience

**Insecure** example:

```bash
docker build --build-arg REGISTRY_TOKEN=actual-secret .
```

Build args, history, provenance, and logs can expose values depending on builder/version behavior. Use BuildKit secret mounts for **build-time secrets**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=repo_token,required=true \
    test -s /run/secrets/repo_token \
    && echo "build credential available"
```

Illustrative build command:

```bash
docker buildx build \
  --secret id=repo_token,env=BUILD_REPO_TOKEN \
  --tag registry.example.invalid/team/app:ci \
  --push \
  .
```

`BUILD_REPO_TOKEN` must come from a protected secret provider inside a **trusted release job**, never echoed to logs or written into the image. **Secret mounts avoid automatic layer commits, yet malicious build scripts can still read/exfiltrate the secret while mounted.**

### 18.3 Separate Registry Credentials and Deployment Credentials

| Identity | Needed Permissions | Should Never Hold |
| --- | --- | --- |
| Untrusted PR test | Fetch public source, test fixtures | Production registry push, cloud admin, signing keys |
| Trusted builder | Narrow read on private deps | Production DB writes, unnecessary host admin |
| Registry pusher | Push images to target repo | Registry-wide push or unnecessary delete |
| Image signer | Sign approved digests per policy | Runtime DB credentials |
| Deployment job | Deploy approved digest to environment | Read other runners' raw build caches/secrets |
| Runtime app | Call required downstream APIs/DBs | Host Docker socket or build registry admin tokens |

Avoid reusing one token from build through production. Use short-lived credentials/OIDC where supported and allowed, with clear auditing and revocation.

### 18.4 Never Treat Daemon Local State as the Sole Release Source of Truth

Both host sockets and DinD can hold local images. Releases must bind to:

- Git commit and Dockerfile/lockfile versions.
- Approved base image digest.
- Builder identity and non-secret build parameters.
- Image digest on the registry.
- SBOM and vulnerability scan matching that artifact.
- Provenance/attestations and signatures per policy.
- Integration test results and approvals.
- Deployment records + runtime digest verification.

A CI job finishing with an image stored only inside a DinD daemon **is not a recoverable release**. When DinD exits, unpushed artifacts can vanish.

### 18.5 Treat Caches and Logs as Potentially Sensitive

Caches/logs may hold:

- Dockerfile `RUN` output with accidentally printed tokens.
- Miscopied package manager auth configs.
- Intermediate layers containing secret files deleted in later steps.
- Build provenance parameters carrying sensitive values.
- Private source code, test reports, customer fixtures, or core dumps.

Therefore:

- Never grant untrusted PR jobs write access to release caches.
- Enforce ACLs and retention on registry caches.
- Never print full `docker inspect` or `env` output into CI logs.
- Review scripts for `set -x`, `curl -v`, and verbose error dumps.
- Maintain a revoke/rotate procedure when secrets leak rather than merely deleting caches/tags.

## 19. Standard Pipeline: Build Once, Publish Digest, Deploy with Separate Privileges

### 19.1 Source-to-Runtime Diagram

```mermaid
flowchart TD
    SOURCE["Protected commit / reviewed Dockerfile"] --> CHECK["Lint + unit tests + secret scan"]
    CHECK --> BUILDER{"Choose builder by trust model"}
    BUILDER -->|"Dedicated daemon"| A["Trusted host socket runner"]
    BUILDER -->|"Isolated job daemon"| B["Dedicated DinD + TLS"]
    BUILDER -->|"Remote least-privilege"| C["Managed/rootless BuildKit"]
    A --> TEST["Build artifact + integration/security tests"]
    B --> TEST
    C --> TEST
    TEST --> GATE{"Policy PASS?"}
    GATE -->|"No"| FAIL["Fail job, preserve safe evidence"]
    GATE -->|"Yes"| PUB["Push image by digest + SBOM/provenance"]
    PUB --> SIGN["Verify signature/approvals"]
    SIGN --> DEPLOY["Separate deployment identity"]
    DEPLOY --> RUNTIME["Runtime pulls approved digest"]
    RUNTIME --> VERIFY["Health + digest verification + monitoring"]
```

Key architectural point: **a build daemon must not have direct control over production hosts**. Build once, capture the digest, and deploy via a separate identity, runner, and policy.

### 19.2 Minimum Control Gates

1. **Source trust:** only authorized sources/branches receive secrets and release privileges.
2. **Runner selection:** choose socket/DinD/remote builder and isolation tier explicitly.
3. **Build context hygiene:** `.dockerignore` excludes keys, backups, and `.env` from context.
4. **Dockerfile review:** base digests, package versions, no unverified `curl` execution.
5. **Secret distribution:** BuildKit mounts or secret managers—never `ARG`/`ENV`/logs.
6. **Cache trust:** cache namespaces, TTLs, and read/write permissions.
7. **Build/testing:** smoke/integration test the real image.
8. **Security gate:** SBOM, vulnerability policy, owner/time-bounded exceptions.
9. **Release provenance:** digests/signatures/attestations per policy and toolchain.
10. **Deploy:** least-privileged identity, unchanged image digest across staging/production where applicable.
11. **Runtime verification:** confirm running containers actually match the approved image.
12. **Cleanup:** clean only job-scoped CI resources; never prune multi-tenant hosts.

### 19.3 Two Pipeline Types Need Different Docker Privileges

**Image build/publish:** often needs no full host Docker Engine access. If a builder exposes only a build/push API, prefer that narrower capability in an isolated sandbox.

**Deploy/integration tests:** may need to spawn containers, networks, or volumes. Isolate that work in dedicated test environments and control teardown, port collisions, and resource quotas. Production deployment demands even stricter identity and approval separation.

Never collapse PR validation, builds, integration tests, and production deployment onto one runner host holding full Docker API access and production secrets merely to reduce runner count.

### 19.4 Never Treat Image Publishing as a Production Change

```bash
docker buildx build --push -t registry.example.invalid/team/app:release .
```

This pushes a new image to the registry, yet **does not cause production containers to run it**. Releases/rollbacks require an explicit deployment step; tagging `latest` and calling `restart` does not guarantee updated artifacts.

### 19.5 Multi-Architecture Pipelines

Buildx/BuildKit can produce multi-platform OCI indexes/manifests when runners/builders support target platforms, cross-compilation, or emulation. Whether using a host socket or DinD:

- Verify `linux/amd64` and `linux/arm64` artifacts were actually built.
- Do not assume `--platform` provides emulation/kernel handlers automatically.
- Scan SBOMs and vulnerabilities per target platform.
- Record the exact registry index/manifest digest per release policy.
- Test runtime on target architectures when using native dependencies.
- Never share host binfmt/kernel configs with untrusted runners without review.

**Builder choice** and **platform support** are related yet distinct decisions.

## 20. Troubleshooting: Distinguishing Daemon Connectivity, Permissions, and Nested Storage

### 20.1 Failure and Diagnosis Table

| Symptom | Common Cause | First Check | Proper Fix |
| --- | --- | --- | --- |
| `docker: command not found` | Job image lacks Docker CLI | `command -v docker` | Use approved CLI image/install |
| `Cannot connect to Docker daemon at unix:///var/run/docker.sock` | Missing socket mount, wrong path, host daemon down | `docker context show`, socket path, daemon health | Mount socket on **authorized** runner; do not open plaintext TCP |
| `permission denied while connecting to Docker socket` | UID/GID lacks socket rights | Socket owner/group and job user | Fix runner permissions with review; never `chmod 666` |
| Client version prints, Server empty | Docker CLI cannot reach daemon | `docker version` Server section, `docker info` | Fix `DOCKER_HOST`/context, networking/TLS |
| `lookup docker: no such host` | Missing DinD alias/network | Service alias, job network | Configure Docker executor service properly |
| `connection refused docker:2376` | Daemon still starting or wrong TLS port | DinD logs/health, service state | Wait for daemon readiness, align TLS settings |
| `x509: certificate signed by unknown authority` | Wrong or missing CA/certs | Cert share path, `DOCKER_CERT_PATH` | Supply proper client cert/CA; never disable TLS |
| `client sent an HTTP request to an HTTPS server` | HTTP client talking to TLS daemon | `DOCKER_HOST`/TLS env | Align client and daemon TLS |
| `http: server gave HTTP response to HTTPS client` | TLS client talking to non-TLS daemon | Docker TLS env/server mode | Fix daemon/TLS config rather than downgrading security |
| DinD fails to start `dockerd` | Missing privileges, storage/cgroups/iptables | DinD logs, runner config, host kernel | Use authorized runner or alternative builder |
| `failed to mount overlay` in DinD | Storage/kernel/privilege limits | DinD storage driver logs | Use supported driver/config; never touch host overlay dirs |
| `iptables: Permission denied` | DinD lacks network privileges | Daemon logs, runner privileges | Change builder/runner per policy; never enable privileged blindly |
| `docker images` misses newly built image on host | Image lives in DinD store | `docker info` on client and host | Push/pull via registry or target the right daemon |
| `docker compose up` creates containers on unexpected host | Job targets raw host socket | `docker info .Name`/`DOCKER_HOST` | Stop deployment, isolate runner/context |
| `docker run -v /workspace:/src` mounts empty dir | Path exists on client, not daemon | Inspect daemon-side path | Use proper host path/volume design |
| Job container `localhost:8080` cannot reach DinD app | Separate network namespaces | App publish/inner daemon networking | Run test container on inner daemon/service network |
| Docker Desktop path differs from Linux host | Engine lives in VM/rootless layout | `docker info`, platform | Use platform-appropriate settings |
| Build cache vanishes across jobs | Ephemeral DinD daemon | DinD lifecycle, Buildx builder/cache ref | Use policy-governed remote cache namespace/TTL |
| Host disk grows steadily after jobs exit | Host socket accumulates images/cache/containers | `docker system df -v`, owner inventory | Apply retention and owner-scoped cleanup; avoid blind prune |
| Previous job's certs reused | Shared cert volume not reset | Runner volume lifecycle | Isolate certs per job, revoke/recreate |
| `docker buildx ls` lists unfamiliar builders | Shared host daemon/buildx state | Builder names/contexts | Separate runners/builders; never delete another team's builder |
| Buildx `--load` not visible in production | Loaded into local daemon store | Client `docker info`, registry digest | Push artifact and deploy exact digest |
| `docker login` succeeds yet push fails | Scope/repository/registry policy | Registry auth and push permissions | Grant narrow push scope, never admin token |
| Job leaks token in build log | `ARG`/`ENV` or shell tracing | Build logs/parameters | Revoke/rotate, switch to BuildKit secrets |
| Port 2375 reachable from other containers | No TLS/network isolation | `DOCKER_HOST`, listening endpoints | Isolate network and enable TLS; investigate compromise |
| Nested port binds yet curl from job fails | Published port belongs to DinD namespace | Network mappings and host topology | Test inside inner daemon/network or expose safely |
| Docker CLI hits wrong remote host | `DOCKER_HOST`/context override | CLI env and context | Verify endpoint, halt destructive actions |
| Deleted DinD container yet disk stays full | Named/anonymous volumes and caches remain | Host volume/container inventory | Clean up exact lab/owner resources |
| Rootless builder hits userns limit | Kernel/security policy unsupported | Builder logs, userns/cgroups status | Pick compatible runner/builder; keep default hardening |
| Multi-platform build produces only amd64 | Builder lacks target support | `buildx inspect`, registry manifests | Add approved workers/emulation and test |
| Job cleanup wipes another team's DB | Unscoped host Engine prune | Incident timeline/volume inventory | Restore from backup, enforce isolation policy |

### 20.2 Ordered Eight-Step Debug Sequence

1. **Right client?** `docker --version`, supported CLI image.
2. **Right daemon?** `docker context show`, `DOCKER_HOST`, and `docker info`.
3. **Connection mechanism?** Host Unix socket or TCP to DinD?
4. **Endpoint exists and authorized?** Socket permissions or DinD service alias and TLS certs.
5. **Daemon genuinely ready?** Server version/`docker info`, DinD logs.
6. **Right filesystem/network namespace?** Host daemon vs. DinD paths, volumes, and `localhost`.
7. **Right builder/store/cache scope?** `docker buildx ls`, `docker image ls`, registry artifacts.
8. **Still secure after fix?** No raw sockets for PRs, no non-TLS daemon APIs, no leaked secrets/caches, cleanup and tests intact.

Never start debugging by running `docker system prune`, enabling `--privileged` everywhere, or turning off TLS without evidence.

### 20.3 "Cannot Connect" Due to Conflicting Environment Variables

Suppose a job mounts the socket yet sets:

```bash
DOCKER_HOST=tcp://docker:2376
```

The CLI may attempt to reach a **non-existent** DinD service hostname even though the host Unix socket is mounted. Conversely, a DinD job might fall back to a host socket if an entrypoint/context/environment prioritizes the other endpoint.

**Fix:** configure a single explicit endpoint per job; avoid mounting a raw host socket alongside a DinD service without explicit control. Verify current CLI precedence rules before acting.

### 20.4 "DinD Works Yet Builds Are Too Slow"

Check:

- Cold base image pulls on each ephemeral DinD.
- Package downloads and network latency.
- Nested filesystem storage driver and I/O saturation.
- Runner/DinD CPU/memory limits.
- BuildKit cache not exported/imported.
- Dockerfile `COPY . .` repeatedly invalidating cache.
- Architecture emulation or multi-platform builds.
- Concurrent jobs contending for disk/network.
- Registry rate limits and auth throttling.

**The solution is not automatically mounting the host socket.** Optimize Dockerfiles/lockfiles, enable registry caching, scale builder resources, or use dedicated remote builders per security policy.

## 21. Checklist for Choosing and Operating Docker Builders in CI/CD

### Before Choosing Host Socket Binding

- [ ] Verified whether job code is trusted or can include fork PRs.
- [ ] Runner host holds no production volumes/secrets and serves no unrelated tenants.
- [ ] Recognized raw Docker host sockets grant sweeping daemon control.
- [ ] Never treat `:ro` on the socket as read-only Docker API access.
- [ ] Never assume `privileged=false` on the job container neutralizes a full host socket.
- [ ] Docker CLI and Engine endpoints verified with no conflicting `DOCKER_HOST` override.
- [ ] Bind mount paths interpreted against the daemon host's filesystem.
- [ ] Explicit policy exists for cleaning up images, containers, networks, volumes, and caches.
- [ ] Never run `docker system prune -a --volumes` on a shared host to clean one job.
- [ ] Considered remote/isolated builders if only image building is required.

### Before Choosing DinD

- [ ] Evaluated `--privileged` risks and kernel/host isolation.
- [ ] Dedicated runner/VM with explicit lifecycle and no production secrets for untrusted code.
- [ ] Compatible DinD/CLI image versions reviewed and pinned.
- [ ] `DOCKER_HOST` targets the exact DinD service alias/endpoint.
- [ ] Daemon API port 2376 enforces properly configured TLS client authentication.
- [ ] Ports 2375/2376 never published to public or untrusted networks.
- [ ] `/certs/client` volume lifecycle, read permissions, and rotation managed.
- [ ] DinD daemon health/readiness waited on and verified prior to build.
- [ ] Storage driver, cgroups, memory, disk, MTU, and iptables compatible with host.
- [ ] DinD data-roots/caches never shared writable across independent daemons.
- [ ] Port publishing and nested networking designed for integration tests.
- [ ] Cleanup removes DinD containers/volumes and leaves no TLS private keys behind.

### For Every Model

- [ ] Every pipeline records source commit, Dockerfile, lockfile, and builder.
- [ ] Never pass secrets via `--build-arg`, Dockerfile `ENV`, or CI logs.
- [ ] BuildKit secret/SSH mounts granted strictly to trusted build steps.
- [ ] Registry/remote caches isolate namespaces by trust tier with ACLs and retention.
- [ ] Artifacts checked with SBOM/vulnerabilities and signed/provenance-verified per policy.
- [ ] Only tested image digests promoted/pushed.
- [ ] Build identity separated from production deployment identity.
- [ ] Never rely on a local image store as the sole release source.
- [ ] Integration tests run in dedicated environments, never on production Docker Engines.
- [ ] Logs, `docker inspect`, and daemon info shared minimally.
- [ ] Disk/inode/cache monitoring, builder resource limits, and alerts configured.
- [ ] Revocation/rotation procedures exist if credentials or CI runners are compromised.
- [ ] Tested failure/recovery of DinD/host runners using registry artifacts.

## 22. Self-Check Questions

1. **Can the Docker CLI create containers without a daemon?** No; it requires a Docker Engine/API backend.
2. **Why can a CI job container with the `docker` command fail with "Cannot connect"?** Missing/wrong daemon endpoint, socket permissions, service readiness, or TLS mismatch.
3. **What is host socket binding?** Mounting the host Docker daemon's socket into a CI job container so the client controls the host Engine.
4. **How does DooD differ from DinD?** DooD uses the external host daemon; DinD runs a new daemon inside a container.
5. **Are containers spawned by a host-socket job nested inside the job container?** No; they are peer/sibling containers managed by the host Engine.
6. **Does exiting a CI job automatically remove containers created on the host daemon?** Not automatically.
7. **Does mounting a socket `:ro` restrict the Docker API to read-only?** No.
8. **Why is `docker` group membership sensitive on a rootful host?** It allows Engine API calls nearly equivalent to host administration.
9. **Does DinD share an image store with the host?** Not by default; the inner daemon keeps separate state.
10. **Is DinD safe against attacker-controlled PRs merely because it has its own image store?** No; rootful privileged DinD still carries major host/kernel risks.
11. **What privileges does rootful DinD typically need?** A privileged container or special kernel/cgroup/storage capabilities depending on setup.
12. **Can a host-socket CI job install only the Docker CLI?** Yes; the daemon runs on the host.
13. **What is `DOCKER_HOST` used for?** Selecting the daemon endpoint the Docker CLI connects to.
14. **Is `tcp://docker:2376` a public server by default?** No; `docker` is typically a service alias inside a CI network.
15. **Why avoid non-TLS 2375 on untrusted networks?** Anyone reaching an unprotected API can control the daemon.
16. **Does `DOCKER_TLS_CERTDIR` automatically enable TLS on every custom daemon?** No; it depends on image/entrypoint and daemon config.
17. **What does `DOCKER_TLS_VERIFY=1` enforce?** Requires the Docker CLI to verify TLS connections against matching certificates.
18. **Must DinD client certificates be protected?** Yes; they are credentials granting control over the inner daemon.
19. **Where does Dockerfile `COPY` read files from?** The build context sent to the builder/declared source.
20. **Where does `docker run -v /workspace:/app` look for `/workspace`?** On the filesystem of the daemon controlled by the CLI.
21. **In a host-socket job, does the CI container's `/workspace` automatically exist on the host daemon?** No.
22. **In DinD, is a volume named `data` the same as the host's `data` volume?** No; they belong to two different daemons.
23. **Why does `localhost` inside a job not always reach an app created by DinD?** Network namespaces and nested port forwarding differ.
24. **When a DinD job ends, does its build cache persist?** Depends on data-root/volumes and runner cleanup; usually ephemeral unless external cache is used.
25. **What cross-job cache solution avoids sharing raw Docker data-roots?** BuildKit registry/remote caches with ACLs and retention.
26. **Does `docker buildx` make a raw host socket safer?** No; the job retains full corresponding API privileges.
27. **Does `--load` push an image to a production registry?** No; it loads the image into the local store where supported by builder/driver.
28. **Does `--push` automatically deploy to production?** No; it publishes the artifact to a registry per configuration.
29. **Why record the image digest in release records?** It identifies the immutable artifact that was tested/scanned/approved.
30. **Should untrusted PRs run on a multi-tenant raw host-socket runner?** No.
31. **Should untrusted PRs run on privileged DinD sharing a host with production secrets?** No.
32. **In GitLab CI with the Docker executor, where do key settings live outside `.gitlab-ci.yml`?** Runner `config.toml`, privilege settings, volume mounts, networking, and executor policy.
33. **Should you mount both a host socket and a DinD service "just in case"?** Not by default; it causes daemon targeting confusion and widens privileges.
34. **If host and DinD both report `DockerRootDir=/var/lib/docker`, do they share one store?** No; identical path strings exist in separate filesystem namespaces.
35. **Why never share a writable `/var/lib/docker` across concurrent DinD daemons?** Risk of metadata/storage corruption, concurrency races, and cross-job leaks.
36. **Does rootless BuildKit mean build scripts cannot run malicious code?** No; still audit source, networks, secrets, and sandboxing.
37. **How does a remote Docker Engine differ from a remote BuildKit-only builder?** One exposes the full Engine API; the other can be scoped to the build API per deployment.
38. **Does DinD TLS fully offset `--privileged` risks?** No; TLS secures transport/authentication, not kernel isolation.
39. **When `docker push` hits a permission error, should you grant a cloud admin token to the build job?** No; fix exact registry repository scopes and credentials.
40. **What should be weighed when comparing host-socket vs. DinD performance?** Caching, storage drivers, networking, resource contention, startup overhead, and trust boundaries.
41. **When should you pick an ephemeral VM/microVM builder?** When stronger isolation is needed between untrusted builds and the host per infrastructure/policy.
42. **Why keep production credentials out of images and Docker build args?** Images/history/provenance/logs/caches can leak secrets.
43. **Can an untrusted PR Dockerfile safely receive production BuildKit secret mounts?** No; scripts receiving the mount can read/exfiltrate it.
44. **What is the first step when `docker compose up` creates resources on an unexpected host?** Inspect the Docker endpoint/context and halt destructive commands.
45. **Should cleaning one CI job run `docker system prune -a --volumes`?** Never on shared hosts; clean strictly by verified owner and scope.
46. **Why restrict 2376/TLS certs to the exact job?** Prevent unauthorized jobs/containers from controlling the inner Docker daemon.
47. **Must a job that builds and pushes images hold full host Docker API access?** No; dedicated builders scoped to build/push suffice.
48. **What is the core message of this lesson?** **Host sockets use the host daemon and grant sweeping control; DinD creates a separate daemon yet often runs privileged. Choose based on trust boundaries and artifact governance, not merely whether the build command works.**

**Takeaway:** Installing the Docker CLI in a CI container is not enough to build images safely: you must know **which daemon it connects to**. **Binding `/var/run/docker.sock`** uses the **host Docker Engine**, reusing cache while granting API control capable of affecting the entire runner host; `:ro` does not make the API safe. **Docker-in-Docker** starts a **separate daemon**, typically reached via `DOCKER_HOST=tcp://docker:2376` with mutual TLS and its own image/cache store, yet rootful DinD usually relies on a **privileged container**, which is not an absolute sandbox. Whichever model you choose, **separate trusted and untrusted jobs, govern secrets/registries/caches, avoid daemon-side bind-mount path mismatches, publish by digest, and deploy using separate privileges**. CI/CD success is not just making `docker build` exit 0—it is achieving **reproducible builds, verified releases, and zero over-privileged access for untrusted code**.
