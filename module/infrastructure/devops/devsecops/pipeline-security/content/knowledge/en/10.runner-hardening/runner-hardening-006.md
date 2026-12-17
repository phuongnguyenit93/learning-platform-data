# Reducing Pre-Installed Software and Job Execution Account Privileges

A CI/CD runner is a machine that executes code and commands specified by workflows. Every tool, package, background service, account, and permission installed or granted on a runner can become part of the attack surface. A runner image loaded with overly convenient tools, a job account holding administrative rights, or overly broad filesystem permissions increases the likelihood that code in one job compromises the host, reads other data, or impacts subsequent jobs.

Runners are often reused across multiple repositories and workflows. If the job execution account can install software system-wide, read other users' directories, access the Docker socket, alter security settings, or use unrestricted sudo, a malicious dependency or script can escalate privileges during a build. Unnecessary pre-installed software also increases the number of components that must be patched, monitored, and verified for provenance.

The protection principle is to keep runner images small, reproducible, and equipped only with necessary tools; run jobs under unprivileged accounts; grant privileges per task; and separate runner administration permissions from workflow execution permissions. When a job requires an extra tool, it must come from a verified source, be pinned to an appropriate version or digest, be installed within a restricted scope, and remain auditable.

This lesson covers reducing pre-installed software and job execution account privileges in CI/CD pipelines. Topics include image design, software classification, user/process privileges, sudo and capabilities, container isolation, per-job tool management, operations, and testing.

## Learning Objectives

After this lesson, learners can:

- Explain why pre-installed software and overly broad privileges increase risk on runners.
- Build a software inventory and remove unnecessary tools from images.
- Design minimal, immutable runner images with clear provenance and update schedules.
- Execute jobs under unprivileged accounts with minimal filesystem and process permissions.
- Control sudo, Linux capabilities, Windows privileges, container runtimes, and administrative sockets.
- Install per-job tools from verified sources without expanding host privileges.
- Separate runner administration accounts from accounts executing workflow code.
- Test and monitor privilege reduction, detect drift, and handle compromised runners.

## 1. Why Runners Need Minimal Software and Minimal Privileges

### Every Pre-Installed Tool Is Part of the Attack Surface

A general-purpose runner may contain compilers, package managers, cloud CLIs, Kubernetes CLIs, Terraform, Docker, browsers, debuggers, SSH clients, database clients, and numerous utilities. Some tools carry daemons, plugins, credential helpers, or capabilities to call admin APIs. Each component increases:

- The number of packages and libraries to monitor for vulnerabilities.
- The number of binaries callable or replaceable by code in a job.
- The number of configs, sockets, credential files, and caches potentially accessible.
- The number of background services and open network ports.
- Complexity when determining which tool generated an artifact or performed an action.
- The likelihood that a flaw in a rarely used tool becomes a path to compromise the runner.

Software unused by a workflow can still harbor vulnerabilities or be invoked unintentionally. Therefore, an image should contain exactly what is needed for its corresponding job type and trust tier.

### Job Account Privileges Determine the Impact of Executed Code

A repository script typically runs with the privileges of the runner account. If that account is root or Administrator, code can alter the system, read other users' files, install services, edit firewall rules, or interfere with the agent. If the account has access only within its workspace and holds no administrative credentials, the blast radius is smaller.

Special privileges requiring review include:

- Sudo permissions or running commands as another user.
- Access to Docker/container runtime sockets.
- Permissions to modify system services, startup tasks, or the runner agent.
- Permissions to read other users' process environments and files.
- Access to cloud metadata endpoints or host credentials.
- Write permissions to toolchain directories, shared caches, or the runner image.
- Permissions to modify networking, firewalls, routes, or DNS configurations.

Do not judge solely by usernames such as `runner` or `builduser`. Inspect actual permissions, group memberships, ACLs, capabilities, token privileges, and parent process rights.

### Fewer Tools and Privileges Support Reproducibility

Small runner images managed as code ensure the organization knows precisely which tools exist. Unprivileged accounts stop jobs from arbitrarily altering the host. When a new tool is needed, the change is reviewed in the image or workflow instead of each job arbitrarily installing a different version.

