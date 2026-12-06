# Recognizing Risks When Build Jobs Access the Host Docker Socket

In the **Integrating Images into Continuous Integration and Delivery** chapter, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. In CI/CD, a build job typically needs to build images, run tests, and push artifacts to a registry. If the job has the host's Docker socket mounted, its privileges can extend far beyond the build container and directly affect both the Docker daemon and the host running it.

The Docker socket is commonly a Unix socket at `/var/run/docker.sock`. The Docker CLI uses this socket to send requests to the Docker Engine API. When a job can access the socket, it can instruct the daemon to create, run, stop, and delete containers, manage images, volumes, and networks, and perform other operations permitted by the daemon. With a rootful Docker daemon as commonly configured, controlling the daemon is effectively equivalent to very high administrative privileges on the host.

Mounting the Docker socket into a build container therefore creates a critical trust boundary: the job container is no longer confined to its own filesystem and process namespace. If untrusted build code can control the daemon, it can instruct the daemon to execute actions outside the job container.

## 1. What Is the Docker Socket and How Do Jobs Use It?

Docker Engine typically exposes its API over a Unix socket. The Docker CLI acts as a client sending API requests; the daemon receives those requests and performs operations on the host.

~~~text
CI runner host
├── Docker daemon (dockerd)
│   ├── container runtime
│   ├── images
│   ├── volumes
│   └── networks
└── Build job container
    ├── source code
    ├── Docker CLI
    └── /var/run/docker.sock  ---> Docker daemon API
~~~

A common CI configuration bind-mounts the host socket into the job:

~~~yaml
jobs:
  build:
    container:
      image: docker:cli
      volumes:
        - /var/run/docker.sock:/var/run/docker.sock
    steps:
      - run: docker build -t app:test .
~~~

This illustrates a configuration pattern, not a recommendation for jobs executing untrusted code. The Docker CLI inside the job does not run its own daemon; it sends commands to the host daemon over the mounted socket.

An environment variable can also point the client to the socket:

~~~bash
DOCKER_HOST=unix:///var/run/docker.sock
~~~

Not every job using the Docker CLI needs the socket mounted. Builds can execute via dedicated builders, remote builders, or build tools that do not require control over the runner host's daemon.

## 2. What Privileges Does Socket Access Grant?

Access to the Docker API is governed by the daemon and whatever authentication/authorization mechanisms it enforces. With a rootful Docker Engine, the daemon typically runs as `root` on the host. Any client permitted to send requests to the daemon can ask it to perform actions far exceeding the Linux privileges of the client process.

On many Linux systems, the socket is owned by `root` and the `docker` group. Members of the `docker` group can typically control the Docker daemon; this is an extremely powerful privilege widely considered equivalent to `root` access on the host. Do not add users or jobs to the `docker` group merely because they need to build images.

Distinguish clearly:

- **Socket file read/write permissions:** allow connecting to the API endpoint if permissions and policies permit.
- **Docker daemon privileges:** the daemon executes requests using its own privileges and resource scope.
- **Build container privileges:** processes inside the container may have low Linux privileges yet still drive the daemon over the socket.
- **Rootless daemon privileges:** the daemon runs under an unprivileged user, confining impact largely to that user's scope; nevertheless, clients still control all resources managed by that rootless daemon.

Crucially, the Linux privileges of a process inside the build container do not restrict the API privileges granted by the Docker daemon to clients. A non-root UID process inside a container can still ask a rootful daemon to perform privileged operations on the host if the socket permits access.

## 3. Why Does Mounting the Socket Weaken Container Boundaries?

Containers are normally isolated via namespaces, cgroups, capabilities, filesystem mounts, and other security mechanisms. However, the Docker socket provides a control channel outside those boundaries.

When a job calls the Docker API, the daemon creates new containers or resources according to client-supplied specs. If a rootful daemon honors the request, it can launch workloads with host mounts, namespaces, devices, or privileges granted from the host. Attackers can thus leverage daemon control to expand their blast radius.

