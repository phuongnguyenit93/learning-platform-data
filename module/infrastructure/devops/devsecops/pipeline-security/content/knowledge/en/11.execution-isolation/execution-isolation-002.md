# Boundaries Between Jobs, Runners, and Physical Hosts

In a CI/CD pipeline, a workflow typically consists of multiple jobs: code checks, builds, security scans, packaging, artifact signing, and deployment. Jobs may run on the same runner, in different VMs on the same host, in containers sharing a kernel, or on independent physical machines. Each arrangement establishes a different level of isolation.

A job may run code supplied by a pull request, install dependencies, read a workspace, and receive tokens to call APIs. If that job shares accounts, kernel, host filesystem, cache, network, or credentials with another job, untrusted code can affect subsequent workloads. If multiple VMs run on the same physical machine, the hypervisor and host management platform become critical protective layers. If runners are administered from a control plane that a job can reach, compromising a runner can lead to configuration tampering or picking up additional jobs.

When designing CI/CD, three questions must be answered: **which other jobs can a job impact; to what extent can a runner impact the host and other runners; and how are the physical host and virtualization layer protected**. Containers, VMs, and physical machines provide different isolation levels. No single layer replaces separating identities, networks, data, administrative privileges, and machine lifecycles.

This lesson focuses on the boundaries between jobs, runners, and physical hosts in CI/CD pipelines. It covers threat modeling, selecting isolation mechanisms, protecting hosts/hypervisors, separating data and credentials, managing runner lifecycles, monitoring, and testing.

## Learning Objectives

After this lesson, learners can:

- Distinguish boundaries between process/job, container, VM, runner host, hypervisor, and physical server.
- Identify risk propagation paths when multiple jobs or runners share resources.
- Select isolation levels aligned with code origin, privilege level, and workload impact.
- Design ephemeral runners, dedicated VMs, or dedicated hosts for high-risk jobs.
- Protect hosts, hypervisors, control planes, firmware, and out-of-band management channels.
- Isolate workspaces, caches, networks, secrets, and workload identities across jobs.
- Establish scheduling policies so jobs run only on runners matching their trust tier.
- Test and monitor isolation boundaries, detect drift, and respond to runner/host incidents.

## 1. Execution Layers and Security Boundaries

### From Job to Physical Server

A pipeline may span multiple layers:

1. **Job and process:** commands, scripts, actions, plugins, and dependencies executing within a single run.
2. **Container:** a group of processes with dedicated namespaces, filesystem views, and resource limits, typically sharing the host kernel.
3. **VM:** a guest operating system with its own kernel, running on a hypervisor or virtualization platform.
4. **Runner host:** the machine or VM running the runner agent, accepting jobs, and managing workspaces, runtimes, and networking.
5. **Hypervisor and management plane:** the layer creating, booting, attaching devices, configuring networking, and managing VMs.
6. **Physical server:** CPU, memory, storage, firmware, BMC, and networking/virtualization hardware.

Not every platform uses all of these layers. Hosted runners may run on provider-managed infrastructure; self-hosted runners may run directly on bare-metal machines, inside VMs, or inside containers. Determine the actual architecture before assessing isolation levels.

### Job Boundaries

Job boundaries determine whether one job can read, modify, or affect another job's data and processes. If multiple jobs run under the same user on the same host, creating separate workspaces may not prevent access to processes, temporary files, sockets, or shared credentials.

Questions to verify:

- Does the job run under a dedicated user or a shared service account?
- Can processes from a previous job persist after the job finishes?
- Can a job read the environment or command line of other processes?
- Are workspaces, home directories, temp, and caches separated by ACLs/permissions?
- Can the job access a shared Docker socket, agent socket, or credential helper?
- Can the job modify binaries or configurations that subsequent jobs will use?

### Runner Host Boundaries

Host boundaries determine how much a workload in a container or VM can impact the operating system and other workloads on the runner host. Resources requiring protection include:

- The kernel, hypervisor, or container runtime.
- Host filesystem, mount points, and devices.
- Network interfaces, routes, firewalls, and DNS.
- Runner agent processes and administrative services.
- Machine credentials, metadata endpoints, and machine identity.
- Leftover caches, image layers, volumes, and data.
- Boot configurations, services, scheduled tasks, and administrative tools.

