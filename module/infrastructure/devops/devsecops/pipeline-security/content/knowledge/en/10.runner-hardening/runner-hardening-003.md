# Segregating Runner Pools by Trust Level and Privilege Level

A runner is where workflows execute code, build scripts, dependencies, testing tools, and deployment commands. A runner can access workspaces, caches, internal networks, secrets, or credentials granted to a job. Consequently, if workloads with different trust levels run together on a single runner pool, the boundaries between them are easily broken.

For example, a pull request from a fork can run scripts controlled by an external contributor. If that job runs on the same machine or pool as a production release job, untrusted code may attempt to read leftover data, exploit host configurations, poison caches, or reach credentials used by privileged jobs. Distinguishing jobs solely with labels such as `trusted` and `untrusted` is insufficient if both labels still point to the same machine, network, and highly privileged identity.

Runner pools must be segregated by **the trust level of the executed code** and **the privilege level required by the job**. Runner pools must enforce real boundaries across machines, identities, networks, secrets, caches, and control plane access. A job may only be routed to a pool that meets its required isolation and privilege profile.

This lesson covers classifying workloads, designing runner groups, controlling scheduling permissions, isolating machines and data, managing identities, operating, and testing boundaries between pools. The focus is protecting the entire CI/CD pipeline from source code and workflow definitions through runners, dependencies, secrets, and release artifacts.

## Learning Objectives

After this lesson, learners can:

- Classify jobs by code source, trust level, and required privileges.
- Design separate runner groups for untrusted code, internal builds, releases, and production deployments.
- Distinguish runner group authorization from runner labels and workflow runner-selection conditions.
- Choose appropriate isolation levels across jobs, VMs, hosts, networks, workspaces, and caches.
- Prevent credentials, secrets, data, and artifacts from leaking between runner groups.
- Establish least privilege, governance processes, image updates, and runner monitoring.
- Verify through testing that workloads in lower-trust pools cannot execute on or access resources of privileged pools.

## 1. Why Runners Must Be Segregated by Trust Level

### The Runner Is an Execution Boundary

A runner is not just a place that receives commands from the control plane. It downloads source code, launches processes, installs dependencies, runs tests, produces artifacts, and may receive tokens to access external services. During execution, running code can read whatever the job account is permitted to read and affect whatever the host or network permits.

A build job can execute repository scripts, package lifecycle hooks, Makefiles, Dockerfiles, or build plugins. A test job can run code modified by a pull request. A deploy job may hold permissions to update production. If these jobs share long-lived runners, workspaces, or credentials, code in lower-trust jobs can impact higher-privilege jobs.

Common attack paths include:

- Reading files, environment variables, process arguments, or credentials left behind by a previous job.
- Exploiting daemons, sockets, mounts, or host privileges exposed by the runner.
- Poisoning caches, tool directories, or shared dependencies so malicious code runs in a subsequent job.
- Abusing the runner's network access to reach internal services or metadata endpoints.
- Compromising a runner and using registration credentials, runner tokens, or machine privileges to affect the control plane.
- Altering artifacts, reports, or test results before a release job consumes them.

### Pool Segregation Limits Blast Radius

When runners are properly grouped, a job from an untrusted source can only affect resources designed for that risk level. Internal build jobs have no permission to deploy to production. Deploy jobs only accept verified artifacts and hold dedicated identities. An incident in one pool does not automatically open a path into another.

Segregation also enables applying distinct policies for:

- Permitted source repositories and workflows.
- Token permissions, secrets, and workload identities.
- Network egress and connectivity to internal systems.
- Machine images, host admin rights, and Docker socket access.
- Caches, workspaces, temporary artifacts, and stored data.
- Machine lifetimes and post-job cleanup methods.
- Administrators, approvers, and retained logs.

## 2. Classifying Workloads Before Creating Runner Groups

Do not begin by creating machine groups named after teams and assigning jobs arbitrarily. Classify by **code source**, **trust level**, **required privileges**, and **impact if the job is compromised**.

### Reference Trust Tiers

