# CI runner: protecting the pipeline execution environment

A CI runner is a machine, container, pod, or worker process that receives jobs from a Continuous Integration/Continuous Delivery (CI/CD) system and executes steps such as checking out source code, installing dependencies, building, testing, scanning, packaging artifacts, and deploying applications. Runners typically have permission to read repositories, access package registries, retrieve secrets, call cloud APIs, and connect to internal systems. Therefore, the runner is a high-privilege execution point in the software supply chain.

CI runners expand the **development and CI/CD attack surface** because they execute code fetched from repositories, pull requests, dependencies, build scripts, and pipeline definitions. A compromised runner can expose credentials, tamper with artifacts, inject code into builds, access internal networks, or use pipeline identities to alter production infrastructure. Risk is especially high when runners are shared across multiple repositories or jobs with different trust levels, retain persistent workspaces/caches, or hold overly broad cloud permissions.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, runners must be inventoried by owner, infrastructure type, repository/project scope, job trust level, identity, secrets, network, cache, artifacts, and lifecycle. The goal is to ensure untrusted code executes in an isolated environment, credentials are provisioned strictly for the right job and moment, artifacts have verifiable provenance, and runners can be replaced and revoked rapidly when compromise is suspected.

## 1. What is a CI runner?

A CI runner is the component that executes jobs orchestrated by a CI/CD platform. The platform typically stores pipeline definitions, receives events from source control, queues jobs, and dispatches them to eligible runners. The runner downloads source, runs commands, and returns status/logs/artifacts to the platform.

A job may perform:

- Checking out branches, commits, or pull requests.
- Installing compilers, SDKs, packages, and toolchains.
- Running unit tests, integration tests, linting, and static analysis.
- Building container images, packages, or binaries.
- Scanning dependencies, secrets, licenses, and container images.
- Generating SBOMs, signing artifacts, or issuing provenance/attestations.
- Pushing packages/images to registries.
- Deploying applications or infrastructure via cloud/APIs.
- Running migrations, smoke tests, or release automation.

A runner is therefore not merely a build machine. It is a principal capable of executing code and exercising the privileges granted by the pipeline. If a job runs externally controlled code, every credential, file, network route, and process accessible to that job must be treated as an asset at risk of abuse.

### 1.1. Types of runners

| Type | Characteristics | Risks to assess |
|---|---|---|
| Provider-managed hosted runner | Provider allocates machines/VMs or execution environments per job | Cross-job isolation, image lifecycle, execution region, default permissions, and provider-retained data |
| Self-hosted persistent runner | Organization operates long-lived runner machines | Workspaces, processes, credentials, caches, and configurations can persist across multiple jobs |
| Ephemeral runner | Runner created for a single job or short-lived group and destroyed | Bootstrap, registration tokens, image integrity, cleanup, and controller permissions |
| Container runner | Job executes in a container on a runner host | Containers do not automatically provide full isolation; Docker sockets, host mounts, and shared kernels can create escape paths |
| Kubernetes runner | Job executes in a Pod on a cluster | Pod security, service accounts, node isolation, network policies, secret mounts, and Pod creation permissions |
| Autoscaled runner | Runners provisioned on demand and scaled down to 0 | Autoscaler permissions, image templates, startup scripts, and handling abandoned runners |
| Specialized runner | Dedicated tools, networks, or hardware, e.g., mobile signing or hardware testing | Access to devices, signing keys, privileged networks, and build data |

Exact naming and mechanisms vary among GitHub Actions, GitLab CI, Jenkins, Azure Pipelines, Buildkite, and other platforms. Do not assume all hosted runners have identical isolation or all self-hosted runners operate identically. Verify the platform's configuration and the organization's actual runner deployment.

## 2. Where do runners sit in CI/CD architecture?

A typical pipeline flow:

~~~mermaid
flowchart TD
    Dev["Developer / external contributor"] --> SCM["Source control repository"]
    SCM --> Event["Push / pull request / tag / schedule"]
    Event --> CI["CI orchestrator"]
    CI --> Policy["Workflow permissions and approvals"]
    Policy --> Queue["Job queue and runner selection"]
    Queue --> Runner["CI runner"]
    Runner --> Source["Checkout source and dependencies"]
    Source --> Build["Build / test / scan"]
    Build --> Artifact["Artifact and provenance"]
    Artifact --> Registry["Package / container registry"]
    Registry --> Deploy["Deployment job with scoped identity"]
    Deploy --> Target["Staging / production"]
    Runner --> Logs["Job logs and audit events"]
    CI --> Logs
~~~

Trust boundaries to identify:

- Internal developers and external contributors.
- Repository source code and pipeline definitions.
- Pull request code and protected branches/tags.
- CI orchestrator and runners.
- Runner images/templates and executed code.
- Runners and package registries, artifact stores, and cloud APIs.
- Build/test jobs and deployment jobs.
- Development/staging and production.
- Runner host and job container/Pod.
- Runners and internal networks, metadata endpoints, and secret managers.

Runners receive jobs from the orchestrator, while job scripts may be defined within the repository. If a contributor can edit the pipeline or introduce code in a pull request, they can influence commands run on the runner. Consequently, the source event and code trust level are critical security inputs when selecting runners and provisioning credentials.