This reduces variation across builds, makes root-causing build changes easier, enables patching by image version, eliminates drift from manual installs, and yields cleaner provenance for both runner images and artifacts.

## 2. Inventorying and Identifying Truly Needed Software

### Inventorying Software on Runners

Before trimming an image, build an inventory from both image builds and live runners. Include:

- Operating system, kernel, and system packages.
- Runner agent and job management services.
- Compilers, SDKs, runtimes, and package managers.
- Cloud CLIs, IaC tools, container tools, and deployment clients.
- Browsers, test drivers, debuggers, and diagnostic utilities.
- Daemons, background services, monitoring agents, and network utilities.
- Plugins, extensions, credential helpers, and packages installed outside system packages.
- Bootstrap scripts, scheduled tasks, and startup configurations.

For each component, record version, source, purpose, owner, update mechanism, and consuming job groups. Do not rely solely on the OS package manager; tools may be installed manually into directories such as `/usr/local/bin`, `C:\Tools`, or user home directories.

### Classifying by Necessity

| Classification | Examples | Handling approach |
|---|---|---|
| Mandatory foundational components | Minimal OS, runner agent, CA certificates, log management tools | Retain, pin versions, and update per procedure |
| Frequently used tools | Runtimes or compilers for specific workload groups | Place in dedicated images by trust tier or toolchain |
| Tools used only in select jobs | Terraform, kubectl, scanners, browser drivers | Install per job or use vetted specialized images |
| Administrative tools | SSH servers, system debuggers, admin package tools, cloud admin CLIs | Keep only in separate admin environments; exclude from untrusted-code runners |
| Unknown owner or unused | Old binaries, experimental packages, unexplained daemons | Investigate and remove if no valid need exists |

Do not retain tools simply because they "might be needed later." When a new need arises, put the tool through the image review and release workflow.

### Use Usage Data, But Not as the Sole Criterion

Execution logs, telemetry, and workflow inventories reveal which tools are actively used. However, administrative or recovery tools may be rarely used yet still required operationally. Distinguish tools needed by application jobs, tools needed by the agent and runner platform, tools needed only for administration or emergency recovery, and tools lacking clear ownership or need.

Move administrative tools off workload runners; provide them via a separate admin environment with strong authentication and auditing.

## 3. Building Minimal and Immutable Runner Images

### Choosing a Small, Supported Base Image

Base images must come from trusted publishers or registries with clear update schedules and support lifecycles. Do not pick an image solely for small size if it lacks patches, provenance, or required monitoring tools.

- Prefer still-supported distributions with established security update processes.
- Install only required system packages.
- Remove package managers or build tools unnecessary in runtime runners if the operational model permits.
- Disable unnecessary services and ports.
- Pin base images by digest or immutable version.
- Verify signatures, provenance, and release sources when available.
- Scan for vulnerabilities before placing images into pools.
- Generate an SBOM for the image and store it alongside the digest.

### Separating Images by Workload Type

A single image packing every tool usually yields a large attack surface and hard-to-control permissions. Specialized images can be built:

| Image | Primary tools | What should be excluded |
|---|---|---|
| PR/test | Runtimes needed for testing, runner agent, CA bundle | Cloud admin CLIs, production credentials, signing keys |
| Build | Compilers, build tools, and needed dependencies | Runner admin tools, deploy credentials |
| Scan | Scanners, parsers, and artifact readers | Release registry write or deploy permissions |
| Release/signing | Release tools and policy-compliant signing clients | Unnecessary compilers/plugins, untrusted PR code |
| Deploy | Minimal deployment clients and agent | Build toolchains, arbitrary package managers, unrelated secrets |
| Runner administration | Admin tools, image updates, and control plane utilities | Application workflows and untrusted repository code |

Image separation must pair with runner groups, identity, and network isolation. Simply creating multiple images while running them on the same host with shared privileges and data may be insufficient.

### Managing Images as Release Artifacts

An image-building workflow should include:

1. Source definitions managed in a repository.
2. Pinned base images and packages.
3. Builds executing in an environment with controlled identity.
4. Configuration and vulnerability scanning.
5. SBOM and provenance generation.
6. Signing images or attestations per policy.
7. Storage in an internal registry with restricted write permissions.
8. Promoting verified digests to runner groups.
9. Tracking live image versions and replacing outdated images.

