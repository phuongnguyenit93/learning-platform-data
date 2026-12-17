# Ephemeral Runners and Runners Reused Across Multiple Jobs

## Why Runner Lifecycle Is a Security Boundary

A runner is the machine or execution environment for CI/CD jobs. It downloads source code, installs dependencies, runs build/test/scan scripts, handles secrets, produces artifacts, and sometimes calls registries or deployment environments. Any code executed in a job can affect the resources accessible to the runner: filesystem, processes, network, credentials, sockets, caches, and internal services.

Risk does not end when a job reports success. A reused runner can retain temporary files, background processes, credentials, Docker layers, caches, workspaces, or configurations altered by a previous job. The next job may run under a different account yet still share the kernel, host, agent service, network, and shared directories. If the prior job ran untrusted code, leftover data or privileges can cross the boundary between runs.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, runner hardening must control both machine configuration and its lifecycle. It is necessary to define when to use ephemeral runners, when persistent runners are acceptable, how to isolate jobs, revoke identities, clean state, and prove the environment is clean before accepting a new workload. Calling a runner ephemeral only matters when the machine or execution environment is genuinely destroyed after one job and associated credentials are revoked.

After this lesson, the reader can:

- Distinguish ephemeral runners from reused runners and evaluate the impact scope of each model.
- Identify residual state between jobs: workspaces, processes, credentials, caches, containers, sockets, and host configurations.
- Choose isolation levels appropriate for untrusted code, internal builds, releases, and deployments.
- Design the lifecycle for creating, registering, authorizing, revoking, and destroying runners.
- Harden the host, image, agent, containers, network, and OS privileges.
- Manage caches and artifacts without breaking trust boundaries.
- Build checks to confirm a clean runner, monitor anomalies, and establish response procedures when a runner is compromised.

## 1. Runners Execute Code Within a Specific Privilege Domain

A runner may be a CI-provider-managed VM, a self-managed VM, a physical machine, a container, a Kubernetes pod, or an agent installed on a server. Regardless of form, a runner always has a privilege domain consisting of:

- Runner/agent identity used to connect to the control plane.
- OS account running the job and filesystem access permissions.
- Tokens or credentials received by the job from the CI platform, secret manager, or cloud identity provider.
- Network routes, DNS, proxies, and access to internal endpoints.
- Runtimes and tools such as shells, compilers, package managers, container engines, browsers, or scanners.
- Workspaces, temporary directories, home directories, caches, and cross-job data.
- Permissions to control the host, container runtime, Kubernetes API, or adjacent services.

No single runner setup is safe for all workloads. Jobs testing code from public pull requests require a low trust level. Package release jobs need an identity with registry write permissions. Production deployment jobs need scoped cloud permissions, approvals, and verified artifacts. If these jobs share a host or credentials, privilege boundaries become blurred.

Describe a runner using three questions:

1. **Who can cause the runner to execute code?** Contributors, maintainers, schedulers, release managers, or a webhook service?
2. **What can the runner access?** Repositories, secrets, registries, internal networks, cloud APIs, host sockets, or data from other jobs?
3. **What state persists after the job?** Credentials, files, caches, processes, containers, agent configuration, logs, or still-valid access permissions?

Answers must be based on actual configurations and tests. Runner labels or pool names do not prove isolation levels.

## 2. Ephemeral Runners and Reused Runners

### Ephemeral Runners

An ephemeral runner is created for a single workload or job, accepts only one execution by design, and is then destroyed. A fresh environment is provisioned from a managed image; when the job ends, the VM/pod or execution machine is deleted. An ephemeral runner agent must also be deregistered from the control plane so it no longer receives jobs.

Advantages:

- Reduces the chance of subsequent jobs reading files or credentials from prior jobs.
- Host state can be restored from a standard image rather than patched manually.
- Easy to scope a workload to a single runner identity and a short time window.
- Limits persistence after untrusted code has run.
- Easy to trace relationships among runner instances, job runs, and artifacts.

Limitations:

- Provisioning time and resource costs can be higher.
- Requires reliable runner provisioning, registration, revocation, and destruction systems.
- Warm caches and large toolchains can increase build times.
- If the base image or bootstrap process is compromised, every new runner can still be compromised.
- Deleting a VM does not automatically delete data pushed to caches, artifact stores, logs, or external services.

Ephemeral does not equal absolute security. It reduces cross-job persistence, but does not stop malicious code from stealing secrets while the job runs, attacking internal services, modifying artifacts, or exploiting kernel/runtime vulnerabilities.

### Reused (Persistent) Runners

A reused runner is maintained across multiple jobs. It can be a long-lived VM, physical machine, agent installed as a service, or worker pool not destroyed after each run. This runner type often has warm caches, pre-installed toolchains, static network configs, and low startup overhead.

Advantages:

- Suited for heavy toolchains, specialized hardware, restricted licenses, or environments requiring special state.
- Reduces bootstrap time and dependency re-downloads.
- Can serve stable internal workloads with controlled permissions and schedules.
- Easy to integrate hardware, lab equipment, or private networks that are hard to recreate.

