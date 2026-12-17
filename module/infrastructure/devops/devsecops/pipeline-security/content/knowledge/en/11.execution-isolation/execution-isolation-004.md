# Risks of Privileged Mode and Mounting the Host Docker Socket

CI/CD pipelines frequently need to build container images, run integration tests, or spin up auxiliary services. A convenient implementation is running jobs inside a container and enabling `privileged` mode or mounting the host's Docker socket into the container so the job can control the Docker daemon. This approach significantly weakens the boundary between the job and the host. Build code can be controlled by pull requests, dependencies, or repository scripts; if that code gains daemon control or broad system privileges, it can impact other containers, filesystems, credentials, and runner host resources.

`privileged` mode and the Docker socket are distinct mechanisms, yet both can grant massive privileges. Privileged mode relaxes many container restrictions, typically including capabilities and device access. The Docker socket lets clients send requests to the daemon; because the daemon commonly runs with host administrative privileges, anyone controlling the socket can instruct the daemon to perform actions reaching outside the client container. Dropping a single option or switching the mount to read-only is insufficient if the job can still invoke the daemon's administrative API.

Secure design requires identifying what the job actually needs to do, decoupling builds from the host runtime, using rootless builders or remote builders inside dedicated VMs, restricting daemon permissions if exposure is unavoidable, and never letting untrusted code share hosts with sensitive workloads.

## 1. Containers Are Not Automatically Complete Security Boundaries

Standard containers isolate certain views of processes, filesystems, networking, and resources, yet still share the host kernel. The runtime relies on namespaces, cgroups, capabilities, seccomp, AppArmor/SELinux, and mount permissions to establish boundaries. If configuration removes these limits, a container can approach host-level privileges.

A job container may run repository scripts, install packages with lifecycle hooks, execute compiler plugins, or run contributor-submitted tests. If the job receives extra system privileges, a flaw in application code or dependencies can affect the runner environment. This is especially dangerous when runners are reused or simultaneously serve multiple repositories.

Boundaries requiring individual evaluation:

- **Processes and namespaces:** can the job see host processes, PIDs, networking, or IPC?
- **Filesystems and mounts:** can the job read/write host directories, home folders, credentials, other workspaces, or administrative volumes?
- **Capabilities:** does the job hold kernel, mount, network, or device administration privileges?
- **Syscalls and LSMs:** do seccomp, AppArmor, or SELinux constrain behavior?
- **Device access:** can the job open block devices, debug devices, GPUs, or other host devices?
- **Runtime control:** can the job control Docker/containerd or other container management services?
- **Networking:** can the job reach metadata endpoints, management subnets, or control-plane APIs?

A container configuration can only be considered isolated when these access paths are controlled at actual runtime. Having a distinct container name, separate image, or non-root user does not prove it cannot control the host.

## 2. What `privileged` Changes

In Docker, the `--privileged` flag instructs the runtime to grant the container far broader privileges than a standard configuration. Depending on runtime version and OS, this mode can grant nearly all Linux capabilities, open access to many host devices, relax device restrictions, and alter default safeguards. It is commonly used to run system tools, a Docker daemon inside a container, or tasks needing deep kernel interaction.

`privileged` should not be thought of as a single capability. It is a composite configuration mode affecting multiple protection layers simultaneously. Consequently, it is very hard to review under least-privilege principles: operators cannot easily answer exactly which privileges the job requires and which are granted excessively.

Common risks:

- Containers gain kernel and device privileges unnecessary for normal build jobs.
- A flaw in a process can exploit a wider host attack surface.
- Jobs can manipulate devices or mounts forbidden to regular containers.
- Privileged setups frequently bring along other exceptions such as `hostPath`, host namespaces, or runtime admin access.
- Persistent runners can have their state altered, affecting subsequent jobs.
- Untrusted code can leverage elevated privileges while the job holds tokens, secrets, or credentials.

Not every runtime implements `privileged` identically. Consult documentation and configuration for the specific runtime. Even so, in pipelines, treat `privileged` as a high-risk exception and never enable it for jobs handling untrusted code.

## 3. Why the Host Docker Socket Carries Massive Privileges

The Docker daemon typically runs as root on Linux hosts or with equivalent container environment control privileges on corresponding platforms. The Docker client does not create containers itself; it sends API requests to the daemon. If a job can access a Unix socket such as `/var/run/docker.sock`, it can instruct the daemon to create, run, stop, or configure containers.

