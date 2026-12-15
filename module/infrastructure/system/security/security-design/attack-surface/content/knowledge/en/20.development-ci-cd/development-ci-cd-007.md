# Deployment pipeline: inventorying and securing the deployment process attack surface

A **deployment pipeline** is an automated sequence of steps that carries changes from source code to running environments. A typical pipeline receives events from source control, checks and builds code, runs tests/scanners, packages artifacts, pushes artifacts to a registry, approves releases, and deploys to staging or production. Pipelines can be orchestrated by CI/CD platforms, GitOps controllers, release orchestrators, or automated scripts.

In attack surface management, the **deployment pipeline surface** comprises repositories and triggers, workflow definitions, runners/agents, build tools, dependencies, secrets, service identities, artifacts, registries, approval gates, deployment controllers, target environments, and audit trails. Pipelines typically have permissions to read private code, access secrets, publish packages, and modify production. Therefore, a compromised pipeline can turn a minor edit or malicious dependency into code released under a legitimate identity.

Security cannot be judged solely by whether a pipeline runs a scanner or requires one approver. The entire chain of trust must be controlled: who can trigger workflows, who edits workflows, what code runs on runners, which credentials are issued, which artifacts are created, how artifacts are verified, and which principals have deploy permissions. The goal is to ensure production receives only the exact artifact built from approved sources and processes, with traceable evidence.

## 1. Deployment pipelines in the CI/CD attack surface

A pipeline is a path from a change in source control to runtime behavior. A commit can trigger a workflow; the workflow runs scripts and dependencies on a runner; the runner produces an artifact; the artifact is stored in a registry; a deployment identity delivers the artifact to clusters, VMs, serverless platforms, or other systems.

A pipeline can perform sensitive actions:

- Reading repositories, package registries, and build data.
- Retrieving secrets or tokens to access external systems.
- Running scripts, compilers, plugins, tests, and dependencies supplied by multiple parties.
- Packaging container images, binaries, packages, manifests, or static assets.
- Publishing artifacts to registries or object storage.
- Modifying infrastructure, database schemas, Kubernetes workloads, or cloud services.
- Creating releases, signing artifacts, issuing attestations, and shifting traffic.
- Sending notifications or triggering downstream workflows.

If a step is compromised, attackers can alter code before building, steal secrets from runners, substitute dependencies, inject code into artifacts, alter image tags, bypass approvals, or use deployment credentials to alter production. Risks also arise from misconfigurations: shared runners, broad-scoped tokens, mutable artifacts, approvals unbound to digests, or untested rollbacks.

### 1.1. Distinguishing CI, artifacts, and CD

| Stage | Purpose | Key assets and risks |
|---|---|---|
| Source control | Store code, workflows, and reviews | Branch protection, reviewers, tokens, workflow changes |
| Continuous integration (CI) | Build, test, scan, and package | Runners, dependencies, scripts, secrets, build environments |
| Artifact publication | Store and distribute binaries/images/packages | Registries, tags/digests, signing keys, provenance |
| Continuous delivery/deployment (CD) | Approve and deploy artifacts | Deployment identities, environments, approvals, target APIs |
| Post-deployment | Verify, observe, and roll back | Runtime identities, health checks, traffic, release evidence |

CI builds artifacts and build evidence. CD selects accepted artifacts and deploys them into environments. Separating permissions between these two stages prevents an ordinary build workflow from automatically having permission to modify production. In GitOps systems, a pipeline may only update a manifest repository while an in-cluster controller executes deployments; both Git write access and the GitOps controller's identity must then be controlled.

## 2. Mapping the deployment flow and trust boundaries

A reference flow:

```mermaid
flowchart LR
    A[Developer / reviewer] --> B[Source repository]
    B --> C[Protected CI trigger]
    C --> D[Isolated build runner]
    D --> E[Build, test and scan]
    E --> F[Immutable artifact]
    F --> G[Sign and attest]
    G --> H[Artifact registry]
    H --> I[Release approval / policy gate]
    I --> J[Deployment identity]
    J --> K[Staging / production control plane]
    K --> L[Runtime workload]
    L --> M[Health, security and release telemetry]
    M --> N[Promote / rollback decision]
    N --> I
```

Trust boundaries to document explicitly:

- From contributor or pull request to repository protected branch.
- From workflow definition to script-executing runner.
- From runner to package registries, secret managers, and cloud APIs.
- From build output to artifact registry.
- From artifact to signatures, provenance, and SBOMs.
- From release approver to deployment principal.
- From CI/CD platform to Kubernetes/cloud/on-prem deployment control planes.
- From untrusted build environments to runners or production environments.

Do not allow a single identity to simultaneously edit source, build arbitrarily, sign artifacts, and deploy to production without special justification. Separating roles limits blast radius and clarifies where approvals belong.

## 3. Inventorying the deployment pipeline surface

Each pipeline requires a dedicated record linking it to applications, repositories, artifacts, target environments, and owners. Pipelines shared across multiple services must document privilege scopes and data separation controls.

