# Build server

A build server is the component that orchestrates or executes steps that transform source code, dependencies, and configurations into artifacts that can be tested, packaged, or deployed. It may be a traditional CI server, a managed CI/CD service, a self-hosted build agent, a runner in Kubernetes, an ephemeral build machine, or a distributed build system. Build servers are typically granted permissions to read repositories, download dependencies, access registries, use secrets, and generate artifacts; some pipelines also have permission to deploy directly to production. Therefore, the build server is a critical part of the attack surface and a high-value target in the software supply chain.

A **build server** is the system that orchestrates and/or the machines that execute build jobs. This scope includes the control plane that manages projects, pipelines, credentials, and runners; the execution plane that runs scripts and toolchains; caches and workspaces; and connections to source control, package registries, artifact repositories, signing services, and deployment environments. When assessing security, it is necessary to distinguish the permissions of the orchestration system from the permissions of individual jobs, and to determine whether an untrusted pipeline can affect other jobs or steal system credentials.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying build servers helps identify which code can be executed, on which runners, under which identities, with access to which secrets and networks, producing which artifacts, and who can approve or deploy those artifacts. The goal is to isolate jobs, narrow permissions, protect credentials, maintain build integrity, and produce verifiable evidence of artifact provenance.

## 1. Where does the build server sit in CI/CD architecture?

A pipeline typically starts from a source control event such as a push, pull request, merge, or tag. The control plane determines the appropriate pipeline and runner; the runner fetches source, downloads dependencies, runs scripts, generates artifacts, stores logs, and sends results back to the orchestrator. Artifacts may be signed, verified, and then forwarded to test or production environments.

Common components:

- **CI/CD control plane:** manages projects, pipelines, workflows, jobs, approvals, credentials, and runner registrations.
- **Build agent/runner:** machine or container executing jobs.
- **Executor:** how jobs run, such as processes, containers, virtual machines, or Kubernetes pods.
- **Workspace:** directory holding source, dependencies, intermediate files, and job outputs.
- **Toolchain:** compilers, SDKs, build tools, package managers, linters, and test runners.
- **Dependency sources:** package registries, Git repositories, container registries, and binary mirrors.
- **Build cache:** caches for dependencies, compiler outputs, image layers, or build results.
- **Artifact repository:** storage for binaries, packages, container images, reports, and SBOMs.
- **Secret provider:** vault, cloud secret manager, or mechanism issuing credentials to jobs.
- **Signing/provenance service:** signs artifacts, issues attestations, and stores build evidence.
- **Deployment integration:** pipelines or services transferring artifacts to staging/production.
- **Observability:** logs, metrics, traces, audit events, and alerts.

### Conceptual build flow

~~~~mermaid
flowchart LR
    SC["Source control event"] --> CP["CI/CD control plane"]
    CP --> R["Isolated build runner"]
    R --> SRC["Checkout source"]
    SRC --> DEP["Fetch dependencies"]
    DEP --> BUILD["Build and test"]
    BUILD --> ART["Artifact repository"]
    ART --> VERIFY["Verify / sign / attest"]
    VERIFY --> REL["Release approval"]
    REL --> DEPLOY["Deployment environment"]
    SEC["Secret and identity provider"] --> R
    CACHE["Build cache"] <--> R
    R --> LOG["Logs / metrics / audit"]
    CP --> LOG
    VERIFY --> LOG
    classDef control fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef execution fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef supply fill:#eaf7ef,stroke:#43845a,color:#17452a
    class CP,SEC,LOG control
    class R,SRC,DEP,BUILD,CACHE execution
    class SC,ART,VERIFY,REL,DEPLOY supply
~~~~

The diagram shows a typical flow. A platform may use multiple runner pools, build services, caches, registries, and deployment controllers. The inventory must record both provider-managed components and organization-operated components.

## 2. Why is a build server a high-value asset?

Build servers process code and dependencies from multiple sources, often have broad connectivity, and hold automated privileges to perform work. If a job is controlled, an attacker can attempt to read secrets, tamper with artifacts, modify pipelines, take over runners, or use credentials to access other systems.

Key risks:

- Pipelines execute scripts controlled by untrusted contributors or forks.
- Runners share workspaces, filesystems, processes, or caches across jobs.
- Self-hosted runners have access to internal networks or cloud metadata.
- Secrets are placed into environments, logs, command lines, or temporary files.
- Jobs can use tokens exceeding the necessary repository or environment scope.
- Dependencies are substituted, packages hijacked, or registries spoofed.
- Build caches are poisoned and reused across projects/branches of differing trust levels.
- Artifacts are altered after building or fetched from unverified sources.
- Signing keys reside directly on runners and can be stolen.
- Pipelines hold production deploy permissions without approvals or provenance verification.
- Runner registration tokens or webhook secrets are exposed.
- Logs and artifacts retain sensitive data for too long.
- Build servers can become pivot points to source control, registries, or cloud accounts.

Impact depends on the effective permissions of the runner and pipeline. A runner that only builds a public project differs significantly from a runner that can read production secrets, publish official packages, and deploy workloads.

## 3. Control plane and execution plane

The control plane decides which jobs run, on which runners, and with which identities and configurations. The execution plane runs source code, dependency hooks, build scripts, and tests. The two planes have different trust boundaries.

### Control plane assets to protect