Never manually patch a running machine and leave it accepting jobs. When an image needs updates, produce a new version, test it, and replace runners via recreation.

## 4. Running Jobs with Unprivileged Accounts

### Separating Admin Accounts from Execution Accounts

A runner host may require an admin identity to install the agent, update the OS, and manage services. Workflow jobs require a separate execution account. These two identities must have distinct privileges and credentials.

The job execution account should:

- Not belong to the administrators or root group.
- Lack interactive login rights unless necessary.
- Lack permissions to modify the runner agent or host management services.
- Lack permissions to install packages system-wide.
- Be unable to read other users' home directories, workspaces, or credentials.
- Write only to its assigned workspace, temp, and cache directories.
- Lack permissions to alter firewalls, routes, services, or startup configurations.
- Lack permissions to create users, modify groups, or change system policies.

If the runner platform runs the agent under a service user, clarify which rights job processes inherit. Do not assume an agent running under a service account automatically restricts workflow steps; inspect actual tokens, child processes, containers, and mounts.

### Example Dedicated User on Linux

An illustrative configuration:

```bash
# Create a system account for runner jobs
sudo useradd --system --create-home --shell /usr/sbin/nologin ci-job

# Dedicated workspace, writable only by the job account
sudo install -d -o ci-job -g ci-job -m 0700 /var/lib/ci-job/work

# Verify the user has no sudo privileges
sudo -l -U ci-job
id ci-job
```

This example must be adapted to how the runner agent spawns jobs. Never grant `ci-job` sudo access just to fix a script's permission error. Identify the exact file or operation requiring access and design a dedicated permission mechanism if genuinely needed.

### Example Service Account on Windows

On Windows runners:

- Use a dedicated service account with minimal rights required for the agent.
- Never run jobs under Domain Administrator or Local Administrator accounts.
- Audit local group memberships and user rights assignments.
- Restrict read/write permissions on workspaces, toolchain directories, and agent configs.
- Never store administrative credentials in the job account's profile.
- Use a narrowly scoped service account or managed identity when resource access is needed.
- Separate host admin sessions from workflow execution sessions.

Windows services may run under LocalSystem or high-privilege accounts by default in some products. Inspect the actual service logon account and token privileges, not just the username displayed in job logs.

## 5. Controlling Sudo, Capabilities, and System Privileges

### Never Grant Full Sudo to Jobs

Sudo rules like `ci-job ALL=(ALL) NOPASSWD: ALL` defeat the purpose of an unprivileged account. Repository code can execute any command as root.

If a job needs a specific administrative action, evaluate moving that action into bootstrapping or a separate administrative service. If sudo is unavoidable:

- Allow only specific binaries with controlled arguments.
- Never allow shells, editors, package managers, or commands capable of arbitrary command execution.
- Avoid broad wildcards in paths or arguments.
- Control ownership and write permissions of binaries/scripts invoked via sudo.
- Write audit logs for every privilege elevation.
- Never allow PR jobs or untrusted code to invoke that command.
- Review and test the policy after every change.

Even a seemingly specific command can allow arbitrary execution if it reads configuration files, plugins, or scripts modifiable by the job.

### Reducing Linux Capabilities

Containers or processes do not need full host capabilities. Grant specific capabilities only when truly required by the task and after impact assessment. Avoid running containers with `--privileged`, host PID/network namespaces, or mounting the full host filesystem.

An illustrative container configuration:

```bash
docker run --rm \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --user 10001:10001 \
  --network=ci-egress \
  registry.example/ci/test-runner@sha256:<VERIFIED_DIGEST>
```

Adjust this example to the runtime, tools, and write requirements. If the job needs to write to a workspace, mount only that directory with permissions matching the container user; do not expose broader host filesystems to work around permission errors. `no-new-privileges` helps prevent processes from gaining privileges via setuid/file capabilities, but does not replace dropping capabilities and limiting host access.

### Avoid Sharing the Docker Socket