~~~mermaid
flowchart TD
    A[Untrusted build code in CI job] --> B[Job has access to Docker socket]
    B --> C[Request to Docker Engine API]
    C --> D[Docker daemon executes request on host]
    D --> E[New container/resource with broad privileges or mounts]
    E --> F[Access host data and resources]
    F --> G[Impact runner, credentials, and other jobs]
~~~

No kernel exploit is required to escape the container boundary. In a rootful daemon setup, an overly permissive API itself allows clients to request operations beyond the job sandbox.

## 4. Common Attack Scenarios

### Reading or Modifying the Host Filesystem

A client permitted to create containers can instruct the daemon to mount host paths into a new container. If sensitive paths are mounted writable, the daemon-created workload can read or modify data normally invisible to the build job.

Assets at risk include:

- System and daemon configuration files.
- Runner workspaces and source code from other jobs.
- SSH keys, deploy keys, or credentials stored on the host.
- Cloud CLI configurations and runner tokens.
- Registry credentials or credential helpers.
- Logs, caches, and temporary artifacts.
- Sockets of other internal services on the host.

Some build guides suggest mounting host directories to share caches or artifacts. Broad mounts or unnecessary write permissions allow a compromised job to spill onto the host.

### Accessing CI Secrets and Credentials

Runners may hold credentials in filesystems, environments, processes, agent sockets, or accessible metadata services. If a job uses the daemon to launch an over-privileged container, an attacker can attempt to read host data or other workloads' secrets.

Risk is especially high when:

- Runners are reused across multiple repositories or organizations.
- Credentials are long-lived.
- Build jobs hold permissions to push production images.
- Runners can reach cloud metadata services or internal networks.
- Workspaces from prior jobs are not cleaned.
- Secrets are exposed to every build step instead of only those needing them.

### Interfering with Other Containers and Workloads

The Docker daemon manages multiple containers on the same host. A job with broad API access can list, stop, delete, or alter other workloads within the daemon's scope. This can disrupt CI, corrupt co-located services, or tamper with runner state.

### Poisoning Caches and Artifacts

A malicious job can tamper with shared images, volumes, or caches. If downstream pipelines trust caches or artifacts without verifying provenance, one compromised build can taint subsequent builds.

Examples:

- Writing forged files into shared caches.
- Overwriting image tags used by other jobs.
- Creating images named identically to official artifacts.
- Deleting or modifying volumes holding build data.
- Leaving background containers or persistent processes on the runner.

### Lateral Movement Across Jobs

If multiple untrusted jobs share the same Docker daemon, one job can affect another job's resources. Even if the runner spawns separate containers per job, sharing a single daemon and broad API access creates a shared blast radius.

### Maintaining Persistence on the Runner

If an attacker modifies host files, installs services, or alters runner configuration, the compromise can persist after the job finishes. Deleting the build container alone does not guarantee a clean host.

## 5. Why Can a Job Inside a Container Still Impact the Host?

A common misconception is that because the build runs inside a container, its contents can only affect that container. In practice, mounting the host socket gives the job a control plane channel outside its sandbox.

Comparison of models:

| Model | What Does the Job Control? | Privilege Scope |
|---|---|---|
| Docker CLI without socket/daemon endpoint | Does not control host Docker daemon | Cannot send Docker API requests through host socket |
| Docker CLI using host socket | Host Docker daemon | Governed by daemon API permissions; can impact many host resources |
| Docker-in-Docker inside dedicated VM | Daemon inside VM | Impact primarily confined to VM, though still depends on isolation and privileges |
| Dedicated remote builder | Separate builder service/worker | Governed by builder permissions, network, and isolation |

Containers are only one layer of isolation; granting access to the host's control plane fundamentally alters the threat model.

## 6. Is Mounting the Socket Read-Only Safe?

Do not treat bind-mounting the Docker socket with the read-only option as a way to restrict Docker API permissions.

A read-only mount primarily restricts filesystem operations on the mount point itself. It does not turn the Unix socket protocol into a read-only API. Clients can still send mutating API requests over the socket if they have permission to connect and the daemon accepts the requests. Thus, configurations like this are not a reliable security boundary:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