Risks:

- Files, processes, credentials, containers, sockets, and configurations can persist across jobs.
- A job can modify the agent, shell profiles, toolchains, PATH, certificate stores, or host configuration.
- Caches can be poisoned and trusted by other jobs.
- A job running untrusted code can probe or access data of higher-privilege jobs.
- Host compromise can persist across many runs and be hard to pinpoint when it began.
- Changing only the workspace or job account does not guarantee isolation if the host, kernel, or runtime is shared.

Persistent runners must be treated as stateful, long-lived assets. They are suitable when teams can prove workload boundaries, permissions, and cleaning processes; reusing runners for every repository should not be the default just for operational convenience.

### Comparison of Choices

| Criterion | Ephemeral runner | Reused runner |
|---|---|---|
| State between jobs | Machine/environment destroyed after job; off-runner data still needs management | Can retain files, processes, caches, credentials, and configurations |
| Workload isolation | Better if instance is truly dedicated and image is trusted | Depends heavily on separating users, VMs, containers, and pools |
| Malware persistence | Reduced after instance destruction | Higher; can persist on the host or agent |
| Startup time | Usually higher | Usually lower |
| Cache | Requires controlled external caching | Can cache locally, but sharing and poisoning risks are higher |
| Operations | Requires autoscaling and lifecycle automation | Requires ongoing patching, cleanliness checks, and state management |
| Suitable workloads | Untrusted PRs, sensitive builds/releases, high-privilege jobs | Specialized equipment or internal workloads with similar trust levels |
| Mandatory conditions | Reliable bootstrap, registration, teardown, and revocation | Trust partitioning, per-job isolation, cleanup, and host auditing |

An effective pattern is using ephemeral runners by default, while reserving reused runners for clear technical needs and partitioning them separately by trust level.

## 3. Boundaries Between Jobs on the Same Runner

A job can leave behind multiple forms of state:

| Residual type | Examples | Impact |
|---|---|---|
| Filesystem | Workspace, config files, temp files, home directory, SSH keys | Next job reads data or uses leftover credentials |
| Processes | Background daemons, child processes, shells, listeners, cron/tasks | Code from prior job keeps running or interferes with next job |
| Credentials | Tokens, cloud profiles, credential helpers, certificates, SSH agents | Next job uses privileges of prior job |
| Containers | Background containers, images/layers, volumes, Docker networks | Data and sockets cross job boundaries |
| Cache | Package cache, compiler cache, build cache, action cache | Poisoned or lockfile-mismatched content is reused |
| Runtime | PATH, shell profiles, startup scripts, environment variables | Next job runs modified tools or scripts |
| Network | Proxy configs, DNS overrides, routes, firewall rules | Next job is redirected or reaches out-of-policy networks |
| Agent/control plane | Runner registration, service config, labels, workspace mapping | Runner keeps taking jobs with altered identity or config |
| Logs/history | Shell history, command output, crash dumps | Exposes secrets or internal data |

A cleanup script can delete some files without proving the host is clean. For example, it might miss background processes, hidden files, in-memory credentials, system services, or network configuration changes. If a prior job could execute arbitrary code on the host, the safest assumption is that the host may have been compromised.

### Trust Boundaries Must Follow Workloads

Do not classify jobs solely by task name. A test job in a pull request from a fork can run code controlled by outsiders; a test job after merging into a protected branch has a different code source. A scan job may read code without needing deploy permissions. A deploy job should only run verified artifacts.

Minimum classification:

- **Untrusted:** pull requests from forks, unprotected branches, workflows or scripts modified by untrusted contributors.
- **Internal build:** code that passed review or merged into a protected branch; still requires limiting secrets and write permissions.
- **Release/sign:** reviewed release workflows with signing or artifact write permissions.
- **Production deploy:** approved workloads using dedicated identities and deploying only gate-passed digests.

Do not place these groups on the same persistent runner pool. If physical infrastructure must be shared, enforce strong isolation layers, separate identities, and no lateral access paths between workloads. For untrusted jobs, dedicated ephemeral runners are the safer default.

## 4. Ephemeral Runner Lifecycle Model

The ephemeral runner lifecycle must be driven by a trusted control plane or autoscaler. Do not let candidate jobs create runners with broad permissions or hold registration credentials themselves.

```mermaid
flowchart TD
    A[Approved runner image] --> B[Provision isolated instance]
    B --> C[Register one-time runner identity]
    C --> D[Assign one job from trusted queue]
    D --> E[Run job with scoped credentials]
    E --> F[Collect approved outputs and audit]
    F --> G[Revoke job and runner credentials]
    G --> H[Deregister runner]
    H --> I[Destroy VM or pod and local storage]
    I --> J[Verify teardown and record result]
```

Required steps:

1. **Select image:** pull from a managed image registry with version/digest, patches, and prior verification.
2. **Provision instance:** create a dedicated VM/pod in the network segment and security group suited to the workload type.
3. **Register runner:** use a short-lived registration token or platform-supported identity mechanism; never bake long-lived tokens into the image.
4. **Assign job:** accept only one job from the matching queue and trust class; verify repository/workflow before granting permissions.
5. **Run job:** issue credentials per step and duration; restrict filesystem, processes, network, and runtime.
6. **Collect outputs:** export only identified artifacts/reports from the runner; verify digests and metadata.
7. **Revoke:** invalidate tokens, sessions, and registrations; do not wait for credentials to expire naturally if revocation is possible.
8. **Deregister:** remove the runner from the list of runners eligible to receive jobs.
9. **Destroy instance:** delete the VM/pod and local volumes per policy; do not reuse uncleaned disks.
10. **Verify:** check that the instance is gone, the runner is no longer online, and credentials are no longer accepted.

If teardown fails, the runner must not return to the pool. Raise an alert, quarantine the instance, and treat it as an operational incident. Do not treat a "job completed" status as proof the runner was destroyed.

### One Job or Multiple Jobs per Instance?

The safest default is one job per instance. Some platforms or autoscalers allow an ephemeral runner to accept one job and then deregister. If a single job consists of multiple steps, steps within the same job can still share state; therefore, limit permissions and separate sensitive steps. If a workflow needs to build and then deploy, consider transferring artifacts through a digest-verified store to another job/runner with a dedicated deploy identity.

Do not use one instance to run multiple independent jobs merely because each job gets its own workspace. Processes, kernel, network namespaces, container runtimes, and credential agents may still be shared.

## 5. Designing Safe Reused Runners

Reused runners should only serve workloads of similar trust levels when there is a clear operational need. Safeguards are required before, during, and after each job.

### Before the Job

- Verify the runner is healthy and belongs to the right trust pool.
- Verify the agent binary, service configuration, labels, groups, and image baseline.
- Check for leftover jobs or processes; inspect workspaces, containers, and credentials.
- Create a fresh workspace with explicit ownership.
- Issue fresh tokens for the job; never reuse credentials from a prior job.
- Verify toolchain versions, certificates, proxies, DNS, and network policies.
- Refuse the job if the runner shows signs of tampering or cannot prove a clean state.

### During the Job

- Run under a non-admin/non-root user.
- Restrict write permissions outside the workspace and temporary directories.
- Use container or VM isolation appropriate to risk; avoid granting host sockets unless required.
- Do not provide credentials before the step that needs them begins.
- Restrict egress and metadata endpoint access.
- Monitor processes, file modifications, networking, and agent behavior.
- Limit runtime duration, CPU, memory, disk, and process count.
- Do not allow jobs to modify the runner service, systemd/Windows service, agent binary, or pool configuration.

### After the Job

- Invalidate tokens, sessions, and credential helpers.
- Stop processes, containers, services, and child processes created by the job.
- Delete workspaces, temporary files, sockets, volumes, and sensitive data.
- Clear or quarantine caches that may have received untrusted input.
- Restore baseline configuration; check agent and host integrity.
- Record cleanup results and runner status.
- Quarantine the runner if any cleanup or integrity check fails.

Cleanup on a persistent runner is only a risk-mitigation measure. If a job had host admin privileges or could exploit the kernel, it could establish persistence invisible to cleanup scripts. In such cases, rebuilding the machine from a trusted standard image is a stronger recovery measure.

## 6. Hardening the Host and Runner Image

The host is the foundation of every isolation layer above it. A runner image with default root privileges, many unnecessary tools, and open services expands the attack surface.

### Base Image

- Use a minimal image with only necessary toolchains and the agent installed.
- Obtain images from controlled sources; verify digests/signatures where available.
- Record image version, package inventory, patch level, and approver.
- Build images via a reviewed process; do not download unpinned bootstrap scripts from the Internet at startup.
- Scan for vulnerabilities and misconfigurations before adding images to pools.
- Periodically rebuild from supported base images; do not merely patch running machines manually.
- Never bake PATs, registration tokens, cloud keys, SSH private keys, or secrets into images/snapshots.

### Operating System

- Apply security patches per SLA and track kernel/runtime versions.
- Disable unnecessary services, ports, and packages.
- Use secure boot or image attestation when supported and appropriate on the platform.
- Enable the host firewall; limit inbound and outbound traffic as required.
- Protect SSH/RDP; prefer administration over strongly authenticated, logged, time-bound channels.
- Disable unnecessary interactive logins and restrict users with sudo/Administrator rights.
- Enable appropriate auditing, endpoint protection, or EDR; protect logs from jobs.
- Synchronize time so logs and credential validations have reliable timestamps.

### Runner Agent

- Download the agent from official sources and verify checksums/signatures when available.
- Pin tested agent versions; monitor advisories and update in a controlled manner.
- Run the agent under a dedicated service account with least privilege.
- Limit registration token permissions and lifetimes; do not reuse bootstrap tokens.
- Protect agent configuration files and directories from jobs.
- Do not allow jobs to self-update or replace the agent binary.
- Monitor abnormal runner disconnects, label/group changes, and new registrations.
- Deregister runners that lose control; revoke associated tokens/sessions.