| Group | Fields to record | Questions to answer |
|---|---|---|
| Identification | Pipeline ID, project, repository, application | Which pipeline deploys which component? |
| Triggers | Push, PR, tag, schedule, webhook, manual | Who can trigger execution? |
| Workflows | File/path, revision, reusable workflows, templates | Who can modify pipeline logic? |
| Runners | Hosted/self-hosted, image, OS, labels, network | Where does code run and does residual state persist? |
| Build | Compilers, toolchains, plugins, container base images | Which components produce artifacts? |
| Dependencies | Packages, actions, modules, lockfiles, sources | Where do dependencies come from and how are they pinned? |
| Identity | Users, service accounts, OIDC subjects, tokens | Under which principal does the workflow operate? |
| Secrets | Secret references, scopes, expiries, rotation | Which steps can read which secrets? |
| Artifacts | Type, name, digest, provenance, signatures | Which artifacts are released? |
| Registries | Repositories, namespaces, retention, ACLs | Who can pull/push/delete? |
| Approvals | Environments, reviewers, policies, change references | Who approves and exactly what content is approved? |
| Deployment | Targets, clusters/accounts, namespaces, regions | Which resources can the pipeline modify? |
| Releases | Versions, commits, artifact digests, rollouts | Can releases be traced back to source? |
| Recovery | Rollback artifacts, migrations, backups | Can we revert to a safe state? |
| Observability | Audits, logs, metrics, alerts | Can we trace who built/published/deployed? |
| Ownership | Engineering owners, platform owners, approvers | Who is accountable and reviews? |

### 3.1. Inventory data sources

Combine source control organization/project settings, CI/CD platforms, runner fleets, workflow repositories, package managers, artifact/container registries, secret managers, cloud IAM, Kubernetes RBAC, deployment controllers, GitOps repositories, audit logs, and service catalogs. Reconcile enabled workflows against actually executed pipelines, including schedules, webhooks, manual dispatches, and reusable workflows.

Do not inventory only active daily production pipelines. Experimental workflows, old release pipelines, unowned self-hosted runners, unused deploy keys, and tokens lingering in old projects can still provide access paths. Record dormant pipelines, temporary pipelines, and workflows running from forked repositories.

## 4. Source control, branch protection, and pull requests

The source repository is the pipeline's primary input. Anyone with permission to edit code or workflows can alter artifacts and deployment behavior. Protect application code as well as workflow definitions, build scripts, Dockerfiles, IaC, deployment manifests, and reusable workflows.

Controls to include:

- Protect main and release branches; require pull requests and independent reviews.
- Enforce status checks, tests, and policy checks before merging.
- Use CODEOWNERS or equivalent ownership mechanisms for workflows, IaC, and deployment policies.
- Restrict force pushes, branch deletions, and protection bypasses.
- Protect tags/releases so not every contributor can create production tags.
- Require MFA and manage organization permissions via owned groups.
- Review permissions of app integrations, deploy keys, bot tokens, and webhooks.
- Enable audit logging for changes to branch rules, members, tokens, and repository settings.
- Define commit signing/verified identity policies aligned with the threat model.

Commit signatures verify signatures per trust policy, but do not prove content is safe or that reviewers understood the changes. Reviews, tests, and provenance remain essential.

### 4.1. Pull requests from forks and untrusted code

Pull requests from forks or external contributors can contain code and workflows controlled by the submitter. Do not grant production secrets or write tokens to workflows running on untrusted code. Where supported by the platform, separate read-only/code-checking events from events with write or deploy permissions; do not pass unverified artifacts from untrusted workflows into privileged workflows without verifying origin and digest.

Avoid patterns like "run untrusted PR code then grant elevated privileges afterward" if event semantics allow the PR's workflow definition to control steps holding secrets. Carefully inspect trigger mechanisms, token permissions, checkout refs, and how artifacts pass between workflows.

### 4.2. Protecting workflow definitions

Workflow YAML, build scripts, Dockerfiles, and deployment manifests are code capable of executing or altering privileges. Protect them with mandatory reviews, path ownership, lint/policy checks, and pinned reusable workflows. Do not download scripts from mutable URLs or execute content fetched from comments/PR labels as shell commands.

## 5. Triggers, webhooks, and pipeline execution permissions

Pipelines can start from pushes, pull requests, tags, releases, schedules, webhooks, manual dispatches, or registry events. Every trigger requires clear authentication, authorization, and filtering conditions.

Verify:

- Who can push branches/tags capable of triggering releases?
- Who can run manual workflows and supply inputs?
- Do webhooks verify signatures, timestamps, and replay resistance?
- Under what permissions and revisions do schedules run?
- Are tags created by authorized principals, and are tag patterns protected?
- Are inputs from issues/comments/PR titles injected into shells or expressions?
- Do artifact events verify registry, repository, and digest?
- Are reusable workflows called from fixed revisions or mutable branches?

Do not trust a webhook merely because it originates from a familiar IP. Use scoped signatures/tokens, verify event types and repository identities, and track event IDs to prevent replays. Manual dispatches must restrict authorized users, inputs, and target environments.

## 6. Runner and build environment isolation

Runners execute code from repositories, dependencies, and scripts. If a runner holds broad privileges or retains state between jobs, one pipeline's code can steal credentials, read other jobs' data, or alter future artifacts.

### 6.1. Hosted and self-hosted runners