- Projects, repository connections, and pipeline definitions.
- Workflow triggers, branch/tag filters, and event mappings.
- Runner registrations, labels, tags, pools, and scheduling policies.
- Secret stores, variable groups, and credential bindings.
- Environment protections, approvals, and deployment permissions.
- Organization/team memberships and administrative roles.
- Webhooks, integration apps, and service connections.
- Artifact retention, package publishing, and signing configurations.
- Audit logs, policies, and configuration backups.

### Execution plane assets to protect

- Hosts, VMs, containers, or Kubernetes pods running jobs.
- Kernels, container runtimes, executors, and orchestration agents.
- Workspaces, temporary directories, and mounted volumes.
- Toolchains, package managers, and dependency caches.
- Process environments, file descriptors, and network connections.
- Credentials provisioned while jobs execute.
- Artifacts, test reports, core dumps, and build logs.
- Caches, local image layers, and residual data left after jobs.

A compromised runner may attempt to steal the agent's token to call the control plane, read data from other jobs, or alter build results. Therefore, the control plane must restrict runner commands and permissions; the execution plane must isolate processes, identities, and filesystems.

## 4. Build server discovery and inventory

Do not look only for machines named "build" or "CI". A build server can be a SaaS tenant, runner pool, autoscaling group, Kubernetes namespace, cloud build project, self-hosted agent, or vendor-hosted build machine.

### Discovery sources

- CI/CD organization, project, pipeline, and workflow inventories.
- Runner/agent pools, labels, tags, and registration records.
- Cloud accounts/projects, build services, and autoscaling configurations.
- Kubernetes clusters, namespaces, runner controllers, pods, and service accounts.
- Source control webhooks, application integrations, and deploy keys.
- Package registries, artifact repositories, and container registries.
- Secret managers, variable groups, and service connections.
- Network security groups, firewalls, routes, and egress policies.
- VM images, container images, and runner bootstrap scripts.
- IaC, pipeline-as-code, and build configuration repositories.
- Audit logs, runner heartbeats, job histories, and build metrics.
- Vendor/SaaS integrations and external build providers.

### Inventory fields to record

| Field | Information to record |
|---|---|
| Build system ID | Name, provider, organization, and project |
| Plane | Control plane, runner pool, or execution host |
| Owner | Platform, application, or vendor team |
| Environment | Development, staging, production |
| Runner type | Hosted, self-hosted, ephemeral, VM, container, or pod |
| Executor | Process, container, VM, or Kubernetes |
| Trust tier | Public/untrusted PR, internal CI, protected release |
| Source scope | Repositories, branches, tags, and triggers |
| Identity | Runner identity, job token, service account, and cloud role |
| Permissions | Repository, registry, secret, cloud, and deployment access |
| Network | Subnet, egress, DNS, proxy, and private endpoints |
| Toolchain | OS image, compilers, SDKs, package managers, and versions |
| Cache/workspace | Scope, persistence, cleanup, and sharing policy |
| Artifact | Destination, retention, signing, and provenance |
| Secret handling | Source, injection, scope, TTL, and masking |
| Logging | Job logs, audits, retention, and access control |
| Lifecycle | Image patching, runner updates, owner reviews, and decommission |

Reconcile declared runners against registered runners and actual jobs. An unowned runner may still accept jobs; a deleted pipeline may leave behind tokens, webhooks, or caches.

## 5. Pipeline and runner trust tiers

Not all source changes have the same trustworthiness. Pull requests from public forks, branches from new contributors, reviewed internal branches, and protected release tags require different permissions.

### Example trust tiers

| Tier | Job source | Appropriate permissions |
|---|---|---|
| T0: Public/untrusted | Forks, external pull requests, sample code | No production secrets; isolated runners; restricted egress |
| T1: Internal contribution | Unmerged internal branches | Necessary read permissions; limited test secrets |
| T2: Protected integration | Protected branches, reviewed commits | Can use scoped staging credentials |
| T3: Release | Protected tags or release workflows | Publish artifacts and sign via controlled services |
| T4: Production deploy | Verified artifacts and approvals | Deploy identity scoped to environment/resources |

This is a tiering model and must be adapted to the organization. An internal pull request can still contain untrusted code; trigger source, approvers, and the ability to alter pipelines all matter.

### Rules

- Do not pass production secrets into jobs running code from forks or untrusted contributors.
- Use separate runner pools for public/untrusted jobs and protected releases.
- Do not share workspaces or caches across different trust tiers.
- Grant publish/deploy permissions only to protected workflows.
- Verify the actual trigger rather than relying solely on branch names.
- Re-evaluate trust after pipelines are modified or workflows are invoked indirectly.

## 6. Runner isolation and ephemeral execution

Runners are where code executes, so their isolation determines whether a job can affect the host or other jobs.

### Models

- **Hosted runners:** provider operates the host and typically recreates environments per job or run session.
- **Self-hosted persistent runners:** organization manages long-lived machines; requires managing cleanup, patching, and credentials.
- **Ephemeral runners:** runners created for a single job or run and then destroyed.
- **Container executors:** each job runs inside a container; isolation level depends on the runtime and host.
- **VM executors:** jobs run in dedicated VMs; can provide stronger boundaries than containers when configured properly.
- **Kubernetes runners:** jobs run in pods; requires controlling namespaces, service accounts, security contexts, and node isolation.

### Isolation controls

