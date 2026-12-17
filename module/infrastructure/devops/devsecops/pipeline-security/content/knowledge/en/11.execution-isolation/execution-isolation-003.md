# Reducing Root Privileges, Capabilities, and Device Access

CI/CD runners routinely compile code, install dependencies, run tests, and package artifacts. These tasks may require writing files, spawning child processes, or invoking compilers, yet rarely require full administrative control over the host machine. If a job runs as `root`, receives broad Linux capabilities, or sees host devices, a bug in a script or dependency can become a path to compromise the runner, read other jobs' data, or affect the kernel and hardware.

The design principle is to grant the right privileges for the right task: run processes with an unprivileged UID/GID; drop default capabilities and add back only what is genuinely required; restrict syscalls with seccomp and AppArmor/SELinux policies; expose devices strictly via allowlist; and separate jobs needing special privileges from jobs handling untrusted code. A container does not establish a safe boundary on its own if it still runs privileged, uses host namespaces, or has runtime control rights.

## 1. Determining What Privileges a Job Actually Needs

Before choosing a runner configuration, profile the job's operations. A lint job typically only needs to read source code and write temporary files. A build job may require compilers, linkers, and a dedicated cache. Some integration tests need to open network ports within the job's namespace. Only a small subset of specialized tasks need access to devices such as KVM, GPUs, or USB.

Do not infer a need for privileges simply because a tool fails when running non-root. Errors may stem from wrong workspace ownership, an unwritable cache directory, restricted network ports, or operations relying on unsuitable host setups. Identify the exact syscall, file, socket, capability, or device causing the error and grant the narrowest necessary permission.

| Job Type | Typically Needed Privileges | Privileges to Avoid by Default |
|---|---|---|
| Lint, unit test, static analysis | Read source, run processes, write workspace and dedicated `/tmp` | Root, host mounts, devices, Docker socket |
| Application build | Compiler, linker, write dedicated output/cache, fetch dependencies via allowlist | `--privileged`, `CAP_SYS_ADMIN`, host network |
| Container image build | Isolated builder, scoped artifact/registry write access | Controlling the host Docker daemon from untrusted jobs |
| Integration test | Isolated network namespace, restricted test ports and services | `CAP_NET_ADMIN` or host network unless genuinely required |
| Hardware testing | Specific approved device and dedicated runner | Access to all of `/dev`, block devices, or host admin devices |
| Signing and release | Signing identity or short-lived credentials for the exact artifact | Private keys readable from workspace or root on shared runners |

Evaluate per job and per step where the platform supports it. A workflow may contain an untrusted test step and a high-privilege release step; they must not share the same execution environment or OS privileges.

## 2. Why Running Containers as Root Increases Risk

Inside a container, UID `0` is commonly referred to as root. If the container uses a separate user namespace, internal root UID can be mapped to an unprivileged UID on the host. Without user namespaces or appropriate mapping, root inside the container can wield significant power over host resources granted to the container. Even with user namespaces, processes still share the kernel with the host in standard container models.

Root inside a container can increase the likelihood of:

- Changing file permissions or ownership inside mounted volumes.
- Creating special files or altering configurations within accessible filesystem paths.
- Using capabilities to perform system operations that ordinary processes are barred from.
- Affecting other processes or namespaces if container settings widen permissions.
- Exploiting kernel or runtime bugs across a larger attack surface.
- Contaminating shared caches, workspaces, or intermediate artifacts.

Running non-root does not replace isolation. A standard UID process can still read any file permitted by filesystem rights, send data over permitted networks, or exploit application flaws. Therefore, combine non-root with isolated filesystems, minimal mount rights, restricted network egress, seccomp, LSMs, and ephemeral runners.

## 3. Running with an Unprivileged UID/GID

Assign a dedicated UID/GID to job processes. This user should only have permissions to read checked-out source, write to the job's workspace, use temporary directories, and run approved toolchains. Never add this user to host admin groups or groups granting access to the Docker socket, block devices, debug devices, or runner agent credentials.

Recommended practices:

- Create a dedicated job user; do not use admin accounts or the runner agent account.
- Grant ownership/write permissions only for that job's workspace and cache.
- Keep system directories, host configurations, and credential directories read-only or unmounted from the job.
- Do not allow jobs to switch UID/GID or escalate privileges via setuid binaries unless needed.
- Check supplementary groups; an unprivileged UID belonging to `docker`, `disk`, or device groups can still hold excessive power.
- Provision a fresh workspace per job and purge data according to the runner lifecycle.