Hosted runners typically have lifecycles managed by the platform; self-hosted runners allow control over networks/tooling while adding operational responsibility. Neither model is automatically safe. Record runner images, owners, patch levels, networks, identities, caches, workspace cleanup, and job dispatch controls.

For self-hosted runners:

- Use ephemeral runners or cleanly recreate after each job where feasible.
- Do not run jobs from forks/untrusted PRs on runners with access to production networks or secrets.
- Separate runners by trust level and environment; never share runners between untrusted builds and production deploys.
- Restrict runner labels/queues so workflows cannot arbitrarily select privileged runners.
- Do not run runners as local administrator/root unless required.
- Restrict egress to registered registries, source control, and services.
- Patch OSes, agents, container runtimes, and toolchains; monitor runner modifications.
- Purge workspaces, temporary files, credential caches, and containers after jobs.
- Do not leave runners with broad cloud instance roles or unnecessary metadata access.

### 6.2. Shared runners and cross-job contamination

If multiple projects/tenants share runners, caches, workspaces, or Docker daemons, one job can affect another. Separate workspaces, credentials, cache keys, and runtime boundaries; do not treat running each job in a container as complete isolation if they share host kernels, daemons, or volumes. For jobs with different trust levels, use separate runner pools.

### 6.3. Containerized builds

Container builds package toolchains, but containers are not absolute boundaries against the host. Avoid `--privileged`, Docker socket mounts, or unnecessary hostPaths. Pin base images by digest, run non-root where possible, and restrict resources and networks. When building container images, choose mechanisms that avoid broad host privileges or use dedicated isolated runners.

### 6.4. Caches and workspaces

Package/build caches can be poisoned if keys are not bound to lockfiles, toolchains, and trust contexts. Do not share writable caches between untrusted PRs and protected releases. Avoid caching directories holding credentials or files produced by privileged jobs. Clean workspaces and verify artifact/cache provenance upon restore.

## 7. Identity federation and pipeline permissions

Pipelines typically need permissions to read source, publish artifacts, and deploy. Issue identities per stage and per environment rather than using a single shared admin account.

Prefer workload identity federation/OIDC when supported by the platform so pipelines obtain short-lived credentials from clouds/registries rather than storing long-lived access keys. Federation must bind issuer, audience, subject/repository, branch/tag, workflow identity, and environment. Do not merely trust that a token came from the CI provider; restrict issuance to the exact repository and workflow.

Reference role separation:

| Identity | Required permissions | Should not hold by default |
|---|---|---|
| CI read identity | Read source and allowed dependencies | Production deploy, admin IAM |
| Build identity | Read dependencies, write temp workspace/artifacts | Modify repository protections or production |
| Publish identity | Push artifacts to specific repositories | Delete registries, edit IAM, or deploy production |
| Signing identity | Sign artifacts/attestations per policy | Read all secrets or modify source |
| Staging deploy identity | Deploy within staging scope | Production clusters/accounts |
| Production deploy identity | Update assigned resources in production | Organization admin or global cloud privileges |
| Release approver | Approve releases/changes | Self-grant permissions or swap artifacts post-approval |

### 7.1. OIDC federation constraints

When using OIDC, validate `iss`, `aud`, and `sub` claims per provider policy. Subjects should bind to specific repositories/projects and branches/tags/environments/workflows. Avoid broad wildcard trusts across all repositories or branches in an organization unless necessary. Tokens must have short lifetimes and be exchanged only in jobs requiring those privileges.

### 7.2. Token and permission scopes

For CI platform-issued tokens, set default permissions to minimum; grant `write` or `id-token` only in jobs that require them. Do not grant repository write access workflow-wide if test steps only need read. Avoid passing tokens via command-line arguments or output that might be logged; use secret masking and appropriately protected files/pipes.

## 8. Secret handling in pipelines

Secrets may include cloud credentials, registry passwords, signing keys, SSH keys, database credentials, webhook secrets, or third-party tokens. Runners can read secrets while jobs run; therefore, malicious code running inside the same job can access secrets even when stored safely in a vault.

Principles:

- Use secret managers or OIDC federation instead of static keys whenever possible.
- Provision secrets only to jobs and steps that truly need them.
- Do not grant production secrets to untrusted pull requests or general test jobs.
- Separate secrets by environment, repository, application, and function.
- Mask output, while recognizing masking is not protection if scripts deliberately encode or exfiltrate secrets.
- Do not print environments, process lists, debug traces, or commands containing secrets to logs.
- Do not place secrets in build arguments, image layers, artifacts, caches, or source maps.
- Maintain owned, scheduled rotation/revocation; monitor unused secrets.
- Protect signing keys inside KMS/HSM or signing services, restricting raw private key exports.
- If a secret leaks, revoke it and evaluate affected artifacts/jobs/identities; deleting logs does not replace rotation.

### 8.1. Build-time secrets vs. runtime secrets

Build-time secrets are used to fetch private dependencies or sign artifacts. Runtime secrets are used by applications after deployment. Do not embed runtime secrets into images or artifacts for deployment convenience. At runtime, applications should fetch secrets directly from secret managers using workload identities with least privilege.

### 8.2. Untrusted inputs in logs and scripts