Restricting the API requires genuine API-layer authorization, such as an authorization plugin or proxy allowing only a very narrow set of endpoints and methods. However, builds typically need multiple operations such as creating containers, mounts, networks, building, and managing images; a broad allowlist can still grant sweeping privileges.

A socket proxy is only useful if:

- Only strictly required endpoints are exposed.
- All other endpoints are denied by default.
- Both HTTP methods and resource scopes are constrained where possible.
- Endpoints capable of spawning containers with host mounts or broad privileges are not exposed.
- Policies are tested and audited.
- The proxy cannot be bypassed via another socket or endpoint.

A coarse proxy toggling broad API categories does not automatically create a safe sandbox for untrusted build code.

## 7. Does Docker-in-Docker Solve the Problem?

Docker-in-Docker (DinD) runs a Docker daemon inside another container. This separates the build daemon from the host daemon to an extent, yet isolation still depends on where the DinD daemon runs and what privileges it receives.

Distinguish two cases:

- DinD running inside a dedicated, freshly provisioned VM/worker per job: the daemon and build resources reside inside that VM, which can be destroyed after the job.
- DinD running inside a `privileged` container on the shared runner host: the DinD container still shares the host kernel and holds sweeping privileges. `privileged` mode dramatically expands the attack surface; it cannot be assumed safe against malicious code.

DinD is not automatically secure. Evaluate the host kernel, privileged mode, devices, mounts, networking, credentials, and worker reuse.

If a separate Docker daemon is needed, prefer placing it inside an ephemeral VM or worker with clear infrastructure boundaries. Running a separate daemon on a shared host with `--privileged` may merely shift where the risk sits.

## 8. Untrusted Build Jobs Are High-Risk Cases

Pull requests from forks, external contributors, or unreviewed branches can modify:

- Dockerfiles.
- Build/test scripts.
- Package install hooks.
- Build plugins.
- Dependency manifests or lockfiles.
- CI workflow definitions.
- Scripts invoked during build steps.

If a pipeline executes these files in a job holding the Docker socket and secrets, contributor-controlled code can exercise the job's privileges. Even when pull request authors lack direct secret access, a misconfigured workflow can inadvertently grant it.

Never trust a Dockerfile solely because it only "builds an app." `RUN` instructions can execute arbitrary scripts and package hooks; the build context can carry contributor-supplied code.

### Classifying Build Sources

| Source | Initial Trust Level | Appropriate Policy |
|---|---|---|
| Pull request from external fork | Untrusted | Never grant host socket, production secrets, or privileged runners |
| Unreviewed internal feature branch | Limited | Isolated runners, short-lived credentials, and least privilege |
| Reviewed protected branch | Conditionally trusted | Dedicated builder, verified source, and release controls |
| Approved release tag | Trusted per policy | Build/publish via release process, sign, and retain evidence |
| Production deploy job | Sensitive privileges | Dedicated identity, approvals, and deploy-only permissions |

Never run both untrusted pull requests and production release jobs on the same runner with host socket access.

## 9. Safer Alternatives: Dedicated Builders and Ephemeral Workers

The strongest approach is avoiding mounting the runner host's Docker socket into untrusted build jobs. Instead, place builds inside an isolated boundary.

### Builders in Ephemeral VMs

Each job gets its own isolated VM or worker:

1. Provision a VM from a hardened base image.
2. Supply a source snapshot and minimal credentials.
3. Build the image inside the VM.
4. Export the artifact or push to a registry with scoped permissions.
5. Collect logs, digest, and build evidence.
6. Destroy the VM and temporary storage after the job.

If compromised, the blast radius stays mostly confined to that VM, which is destroyed rather than reused for future jobs. You must still protect the hypervisor, control plane, and credentials issued to the VM.

### Rootless BuildKit or Socketless Builders

Consider tools/modes such as:

- Rootless BuildKit inside an isolated worker.
- Rootless Buildah or Podman.
- Dedicated builder service with isolated workers.
- Managed CI build services with appropriate isolation and policies.
- Dedicated native builders per architecture.