## 3. Inventorying CI runners

A useful inventory connects runners to repositories, job types, identities, and resources accessible to jobs.

| Field | Information to record |
|---|---|
| Runner ID/name | Runner or runner group identifier |
| Owner | Responsible platform, DevOps, or product team |
| Provider/platform | CI orchestrator and runner service |
| Runner type | Hosted, self-hosted, ephemeral, container, Kubernetes, or specialized |
| Host/image | OS, image version, base image, architecture, and patch level |
| Scope | Organization, project, repository, runner group, and environment |
| Trust class | Internal job, external PR, release, deployment, or signing |
| Isolation | VM/container/Pod boundary, ephemeral lifecycle, and cleanup |
| Labels/tags | Runner labels, queue selectors, and management policies |
| Identity | Runner host identity, job identity, service account, and federation |
| Permissions | Repository tokens, cloud roles, registry roles, and API scopes |
| Secrets | Secret references, sources, scopes, expiries, and consumers |
| Network | Inbound/outbound routes, DNS, proxies, private endpoints, and metadata access |
| Workspace | Checkout path, cleanup policy, mounted volumes, and persistence |
| Cache | Cache scope, keys, writers/readers, and retention |
| Artifacts | Output, registry, signing identity, provenance, and retention |
| Toolchain | Compilers, SDKs, Docker/build engines, package managers, and plugins |
| Lifecycle | Provisioning, registration, patching, rotation, and decommission |
| Telemetry | Job logs, host logs, process/network events, and audits |
| Evidence | Image digest, config snapshot, owner, and last review |

Do not record secret values, access tokens, private keys, or sensitive artifact contents in the inventory. Use identity IDs, secret references, image digests, runner groups, and links to official management systems.

### 3.1. Discovery sources for runners

- CI organization/project settings and runner administration APIs.
- Runner groups, labels/tags, registration records, and autoscaler configurations.
- VM, container host, Kubernetes namespace, Pod, and node inventories.
- IaC repositories, runner image build pipelines, and startup scripts.
- Source repositories, workflow files, reusable workflows, and protected environments.
- Secret managers, cloud IAM, OIDC federation, and registry permissions.
- Network inventories, firewalls, proxies, DNS, and egress logs.
- Artifact/cache stores and retention configurations.
- Job logs, runner diagnostic logs, audit events, and change tickets.

Simply checking the runner list in the CI portal is insufficient. A machine may still retain a runner agent after removal from a group, an autoscaler may create runners outside the inventory, or an old runner may still hold registration tokens/credentials. Reconcile the CI control plane with compute inventories and network telemetry.

## 4. Job trust levels and source events

Not every job has the same trust level. A build job from an internal protected branch differs from a job running code from an external contributor's pull request. Runner selection and secret access must reflect that difference.

### 4.1. Common job classes

- **Untrusted validation:** linting/testing for pull requests, potentially executing code from forks or untrusted contributors.
- **Trusted CI:** building/testing after code has been reviewed and merged into a protected branch.
- **Release:** packaging, signing, and publishing verified artifacts.
- **Deployment:** deploying to staging/production using identities authorized for the target environment.
- **Maintenance:** updating dependencies, generating release notes, cleanup, or running scheduled jobs.
- **Security scanning:** scanning code, images, dependencies, and secrets; may require read access to repositories or artifacts.
- **Signing:** using signing identities or hardware-backed keys to sign artifacts.

A single pipeline may run multiple job types. Untrusted pull request jobs must not share runners, workspaces, caches, or credentials with release/deploy jobs.

### 4.2. Pull requests from forks

Pull requests from forks can contain code, tests, build scripts, or workflow changes controlled by external contributors. If a job runs on a runner with secrets or broad network access, that code can read the environment, exfiltrate data, or modify the workspace to affect subsequent jobs.

Principles:

- Do not grant production secrets to jobs running code from forks or untrusted sources.
- Do not use persistent self-hosted runners with internal privileges for untrusted PRs.
- Run validation on isolated hosted/ephemeral runners where appropriate.
- Restrict token permissions to the necessary read-only level.
- Review workflow modifications before running high-privilege jobs.
- Separate untrusted testing jobs from publish/deploy jobs.
- Do not let an approval at one step automatically make unreviewed code trustworthy later.

Event or trigger names alone are insufficient to conclude a job is safe. Verify the exact commit/branch checked out, which workflow definition is executing, and what data is passed into scripts.

### 4.3. Workflow injection

Workflow injection occurs when contributor-controlled data such as branch names, commit titles, pull request titles, comments, or inputs are inserted directly into shell commands, expressions, or templates without safe handling.

Unsafe example:

~~~yaml
steps:
  - name: Print pull request title
    run: echo "${{ github.event.pull_request.title }}"
~~~

If the title contains shell syntax, the value can be interpreted as commands. A safer approach is to pass data into an environment variable or data file and handle it as a string:

~~~yaml
steps:
  - name: Print pull request title
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    run: |
      printf '%s\n' "$PR_TITLE"
~~~

This illustrates GitHub Actions syntax; inspect expression contexts and quoting according to the actual shell. Do not use untrusted data to construct executable commands, filenames, or URLs. For structured data, prefer parsing JSON with an appropriate tool and validating schemas.

## 5. Isolation between jobs and runners