Branch names, commit messages, PR titles, issue comments, and filenames can contain control characters or expressions. Do not concatenate them directly into shell commands. Use input validation, argument lists, and proper quoting; avoid expression injection in CI workflows. Logs must bound and sanitize user-controlled content.

## 9. Dependencies, build tools, and supply chain

Artifacts are built from source code alongside dependencies, compilers, plugins, actions, base images, and build tools. A compromised component can inject code into artifacts even if application source code is unchanged.

Required controls:

- Lock dependencies and pin versions; prefer immutable digests or commit SHAs for sensitive actions/plugins.
- Use managed package registries/mirrors and allowlist namespaces/repositories.
- Check for package typosquatting, dependency confusion, and anomalous new packages.
- Verify dependency signatures/provenance where supported by the ecosystem.
- Run SCA and license scans; track vulnerabilities in direct and transitive dependencies.
- Pin compilers, build plugins, base images, and toolchains.
- Do not download scripts/build tools from mutable URLs during production builds.
- Protect lockfiles and review dependency changes.
- Use SBOMs to record artifact components and support investigations.
- Build provenance/attestations binding source revisions, builder identities, build parameters, and artifact digests.

### 9.1. Pinning actions and reusable workflows

If the CI platform supports referencing actions/workflows by immutable commit SHA, prefer that approach for sensitive pipelines. Tags like `v1` can be moved; commit SHAs fix the invoked content. Continue tracking security advisories and perform reviewed version upgrades. Do not pin one revision forever while ignoring newly disclosed vulnerabilities.

### 9.2. Dependency confusion and package sources

If internal and public packages share similar names, package managers may inadvertently fetch packages from public registries. Configure explicit namespace scopes, registry priorities, private package sources, and lockfiles. Never expose private registry tokens in logs or provide them to untrusted builds.

### 9.3. Reproducible and hermetic builds

Hermetic builds restrict undeclared external inputs; reproducible builds allow recreating identical artifacts from identical inputs and toolchains under deterministic conditions. These are goals to strengthen verifiability, not absolute guarantees that code is safe. Record build environments, dependency digests, toolchains, and parameters for reproducibility or forensics.

## 10. Build integrity and artifact provenance

Artifacts must be linked to approved source revisions and build processes. Do not trust tags like `latest`, `stable`, or `production` alone; tags can be overwritten or redirected to different content.

Controls:

- Produce artifacts with immutable names/versions and digests.
- Record source commit, repository, workflow revision, builder identity, and dependency metadata.
- Generate appropriate SBOMs and provenance/attestations.
- Sign artifacts or attestations with protected signing identities.
- Store signing evidence separately from artifacts and protect edit/delete permissions.
- Verify signatures, digests, and provenance prior to promotion/deployment.
- Promote the exact same artifact digest from staging to production; do not rebuild from "equivalent" source.
- Block artifacts lacking provenance, originating from untrusted sources, or modified post-approval.
- Retain release manifests to trace actually deployed images/packages.

Hashes verify content matches a known digest; signatures verify digests were signed by trusted identities; provenance describes how artifacts were created. All three serve distinct roles. A valid signature does not prove source has no vulnerabilities; enforce policies checking builders, sources, and workflows.

### 10.1. Do not rebuild across environments

If staging and production are built separately, two artifacts can differ due to mutable dependencies, build timestamps, environment variables, or toolchains. A safer process builds one artifact, verifies it, and promotes that exact artifact across environments while injecting environment-specific configurations separately. Record the deployed digest in each environment.

## 11. Artifact registries and package repositories

Registries distribute artifacts to deployments. Anyone with push/overwrite/delete permissions can alter deployed content or destroy rollback capability.

Controls:

- Separate repositories/namespaces by application, environment, or trust level.
- Separate push, pull, delete, retention, and admin permissions.
- Use immutable tags or digest pinning; prohibit overwriting release tags where possible.
- Restrict public access and anonymous pulls per policy.
- Enable auditing for pushes, pulls, deletes, tag mutations, and permission changes.
- Scan images/packages upon publication and monitor post-publication vulnerabilities.
- Protect registry replication, mirrors, and caches from untrusted sources.
- Retain artifacts sufficiently for rollbacks and forensics; do not delete actively deployed artifacts.
- Verify signatures/provenance at admission/deploy stages, not only at build stages.

For container images, pin by digest in deployment manifests. For packages/binaries, store checksums/signatures and release metadata. Do not use mutable tags as sole proof of production versions.

## 12. Testing, scanning, and policy gates

Pipelines can run multiple checks: unit/integration tests, SAST, SCA, secret scanning, IaC scans, container scans, license checks, DAST, or policy-as-code. Each tool has scopes and limitations; do not treat "scan passed" as a guarantee of artifact safety.

A policy gate should specify:

- Which tools and versions run.
- Which artifact/source revision was scanned.
- Which finding severities block release and who approves exceptions.
- Whether scans cover transitive dependencies, container base images, and IaC.
- Whether secrets are checked in source, history, artifacts, and logs.
- Whether results are stored and bound to commit/artifact digests.
- Processes for false positives, accepted risks, and expiries.
- License/provenance checks where required.

### 12.1. Scans must bind to the deployed artifact