If the runner host is compromised, workflow-level controls alone are generally insufficient to prevent an attacker from affecting other jobs on the same host.

### Physical Server Boundaries

When multiple VMs run on the same physical machine, they rely on the hypervisor, firmware, CPU, memory, storage controllers, and network fabric. A flaw at this layer can affect multiple VMs even though each VM has its own kernel and filesystem.

Consider:

- Is the hypervisor patched and administered independently?
- Are VMs for low-trust workloads placed on the same host as privileged workloads?
- Does the host have access to storage or networks across multiple trust tiers?
- Is the BMC/management interface isolated from job networks?
- Are mechanisms in place to detect changes to firmware, boot configurations, and host images?
- Does the provider supply evidence regarding isolation, host maintenance, and tenant separation?

## 2. Threat Model for Resource Sharing

### Low-Trust Jobs Impacting Privileged Jobs

Pull requests from forks or unreviewed branches can execute arbitrary scripts. If that job runs on a runner shared with release jobs, risk paths can include:

- Reading leftover credentials or files from a previous job.
- Poisoning caches, tool directories, or image layers used by subsequent jobs.
- Modifying binaries in `PATH` or the runner agent configuration.
- Leaving behind background processes, scheduled tasks, or services.
- Accessing administrative sockets or metadata endpoints.
- Using the runner's network routes to reach registries or internal services.
- Altering artifacts, test reports, or data trusted by release jobs.

A successful job does not prove the runner has been cleaned. Malicious code can persist outside the workspace or alter host configuration.

### Container Escape and Shared Kernel Risks

Containers provide namespaces and resource limits, yet multiple containers still share the host kernel. A kernel vulnerability or insecure runtime configuration can breach the boundary between container and host.

Risk-increasing configurations include:

- Running containers in privileged mode.
- Sharing host PID, network, or IPC namespaces unnecessarily.
- Mounting the host filesystem or broad administrative directories.
- Allowing access to the Docker/container runtime socket.
- Granting unnecessary Linux capabilities.
- Running processes as root inside a container without appropriate user namespaces.
- Disabling seccomp, AppArmor, SELinux, or equivalent protections.
- Sharing writable volumes between jobs of different trust tiers.

Containers suit many workloads, but should not be treated as the sole boundary when running untrusted code alongside high-privilege workloads on the same kernel.

### VM Escape and Hypervisor Risks

VMs have their own kernels and typically create stronger boundaries than containers, yet still depend on the hypervisor, virtual devices, guest tools, virtual networks, and management plane. A hypervisor or emulated device vulnerability can affect the host or other VMs.

Risks to manage:

- Unpatched hypervisor and host OS.
- Unnecessary virtual devices or guest integrations enabled.
- Overly permissive shared folders, clipboard, USB passthrough, or device passthrough.
- Snapshots and image templates containing credentials or sensitive data.
- Management APIs reachable from the runner network.
- Reused VMs without properly wiping state, disk, or memory residue.

Dedicated VMs reduce the shared-kernel risks of containers, but do not eliminate the need to protect the host and hypervisor.

### Physical Layer and Side-Channel Risks

In multi-tenant environments, workloads may share CPU, memory bus, caches, storage, or networking. Some hardware-layer risks may not manifest as conventional filesystem access. The suitability of mitigations depends on the platform, CPU, hypervisor, and security requirements.

For workloads with strict isolation requirements, evaluate placement policies, dedicated hosts, confidential computing, or hardware protections supported by the provider. Do not claim a dedicated VM equals a dedicated physical host without evidence of placement.

## 3. Choosing Isolation Mechanisms by Risk Level

### Comparing Models

| Model | Primary Boundary | Suitable Use Cases | Limitations to Evaluate |
|---|---|---|---|
| Multiple processes on same runner | User, process, and filesystem permissions | Internal jobs in same trust tier without sensitive data | Shares kernel and host; misconfigured permissions allow cross-access |
| Dedicated container per host | Namespaces, cgroups, runtime policies | Standard builds/tests with strict configuration | Shares kernel; host sockets, mounts, and capabilities can break boundaries |
| Dedicated VM per job | Guest kernel and virtual hardware | Untrusted code or jobs with differing privileges | Depends on hypervisor, host, virtual devices, and management plane |
| Ephemeral VM per job | Dedicated VM plus short lifecycle | PRs, risky builds, or jobs needing clean state | Requires trusted images, secure bootstrap, and proper teardown |
| Dedicated physical host | Dedicated machine and OS | Highly sensitive workloads or strict dedicated placement needs | Higher cost, operations, patching, and host management overhead |
| Hosted isolated runner | Provider-managed isolation | Jobs needing service-managed ephemeral environments | Must understand provider isolation guarantees, execution regions, logs, and admin access |