- Prefer ephemeral runners for jobs processing untrusted sources.
- Do not run untrusted jobs on hosts holding secrets or production jobs.
- Separate runners by project, trust tier, and environment.
- Use minimal, patched, clearly versioned OS images.
- Run processes as non-privileged users.
- Restrict privileged containers, hostPath, host networking, and Docker sockets.
- Do not mount home directories or operator credentials.
- Clean up workspaces, temp files, processes, and credentials after jobs.
- Destroy VMs/runners upon completion where design permits.
- Limit CPU, memory, disk, processes, and runtime.
- Protect metadata services and host management interfaces.

Containers are not automatically a strong enough boundary if jobs can access Docker sockets, host filesystems, or privileged Kubernetes service accounts. Assess host and runtime permissions alongside container configurations.

## 7. Self-hosted runners and host hardening

Self-hosted runners typically need access to internal repositories, package registries, or private services. This makes them hosts with notable network positioning and credentials.

Verify:

- OS version, patch level, and image baseline.
- Local administrator/root access.
- SSH/RDP or remote management exposure.
- Agent service account and host permissions.
- Runner binary, update channel, and auto-update policy.
- Container runtime, kernel modules, and privileged mode.
- Mounted paths, shared folders, and temporary volumes.
- Local caches, package caches, and credential stores.
- Host firewalls, DNS, proxies, and egress.
- Endpoint detection, vulnerability management, and log forwarding.

Controls:

- Use immutable images or rebuild from golden images rather than prolonged manual patching.
- Disable unnecessary services and ports.
- Restrict host administrative privileges.
- Update runner agents and toolchains on schedule.
- Protect bootstrap tokens and registration secrets.
- Use endpoint monitoring and central logging.
- Check for drift and rebuild hosts upon signs of compromise.
- Do not place runners on workstations or production servers used for other purposes.

## 8. Pipeline definitions and source of truth

Pipeline-as-code may be stored in repositories alongside source. This enables review and versioning, but also means contributors may alter scripts, triggers, permissions, or secret retrieval.

Items to verify:

- Who has permission to edit pipeline definitions and reusable workflows?
- Are protected branches and required reviews enforced?
- Can pipelines be invoked from forks or tags?
- Can runner labels be changed to route jobs onto privileged runners?
- Are reusable workflows pinned by commit or immutable reference?
- Are shared pipeline templates overly broad in permissions?
- Can variables, environments, or secret references be overridden?
- Can path/tag/branch triggers be spoofed or expanded?
- Do workflows execute scripts from pull requests prior to approval?

### Controls

- Protect pipeline definitions like critical source code.
- Review workflow and permission changes alongside code.
- Use required reviewers or CODEOWNERS for pipeline, runner, and release policy files.
- Pin reusable workflows and actions/plugins to verified commit SHAs when supported.
- Restrict default job token permissions.
- Do not allow untrusted workflows to call privileged reusable workflows without clear boundaries.
- Use policy-as-code to check permissions, runner classes, and deployment targets.
- Monitor pipeline and runner label modifications.

Do not treat a merged commit as the sole evidence authorizing release. Verify branch protection, approvals, build identity, and artifact provenance.

## 9. Pull requests from forks and untrusted code

Pull requests from forks or external contributors may contain modified build scripts, tests, package hooks, or dependencies. When runners execute pipelines, that code can run with the job's privileges.

Risks:

- Scripts read environment variables or credential files.
- Dependency install hooks execute arbitrary code.
- Test processes read agent tokens or other workspaces.
- Jobs exfiltrate secrets over the network.
- Pipelines tamper with artifacts, reports, or statuses to conceal results.
- Jobs exploit the runner host or metadata endpoint.

Controls:

- Run untrusted PRs on dedicated, ephemeral runners without sensitive secrets.
- Restrict job token permissions to read-only if sufficient.
- Do not grant repository write, package publish, or deploy permissions.
- Do not use staging/production secrets in fork workflows.
- Restrict egress to approved destinations.
- Separate untrusted verification steps from privileged release steps.
- Require maintainer review before running workflows requiring secrets.
- Do not pass untrusted artifacts into privileged pipelines without verification.

If tests require credentials, create mock-data test credentials with narrow scopes in an isolated environment. Do not reuse real secrets solely for CI convenience.

## 10. Job tokens, service identities, and permission models

CI platforms typically issue automatic tokens to jobs for checking out source, updating statuses, downloading artifacts, or calling APIs. These tokens may be scoped to repositories, projects, organizations, or environments.

### Verification questions

- Does the token have read or write access to the repository?
- Can it create releases, tags, or packages?
- Can it modify workflows, secrets, variables, or runners?
- Can the token access other repositories in the organization?
- Does the token have a TTL and automatically revoke when the job ends?
- Is the token passed via environment, file, or credential helper?
- Which jobs can request tokens with elevated scopes?
- Which cloud accounts/projects do service connections have permissions on?

### Controls

- Set default permissions to the lowest level.
- Assign permissions per job rather than pipeline-wide where unnecessary.
- Use separate identities for build, publish, and deploy.
- Restrict repositories, environments, resources, and operations.
- Use short-lived tokens instead of long-lived personal access tokens.
- Revoke tokens when jobs finish or runners are destroyed.
- Do not print tokens or commands containing tokens into logs.
- Review token scopes periodically and when pipelines change.

## 11. Secret injection and credential hygiene

Build jobs may need credentials to fetch private dependencies, sign artifacts, or deploy. Secrets are high-value targets because runners typically execute repository-controlled code.

### Risks