Scan results on commit A do not automatically apply to artifact B. Bind results to source revision, build ID, and artifact digest; if the artifact changes, rescan or prove the change does not affect check scope per policy. Record scanner versions and database timestamps to understand result boundaries.

### 12.2. Security testing and DAST

DAST or integration tests can create data, send requests, or alter state. Run only against in-scope targets using test accounts/data, rate limits, and cleanup. Never let test jobs automatically scan out-of-scope production or use real user credentials.

## 13. Approvals and separation of duties

Approvals must bind to specific changes: source revision, artifact digest, environment, migrations, and deployment scope. A generic approve button is insufficient if artifacts can change after user approval.

Principles:

- Change authors cannot self-approve sensitive releases when policy requires independence.
- Production environments have designated reviewers/approvers.
- Approvals record actor, timestamp, reason, change/ticket, and artifact digest.
- Post-approval, only the approved digest deploys; changing digests must require re-approval.
- Emergency releases follow break-glass procedures with expiries and post-review.
- Separate approval rights from policy editing or membership administration rights.
- Approvals do not replace automated checks for signatures, provenance, and policies.

### 13.1. Protected environments

Environment protections may require reviewers, wait timers, branch/tag rules, or approvals. Verify bypass permissions, who can alter environment rules, and whether service identities can deploy directly outside pipelines. If cloud consoles permit direct production edits, enforce corresponding audits and break-glass procedures.

## 14. Deployment identities and target environment permissions

Deployment principals typically hold permissions to create/modify workloads, update services, swap images, apply manifests, or run migrations. Scope these permissions by application, namespace, cluster, account, and resource type.

Principles:

- Use dedicated deployment identities per application/environment.
- Prefer OIDC federation and short-lived credentials.
- Grant permissions only to update exact required workloads/namespaces/resources.
- Do not use `cluster-admin` or cloud organization admin for regular pipelines.
- Separate application deploy permissions from permissions to alter IAM/networking/cluster control planes.
- For Kubernetes, scope RBAC by namespace/resource/verb and control `pods/exec`, Secrets, RoleBindings, and admission policies.
- For cloud, scope IAM actions/resources/conditions; avoid broad wildcards wherever possible.
- Separate migration identities from runtime application identities and deployment identities.
- Record principal and release digest in deployment events.

### 14.1. GitOps controllers

In GitOps models, CI updates a manifest repository while an in-cluster controller reconciles state. This creates two permission paths: CI writing to Git and the controller writing to the cluster. Protect branches/paths, sign commits or artifacts where appropriate, restrict controllers to specific namespaces/applications, and audit syncs. Do not let a controller read all secrets or administer the whole cluster if it deploys only one workload.

## 15. Infrastructure as Code and deployment configurations

Pipelines may deploy Terraform, Helm, Kubernetes YAML, Ansible, or cloud templates. These files can provision IAM, networks, storage, databases, and public endpoints; treat IaC as sensitive code.

Controls:

- Review changes to permissions, network exposure, storage ACLs, encryption, and public access.
- Run policy-as-code and IaC scanners prior to apply.
- Protect state files, plan artifacts, and backend credentials.
- Avoid storing plaintext secrets in state/plans where possible; use secret references and backend encryption/access controls.
- Separate plan identities from apply identities where appropriate.
- Bind approvals to inspected plans/versions; detect plan drift prior to apply.
- Restrict workspaces/accounts/projects per environment.
- Record state changes and actors.
- Control module/provider versions and module sources.

Plans can contain sensitive information despite CLI masking; restrict who can download and retain artifacts. Do not post states or plans into public logs.

## 16. Database migrations and hard-to-rollback changes

Deployment pipelines can execute schema migrations, data migrations, or data-modifying jobs. Binary rollbacks do not automatically reverse migrations. Faulty migrations can cause data loss, lock tables, or break older application versions.

Before deploying:

- Review migrations like data-impacting production code.
- Separate migration identities with scoped permissions; do not default to database superusers.
- Verify backups/restores and recoverability prior to major changes.
- Prefer backward-compatible expand/contract phased migrations.
- Set appropriate timeouts, locking strategies, batch sizes, and maintenance windows.
- Include preconditions, postconditions, and data integrity checks.
- Record migration version, actor, release digest, and outcome.
- Define rollback/forward-fix or compensating actions before running.
- Avoid running the same migration concurrently across multiple replicas without locking/idempotency.

For large data migrations, dedicated jobs, checkpoints, and reconciliation may be needed instead of running inside every application instance's startup.

## 17. Deployment strategies, rollouts, and rollbacks

Deployment strategies affect blast radius and recoverability. Rolling, canary, blue/green, or progressive delivery each entail different trade-offs. Define traffic shifting, health signals, rollback conditions, and stateful component handling.

| Strategy | How it works | Protection points |
|---|---|---|
| Rolling | Replaces instances incrementally | Cross-version compatibility, readiness, and surge/unavailable limits |
| Canary | Exposes traffic to a small cohort first | Cohort, metrics, traffic routing, and halt thresholds |
| Blue/green | Maintains two environments then switches traffic | Data sync, secrets, network, and switch authorization |
| Progressive delivery | Ramps up gradually per policies/metrics | Policy integrity, telemetry, and automation identities |
| Recreate | Terminates old version then creates new | Downtime, data safety, and recovery windows |

