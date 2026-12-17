# Process, Container, and Virtual Machine Isolation Have Different Boundaries

In the `DEVSECOPS_PIPELINE_SECURITY` module, runners execute source code, workflows, actions, dependencies, and build tools before producing release artifacts. Code running in CI can come from pull requests, external packages, build scripts, or plugins that the team does not fully control. If multiple jobs or trust levels share the same execution environment, code from one job can attempt to read data, consume resources, or impact other jobs. Therefore, execution isolation is a critical security boundary in the pipeline.

Three common mechanisms are **process isolation**, **containers**, and **virtual machines (VMs)**. They have different overhead and protection levels. Processes generally share the host kernel and system space; containers add namespaces, cgroups, and kernel control mechanisms while still sharing the host kernel; VMs have their own guest kernel and hardware virtualization boundary, making them generally more suitable when isolating workloads with different trust levels. No mechanism automatically guarantees security if the runner still grants overly broad secrets, mounts sensitive resources, or allows unnecessary network access.

## 1. Why Does a Pipeline Need Execution Isolation?

A CI job can execute many kinds of code: scripts in a repository, tests written by contributors, package lifecycle hooks, external actions/plugins, compiler extensions, container entrypoints, or deployment tools. This code can read whatever the executing process is permitted to read, spawn child processes, open network connections, and write data to locations the running account has access to.

If workloads of different trust levels share an environment, a compromised job can:

- Read configuration files, tokens, or credentials left over from a previous job.
- Read environment variables or secret files granted to another process if operating system permissions allow.
- Modify the workspace, cache, executables, or tools used by subsequent jobs.
- Exfiltrate data outward through the runner's network egress.
- Spawn background processes, consume CPU/memory, or exhaust the runner's resources.
- Access container runtime sockets or administrative services on the host.
- Attempt to escape the sandbox/container to affect the host and other workloads.
- Tamper with artifacts, reports, or build evidence before upload.

For example, a pull request from a fork may contain a malicious test script. If the script runs under the same OS account as the agent or a release job, it may attempt to read the shared workspace or credentials left behind by the release job. If the job runs inside a container but has the host Docker socket mounted, code inside the container can instruct the runtime to create another container with very high privileges. If the job runs in an isolated VM, the risk of reading the host filesystem drops significantly, but credentials, network, artifacts, and the hypervisor still must be controlled.

The goal of isolation is to restrict the **scope of visibility**, **scope of modification**, and **blast radius** of running code. A solid boundary ensures a job only sees necessary data, can only write to designated areas, and only accesses services appropriate for its task.

## 2. The Three Isolation Layers and Protection Foundations

### Process Isolation

Process isolation relies on operating system permission mechanisms to separate processes. Each process can run under its own user/group, with permissions for files, signals, IPC, and networking enforced by policy. Mechanisms such as UID/GID, file permissions, process namespaces, cgroups, job objects, or sandbox policies can increase the level of isolation.

However, processes on the same host still share the kernel. If they run under the same account or with the same access rights, one process may read files or send signals to another process depending on configuration. A process with administrative privileges can bypass most restrictions placed on ordinary processes. Kernel vulnerabilities can also affect every process on the machine.

Process isolation is suitable for separating trusted components within the same job or limiting resources per process, but it is typically insufficient as the primary boundary between untrusted pull request code and release jobs holding secrets.

### Container Isolation

Containers typically use Linux namespaces to separate views of processes, networking, mounts, IPC, hostnames, and users; cgroups to limit resources; and mechanisms such as capabilities, seccomp, AppArmor, or SELinux to restrict behavior. Containers package applications and dependencies, making build environments consistent and reproducible.

Containers do not have an independent kernel in the way a VM has a guest kernel. Containers on the same host still share the host kernel. Kernel vulnerabilities, runtime misconfigurations, overly broad capabilities, sensitive mounts, or exposed administrative sockets can weaken the container boundary.

Containers can serve as a useful isolation layer when tightly configured, but default containers should not be treated as a sufficiently strong sandbox for completely untrusted code on a host that holds production credentials.

### Virtual Machine Isolation

VMs provide virtual hardware and a dedicated guest kernel. Processes inside the guest interact with the guest kernel; the hypervisor manages resources and the boundary between guest and host. This adds another layer of separation compared to containers that share a kernel.