No option fits every job. Determine code trust level, supplied secrets, cloud permissions, data classification, and impact if the runner is compromised.

### Reference Decision Matrix

| Code/Job Source | Permissions | Reference Isolation Mechanism |
|---|---|---|
| Pull request from fork | No secrets, minimal read token | Ephemeral runner; dedicated VM if on self-hosted shared host |
| Build from merged revision | Read source, write build artifacts | Per-job container/VM, isolated cache |
| Artifact scan | Read artifact permissions | Dedicated runner or restricted container, no deploy credentials |
| Signing/release | Signing or release registry write permissions | Dedicated VM/host per risk level, separate identity and signing service |
| Deploy staging | Staging update permissions | Dedicated runner or ephemeral VM, network restricted to staging |
| Deploy production | Sensitive production permissions | Dedicated pool/VM, approvals, short-lived identity, controlled host placement |
| Runner/hypervisor admin | Platform control permissions | Separate management environment; never runs application workflows |

This is a starting point. Organizations may require higher tiers based on data classification, regulations, or threat models.

## 4. Designing Execution Flows with Clear Boundaries

### Never Transition Directly from Untrusted to Privileged Jobs in the Same Environment

A pipeline architecture should separate stages:

```mermaid
flowchart TD
    PR["Pull request / unreviewed code"] --> PRR["Ephemeral runner, low trust"]
    PRR --> PRTEST["Tests and lint without secrets"]
    MERGE["Accepted revision"] --> BUILD["Dedicated build runner"]
    BUILD --> ART["Immutable artifact + provenance"]
    ART --> SCAN["Read-only scan runner"]
    SCAN --> GATE{"Security gate"}
    GATE -->|Pass| APPROVAL["Environment approval"]
    GATE -->|Fail| HOLD["Quarantine artifact / investigate"]
    APPROVAL --> DEPLOY["Dedicated deploy runner"]
    DEPLOY --> PROD["Production"]
    PRR -. "No shared host, cache, or credentials" .-> DEPLOY
```

Pull request jobs do not need release registry write access or production access. Artifacts pass through a store with explicit permissions, immutable digests, and provenance; deploy jobs fetch the exact artifact that passed the gate.

### Use the Control Plane to Decide Where Jobs Run

Do not let workflows self-select privileged machines purely via labels. The control plane must enforce:

- Which repositories and workflows may use each runner group.
- Which triggers and refs are allowed on privileged pools.
- Environment approvals and policies prior to job dispatch.
- Runner images, trust tiers, and network policies.
- Permissions to create, modify, delete, or move runners between groups.
- How workload identities are bound to jobs.
- Conditions for destroying runners after job completion.

If a contributor can edit a pull request workflow to request a production runner, an `if` condition inside that file is not a sufficient boundary. Runner authorization must be enforced outside the untrusted revision.

### Separating Runner Groups and Placement

Runner groups should reflect trust boundaries and privileges, not merely OS or architecture. For privileged workloads:

- Use dedicated groups with repository/workflow allowlists.
- Separate networks and identities per environment.
- Use dedicated images that are scanned and signed.
- Do not co-locate PR runners on the same host as release runners if the risk is unacceptable.
- If dedicated hosts are required, verify placement at the infrastructure layer rather than inferring it from labels.

## 5. Protecting Runner Hosts and the Virtualization Layer

### Hosts Must Be Administered as Security Assets

Runner hosts have code execution privileges and therefore require a dedicated baseline:

- Supported, patched operating system and kernel.
- Version-pinned and updated runner agent and container runtime.
- Unnecessary services, ports, and packages removed.
- Job accounts have no host administrative privileges.
- Filesystem, workspace, cache, and temp have separate permissions.
- Firewall and egress allow only required connections.
- Host credentials and machine identity have minimal scope.
- Logs shipped off-host with dedicated write permissions.
- Configuration managed as code or via configuration management.
- Drift detected and out-of-policy modified runners quarantined.