Isolation is the most important control for runners. Each job should have its own environment, unable to read files, processes, tokens, or workspaces of other jobs.

### 5.1. Ephemeral runners

Ephemeral runners are provisioned for a single job or very narrow scope and then destroyed. This reduces the risk of leftover data and limits persistence after a job runs untrusted code.

A sound lifecycle:

1. Provision the runner from an inspected image pinned by digest/version.
2. Issue short-lived, narrowly scoped registration/connection credentials.
3. Assign the runner to the appropriate group/repository/job class.
4. Accept a single job or a group of jobs with the same trust level.
5. Execute in a dedicated workspace and collect logs/artifacts per policy.
6. Revoke credentials and delete compute and ephemeral disks.
7. Verify the runner has deregistered and no related processes/resources remain.

Ephemerality does not automatically guarantee safety. If bootstrap tokens are overly broad, images are altered, or jobs are granted cloud admin roles, even a short-lived runner can cause compromise during execution.

### 5.2. Persistent runners

Persistent runners can save costs and support specialized toolchains, but workspaces, caches, processes, daemons, and credentials can persist across jobs.

If mandatory:

- Serve only jobs of the same trust level and owning team.
- Do not run untrusted PRs on runners that can execute trusted releases/deployments.
- Clean up workspaces, temp files, processes, Docker images, and credentials after every job.
- Separate OS users and filesystem permissions per job.
- Reimage periodically or after low-trust events.
- Restrict host privileges and runner administration rights.
- Monitor processes, network egress, and agent configuration changes.
- Do not retain production secrets on the host between jobs.

Cleanup scripts are a supplemental layer; they are not equivalent to destroying and recreating the machine. Background processes, kernel state, or credentials outside the workspace can survive cleanup.

### 5.3. Containers are not automatically a security boundary

Containers package toolchains and limit filesystems/processes to an extent, but containers share the host kernel. Configurations such as privileged mode, host PID/network, hostPath, device access, Docker sockets, or broad capabilities can break expected boundaries.

Do not treat a container job as a strong sandbox if it:

- Mounts the Docker socket or container runtime control socket.
- Runs privileged or holds unnecessary Linux capabilities.
- Mounts the host filesystem, credential directories, or other runner directories.
- Uses host network/PID namespaces.
- Has permission to create other containers/Pods with weaker configurations.
- Can access metadata services or host administrative sockets.

For untrusted jobs, prefer VM/instance isolation or sandboxes designed for untrusted workloads. If using containers, evaluate runtime hardening and effective host privileges.

### 5.4. Kubernetes runners

When jobs run in Kubernetes:

- Use separate namespaces per runner group or trust class.
- Use dedicated service accounts and RBAC scoped strictly to required resources.
- Disable service account token automounting if the job does not call the Kubernetes API.
- Do not run privileged; restrict hostPath, hostNetwork, hostPID, and capabilities.
- Use Pod Security Admission/standards and admission policies for runner Pods.
- Apply NetworkPolicies and egress controls.
- Separate node pools for untrusted jobs and production workloads.
- Restrict the runner controller's permissions to create Pods, Secrets, RoleBindings, and ServiceAccounts.
- Clean up Pods, volumes, workspaces, and credentials after jobs.

A runner controller with permission to create Pods on a cluster can become a workload provisioning path. If the controller or job identity can create privileged Pods, an attacker can escalate from the runner to the node/cluster.

## 6. Runner and job identities

Runners typically have at least two types of identities:

- **Runner/host identity:** used to connect to the CI orchestrator, fetch jobs, or register the runner.
- **Job identity:** used to access repositories, registries, cloud APIs, secret managers, or deployment environments.

Do not use a single long-lived, broadly privileged credential for both the host and all jobs. Identities must be scoped per job, lifetime, repository, and environment.

### 6.1. OIDC and workload identity federation

Many CI providers support issuing OIDC tokens to jobs to exchange for short-lived credentials in the cloud or registries. Instead of storing long-lived access keys in CI secrets, the job receives a token carrying claims such as issuer, audience, subject, repository, branch, environment, or workflow identity.

When configuring federation:

- Trust only the official issuer of the CI provider.
- Restrict audience to the exact target resource receiving the token.
- Bind specific subject/repository/branch/environment claims.
- Do not accept every repository or every branch in the organization unnecessarily.
- Separate roles for build, publish, and deploy.
- Set minimal permissions and short lifetimes.
- Protect who can modify trust policies and workflows.
- Audit token exchanges and role assumptions.

OIDC tokens do not automatically ensure a job is trustworthy. If an untrusted workflow can request a token matching an allowed subject and an overly broad role, an attacker can still obtain credentials. Trust conditions must accurately reflect the code source and environment.

### 6.2. Separating permissions by job

Example privilege separation:

| Job | Appropriate permissions | Permissions to avoid |
|---|---|---|
| Pull request lint/test | Read source, fetch allowed dependencies | Production secrets, cloud admin, registry write |
| Trusted build | Read source, write artifacts to staging/build area | Production deploy, modifying IAM |
| Image scan | Read artifacts/images and write scan results | Modifying source artifacts or granting cloud roles |
| Release publish | Publish verified artifacts, sign via managed identity | Reading all secrets or administering runner fleet |
| Staging deploy | Deploy to staging using narrow role | Production databases/admin |
| Production deploy | Deploy to approved workloads/resources with approval | Organization-wide owner/admin if unnecessary |