## 7. Process, User, Container, and VM Isolation

Isolation layers are not equivalent. Understand which resources they share.

| Model | Isolation level | Limitations to remember |
|---|---|---|
| Multiple jobs under one user on one host | Low | Easy to read each other's files, processes, home, and credentials |
| Dedicated OS user per job | Better for file permissions | Still shares kernel, host services, network, and potentially runtimes |
| Separate container on the same host | Good for filesystem/process namespaces | Shares kernel; privileged settings, mounts, or sockets can break boundaries |
| Dedicated VM per job | Stronger than containers alone | Still depends on hypervisor, image, control plane, and networking |
| Separate pod on a Kubernetes node | Good if policies are strict | Shares kernel/node; service accounts, hostPath, privileged, and node access must be controlled |
| Dedicated node/VM per trust class | Stronger isolation between trust domains | Increases cost and operational complexity |

### Containers Are Not Automatically Sandboxes

Job containers typically run on the runner host and share the kernel. If a job is mounted the Docker socket, hostPath, privileged capabilities, or system directories, it can control the host or read data outside the container. Do not mount container engine sockets for untrusted jobs. Do not run privileged unless there is an evaluated and approved requirement.

Container controls:

- Run non-root and use user namespaces when supported by the runtime.
- Drop unnecessary Linux capabilities; enable appropriate seccomp/AppArmor/SELinux policies.
- Use a read-only root filesystem when possible; mount only the required workspace and temp directories.
- Limit CPU, memory, process count, and disk.
- Do not mount the host filesystem, Docker socket, or credential directories.
- Pin images by digest and scan images before use.
- Clean up containers, volumes, and networks after the job; verify no residual resources remain.

### Kubernetes Runners

If runners run on Kubernetes:

- Use separate namespaces or node pools for untrusted workloads and release workloads.
- Enforce Pod Security Standards or equivalent policies; avoid privileged pods and hostPath.
- Disable automounting service account tokens when pods do not need to call the Kubernetes API.
- If API access is needed, grant a dedicated service account with minimal Role/RoleBinding.
- Use NetworkPolicy to restrict egress and cross-namespace communication.
- Do not place untrusted runners on nodes hosting sensitive production workloads without appropriate isolation layers.
- Use ephemeral pods and delete PVCs/local storage per lifecycle.
- Limit controller/autoscaler privileges and protect bootstrap credentials.
- Monitor for pods created outside the controller, node drift, and anomalous service account token usage.

### VM Runners

Dedicated VMs per job reduce kernel sharing between workloads, but hypervisors, images, metadata services, networking, and disk lifecycles must be controlled. Do not grant jobs access to hypervisor APIs or metadata credentials. Use encrypted disks and delete keys/disks after the job according to platform capabilities.

## 8. Protecting Workspaces, Home Directories, and Temporary Files

Workspaces hold source code, dependencies, outputs, and temporary files. On reused runners, assume the workspace may contain data from previous jobs unless cleaned.

- Create a dedicated workspace per run/job ID; do not share writable directories across repositories or trust classes.
- Set filesystem permissions so the job can only read/write its assigned area.
- Clear the workspace before the job starts and after it ends; check for symlinks/path traversal before deleting.
- Do not track or upload hidden files containing credentials from home directories.
- Clean temporary directories, sockets, core dumps, and local cache files.
- Do not allow jobs to write to agent directories, toolchains, or shared system PATHs.
- Clear shell history and command transcripts that may contain sensitive arguments per policy.
- Verify file ownership and permissions before reuse.
- If a job runs untrusted code on a persistent host, quarantine or rebuild the host instead of trusting a cleanup script.

Workspace deletion operations must handle symlinks safely. If a prior job created a symlink pointing outside the workspace, cleanup could accidentally delete system areas or leave files behind. Use safe cleanup APIs/filesystem operations, restrict paths under a defined root, and verify canonical paths before deletion.

Do not write secrets into workspace files unless necessary. If a tool requires a credential file, create it with minimal permissions in a dedicated temporary directory and delete it immediately after the step uses it. Deleting a file does not guarantee data is gone from snapshots, backups, or disk images; ephemeral runners and encrypted ephemeral storage reduce this risk.

## 9. Managing Residual Processes and Services

A job can launch background processes, daemons, local web servers, containers, browsers, or child processes and exit without stopping them. On reused runners, those processes can keep listening, hold files open, or interfere with the next job.

Measures:

- Bind processes to a job scope/cgroup/job object so the entire process tree can be terminated when the job ends.
- Set timeouts and process count limits.
- Do not run jobs under a user permitted to create system services unless necessary.
- Clean up containers, network namespaces, mounts, sockets, and temporary services.
- Check for new listeners, scheduled tasks, cron jobs, startup items, and services before reuse.
- Use ephemeral runners when jobs must run daemons or tools that cannot be cleaned reliably.
- Log processes surviving after a job and quarantine the runner when detected.