Rootless execution reduces daemon privileges and impact compared to rootful daemons, though it does not eliminate all risks. Build processes can still read source, secrets, and networks granted to the job; kernel vulnerabilities, misconfigurations, and leaked credentials remain dangerous.

### Remote BuildKit

Jobs can send build requests to a dedicated BuildKit endpoint rather than mounting the host Docker socket. Protect the endpoint with TLS/mTLS or proper identity, network policies, authorization, quotas, and worker isolation.

A remote builder is not automatically safe if:

- All jobs share one worker with broad access.
- Build contexts can access another job's data.
- Shared registry credentials can push to any repository.
- The endpoint is publicly exposed or unauthenticated.
- The builder lets build scripts reach the host filesystem or sensitive sockets.
- Workers are not reset between jobs.

Explicitly define trust boundaries and which resources builders may access.

## 10. Comparing Build Options

| Option | Advantages | Risks / Limitations | Best Fit |
|---|---|---|---|
| Mount host Docker socket | Simple, fast, reuses existing daemon | Sweeping daemon privileges; job can impact host and other workloads | Only on dedicated, trusted runners handling no untrusted jobs |
| DinD in privileged container on shared host | Separate daemon per container | Privileged mode and shared kernel; weaker boundary than VM | Tightly controlled environments after threat modeling |
| DinD in ephemeral VM | Isolated daemon and VM boundary | Higher resource overhead; requires VM lifecycle management | Untrusted build jobs or high-isolation needs |
| Rootless BuildKit | Avoids rootful host socket; reduced privileges | Still requires worker isolation and input/secret controls | CI builds needing lower privilege |
| Dedicated remote builder | Separates build plane from runners | Requires securing API, identity, network, and workers | Multi-pipeline setups needing centralized governance |
| Managed build service | Reduces builder infrastructure ops | Relies on provider isolation, trust, and policies | Organizations standardizing build infrastructure |

No option eliminates every risk. Choose based on source trust levels, credential sensitivity, host privileges, and worker isolation capabilities.

## 11. Designing Pipelines Without Mounting Host Sockets

A pipeline can separate stages as follows:

~~~mermaid
flowchart TD
    A[Pull request / source revision] --> B[Isolated runner]
    B --> C[Build via dedicated builder]
    C --> D[Push artifact with scoped credentials]
    D --> E[Capture digest and provenance]
    E --> F[Scan image + SBOM]
    F --> G{Policy pass?}
    G -->|No| H[Block and report findings]
    G -->|Yes| I[Test by digest]
    I --> J[Approval]
    J --> K[Promote verified digest]
~~~

In this model:

- Runners handling untrusted source never hold a host Docker socket.
- Builders receive a scoped build context.
- Push credentials write only to a candidate repository.
- Scanners only need pull and metadata read permissions.
- A separate release identity handles promotion/deployment.
- Test evidence binds to the image digest.
- Artifacts are promoted after approval rather than rebuilt.

For multi-platform builds, dedicated builders can supply native workers or policy-approved emulation without handing over the orchestrating runner's host socket.

## 12. Mitigations When the Socket Cannot Be Removed Immediately

Legacy setups may temporarily depend on the host socket. Until replaced, tighten scope and treat such runners as high-privilege assets.

Interim mitigations:

1. Dedicate separate runners per repository or source group of equal trust.
2. Never run pull requests from forks on socket-enabled runners.
3. Never store production secrets on untrusted build runners.
4. Use ephemeral runners rebuilt from clean base images.
5. Restrict network egress and access to metadata/internal services.
6. Separate candidate push credentials from production credentials.
7. Do not mount extra host directories or unnecessary agent sockets.
8. Never run unauthenticated TCP daemon APIs.
9. Audit Docker API access, container creation, and host modifications.
10. Keep credential lifetimes short.
11. Keep Docker Engine, kernel, and runner images patched.
12. Maintain procedures to destroy/reimage runners upon suspected compromise.

These mitigations reduce risk and blast radius; they do not make the host socket a safe build API for arbitrary code.

## 13. Do Not Confuse the Docker Socket with a Read-Only Docker API

Some setups use proxies or read-only mounts to "only allow inspecting Docker." Understand the limits:

- The `ro` mount flag does not filter HTTP methods or API calls over a Unix socket.
- Socket filesystem permissions control connection ability, not read vs. write classification.
- Authorization plugins or proxies can filter APIs only when configured properly.
- Build API endpoints can still execute build code and allocate resources.
- Overly broad endpoint allowlists can still expose dangerous capabilities.

If you only need build environment metadata, use commands/APIs exposing those specific details or artifact metadata. Never grant full socket access just to run `docker version`, `docker info`, or list images.

## 14. Protecting Credentials and Build Secrets

The Docker socket is only one risk vector. Build jobs also handle registry tokens, package registry credentials, SSH keys, or cloud credentials.

Principles:

- Provide secrets only to the step requiring them.
- Use short-lived tokens scoped to specific repositories.
- Never place secrets in Dockerfile `ARG`/`ENV` or image layers.
- Use BuildKit secret mounts for build steps needing credentials, and only for trusted sources/steps.
- Keep secrets out of the build context; exclude them with `.dockerignore`.
- Separate candidate push permissions from production promotion permissions.
- Mask logs and avoid printing environments.
- Revoke credentials after jobs or upon suspected leaks.

BuildKit secret mounts avoid persisting secrets in standard image layers, yet `RUN` commands granted a secret can still read and exfiltrate it. Never supply sensitive secrets to build scripts from untrusted pull requests.

## 15. Auditing Repositories and CI Workflows for Socket Mounts

Audit CI configs and scripts for references to the Docker socket or daemon endpoints.

Example repository search:

~~~bash
rg -n --hidden \
  -g '!**/.git/**' \
  'docker\.sock|DOCKER_HOST|/run/docker|privileged:\s*true' \
  .
~~~

Evaluate matches in context. Documentation may mention sockets for explanation; verify whether workflows actually mount sockets, inject daemon endpoints, or run `privileged` jobs.

Inspecting a runner host:

~~~bash
ls -l /var/run/docker.sock
id
docker info
~~~

These commands only read permissions and daemon state without altering configuration. If sockets are exposed at alternative paths or via remote Docker contexts, inspect runner configuration and job environments.

Indicators to review:

| Indicator | Meaning |
|---|---|
| `/var/run/docker.sock` mounted into job | Job can send requests to host daemon |
| `/run/docker.sock` mounted | Likely the same socket via alternate path |
| `DOCKER_HOST` pointing to host Unix socket | Client has a daemon control endpoint |
| `DOCKER_HOST` pointing to TCP endpoint | Check TLS, authentication, and authorization |
| `privileged: true` | Job container holds broad Linux privileges; assess separately |
| `group_add: docker` | May grant socket access if group/permissions align |
| Mounting `/var/run` or `/var/lib/docker` | May expose sockets, runtime state, or daemon data |
| Persistent runners shared across projects | Increases lateral movement and residual data risk |

Do not draw conclusions from a single string match. Inspect rendered workflows, runner labels, actual volume mounts, and active Docker contexts at runtime.

## 16. Monitoring and Responding When Socket Abuse Is Suspected

If an untrusted job is found to have had host socket access, treat the runner as potentially compromised until investigated.

Response steps:

1. Stop the job and cordon the runner from receiving new workloads.
2. Record runner ID, job ID, repository, commit, and timeframe.
3. Preserve CI logs, daemon logs, audit logs, and container metadata.
4. Identify containers/resources created during the relevant window.
5. Inspect the host filesystem, processes, services, cron/tasks, and credential access per incident response procedures.
6. Revoke potentially exposed tokens, SSH keys, registry credentials, and cloud credentials.
7. Identify pushed images/artifacts or modified tags.
8. Revoke or quarantine suspect artifacts; check deployments running those digests.
9. Reimage or destroy the runner instead of merely deleting the build container.
10. Rebuild artifacts from verified source on a clean builder.
11. Audit registry logs and any downstream systems the runner could reach.
12. Document the root cause and eliminate unnecessary socket access.

Do not destroy evidence before collecting it per procedure. If the runner had production access, expand the investigation to corresponding credentials, registries, deployments, and target systems.