Separating jobs by privilege reduces the chance that a compromised build/test step can directly deploy or modify production infrastructure.

### 6.3. Token permissions

CI platform tokens typically carry permissions to read repositories, create checks/statuses, download artifacts, manage packages, or call APIs. Requirements:

- Set default permissions to read-only if supported by the platform.
- Elevate permissions only in jobs requiring specific actions.
- Limit tokens by repository and duration.
- Do not pass tokens via command lines or logs.
- Do not store tokens in artifacts/caches.
- Do not allow untrusted jobs to access tokens with write permissions.
- Revoke tokens and runner registration credentials during incidents.

## 7. Secrets on runners

Runners can receive secrets via CI secret stores, secret managers, OIDC exchanges, environment variables, file mounts, or credential helpers. Job code can read any secret accessible to the job's processes.

### 7.1. Do not grant secrets to untrusted code

- Do not grant production secrets to pull requests from forks or unreviewed branches.
- Separate environments and secrets per repository/job.
- Use approval gates for sensitive deployment environments.
- Inject secrets only into steps that need them.
- Do not place secrets in the global runner environment or host filesystem.
- Do not share credentials between build and deploy.
- Prefer short-lived tokens over static keys.

### 7.2. Log masking is not the sole defense

CI platforms may mask certain secret values in logs, but masking does not prevent code from reading or exfiltrating secrets. Values that are encoded, split, transformed, or written through another channel may evade detection. Do not run untrusted code in a job with secrets and rely on masking for protection.

Do not enable shell debug/trace in jobs containing secrets unless adequate controls exist. Avoid printing environments, command arguments, HTTP headers, full exceptions, or response bodies containing credentials.

### 7.3. Credentials on the host

A runner host may contain:

- CI runner registration tokens or agent credentials.
- Cloud instance roles/managed identities.
- Package registry credentials.
- SSH keys, signing certificates, or client certificates.
- Docker/container registry login state.
- Kubernetes kubeconfigs or service account tokens.
- Caches and credential helpers.

Jobs can access host credentials through filesystems, processes, sockets, or metadata services if boundaries are weak. Do not grant broad host identities merely to simplify runner bootstrapping. Prefer short-lived credentials and restrict audience/scope.

## 8. Network egress and paths to internal systems

Runners often require Internet access to download dependencies, call source control, and publish artifacts. Self-hosted runners may simultaneously sit in internal networks, VPNs, or subnets with access to databases, control planes, and administrative services. A compromised job can use the runner as a pivot point.

### 8.1. Egress control

- Allow only necessary destinations: source control, package registries, artifact stores, CI providers, and deployment endpoints.
- Use proxies/egress gateways to log and control domains where appropriate.
- Restrict DNS, ports, and protocols; disallow arbitrary outbound traffic when unnecessary.
- Separate egress for untrusted builds from deployment runners.
- Do not allow untrusted jobs to reach management networks or production databases.
- Monitor connections to private IPs, metadata endpoints, and newly seen domains.
- Control redirects and DNS resolution when tools fetch URLs from inputs.

Domain allowlists require careful management because domains can serve multiple tenants or redirect to other hosts. Combining domain allowlists, TLS validation, DNS/IP policies, and proxy inspection may be needed depending on the organization's architecture.

### 8.2. Metadata services and SSRF

Cloud VMs may expose metadata endpoints for workloads to fetch instance identity tokens. If jobs can send requests to the metadata service, untrusted code may attempt to steal the runner host's token. Use provider metadata protections, restrict routes, avoid over-privileged host roles, and separate runners from production workloads.

Build/test steps that automatically fetch URLs from repositories, package manifests, or test data can also create SSRF risks. Fetch only necessary destinations, validate scheme/host/port, handle DNS rebinding and redirects, block metadata/private IPs per policy, and limit response sizes and timeouts.

### 8.3. Inbound access

Runners should normally receive work from the orchestrator via outbound polling or designed control channels rather than exposing public SSH/RDP. If host administration is needed:

- Use bastions/zero-trust access or session managers.
- Require MFA and individual identities for operators.
- Do not open management ports to the entire Internet.
- Record admin sessions and actions.
- Restrict sudo/local administrator rights.
- Disable remote access when not needed.

## 9. Workspaces, caches, and artifacts

Workspaces, caches, and artifacts are storage areas that can carry data from one job to another. If unsegregated, they can become channels for persistence or cache poisoning.

### 9.1. Workspaces

Workspaces typically hold source code, build files, test outputs, temporary credentials, and scripts. On persistent runners, subsequent jobs may read leftover files if cleanup is incomplete.

Controls:

- Use separate workspaces per job.
- Clean up temporary files and credentials after jobs complete.
- Do not run jobs of different trust levels in the same workspace.
- Prevent symlink/path traversal issues during cleanup.
- Do not mount sensitive host directories into workspaces.
- Check whether disk snapshots and backups retain workspaces.
- Destroy ephemeral disks when runners are decommissioned.

### 9.2. Cache poisoning