Do not allow workflow jobs to install kernel modules, alter firewall rules, or modify the agent. Perform these actions through a separate administrative pipeline.

### Protecting the Hypervisor and Host Management

For VM-based runners, the hypervisor and management plane must be protected independently:

- Only approved administrators can access the management API.
- Never expose the hypervisor management interface to job networks or the Internet.
- Use MFA, separate roles, and auditing for administrative actions.
- Patch the hypervisor, host OS, firmware, and virtual devices per SLA.
- Disable unnecessary virtual devices, guest integrations, and passthrough.
- Separate the management network from workload networks.
- Restrict permissions to create snapshots, clone, attach disks, or modify VM metadata.
- Protect image templates and snapshots from unauthorized modification or reading.
- Monitor placement, migration, and host changes for privileged VMs.

Never store hypervisor admin credentials inside a runner guest. If a guest is compromised, those credentials must not be available for job code to read.

### Protecting Firmware and Out-of-Band Management Channels

Physical machines may have a BMC or out-of-band management interface to control power, console, and firmware. These interfaces carry very high privileges and must not sit on networks reachable by jobs.

- Place BMCs on an isolated management network.
- Restrict access to strongly authenticated administrators.
- Change default credentials and rotate them per procedure.
- Update firmware and verify release origins.
- Audit logins and console/firmware operations.
- Restrict access to storage, virtual media, and remote consoles.
- Verify secure boot and integrity measurements where supported by the platform.

If hardware is not managed directly, require the provider to document protections for BMCs, firmware, host lifecycles, and tenant separation.

## 6. Properly Isolating Containers and VMs

### Containers Require Restricted Configurations

When using containers for jobs, verify:

- Unprivileged user inside the container.
- Capabilities dropped, adding back only required ones.
- `no-new-privileges` and an appropriate seccomp profile.
- AppArmor or SELinux enabled per baseline.
- Read-only root filesystem if supported by the workload.
- Mount only required workspaces; never mount host root or administrative sockets.
- CPU, memory, PID, and disk quotas enforced.
- Appropriate network namespace and egress policy.
- Images pinned by digest and origin verified.
- Containers destroyed after the job; temporary volumes deleted.

Illustrative example:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=256 \
  --memory=4g \
  --cpus=2 \
  --tmpfs /tmp:rw,noexec,nosuid,size=128m \
  --network=ci-egress \
  registry.example/ci/build@sha256:<VERIFIED_DIGEST>
