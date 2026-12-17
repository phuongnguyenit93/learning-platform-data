# Preventing Jobs from Accessing Host Metadata or Credentials

CI/CD runners execute code from repositories, pull requests, dependencies, and build scripts. Meanwhile, the host running the runner can hold assets far more valuable than anything a single job needs: cloud instance identities, agent credentials, SSH keys, runner control tokens, container runtime sockets, administrative details, and VM metadata endpoints. If an untrusted job reaches these resources, it can break out of workspace scope and wield the host's identity to read data or alter infrastructure.

Execution isolation must ensure job code sees only resources provisioned for that job. Running a command inside a container does not automatically create a secure boundary: containers may share the kernel, inherit host mounts, run with special privileges, use host networking, or reach metadata services over the network. Combine ephemeral runners, appropriate VM or container boundaries, least-privilege OS permissions, network restrictions, metadata service controls, and per-job credential management.

## 1. Why Host Metadata and Credentials Are Prime Targets

Runner hosts often carry identities to pull images, access registries, report status to the CI control plane, or fetch operational configs. In the cloud, VMs may carry attached instance profiles, managed identities, or service accounts. Platforms can expose this information via a metadata service. On self-managed machines, credentials may live in config files, environment variables, agent sockets, credential helpers, or local services.

If a job reads those credentials, the blast radius can extend far beyond the repository under build. For example, a runner token may allow registering or controlling runners; cloud credentials may allow reading object storage; the Docker socket may allow commanding the daemon to spawn privileged containers; host SSH keys may permit logging into other machines. A pull request test job can thus become an entry point for infrastructure compromise.

Assets requiring protection include:

- **VM metadata:** instance details, project/account IDs, zones, networks, identities, and temporary credentials.
- **Cloud credentials:** instance profiles, managed identities, service account tokens, access keys, and session credentials.
- **Runner credentials:** registration tokens, control-plane communication tokens, private keys, and agent config files.
- **Host authentication material:** SSH keys, credential helpers, kubeconfigs, cloud CLI files, certificates, and environment variables.
- **Privileged sockets and endpoints:** Docker/containerd sockets, SSH agent sockets, system management sockets, and local services.
- **Kernel/host information:** processes, namespaces, mounts, file descriptors, `/proc`, `/sys`, and system data revealing sensitive details.

Not all metadata is secret. Instance names or zones may merely be identifiers, yet metadata services sometimes also vend credentials usable for authentication. Evaluate both descriptive data and credential-retrieval capabilities from that endpoint.

## 2. Modeling Trust Boundaries on a Runner

A runner may comprise the host OS, runner agent, container runtime, job container, workspace, caches, networking, and granted credentials. Each component holds different rights. If jobs run directly on the host or can control the runtime, they can reach resources outside the container.

```mermaid
flowchart TB
    subgraph Host[Managed runner host]
      Agent[Runner agent and control credentials]
      Runtime[Container runtime / VM manager]
      HostCred[Host identity and credential files]
      Metadata[Metadata service / host-local endpoint]
      subgraph JobBoundary[Single-job execution boundary]
        Job[Build/test code]
        Workspace[Workspace and granted data]
      end
      Agent --> Runtime
      Runtime --> JobBoundary
      Job --> Workspace
    end
    Job -. must be blocked .-> HostCred
    Job -. must be blocked .-> Metadata
    Job -. must not control .-> Agent
    Job -. must not control .-> Runtime
```

The goal is to let jobs use their own workspaces, toolchains, dependencies, and credentials while blocking access paths to host identities, metadata, and the control plane. This boundary must exist across the filesystem, processes, network, and kernel privileges. Hiding files merely by omitting mounts into a container is insufficient if the container still runs privileged or can access host namespaces.

Explicitly classify each job's trust level. Pull requests from forks and code from unvetted contributors need the strictest isolation. Build jobs on protected branches may receive read dependency rights or scoped artifact write permissions, yet still need no host admin credentials. Deploy jobs may need a dedicated deployment identity, issued strictly to the deploy job rather than shared across the runner host.

## 3. Identifying Metadata and Credential Access Paths

Before hardening a runner, inventory every path a job could use to obtain credentials. Do not check only metadata endpoints. Host credentials can leak via file mounts, environment variables, process environments, sockets, or filesystem permissions.