Example process identity check:

```sh
id
id -u
id -g
```

Inside a container or VM, output must match the expected user. Do not just look at the `USER` directive in a Dockerfile: the runtime may override it via `--user`, Kubernetes `runAsUser`, or other runner configurations. Verify the actual identity at job runtime.

## 4. User Namespaces and Rootless Containers

User namespaces allow mapping UIDs/GIDs inside a namespace to different UIDs/GIDs on the host. Root inside a user namespace can administer resources belonging to that namespace without holding corresponding root privileges on the host. This reduces the impact of certain actions, but does not turn a container into a VM and does not eliminate shared-kernel risks.

Rootless container runtimes run the daemon or containers under an unprivileged user account, avoiding the need for a root-privileged daemon on the host. Rootless mode reduces consequences if a job controls the runtime, yet still requires governing filesystems, networking, cgroups, devices, and host user rights. Support for devices, networking, or certain kernel features may be limited depending on OS and configuration.

When applying:

- Enable user namespace remapping or rootless mode per runtime guidance.
- Verify UID/GID mappings and permissions on bind mounts; avoid creating workspaces where the job user can write to unintended host areas.
- Never grant the runner user access to another rootful daemon socket.
- Verify whether the runtime falls back to privileged mode when rootless configuration fails.
- Use ephemeral runners/VMs for untrusted code and patch the kernel/runtime regularly.

Rootless mode is a privilege-reduction layer. If a job needs hardware devices or kernel operations, evaluate device provisioning and its impact separately rather than enabling privileged mode to bypass limitations.

## 5. What Are Linux Capabilities?

Linux capabilities split traditional root administrative powers into finer-grained privileges. Instead of granting all root powers, the runtime can grant a specific set of capabilities to a process. For example, `CAP_NET_BIND_SERVICE` allows binding privileged ports; `CAP_CHOWN` allows changing file ownership; `CAP_NET_RAW` relates to raw sockets.

Capabilities are not arbitrary application permissions. They are kernel mechanisms that interact with user namespaces, file capabilities, bounding sets, ambient sets, and other execution controls. A capability appearing in a container config does not mean it always works across every namespace or kernel. Verify effective process privileges at runtime.

Privilege groups requiring attention:

| Capability | General Impact | Handling in CI Jobs |
|---|---|---|
| `CAP_SYS_ADMIN` | Covers numerous namespace, mount, and system admin operations | Avoid granting; usually indicates a configuration needing redesign |
| `CAP_SYS_MODULE` | Load/unload kernel modules | Do not grant to standard build/test jobs |
| `CAP_SYS_RAWIO` | Certain raw I/O operations on devices | Do not grant to untrusted code |
| `CAP_SYS_PTRACE` | Debug/trace processes beyond standard scope | Do not grant unless the job has an approved debugging need |
| `CAP_NET_ADMIN` | Modify network configurations within permitted namespaces | Grant only to specialized, isolated network jobs |
| `CAP_NET_RAW` | Create raw/packet sockets within permitted scope | Disable unless ping or corresponding diagnostic tools are needed |
| `CAP_MKNOD` | Create device nodes under kernel-permitted conditions | Usually unneeded; do not use to bypass device policies |
| `CAP_DAC_OVERRIDE` / `CAP_DAC_READ_SEARCH` | Bypass certain file permission checks | Do not grant to standard jobs |
| `CAP_SETUID` / `CAP_SETGID` | Change process UID/GID | Prevent jobs from arbitrarily switching identities |
| `CAP_SYS_CHROOT` | Change process root directory | Do not grant unless the runtime/tool has been evaluated |

This list does not cover every capability. Consult kernel and runtime documentation for the version in use, and also inspect file capabilities on binaries and privileges inherited from host configurations.

## 6. Drop Default Capabilities and Add Only What Is Required

An easily reviewable configuration pattern is dropping all capabilities and adding back only those proven necessary. This reduces the risk of an image or runtime inheriting broader default privileges than the job requires.

Docker example:

```sh
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --pids-limit 256 \
  --memory 4g \
  --cpus 2 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=512m \
  --mount type=bind,src="$JOB_WORKSPACE",dst=/workspace,rw \
  ci-job@sha256:APPROVED_DIGEST
```