On Windows, use Job Objects or equivalent mechanisms to manage the process tree, separate service accounts, restrict service installation privileges, and protect the agent directory. On Linux, cgroups/systemd scopes and user namespaces help constrain processes, though they do not replace host isolation.

## 10. Runner Credentials and Identities

A runner may hold multiple credential types simultaneously:

- Runner registration tokens or agent authentication tokens.
- CI platform API tokens.
- GITHUB_TOKEN or equivalent job tokens.
- OIDC identity tokens and STS credentials.
- Registry credentials, package tokens, SSH keys, or signing credentials.
- Cloud metadata credentials or service account tokens.
- Credentials for proxies, artifact stores, or secret managers.

Principles:

1. The runner identity is only permitted to register, receive jobs, and report status within its assigned scope.
2. Job identities are segregated by repository, workflow, environment, and task.
3. Tokens are short-lived, have specific audiences/scopes, and can be revoked.
4. Provide credentials only in the step that needs them; avoid placing them in job-wide environments unnecessarily.
5. Do not make runner registration credentials readable by build code.
6. Never provide signing keys to runners executing pull request code.
7. Do not leave cloud metadata endpoints freely accessible from unprivileged containers or processes.
8. Terminate sessions and delete credentials after the job; on persistent runners, verify both agent and host state.
9. Monitor credential usage and alert when a runner identity appears from an anomalous environment.

Masking secrets in logs only reduces accidental leaks. Malware can encode, split, or exfiltrate secrets over the network. The primary defense is withholding secrets from untrusted workloads, restricting egress, and separating identities.

## 11. Network Segmentation and Egress Control

Runners often need to download dependencies and upload artifacts, yet not every job needs access to every internal endpoint. Unrestricted egress allows malicious code to exfiltrate secrets, scan internal services, or reach cloud metadata.

Design networking by trust class:

- Untrusted PR runners only reach source, package proxies, test services, and required CI endpoints.
- Internal build runners can reach staging registries and approved scan services.
- Release runners have permission to upload artifacts to designated registries.
- Deploy runners only reach target environment APIs and required identity providers.
- Do not allow untrusted runners to reach production networks, metadata services, or management control planes.
- Use DNS resolvers and proxies with logging; restrict direct outbound traffic if workloads can operate via proxy.
- Block inbound traffic from the Internet; allow only the control plane or autoscaler to connect over authenticated channels.
- Monitor unusual connections, DNS tunneling, new endpoints, and traffic spikes.

Hostname allowlists alone may be insufficient if DNS changes, redirects occur, or endpoints are shared. Where appropriate, control hostnames, IP ranges, TLS identities, and proxy routing; manage allowlist updates as security changes requiring review.

### Metadata Service

Some cloud VMs expose a metadata endpoint providing credentials for the instance role. If a runner job can reach that endpoint, code in the job can obtain the VM's credentials. Use the provider's protected metadata mechanism, enforce hop limits or require tokens, and do not attach broadly privileged roles to runners. Block the metadata endpoint from containers/jobs that do not need it. Test directly from the runner rather than assuming firewalls block it.

## 12. Caching: Speeding Up Without Crossing Trust Boundaries

Caches may reside on the runner, object stores, CI services, or package proxies. A cache is not a source of truth and can hold data created by untrusted jobs.

Risks:

- A PR job writes a cache that a release job later reuses.
- Cache keys omit lockfile or toolchain versions.
- The cache contains modified executables or compiler outputs.
- Cache restoration matches an overly broad prefix.
- Persistent runners retain uncleaned local caches.
- Cached artifacts are shared across different repositories or trust classes.

Measures:

- Partition caches by repository and trust class; prevent untrusted jobs from writing caches used by privileged jobs.
- Include lockfile hashes, toolchain versions, OS/architecture, and critical inputs in cache keys.
- Prefer caching reproducible data; never cache credentials, private keys, or secrets.
- Verify integrity or re-download packages from trusted registries for release builds.
- Do not execute cached binaries unless origin and digest are verified.
- Set explicit retention and read/write permissions; log cache writers and readers.
- When cache poisoning is suspected, quarantine the cache and rebuild on a clean runner.

A cache shared between untrusted jobs and release jobs is a data channel crossing a trust boundary. If performance optimization is needed, use a cache proxy with content verification and promotion policies from untrusted to trusted zones.

## 13. Artifacts and Outputs Leaving the Runner

Artifacts created on a runner can persist after the runner is destroyed. Therefore, runner lifecycle must link to artifact lifecycle.

Before exporting outputs from the runner:

- Identify artifact name, version, digest, source commit, and run ID.
- Inspect the file list and size; do not export the entire workspace or home directory.
- Never package secrets, tokens, credential caches, sensitive logs, or runner configuration files.
- Generate SBOMs and provenance when required by the process.
- Sign or attest artifacts using a separate identity after the build passes gates.
- Store artifacts in a registry with explicit read/write permissions and appropriate immutability policies.
- Verify artifacts are consumed by exact digest rather than re-fetched by mutable tags.
- Do not treat artifacts from PR jobs as trusted release artifacts solely because they reside in an artifact store.