Access to the host Docker daemon socket generally equates to broad control over the host, depending on daemon configuration. Do not mount the socket into jobs just to build images if an isolated alternative exists.

Consider rootless builders, per-job isolated daemons, BuildKit with restricted privileges, or ephemeral builder VMs. If a privileged daemon remains necessary, place it in a separate pool, restrict allowed clients, and deny access to untrusted PR code.

### Controlling Windows Privileges

On Windows, inspect privileges such as:

- Local Administrator membership.
- `SeDebugPrivilege`, `SeImpersonatePrivilege`, `SeBackupPrivilege`, and other sensitive rights.
- Permissions to install services or drivers.
- Permissions to edit scheduled tasks, system registry keys, and startup paths.
- Permissions to read credential stores or other users' profiles.
- Access to named pipes or the Service Control Manager.

Grant only necessary user rights. Do not add job accounts to the Administrators group to install tools or run tests; use pre-built images or separate administrative services.

## 6. Installing Per-Job Tools Without Expanding Host Privileges

### Prefer Packaged and Verified Tools

When a job needs a tool missing from the base image, safe options include:

- Specialized images that have been built, scanned, signed, and promoted.
- Digest-verified toolchain containers running as unprivileged users.
- Binaries fetched from approved sources, verified by checksum/signature, and placed inside the isolated workspace.
- Packages installed into virtual environments or user-scoped directories rather than system-wide.
- Tools served via an internal artifact repository with restricted read access.

Never fetch and execute scripts from default branches or mutable URLs. Never run package installers as root simply to install a test library.

### Separating Installation from Untrusted Code Execution

If tools must be installed before running repository scripts, perform preparation during image building or in a restricted-privilege setup step. Jobs must not be able to alter binaries shared by subsequent jobs.

- Install tools into the image or a job-specific workspace.
- Pin versions and checksums/digests.
- Verify publishers and provenance.
- Never place shared writable directories in the PATH of privileged jobs.
- Ensure job users cannot replace the runner agent binary or tools used by other jobs.
- Delete temporary tools after the job finishes if retention is unneeded.

### Preventing PATH Hijacking

If a job-controlled directory precedes trusted tool directories in PATH, code can drop a fake binary with the same name so later steps invoke it unintentionally. Set PATH explicitly, and never put workspace or shared writable directories ahead of system tools during privileged steps. For sensitive commands, invoke explicit paths or verify binary hashes.

Never use sudo to run a command resolved via a PATH modifiable by the job user. Audit ownership and write permissions of all directories containing executables.

## 7. Restricting Filesystems, Processes, and Job Data

### Dedicated Workspaces and Narrow Access

Every job should have its own workspace and temp directory. The job account may write only to required directories. Do not share home directories or writable cache directories across jobs of different trust tiers.

- Restrict read/write permissions by user and group.
- Never mount administrative home directories into jobs.
- Do not let credential files survive after the job.
- Restrict reading process environments of other users.
- Terminate child processes and daemons created by the job upon completion.
- Delete workspaces or destroy VMs per policy after the job.
- Store audit logs off-runner with separate write permissions.

If a job can execute arbitrary code, assume that code can read every file accessible to the job user. Do not rely on secrets merely sitting in a hidden directory or unprinted environment variables.

### Cache Management

Caches can hold executables, packages, configs, and job-generated metadata. A low-trust job can poison caches used by privileged jobs.

- Partition caches by repository, trust tier, and toolchain.
- Prevent PRs from writing caches shared with release/deploy.
- Verify integrity when consuming cached binaries or packages.
- Never cache secrets, tokens, or credential helpers.
- Limit write permissions and retention periods.
- Refresh caches whenever runners or dependencies are suspected of compromise.

### Secrets Do Not Belong in Images or Host Accounts

Never embed secrets in runner images, default config files, or the job account's profile. Issue credentials when needed by the job via a secret manager or short-lived workload identity. Only the specific job receives credentials, and only with required scope.

Runner hosts should not hold instance roles or machine identities with broad cloud permissions accessible to every process on the machine. If an agent identity is needed, separate it from workload identities and restrict its permissions to runner control. Jobs receive separate identities bound to repository, workflow, ref, and environment.