This pattern runs non-root, drops capabilities, blocks privilege escalation through certain execution mechanisms, uses a read-only root filesystem, and limits resources. Ensure `$JOB_WORKSPACE` is a job-specific directory, the image is pinned by digest, and network/device paths are governed at runtime. `no-new-privileges` does not revoke existing privileges; it prevents processes from gaining new privileges via mechanisms such as setuid or file capabilities.

If a tool truly needs a capability, add only that specific capability and record the justification, owner, job scope, and review date. Never enable a broad set of capabilities simply to get a legacy image working. If the tool requires deep administrative powers, consider running it inside a dedicated VM/builder.

## 7. Do Not Use Privileged Mode to Fix Build Errors

Docker's `--privileged` or Kubernetes' `privileged: true` severely weakens protective boundaries. Depending on the runtime, this mode can grant nearly all capabilities, expose devices, and relax default constraints. It effectively turns a job container into a process capable of deep impact on the host.

Do not use privileged mode for linting, unit tests, application builds, or standard dependency scans. When a tool demands privileged mode, ask:

1. Which exact syscall, capability, mount, or device does it require?
2. Can it be replaced with rootless mode, user namespaces, a narrow API, or a remote builder?
3. Can it run inside a separate ephemeral VM rather than a shared-kernel container?
4. Can the privileged task be separated from jobs running pull request code?
5. Are those privileges time-bounded and revoked after the job?

If privileged mode is unavoidable, use it only on dedicated, ephemeral runners that never process untrusted code, do not share hosts with other jobs, and have restricted networking/identities. Exceptions must be approved by platform and security owners per organizational policy.

## 8. Restricting Syscalls with Seccomp and LSM Policies

Capabilities control certain kernel privileges; seccomp restricts syscalls a process may invoke. AppArmor and SELinux add mandatory access controls over files, processes, sockets, and other resources. These layers serve distinct goals and should be combined.

- **Seccomp:** reduces syscall surface by allowing required syscalls and denying or logging others. Prefer runtime-maintained default profiles or profiles tested for the workload.
- **AppArmor:** restricts process behavior via profiles, such as file paths, execution rights, and resource access.
- **SELinux:** applies labels and policies to constrain interactions between processes, files, ports, and system objects.
- **no-new-privileges:** prevents processes from acquiring additional privileges through certain escalation paths on file execution.

Never disable seccomp, AppArmor, or SELinux host-wide just because a test fails. If adjustments are needed, identify the exact syscall or permission, tighten/update the profile narrowly, and re-test. Overly broad profiles or running long-term in permissive mode nullifies enforcement.

## 9. Distinguishing Device Access from Device Node Creation

Linux exposes many devices as files under `/dev`. There are two separate concerns:

- **Is the device node present and mounted into the job environment?**
- **Does the process have permission to open and interact with that device node?**

Merely creating a node via `mknod` does not necessarily grant device access. The kernel and runtime may also check access permissions, device cgroups, or equivalent filtering mechanisms. Conversely, if a host device is passed into the container and policy allows access, a process can invoke `ioctl` or communicate with drivers, expanding the attack surface beyond regular filesystems.

Never mount the entire host `/dev` into a job. Provision a specific device list with required read/write modes and only inside dedicated runner pools. Never expose a device merely because it exists on the host or a default image expects it.

## 10. Device Types Requiring Control

Devices commonly seen on runners include:

| Device/Group | Typical Purpose | Risks and Policy |
|---|---|---|
| `/dev/null`, `/dev/zero`, `/dev/random`, `/dev/urandom` | Basic I/O, null or random data sources | Provide standard devices required by the runtime; do not generalize to all of `/dev` |
| `/dev/tty`, pseudo-terminal | Terminal interaction | Provide only the container/job's own TTY; avoid host terminal access |
| `/dev/kvm` | VM acceleration or virtualization tests | Grant only to jobs needing VMs, on dedicated runners with restricted permissions |
| `/dev/dri/renderD*`, `/dev/nvidia*` | GPU compute or rendering | Grant only allocated GPUs, restrict device and group; no driver admin rights |
| `/dev/fuse` | Userspace filesystems | Grant only to tasks needing FUSE; evaluate additional capabilities and profiles |
| `/dev/bus/usb/*` | Testing or flashing USB devices | Restrict exact device/port, use dedicated physical runner, control reset |
| Block devices like `/dev/sd*`, `/dev/nvme*` | Disk or volume access | Never grant to ordinary build jobs; can read/write host or other volumes |
| Debug/kernel devices like `/dev/mem`, `/dev/kmsg` | Privileged system diagnostics | Never grant to untrusted jobs; can disclose or alter host state |