VMs are typically suitable when running untrusted code, when multiple workloads from different tenants share infrastructure, or when a clean host is required for every job. Even so, VMs still carry risks from the hypervisor, virtual devices, shared folders, clipboard, management agents, network bridges, base images, and host configuration. A VM does not automatically prevent secret leakage if secrets are passed into the guest and code inside the guest can read them.

### Comparison Table

| Criterion | Process | Container | VM |
|---|---|---|---|
| Kernel | Shares host kernel | Shares host kernel | Has dedicated guest kernel |
| Primary boundary | User, permissions, namespaces/sandbox | Namespaces, cgroups, capabilities, and kernel policies | Hypervisor and virtualized hardware |
| Untrusted code isolation capability | Low to medium depending on sandbox | Medium; depends on configuration and kernel | Generally stronger than the other two approaches |
| Startup | Fast | Fast | Slower, though microVMs can reduce startup time |
| Resource overhead | Low | Low to medium | Higher in many cases |
| Environment consistency | Depends on host | Good via image | Good via VM image/snapshot |
| Boundary escape risks | Kernel vulnerabilities or user/process misconfiguration | Kernel, runtime, capabilities, mounts, sockets | Hypervisor, device emulation, agents, and shared channels |
| Best suited for | Separating trusted processes, resource limits | Controlled builds/tests, packaging toolchains | Untrusted PRs, multi-tenant workloads, high-risk jobs |

Actual protection depends on configuration. A VM with a writable shared folder and broad credentials can create an obvious exfiltration path; a rootless container with least privilege can significantly reduce risk compared to a privileged container. Choose the isolation layer according to your threat model and control all ingress/egress channels.

## 3. Modeling Runner Trust Boundaries

Before choosing a mechanism, determine who controls the code, data, and execution machine. Workloads can be divided into the following levels:

| Trust Level | Example Workloads | Isolation Requirements |
|---|---|---|
| Untrusted | Pull requests from forks, contributor-supplied scripts, unvetted packages | Ephemeral runner/VM, no secrets, no access to sensitive internal networks |
| Controlled internal | Reviewed pull requests, tests on internal branches | Container or VM based on risk; read permissions; isolated cache |
| Trusted build | Builds from commits merged into protected branches | Clean runner, controlled toolchain, least privilege, digest-pinned artifacts |
| Release | Publishing packages/images, signing artifacts, generating provenance | Dedicated runner/VM, short-lived identity, narrow write permissions, auditing |
| Deployment | Deploying to staging/production | Dedicated runner, environment-scoped role, approvals, and network allowlist |

A job should not be promoted to a higher trust level simply because the person who triggered it holds a valid account. Pull request contents may still be controlled by someone else; dependencies may still be compromised; actions may still contain malicious code. Classify by the origin and verification state of the content, not solely by the actor.

High-level diagram:

```mermaid
flowchart TD
    A[Pull request / untrusted data] --> B[Ephemeral runner or VM]
    B --> C[Build and test with low privilege]
    C --> D[Untrusted artifact/report]
    D --> E[Verify run ID, commit, and digest]
    E --> F[Trusted job on dedicated runner]
    F --> G[Security gate and provenance]
    G --> H[Publish or sign with short-lived credentials]
    H --> I[Deploy job with isolated environment and approvals]
```

Artifacts crossing a boundary also remain untrusted data until verified. Do not execute scripts or binaries from a PR job's artifact inside a high-privilege job merely because the prior job reported success. Verify repository, run ID, commit SHA, digest, format, and policy before use.

## 4. Process Isolation: Restricting Privileges Within the Same OS

Process isolation is most effective when each process runs under a dedicated identity and receives only necessary permissions. On Linux, this can use separate users/groups, file permissions, namespaces, cgroups, seccomp, and LSM policies. On Windows, it can use dedicated service accounts, job objects, restricted tokens, AppContainer, or appropriate sandboxing mechanisms.

Baseline measures:

- Do not run the entire runner agent and all build scripts under `root`/`Administrator`.
- Create dedicated users for workloads and restrict read access to other workspaces, credential stores, and system directories.
- Use a separate temporary directory per job; set strict permissions and delete it upon completion.
- Limit CPU, memory, process count, file descriptors, and execution time.
- Restrict signals/IPC between processes not belonging to the same workload.
- Do not let child processes inherit unnecessary secrets via the environment.
- Restrict access to sockets, devices, and administrative services.
- Disable shell tracing and debug output in sections that handle credentials.

Do not run untrusted processes under the same UID as the runner agent or processes holding credentials. If they share a UID, some operating systems allow reading `/proc` or accessing resources of processes owned by the same user depending on configuration. Verify actual effective permissions rather than assuming a process is a security boundary simply because it has its own PID.

Process isolation also has limits when build tools need to execute arbitrary code. A script running under a separate user can still exploit kernel vulnerabilities or access networks permitted by the host. If the threat model includes code actively trying to escape the sandbox, use containers/VMs or ephemeral runners on dedicated hosts.

## 5. Container Isolation: Secure Default Configuration

Containers are well-suited for packaging toolchains and separating filesystem/process/network views at the kernel level. When running code that is not fully trusted, container configurations should reduce default privileges.

Key controls:

1. **Unprivileged user:** run with a dedicated UID/GID; prefer rootless runtimes or user namespace mapping when available.
2. **Minimal capabilities:** drop unnecessary Linux capabilities; avoid `--privileged`.
3. **Read-only root filesystem:** open only necessary temporary writable areas, such as `/tmp` or a dedicated output directory.
4. **No new privileges:** prevent processes from gaining additional privileges via setuid/file capabilities where appropriate.
5. **Seccomp and LSM:** apply seccomp, AppArmor, or SELinux profiles to restrict syscalls and resource access.
6. **Resource limits:** cap CPU, memory, PIDs, I/O, and execution time.
7. **Network policy:** disable networking if unneeded; if needed, allow only approved endpoints.
8. **Minimal mounts:** do not mount host root, Docker/container sockets, home directories, or credential stores.
9. **Trusted images:** pin digests, scan for vulnerabilities, manage SBOMs, and update base images.
10. **Cleanup:** remove temporary containers, volumes, and networks after the job; leave no residual state.

Example of running a build container with restricted privileges on a Docker-compatible runtime:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=256 \
  --memory=2g \
  --cpus=2 \
  --network=none \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=256m \
  --mount type=bind,src="$PWD/source",dst=/workspace,readonly \
  --mount type=bind,src="$PWD/output",dst=/output \
  registry.example.com/ci-builder@sha256:APPROVED_IMAGE_DIGEST \
  /opt/ci/build.sh