Deploy jobs should run on dedicated runners or identities, fetch artifacts by digest, and verify provenance/signatures and policies before acting. Do not transfer workspaces directly between PR runners and production runners.

## 14. Runner Groups, Labels, and Job Scheduling Permissions

Runner groups and labels are typically used to route jobs to suitable machines. They are not standalone workload authentication mechanisms. If an untrusted workflow can select a privileged runner's label or repositories are unrestricted on a runner group, untrusted code can be routed into pools with sensitive secrets and networks.

Controls needed:

- Restrict runner groups by authorized repositories, organizations, or projects.
- Do not allow all repositories to use release/deploy runners.
- Name labels by capability and trust class; avoid predictable labels becoming the sole authorization check.
- Protect permissions to create/edit runners, groups, labels, and autoscalers.
- Check whether the workflow source is permitted to request that runner group.
- Segregate runners by OS, toolchain, network zone, and trust level.
- Never use one runner group for both untrusted PRs and production deployments.
- Audit changes to group membership, repository access, labels, and runner registrations.

With GitHub Actions, self-hosted runner groups can restrict which repositories are allowed to use runners. With GitLab, runner scope and protected runner settings must be configured appropriately. With Azure DevOps, agent pool security and pipeline permissions must be reviewed. Names differ, but the principle is explicitly defining who may submit jobs to which pool.

## 15. Ephemeral Runners Across Platforms

Platforms provide different mechanisms; verify actual semantics before treating a runner as ephemeral.

### GitHub Actions

GitHub-hosted runners typically provide a fresh environment per job that is destroyed afterward; caches and artifacts can still persist in separate services. Self-hosted runners can be configured as ephemeral to accept one job and automatically deregister. However, ephemeral runners do not automatically protect secrets during job execution or clean data sent externally.

When using self-hosted runners:

- Use runner groups restricted by repository.
- Never run public PR workflows on pools with production permissions.
- Use ephemeral runners or fresh VMs for untrusted workloads and sensitive releases.
- Protect runner registration tokens and autoscalers.
- Do not grant host administrative permissions to jobs.
- Verify the runner deregistered and the instance was destroyed after the job.

### GitLab CI/CD

GitLab runners can use shell, Docker, Kubernetes, or VM executors depending on deployment. The shell executor shares the host directly and thus requires high trust. The Docker executor still requires reviewing host permissions, sockets, and volumes. The Kubernetes executor can create per-job pods, but requires controlling service accounts, namespaces, nodes, and network policies.

- Use appropriate runner scope and protected runner settings.
- Do not assign privileged runners to pipelines from forks.
- Separate runners by project/trust class.
- Delete build directories and pods after jobs; inspect caches and volumes.
- Restrict runner manager privileges and registration tokens.

### Azure DevOps

Microsoft-hosted agents typically provide a fresh environment for each job under the hosted agent model. Self-hosted agents can retain state and require cleanup or recreation. Agent pool security and pipeline permissions determine which pipelines can use an agent.

- Restrict which pipelines are authorized to use an agent pool.
- Use fresh agents or ephemeral VM scale sets for sensitive workloads.
- Separate service connections and permissions by environment.
- Protect the agent service account, work folder, and capabilities.
- Do not allow untrusted jobs to run on machines holding production credentials.

### Jenkins

Jenkins agents can be static nodes, containers, or pods provisioned per job. Static agents typically retain long-lived state; container/pod agents must be configured to terminate after the build. Controller credentials and agent connections form a critical boundary.

- Separate the controller from agents; do not run builds on the controller.
- Use ephemeral agents for untrusted jobs.
- Use folder-scoped credentials and job-to-job permissions.
- Do not share workspaces across trust classes.
- Revoke agent secrets when a node is compromised or loses control.

Do not assume an executor name or an "ephemeral" option automatically guarantees single-job execution. Check documentation for the version in use, autoscaler settings, deregistration, cleanup, and run tests proving the runner can no longer accept jobs after completion.

## 16. Managing Autoscalers and Runner Bootstrapping

Autoscalers have permission to create machines, register runners, and assign jobs. If the autoscaler or bootstrap script is compromised, an attacker can spin up rogue runners, use wrong images, or place jobs into wrong pools.

Measures:

- Only approved autoscalers may create runner instances.
- Use a dedicated workload identity for the autoscaler; never store cloud admin keys inside runner images.
- Pin image IDs/digests and bootstrap artifacts.
- Verify signatures or provenance of images/agent packages.
- Limit network and API permissions of bootstrapping instances.
- Use short-lived, narrowly scoped, one-time registration tokens if supported by the platform.
- Prevent runners from self-registering into other pools or changing labels/groups.
- Limit instance counts, lifetimes, and costs to mitigate resource abuse.
- Record instance ID, runner ID, image version, job ID, repository, and creation/destruction timestamps.
- Detect instances without jobs, orphaned runners, or runners that fail to deregister.