A client permitted to call the daemon's administrative API can ask the daemon to act on resources the client container cannot directly see. Depending on configuration, this can include creating a container with bind mounts into the host filesystem, joining the host network, reading other images/volumes, or modifying running containers. Because the daemon executes operations with its own privileges, the client container's UID boundary is no longer an adequate safeguard.

Therefore, Docker socket access is generally treated as near-equivalent to host administrative privileges. Never grant the socket to a job merely because it needs to run `docker build` or `docker compose`. Choose a builder designed for CI, or offload builds to a dedicated machine/VM.

## 4. Bind-Mounting the Docker Socket Is Not Like Mounting a Data File

A Unix domain socket is a communication endpoint. When a job connects to the socket, it can send requests following the Docker Engine API. Socket access therefore grants the ability to command the daemon; it is not merely read access to a file.

Some setups mount the socket read-only, such as `-v /var/run/docker.sock:/var/run/docker.sock:ro`. The read-only flag on the mount does not turn the Docker API into a read-only API. It primarily restricts filesystem operations on the mount point; clients can still connect and submit requests if socket permissions and the daemon allow it. Restricting the API requires a genuine authorization mechanism or API proxy with an allowlist, not a mount flag.

Unix socket permissions must also be evaluated. On many systems, the socket is owned by `root` and a group like `docker`; members of that group can control the daemon. Adding the job user to the `docker` group grants sweeping privileges even if the user lacks UID 0.

## 5. Comparing Privileged Mode and Docker Socket Binding

Both approaches differ mechanically, yet both can break host isolation:

| Mechanism | Expanded Privileges | Primary Risk | Remediation |
|---|---|---|---|
| `privileged: true` | Relaxes numerous container limits, capabilities, and device access | Job exposes a large kernel/host interaction surface | Avoid; identify exact required privileges or move to a dedicated VM |
| Mounting host Docker socket | Controls host daemon via API | Daemon can perform operations with host privileges | Never mount into jobs; use an isolated builder or narrow authorized API |
| Adding user to `docker` group | Permits socket connection via group permissions | Privileges equivalent to daemon controller | Never add job user; isolate runtime or builder |
| Privileged Docker-in-Docker | Runs daemon inside job, typically needing special privileges | Job holds high privileges; networking/storage can become complex | Use only on dedicated ephemeral runners/VMs when no better alternative exists |
| Remote Docker daemon | Controls daemon over network API | Exposed credentials or endpoints grant remote daemon admin access | TLS/mTLS, network isolation, authorization, and dedicated daemon |

Docker-in-Docker (DinD) should not be treated as safe by default. It avoids letting the job talk directly to the host daemon if the daemon truly runs inside a separate environment, yet common configurations require privileged mode and still pose risks if the daemon shares a host kernel or persistent runner. Evaluate the VM boundaries, privileges, storage, and network of that daemon.

## 6. Impact Paths from the Socket to the Host

When a job can control the Docker daemon, impact paths can include:

- **Filesystem:** the daemon can mount host paths into new containers or manipulate host-managed volumes.
- **Processes:** the daemon can launch containers and additional processes configured as requested by the client.
- **Networking:** the daemon can attach containers to the host network or internal networks not originally granted to the job.
- **Credentials:** new containers can be configured to read credential files or sockets the host lets the daemon mount.
- **Images and volumes:** the job can read, write, delete, or modify images/volumes used by other jobs.
- **Runner integrity:** the job can alter runtime configuration, caches, background containers, or data used by subsequent jobs.

Specific impact depends on whether the daemon is rootless/rootful, user namespaces, authorization plugins, filesystem permissions, networking, and host settings. Never assume all daemons hold identical privileges; verify the daemon's actual identity and resource scope.

## 7. Risks When Runners Are Shared or Reused

If a runner processes untrusted pull requests and later executes release jobs, a single privileged or socket access event can taint the environment for future runs. A job can modify the image cache, volumes, daemon configuration, host binaries, or runner agent state. Deleting the workspace does not guarantee restoring the host to a clean state.

Risk escalates when:

- Multiple repositories or teams with different trust levels share runners.
- Runners hold long-lived cloud, registry, or deployment credentials.
- Caches and volumes are shared across jobs.
- Jobs run concurrently and can see each other's containers/networks.
- The runner agent and job processes share a user or filesystem.
- Cleanup runs only in a final step and can be skipped when a job is killed.