Rollbacks must use known-safe artifact digests, compatible manifests/configs, and appropriate migration plans. Do not automate rollbacks based solely on one spoofable metric; combine health, error rates, latency, security alerts, and business signals. Record who triggered rollbacks and why.

## 18. Logging, auditing, and release observability

Audits must answer: which commit was built, which workflow ran, which runner executed it, which artifact digest was produced, who approved it, which identity deployed it, and which workload is currently running that digest.

Information to correlate:

- Repository, branch/tag, commit SHA, and pull request/change reference.
- Workflow file/revision, trigger event, and actor.
- Runner ID/image/version and job execution ID.
- Build toolchain, dependency lockfile, SBOM, and scan results.
- Artifact name, digest, signatures, and provenance/attestations.
- Registry repository, publish actor, and timestamp.
- Approval actor, environment, policy decision, and approved digest.
- Deployment principal, target cluster/account/namespace/resource.
- Release ID, rollout strategy, health results, and rollback references.
- Actual runtime image/package digest and config revision where available.

Do not write secrets, tokens, private keys, or full environments to logs. Protect logs from tampering/deletion by privileged jobs; forward audits to a centralized system with retention and access controls.

Useful alerts:

- Production workflow executed from an unprotected branch/tag.
- New runner or runner image altered out of process.
- Untrusted job receives secrets or high-privilege OIDC tokens.
- Unusual changes to dependencies/actions/plugins or base images.
- Artifacts overwritten, deleted, or digests mismatching provenance.
- Deployments using mutable tags or unapproved digests.
- Production deploy principal used outside the pipeline.
- Approval bypasses or deployments outside change windows.
- Pipelines altering IAM, networks, admission policies, or audit settings.
- Elevated build/deploy failures, repeated rollbacks, or abnormal health signals.

## 19. Common attack paths

| Entry point | Weak condition | Potential impact path |
|---|---|---|
| Untrusted pull request | Workflow grants secrets or runs on privileged runners | PR code reads tokens/credentials -> accesses registry or cloud |
| Modified workflow file | Weak review/branch protection | Adds step to exfiltrate secrets or swap artifacts |
| Shared self-hosted runner | Residual workspaces/caches/daemons | Malicious job compromises subsequent jobs or reads other data |
| Compromised dependency/action | Mutable versions/tags or unverified sources | Build runs malicious code -> backdoored artifacts |
| Over-privileged build token | Long-lived credentials inside runners | Reads repositories, publishes artifacts, or modifies out-of-scope resources |
| Mutable registry tags | Deploying by tag instead of digest | Artifact swapped after scan/approval |
| Approval unbound to digest | Artifacts can change post-approval | Deploys content different from approved content |
| Overly broad deploy identity | Cluster-admin/cloud admin | Compromised workflow modifies numerous workloads/resources |
| Unprotected GitOps repo | Controller auto-syncs any commit | Altered manifest -> controller deploys malicious code |
| Unrecoverable migration | Migration corrupts data or breaks compatibility | Outage/data loss even when binary rollback succeeds |

These paths must be verified against actual pipelines. Even ephemeral runners can be exploited while a job runs; signed artifacts can still contain malware if builders or sources are compromised. Controls must span source, build, identity, artifacts, and deployment.

## 20. Scoped deployment pipeline testing

Testing must define in-scope repositories, workflows, runner pools, registries, identities, environments, and targets. Use dedicated test projects, artifacts, and deployment targets; do not run tests that could impact production without explicit approval.

Appropriate verification steps:

1. Reconcile inventories against workflows, triggers, schedules, reusable workflows, and manual dispatches.
2. Verify branch protection, CODEOWNERS, tag protection, and bypass permissions.
3. Verify pull requests/forks receive no production secrets or deployment identities.
4. Inspect runner isolation, cleanup, cache separation, and network egress.
5. Verify token permissions, OIDC claims, audiences, subjects, and credential expiries.
6. Inspect secret scoping, masking, rotation, and accessibility from jobs not requiring secrets.
7. Inspect dependency pinning, lockfiles, action/plugin revisions, and registry sources.
8. Verify SAST/SCA/secret/IaC/container scans bind to source and artifact digests.
9. Check SBOM, provenance, signatures, and policy verification prior to deploy.
10. Attempt publishing artifacts to a test registry with an identity scoped only to the test repository.
11. Verify production approvals bind to digests and changing artifacts requires re-approval.
12. Confirm deployment identities modify only assigned resources/namespaces/accounts.
13. Review IaC state/plans, migration permissions, and rollback plans.
14. Verify runtime digests match release manifests and audit logs.
15. Rehearse rollbacks in staging, including migration/data compatibility and traffic shifting.

Do not attempt to exfiltrate real secrets, modify production IAM, or deploy unapproved artifacts to prove vulnerabilities. Use test identities, mock secrets, dedicated fork repositories, isolated runners, and test clusters/accounts. All test triggers must avoid inadvertently firing production workflows.

## 21. Prioritizing findings and initial remediation