Caches speed up dependency installation and builds, but a cache written by an untrusted job can be read by a trusted job. Attackers can place malicious packages, binaries, or build files into caches to influence downstream pipelines.

Principles:

- Separate caches by repository, branch/trust level, and toolchain.
- Do not share caches written by untrusted PRs with release/deploy jobs.
- Use cache keys incorporating dependency lockfiles, OS, and tool versions.
- Do not cache secrets, credentials, or config files containing tokens.
- Restrict who can write caches used for releases.
- Treat cache data as untrusted; verify integrity before executing.
- Enforce retention and cleanup for stale caches.

Hard-to-guess or hashed cache keys do not guarantee cache safety if writers can alter contents. Write permissions and inter-job boundaries are the deciding factors.

### 9.3. Artifact integrity and provenance

Artifacts can be packages, binaries, container images, SBOMs, test reports, or deployment bundles. Ensure artifacts originate from verified source/commits and inspected pipelines.

Controls:

- Record commit SHA, source repository, build workflow, and toolchain version.
- Use immutable artifact versions or digests.
- Separate publish permissions from artifact overwrite/delete permissions.
- Sign artifacts using separately managed signing identities.
- Generate provenance/attestations describing the builder, source, and build process.
- Verify signatures/provenance prior to deployment.
- Restrict read access to artifacts containing sensitive data.
- Do not include secrets or debug dumps in artifacts.
- Store SBOMs and scan results bound to the exact digest.

A signed artifact only proves it was signed by the corresponding key; verify the signer, provenance, source, and policy before trusting it. If a runner or signing identity is compromised, an attacker can sign malicious artifacts through a technically valid process.

## 10. Dependencies, package managers, and toolchains

Runners fetch compilers, actions/plugins, packages, and container base images. Dependencies can execute install scripts or code during build/test. A compromised package can execute on the runner and steal secrets.

Controls:

- Pin dependency versions and use lockfiles.
- Inspect package registries, namespaces, and package origins.
- Use controlled private registries/mirrors where appropriate.
- Prevent dependency confusion and typosquatting.
- Pin CI actions/plugins/reusable workflows by immutable commit or digest when supported.
- Review changes to toolchains, runner images, and build scripts.
- Scan dependencies, licenses, and known vulnerabilities.
- Restrict privileges and network access of install/build processes.
- Monitor new packages, maintainer changes, and unusual dependency updates.

Not all packages can be pinned using identical syntax. Use each package manager's native mechanisms and ensure lockfiles are reviewed. Scanning does not replace verifying package origins and restricting build job privileges.

### 10.1. CI actions/plugins and reusable workflows

Actions/plugins or reusable workflows can execute code with the privileges of the calling job. If modified or compromised, these dependencies can access tokens/secrets provisioned to the job.

Recommendations:

- Use actions/plugins only from reviewed sources.
- Pin by full commit SHA or immutable digest where possible.
- Review required permissions and code of high-privilege actions.
- Separate jobs invoking third-party actions from jobs holding production secrets.
- Restrict sensitive inputs/outputs.
- Monitor releases, maintainers, and security advisories.
- Use organization allowlists for actions/plugins if supported by the platform.

## 11. Docker, build engines, and privileged operations

Many pipelines build container images using Docker, BuildKit, Podman, or builder services. Build tools may require elevated permissions to create images or interact with daemons.

Risks:

- Mounting the Docker socket allows jobs to control the host daemon.
- Privileged containers can access devices or host namespaces.
- Build contexts can contain secrets/unnecessary files.
- Dockerfiles can execute arbitrary commands during build stages.
- Build caches can contain sensitive layers or data.
- Build arguments/environments can persist in image history or metadata.
- Runners may pull untrusted base images.

Mitigations:

- Prefer rootless builders or isolated build services where feasible.
- Do not mount Docker sockets into untrusted jobs.
- Use minimal build contexts and `.dockerignore` files.
- Do not pass secrets via build `ARG`; use supported builder secret mounts.
- Use trusted base images, pin digests, and update regularly.
- Separate registry push permissions from build/test permissions.
- Scan images and sign digests after building.
- Restrict privileged mode and host access.

If a pipeline must use a host Docker daemon, run only jobs of the same trust level on that host and carefully assess daemon privileges. The Docker socket typically equates to control over the container runtime and should not be treated as an ordinary socket file.

## 12. Runner images and host hardening

The runner image is the execution foundation. Uncontrolled images may contain outdated packages, credentials, malicious agents, or weak configurations.

### 12.1. Golden images

- Build images from official, supported base OSes.
- Pin versions/digests and record image provenance.
- Install only the minimum required toolchains.
- Do not bake secrets, SSH private keys, or CI tokens into images.
- Disable unnecessary services and ports.
- Enable disk encryption and secure boot where supported by the platform.
- Configure appropriate logging, time sync, and endpoint security.
- Scan for vulnerabilities before publishing images.
- Maintain owners and rebuild/patching schedules.
- Use immutable images; replace images with new versions instead of prolonged manual patching.

### 12.2. Host permissions

- Run the runner agent under a dedicated user, not root/local administrator unless required.
- Restrict sudo, local admin, service control, and package installation.
- Separate runner credentials from job users.
- Protect agent configuration files, registration tokens, and service accounts.
- Restrict access to the runner service's process memory and filesystem.
- Monitor changes to binaries, services, startup items, and scheduled tasks.
- Disable interactive login when unnecessary.