For jobs capable of running external code, prefer ephemeral runners or ephemeral VMs. If persistent runners are unavoidable, partition by trust domain, separate users/volumes/networks, deny host sockets, and establish rebuild procedures after anomalous indicators.

## 8. Anti-Pattern: Mounting the Docker Socket into Build Jobs

The following example is a high-risk configuration on a Linux host:

```sh
# DO NOT use for jobs processing untrusted code
docker run --rm \
  --privileged \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$PWD:/workspace" \
  ci-builder:latest
```

The job is granted both privileged mode and host daemon access. It can command the daemon and holds far more kernel/device privileges than necessary. Mounting the current directory must also be evaluated since the job can modify host files via the volume.

Do not attempt to fix this merely by adding `:ro` to the socket mount, renaming the container, or running the client under another UID. Those changes do not remove Docker API access while the socket remains reachable. Remove the host daemon control path or move it behind a purpose-built boundary.

## 9. Alternatives for Building Container Images

There are multiple ways to build images without handing the host Docker socket to jobs:

| Approach | How It Works | Control Points |
|---|---|---|
| Rootless BuildKit | Builder runs under an unprivileged user using rootless mechanisms | User namespaces, caches, networking, secret mounts, and publish rights |
| Rootless Buildah/Podman | Image building tools without a rootful daemon when properly configured | Storage drivers, user namespaces, networking, and filesystem permissions |
| Isolated remote builder | Job sends build context to a dedicated builder over an authenticated API | Builder identity, source provenance, per-job privileges, and environment cleanup |
| Ephemeral VM builder | Each build runs in an isolated VM whose daemon serves only that VM | VM image, metadata identity, networking, volumes, and VM lifecycle |
| Managed build service | Provider executes builds inside a managed environment | Trust policies, service accounts, logs, provenance, and artifact permissions |

No option is automatically secure. The builder still executes Dockerfiles or build scripts supplied by the repository, so secrets, egress, and caches still require restrictions. For external pull request code, builders must be isolated from release credentials and production environments.

## 10. Rootless BuildKit and Host-Daemonless Builders

Rootless BuildKit can run the builder under an unprivileged user, reducing the need for a root-privileged daemon on the host. In CI, BuildKit can run in a separate container or VM, receive build contexts over a controlled channel, and export images via registries. Exact configuration depends on the kernel, snapshotter, user namespaces, and runtime.

When deploying rootless builders:

- Use digest-pinned builder images updated on a regular cadence.
- Run under a dedicated UID/GID with no host administrative privileges.
- Do not mount the Docker socket or host credential directories.
- Use ephemeral secret mounts for private dependencies; never pass secrets via `ARG`/`ENV` or the build context.
- Restrict network egress and registry read/write permissions.
- Partition caches by repository and trust domain.
- Record provenance bound to commit, workflow, builder identity, and artifact digest.
- Destroy the builder or workspace post-job if trust levels require it.

Rootless does not mean risk-free. Jobs can still run malicious code inside the builder, poison caches within their own trust domain, or extract secrets granted to the job. Separate untrusted builds from publish/sign/deploy and promote artifacts only after verification.

## 11. Remote Builders Require Dedicated Boundaries and Authentication

Remote builders help decouple the daemon from orchestrating runners. However, the builder API is a sensitive control surface. If every job shares one administrative builder credential, switching from a Unix socket to a TCP API merely changes the protocol without reducing privilege.

A remote builder design requires:

- Endpoints reachable only over private networks or authenticated gateways.
- TLS and strong client authentication, preferring workload identity or short-lived credentials.
- Authorization scoped by repository, workflow, job, or tenant; restrict operations and resources.
- Ephemeral builders or isolated workspaces between jobs.
- No writable caches shared across different trust domains.
- No host paths or host sockets mounted into build containers.
- Caps on egress, CPU, memory, disk, and runtime.
- Logs/audits recording job ID, source revision, builder identity, cache, and artifact digest.
- Cleanup of temporary data and credentials once the job finishes.

If the builder API does not support per-job authorization, place a gateway or separate builder pools per trust domain. Never expose an unauthenticated Docker API port on an internal network; a private network does not replace authentication and authorization.

## 12. When Docker-in-Docker May Be Considered

Some toolchains or tests require an actual Docker daemon. DinD runs a daemon inside a separate service container rather than using the host socket. However, many DinD configurations require privileged mode to access kernel features or storage drivers, increasing risks to the host running the service container.