| Access Path | Example | Key Control |
|---|---|---|
| Metadata over network | Cloud metadata service, link-local endpoints, or internal proxies | Block egress from jobs, restrict routes, harden metadata service, and test from the job's network namespace |
| Credential files | Cloud CLI files, kubeconfig, SSH keys, credential helpers | Never mount host home/credential directories; minimal file rights; dedicated per-job identity |
| Environment variables | Cloud access keys, agent tokens, service secrets | Do not inherit host environment into jobs; allowlist permitted variables |
| Processes and `/proc` | Environments or command lines of other processes | PID namespaces, user namespaces, OS permissions, and isolated runners |
| Sockets | Docker socket, containerd socket, SSH agent socket | Never mount host sockets into jobs; use narrow-privilege intermediaries if genuinely needed |
| Host mounts | `/`, `/run`, `/var/run`, home, config directories, or data volumes | Prohibit arbitrary host mounts; attach only per-job volumes |
| Kubernetes service accounts | Tokens auto-mounted inside runner Pods | Disable auto-mount if unneeded; separate service accounts and short-lived tokens |
| Agent credentials | Runner registration or control-plane tokens | Keep inside agent processes; share no filesystem/processes with jobs; rotate if suspected exposed |

Paths can combine. For instance, a container with no credential files might reach the metadata endpoint; or a job blocked from metadata directly might command the host Docker daemon to launch another container with broad mounts. Assess actual traversal paths rather than relying on assumptions about defaults.

## 4. Protecting the Cloud Metadata Service

Metadata services commonly provide VM information and may vend instance identity credentials. Platforms often use link-local addresses or internal endpoints; an endpoint not being Internet-public does not mean processes on the machine cannot reach it. Containers can reach the endpoint if network namespaces, routes, or proxies allow.

Combined defenses required:

- Never attach broad instance roles or managed identities to runners executing untrusted code.
- If runners require a cloud identity, create a dedicated identity with least privilege and explicit resource constraints.
- Enable the strongest metadata protection mode supported by the platform, such as requiring session/token mechanisms on metadata requests where available.
- Restrict hop limits/routes or container metadata reachability per provider mechanisms; never treat a single hop-limit setting as a complete boundary.
- Block job network namespaces from reaching metadata endpoints via firewalls or network policies when jobs do not need them.
- Avoid shared metadata proxies callable by any container; if proxying, authenticate callers and return only matching workload details.
- Never use `hostNetwork` or host network modes for untrusted jobs if doing so opens paths to host endpoints.
- Test directly from the container/job and network namespace running code, not merely from an admin host shell.

Example on AWS: requiring IMDSv2 mitigates certain unwanted metadata access patterns by requiring session tokens; hop limits and network isolation add layers for containers. IMDSv2 does not replace least-privilege IAM, runner isolation, or network path controls. If a job can obtain a valid IMDSv2 token over an allowed path, it can still wield the resulting credentials.

On other clouds, managed identities or metadata endpoints have distinct rules. Follow official provider hardening guidance and verify privileges attached to the machine identity. Never assume one cloud's endpoints, headers, or token mechanisms apply to another.

## 5. Never Grant Broad Host Identities to Runners Executing Untrusted Code

A runner shared across job types might carry an identity to pull images or write logs. If that identity holds broad permissions, any job able to reach those credentials inherits the machine's privileges. Better design separates host roles from workload identities.

For example, the host needs only minimal rights to register with the control plane or pull runner images. Build jobs needing to read dependencies receive short-lived package-read tokens. Publish jobs receive an identity scoped to writing the release namespace. Deploy jobs receive an identity scoped solely to deploying one app into one approved environment. Never share an instance role capable of reading every secret and deploying every service across all jobs.

If runners must hold a cloud identity to operate:

- Separate runner pools by trust level and mission.
- Assign distinct identities per pool rather than a shared admin role.
- Restrict host identity permissions strictly to required bootstrap/operational tasks.
- Prevent job processes from reading agent or host credentials.
- Issue business credentials via federation bound to job identity rather than the machine's default identity.
- Monitor API calls made by host identities to catch jobs exercising out-of-scope privileges.

## 6. Isolating Runners with Ephemeral Virtual Machines

For external pull request code, untrusted dependencies, or sensitive builds, ephemeral VM runners create stronger boundaries than containers sharing a kernel. Each job gets a fresh VM or machine environment from a clean image; after job completion, the environment is destroyed rather than reused.