### 12.3. Patch and vulnerability management

Runners typically include compilers, browsers, SDKs, and packages with large attack surfaces. Update OSes, runner agents, container runtimes, language runtimes, and toolchains. For ephemeral images, rebuild images regularly and replace runners; for persistent runners, maintain patch, reboot, and verification procedures.

Do not update only the agent while neglecting the host kernel, runtimes, browsers, and installed dependencies. Track end-of-life dates and retire unsupported images.

## 13. Runner registration and autoscaling

Runners must register with the CI orchestrator. Exposed registration tokens or bootstrap credentials can allow rogue runners to join organizations/projects/groups or hijack execution flows depending on platform permissions.

Controls:

- Use short-lived, narrowly scoped registration tokens.
- Do not bake tokens into images or broadly readable user data.
- Issue tokens just prior to provisioning and revoke after registration.
- Verify runner group, repository scope, and labels upon registration.
- Monitor new runners, unexpected offline runners, and runners appearing outside change windows.
- Restrict who can create runner groups or alter runner labels.
- Grant autoscalers only permissions needed to create/destroy compute.
- Clean up runners and credentials upon job completion or autoscaler failure.

Runner labels/tags are typically job routing mechanisms, not independent authorization boundaries. If someone editing a workflow can select a privileged runner label, they can route jobs into environments with sensitive networks or credentials. Protect runner group usage permissions and workflow conditions.

## 14. Approvals and deployment environments

Deployment jobs typically require higher privileges than builds/tests. Approval gates require authorized personnel to confirm before a job uses production credentials or deploys.

Design:

- Separate deployment jobs from build/test jobs.
- Use only artifacts with verified digests/provenance.
- Require protected environments or approvals for production.
- Restrict who can approve and who can edit workflows.
- Bind allowed branches/tags for deployment.
- Issue OIDC roles/tokens after approval and only for required resources.
- Use concurrency controls to prevent conflicting deployments.
- Maintain rollbacks and audit records.

Approval is insufficient if approvers do not know which commit/artifact is being deployed. Approval UIs should display the source, commit, artifact digest, environment, and expected changes. Do not allow untrusted jobs to alter pipelines to bypass approvals.

## 15. Runners and production environments

Build/test runners should not share trust boundaries with production workloads. A runner with access to private subnets, production databases, or clusters can become a pivot point.

If deploying into private environments is necessary:

- Use dedicated deployment runners running only trusted workflows.
- Place runners in subnets/network zones designed for deployment.
- Restrict routes to control planes and databases to required endpoints/ports only.
- Use dedicated identities and short-lived tokens.
- Do not run pull request code on deployment runners.
- Do not allow arbitrary build commands to access production secrets.
- Use controlled jump hosts/session managers or deployment agents where appropriate.
- Monitor all connections and operations modifying production.

An alternative is having the orchestrator/cloud deployment service fetch verified artifacts and deploy using its own identity, reducing the need for runners to hold persistent network access. Regardless of the model, inspect all effective permissions.

## 16. Logging, auditing, and anomaly detection

Runners require telemetry at both the CI orchestrator and host/runtime layers. Job logs alone are insufficient because job code can delete files, kill processes, or conceal host-level actions.

### 16.1. Events to record

- Runner registrations, deregistrations, label/group changes, and runner image updates.
- Job assignments, repositories, commits, branches, triggers, and actors.
- Workflow file/version and reusable workflow/action references.
- Job identities, token permissions, role assumptions, and secret reference accesses.
- Runner host startup/shutdown, process executions, and privilege escalations.
- Network egress, DNS queries, metadata endpoint attempts, and private network connections.
- Workspace/cache/artifact creation, reads, writes, and deletions.
- Artifact digests, signatures, provenance, and registry pushes.
- Approvals, environment accesses, and deployment events.
- Runner agent updates, configuration changes, and administrator sessions.
- Job timeouts, cancellations, retries, and runner cleanup failures.

### 16.2. Keep secrets out of logs

- Do not echo the environment or full command lines containing tokens.
- Redact Authorization headers, query tokens, passwords, and private keys.
- Do not upload unfiltered crash dumps or workspace archives.
- Restrict who can view job logs and artifacts.
- Set retention per requirements and protect audit logs from runner deletion.
- Do not treat masking as proof that secrets cannot be exfiltrated.

### 16.3. Anomalous signals

- New runner registered or labels modified out of process.
- Untrusted job scheduled onto a runner group with internal privileges.
- Runner host accesses metadata services or private endpoints outside baseline.
- Job requests unusually broad scopes/token permissions.
- Production secrets read by pull requests or unprotected branches.
- Outbound traffic spikes or connects to previously unseen domains/IPs.
- Caches/artifacts written by untrusted jobs and read in release jobs.
- Runners fail to deregister or compute is not destroyed after jobs.
- Signing keys used outside permitted release workflows.
- Workflow/action references changed to unreviewed sources.
- Multiple admin logins or unusual runner configuration modifications.
- Jobs download toolchains or dependencies from unapproved registries.

Correlate events across the CI platform, cloud IAM, host monitoring, firewalls/proxies, registries, and source control. Link by job ID, runner ID, commit SHA, workflow run, and identity to reconstruct timelines.