Consider DinD only when:

- The runner is an ephemeral VM or machine dedicated to a single job or single trust domain.
- The job's daemon shares no socket with the host daemon.
- The job does not process untrusted code alongside sensitive secrets or credentials.
- Daemon networking and storage are constrained, without arbitrary host directory mounts.
- DinD images are pinned by digest and updated regularly.
- Registry credentials have strictly needed permissions and short lifetimes.
- The runner/VM is destroyed post-job without reusing daemon state.

If DinD requires privileged mode, evaluate it as a high-privilege exception. Isolate the runner from other workloads and never treat a service container as an independent VM boundary.

## 13. A Socket Proxy Does Not Automatically Make a Daemon Safe

A proxy can sit between a job and the Docker API to restrict callable endpoints. This is useful only if the proxy genuinely parses the API, inspects requests, and blocks dangerous operations. A proxy that merely forwards TCP or hides a few CLI commands provides no reliable authorization.

If a proxy must be used:

- Enable only required APIs; deny all other endpoints by default.
- Authenticate callers by job identity, not solely by IP address.
- Inspect HTTP methods, API paths, request bodies, mounts, networks, and runtime flags.
- Block creation of privileged containers, host PID/network, `hostPath`, device access, and sensitive bind mounts.
- Disallow creating arbitrary containers that can reach sockets or other host resources.
- Restrict images, registries, volumes, and networks by policy.
- Audit requests and allow/deny decisions.
- Test for bypasses via alternate API versions, rarely used endpoints, or nested configuration fields.

Allowlisting subsets of the Docker API is error-prone because many endpoints produce equivalent effects. If you cannot prove the proxy blocks equivalent escalation paths, do not grant jobs control over the host daemon. Prefer purpose-built builders with narrower interfaces than the Docker Engine API.

## 14. Docker Socket over TCP and Protecting Remote Endpoints

The Docker daemon can be configured to listen over TCP. If the endpoint lacks TLS or proper authorization, any reachable machine can control the daemon. Never bind the Docker API to `0.0.0.0` or broad internal networks assuming a firewall will always protect it.

If a TCP endpoint is mandatory:

- Enable TLS with client authentication; manage and rotate certificates.
- Bind to private interfaces/networks; never expose publicly to the Internet.
- Enforce firewalls/security groups allowing only authorized builder clients.
- Use authorization plugins or gateways with policies by caller and API operation.
- Never share client certificates carrying administrative privileges across repositories/jobs.
- Limit credential lifetimes and monitor connections and API calls.
- Assess daemon identity and host daemon privilege scope.

TLS protects transport and authenticates peers; it does not constrain what an authenticated client can do. If a certificate represents full daemon admin rights, jobs can still cause wide impact. Authorization must be designed independently.

## 15. Do Not Confuse Read-Only Mounts with Read-Only APIs

Two distinct layers are often confused:

- Read-only mounts restrict filesystem operations on the mount point.
- Read-only API policies restrict which actions a client is permitted to invoke.

With a Unix socket, the client only needs to connect to the endpoint to send requests. Mounting the socket `:ro` does not create a read-only API allowlist. Similarly, setting the workspace read-only does not constrain the daemon if the job can still ask the daemon to spawn containers or mount other resources.

If Docker daemon visibility is needed, use dedicated read-only monitoring tools/APIs or export metrics/logs. Never grant an administrative socket hoping clients will only run `docker ps`.

## 16. Kubernetes: Privileged Containers and Mounting the Docker Socket via hostPath

On Kubernetes, `securityContext.privileged: true` grants broad permissions to containers. A Pod can also mount the node's runtime socket or Docker socket via `hostPath`. When that happens, the container can control the node runtime and impact other workloads depending on node runtime and settings.

Configurations to avoid for ordinary CI jobs:

- `privileged: true`.
- `hostPath` pointing to `/var/run/docker.sock`, the containerd socket, or node administrative directories.
- `hostPID`, `hostNetwork`, `hostIPC` without an approved justification.
- `allowPrivilegeEscalation: true` and broad capabilities.
- Service accounts with cluster admin or broad secret-reading permissions.

Example job Pod with restricted privileges:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ci-build
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  containers:
    - name: build
      image: build-tool@sha256:APPROVED_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        limits:
          cpu: "2"
          memory: 4Gi