```

This is an illustrative configuration example; adjust UID/GID, paths, runtime, and write permissions according to actual tooling. The image digest is a placeholder. `--network=none` is only suitable when the build does not need to download dependencies or dependencies are pre-staged. If networking is needed, use network policies/egress proxies to allow only required registries. The source directory is mounted read-only, while output is a dedicated writable area. Do not mount the Docker socket or sensitive host directories into the container.

Defensive flags do not replace host evaluation. If the container runtime runs privileged, user namespaces are disabled, the host kernel is outdated, or the container is granted an administrative socket, the isolation benefit drops sharply. For completely untrusted code, consider running containers inside an ephemeral VM to reduce risk to a shared host.

## 6. VM Isolation: Separating Kernel and Execution Host

VMs provide a dedicated guest kernel, ensuring one job does not directly share a kernel with other jobs on the same hypervisor. This is an appropriate choice for runners accepting code from untrusted sources, multi-tenant workloads, or jobs requiring toolchains with dedicated system privileges.

A secure VM runner requires:

- Creation from a vetted image with clear version/digest and provenance.
- A dedicated instance identity and credentials issued only for the job's duration.
- No shared folders or host mounts with broad write permissions.
- No shared clipboard, USB passthrough, or unnecessary virtual devices.
- Restricted network interfaces and routes; no path into production networks unless needed.
- Disabling or restricting unnecessary guest agents/management channels.
- Restricting permissions on the hypervisor control plane and who can create/modify VMs.
- Destroying the VM and temporary disks after the job; handling snapshots per data policy.
- Recording the VM image, instance ID, job ID, source revision, and artifact digest.

Ephemeral VMs help reduce residual risks between jobs. Each job starts from a clean image, receives short-lived credentials, and is destroyed upon completion. If caching is needed, store caches in a separate service with namespaces and access controls; do not reuse old VM disks as shared caches across workloads of different trust levels.

VMs also have limitations. The hypervisor and host kernel remain part of the trusted computing base; virtualization vulnerabilities or device misconfigurations can create escape paths. Snapshots may contain sensitive data; shared networks and metadata services remain access channels. Patch the hypervisor, protect the control plane, and govern images just like other pipeline components.

## 7. Comparing Choices by CI/CD Workload

No single isolation type fits every job. Choose based on code trust level, permissions the job requires, and the impact if the boundary is breached.

| Workload | Typical Suitable Choice | Rationale and Conditions |
|---|---|---|
| Lint/test on controlled internal code | Dedicated process or container | Read permissions, no secrets; managed and cleaned runner |
| Pull request from fork | Ephemeral VM or microVM; container inside VM if needed | Untrusted code; no secrets and no internal network access |
| Complex dependency build | Container or VM | Requires reproducible environment; control package sources, cache, and network |
| Build with internal source read access | Container/VM depending on risk | Narrow read credentials; isolated workspace and cache |
| Publish artifact | Dedicated runner/VM or container in trusted VM | Has registry write access; vetted image/toolchain, short-lived OIDC |
| Sign artifact/provenance | Separate signing service or dedicated runner | Protects keys/identities; signs only verified digests |
| Deploy to production | Dedicated runner/VM or deployment controller | Production-impacting permissions; dedicated network, approvals, and auditing |

Process isolation may suffice when all processes belong to the same trust domain and do not handle hostile code. Containers are suitable when packaging and bounding workloads, provided kernel security and mounts are carefully configured. VMs should be prioritized when stronger boundaries are required between multi-tenant workloads or untrusted code.

## 8. Isolating by Job, Runner Pool, and Trust Level

A practical design pattern is to separate runner pools by workload type. Each pool has its own image, network permissions, identity, and cleanup policy.

```mermaid
flowchart TB
    A[CI control plane] --> B{Event type / trust level}
    B -->|Pull request from fork| C[Ephemeral VM pool]
    B -->|Protected branch build| D[Trusted build pool]
    B -->|Publish / sign| E[Release pool]
    B -->|Deploy| F[Deployment pool]
    C --> G[Untrusted report/artifact]
    D --> H[Artifact with digest and provenance]
    E --> I[Verified registry]
    F --> J[Environment with approvals]
    G --> K[Verify source and integrity]
    H --> K
    K --> I
    I --> J
```

Pools must not share permissions or data in ways that break boundaries. PR runners must not access the release pool; release runners must not execute code from pull requests; deployment pools must only receive artifacts by verified digest. If the platform uses runner groups, restrict which repositories and workflows are permitted to use each group. Labels only assist routing; they do not prove the executing machine is an approved runner.

For self-hosted runners, prefer one VM/instance per job followed by destruction. If long-lived runners must be kept, segregate them by trust level, clean workspaces, rotate credentials, and verify state before accepting the next job. Never reuse a runner holding production permissions for external pull requests.

## 9. Data Channels Crossing the Isolation Boundary

Even when processes or containers are isolated, the pipeline must still control data passing through shared channels.

**Workspace and volumes.** Mount only necessary directories. Source for untrusted jobs can be mounted read-only if tooling permits; output is written to a separate directory. Do not mount host root, home directories, secret stores, or administrative sockets.

**Cache.** Caches are data that another job may read. Partition by repository, branch, and trust level. Do not allow PRs from forks to write caches read by trusted release jobs. Tie cache keys to toolchain/lockfile versions and verify integrity upon use.

**Artifacts.** Artifacts from untrusted jobs must be treated as unverified input. Verify run ID, repository, commit SHA, digest, format, and policy before passing them into trusted jobs. Never execute scripts or binaries from a PR artifact inside a job holding credentials.

**Network.** Open only required connections. Test runners may need dependency registries; deploy runners may need target environment endpoints. Do not grant every runner access to metadata services, control planes, secret managers, or production networks.

**Secrets.** Do not pass secrets via outputs, shared files, caches, or artifacts. If a job needs credentials, issue them directly to that job with minimal scope and lifetime. Code running within the same job can access secrets received by that job; therefore, never place untrusted actions alongside steps receiving secrets.

**Logs.** Logs can carry sensitive data from processes. Disable debug/trace, avoid dumping environments, and mask registered values. Do not treat masking as a control preventing malicious code from reading or exfiltrating secrets.

## 10. Example Workflow Separating Untrusted PRs from Release Jobs

The following conceptual example illustrates two distinct tiers: a pull request test job running on an isolated runner that only reads source and receives no secrets, and a publish job running only from release tags on a dedicated runner after artifact verification. Runner group, environment, and permission syntax must be adapted to the CI/CD platform.

```yaml
name: isolated-ci