This model lowers the risk of leftover data, processes, credentials, or kernel alterations from one job affecting the next. It also helps prevent jobs from reading the runner host's filesystem and processes. However, VMs still require proper configuration: no host volumes holding secrets, no broad metadata identities, no shared agent credentials, no open management networks, and no arbitrary host devices or sockets.

Required practices:

- Provision VMs from managed, patched images containing no long-lived credentials.
- Tag with job labels or IDs for lifecycle tracking and auditing.
- Allocate CPU, memory, disk, and network as needed.
- Use dedicated ephemeral identities per VM or job, scoped by repository/workflow where supported.
- Keep the runner agent control plane separated from processes running user code.
- Destroy VMs, temporary disks, and session credentials upon completion; verify cleanup success.
- Never turn snapshots of VMs containing job data or secrets into shared images.

Ephemeral runners do not eliminate every risk. A job can still exfiltrate data granted during execution or abuse its own valid permissions. Consequently, secrets, network egress, artifacts, and workload privileges must still be constrained.

## 7. Container Isolation and Reducing Kernel Privileges

Containers help standardize environments, yet share the host kernel. If a container runs privileged, holds broad capabilities, or mounts host paths, boundaries can break. For untrusted jobs, configure containers with least privilege.

Common controls:

- Run non-root and use user namespaces/rootless mode when supported by the platform.
- Drop all default Linux capabilities and add back only what is genuinely needed.
- Never use `--privileged`; avoid `CAP_SYS_ADMIN` and equivalent admin capabilities.
- Enable syscall-restricting seccomp profiles and appropriate AppArmor/SELinux policies.
- Use a read-only root filesystem; attach `tmpfs` or dedicated temporary volumes for writable directories.
- Cap CPU, memory, process count, and disk to limit the impact of buggy or malicious jobs.
- Never share host PID, IPC, or network namespaces.
- Never mount `/var/run/docker.sock`, the containerd socket, or host admin sockets.
- Never mount host home directories, credential stores, `/run`, `/etc`, or the root filesystem.
- Run containers with dedicated per-job filesystems and networks; destroy upon completion.

Illustrative Docker configuration example:

```sh
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp=ci-job-seccomp.json \
  --pids-limit 256 \
  --memory 4g \
  --cpus 2 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=512m \
  --network ci-job-net \
  --mount type=bind,src="$JOB_WORKSPACE",dst=/workspace,rw \
  ci-runner-job@sha256:APPROVED_DIGEST
```

This is an illustrative template; tailor it to toolchains and runtimes. `$JOB_WORKSPACE` must be a verified job-specific directory. The `ci-job-net` network requires an egress policy; merely naming a separate network does not automatically block metadata endpoints. Never add the Docker socket or host mounts as a "quick fix" for build errors without assessing actual permissions.

## 8. Never Share Docker or Container Runtime Sockets

The Docker socket typically allows clients to control a daemon running with high host privileges. If a job can send commands to the daemon, it can request creating new containers with broader mounts or permissions, reaching host assets. Therefore, mounting `/var/run/docker.sock` into a job grants sweeping power even if the job container runs non-root.

If pipelines need to build images, consider:

- Using builders running inside dedicated VMs or isolated build services.
- Using rootless BuildKit or builders with proper privilege boundaries.
- Scoping build permissions per job, limiting registries and networking.
- Preventing builders from sharing host control sockets with untrusted jobs.
- Using ephemeral daemons or builders, clearing state post-job.
- If remote build services are mandatory, authenticating clients, restricting permissions, and validating build sources.

Never assume a socket proxy is safe merely because it hides daemon APIs. Proxies need API allowlists, argument validation, and guarantees that no operation can spawn containers with host mounts, privileged mode, or host-equivalent rights. Prefer builders with clear isolation architectures over custom proxies.

## 9. Controlling Host Files, Processes, and Environment Variables

Jobs should not see runner account home directories, cloud CLI config files, SSH keys, or operational environment variables. Some CI tools pass the entire host environment into containers or run scripts directly under the agent account, risking accidental credential exposure.

Apply:

- Create a dedicated OS user for the agent; never use admin accounts.
- Separate agent processes from job processes using users, namespaces, VMs, or intermediary services.
- Pass environment variables via allowlist; never inherit the entire host environment.
- Never mount host home directories, `.ssh`, `.aws`, `.config`, kubeconfig, or credential stores.
- Restrict reading `/proc` and other processes using PID namespaces and OS settings.
- Never let jobs read agent file descriptors or sockets.
- Keep runner registration tokens and control-plane credentials inside the agent; never place them in workspaces or job environment variables.
- Clean workspaces and temporary files post-job, or destroy ephemeral environments.

Environment variables can leak via debug dumps, crash reports, child processes, or `/proc` depending on permissions and kernel settings. Never pass host secrets into job environments simply because a tool expects a variable of the same name. When jobs need business secrets, issue them independently via a secret manager with restricted scope.

## 10. Blocking Access to Host SSH Agents and Credential Helpers

SSH agent sockets let processes request the agent to sign authentication challenges without reading private keys. If a job mounts the socket, it can wield the host's SSH identity while the agent accepts requests. Likewise, Git credential helpers or cloud CLI caches can hand tokens to callers within the same user context.

Never share host SSH agent sockets, Git credential helpers, cloud CLI caches, or keychains with untrusted jobs. If a job needs to clone a private repository, issue a read-only token or short-lived credential scoped to that exact repository. If SSH is needed, create ephemeral keys or short-lived certificates with matching principals and command restrictions, then revoke them post-job. Never reuse the runner's administrative SSH keys to check out code across all jobs.

Check both socket mounts and environment variables pointing to sockets such as `SSH_AUTH_SOCK`. Unsetting the variable is insufficient if the socket remains mounted and discoverable. Conversely, omitting the socket while leaving credential files widely readable still causes leaks.

## 11. Protecting Kubernetes Service Accounts and Pod Identities

Runners may execute inside Kubernetes. Pods commonly have a service account identity; depending on configuration, tokens may auto-mount into the filesystem. If a job does not need to call the Kubernetes API, do not supply that token.

Controls:

- Set `automountServiceAccountToken: false` on pods/jobs needing no Kubernetes API access.
- Use separate service accounts for runner agents and jobs; never use node or namespace admin service accounts.
- When workload identity is used, scope trust to verified namespaces, service accounts, audiences, and workload identities.
- Issue short-lived projected tokens with exact audiences when jobs truly need the API.
- Enforce least-privilege RBAC; avoid `cluster-admin` and namespace-wide secret-reading permissions.
- Prohibit job pods from running `privileged`, using `hostPID`, `hostIPC`, `hostNetwork`, or mounting sensitive `hostPath`.
- Apply Pod Security Standards, admission policies, and `NetworkPolicy` per cluster capabilities.
- Separate namespaces or node pools between untrusted jobs and platform workloads.

Illustrative Pod spec for a job needing no Kubernetes API access:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: isolated-ci-job
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  containers:
    - name: job
      image: ci-job@sha256:APPROVED_DIGEST
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        limits:
          cpu: "2"
          memory: 4Gi