The list above is illustrative. Device names and allocation vary by kernel, driver, runtime, and platform. Check major/minor numbers, file permissions, owning groups, and device controller policies rather than relying solely on display names.

## 11. Device Cgroups and Device Allowlists

Container runtimes can use device controllers to restrict which devices a container may open. On cgroup v1, the device controller enforces rules by device type, major/minor number, and `r`, `w`, `m` permissions. On cgroup v2, device control is typically implemented via BPF programs attached to cgroups rather than a simple v1 controller file.

Use runtime/orchestrator-supported configurations to declare allowlists. Never modify host cgroups from inside a job. When granting devices, restrict:

- Device type and major/minor or platform-supported identifiers.
- Read, write, and node-creation permissions; grant only what is needed.
- The device node path exposed inside the container.
- Owning group and node mode inside the job environment.
- Grant duration and which jobs/runners may receive the device.

Device cgroups do not replace DAC permissions, namespaces, seccomp, or LSMs. Opening a device may also depend on drivers and ioctls. A container that sees a node without open rights will fail; a container with open rights still needs constraints on operations the driver allows.

## 12. Allocating GPUs, KVM, and Specialized Devices per Job

Some pipelines need real hardware for performance testing, accelerated compilation, firmware validation, or running VMs. These jobs should be placed in a dedicated runner pool with device scheduling and restricted privileges.

For GPUs:

- Use platform-supported device plugins or GPU allocation mechanisms.
- Allocate only the required GPU count and type; do not arbitrarily mount all of `/dev` or host drivers.
- Restrict group permissions and device nodes; do not grant `CAP_SYS_ADMIN` for GPU access if the driver/runtime does not require it and it has not been evaluated.
- Keep GPU jobs separated from untrusted pull request jobs.
- Scrub memory, workspaces, and device state post-job as supported by the platform.

For KVM or USB, allocate only the specific device on dedicated runners. Jobs running nested VMs or flashing firmware can affect kernel interfaces, physical hardware, and machine data. Use ephemeral runners or reset devices between jobs; never reuse a device exposed to untrusted code without reliable sanitization.

## 13. Docker Example Granting a Restricted Device

If a job genuinely requires KVM, the runtime can pass the specific device node rather than enabling privileged mode:

```sh
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --device=/dev/kvm:/dev/kvm:rw \
  --pids-limit 256 \
  --memory 8g \
  --mount type=bind,src="$JOB_WORKSPACE",dst=/workspace,rw \
  vm-test@sha256:APPROVED_DIGEST
```

This example only illustrates passing a specific device. It does not imply every runner should provide `/dev/kvm`; the host must have KVM, the container user needs matching permissions, and the runtime must enforce device access policies. Verify ioctl rights, kernel, runner pool, and cleanup procedures. If the job does not need KVM, omit `--device` entirely.

## 14. Kubernetes SecurityContext and Device Example

For standard jobs, Pods should run non-root, disallow privilege escalation, drop capabilities, enable seccomp, and avoid `hostPath`. Example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ci-build-job
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  containers:
    - name: build
      image: build-image@sha256:APPROVED_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: "1"
          memory: 1Gi
        limits:
          cpu: "2"
          memory: 4Gi