| Workload group | Code source and conditions | Typical required permissions | Appropriate runner |
|---|---|---|---|
| Untrusted code checks | Pull requests from forks, unreviewed branches, external inputs | Read necessary code, run tests; no production secrets | Ephemeral runner, strong isolation, restricted network |
| Internal build and test | Revisions controlled per repository policy | Read source/dependencies, write build artifacts to a dedicated namespace | Dedicated build pool, ephemeral or strongly cleaned runners |
| Artifact scanning and verification | Immutable artifacts from identified builds | Read artifacts, read metadata/provenance, submit scan results | Dedicated scan pool, read-only permissions |
| Signing and release | Protected release workflows, artifacts past security gates | Sign or write artifacts in the release namespace | Isolated release pool, dedicated identity, restricted signing rights |
| Staging deployment | Verified artifacts, valid deploy requests | Read artifacts by digest, update staging resources | Dedicated staging pool, role scoped solely to staging |
| Production deployment | Protected workflows, valid approvals, passing digest and provenance | Deploy specified production services | Dedicated production pool, short-lived identity, restricted network |
| Runner platform administration | Image changes, runner updates, registration and policy management | Runner/control plane admin permissions | Separate administrative environment; never run arbitrary app code |

These tiers serve as a reference model. Organizations may combine or split groups depending on platforms and risks, but must prove the trust and privilege boundaries between them.

### Classify by Workflow and Trigger, Not Just Repository

A single repository can contain both externally proposed code and production release workflows. Thus, an entire repository cannot be assumed uniformly trusted. The same repository may require:

- Pull request jobs running on low-trust runners.
- Post-merge jobs running on an internal build pool.
- Release jobs running only from protected workflows/refs.
- Production deploy jobs requiring environment approvals and dedicated workload identities.

Reusable workflows must also be evaluated by their actual source and revision. If a shared workflow can be edited by low-trust contributors, do not place it on a privileged runner pool merely because the calling repository is internal.

### Assessing Actual Privileges

For each job, list the privileges a process can exercise:

- Permissions on repositories, package registries, and artifact stores.
- Readable secrets and tokens.
- Assumable workload identities or cloud roles.
- Network routes to internal services, metadata endpoints, and control planes.
- Privileges on the host, container runtime, filesystem, and devices.
- Write access to caches, workspaces, or shared storage.
- Ability to modify runners, workflows, policies, or deployment environments.

Code trust level and job privilege level are two distinct dimensions. Reviewed internal code can still contain bugs or malicious dependencies. A job without secrets that has internal network access can still cause severe impact. Use both dimensions when deciding runner groups.

## 3. Designing Runner Groups and Permission Boundaries

### Example Pool Segregation Architecture

```mermaid
flowchart TB
    subgraph LOW["Low-trust pool"]
      PR["Pull requests / unreviewed code"] --> L["Ephemeral PR runners"]
      L --> LR["Basic tests and checks"]
    end
    subgraph BUILD["Internal build pool"]
      SRC["Accepted revisions"] --> B["Build runners"]
      B --> BA["Digest-addressed build artifacts"]
    end
    subgraph VERIFY["Verification pool"]
      BA --> S["Scan / provenance verification"]
      S --> G["Security gate"]
    end
    subgraph RELEASE["Release pool"]
      G --> R["Release/signing runners"]
      R --> RA["Signed release artifacts"]
    end
    subgraph PROD["Production pool"]
      RA --> A["Approvals and deploy runners"]
      A --> P["Production"]
    end
    L -. "No routes/credentials" .-> R
    L -. "No routes/credentials" .-> A
```

The diagram shows the flow of artifacts and release decisions. Low-trust runners do not need access to release or production pools. Artifacts pass through build, verification, and approval steps; production jobs receive privileges only when conditions are met.

### Segregation Rules

- Separate runners by trust tier and target environment, not just by OS or machine size.
- Use dedicated pools for workloads permitted to read secrets, sign artifacts, write release registries, or deploy.
- Never run untrusted pull request code on pools with production credentials or networking.
- Do not reuse a machine that ran untrusted code for a higher-privilege job without a reliable host recreation mechanism.
- Separate the runner administration group from application workflow execution groups.
- Restrict which repositories and workflows may use each runner group.
- Keep the number of runner groups manageable to govern, yet sufficiently segregated for real risk boundaries.

### Runner Labels Are Not Security Boundaries

Labels such as `linux`, `x64`, `trusted`, or `production` primarily help workflows pick an appropriate runner. If users can set labels themselves or select labels without access restrictions, labels do not prove a workload is authorized to use that machine group.

Distinguish clearly:

- **Runner group authorization:** determines which repositories or workflows are allowed to use a runner group.
- **Runner labels:** select machines within a group by OS, architecture, or capability.
- **Workflow conditions:** decide whether a job runs based on event, branch, approval, or gate results.
- **Host/network isolation:** restricts what processes can access once scheduled.

These layers complement one another. Do not replace runner group authorization with a safe-sounding label name. Do not rely on `if` conditions in a workflow if contributors can alter those conditions in an untrusted revision.

### Example Runner Group Selection

On platforms supporting runner groups and labels, workflow configuration can reference a governed group:

```yaml
jobs:
  test-untrusted:
    runs-on:
      group: pr-isolated
      labels: [linux, x64]
    permissions:
      contents: read
    steps:
      - run: ./scripts/test-untrusted-code.sh

  deploy-production:
    needs: [build, security-gate]
    environment: production
    runs-on:
      group: production-deploy
      labels: [linux, x64]
    permissions:
      contents: read
      id-token: write
    steps:
      - run: ./scripts/deploy-verified-artifact.sh
```

This illustrates the syntax of a platform supporting runner groups. Group configuration, repository allowlists, workflow restrictions, and administrative permissions must be enforced at the control plane. Simply declaring a group in a workflow creates no boundary if that group allows every repository to use it.

Production jobs also require mandatory conditions for builds, security gates, provenance, and approvals. Runner groups only limit where jobs run; they do not replace release policies or artifact verification.

## 4. Machine Isolation and Runner Lifecycle

### Prefer Ephemeral Runners

An ephemeral runner is created for a single job or short execution turn, then destroyed and replaced by a fresh machine from a controlled image. This is a strong way to reduce leftover data between jobs.

Long-lived runners can retain:

- Files in workspaces and temporary directories.
- Credentials cached by SDKs or tools.
- Processes still running after a job finishes.
- Package, build tool, or dependency caches.
- SSH known_hosts, configs, sockets, and configuration files.
- Logs, crash dumps, or diagnostic data.
- Unapproved modifications to the host.

Cleaning the workspace does not guarantee removal of all host traces. A job can modify system packages, daemons, startup scripts, or background processes. For untrusted workloads and high-privilege workloads, the safer approach is using dedicated machines and recreating hosts after every job.

### Choosing the Right Isolation Level

| Mechanism | Protection level | Limitations to note |
|---|---|---|
| Separate workspace directory | Basic | Does not prevent host access, other processes, or machine-level credentials |
| Separate container on same host | Better for process isolation | Shares kernel; mount, capability, and runtime settings can break boundaries |
| Dedicated VM per job | Stronger than containers in many cases | Requires managing hypervisor, images, metadata, and networking |
| Ephemeral machine/VM per job | Reduces cross-job residue | Requires secure bootstrap, trusted images, and proper destruction |
| Dedicated pool or account per trust tier | Further separates networking and admin rights | Requires independent control of routing, IAM, logs, and management |

With untrusted code running alongside high-privilege jobs, do not rely solely on containers sharing the same host as the only boundary. Choose dedicated VMs or ephemeral machines when the impact of container escape or host compromise is unacceptable.

### Protecting Runner Images

The runner image is part of the software supply chain. If an image contains outdated packages, unknown-origin agents, altered bootstrap scripts, or baked-in credentials, every job running on it inherits that risk.

- Build images from controlled sources and build processes.
- Pin versions of the OS, runner agent, toolchains, and critical packages.
- Scan for vulnerabilities and verify configurations before releasing images.
- Sign or store provenance for images; deploy by digest or immutable version.
- Separate images by trust tier if required privileges, tools, or networks differ.
- Update and replace images on schedule; do not solely patch machines manually.
- Restrict who can modify the image pipeline and bootstrap scripts.
- Never place access keys, tokens, or shared secrets inside images.

### Bootstrapping and Registration

Runner registration must be protected. Registration tokens or bootstrap credentials must be short-lived, narrowly scoped, and never embedded into long-lived images. Permissions to create runners, assign them to groups, and edit runner policies must belong to a separate administrative group.

A runner must not self-select a privileged group based on inputs provided by workflows or contributors. The control plane must determine groups and usage rights from protected configuration.

## 5. Segregating Networks and System Access

### Network Segmentation

Low-trust runners should have the minimum required network paths. Do not allow PR runners direct access to:

- Cloud metadata services or host credential endpoints.
- Kubernetes APIs, control planes, or management subnets.
- Production databases, internal admin services, and secret managers.
- Registries with permission to write release artifacts.
- Runner management APIs or endpoints controlling other pools.

For jobs needing to download dependencies or submit results, use proxies or egress allowlists scoped to needed domains/services. Monitor DNS, outbound connections, and traffic to sensitive endpoints. Do not open the entire internal network just so a job can fetch packages.

### Dedicated Identities per Runner Group

Each pool or job must use a workload identity matching its task:

- PR runners: no production identity; read-only repository token if needed.
- Build runners: read source/dependencies and write artifacts to a build namespace.
- Scan runners: read artifacts and submit scan results.
- Release runners: sign or write artifacts after security gates.
- Production deploy runners: deploy specific services after approvals.

Trust policies should bind issuer, audience, repository, workflow, ref, environment, and necessary claims. Do not use a single broad administrative role for every runner in the organization.

### Do Not Run Application Code on Runner Admin Hosts

Machines managing runners with rights to edit images, runner groups, registrations, or the control plane must be separated from workflow execution pools. Do not use the same host both to administer pools and to run pull request code. If an admin machine is compromised, attackers can alter runner configurations or inject code into future jobs.

## 6. Segregating Workspaces, Caches, and Artifacts

### Workspaces and Temporary Data

Workspaces can contain source code, build files, temporary secrets, package manager configs, and test data. On long-lived runners:

- Create a fresh workspace for each job and delete it upon completion.
- Do not share home or temp directories across workloads of different trust tiers.
- Clear credential files, SSH agent sockets, cloud configs, and token caches.
- Stop background processes and services launched by the job.
- Restrict workspace read permissions from other users.
- Keep audit logs outside the runner so cleanup cannot erase evidence.

If a job can execute arbitrary code, assume that code can read every file accessible to the job user. Do not rely on secrets merely sitting in a hidden directory or unprinted environment variables.

### Caches Can Be a Poisoning Channel

Caches speed up builds but can pass data created by low-trust jobs to privileged jobs. A pull request can write a cache containing modified binaries, scripts, packages, or metadata. If a release job reuses that cache, it may execute or release poisoned content.

Measures:

- Partition cache keys and cache namespaces by repository, trust tier, branch, and toolchain.
- Prevent jobs from forks from writing caches trusted by release jobs.
- Do not share writable caches between PR runners and release/deploy runners.
- Verify integrity of cached data upon use; never treat caches as trusted sources.
- Restrict caching directories containing executables or runnable scripts.
- Maintain policies to purge and rebuild caches after detecting a runner compromise.

### Artifacts Must Pass Verification Gates

Do not use workspaces or caches as direct transfer channels from untrusted jobs to privileged jobs. Use an artifact store with clear permissions, immutable identifiers, and digest/provenance verification.

Release or deploy jobs should fetch artifacts by approved digest. Do not fetch solely by mutable tags like `latest`. Verify signatures, provenance, source commits, and builder identities before use. Segregated runner groups reduce unauthorized access, while digests and attestations detect artifact substitution.

## 7. Governing Runner Group Usage Permissions

### Controlling Who Can Schedule onto Which Group

At the control plane, define:

- Which repositories are allowed to use each group.
- Which workflows are allowed to use privileged groups.
- Who can create, edit, delete, or move runners between groups.
- Who can modify labels, network policies, images, and registrations.
- Which conditions must pass before a production group can be used.
- Approval workflows for permission changes or adding repositories.

Do not grant organization-wide access to production runners just for workflow convenience. Every addition of a repository or workflow to a privileged group requires an owner and risk-based review.

### Controlling Configuration Changes

Runner groups, labels, runner images, network policies, and repository allowlists are all security configurations. Changing these settings requires:

- Pull requests or change requests with an author and an independent reviewer.
- Before/after configuration diffs and justification.
- Impact assessment covering permissions, networking, secrets, and environments.
- Post-deployment checks confirming accurate group and repository access.
- Audit logs of the principal who modified the configuration.

Ensure contributors cannot edit workflows to select a privileged runner group and simultaneously add their repository to the allowlist.

### Avoid Depending on Group Names or Labels

Group names only help humans understand intent. Real boundaries must come from authorization, host isolation, identity, networking, and policies. A group named `production-secure` that allows every repository to use it and shares hosts with PR jobs is not a trustworthy production pool.