| Finding | Potential impact | Initial remediation |
|---|---|---|
| PRs/forks receive production secrets | Untrusted contributors can steal credentials | Separate untrusted workflows, remove secrets, use read-only tokens |
| Runners shared between untrusted and production | Cross-job contamination or credential theft | Dedicated runner pools, ephemeral runners, and cleanup |
| Workflows/actions reference mutable tags | Build code can change without workflow edits | Pin SHAs/revisions, review updates, and track provenance |
| Long-lived static cloud keys in pipelines | Credentials can be stolen and reused | OIDC federation, short-lived tokens, and narrow scopes |
| Build identity holds production deploy permissions | Compromised CI job bypasses release gates | Separate build/publish/deploy identities |
| Artifacts use mutable tags | Content can swap after scan/approval | Digest pinning, immutable registries, and signature verification |
| Approvals unbound to artifact digests | Can deploy artifacts differing from approved ones | Bind approvals to digests/revisions and re-approve on change |
| Missing provenance/SBOMs | Hard to prove artifact origin and components | Attestations, SBOMs, and policy verification |
| Registry grants broad overwrite/delete | Swapping artifacts or breaking rollback capability | Least-privilege ACLs, immutability, auditing, and retention |
| Deployment principal is cluster/cloud admin | Large blast radius upon pipeline compromise | Least privilege by target/resource |
| Exposed IaC plans/states | Leaks metadata/secrets or infrastructure change rights | Protect backends, artifact access, and secret handling |
| Migrations run as DB admin | One defect can destroy entire databases | Narrow migration identities, backups, staged migrations, recovery |
| Unaudited direct out-of-pipeline deploys | Bypasses release controls | Break-glass with auditing, alerts, and post-review |
| Untested rollbacks | Unable to recover or causes data corruption | Staging rehearsals, compatibility checks, and recovery evidence |

Assign high priority to privileged runners, production secrets, tokens with broad cloud permissions, non-immutable artifacts, overly broad deployment identities, and workflows runnable from untrusted code. Specifically assess whether the pipeline can alter the controls protecting itself, such as branch rules, approvals, audits, or registry policies.

## 22. Example pipeline with separated privileges

The YAML below is an illustrative CI/CD structure featuring two jobs: build/test and deploy. Exact permission, OIDC, and artifact syntax depends on the specific CI/CD platform; action references must be pinned to immutable revisions approved by the organization.

```yaml
name: application-release

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
    tags: ["release-*" ]

permissions:
  contents: read

jobs:
  build-test:
    # Run untrusted contribution checks without production credentials.
    runs-on: isolated-ephemeral-runner
    permissions:
      contents: read
    steps:
      - name: Checkout reviewed revision
        uses: vendor/checkout@APPROVED_IMMUTABLE_REVISION

      - name: Validate and test
        run: ./ci/validate-and-test.sh

      - name: Build immutable artifact
        run: ./ci/build-artifact.sh

      - name: Calculate artifact digest and SBOM
        run: ./ci/create-release-metadata.sh

      - name: Publish to candidate repository
        if: github.event_name == 'push'
        run: ./ci/publish-candidate.sh

  deploy-production:
    needs: build-test
    if: startsWith(github.ref, 'refs/tags/release-')
    runs-on: isolated-release-runner
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Obtain short-lived deployment identity
        run: ./ci/exchange-oidc-for-scoped-deploy-identity.sh

      - name: Verify approved artifact provenance and digest
        run: ./ci/verify-release-evidence.sh

      - name: Deploy the verified artifact digest
        run: ./ci/deploy-by-digest.sh

      - name: Record release evidence
        run: ./ci/record-release-metadata.sh
```

This is not an immediately runnable workflow: `APPROVED_IMMUTABLE_REVISION` and the scripts are placeholders. In real implementations, ensure pull requests cannot alter the deploy job or grant themselves `id-token`; tag conditions must be protected; the production environment requires approvers; OIDC trust accepts only specific repositories/refs/workflows; artifacts pass via verified digests; deploy jobs do not rebuild; and deployment identities hold permissions only on assigned targets. `if`/event context syntax and workflow splitting must be adapted to the CI provider so no privilege escalation path exists between jobs.

## 23. Example deployment pipeline inventory

The YAML example below describes a pipeline deploying a container service to Kubernetes. Values merely illustrate the profile structure:

```yaml
deployment_pipeline:
  id: orders-api-production-release
  application: orders-api
  owner_team: orders-platform
  source:
    repository: platform/orders-api
    protected_branch: main
    release_tag_pattern: release-*
    required_review: true
    workflow_owner_review: required
  triggers:
    pull_request: test-only
    protected_push: build-and-publish-candidate
    protected_release_tag: approval-gated-deploy
    manual_dispatch: restricted
  runner:
    build_pool: isolated-ephemeral-build
    deploy_pool: isolated-release
    untrusted_pr_separation: enforced
    workspace_cleanup: required
    production_network_access: deploy-job-only
  identities:
    build: source-read-only
    publish: candidate-registry-writer
    signing: protected-signing-service
    deploy: orders-production-namespace-deployer
    credential_type: short-lived-federated
  supply_chain:
    dependency_lock: required
    actions_pinned: immutable-revision
    sbom: required
    provenance: required
    artifact_signature: required
  artifact:
    registry: approved-container-registry
    repository: production/orders-api
    deploy_reference: immutable-digest
    overwrite_release: prohibited
  gates:
    tests: required
    security_scans: required
    provenance_verification: required
    production_approval: required
    approval_binds_digest: true
  target:
    platform: kubernetes
    cluster: production-cluster
    namespace: orders
    rbac_scope: application-resources-only
  recovery:
    previous_digest_retained: true
    rollback_tested_in_staging: true
    database_migration_plan: required
  audit:
    source_commit: required
    artifact_digest: required
    approver: required
    deployment_principal: required
    runtime_digest: verified
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
```