```

Kubernetes has no generic `devices` field in the Pod spec to arbitrarily map arbitrary host devices. For hardware such as GPUs, use device plugins or runtime-supported device allocation; declare resource limits matching plugin-provided resources. Never use `hostPath: /dev` or `privileged: true` as a substitute for device allocation. If a workload needs specialized hardware, place it in a separate namespace/node pool and apply admission policies so only approved workloads can request it.

Fields in the example must be verified against the Kubernetes version, admission controllers, and cluster configuration. `runAsNonRoot` requires an image with an appropriate user; writable workspaces must be mounted separately with proper ownership. Pod security contexts do not replace node hardening or runtime device policies.

## 15. Building Container Images Without Host Root Privileges

Image building is a common reason jobs get granted the Docker socket or privileged mode. This can hand host control over to pipeline code. Consider builders designed for rootless execution or remote build services with separate boundaries.

Options to evaluate:

- **Rootless BuildKit/Buildah:** runs the builder under an unprivileged user with appropriate filesystem, network, and cache constraints.
- **Isolated remote builder:** the job sends source or build context to an ephemeral builder without receiving control over the runner daemon.
- **Dedicated VM builder:** each build runs in an ephemeral VM with dedicated permissions and networking.
- **Managed build service:** uses a service with controlled identity, provenance, cache, and access rights.

Regardless of choice, the builder still executes Dockerfiles or build scripts that may be repository-controlled. Treat build definitions as code requiring review; restrict secrets, egress, and registry access; never share caches that untrusted jobs can poison; and bind outputs to commits, workflows, and digests.

Never use `CAP_SYS_ADMIN` or privileged mode solely because a builder fails under current constraints. Identify the exact kernel feature the builder requires and choose a matching runner/VM. If a high-privilege builder is necessary, never run builds from forks or untrusted pull requests on the same host.

## 16. Separating Special Privileges from Untrusted Jobs

If a process genuinely needs root, capabilities, or devices, isolate it into a separate job with strict trigger conditions. Pull request validation jobs produce only reports; privileged jobs run after code has been reviewed, commits land on protected branches, and required gates pass.

A pipeline can be split as follows:

```text
Untrusted validation job
  - ephemeral runner
  - non-root, cap-drop ALL
  - no host devices, no host socket, no production secret
  - limited network egress

Protected build job
  - verified commit from protected ref
  - isolated builder and per-job workspace
  - only required build permissions

Hardware integration job (when required)
  - dedicated device runner pool
  - explicit device allocation and time limit
  - no shared state with untrusted PR jobs
  - reset/cleanup device after execution

Release/deploy job
  - separate identity and runner boundary
  - verified artifact digest and provenance
  - approval and environment-scoped permission