- Secrets declared as environment variables for all jobs.
- Secrets printed when debugging or shell tracing is enabled.
- Secrets appearing in process arguments, command history, or build logs.
- Secrets written to artifact files, caches, or workspaces.
- Untrusted pull requests accessing secrets.
- A single credential shared across multiple projects and environments.
- Long-lived secrets lacking rotation.
- Masking bypassed via encoding, splitting, or transformation.

### Controls

- Provision secrets only to jobs and environments that need them.
- Use secret providers with auditing and policies.
- Prefer workload identity/federation to obtain short-lived credentials.
- Use separate test secrets for builds/tests.
- Do not enable shell tracing when secrets are present.
- Avoid passing secrets in command lines or URLs.
- Do not store secrets in artifacts, caches, test reports, or debug dumps.
- Mask logs, but do not rely on masking as the sole protective layer.
- Revoke and rotate credentials when runner compromise is suspected.
- Separate secret read permissions from secret policy modification permissions.

### Workload identity and OIDC federation

When CI platforms support OIDC federation, jobs can receive identity tokens carrying claims about repository, branch, workflow, environment, or job. Cloud providers verify the issuer, audience, and claims before issuing temporary credentials.

Constraints required:

- Trust policies accept only specific repositories/projects and workflows.
- Audience matches the target service being accessed.
- Branches/tags/environments are protected.
- Tokens have short lifetimes and minimal scopes.
- Avoid broad organization-wide wildcard claims unless necessary.
- Audit role assumptions and cloud API actions.

OIDC federation reduces the need to store long-lived access keys, but misconfigured trust policies can still grant permissions to untrusted pipelines.

## 12. Network egress and build server pivoting

Runners typically need access to source control, package registries, artifact repositories, and cloud APIs. If egress is unrestricted, malicious code can exfiltrate data or use the runner to pivot into internal networks.

Check:

- Do runners have routes to production subnets or databases?
- Can they access cloud metadata endpoints?
- Do DNS resolvers allow arbitrary queries?
- Do proxies authenticate and log requests?
- Is egress allowed to all ports/destinations?
- Can runners access Kubernetes or hypervisor control planes?
- Can untrusted jobs access private package registries?
- Can internal admin APIs be called from runners?

Controls:

- Use egress allowlists based on trust tier and job purpose.
- Separate runner subnets from production data planes.
- Block metadata endpoints when unnecessary and use provider protections.
- Restrict DNS, proxies, and outbound protocols.
- Open only required private endpoints.
- Use firewalls/security groups and workload-level network policies.
- Record flow logs and detect new destinations.
- Do not grant runners access to production databases merely for test convenience.
- Use test environments with mock data.

## 13. Dependencies, package managers, and build-time execution

Builds typically fetch dependencies from registries or Git. Package managers and build tools can execute scripts during installation or compilation. Therefore, dependencies are code executing within the runner's trust boundary.

Risks:

- Packages hijacked from maintainers or substituted.
- Typosquatting or dependency confusion.
- Version ranges not strictly locked.
- Git dependencies pointing to branches instead of immutable commits.
- Package install scripts executing unexpected commands.
- Registry mirrors modified or returning altered artifacts.
- Build tools/plugins automatically downloading code from the Internet.
- Transitive dependencies omitted from inventories.

Controls:

- Use lockfiles and inspect lockfiles during reviews.
- Pin versions or commits per policy.
- Use controlled, audited internal registries/proxies.
- Verify checksums/signatures where supported.
- Use dependency scanning and SBOMs.
- Restrict package manager lifecycle scripts where appropriate.
- Review plugins, build extensions, and toolchains.
- Monitor package namespaces and registry sources.
- Maintain a process to quarantine suspicious dependencies.
- Separate dependency caches by project and trust tier.

Dependency scanning does not replace provenance and reviews. A package without CVEs can still contain malicious behavior or be altered after approval.

## 14. Build caches and cache poisoning

Build caches accelerate pipelines by reusing dependencies, compiler outputs, image layers, or task results. If caches are shared across jobs of differing trust levels, attackers can tamper with data used by privileged jobs.

Risks:

- Untrusted PRs write caches read by release jobs.
- Cache keys omit branch, toolchain, dependency lock, or trust tier.
- Persistent runners retain files and credentials from previous jobs.
- Remote caches allow arbitrary client writes.
- Cache artifacts lack integrity checks.
- One project can read another project's cache.

Controls:

- Separate caches by repository, trust tier, and environment.
- Prevent untrusted jobs from writing caches used by protected releases.
- Use keys incorporating appropriate versions and input digests.
- Restrict writers and readers.
- Verify integrity of cache artifacts.
- Purge caches upon compromise detection or trust changes.
- Do not cache secrets, credentials, or sensitive files.
- Clean local caches on ephemeral runners.

A cache hit does not prove cached data is trustworthy. Release builds must verify cache origins and integrity per policy.

## 15. Artifact repositories and output integrity

Artifacts are outputs consumed by downstream testing, deployment, or customers. Artifacts can be binaries, packages, container images, firmware, static bundles, reports, or SBOMs.

Risks:

- Untrusted jobs overwrite release artifacts.
- Container tags can be moved.
- Artifact repositories grant overly broad delete/overwrite permissions.
- Deploy pipelines fetch artifacts by name instead of immutable digest.
- Artifacts are modified after signing or approval.
- Repositories become accidentally public.
- Retention or cleanup mistakenly deletes artifacts needed for investigation.