## 17. Runner Policies by Trust Level

Runner pools can be segmented by trust level:

| Runner Pool | Allowed Sources | Host Docker Socket | Secrets | Lifecycle |
|---|---|---|---|---|
| Untrusted PR | Forks and unreviewed branches | No | No production secrets | Ephemeral |
| Internal CI | Internal branches per policy | No; dedicated builder | Short-lived test tokens | Ephemeral or reset post-job |
| Trusted release build | Reviewed protected branches/tags | Avoid host socket; dedicated builder | Scoped candidate push | Ephemeral/dedicated |
| Deployment | Approved releases | No build socket needed; deployment APIs | Scoped deploy identity | Separate from build runners |

Segregating runner pools ensures untrusted pull requests never share host daemons, workspaces, or credentials with release pipelines.

## 18. Checklist for Assessing Docker Sockets in CI

| Item | Question |
|---|---|
| Socket mount | Does the job mount `/var/run/docker.sock` or another socket path? |
| API endpoint | Does `DOCKER_HOST` point to a host or remote daemon? |
| Daemon privilege | Is the daemon rootful or rootless? |
| Runner trust | Does the runner accept pull requests from forks or unreviewed sources? |
| Runner isolation | Does each job get an isolated worker/VM or share a host? |
| Privileged | Does the job/container use `privileged` or broad capabilities? |
| Host mounts | Does the job mount host filesystems, devices, or other sockets? |
| Credentials | Are tokens narrowly scoped and short-lived? |
| Build secrets | Are secrets supplied to untrusted build code? |
| Registry | Which repositories can the build identity push/delete/overwrite? |
| Network | Does the job have unnecessary access to metadata services or internal networks? |
| Cache | Is cache shared across differing trust boundaries? |
| Audit | Are logs sufficient to trace Docker API calls and host changes? |
| Cleanup | Are runners reset or destroyed after jobs? |
| Alternative | Can rootless BuildKit, remote builders, or ephemeral VMs be used? |

## Common Misconceptions

**"The job is inside a container so it cannot affect the host."** With a Docker socket, the job can instruct the host daemon to perform actions outside the job's sandbox.

**"Mounting the socket read-only makes the Docker API read-only."** The `ro` mount flag does not filter requests over the socket protocol. API-level authorization is required to restrict actions.

**"Only root users inside a container can control Docker."** Socket permissions and daemon policies govern access. Non-root container users can still send API requests if the socket allows it.

**"The `docker` group is just for running commands conveniently."** On rootful daemons, the `docker` group generally grants control equivalent to high administrative privileges on the host.

**"DinD is always isolated from the host."** Privileged DinD on the same host still shares the kernel and holds broad privileges. Ephemeral VMs provide a stronger boundary when properly configured.

**"Rootless means zero risk."** Rootless reduces daemon privilege scope, yet jobs can still read granted sources, secrets, and resources; kernels, networks, and credentials still require protection.

**"A socket proxy is always secure."** A proxy is only valuable when API allowlists are genuinely narrow and tested. Build or container creation endpoints can still confer powerful execution rights.

**"Simply deleting the container after the build is enough."** If the job altered the host, credentials, or daemon resources, removing the build container does not restore a clean host.

## Conclusion

The Docker socket is a control channel to the Docker daemon, not merely a utility file mounted into a build container. When a job accesses a rootful host daemon's socket, it typically gains broad authority to manipulate filesystems, containers, volumes, networks, and host resources. This turns untrusted build code into a compromise risk for runners, credentials, and sibling jobs.

Prefer never mounting the host socket into jobs handling untrusted sources. Use dedicated builders, rootless BuildKit, or ephemeral workers/VMs; segregate runners by trust level; restrict credentials, secrets, and networking; retain audit evidence; and destroy workers after jobs. If legacy pipelines force socket usage, restrict it to dedicated runners for trusted sources, limit privileges, and plan migration away from it. When assessing risk, evaluate daemon privileges, CI trust boundaries, credentials, caches, and host reuse—not just socket file permissions.