on:
  pull_request:
  push:
    tags:
      - "v*"

permissions: {}

jobs:
  pr-test:
    if: github.event_name == 'pull_request'
    runs-on: [self-hosted, ephemeral-pr]
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Test untrusted revision
        run: ./ci/test.sh

  release-build:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: [self-hosted, trusted-release]
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Build and verify
        run: ./ci/build-verify-and-attest.sh
      - name: Publish by digest
        run: ./ci/publish-by-digest.sh
```

`<APPROVED_FULL_COMMIT_SHA>` is a placeholder that must be replaced with a reviewed full commit SHA. The example does not configure ephemeral runners or trust policies on its own; administrators must create separate runner groups, restrict which repositories/workflows can use them, and ensure PR runners are actually destroyed after each job. The release job must be protected by tag rules, environment approvals, and OIDC trust policies scoped by repository/ref/workflow. If the release workflow consumes artifacts from another job, verify digests and provenance before publishing.

Never use a single runner label to represent both ephemeral and trusted runners. Runner groups/permissions, provisioning, and image identity are the real controls; labels are merely routing criteria. Verify that anyone who can open a pull request cannot assign their job to a release runner.

## 11. Risks of the Docker Socket and Nested Containers

A common misconfiguration is mounting `/var/run/docker.sock` or the container runtime socket into a build container. This socket typically allows clients to control the daemon on the host. If the container has access to the socket, processes inside can instruct the daemon to spawn new containers, mount the host filesystem, or perform operations with privileges equivalent to host administration depending on configuration.

Do not treat running builds in a container as isolation if the container has the Docker socket or control over the host runtime. If image building is required:

- Prefer rootless builders or a build service isolated from the runner host.
- If using Docker-in-Docker, run inside an ephemeral VM or environment designed for that workload; restrict privileges and networking.
- Do not grant `--privileged` to a container solely to make builds work.
- Do not mount the host filesystem or credential stores.
- Separate image build permissions from image publish permissions.
- Verify the digest and provenance of the output image.

Nested containers can expand the kernel/runtime attack surface. Evaluate the outer container, inner container, daemon, socket, volumes, and network. If a build requires privileges that cannot be safely constrained, running on a dedicated VM may be more appropriate.

## 12. Resource Isolation and Denial-of-Service Prevention

Malicious code or build bugs can exhaust CPU, memory, disk, processes, or network bandwidth. Isolation must cap resources so one job cannot impact the runner pool or other jobs.

Recommended limits:

- CPU quota and maximum execution time per job.
- Memory limit and out-of-memory behavior.
- PIDs/process limit to prevent fork bombs.
- Disk quota, workspace limit, and artifact size cap.
- Appropriate network egress/connection limits.
- Log size limits and output file count caps.
- Queue/concurrency limits so a single repository cannot monopolize the entire runner pool.
- Cleanup upon job timeout or cancellation, including child processes and temporary volumes.

Do not rely solely on workflow timeouts. Child processes can continue running if the runner agent does not clean up the process tree properly. Verify job termination mechanisms, cgroups/job objects, container cleanup, and VM destruction. Monitor for hung runners, abnormal disk growth, and jobs spawning excessive processes.

## 13. Testing and Monitoring Isolation Boundaries

A declared sandbox configuration is not sufficient proof that boundaries are enforced. Verification is needed from both the runner side and job behavior.

Verification steps:

1. Confirm the job is assigned to the correct runner group, image, and instance ID.
2. Inspect effective user/UID, capabilities, namespaces, seccomp/LSM, or VM identity.
3. Confirm filesystem mounts contain only permitted areas and no unexpected sockets/credentials.
4. Check network routes, DNS, and egress against approved policy.
5. Verify CPU, memory, PIDs, disk, and timeout limits.
6. Run a test job with no secrets to confirm it cannot read host areas or other workspaces.
7. Confirm processes, containers, volumes, and VMs are cleaned up after the job finishes.
8. Verify logs, runner inventory, and audit events can be correlated with job ID/run ID.
9. Test negative cases in a safe environment: wrong runner group, unapproved image, or mismatched artifact digest must be rejected.

Never attempt sandbox escapes or access real data on production runners for testing. Use an approved test environment, dummy data, and reversible permission checks.

Monitor for anomalous signs such as background processes running after a job, connections to domains outside the allowlist, metadata endpoint access, runner configuration changes, out-of-policy privileged containers, or runners failing to terminate on schedule. Record runner ID, job ID, image digest, source revision, and artifact digest to support investigations.

## 14. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating a separate process as a strong enough boundary for hostile code | Processes still share the kernel and may share UID/resources | Use sandbox/container/VM per threat model; separate users and permissions |
| Assuming containers have their own kernel | Host kernel vulnerabilities affect all containers | Patch host, restrict capabilities, and consider VMs for untrusted workloads |
| Running privileged containers | Containers can deeply impact the host | Remove privileged mode, drop capabilities, and use rootless where appropriate |
| Mounting the Docker socket into PR jobs | PR code can control the host daemon | Do not mount socket; use a separate builder or VM |
| Sharing runners between PRs and releases | Untrusted code can reach leftover data/credentials | Separate runner pools; use ephemeral runners/VMs |
| Passing secrets into jobs running third-party actions | Actions can read secrets via environment/workspace | Separate jobs and issue secrets only to steps that need them |
| Using writable shared folders/caches between host and guest | Data can cross boundaries without verification | Minimal mounts, partition caches, and verify artifacts |
| Relying solely on runner labels | Rogue machines may advertise the same label as trusted runners | Enforce runner groups, provisioning, and instance identity |
| Lacking resource limits | Faulty/malicious jobs exhaust the runner pool | Cgroups/job objects, quotas, timeouts, and cleanup |
| Trusting artifacts solely because the prior job succeeded | Artifacts may be altered or come from a different run | Verify run ID, commit SHA, digest, and provenance |

## 15. Isolation Selection and Operations Checklist

- [ ] Code and data classified by trust level: PR/fork, trusted build, publish, and deploy.
- [ ] Process, container, or VM selected based on risk and impact if the boundary is bypassed.
- [ ] Untrusted processes do not share a UID or privileges with the runner agent/credential holder.
- [ ] Containers use an unprivileged user, minimal capabilities, read-only rootfs, and appropriate seccomp/LSM profiles.
- [ ] Host root, Docker socket, credential stores, and unnecessary home directories are not mounted.
- [ ] VMs use controlled images, dedicated guest kernels, restricted networks, and no superfluous shared channels.
- [ ] PR, build, publish/sign, and deploy runners are separated into appropriate pools or environments.
- [ ] Ephemeral runners/VMs are destroyed along with disks, volumes, and data after each job.
- [ ] Caches, workspaces, artifacts, and outputs are partitioned; data crossing boundaries is verified.
- [ ] Secrets are issued only to jobs that need them, with minimal scope and lifetime.
- [ ] Network egress, DNS, metadata service, and internal endpoints are restricted per task.
- [ ] CPU, memory, PIDs, disk, logs, and execution time have enforced limits.
- [ ] Post-job checks exist to detect leftover processes, volumes, or credentials.
- [ ] Auditing links runner identity, image digest, job/run ID, source revision, and artifact digest.
- [ ] Procedures exist to quarantine runners, revoke credentials, and rebuild artifacts upon suspected escape or compromise.

Process isolation, containers, and VMs provide different boundary levels. Processes separate permissions within the same kernel; containers add namespaces, resource limits, and policies while still sharing the host kernel; VMs separate the guest kernel via a hypervisor and are generally better suited for untrusted code or multi-tenant workloads. Choosing the right layer is only the first step: it must be combined with least privilege, ephemeral runners, network controls, verified handoff data, and auditing to prevent a compromised job from affecting higher-privilege release and deployment stages.