Controls:

- Separate upload, promote, delete, and administer repository permissions.
- Use immutable artifact versions or digests.
- Do not use mutable tags as the sole identifier for releases.
- Restrict repositories and namespaces by project.
- Allow only protected pipelines to publish release artifacts.
- Verify checksums/digests prior to deploy.
- Apply retention and access policies by data classification.
- Audit uploads, overwrites, deletes, and downloads.
- Separate test artifacts from production artifacts.

## 16. Build provenance, attestations, and reproducibility

Build provenance describes which source, dependencies, builder, and process produced an artifact. An attestation is structured evidence attached to an artifact or subject enabling recipients to verify claims.

Provenance information may include:

- Source repository and immutable commit digest.
- Branch/tag or release reference.
- Builder identity and build platform.
- Workflow/pipeline definition and version.
- Build parameters and environment.
- Dependencies/materials and digests.
- Build start/end timestamps.
- Artifact digest.
- Related policy, test, and approval results.

### Controls

- Generate provenance from trusted builders or services.
- Bind attestations to artifact digests, not just filenames.
- Verify issuer signatures and identities.
- Check that source commits, builders, and workflows belong to allowlists.
- Reject deployments when provenance is missing or fails policy.
- Retain evidence alongside artifacts for the required duration.
- Separate artifact creation permissions from release approval permissions.

Reproducible builds allow comparing outputs when rebuilding from identical inputs, but do not automatically prove inputs are safe. Source, dependencies, toolchains, and builder identities must still be managed.

## 17. Artifact signing and protecting signing keys

Signatures verify that artifacts or attestations were signed by a trusted identity/key and remain unmodified since signing. If signing keys sit on runners readable by arbitrary jobs, attackers can sign malicious artifacts.

Controls:

- Keep private signing keys in HSMs, KMS, or signing services where appropriate.
- Runners send digests and metadata to the signer; they do not receive raw private keys.
- Restrict signers by repository, workflow, branch, environment, and artifact type.
- Require provenance or policy checks prior to signing.
- Separate sign request, approval, and key administration permissions.
- Audit all signing events and key policy changes.
- Maintain rotation, revocation, and key compromise procedures.
- Verify signatures at promote/deploy steps.

A signature only proves signing source and integrity; it does not prove an artifact is safe if the signer mistakenly trusted a compromised pipeline or source.

## 18. Building container images and Docker/Kubernetes privileges

Building container images often requires access to container runtimes or build engines. Granting broad runtime privileges can allow jobs to affect the host or other workloads.

Configurations to inspect:

- Mounting the Docker socket or container runtime socket.
- Privileged containers or broad capabilities.
- Host PID/network namespaces.
- HostPath mounts to the host filesystem.
- Root users inside runner containers.
- Automatically mounted Kubernetes service account tokens.
- Permissions to create pods, secrets, services, or deployments.
- Build daemons shared across multiple jobs.
- Registry credentials stored in Docker configs or layers.

Controls:

- Prefer builders that do not require a privileged Docker daemon where feasible.
- If using a daemon, isolate hosts/VMs per job and restrict permissions.
- Do not mount Docker sockets for untrusted pipelines.
- Run rootless builders or isolated build services where appropriate.
- Use dedicated Kubernetes service accounts and minimal RBAC.
- Disable token automounting if jobs do not call the Kubernetes API.
- Restrict privileged mode, hostPath, and host namespaces.
- Do not embed credentials in image layers or retained build arguments.
- Scan images and verify base image provenance.

## 19. Toolchains, runner images, and build environments

Compilers, SDKs, package managers, actions/plugins, and runner images can all influence build outputs. Unmanaged toolchains can contain vulnerabilities, substituted binaries, or inconsistent versions across builds.

Check:

- Do runner images have immutable versions/digests?
- Are OS packages and toolchains patched?
- Are build tools/plugins pinned and source-verified?
- Are tools downloaded from the Internet during job execution?
- Do bootstrap scripts fetch binaries without checksums?
- Are different runner images used between release and testing?
- Do toolchains contain default credentials or configs?

Controls:

- Use golden images with owners, versions, and build provenance.
- Pin images by digest or immutable version.
- Build images through protected pipelines.
- Scan for vulnerabilities and inspect configurations periodically.
- Restrict dynamic tool installation during production release jobs.
- Verify toolchain checksums/signatures.
- Record compiler, SDK, and build tool versions in provenance.
- Rebuild images from source upon security updates.

## 20. Logs, test reports, and workspace data leakage

Build logs can contain environments, commands, paths, stack traces, test fixtures, tokens, or data fetched from private repositories. Test reports and crash dumps can also retain sensitive information.

Controls:

- Mask secrets, while still avoiding passing secrets into outputs.
- Disable shell tracing/debugging when handling credentials.
- Do not dump entire environments or process lists.
- Restrict who can view logs and artifacts.
- Apply retention per project and data classification.
- Mask personal data in test reports.
- Do not store unnecessary core dumps or memory dumps.
- Clean up workspaces and temp files after jobs.
- Restrict artifact uploads from untrusted workflows.
- Audit downloads of sensitive logs or artifacts.

Masking is not an absolute guarantee; secrets can be encoded, split, or written to files. The best design is withholding secrets from jobs that do not need them and preventing arbitrary scripts from reading credentials.

## 21. Webhooks, triggers, and event authenticity