## 8. Separating Runner Administration from Workflow Execution

### Administration Through a Separate Control Plane or Service

The following actions require separate administrative permissions:

- Installing or updating the runner agent.
- Modifying images, bootstrap scripts, and toolchains.
- Registering, deleting, or moving runners between groups.
- Modifying runner labels and repository allowlists.
- Editing network policies, firewalls, and identity trusts.
- Reading admin logs or changing retention.
- Managing signing keys and platform credentials.

Do not allow workflow jobs to modify these settings themselves. Use a separate administrative pipeline with reviews, approvals, and auditing.

### The Runner Agent Must Not Be Modifiable by Jobs

The agent controlling the runner is authorized to receive and execute jobs. The job account must not have write permissions to the agent's binary, configs, service unit, or update directory. If the agent and job run under the same user with write access to critical files, workflow code can alter how the runner handles subsequent jobs.

- Place agent binaries/configs under administrative ownership.
- Restrict the job to its dedicated workspace.
- Restrict process signaling or service control.
- Separate agent logs from job-written logs.
- Verify agent and image integrity at runner startup.
- Recreate the runner if the agent or host is modified out of policy.

### Short-Lived Bootstrap Permissions

Registration tokens or bootstrap credentials require short lifetimes and narrow scopes. Never place them in images or shared environment variables. Runner provisioning must bind groups at the control plane rather than allowing workflows to assign themselves to privileged pools.

## 9. Monitoring, Updating, and Handling Drift

### Tracking Inventory and Changes

Maintain data for each image/runner:

- Image digest and OS version.
- Package inventory/SBOM.
- Runner agent version.
- Job execution user, group memberships, and privileges.
- Services, daemons, and open network ports.
- Sudo/capabilities/user rights.
- Toolchains and installation sources.
- Build date, scan date, and last update timestamp.
- Owner, trust tier, and runner group.

Compare live runners against standard images. Alert on new packages, unknown-origin binaries, newly enabled services, user/group changes, modified system files, or expanded privileges.

### Key Metrics to Observe

- Package and vulnerability counts per image version.
- Number of jobs running under privileged accounts.
- Number of privilege elevations or sudo invocations.
- Accesses to Docker sockets or administrative endpoints.
- Processes surviving after job completion.
- Network egress to domains or subnets outside policy.
- Changes to PATH, tool binaries, or executable directories.
- Runners not recreated after low-trust jobs finish.

Never record tokens or secrets in monitoring logs. Logs should capture runner ID, job ID, user identity, image digest, command category, exit status, and correlation ID.

### Responding When a Runner Is Compromised

If anomalous packages, binaries, privileges, or processes appear on a runner:

1. Stop accepting new jobs and isolate the runner from sensitive networks.
2. Revoke workload identities, bootstrap tokens, and potentially exposed credentials.
3. Identify jobs, repositories, artifacts, caches, and environments that passed through the runner.
4. Preserve off-host logs and required evidence.
5. Inspect the agent, image, startup tasks, services, and filesystem drift.
6. Destroy or rebuild the host from a verified image; do not merely delete the workspace.
7. Refresh caches and evaluate artifacts produced during the impacted period.
8. Rotate secrets if jobs may have read them.
9. Re-run builds and security gates using clean runners.
10. Document root causes and update images/policies to prevent recurrence.

## 10. Example: Migrating a Runner from Administrator to a Restricted Job Account

Suppose a self-hosted Windows runner currently runs its agent under Local Administrator because jobs historically needed to install compilers and control services. A pull request could run scripts with admin-equivalent rights. The goal is to reduce job privileges while preserving build capability.

Plan:

1. Inventory which commands genuinely require installing compilers or altering the system.
2. Pre-bake compilers and SDKs into a pre-built and tested runner image.
3. Run the agent or job worker under a service account excluded from Administrators if the platform supports user separation.
4. Isolate workspace and temp directories, restricting ACLs solely to the job account.
5. Move agent and image update permissions into an administrative pipeline.
6. Issue short-lived workload identities for jobs needing to read artifacts or write build outputs.
7. Remove production secret access, host credentials, and service modification rights from the job account.
8. Test builds/tests and inspect logs to confirm admin rights are unnecessary.
9. If a task genuinely requires elevated rights, move it to a narrow service/broker with APIs and auditing, or a separate privileged job with approvals.
10. Revoke Administrator rights once all workflows are verified on the new model.