## 8. Operating, Updating, and Monitoring Runners

### Configuration and Patch Management

- Maintain a runner inventory by group, host ID, image version, owner, region, and status.
- Track runner agent, OS, toolchain, and package versions.
- Patch or replace images per SLAs matching risk levels.
- Remove old or unsupported runners from privileged pools.
- Use immutable configurations or configuration management to detect drift.
- Monitor changes to runner groups, labels, networks, identities, and repository permissions.

### Behavior Monitoring

Capture sufficient fields for investigation:

- Runner ID, group, host/image version, and job ID.
- Repository, workflow revision, ref, trigger, and actor.
- Workload principal, role, audience, and accessed resources.
- Start/end timestamps, exit status, and cleanup result.
- Network egress to sensitive services.
- Artifact digest, provenance, and release/deployment ID.

Never write tokens or secrets to logs. Separate audit log write permissions from runner admin permissions. Alert when:

- A PR job is scheduled onto a release or production group.
- An unfamiliar repository appears in a privileged runner group's allowlist.
- A runner host drifts or runs an unapproved image version.
- A runner attempts to access metadata endpoints, management subnets, or production services outside policy.
- A job exercises a workload identity beyond expected scope.
- A runner does not terminate after a job or leaves abnormal processes running.
- A cache or artifact is written from a low trust tier and consumed in a high trust tier.

### Handling Suspected Runner Compromise

When signs indicate a runner was compromised:

1. Isolate the runner from the network and block it from receiving new jobs.
2. Revoke or invalidate associated credentials, bootstrap tokens, and workload identities.
3. Identify jobs, repositories, artifacts, caches, and environments accessed by the runner.
4. Preserve off-host logs and required evidence; stop using the runner for privileged tasks.
5. Destroy the host or rebuild from a verified image after completing necessary investigation.
6. Purge affected caches and assess artifacts produced during the impacted window.
7. Rotate potentially exposed credentials and inspect target system logs.
8. Restore the pool from approved images and policies; document root causes and preventative measures.

Do not simply wipe the workspace and return a suspected runner to the production pool. If the host or agent may have been compromised, restore trust from a verified source.

## 9. Example Implementation of Runner Pool Segregation

Suppose an organization has a payment application repository using self-hosted runners. Currently, one runner group serves pull requests, builds, scans, and deploys, with access to internal registries and cloud accounts. The goal is to split into four pools.

| Pool | Allowed sources | Permissions | Isolation and networking |
|---|---|---|---|
| `pr-isolated` | Pull requests, including forks | Minimal read token; no production secrets | Ephemeral VMs; restricted egress; no routes to internal subnets |
| `build-internal` | Merged revisions or protected build workflows | Read source/dependencies, write build artifacts | Ephemeral VMs; dedicated artifact namespace |
| `release-verify` | Artifacts by digest from valid builds | Read artifacts, scan, check provenance, sign/release per policy | Dedicated pool; restricted signing service/identity; no PRs |
| `production-deploy` | Approved release workflows | Read verified artifacts and deploy specific services | Ephemeral VMs; network to designated deploy APIs; production workload identity |

Processing flow:

1. Pull requests run on `pr-isolated`. Jobs receive no production secrets and cannot reach other runner groups.
2. After merging, builds run on `build-internal`, generating artifacts and provenance tied to the commit and builder.
3. `release-verify` reads artifacts by digest, executes security gates, and verifies provenance/signatures.
4. Authorized approvers approve the release per environment.
5. `production-deploy` obtains a short-lived workload identity, downloads the exact approved digest, and deploys.
6. Audit logs connect run ID, group, runner ID, principal, digest, approval, and environment.

If runner groups are distinguished only by labels while sharing hosts and credentials, segregation is incomplete. Verify scheduling permissions, host privileges, networking, identities, and shared data.

## 10. Migration Plan from a Single Shared Pool

Do not replace all runners at once without understanding workflows and dependencies. Migrate in controlled stages:

1. **Inventory:** list current runners, groups, labels, repositories, workflows, images, network routes, secrets, and identities.
2. **Classify:** assign trust tiers and privilege tiers to every job; flag jobs capable of running code from forks or unreviewed sources.
3. **Define boundaries:** decide which pools need dedicated VMs, accounts/networks, identities, and caches.
4. **Create new pools:** build images and configure registration, authorization, networking, and logging for each group.
5. **Pilot low-privilege jobs:** move PR or scan jobs to the new pool first; verify they cannot access out-of-scope resources.
6. **Migrate builds and releases:** separate artifact write, signing, and deploy permissions; verify provenance and digests at each step.
7. **Revoke legacy permissions:** remove unneeded secrets and credentials; restrict or decommission the shared pool.
8. **Test boundaries:** test scheduling to the wrong group, forbidden network access, cross-cache reads, and out-of-scope identities.
9. **Monitor:** track authentication errors, misrouted jobs, cache misses, runtimes, and abnormal activity.
10. **Update policies:** embed pool segregation into workflow templates, repository onboarding, and runner change processes.

During transition, if a workload cannot be separated immediately, document an exception with an owner, scope, compensating controls, and expiration date. Do not let exceptions become permanent or the default for new repositories.

## 11. Testing Boundaries Between Pools

Conduct tests in a staging environment or test repository to prove policies are actually enforced.

| Test scenario | Expected result |
|---|---|
| Pull request from a fork requests the production group | Control plane refuses to schedule |
| Workflow edits label to `production` | Cannot bypass runner group authorization |
| Repository not on allowlist requests the release group | Rejected before the job runs |
| PR job attempts to read production secrets | No production secrets or identities are issued |
| PR job attempts to reach metadata endpoint or management subnet | Network policy blocks and logs the attempt |
| PR job writes cache with the same key as release | Cache namespace or write permissions prevent cross-trust consumption |
| Build job attempts to assume production deploy role | Trust policy denies workload identity issuance |
| Runner finishes but a background process survives | Runner is destroyed or excluded from reuse |
| Runner image modified outside config | Drift detection alerts and privileged pool removes the runner |
| Artifact digest changes after scanning | Pre-deploy provenance/digest check fails |
| Runner marked compromised | Accepts no new jobs; related credentials are revoked |
| Deploy job invoked directly from an out-of-policy workflow | Target system rejects without valid identity/approval |

### Acceptance Criteria

A pool segregation design meets requirements when:

- Every job has a documented trust tier and privilege tier.
- The control plane restricts which repositories/workflows can use each runner group.
- Labels cannot substitute for authorization.
- Low-trust pool runners do not share hosts, credentials, writable caches, or sensitive networks with privileged pools.
- Production jobs run only from protected workflows and receive dedicated identities after security gates/approvals.
- Artifacts transfer by verified digest and provenance.
- Audit logs trace runners, groups, workflows, principals, and target actions.
- Procedures exist to isolate and rebuild runners after incidents.

## 12. Runner Group Review Checklist

- [ ] Workloads classified by code source, trust tier, and actual privileges.
- [ ] Pull requests from forks or unreviewed sources run only on low-trust groups.
- [ ] Build, scan, release/signing, and production deploy are separated by appropriate boundaries.
- [ ] Runner groups have repository/workflow allowlists governed at the control plane.
- [ ] Runner labels are used only to select machine capabilities, not treated as access control.
- [ ] Privileged pools do not execute untrusted code and do not share hosts with PR pools.
- [ ] Ephemeral runners or reliable host recreation mechanisms apply to high-risk workloads.
- [ ] Runner images have controlled sources, versions, patches, and release workflows.
- [ ] Registration credentials are short-lived, not baked into images, and unshared.
- [ ] Networking, metadata endpoints, management subnets, and egress are restricted by trust tier.
- [ ] Workload identities and secrets are scoped per job/environment; no production rights in PR/build jobs.
- [ ] Workspaces, caches, and artifacts are segregated; data from low-trust groups is never cross-trusted.
- [ ] Release artifacts are verified by digest, signature, and provenance.
- [ ] Audit logs record runner ID, group, workflow, principal, resources, and outcomes.
- [ ] Alerts, isolation procedures, credential revocation, and post-incident runner rebuilds exist.
- [ ] Tested wrong-group scheduling, cross-access, cache poisoning, and privilege escalation attempts.

Segregating runner pools by trust level and privilege limits where code can execute, what data jobs can read, and what resources credentials can modify. Boundaries only hold when enforced simultaneously across the control plane, host, network, identity, cache, and artifacts. When low-trust jobs cannot enter privileged pools or carry data into them, the pipeline better contains the blast radius of a compromised runner and protects release and deployment steps.