Pipelines can be triggered by webhooks from source control, registries, issue trackers, or deployment systems. If triggers are unverified, attackers can send forged events, trigger unwanted builds, or abuse integration privileges.

Check:

- Do webhooks verify signatures or shared secrets?
- Are replay protections or stale timestamp rejections enforced?
- Do events verify repository, project, branch, and sender?
- Are event types and actions allowlisted?
- Are webhook tokens rotated and stored in secret managers?
- Can an integration trigger another project's pipeline?
- Can tag/release or branch deletion events be spoofed?
- Do jobs verify actual commit SHAs rather than solely trusting payloads?

Controls:

- Verify webhook signatures and timestamps per provider.
- Use dedicated secrets per integration.
- Validate repository/project IDs, event types, and commit digests.
- Restrict trigger and service connection permissions.
- Deduplicate events and enforce idempotency.
- Audit trigger sources, actors, and invoked workflows.
- Do not pull deployment targets or branches directly from unverified payloads.

## 22. Runner registration and lifecycle

Runner registration allows machines or agents to join and pick up jobs. Exposed registration tokens or bootstrap credentials can let rogue runners join, pick up jobs, or corrupt inventories.

Items to inspect:

- Who can create, register, delete, or move runners?
- Do registration tokens have TTLs and scopes?
- Are runners scoped to organizations/projects/repositories?
- Can labels/tags be set arbitrarily to pick up privileged jobs?
- Are offline or unowned runners revoked?
- Do runner agents update and authenticate the control plane?
- Can runner images containing registration credentials be cloned?

Controls:

- Use short-lived, narrowly scoped registration tokens.
- Separate runner groups by project/trust tier.
- Allow only admins to approve new runners or alter sensitive labels.
- Monitor new runners, offline runners, and unusual heartbeats.
- Delete runners upon decommission or suspected compromise.
- Do not bake registration tokens into shared images.
- Recreate ephemeral runners per job instead of long-term reuse.

## 23. Deployment credentials and release gates

Some build servers hold deploy permissions to automate releases. When they do, a build compromise can escalate to a production compromise.

Controls:

- Separate build identities from deploy identities.
- Allow only release workflows on protected branches/tags to deploy.
- Use environment protections and required approvers.
- Deploy artifacts by verified digest.
- Verify signatures, provenance, SBOMs, and policies prior to deploy.
- Scope cloud roles by account, namespace, service, and action.
- Use OIDC federation with narrow trust policies.
- Restrict permissions to edit deployment policies and approval rules.
- Maintain rollbacks, canaries, and post-deploy verification.
- Audit requesters, approvers, artifact digests, and targets.

Do not grant every build job production permissions simply because the pipeline deploys at the final step. Separate jobs and credentials by trust boundary.

## 24. Cloud build services and shared responsibility

With cloud build services, the provider may manage hosts, schedulers, or control planes. Customers remain responsible for project configurations, source, buildspecs, IAM, secrets, networks, artifacts, approvals, and logging.

Inventories must distinguish:

- Provider-managed infrastructure.
- Customer-managed runners or private workers.
- Project/build configurations.
- IAM roles and service accounts.
- Private network connections.
- Secret integrations and KMS keys.
- Artifact buckets/repositories.
- Log groups, retention, and exports.
- Triggers, webhooks, and source connections.
- Cross-account deployment roles.

Do not assume managed services automatically provide required isolation. Verify whether execution environments are reused, which private networks jobs can access, and what permissions are granted to build service identities.

## 25. Logging, monitoring, and anomaly detection

Build servers require telemetry to answer which jobs ran, which source was built, which runner executed, which identities were used, and which artifacts were produced.

### Metadata fields to record

- Organization/project/repository and workflow/job IDs.
- Trigger type, actor, branch/tag, and commit digest.
- Runner ID, pool, image digest, and trust tier.
- Job identity, service account, and cloud role.
- Secret references or secret access events (never secret values).
- Dependency sources and digests.
- Sanitized cache source/key metadata.
- Artifact name/digest, signing identity, and provenance ID.
- Approvals, deployment targets, and outcomes.
- Start/end times, exit statuses, and correlation IDs.

### Alerts

- New runners or runners registered outside change windows.
- Untrusted PRs running on runners holding secrets.
- Job tokens requesting broader scopes than baseline.
- Runners accessing new network destinations.
- Secrets read by unexpected workflows or branches.
- Changes to pipeline definitions, runner labels, or environment protections.
- Release artifacts overwritten or digests altered.
- Signing keys used outside permitted workflows.
- Unusual changes to cache keys or cache writers.
- Repeated job failures, abnormal runtimes, or unfamiliar processes.
- Deployments lacking valid approvals/provenance.
- Log/audit pipelines stopped or retention modified.

Do not log secrets or full environments to boost observability. Use identities, references, digests, and event metadata for traceability.

## 26. Controlled validation and testing

Test only on authorized CI organizations, repositories, runners, identities, and environments. Use test forks or repositories, mock secrets, and harmless artifacts. Do not attempt to steal production secrets, escape containers, access out-of-scope networks, or alter production runners to prove risk.

Verification steps:

1. Reconcile runners, pools, images, and owners against the inventory.
2. Identify the trust tier of each trigger and job.
3. Verify pull requests/forks do not receive production secrets or write tokens.
4. Confirm job tokens hold only required permissions.
5. Inspect runner job isolation, workspace cleanup, and cache separation.
6. Verify containers/VMs lack unnecessary privileged mounts or host credentials.
7. Check network egress and metadata endpoints per policy.
8. Verify secrets are injected only into approved jobs and do not appear in logs/artifacts.
9. Inspect dependency locks, registry sources, checksums, and SBOMs.
10. Verify untrusted caches are not consumed by release jobs.
11. Inspect artifact digests, immutability, signatures, and provenance.
12. Verify signing keys do not reside on runners and signer policies are restricted.
13. Confirm deployments accept only verified, approved artifacts.
14. Reconcile audits for runner registrations, pipeline changes, secret accesses, and deploys.
15. Verify runner decommissioning revokes credentials and deletes data per policy.

### Completion criteria

- Build systems, runners, and pipelines have owners and trust tiers.
- Untrusted jobs run in isolated environments without sensitive secrets.
- Identities and tokens have minimal scopes and clear lifetimes.
- Runners cannot access unnecessary networks or host resources.
- Dependencies, toolchains, and caches have controlled origins.
- Artifacts have immutable digests and verified provenance/signatures.
- Signing and deployment permissions are separated.
- Logs, audits, and monitoring provide traceability without leaking secrets.

## 27. Handling build server or runner compromise

When signs indicate a runner or pipeline has been compromised:

1. Identify affected runners, jobs, repositories, workflows, commits, and timestamps.
2. Stop jobs and isolate runners from networks per incident procedures.
3. Revoke potentially exposed runner registration tokens, job tokens, and credentials.
4. Revoke related cloud sessions, deploy tokens, registry credentials, and signing authorizations.
5. Preserve logs, audits, workspace snapshots, and evidence per procedure.
6. Inspect pipeline definitions, reusable workflows, runner images, and bootstrap scripts.
7. Inspect secret accesses, outbound connections, processes, and anomalous files.
8. Identify artifacts created or published during the impact window.
9. Quarantine suspicious artifacts and block deployments/promotions.
10. Rebuild artifacts from verified source and runner images.
11. Rotate keys/credentials and review trust policies.
12. Check for persistence via webhooks, runner registrations, service accounts, caches, or integrations.
13. Restore pipelines from the source of truth and verify approval policies.
14. Conduct post-incident reviews and update inventories/detections.

Deleting a runner from the UI is insufficient if credentials, caches, artifacts, or tokens were copied externally. Assess all credentials and artifacts that the job could access or produce.

## 28. Common design flaws

| Flaw | Risk | Mitigation |
|---|---|---|
| Runner shared between untrusted PRs and releases | Untrusted jobs can impact privileged jobs | Separate trust tiers and runner pools |
| Persistent runner without cleanup | Credentials/files from prior jobs persist | Ephemeral runners and workspace cleanup |
| Job tokens default to repo-wide write | Pipelines abused to modify source/releases | Per-job permissions and least privilege |
| Production secrets in fork workflows | Untrusted contributors can steal credentials | Withhold secrets; use dedicated test secrets |
| Runners have Docker socket or privileged mode | Jobs can compromise host/runtime | Rootless or VM isolation |
| Runners have access to production subnets | Build scripts can pivot to internal systems | Egress allowlists and network segmentation |
| Cache shared across trust tiers | Cache poisoning or corrupted artifacts | Separate cache namespaces and writer allowlists |
| Dependencies lack version locking | Builds may pull unreviewed code changes | Lockfiles, pinning, and digest verification |
| Mutable artifact tags | Deploys may pull different binaries | Immutable digests and signature verification |
| Signing keys reside on runners | Compromised runners can sign malicious artifacts | External signers/KMS and policies |
| Build and deploy share an identity | Build compromise can deploy to production | Separate identities and release gates |
| Logs store secrets and environments | Credential leakage | Secret hygiene, redaction, and access control |
| Long-lived runner registration tokens | Rogue runners can join pools | Short-lived, narrowly scoped tokens |
| Missing provenance | Hard to verify artifact origins | Attestations and policy verification |

## 29. Risk prioritization

Assess based on trust tier, runner privileges, secrets, networks, artifacts, and deploy capability.

| Scenario | Potential impact | Priority |
|---|---|---|
| Public PR runs on runner with production secrets and deploy access | Credential exposure and unauthorized code release | Critical |
| Persistent runner shared across many projects with broad internal access | Pivoting and cross-project access | Critical |
| Signing keys directly readable from runners | Signing malicious artifacts after runner takeover | Critical |
| Release artifacts lack digest/provenance verification | Undetected artifact substitution | High |
| Untrusted build cache consumed by release jobs | Cache poisoning impacting artifacts | High |
| Job tokens hold unnecessary write/admin scopes | Altering repositories or pipelines | High |
| Outdated runner image but isolated without secrets | Risk addressed based on exposure and exploitability | Medium to High |
| Public build jobs use only ephemeral runners without secrets | Narrower impact scope | Monitor |

Do not rank purely on SaaS vs. self-hosted. Evaluate actual runner isolation, trust tier, identities, networks, secrets, and publish/deploy permissions.

## 30. Change management and build server lifecycle

Build servers change when repositories, runner pools, toolchains, secrets, caches, registries, reusable workflows, or deployment targets are added. Every change can expand privileges or alter artifact origins.