```

This is a baseline Kubernetes example; add workspace volumes, seccomp profiles, network policies, and cluster-specific fields. If the runner agent needs a service account token, run the agent in a separate workload and never expose the agent's token inside pods executing user code.

## 12. Restricting Network Egress from Jobs

Blocking metadata access over the network is a key element of isolation. Jobs generally need only a handful of services: source control, package registries, artifact stores, or test endpoints. If jobs can reach any address, they can attempt reaching metadata services, host management endpoints, or internal systems.

Design egress via allowlists:

- Permit only hosts and ports required for fetching source, dependencies, and reporting results.
- Block link-local ranges and cloud metadata endpoints from job network namespaces when unneeded.
- Block management networks, control planes, node management, and unrelated internal subnets.
- Prevent arbitrary DNS or shared proxies from becoming bypass routes to blocked addresses.
- Separate the runner agent's network from the job's network; the agent opens only required connections to the CI control plane.
- Log denied connections and alert when jobs repeatedly probe metadata or host endpoints.

Network policies must be enforced at the layer actually controlling traffic paths: host firewalls, hypervisors/vSwitches, CNI policies, egress gateways, or cloud network policies. An in-container firewall can be bypassed if the container can modify networking or uses host networking. Verify IPv4, IPv6, DNS, proxies, and runner routes.

Do not block only a single static metadata IP if the platform exposes alternate endpoints, proxies, or internal routes. Consult provider documentation to identify all access paths and test in live environments.

## 13. Separating the Runner Agent from Job Code

Runner agents typically hold tokens or certificates to register runners, pick up jobs, stream logs, and update status. If job code can read the agent's memory, config files, or sockets, it can hijack the runner or spoof other jobs.

Principles:

- Run the agent inside a user or service boundary separate from job processes.
- Keep control tokens inside the agent and never export them into job environments.
- Restrict agent privileges; use short-lived tokens or ephemeral registration mechanisms where supported.
- Block job access to agent configs, sensitive logs, sockets, or processes.
- Use ephemeral runners or automatically deregister and destroy runners after one job.
- Monitor new runner registrations, label changes, pool changes, and anomalous activity.
- Never run fork jobs on persistent runners holding privileges or data from other jobs.

If the platform requires agent and job on the same machine, use platform-supported isolation mechanisms and verify filesystem/process permissions. Running the agent under a different account alone may be insufficient if jobs run as root or can access host namespaces.

## 14. Partitioning Runners by Trust Level

Do not use one runner pool for every workload. Jobs from public pull requests, internal branch builds, artifact publishing, and production deployment have different trust levels and permissions. Partitioning runners enables matching network policies, identities, images, and storage.

| Runner Group | Workload Type | Required Boundaries and Privileges |
|---|---|---|
| Untrusted PR | Lint, tests, and scans on proposed code | Ephemeral runner, no release secrets, restricted egress, no shared cache with release |
| Trusted build | Builds on merged, protected commits | Dedicated VM/container, source read and build artifact write in isolated namespace |
| Release/signing | Provenance generation, signing, and publishing | Separate pool, constrained signer identity, never executes untrusted PR code |
| Deployment | Deploying verified artifacts | Ephemeral runner or dedicated deploy environment, short-lived credentials, approvals, environment-scoped rights |
| Runner administration | Updating agents, images, and runner configs | Platform team access only; accepts no ordinary build jobs |

Runner labels do not establish a security boundary if all jobs still run on the same host or share credentials. Verify how the scheduler selects runners, label governance rights, and whether jobs can request privileged pools. Never allow pull request inputs to select high-privilege runners.

## 15. Metadata Proxies and When Jobs Genuinely Need Metadata

Some workloads may need non-sensitive metadata, such as zone or instance ID for diagnostics. The simplest option remains passing needed values via controlled configuration rather than granting jobs full metadata endpoint access.

If metadata must be supplied via a proxy:

- Return only explicitly permitted fields; never proxy the entire metadata tree.
- Never forward credential or session-token retrieval endpoints.
- Authenticate calling workloads via dedicated identities; never rely solely on IP address.
- Restrict audience, namespace, job ID, or identity per policy.
- Block direct job access to the underlying metadata service.
- Audit requested fields, workload identity, and outcomes.
- Never allow the proxy to return host credentials to arbitrary containers.

Custom proxies add attack surface. Without a clear requirement and testing capability, deny metadata to jobs altogether. If the provider offers managed workload identity or metadata proxies with explicit caller policies, prefer those supported mechanisms.

## 16. Testing That Jobs Cannot Reach Host Resources

Never conclude a runner is secure from config files alone. Test with intentional verification jobs in non-production environments without real credentials. The goal is to confirm access paths are blocked while ensuring testing itself discloses no sensitive information.

Defensive checks can include:

- Confirming containers see no host home directories, credential directories, SSH keys, or agent config files.
- Confirming job environment variables hold no host credentials or control-plane tokens.
- Confirming jobs cannot open Docker/containerd sockets or other admin sockets.
- Confirming jobs do not use host PID/network/IPC namespaces or sensitive `hostPath` mounts.
- Confirming routes/network policies block metadata endpoints and management subnets as designed.
- Confirming service account tokens are not mounted when jobs need no Kubernetes API access.
- Confirming job processes cannot read agent process environments or file descriptors.
- Confirming subsequent jobs see no files, caches, processes, or credentials left over from prior runs.
- Confirming runners and volumes are destroyed or cleaned upon job completion.

Metadata testing should use a canary environment with no real privileges or dummy identities with negligible permissions. Verify endpoints are blocked via connection statuses and policy logs without printing metadata or credential contents into job logs. Never attempt fetching production credentials to prove reachability.

## 17. Monitoring and Detecting Anomalous Host Access Behavior

Monitoring must cover runner hosts, networks, and target services. A job might fail to retrieve metadata while still probing multiple endpoints or scanning for host sockets. Such behavior can indicate malicious code, compromised dependencies, or job misconfiguration.

Signals to watch:

- Connections from jobs to metadata addresses, link-local addresses, management subnets, or prohibited host endpoints.
- Attempts to open Docker/containerd sockets, SSH agent sockets, or out-of-workspace credential files.
- Anomalous changes to mounts, namespaces, capabilities, seccomp, or network settings.
- Jobs attempting to read `/proc` or other processes, or reach agent home/credential paths.
- Anomalous runner registrations, label/pool changes, or unrelated jobs co-located on one host.
- Host identity API calls inconsistent with the runner's role.
- Jobs attempting to embed credentials in artifacts, caches, or logs.

Logs must correlate repository, workflow, run ID, job ID, runner ID, and image digest. Never log raw secrets or tokens. Upon signs of compromise, isolate the runner, revoke potentially affected credentials, preserve necessary evidence, and assess co-located jobs on the same host or pool.

## 18. Responding When Host Metadata or Credential Access Is Detected

If a job read metadata containing credentials or host credential files, treat those credentials as potentially compromised. Stop the job and potentially affected jobs within the same boundary; revoke or rotate credentials on target systems; inspect API audit logs and determine actions executed.

Response procedure:

1. Quarantine the runner from the scheduler and network per procedure to stop new job assignments.
2. Record runner ID, host/VM identity, image digest, job/run IDs, and timestamps.
3. Revoke affected host credentials, metadata-issued sessions, or tokens; create replacement narrowly scoped identities.
4. Inspect cloud/IAM/registry/secret manager logs for anomalous access.
5. Identify other jobs on the same host, cache, volume, or runner pool that may have touched credentials.
6. Quarantine artifacts and caches created during the suspect window; verify provenance and contents.
7. Destroy or rebuild the runner from a clean image; fix networking, mounts, namespaces, and permissions before returning to the pool.
8. Rerun isolation checks with canary identities; reopen the pool only once controls pass.
9. Document root cause, credential copies, revocation actions, and verification results.

If the credential belonged to a host identity shared across multiple services, evaluate every resource within its reach. If a runner agent token leaked, investigate unauthorized runner registrations, label changes, and potential control over other jobs. Do not rotate only cloud credentials if the leak vector was the runner control plane.

## 19. Checklist for Designing Runners Without Host Metadata Access

Before allowing untrusted jobs to run on runners, verify:

- [ ] Hosts hold no broad cloud identities or unnecessary administrative credentials.
- [ ] Metadata services are blocked from job network namespaces unless required.
- [ ] Provider metadata protections are enabled and properly configured; no single-layer reliance.
- [ ] Jobs cannot use host network, host PID/IPC, or sensitive host mounts.
- [ ] Containers run non-root, non-privileged, drop capabilities, and restrict syscalls appropriately.
- [ ] Docker/containerd sockets and administrative sockets are never shared with jobs.
- [ ] Host home, SSH, cloud CLI, kubeconfig, and credential stores are unmounted.
- [ ] Host environments and process/agent credentials are never passed to jobs.
- [ ] Kubernetes service account token auto-mount is disabled when unneeded; RBAC and workload identity are constrained.
- [ ] Runner agents are isolated from job code, and control-plane credentials cannot be read from jobs.
- [ ] Runners, workspaces, caches, and volumes are partitioned by trust level; sensitive jobs use ephemeral environments.
- [ ] Network egress permits only required endpoints and logs denials.
- [ ] Canary tests verify host/metadata paths are blocked without exposing credentials.
- [ ] Monitoring, runner isolation, and credential revocation workflows exist for anomalous access detections.

## 20. Guiding Principles

Treat metadata services, host identities, runner agent credentials, config files, and administrative sockets as host assets. Jobs may access only resources explicitly granted for their tasks. For untrusted code, prefer ephemeral VM runners; when using containers, restrict kernel rights, prohibit privileged mode and host mounts, separate namespaces, and never share runtime sockets or host credentials.

Block metadata endpoints and management networks from jobs using network controls at the right layer, while enforcing provider metadata hardening and minimal machine identities. Isolate agents from job processes, issue business credentials via federation or secret managers scoped to job identity, and test from the actual execution environment. When a job is found reaching host credentials, revoke credentials, quarantine the runner, inspect logs, and rebuild clean environments before restoring service.