```

Examples must be tailored to tooling and runners. Never add privileged mode, host namespaces, or the Docker socket to fix permission errors without evaluating the expanded boundary. If a job needs to build other containers, use an isolated builder/daemon.

### VMs Require Device and Integration Restrictions

VMs may share CPU, memory, and storage backends with other VMs. To reduce risk:

- Create VMs from immutable images with signatures or provenance.
- Disable shared folders, clipboard, USB passthrough, or guest integrations unless required.
- Restrict virtual devices and host access rights.
- Use isolated virtual networks and firewalls between trust tiers.
- Prevent guests from reaching hypervisor management endpoints.
- Configure secure boot and disk encryption as supported by the platform.
- Provision per-job disks/volumes; delete or destroy them upon completion.
- Never reuse snapshots containing previous job data or credentials.
- Update guest tools and agents per schedule.

### When a Dedicated Physical Machine Is Required

A dedicated physical host may fit when workloads demand strong isolation, consistent performance, specialized devices, or specific placement policies. However, dedicated machines are only meaningful if:

- The host does not simultaneously run low-trust workloads.
- Host administrative privileges are separated from jobs.
- Storage and networking do not bridge into other pools.
- Firmware, BMCs, and hypervisors are managed.
- Patching, monitoring, incident response, and secure disposal are in place.
- Evidence of actual placement exists from the provider or management system.

A dedicated physical machine does not automatically eliminate risks from credentials, workflows, or malicious dependencies. Jobs still require least privilege and data separation.

## 7. Separating Workspaces, Caches, Volumes, and Artifacts

### Workspaces and Temporary Storage

Each job requires its own workspace and temporary storage. Do not rely on deleting the checkout directory as proof of a clean machine.

- Use dedicated users or separate VMs for jobs across trust tiers.
- Create a fresh workspace for every run.
- Restrict ACLs/permissions on home, temp, and tool directories.
- Clear credential files, token caches, SSH agent sockets, and cloud configs.
- Terminate child processes and services spawned by the job.
- Destroy temporary disks/volumes or recreate VMs after the job.
- Ship audit logs outside the runner.
- Never include debug files or dumps containing secrets inside artifacts.

### Cache Is Data That Can Be Poisoned

Caches are commonly shared for speed, yet can store binaries, packages, compiler outputs, and metadata produced by jobs. Never let low-trust jobs write caches consumed by privileged jobs.

- Partition namespaces/cache keys by repository, trust tier, and toolchain.
- Never share writable caches between PRs and releases.
- Verify the integrity of executable contents.
- Never cache secrets, tokens, or credential helpers.
- Restrict write permissions and retention periods.
- Purge relevant caches when a runner or dependency is suspected of compromise.

### Artifacts Are Controlled Handoff Channels

Artifacts should be stored in a registry or artifact store with dedicated permissions, immutable digests, and provenance. Downstream jobs fetch the exact digest accepted by the security gate. Do not use workspaces, shared folders, or multi-VM volumes as artifact transfer channels across trust tiers.

If an artifact is altered after scanning, digest/provenance verification must fail before deployment. Mutable tags are insufficient to prove an artifact remains the inspected content.

## 8. Separating Networks and Identities Across Layers

### Job Networks Must Not Administer Hosts

Establish network policies by trust tier:

- PR runners access only needed SCM, approved dependency registries, and test services.
- Build runners access source, dependency proxies, and build artifact namespaces.
- Scan runners only read artifacts and submit scan results.
- Release runners access signing/publishing services with narrow scope.
- Deploy runners access only target environment APIs.
- Runner host/hypervisor management resides exclusively on the management network.

Block jobs from accessing host cloud metadata endpoints, hypervisor APIs, BMCs, management subnets, and unnecessary internal services. Egress proxies or allowlists provide visibility and restrict outbound connections.

### Separating Machine Identity and Workload Identity

The host/agent machine identity needs minimal permissions to register the runner, fetch jobs, or report status. The job's workload identity must be scoped specifically per repository, workflow, ref, and environment.

Do not allow every process on a host to obtain broad cloud roles simply because the runner host requires management permissions. For VMs, avoid attaching a shared privileged instance role accessible to every job inside the guest. Use federation/short-lived tokens whenever possible, with specific issuers, audiences, and claims.

### Separating Secrets by Job and Environment

Secrets must not reside inside images, snapshots, templates, shared volumes, or host profiles. Issue secrets when needed via a secret manager or workload identity, with minimal scope and lifetime. PR jobs do not receive production secrets. Deploy jobs do not receive signing keys or secrets of unrelated workloads unless required.

## 9. Runner and Host Lifecycle

### Ephemeral Runners

Ephemeral runners are provisioned for a single job or short run and then destroyed. This model reduces the risk of residual data, background processes, and drift. To implement safely:

1. Create runners from verified images.
2. Issue short-lived registration credentials.
3. Assign runners to groups via control plane policies.
4. Issue workload identities only when the job starts and meets conditions.
5. Revoke credentials when the job finishes or is canceled.
6. Ship logs and metadata off-host.
7. Destroy the VM, disks, volumes, and temporary network resources.
8. Confirm the runner is removed from the pool and can no longer receive jobs.

If using long-lived hosts, ensure a reliable reset or rebuild mechanism before running higher-trust jobs. Simple cleanup scripts cannot guarantee removal of all processes, credentials, or host modifications.

### Managing Images and Snapshots

Runner images, VM templates, and snapshots are supply chain components:

- Manage source definitions in reviewed repositories.
- Pin base images, packages, and guest tools.
- Scan for vulnerabilities and generate SBOMs and provenance.
- Sign images or issue attestations per policy.
- Restrict write access to registries/template stores.
- Never store secrets or job data in images/snapshots.
- Promote verified digests to corresponding pools.
- Track older images and revoke them when vulnerabilities arise.

Do not clone a VM currently executing a job and use the clone for a workload of another trust tier without verifying memory, disk, credential, and network state.

### Secure Disposal and Hardware Reuse

When hosts or disks are reused, sanitize data according to classification levels and platform requirements. For encrypted storage, manage key lifecycles and destroy keys per procedure. For physical storage devices, apply secure erase procedures or provider disposal processes. Never treat deleting files inside a guest as proof that data no longer exists in snapshots, backups, or storage backends.

## 10. Governance and Separation of Control Privileges

### Separating the Control Plane from the Data Plane

The control plane manages runner registration, scheduling, images, networking, identity, and policies. The data plane executes jobs. Jobs must never have permissions to alter the control plane or control hosts/hypervisors.

- Use dedicated administrative identities for the runner platform.
- Enable MFA and require approval for sensitive changes.
- Restrict who can add repositories to runner groups.
- Protect administrative and image-build workflows.
- Never place management tokens in job environments.
- Write audit logs for runner creation/deletion, image changes, group changes, and network updates.
- Separate log-editing privileges from job-execution privileges across distinct roles.

### Protecting Administrative APIs

The runner agent needs to connect to the control plane, but code inside the job must not call administrative APIs using the agent's credentials. Verify:

- Are agent credentials isolated from job processes?
- Are agent control sockets or pipes reachable from the workspace?
- Do registration tokens have appropriate lifetimes and scopes?
- Can a job request new runners or change groups?
- Does network policy block guests from reaching management APIs?
- Do APIs log principals and request IDs?

If the product does not isolate the agent and job strongly enough, consider per-job VMs or dedicated hosts, or another runner architecture that satisfies isolation requirements.

## 11. Monitoring and Incident Response Across Layers

### Data to Record

To investigate an incident, logs must correlate:

- Workflow run ID, job ID, repository, ref, and actor.
- Runner ID, group, image digest, and host/VM identifier.
- Container ID or VM ID if applicable.
- Machine identity and workload principal.
- Artifact digest, provenance, approvals, and deployment ID.
- Network connections to sensitive services.
- Timestamps of runner, disk, and volume creation/destruction.
- Changes to hosts, hypervisors, images, and the control plane.

Never write tokens, secrets, or private keys to logs. Logs must be shipped off-runner to a system with separate write permissions and tamper-resistance controls.

### Essential Alerts

- PR jobs executing on runners/hosts reserved for production.
- Two different trust tiers sharing a host or writable cache outside policy.
- Containers launched with privileged mode, host namespaces, or unapproved host sockets.
- VMs accessing the management network or hypervisor API.
- Runner hosts exhibiting drift, persistent processes post-job, or unrevoked credentials.
- Host/VM placement changing outside maintenance windows.
- Images/templates mismatching approved digests.
- BMCs or management interfaces accessed from unauthorized networks.
- Deployed artifacts mismatching scanned and approved digests.

### Layered Response

When a job compromise is suspected:

1. Terminate the job and revoke the workload identity/session.
2. Isolate the container/VM from the network.
3. Identify the host and other jobs that ran on that host.
4. Assess potentially impacted caches, workspaces, volumes, and artifacts.
5. If host compromise is indicated, halt all scheduling on that host.
6. Revoke potentially exposed machine identities and administrative credentials.
7. Preserve off-host logs and necessary forensic evidence.
8. Rebuild hosts/VMs from verified images after investigation steps complete.
9. Inspect the hypervisor/control plane if there are signs of guest escape.
10. Rebuild and verify affected artifacts; redeploy as required.

If hypervisor or management plane compromise is suspected, do not merely recreate a single guest VM. Isolate the host, inspect co-located VMs, check management credentials, and follow platform incident response procedures.

## 12. Example: Migrating from Shared Containers to Ephemeral VMs for Pull Requests

Suppose multiple repositories run pull requests on container runners sharing a Linux host. Other jobs on the host have permissions to read internal artifacts and access staging. The goal is to separate untrusted code from internal workloads.

Plan:

1. Create a dedicated runner group for pull requests from forks and unreviewed branches.
2. Provision ephemeral VMs from pinned, scanned, and signed images.
3. Run jobs under an unprivileged user; provide no cloud identities or production secrets.
4. Configure networking to permit only required SCM and dependency proxies.
5. Do not mount the Docker socket, host filesystem, or management endpoints into VMs.
6. Use per-job workspaces, disks, and caches.
7. After job completion, revoke registration/workload credentials, ship logs off-host, and destroy the VM/disks.
8. Keep internal build jobs on a separate pool with distinct identities and artifact namespaces.
9. Verify scheduling policies reject PR requests targeting production runners.
10. Monitor job failure rates, VM provisioning latency, and blocked events to tune operations.

If an artifact produced by a PR must be inspected, route it through a dedicated store with read-only permissions and explicit digests. Never allow deploy jobs to directly consume artifacts that were not rebuilt or verified inside a trusted pipeline.

## 13. Testing Job, Runner, and Host Boundaries

Execute in staging or a test pool. Tests must demonstrate that policies at the control plane, host, and hypervisor are actually enforced.

| Test Scenario | Expected Result |
|---|---|
| PR requests production runner group | Control plane rejects scheduling |
| Job attempts to read another job's workspace or temp files | Permissions/ACLs block access |
| Job attempts to access process environment of another user | Operating system prevents access |
| Container attempts to access unmounted host socket or host root | Access denied |
| Container attempts to use an ungranted capability | Runtime/kernel denies operation |
| VM guest attempts to access hypervisor management API | Network/identity policy blocks access |
| Runner guest attempts to access BMC or management subnet | Firewall blocks and logs event |
| Previous job leaves behind processes or credentials | Runner is destroyed or reset before reuse |
| Two trust tiers share a writable cache | Policy prevents sharing or integrity check fails |
| VM snapshot contains secrets or job data | Image scan/inspection detects issue; snapshot is not promoted |
| Host drifts from baseline | Detection alerts and host is quarantined |
| Artifact digest changes after security gate | Deploy gate rejects artifact |
| Runner flagged as compromised | Receives no new jobs; associated credentials revoked |

### Acceptance Criteria

- Every job has a defined trust tier and privilege tier.
- Isolation mechanisms match code origin, secrets, privileges, and impact.
- Low-trust jobs do not share hosts/kernels with privileged workloads when risk is unacceptable.
- Runner hosts and hypervisors are administered outside job execution flows.
- Management networks, BMCs, metadata endpoints, and the control plane are unreachable from jobs.
- Workspaces, caches, volumes, secrets, and artifacts are separated by trust tier.
- Ephemeral runners are destroyed along with disks/volumes/credentials after jobs.
- Images/templates have digests, SBOMs, provenance, and update processes.
- Audit logs correlate jobs, runners, hosts, principals, and artifacts.
- Incident response procedures distinguish incidents in jobs, runner hosts, and hypervisors.
- Scheduling, filesystem, network, identity, and artifact tests all pass.

## 14. Execution Boundary Review Checklist

- [ ] Documented actual architecture from job to container/VM, runner host, hypervisor, and physical machine.
- [ ] Identified which workloads share kernels, hosts, storage, networks, and caches.
- [ ] Pull requests and unreviewed code run in a separate trust tier.
- [ ] Runner group authorization is enforced at the control plane, not solely via labels or workflow conditions.
- [ ] Privileged jobs use dedicated VMs/hosts/runner groups and identities per risk level.
- [ ] Containers lack privileged mode, host sockets, host namespaces, or out-of-policy broad mounts.
- [ ] VMs have no unnecessary shared folders, guest integrations, or passthrough.
- [ ] Hypervisor management and BMCs reside on an isolated management network.
- [ ] Hosts, hypervisors, firmware, runner agents, and images are patched, scanned, and monitored.
- [ ] Workspaces, temp, caches, volumes, and artifacts are separated by trust tier.
- [ ] Machine identity and workload identity are separated; credentials have minimal scope and lifetime.
- [ ] Ephemeral runners are destroyed along with disks/volumes and credentials after jobs.
- [ ] Logs correlate jobs, runners, hosts, principals, artifact digests, and deployments.
- [ ] Alerts exist for cross-access, drift, anomalous placement, and administrative actions.
- [ ] Boundaries tested from job to host and from guest to hypervisor.

Boundaries between jobs, runners, and physical hosts must be designed as interconnected defense layers. Process or container isolation helps contain partial blast radius; VM and host placement create stronger boundaries; hypervisors, firmware, and the management plane protect the underlying infrastructure. When scheduling, identity, networking, storage, runner lifecycles, and auditing all align with trust tiers, a compromised job struggles to spread to other workloads or higher-privilege release stages.