| Phase | Actions required |
|---|---|
| Request | Record project, owner, source, trust tier, and outputs |
| Design | Select runner, executor, network, identity, secrets, and caches |
| Review | Inspect pipeline permissions, dependencies, artifacts, and release gates |
| Deploy | Use IaC/protected pipelines and approved runner images |
| Verify | Test isolation, secret access, provenance, and deploy policies |
| Operate | Patch runners, review tokens, monitor drift, and audit |
| Change | Review workflows, images, labels, caches, registries, and trust policies |
| Decommission | Delete runners, revoke tokens, purge caches/workspaces, and handle artifacts |

Ephemeral runners must self-destruct after jobs. Persistent runners require owners, patch schedules, and review deadlines. When decommissioning a project, remove related webhooks, service connections, secrets, caches, registry permissions, and runner registrations.

## 31. Practical example: container build and release pipeline

A payment service team uses CI to build container images. Initially, all pull requests and release jobs ran on the same self-hosted runner pool. Job tokens held repository write access; cloud access keys were stored in pipeline variables; the Docker socket was mounted into build containers. Artifacts were published to overwritable tags, and deploy jobs pulled those tags to deploy.

The inventory team identified that runners could reach private networks, registries, and cloud accounts. Unreviewed pull requests could execute scripts in the same pool as release jobs, while caches were shared and provenance was absent.

The team redesigned the setup:

| Component | Design | Controls |
|---|---|---|
| Untrusted PR | Dedicated ephemeral runners | No secrets, read-only tokens, and restricted egress |
| Protected build | Project-scoped runner pool | Separate workspaces and trust-tier caches |
| Runner image | Versioned, scanned images | Scheduled rebuilds and patching |
| Cloud identity | OIDC federation | Trust policies restricted by repo, branch, and workflow |
| Container build | Isolated builders | No Docker socket mounts in untrusted jobs |
| Dependencies | Lockfiles and registry proxies | Digest verification and SBOMs |
| Artifacts | Immutable repositories | Digest-based deployment |
| Signing | External signing service | Policies verifying provenance before signing |
| Release | Protected environments | Approvals and dedicated deploy identities |
| Audit | Centralized logs | Recording commits, runners, artifact digests, and approvers |

The team separated build jobs from deploy jobs. Build jobs create images and provenance; signers verify workflows/sources before signing digests; release jobs verify signatures, provenance, vulnerability policies, and approvals prior to deployment. Runners are destroyed after jobs, untrusted PR caches cannot be read by protected releases, and cloud credentials exist only for the duration of authorized jobs.

Staging tests verified that pull requests could not read secrets, call deploy APIs, write release caches, or reach production subnets. The team modified one byte of a test artifact to confirm digest/signature checks failed, then verified audit logs recorded commits, runner identities, signers, and deployment targets.

This example demonstrates that securing build servers requires combining source trust, runner isolation, identities, dependency integrity, artifact provenance, and release gates. A fast or green pipeline does not inherently prove artifacts are trustworthy.

## 32. Monitoring metrics

Useful metrics:

- Count of build systems, projects, runner pools, and runners by trust tier.
- Percentage of ephemeral runners and runners with managed images/versions.
- Count of untrusted jobs with access to secrets or internal networks.
- Count of job tokens with write/admin scopes.
- Count of long-lived credentials and mean time from detection to revocation.
- Percentage of pipelines using lockfiles and dependency digest verification.
- Percentage of release artifacts with valid SBOMs, provenance, and signatures.
- Count of artifacts deployed without approval or digest verification.
- Count of new runners, offline runners, and unowned runners.
- Percentage of caches separated by project/trust tier.
- Count of secret leakage findings in logs/artifacts.
- Count of changes to pipelines, runner labels, signer policies, and deploy roles.
- Time to patch/rebuild runner images after critical patches.

Define denominators and telemetry sources. Build success rates or pipeline speed do not reflect security posture without data on trust tiers, identities, artifacts, and release verification.

## 33. Self-check list

Before considering a build server managed, verify:

1. Have control planes, runners, executors, caches, registries, signers, and deployment integrations been inventoried?
2. Does each build system and runner have an owner, environment, and trust tier?
3. Do untrusted PRs run on isolated runners without receiving production secrets?
4. Are runners ephemeral or thoroughly cleaned up after jobs?
5. Do job tokens, service identities, and cloud roles have minimal scopes and clear TTLs?
6. Are secrets injected only into necessary jobs and kept out of logs/artifacts?
7. Is runner network egress restricted so it cannot pivot into production unnecessarily?
8. Are Docker sockets, privileged mode, hostPath, and Kubernetes service accounts controlled?
9. Are dependencies, toolchains, actions/plugins, and registry sources pinned/verified?
10. Are build caches separated by repository and trust tier?
11. Do artifacts have immutable digests, retention, and access controls?
12. Are provenance/SBOMs/signatures generated and verified prior to release?
13. Are signing keys kept off runners with restricted signer policies?
14. Are deployment identities separated from build identities and gated by appropriate approvals?
15. Are webhooks, runner registrations, and integration tokens protected and rotated?
16. Can audits trace source, commits, runners, identities, artifacts, and deployments?
17. Do procedures exist to isolate runners, revoke credentials, quarantine artifacts, and rebuild after incidents?

If any cannot be answered, document the build system, pipeline, runner, trust tier, identity, secret, network, cache, artifact, and person responsible for verification. A useful build-server inventory shows what code can run where, with what permissions, accessing which resources, producing which artifacts, and how those artifacts are proven to originate from a trusted build process.