Example verification commands on Windows:

```powershell
whoami /all
whoami /groups
Get-CimInstance Win32_Service |
  Where-Object { $_.Name -like '*runner*' } |
  Select-Object Name, StartName, State
```

These commands inspect token user/group memberships and service accounts. Service names vary by runner product. Compare outputs against organizational policy; do not merely verify the account name lacks the word `admin`.

## 11. Testing Software and Privilege Reduction

Test on staging images or canary runners before rolling out to the full pool.

| Test scenario | Expected result |
|---|---|
| Job tries to install a system-wide package | Denied due to lack of admin privileges |
| Job tries to use sudo or run as Administrator | Denied or limited strictly to policy-allowed narrow actions |
| Job tries to read an admin user's home files | Denied by ACL/permissions |
| Job tries to modify the runner agent or service | Denied and logged |
| Job tries to access an ungranted Docker socket | Unable to connect |
| Job tries to write to a shared toolchain directory | Denied |
| Job tries to add a fake binary to a privileged step's PATH | Privileged step refuses binaries outside the allowlist |
| Job tries to read secrets of another environment | No credentials issued or access denied |
| Job ends with a background process remaining | Runner kills process or is destroyed before next use |
| Image contains packages outside inventory | Drift/policy scan detects and blocks pool admission |
| Extra tool has a mismatched checksum | Installation fails |
| New runner image misses a required tool | Canary catches the failure before broad promotion |

### Acceptance Criteria

- The job account holds no system-wide administrative privileges.
- Jobs cannot modify the agent, image, or host configuration.
- Pre-installed tools have inventory entries, owners, and versions.
- Unnecessary software is removed or moved to separate images.
- Extra tools are source-verified and installed within restricted scopes.
- Workspaces, caches, secrets, and processes are isolated by job/trust tier.
- No out-of-policy access paths to Docker sockets or management networks exist.
- Logs and alerts track privilege changes, packages, and drift.
- Builds/tests and release processes still function with least privilege.
- Runners can be recreated from verified images.

## 12. Runner Image and Job Account Review Checklist

- [ ] Inventory exists for packages, binaries, services, daemons, toolchains, and runner agent.
- [ ] Every component has an owner, purpose, version, and source.
- [ ] Base images are supported, pinned, and source-verified.
- [ ] Images contain only tools needed for the corresponding trust tier/workload.
- [ ] Administrative tools are separated from runners executing application code.
- [ ] Images are scanned, have SBOMs/provenance, and release by immutable digest.
- [ ] Runner images are rebuilt rather than manually patched on live machines.
- [ ] Jobs run under unprivileged users/service accounts.
- [ ] Job accounts lack full sudo or Administrator privileges.
- [ ] Filesystems, workspaces, temp, and caches have dedicated ACLs/permissions.
- [ ] Linux capabilities, Windows privileges, and container runtimes are restricted.
- [ ] Docker sockets or broad host filesystems are not mounted into untrusted jobs.
- [ ] PATH and executable directories prevent jobs from swapping binaries in privileged steps.
- [ ] Extra tools are pinned, checksum/signature verified, and installed within narrow scopes.
- [ ] Secrets and workload identities are issued per job, never embedded in images or host profiles.
- [ ] Runner agent, services, and images are administered only by a separate pipeline/admin identity.
- [ ] Drift detection, audit logs, and runner isolation/recreation processes are in place.
- [ ] Escalation, cross-access, and out-of-policy software installation behaviors have been tested.

Reducing pre-installed software and job execution account privileges makes runners easier to control, update, and investigate. Minimal images shrink the number of exploitable components; unprivileged accounts bound the impact of executed code; and segregated administration protects the agent and host from workflows. When these measures are verified across proper runner groups and trust tiers, pipelines can run builds, scans, and deploys with smaller privilege scopes while retaining evidence of the images, toolchains, and identities involved in producing artifacts.