## 17. Responding to runner compromise

When runner compromise is suspected, treat accessible credentials and generated artifacts as potentially accessed or tampered with.

Reference workflow:

1. Identify the runner ID, host/Pod, job, repository, commit, workflow, and impact window.
2. Isolate the runner from queues and networks per procedure; prevent new jobs from being scheduled to it.
3. Collect audit logs, host telemetry, job logs, process/network events, and image/config evidence.
4. Revoke runner registration credentials and active job tokens.
5. Rotate/revoke secrets, API keys, SSH keys, cloud credentials, and signing identities accessible to the runner.
6. Check cloud/IAM, registries, repositories, and production environments for unauthorized activity.
7. Identify artifacts, caches, packages, or images created during the suspected window; quarantine and rebuild from clean source.
8. Inspect runner images, autoscalers, bootstrap scripts, workflows, and action/plugin dependencies.
9. Destroy untrusted runners/volumes/caches and reprovision from verified images.
10. Verify permissions and trust conditions before returning runners to service.
11. Update inventories, incident records, and preventive controls.

Merely deleting a runner can destroy evidence. If circumstances allow, isolate first and preserve telemetry per incident procedures. For credentials read by the runner, do not assume deleting workspaces or destroying VMs invalidates them.

## 18. Least-privilege workflow example

The example below illustrates separating test jobs from deploy jobs. Action references must be replaced with commit SHAs reviewed and verified by the organization; environment/role names must match actual CI provider and cloud configurations.

~~~yaml
name: build-and-deploy

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  test:
    # Runner used for validation, without production secrets or deploy permissions.
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA
      - name: Run tests
        run: |
          ./scripts/test.sh

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Checkout reviewed source
        uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA
      - name: Obtain short-lived cloud identity
        run: |
          ./scripts/federated-login.sh
      - name: Deploy approved release
        run: |
          ./scripts/deploy.sh
~~~

This is an illustrative skeleton, not a complete production workflow. Ensure deploy jobs run only after merging into protected branches, environments enforce appropriate approvals/rules, OIDC trust policies bind repository/branch/environment, and deploy scripts use only verified artifacts. If a job checks out fresh source and rebuilds, verify artifact/source correspondence; many organizations split build, attest, and deploy into distinct jobs/workflows.

For pull requests from forks, test jobs must run on runners without production secrets or sensitive internal network paths. Do not grant `id-token: write` to untrusted jobs unnecessarily.

## 19. Security baseline for CI runners

| Domain | Recommended baseline |
|---|---|
| Ownership | Every runner group has an owner, purpose, and repository scope |
| Trust class | Classify untrusted PR, trusted CI, release, signing, and deploy |
| Isolation | Prefer ephemeral runners; never share hosts/workspaces across trust levels |
| Host image | Immutable, minimal, patched, scanned, and has provenance |
| Runner identity | Short-lived, narrowly scoped, rotatable registration credentials |
| Job identity | OIDC/federation or short-lived tokens; job-level least privilege |
| Secrets | No production secrets for untrusted code; inject only into required steps |
| Network | Egress allowlists, block unnecessary metadata/private networks, separate deploy zones |
| Workspace | Dedicated per job, cleaned up or ephemeral disks destroyed |
| Cache | No sharing caches from untrusted to trusted/release jobs |
| Artifact | Immutable digests, signatures/provenance, SBOMs, and verification before deploy |
| Dependencies | Lockfiles, pinned actions/plugins, and controlled registries |
| Build engine | No Docker socket/hostPath mounts for untrusted jobs |
| Kubernetes | Separate namespaces/service accounts, Pod Security, and NetworkPolicies |
| Approval | Protected environments, branch/tag rules, and production approvals |
| Monitoring | Runner/job identities, processes/network, secret accesses, artifacts, and admin changes |
| Recovery | Isolation, credential revocation, artifact quarantine, and runner rebuilds |
| Lifecycle | Evidenced patching, rotation, deregistration, and decommissioning |

Exceptions require owners, justifications, scopes, expirations, and compensating controls. Dedicated runners with elevated network or signing access require separate approval processes and must not run jobs of different trust levels.

## 20. Controlled CI runner review procedure

A review can proceed in the following sequence:

1. **Finalize scope:** CI organization/project, repositories, runner groups, cloud accounts, environments, and job types.
2. **Build inventory:** runner IDs, hosts/images, owners, labels, lifecycles, workspaces, caches, and toolchains.
3. **Classify trust:** identify triggers, contributors, branches, workflow sources, and executable code.
4. **Inspect isolation:** ephemeral/persistent, VM/container/Pod boundaries, node pools, workspaces, and cleanup.
5. **Inspect identities:** runner registrations, job tokens, OIDC issuers/audiences/subjects, cloud roles, and service accounts.
6. **Inspect secrets:** secret scopes, injection, masking, logs, caches, artifacts, and rotation.
7. **Inspect network:** egress, metadata endpoints, private routes, proxies, inbound admin, and DNS.
8. **Inspect supply chain:** actions/plugins, dependencies, base images, build tools, registries, and lockfiles.
9. **Inspect artifacts/caches:** writer/reader scopes, immutable digests, signatures, provenance, SBOMs, and retention.
10. **Inspect deployment gates:** branch protections, environment approvals, role scopes, concurrency, and rollbacks.
11. **Inspect telemetry:** job audits, host events, processes/network, secret accesses, and runner cleanup.
12. **Model attack paths:** untrusted source -> runner -> secret/identity -> artifact/registry -> production.
13. **Prioritize remediation:** address shared runners, secret exposure, host access, broad OIDC trust, and cache/artifact poisoning.
14. **Re-verify:** use test repositories/runners, test permissions, and confirm untrusted jobs cannot access trusted assets.