```

Do not pass writable workspaces from untrusted jobs into privileged jobs and directly execute scripts within them. Transfer artifacts through a controlled store, verify digests/provenance, and consume only approved files. Privileged jobs must freshly check out trusted commits or pull verified immutable artifacts.

## 17. Checking Effective Container and Device Privileges

Reading YAML configurations or Docker commands only reflects intent. The runtime may add privileges from images, daemons, admission controllers, device plugins, or host configurations. Inspect the actual runtime state inside jobs and on administered runners.

Inside a container, non-sensitive diagnostics can be checked:

```sh
id
grep -E '^(CapInh|CapPrm|CapEff|CapBnd|NoNewPrivs|Seccomp):' /proc/self/status
find /dev -maxdepth 1 -type c -o -type b
```

The `Cap*` fields represent capability sets as bitmasks; decode them with appropriate tooling to determine specific privileges. `NoNewPrivs` indicates the status of the no-new-privileges flag, and `Seccomp` indicates basic seccomp state without proving the profile matches desired contents. The `/dev` listing shows visible nodes, not whether nodes can be opened or which operations are permitted.

On the administrative side, inspect container/pod configurations, mounts, user namespaces, capabilities, seccomp profiles, LSMs, device rules, supplementary groups, and runner pools. Use unprivileged canary tests to verify jobs cannot open devices or access host resources outside the allowlist. Never attempt to read or write sensitive devices on production hosts to prove policy enforcement.

## 18. Common Misconfigurations

| Mistake | Impact | Remediation |
|---|---|---|
| Running all jobs as root | Build code holds broad filesystem rights and kernel surface | Use dedicated UID/GID and minimal workspace permissions |
| Adding `--privileged` to fix errors | Expands capabilities, devices, and host rights | Identify specific capabilities/devices or move to dedicated builder/VM |
| Dropping root while keeping `docker` group | Job can still control a high-privilege daemon | Remove socket access and use an isolated builder |
| Dropping capabilities while mounting host `/dev` | Job still sees numerous devices and may be permitted by runtime to open them | Never mount all of `/dev`; use a device allowlist |
| Granting `CAP_SYS_ADMIN` for convenience | Sharply expands system and namespace manipulation power | Avoid this capability; analyze needed operations and VM-isolate if needed |
| Hiding device nodes without cgroup controls | Alternate paths or newly created nodes can break assumptions | Combine mounts, DAC, device controllers, and runtime checks |
| Using hostPath or host namespaces in Pods | Breaks the boundary between job and node | Prohibit via admission policy for standard workloads |
| Sharing device-equipped runners between PRs and releases | Untrusted code can reach devices or leftover state | Split pools, use ephemeral runners, and reset devices |
| Using build images with unnecessary setuid or file capabilities | Can create privilege escalation paths inside containers | Scan images, strip unneeded binaries, and enable no-new-privileges |

## 19. Handling Jobs That Need Elevated Privileges

When a job cannot run under default constraints, do not directly expand privileges on shared runners. Record the requirement, identify needed resources, and assess impact. If legitimate, create a dedicated runner pool or profile with an owner, trigger conditions, and review expiration.

Exception records should specify:

- Permitted repositories, workflows, and job types.
- Exact UID/GID, capabilities, syscalls, mounts, or devices required.
- Technical justification and evidence that no lower-privilege alternative exists.
- Permitted runner pool, network, identity, and secrets.
- Guarantees preventing external pull request code from running on that pool.
- Expiration date, approver, and review schedule.
- Post-job checks: workspace, cache, device state, and credential cleanup.

If a job only needs operations in a test environment, prefer ephemeral VMs or dedicated test hardware. Do not grant elevated privileges uniformly across all jobs merely to avoid maintaining a separate pool.

## 20. Responding When Over-Privileged Containers/Jobs Are Detected

If an untrusted job is found running as root, privileged, with dangerous capabilities, or accessing host devices, assume those privileges may have been leveraged. Isolate the runner from the scheduler, identify co-located jobs on the host, and revoke potentially accessible credentials.

Response procedure:

1. Record runner ID, image digest, workflow/run ID, timestamp, and runtime configuration.
2. Prevent new jobs from running on the runner/pool; isolate the machine if host or kernel access is indicated.
3. Determine actual capabilities, mounts, namespaces, sockets, and devices granted.
4. Inspect kernel, runtime, cloud, registry, and target service logs for anomalous activity.
5. Identify artifacts/caches/workspaces that may have been altered or poisoned.
6. Revoke potentially exposed credentials; evaluate host identity and runner agent tokens.
7. Rebuild the runner from a clean image with least-privilege settings; do not merely patch in-place if host integrity is uncertain.
8. Re-test with a canary job and reopen the pool only once effective privileges match policy.

If the job accessed physical devices, assess device state and potential data residue. If writing to block devices, firmware, or shared hardware was possible, verify host and device integrity before returning them to the pool.

## 21. Root, Capabilities, and Device Hardening Checklist

Before putting a runner into service, verify:

- [ ] Jobs run with unprivileged UID/GID and belong to no host administrative groups.
- [ ] Workspaces, caches, and temporary directories are provisioned individually with correct ownership.
- [ ] User namespaces or rootless mode are used where appropriate and mappings are verified.
- [ ] Capabilities are dropped by default; additions require documented justification and owner.
- [ ] Privileged mode is not used for standard jobs.
- [ ] `no-new-privileges` is enabled when compatible with workloads.
- [ ] Seccomp and AppArmor/SELinux are enabled with tested profiles.
- [ ] Root filesystem is read-only where possible; only necessary writable regions are mounted.
- [ ] Host Docker/containerd sockets or admin sockets are never mounted into untrusted jobs.
- [ ] Full `/dev` is not mounted; device nodes are provisioned via allowlist and time limits.
- [ ] Device controllers, file permissions, owning groups, and mount policies are verified together.
- [ ] Jobs requiring GPUs/KVM/USB run in dedicated pools, never shared with untrusted PRs.
- [ ] Image builds use rootless builders, remote builders, or dedicated VMs instead of broad host rights.
- [ ] Untrusted jobs and privileged jobs never share workspaces, caches, or processes.
- [ ] Effective privileges are inspected at runtime with canary verification.
- [ ] Owners, auditing, and runbooks exist for handling out-of-policy privilege detections.

## 22. Guiding Principles

Start with an unprivileged UID/GID, drop all capabilities and add back only what is needed, keep the root filesystem read-only, and bound writable paths. Never use privileged mode or broad administrative capabilities to work around build errors. Seccomp along with AppArmor/SELinux narrow the kernel and filesystem attack surface; user namespaces/rootless mode reduce host privileges without replacing runner isolation.

Devices are part of the trust boundary. Do not mount all of `/dev` or host devices into jobs; allocate specific devices only to approved workflows via device controllers and proper file permissions. Separate hardware and privileged jobs from untrusted pull request code, verify effective runtime privileges, and destroy/reset environments upon completion. This approach limits the blast radius of compromised build code and safeguards runners, hosts, and the artifact supply chain.