Metadata fields do not inherently prove controls are active. Verify runner pools, OIDC trusts, registry ACLs, signature verification, approval rules, and Kubernetes RBAC from runtime configurations and audit evidence.

## 24. Lifecycle and change management

Deployment pipelines change when repositories, runners, dependencies, build tools, environments, registries, or targets are added. A change to a reusable workflow can impact numerous applications; an OIDC trust change can grant new privileges across multiple repositories.

Reference lifecycle:

1. **Register:** record pipeline, repository, application, owner, and environments.
2. **Design trust boundaries:** identify triggers, runners, identities, artifacts, and targets.
3. **Separate privileges:** separate build, publish, signing, approval, and deploy identities.
4. **Protect source:** enforce branch/tag protection, reviews, and ownership for workflows/IaC.
5. **Protect builds:** enforce runner isolation, dependency pinning, secret handling, and scans.
6. **Protect artifacts:** enforce digests, registry ACLs, SBOMs, provenance, and signatures.
7. **Approve:** bind approvals to source revisions, artifact digests, and environments.
8. **Deploy:** use short-lived identities, narrow target scopes, and monitored rollouts.
9. **Verify:** reconcile runtime digests, health, audits, and release metadata.
10. **Review/retire:** revoke unneeded tokens, runners, registry permissions, workflows, and deployment identities.

Changes that must trigger reviews include switching CI providers, reusable workflows, runner images, dependency sources, OIDC claims, secret scopes, signing keys, registries, deployment targets, branch/tag protections, approval policies, migrations, or rollback strategies. Exceptions require owners, justifications, scopes, compensating controls, and expiration dates.

## 25. Deployment pipeline inventory checklist

- [ ] Pipelines, repositories, applications, owners, triggers, and target environments are listed.
- [ ] Branches, tags, releases, and workflow definitions are protected by review/ownership policies.
- [ ] Untrusted pull requests/forks receive no production secrets or deploy identities.
- [ ] Webhook/manual/schedule triggers are authenticated and permission-restricted.
- [ ] Runners are classified by trust level; untrusted builds and production deploys are separated.
- [ ] Runners are ephemeral/clean; workspaces/caches are isolated and cleaned up.
- [ ] Self-hosted runners lack unnecessary broad host/cloud/network permissions.
- [ ] CI token permissions default to minimum; OIDC trusts restrict issuer/audience/subject.
- [ ] Build, publish, signing, staging deploy, and production deploy use separate identities.
- [ ] Secrets are provisioned only to necessary jobs and never appear in source, images, artifacts, caches, or logs.
- [ ] Dependencies, actions, plugins, base images, and toolchains are pinned/source-controlled.
- [ ] Lockfiles, SCA, secret scans, SAST, IaC, and container scans run per policy.
- [ ] Scan results bind to source revisions and artifact digests.
- [ ] Artifacts have immutable digests, SBOMs, provenance/attestations, and required signatures.
- [ ] Registries separate push/pull/delete/admin permissions; release artifacts cannot be overwritten.
- [ ] Deployments verify signatures/provenance and use digests rather than mutable tags as sole evidence.
- [ ] Staging and production promote the exact same verified artifact; no rebuilding across environments.
- [ ] Approvals bind to source revisions, artifact digests, environments, and change references.
- [ ] Deployment identities hold least privilege per cluster/account/namespace/resource.
- [ ] GitOps controllers, IaC state/plans, and deployment manifests are protected.
- [ ] Database migrations have dedicated identities, backup/recovery, and compatibility plans.
- [ ] Rollouts/rollbacks are tested and have release evidence.
- [ ] Audit logs correlate commits, workflows, runners, artifacts, approvers, deploy principals, and runtime digests.
- [ ] Direct out-of-pipeline deployments are restricted or covered by break-glass audits/alerts.
- [ ] Credentials, runners, workflows, and permissions are revoked when pipelines are retired.
- [ ] Testing runs only against repositories, runners, registries, and targets within approved scope.

## Conclusion

The deployment pipeline is the trust path connecting source control to production and typically holds permissions to read code, access secrets, generate artifacts, and alter runtime environments. Its attack surface spans triggers, workflows, runners, dependencies, identities, secrets, registries, approvals, and deployment targets. Securing pipelines requires separating environments and roles, isolating runners, scoping tokens, using short-lived workload identities, controlling dependencies, creating immutable artifacts with provenance/SBOMs/signatures, and verifying evidence prior to deployment. Approvals must bind to exact artifact digests; deployment principals must hold permissions only on assigned resources; and migrations and rollbacks require dedicated plans. When commits, builds, artifacts, approvals, and runtime can be linked through audit evidence, organizations can detect unauthorized changes, limit blast radius, and prove production is running the exact approved artifact.