```

This is a baseline configuration example; add a dedicated workspace volume, `NetworkPolicy`, Pod Security Admission, and appropriate node policies. If builds require a daemon, use a builder service or dedicated VM instead of mounting the node socket into the Pod.

## 17. Admission Policies to Block Dangerous Configurations

In a Kubernetes cluster, deploy admission policies inspecting Pods created by the runner controller. Policies should reject ordinary CI workloads containing privileged mode, sensitive `hostPath`, host namespaces, prohibited capabilities, or unapproved service accounts.

Control points:

- Only dedicated namespaces/node pools may run workloads with exceptions.
- Block `hostPath` to Docker/containerd sockets and sensitive system directories.
- Block privileged containers and administrative capabilities per baseline.
- Enforce non-root, no privilege escalation, and seccomp profiles where compatible.
- Allow only explicitly defined service accounts; disable token auto-mounting unless required.
- Restrict image registries and require digests over mutable tags for runner/build images.
- Audit policy violations and the user/automation creating the Pod.

Do not rely solely on reviewing YAML inside repositories. Admission controllers must enforce policies at the cluster layer, as jobs could modify manifests prior to submission or pick alternative templates.

## 18. Partitioning Runners by Trust Domain

If a task truly needs privileged mode or a Docker daemon, isolate it into a dedicated pool. Never run pull requests from forks on the same host as release or deploy jobs. Runner pools should have separate identities, networks, caches, images, and lifecycles.

| Pool | Workload | Policy |
|---|---|---|
| PR/untrusted | Lint, tests, and scans of proposed code | Non-privileged, no host socket, no release secrets, ephemeral runners |
| Protected build | Builds from merged, protected commits | Rootless builder or dedicated VM, protected cache, restricted artifact access |
| Container build | Image builds requiring a daemon or special kernel features | Dedicated builder/VM; never uses orchestrating runner's host socket |
| Release/signing | Signing and publishing artifacts | Dedicated runner, constrained signing identity, verified artifact digest/provenance |
| Deploy | Deploying into environments | Dedicated deploy runner/agent, short-lived credentials, approvals |
| Runner administration | Updating daemons, agents, and runner images | Platform admin team only; accepts no regular build jobs |

Runner labels provide no isolation if pools share hosts, daemons, sockets, or credentials. Verify the scheduler, label selection rights, and actual node configurations.

## 19. Managing Docker Daemon and Registry Credentials

Image-build jobs may need to authenticate to registries to pull base images or push outputs. Never store registry credentials inside builder images, shared Docker configs, or host home directories. Issue short-lived tokens per job scoped to exact repositories/actions.

Practices:

- Use workload identity/OIDC to obtain short-lived credentials when registries support it.
- Separate base-image pull permissions from release-image push permissions.
- Allow pushes only to the project's namespace/repository.
- Never pass tokens via command-line arguments or logs.
- Use temporary Docker credential helpers inside isolated workspaces rather than host helpers.
- Delete temporary configs and credentials post-job; destroy the runner if residue is possible.
- Never let untrusted jobs access daemon/builder or release registry credentials.

If a daemon needs credentials to pull images, supply them to the daemon/builder via managed mechanisms. Do not share the entire host `~/.docker/config.json` with jobs simply because the daemon needs authentication.

## 20. Inspecting Configurations and Effective Privileges

Reviewing workflow files or `docker run` commands is necessary but insufficient. The runtime may add mounts, capabilities, networks, or permissions from daemon configs, runner controllers, and hosts. Inspect actual state.

Verification checklist:

- Whether the container has `Privileged=true`.
- Effective capabilities, bounding set, and `NoNewPrivs`.
- Mounts, especially `/var/run/docker.sock`, containerd sockets, `/`, `/run`, home, and credential directories.
- PID/network/IPC namespaces and host namespace flags.
- Device mappings and device open rights.
- User, supplementary groups, and user namespace mapping.
- Seccomp profile and AppArmor/SELinux enforcement.
- Daemon identity, socket permissions, API listeners, and authorization plugins.
- Network routes from jobs to daemons, metadata, and management subnets.
- Runner pool, cache namespace, and co-located jobs sharing the host.

Use Docker or Kubernetes inspection tools to confirm container/Pod state without printing secrets or credential contents to logs. For sockets, verify both mounts and API reachability. Absence of a socket in a job's `docker inspect` does not prove the job cannot reach one via a proxy or TCP endpoint.

## 21. Defensive Testing in a Safe Environment

Create a canary job with no real secrets and no cloud/production permissions to verify policies. The goal is to prove jobs cannot control the host daemon or acquire privileged access.

Checks may include:

- Confirming `/var/run/docker.sock` and containerd sockets are not mounted into untrusted jobs.
- Confirming job users do not belong to groups with host socket access.
- Confirming remote Docker APIs are unreachable from job networks when disallowed.
- Confirming containers do not run privileged and capabilities are dropped per policy.
- Confirming `hostPath`, host namespaces, and device mappings do not appear outside allowlists.
- Confirming jobs cannot read host home directories, credential stores, or daemon config files.
- Confirming isolated builders share no caches/workspaces across trust domains.
- Confirming runners/VMs are destroyed or cleaned post-job.

Never try creating host-mounted containers or accessing real data on production runners to demonstrate risk. Use test environments, dummy identities, and canary resources. Record pass/fail results alongside runner image digest, runtime version, and policy version.

## 22. Responding When Privileged Mode or Host Socket Usage Is Detected

If an untrusted job ran privileged or could call the host Docker daemon, assume the runner may have been impacted. Stop the job and prevent the scheduler from assigning further work to the runner; identify other jobs that ran on the same host, daemon, or volumes during the relevant window.

Response procedure:

1. Record runner ID, host/VM ID, workflow, run ID, commit, and timestamps.
2. Quarantine the runner from the scheduler and network; never reuse the host for privileged jobs.
3. Determine actual privileged flags, socket mounts, daemon endpoints, users/groups, capabilities, and host mounts.
4. Inspect daemon events, runtime logs, container/volume/image changes, and host audits.
5. Assess credentials reachable by the runner or daemon; revoke/rotate if exposure is possible.
6. Inspect artifacts, caches, and images produced during the suspect window; quarantine as needed.
7. Rebuild the runner from a clean image or fresh VM, update policies, and remove unnecessary socket/privileged paths.
8. Run canary verification before reopening the pool.
9. Document root cause, blast radius, decisions, and preventive measures.

Do not simply delete the job's container and keep using the host. If the daemon had privileges to modify host filesystems or state, assess machine integrity and rebuild whenever cleanliness cannot be proven.

## 23. Checklist Before Running Jobs on Docker Runners

Before running pipelines on runners with Docker/container runtimes, confirm:

- [ ] Jobs do not use `privileged` without an approved exception.
- [ ] Host Docker/containerd sockets are not mounted into jobs processing untrusted code.
- [ ] Job users do not belong to the `docker` group or host runtime admin groups.
- [ ] No `hostPath`, host PID/network/IPC, or host devices outside allowlists are used.
- [ ] Containers run non-root, drop capabilities, and apply appropriate seccomp/LSM profiles.
- [ ] Root filesystems and workspaces are restricted; host credentials/home directories are not mounted.
- [ ] Image builds use rootless builders, remote builders, or dedicated VMs where appropriate.
- [ ] If DinD is used, the daemon resides inside a dedicated runner/VM and shares no host socket.
- [ ] Remote Docker APIs are protected with TLS, authentication, authorization, and network policies.
- [ ] Any socket proxy enforces API allowlists and blocks requests equivalent to host privileges.
- [ ] Registry credentials are short-lived, pull/push rights are separated, and none reside in images.
- [ ] Runner pools are partitioned by trust level and sensitive runners are ephemeral.
- [ ] Admission policies block privileged Pods or unapproved `hostPath` mounts.
- [ ] Effective privileges are checked via inspection and canary jobs.
- [ ] Runbooks exist to isolate runners, revoke credentials, and rebuild hosts upon abuse detection.

## 24. Guiding Principles

Never grant `privileged` or the host Docker socket to a job merely because it needs to build containers. Privileged mode expands numerous kernel and device rights; the Docker socket grants control over a daemon typically holding host administrative privileges. Mounting the socket read-only does not make the Docker API read-only, nor does adding a user to the `docker` group establish a safe boundary.

Prefer rootless builders, host-daemonless BuildKit/Buildah, authorized remote builders, or ephemeral VMs dedicated to builds. If DinD or special privileges are required, isolate the runner from other workloads, constrain networking/credentials/caches, destroy the environment post-job, and require exception approval. Verify effective runtime privileges, block untrusted jobs from reaching daemons, and maintain runner isolation/rebuild workflows upon abuse detection. This keeps build workflows flexible while safeguarding runner hosts and high-privilege release stages.