Test only runners and repositories within authorized scope. Do not deliberately exfiltrate secrets, run destructive payloads, or access production networks to prove risk. Use test credentials, isolated runners, and logged test destinations.

## 21. Testing checklist

| Scenario | Expected outcome |
|---|---|
| Fork pull request runs tests | Receives no production secrets or deployment identities |
| Untrusted job selects deploy runner | Blocked by policy or disallowed by runner group |
| Two jobs of different trust levels run sequentially on a persistent runner | No shared workspaces/processes/credentials |
| Ephemeral runner completes job | Compute, disks, and registration state revoked |
| Job attempts to read host credentials/metadata | Blocked by identity/network isolation |
| Job requires a cloud role | Receives only narrow-scoped role and short-lived token |
| OIDC token from non-allowlisted branch/repository | Fails to exchange for cloud credentials |
| Workflow passes PR title to shell | Input treated as data; shell syntax not executed |
| Job prints environment when secrets exist | Secrets do not appear in logs |
| Untrusted job writes cache | Release job does not read that cache |
| Artifact published | Includes digest, source commit, and policy-compliant provenance/signature |
| Artifact digest changes after scan | Pre-deploy verification fails |
| Action/plugin reference modified | Review detects and verifies immutable reference |
| Runner accesses metadata/private subnets | Only required endpoints allowed |
| Job mounts Docker socket or hostPath | Rejected unless approved exception exists |
| Runner registration token expired | Cannot register new runners with old token |
| New runner appears outside change window | Alert triggered and owner verifies |
| Production deploy | Has approval, branch rules, and dedicated identity |
| Runner suspected compromised | Can isolate, revoke credentials, and quarantine artifacts |
| Secret read by runner | Rotated/revoked per incident procedure, not merely deleting the host |

Record runner IDs, job IDs, workflow runs, commit SHAs, test identities, artifact digests, policy results, and timestamps. Do not record secret values, tokens, or private keys in reports.

## 22. Common mistakes

- **Using one runner for all jobs:** untrusted code can impact workspaces, caches, or credentials of trusted jobs.
- **Treating runner labels as authorization:** labels route jobs but do not inherently create trust boundaries.
- **Granting self-hosted runners access to the entire internal network:** a compromised runner becomes a pivot point.
- **Using persistent runners for fork pull requests:** external code can read leftover data or host credentials.
- **Letting untrusted jobs receive secrets and relying on masking:** code can exfiltrate secrets without printing them to logs.
- **Using static cloud keys in CI:** credentials persist long-term and can be copied from secret stores or runners.
- **Granting overly broad OIDC trust:** unintended branches/repositories can still receive cloud roles.
- **Sharing caches between PRs and releases:** cache poisoning can inject malicious content into trusted builds.
- **Trusting artifacts merely because they sit in a registry:** verify digests, signers, sources, and provenance.
- **Incomplete dependency pinning:** mutable actions/plugins or packages can change after review.
- **Mounting Docker sockets for convenience:** jobs can control the container daemon and impact the host.
- **Failing to protect runner registration tokens:** attackers can register rogue runners or join queues.
- **Treating containers as absolute sandboxes:** shared kernels, hostPath, and privileged mode can break isolation.
- **Failing to restrict egress:** build scripts can exfiltrate credentials or source.
- **Cleaning up only workspaces:** processes, credentials, caches, disks, and host state can still persist.
- **Approvals without artifact verification:** approvers may approve the wrong build or commit.
- **Failing to revoke credentials after compromise:** destroying the runner does not invalidate leaked tokens.

## 23. Self-check questions

1. How does a CI runner differ from a CI orchestrator in role and privileges?
2. Why do jobs running code from fork pull requests need a separate trust boundary?
3. What risks do ephemeral runners reduce, and which risks do they not solve?
4. Why are container runners not inherently strong sandboxes?
5. How do runner identities and job identities differ?
6. How must OIDC/workload federation bind issuer, audience, subject, and environment?
7. Through what paths can cache poisoning affect release pipelines?
8. What do artifact digests, signatures, and provenance each prove?
9. How can Docker sockets and cloud metadata endpoints escalate a job's privileges?
10. Why should production deployments be separated from build/test and use dedicated identities?
11. When a runner is compromised, why must credentials be rotated and artifacts quarantined rather than just destroying the machine?
12. How must the inventory link runners, repositories, triggers, identities, secrets, networks, and artifacts to map attack paths?

Once you can answer these questions, you can classify runners by trust level, design appropriate isolation, scope identities/secrets per job, control networks, and protect cache/artifact integrity. Secure CI runners require end-to-end management from provisioning, job dispatch, code execution, and artifact publishing to cleanup, patching, and incident response.