Bootstrapping must avoid fetching scripts from mutable URLs. If tools must be downloaded, use versioned/digest-pinned artifacts and verify them before running. A signed image still needs updating when vulnerabilities arise; signatures prove origin and integrity, not absence of bugs.

## 17. Verifying Clean Runners and Detecting Persistence

For reused runners, run verification checks before accepting a new job. Checks should cover:

- Agent binary/version and service configuration match the baseline.
- No unexpected processes, listeners, or services exist.
- No leftover containers, volumes, mounts, or network resources exist.
- Workspaces, temp, home, and credential directories are clean.
- No valid tokens, SSH keys, cloud profiles, or credential helpers remain.
- PATH, shell profiles, startup scripts, certificate stores, and proxy configs are unchanged.
- Host firewall, DNS, routes, and security agents comply with policy.
- No new executables or binaries exist in shared directories outside the allowlist.
- Disk usage, process counts, and network traffic show no anomalies.
- Runner identity and groups/labels have not been altered unauthorizedly.

These checks help detect drift, though they cannot prove absolute host cleanliness. Malware can hide in the kernel, firmware, agent, or legitimate processes. If a prior job had high privileges or shows compromise indicators, quarantine and rebuild from a trusted standard image. Do not merely run cleanup and continue accepting jobs.

### Boundary Verification Testing

Create test jobs in a sandbox environment to:

1. Write a marker file to the workspace and temp directory.
2. Spawn an identifiable background process.
3. Create test containers, volumes, and cache entries.
4. Write dummy credentials to a test directory.
5. Finish the job.
6. Launch the next job and verify the marker, process, container, volume, and credentials are no longer accessible.
7. Verify the old runner deregistered or the instance was destroyed.

Run this test periodically and after changes to runner images, executors, cleanup scripts, or autoscalers. Never use real secrets in tests. For ephemeral runners, verify the instance ID was deleted and cannot re-register or accept jobs again.

## 18. Runner Monitoring and Auditing

An audit trail must link:

runner ID/instance ID → image version → trust pool/group → repository → workflow/job run ID → actor/event → credential identity → network zone → artifact digest → teardown result

Monitor the following events:

- Abnormal runner registration or deregistration.
- Runners appearing from unapproved images/versions.
- Changes to runner groups, labels, repository access, or pool permissions.
- Runners accepting jobs from repositories or events outside their trust class.
- Unusual agent disconnects/reconnects or concurrent jobs exceeding configuration.
- Jobs attempting to access secrets, metadata endpoints, host sockets, or unnecessary network segments.
- Residual processes/services/containers after jobs.
- Cleanup or teardown failures.
- Runners not destroyed past their deadline.
- Caches written by untrusted workloads and read by release/deploy.
- Credentials used after job completion.
- Artifacts produced without matching runner/run IDs or provenance.

Logs must be shipped where runner jobs cannot alter or delete them. Avoid logging command lines containing secrets, environment variables, raw tokens, or user data. Store image fingerprints, token IDs, principals, scopes, and cleanup results instead of credentials.

## 19. Responding When a Runner Is Compromised

When there are signs of runner compromise, treat all credentials and outputs accessible to the runner as potentially exposed or tampered with.

1. **Isolate the runner:** stop accepting jobs, block necessary network traffic, and mark the instance untrusted.
2. **Prevent ongoing actions:** cancel related pipelines, halt promotions/deployments, and quarantine unreleased artifacts.
3. **Preserve evidence:** snapshot or collect logs per forensic procedures before destroying the machine if conditions permit; record instance ID, job ID, image version, and timestamps.
4. **Revoke credentials:** revoke runner tokens, job tokens, OIDC sessions, registry credentials, SSH keys, and cloud sessions that could have been accessed.
5. **Trace:** find jobs that ran before/after on the same host, caches written/read, artifact digests, and network destinations.
6. **Assess scope:** identify repositories, environments, secrets, registries, and services accessible to the runner.
7. **Rebuild:** create new runners from verified images; never reuse suspect disks or snapshots.
8. **Verify outputs:** inspect artifacts, provenance, signatures, and digests; rebuild from clean sources if needed.
9. **Controlled recovery:** restore the pool only after root causes are addressed and boundary tests pass.
10. **Update policies:** tighten permissions, separate trust pools, improve egress, cleanup, and monitoring.

If a persistent runner is shared across multiple repositories, investigate every workload that may have run on the host during the impacted window. Do not limit scope to the job where the first indicator was noticed.

## 20. Example Policy for Runner Pools

The following example is **policy pseudocode**, not configuration for a specific CI platform:

```yaml
runner_pools:
  untrusted_pr:
    lifecycle: one_job_then_destroy
    allowed_events:
      - pull_request
    repositories: approved_public_repositories
    network:
      egress: allowlisted
      production_network: false
      cloud_metadata: blocked
    credentials:
      repository_token: read_only
      secrets: none
      signing: none
      deployment: none
    cache:
      write_shared_release_cache: false

  internal_build:
    lifecycle: ephemeral_preferred
    allowed_refs: protected_branches
    network:
      egress: approved_build_services
    credentials:
      repository: read_only
      registry: staging_scoped
      production: none
    cache:
      trust_domain: internal_build

  release:
    lifecycle: one_job_then_destroy
    allowed_workflows: reviewed_release_workflows
    require:
      - reviewed_source
      - required_security_gates
      - artifact_provenance
    credentials:
      registry: release_scoped
      signing: short_lived_workload_identity
      production: none

  production_deploy:
    lifecycle: one_job_then_destroy
    allowed_workflows: approved_deployment_workflows
    require:
      - approved_environment
      - verified_artifact_digest
      - valid_signature_and_provenance
    credentials:
      cloud: workload_identity
      scope: named_application_only
    network:
      egress: deployment_endpoints_only

persistent_pool:
  allowed_use: dedicated_trusted_workloads_only
  require:
    - separate_os_identity_per_job
    - cleanup_and_integrity_check
    - no_untrusted_pull_requests
    - credential_rotation
    - quarantine_on_cleanup_failure
```

This policy illustrates runner partitioning by trust class and permissions. Organizations must translate these conditions into enforceable configurations across the CI platform, cloud, network, and autoscaler. Naming a pool without restricting repositories, workflows, credentials, and networks does not create a real boundary.

## 21. Implementation Roadmap

Implement in sequence:

1. **Inventory runners:** collect runner types, hosts/VMs/pods, owners, images, agent versions, groups/labels, repository access, and job history.
2. **Classify workloads:** separate untrusted PRs, internal builds, release/signing, and production deploys.
3. **Assess residual state:** inspect workspaces, processes, credentials, containers, caches, networks, and agent state after jobs.
4. **Migrate high-risk workloads:** use ephemeral runners for untrusted PRs, releases, and deployments.
5. **Harden images/hosts:** minimize packages, patch, harden users, services, runtimes, firewalls, and agents.
6. **Reduce privileges:** separate runner identities, job tokens, secrets, OIDC roles, and service connections by role.
7. **Segment networks/caches:** restrict egress, metadata endpoints, and partition caches by trust domain.
8. **Automate lifecycle:** create, register, assign jobs, revoke, deregister, destroy, and verify teardown.
9. **Add integrity checks:** check clean runners before accepting jobs; quarantine when cleanup or baseline fails.
10. **Audit and drill:** test persistence, cache poisoning, credential residue, rogue runner registration, and host compromise scenarios.

Measure effectiveness with metrics: percentage of sensitive jobs running on ephemeral runners; count of persistent runners receiving mismatched trust-class workloads; teardown success rate; count of still-valid credentials post-job; cross-trust-domain cache events; image patch time; and time to quarantine suspect runners.

## 22. Pre-Assignment Runner Checklist

- [ ] Every runner has a clear owner, identity, image version, trust class, and repository scope.
- [ ] Untrusted pull request jobs do not run on persistent runners holding secrets or production privileges.
- [ ] Ephemeral runners genuinely accept one job, then deregister and are destroyed.
- [ ] Runner registration tokens are short-lived, narrowly scoped, and absent from images.
- [ ] Runner images are minimal, patched, scanned, and source-verified.
- [ ] Agents run under least-privilege service accounts; jobs cannot modify the agent or host configuration.
- [ ] Each job has an isolated workspace and temp directory; cleanup is verified.
- [ ] Residual processes, containers, volumes, sockets, and services are cleaned or the runner is quarantined.
- [ ] Containers are non-privileged and do not mount host sockets/hostPath unnecessarily.
- [ ] Kubernetes service accounts, namespaces, node pools, and NetworkPolicies are restricted.
- [ ] Runners cannot access cloud metadata or production networks unless required.
- [ ] Tokens, secrets, and OIDC sessions are step-scoped, short-lived, and revoked after the job.
- [ ] Caches are not shared from untrusted jobs to release/deploy jobs.
- [ ] Artifacts leaving the runner have verified digests, provenance, and source runs.
- [ ] Runner groups, labels, pool permissions, and autoscalers are protected.
- [ ] Audit records link runners, jobs, repositories, identities, artifacts, and teardowns.
- [ ] Tests prove subsequent jobs cannot access state from prior jobs.
- [ ] Suspected compromised runners are quarantined, credentials revoked, and instances rebuilt.

## Conclusion

Runners are execution boundaries with direct access to code, credentials, networks, and artifacts. Ephemeral runners reduce the risk of malicious state persisting across jobs when instances are genuinely destroyed, yet still require image hardening, least privilege, and protection of exported data. Reused runners can meet specialized technical needs, but require workload partitioning, user/process/container isolation, state cleanup, integrity verification, and quarantine whenever a clean environment cannot be proven.

Select runners based on code trust level and required job permissions. Separate untrusted PRs from release/deploy, issue short-lived task-scoped credentials, restrict networks and caches, link every artifact to its runner/run ID, and verify teardown. When runner lifecycles are controlled from provisioning to destruction, pipelines reduce the chance of one job leaving privileges or state behind for the next.
