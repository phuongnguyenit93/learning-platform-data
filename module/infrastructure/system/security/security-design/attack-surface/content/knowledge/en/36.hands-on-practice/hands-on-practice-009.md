# Assessing Supply Chain Surface: Hands-On Practice in Inventorying, Analyzing, and Reducing Supply Chain Risk

## 1. Practice Objectives

After this lesson, you can:

- Define the software supply chain scope from source code through artifacts, deployment, and operations.
- Inventory assets, identities, tools, vendors, and trust relationships participating in software delivery.
- Safely gather evidence from repositories, dependency manifests, pipelines, registries, cloud environments, and deployment systems.
- Diagram flows of source, packages, artifacts, credentials, and privileges across components.
- Identify entry points and attack paths capable of altering code, substituting artifacts, or triggering unauthorized deployments.
- Evaluate risk based on exposure, privileges, exploitability, blast radius, and detection capability.
- Select appropriate controls at each stage of the supply chain.
- Build a remediation plan, verification criteria, and an evidence package.

## 2. Practice Context

### 2.1. Hypothetical System

Orchid Commerce develops an order management and payment platform. The system is built across multiple repositories using external libraries, container images, and automated pipelines. Artifacts are stored in a private registry and deployed to production Kubernetes.

The current supply chain comprises:

- Git repositories storing source code and configurations.
- Developer, maintainer, and bot accounts committing, reviewing, and merging code.
- CI runners executing tests, builds, and packaging.
- Public and internal package registries supplying dependencies.
- Base images and build actions pulled from external providers.
- Container registries storing built images.
- Artifact signing systems and build metadata stores.
- Deployment pipelines using cloud identities to roll out workloads.
- Kubernetes clusters running workloads.
- Vendors supplying payment gateways, monitoring agents, and integration libraries.
- A secret manager holding workload tokens, API keys, and credentials.

The security team receives three signals:

1. A package in the dependency graph has a new security advisory.
2. A pipeline uses a token authorized to read the registry and deploy across multiple namespaces.
3. A production container image was deployed without an SBOM bound to its digest.

The goal is to assess the supply chain attack surface, identify paths capable of reaching production, and propose controls prioritized by risk.

### 2.2. Assessment Scope

Scope includes:

- Source repositories, branch protection, pull requests, and maintainer privileges.
- Direct dependencies, transitive dependencies, package registries, and base images.
- CI workflows, runners, plugins, actions, and build environments.
- Secrets, tokens, signing keys, and workload identities.
- Artifacts, image registries, SBOMs, signatures, and provenance.
- Deployment pipelines, cloud roles, and Kubernetes permissions.
- Vendors, SaaS services, and integrations with access to data or environments.
- Monitoring, audit logs, and compromise response procedures.

Do not arbitrarily modify repositories, pipelines, cloud permissions, or production during this practice. Inventory and verification steps use granted read permissions; control testing occurs strictly in approved environments.

### 2.3. Required Deliverables

By the end of the practice, the team should produce:

1. A supply chain asset inventory.
2. Diagrams of trust relationships and artifact flows.
3. A list of entry points and attack paths.
4. A risk register with owners and priorities.
5. A matrix of existing controls, missing controls, and evidence.
6. A phased remediation plan.
7. Verification results and residual risks.

## 3. Step 1 — Identifying Assets in the Supply Chain

### 3.1. Breaking the Chain into Stages

| Stage | Assets and Activities | Typical Risks |
|---|---|---|
| Plan | Requirements, design, backlog, vendor selection | Unvetted requirements or supply sources |
| Source | Repositories, branches, commits, developer identities | Account compromise, source tampering, review bypass |
| Dependency | Manifests, lockfiles, package registries, base images | Malicious packages, dependency confusion, vulnerable versions |
| Build | CI runners, actions, plugins, compilers, secrets | Runner compromise, token leakage, build tampering |
| Package | Binaries, container images, package archives | Artifact substitution or bundling unwanted components |
| Verify | SBOMs, signatures, provenance, test reports | Missing origin proof or flawed verification |
| Release | Release approvals, deployment identities, registries | Deploying wrong digest or overprivileged identity |
| Operate | Runtime, clusters, vendor integrations, update channels | Runtime compromise, abused vendor access |
| Respond | Audits, incident processes, revocation, rebuilds | Inability to trace artifacts and blast radius |

A supply chain may span multiple branches. For example, frontend and backend use separate repositories yet share runners, package registries, or cloud deployment roles. Identify shared components because they can create a large blast radius.

### 3.2. Building the Asset Inventory

Capture minimal attributes:

| Field | Content |
|---|---|
| Asset ID | Unique internal identifier |
| Asset name | Repository, runner, registry, image, service, or vendor |
| Stage | Source, dependency, build, package, release, or runtime |
| Owner | Responsible team |
| Environment | Development, staging, production |
| Identity | User, bot, service principal, or workload |
| Privileges | Read, write, sign, release, or deploy permissions |
| Trust source | Origin of code, package, action, image, or vendor |
| Exposure | Public, internal, restricted, or isolated |
| Criticality | Impact if asset is compromised |
| Evidence | Source and timestamp of inventory |
| Review date | Next scheduled verification date |

### 3.3. Sample Initial Inventory

| Asset ID | Asset | Owner | Role or Privileges | Criticality |
|---|---|---|---|---|
| SC-01 | Repository `orders-api` | Orders team | Source and release definition | High |
| SC-02 | Shared CI runner | DevOps | Builds multiple repositories | High |
| SC-03 | Internal package registry | Platform team | Read/write packages | High |
| SC-04 | Public package registry | External provider | Dependency source | High |
| SC-05 | Container registry | Platform team | Stores and distributes images | High |
| SC-06 | Signing service | Security platform | Signs artifacts | Very High |
| SC-07 | Deployment identity | SRE | Deploys to production | Very High |
| SC-08 | Production Kubernetes | Platform team | Runtime workloads | Very High |
| SC-09 | Payment provider | Vendor owner | Processes transactions | High |
| SC-10 | Secret manager | Security platform | Issues credentials | Very High |

This table uses hypothetical data. In real assessments, replace with verified asset IDs, owners, and privileges from authoritative management systems.

### 3.4. Uncovering Overlooked Assets

Inspect these categories:

- Archived repositories, forks, and mirrors.
- Personal access tokens, deploy keys, and bot accounts.
- Ephemeral or self-hosted runners.
- Pipeline actions, plugins, and reusable workflows.
- Packages pulled as transitive dependencies.
- Base images and images referenced by mutable tags.
- Registry caches, artifact retention stores, and release mirrors.
- Signing keys, certificates, and key management services.
- Deployment credentials, cloud roles, and Kubernetes service accounts.
- Vendor accounts, support access, and integration tokens.
- Backups of source, artifacts, and secret configurations.

An asset may be marked retired only once the owner confirms and associated trust relationships have been removed or transferred.

## 4. Step 2 — Gathering Evidence by Stage

### 4.1. Source Repositories

Inspect evidence:

- Repository owners and collaborator lists.
- Admin, write, maintain, and read permissions.
- Branch protections and review requirements.
- Commit signing or commit identity verification mechanisms, if applied.
- Permissions to create tags, releases, and edit workflows.
- Bot accounts, deploy keys, and tokens.
- Audit logs of permission and repository setting changes.
- Offboarding procedures for departing personnel.

Questions to answer:

- Who can alter source code and pipelines?
- Can code be merged without review?
- Who can create releases or move tags?
- Are any tokens shared or unowned?
- Are sensitive changes audited and alerted?

### 4.2. Dependencies and Package Registries

Inspect:

- Manifests and lockfiles per module.
- Direct and transitive dependencies.
- Package names, namespaces, versions, and download sources.
- Registry priorities, proxies, and mirrors.
- Package publish permissions.
- Lifecycle scripts or build hooks.
- Version pinning and checksum verification.
- SBOMs and advisory scans.

Distinguish declared packages from packages actually bundled. Source scans can miss OS packages or dependencies added during build stages; therefore, reconcile final artifacts and images.

### 4.3. CI/CD and Build Environments

Inspect:

- Workflow definitions and permissions to edit workflows.
- Runner images, versions, patch levels, and isolation.
- Actions, plugins, and reusable workflows.
- Default token permissions and per-job permissions.
- Secret injection and secret lifetimes.
- Caches, artifact transfers, and workspace cleanup.
- Approval gates for production.
- Network egress from runners.
- Logs, audits, and build provenance.

Questions to answer:

- Do build jobs have production deployment permissions?
- Are runners shared between trusted and untrusted code?
- Can tokens read secrets outside job scope?
- Do workflows pull unpinned scripts or actions?
- Can artifacts be substituted after testing?

### 4.4. Artifacts and Releases

Inspect:

- Artifact names, versions, and immutable digests.
- Registry permissions and retention.
- SBOMs bound to the exact digest.
- Signatures and verification policies.
- Whether provenance links source commit, workflow, and builder.
- Release approvals and deployment records.
- Whether image tags can be overwritten.
- How artifacts are promoted across environments.

A valid signature only proves an artifact was signed by an accepted key. Verify that the key belongs to a trusted builder, the build process was protected, and the signature binds to the exact digest.

### 4.5. Vendors and External Services

Inventory:

- Services and functions provided by vendors.
- Data sent or received by the organization.
- Issued API keys, OAuth grants, certificates, and accounts.
- Support access or remote administration privileges.
- Update mechanisms for agents, SDKs, and packages.
- Security advisory and incident notifications.
- SLAs, retention, deletion, and notification obligations.
- Subprocessors or upstream dependencies.

Never assume a vendor holding certifications or audit reports poses zero risk. Determine actual access rights, shared data, authentication mechanisms, and integration revocation capability.

## 5. Step 3 — Diagramming Trust Relationships and Supply Flows

### 5.1. Supply Chain Diagram

~~~mermaid
flowchart LR
    D[Developer identity] --> R[Source repository]
    R --> P[Pull request and review]
    P --> C[CI runner]
    C --> N[Package registry]
    N --> C
    C --> B[Build artifact]
    B --> S[SBOM and provenance]
    B --> K[Signing service]
    K --> V[Artifact verification]
    V --> G[Container registry]
    G --> L[Release pipeline]
    L --> I[Deployment identity]
    I --> Q[Kubernetes production]
    Q --> M[Runtime monitoring]
    X[External vendor] --> N
    X --> Q
~~~

Expand the diagram with credential and privilege flows. For example, runners may read from the secret manager, the signing service may only be called by verified jobs, and the deployment identity may deploy only policy-verified artifacts.

### 5.2. Recording Trust Relationships

| Trust Relationship | Trust Anchor | Granted Privileges | Required Evidence |
|---|---|---|---|
| Developer → Repository | Employee identity | Read, review, merge, or admin | Access list, MFA, audit logs |
| Repository → Runner | Approved workflow | Trigger builds | Workflow policy, branch protection |
| Runner → Registry | Build identity | Pull dependencies, push artifacts | Token scope, registry audit |
| Runner → Signing service | Builder identity | Request artifact signing | Signing policy, provenance |
| Registry → Deployment | Artifact identity | Pull image by digest | Signature verification, digest record |
| Deployment → Cluster | Deployment identity | Update namespaces | IAM/RBAC policy, audit logs |
| Vendor → Service | Vendor identity | API or support access | Contract, token scope, access logs |

Every trust relationship requires an owner, purpose, least privilege, expiration, and revocation procedure.

### 5.3. Identifying High-Risk Trust Boundaries

Prioritize inspecting where:

- Data or artifacts enter internal systems from the Internet.
- Untrusted code executes on runners holding secrets.
- Tokens hold permissions spanning multiple environments.
- Artifacts move between registries without digest verification.
- A service identity can create or mint additional credentials.
- Vendors hold access to production or sensitive data.
- Signing keys can be invoked from unisolated pipelines.

## 6. Step 4 — Identifying Entry Points and Attack Paths

### 6.1. Attack Path A: Malicious Dependency

1. Attacker controls or publishes a package with a name resembling an internal dependency.
2. Package manager selects the public source due to loose registry configuration.
3. Pipeline downloads the package during build.
4. Install scripts or package code executes inside the build environment.
5. Runner holds permissions to read secrets or write artifacts.
6. Credentials or artifacts can be abused to impact releases.

Assessment questions:

- Are package names and namespaces clearly scoped?
- Are registry sources prioritized and restricted?
- Are dependencies pinned and locked?
- Are lifecycle scripts reviewed or disabled/restricted?
- Do runners hold secrets and permissions beyond build requirements?

### 6.2. Attack Path B: Repository Compromise

1. Maintainer account is phished or a token leaks.
2. Attacker alters workflows or dependency manifests.
3. Review gates are bypassed or reviewers overlook sensitive changes.
4. Pipeline builds the tampered source.
5. Artifact is released with technically valid metadata.
6. Release deploys if provenance checks and independent approvals are absent.

Inspect branch protections, workflow permissions, review policies, tokens, audit logs, and source commit verification mechanisms.

### 6.3. Attack Path C: Runner Compromise

1. A shared runner executes jobs across multiple repositories.
2. An untrusted job exploits runner permissions or configuration.
3. Attacker accesses workspaces, caches, or secrets provisioned for other jobs.
4. Tokens can be used to push packages or artifacts.
5. Artifacts are tampered with or deployment identities abused.

Evaluate isolation, ephemeral runners, job permissions, cache boundaries, secret injection, and network egress.

### 6.4. Attack Path D: Artifact Substitution

1. Artifact is built and tested.
2. Image is pushed to the registry using a mutable tag.
3. Another principal holds permission to overwrite the tag or manifest.
4. Deployment pipeline references the tag instead of an immutable digest.
5. Production pulls a different image than the one tested.

Controls must bind test results, SBOMs, signatures, and deployments to the exact same digest—not merely a tag name or version string.

### 6.5. Attack Path E: Vendor Integration Abuse

1. Vendor account or token is compromised.
2. Token holds broad scope and long lifetime.
3. Attacker invokes APIs or uses support access.
4. Data is accessed or integration configs altered.
5. The organization fails to detect because vendor logs are uncollected or ownership is unclear.

Constrain scopes, issue dedicated credentials, monitor activity, review permissions periodically, and maintain revocation workflows.

## 7. Step 5 — Assessing Supply Chain Risk

### 7.1. Assessment Factors

For each attack path, evaluate:

- **Exposure:** is the entry point public, partner-facing, or internal-only?
- **Trust:** on what mechanism are trusted sources or identities verified?
- **Privilege:** how far do permissions extend for reading secrets, writing artifacts, or deploying?
- **Reachability:** is the affected component actually built or deployed?
- **Integrity:** can source, packages, and artifacts be altered or substituted?
- **Traceability:** can artifacts be traced back to commit, builder, and workflow?
- **Detection:** are anomalous behaviors logged and alerted?
- **Recovery:** how rapidly can you revoke, rebuild, re-sign, and redeploy?

### 7.2. Sample Risk Register

| ID | Finding | Attack Path | Impact | Priority |
|---|---|---|---|---|
| SC-R01 | Shared runner can read multiple secrets | Runner compromise | Credential leakage and lateral spread to other services | High |
| SC-R02 | Images deployed by mutable tag | Artifact substitution | Production runs unverified artifacts | High |
| SC-R03 | Missing SBOM bound to image digest | New advisory cannot scope impact | Slow assessment and remediation | Medium / High |
| SC-R04 | Package registry source unpinned | Dependency confusion | Untrusted code enters builds | High |
| SC-R05 | Vendor token broadly scoped | Vendor credential compromise | Access to data or APIs beyond need | High |
| SC-R06 | Branch protection lacks required reviews | Repository compromise | Unauthorized source or workflow edits | High |

Priorities are initial assumptions. In real assessments, tie findings to asset criticality, evidence, exploitability, and compensating controls.

### 7.3. Determining Blast Radius

For each compromised principal or component, determine:

- Repositories, packages, and artifacts that can be altered.
- Secrets, tokens, and keys that can be read.
- Registries and namespaces that can be written to.
- Clusters or environments that can be deployed to.
- Tenants, data, and services that can be impacted.
- New credentials that can be minted.
- Vendors or partners that could be affected.

A shared runner may pose greater risk than a single package because the runner bridges multiple trust anchors and holds pipeline execution rights.

## 8. Step 6 — Selecting Controls per Supply Chain Layer

### 8.1. Source and Developer Identities

- Enable phishing-resistant MFA for accounts with write or admin access.
- Protect branches and require reviews for sensitive changes.
- Separate repository admin privileges from routine merge permissions.
- Scope tokens and deploy keys by repository, permission, and lifetime.
- Require dedicated reviews for workflows, dependency manifests, and pipeline permissions.
- Log audits and alert on permission or branch protection changes.

### 8.2. Dependencies and Packages

- Use controlled internal registries or proxies.
- Pin package sources, namespaces, and versions.
- Maintain lockfiles and inspect dependency changes.
- Scan for CVEs, package malware, and licenses.
- Review new packages, maintainers, and lifecycle scripts based on risk.
- Verify checksums or signatures where supported.
- Remove unused dependencies and unowned packages.

### 8.3. CI/CD and Runners

- Use ephemeral runners for jobs with differing trust levels.
- Separate development, untrusted pull-request, and production release runners.
- Scope token permissions per job.
- Never expose production secrets to build or test jobs that do not need them.
- Use workload identities or short-lived tokens.
- Restrict runner egress to necessary destinations.
- Protect caches and artifact transfers between jobs.
- Review workflows and action versions prior to execution.

### 8.4. Artifacts and Provenance

- Generate SBOMs for critical artifacts.
- Bind SBOMs to immutable digests.
- Generate provenance linking source commit, builder, and workflow.
- Sign artifacts using a controlled signing service.
- Verify signatures and provenance before promoting or deploying.
- Restrict registry write permissions.
- Reference immutable digests rather than mutable tags in deployment manifests.
- Retain traceable build logs and release approvals.

### 8.5. Deployment and Runtime

- Use distinct deployment identities per environment.
- Scope permissions by namespace and operation type.
- Separate build permissions from deploy permissions.
- Permit deployment only of policy-verified artifacts.
- Monitor running image digests.
- Audit workload identities and secret access.
- Enforce network policies and runtime monitoring.
- Maintain rollback or clean-artifact redeploy procedures upon compromise.

### 8.6. Vendors and External Services

- Inventory vendors, services, data flows, and owners.
- Issue distinct credentials per integration.
- Restrict scope, audience, lifetime, and access sources.
- Enable audit logging and alerts for sensitive privileges or tokens.
- Require incident notification and coordination procedures.
- Review subprocessors, update channels, and remote support.
- Revoke privileges when contracts or integrations end.
- Re-assess vendors when data scope or privileges change.

## 9. Step 7 — Hands-On Inspection of Repositories and Pipelines

### 9.1. Preparing Scope

Select one representative repository and pipeline. Record:

- Repository ID and owner.
- Main branch and release branch.
- Build workflows and runners.
- Package registries and base images.
- Artifact names, digests, and deployment targets.
- Relevant vendors or external services.

Use only read permissions and approved environments. Do not attempt to extract secrets, bypass approvals, or alter pipelines during this practice.

### 9.2. Inspecting Source

Collect:

- Branch protections.
- Pull request review requirements.
- `CODEOWNERS` or equivalent review rules.
- Collaborator and bot lists.
- Permissions to edit workflows.
- Audit logs of repository changes.
- Secret scanning status.

Document questions lacking evidence. For example, seeing a setting enabled does not prove every release branch is protected; verify the exact branches and enforcement scope.

### 9.3. Inspecting Dependencies

Read manifests and lockfiles within authorized scope:

- Identify direct and transitive packages.
- Record package sources and versions.
- Verify whether lockfiles are committed.
- Identify packages used only in build or development.
- Link findings to artifacts if an SBOM exists.
- Inspect registry policies and namespace resolution.

Do not conclude a package is absent merely because it is missing from the primary manifest. Packages can enter via plugins, build scripts, image layers, or vendored code.

### 9.4. Inspecting Workflows

Evaluate:

- Which triggers can launch workflows.
- Who has permission to edit workflows.
- Which jobs receive tokens or secrets.
- Whether permissions are explicitly scoped per job.
- Whether runners are isolated.
- Whether actions and plugins use pinned versions or immutable references.
- How artifacts pass between jobs.
- Whether approvals guard production deployments.

Focus on effective permissions. A workflow may grant broader default permissions than any job actually requires.

### 9.5. Inspecting Artifacts

Reconcile these fields:

| Field | Question |
|---|---|
| Source commit | From which commit was the artifact built? |
| Builder identity | Which builder executed the build? |
| Workflow | Which workflow and revision ran? |
| Artifact digest | Is the digest immutable and recorded? |
| SBOM | Is the SBOM bound to the exact digest? |
| Signature | Who or which service signed it? |
| Provenance | Can origin and build process be verified? |
| Deployment | Which digest is production running? |

If any field is missing, log it as an evidence gap. Never infer an artifact is verified merely because the registry carries a `release` tag.

## 10. Step 8 — Hands-On Building of Attack Paths and Control Plans

### 10.1. Attack Path Worksheet

For each attack path, record:

| Field | Content |
|---|---|
| Attack path ID | Attack path code |
| Entry point | Repository, package, runner, registry, vendor, or deployment |
| Initial trust | Trusted identity or source |
| Weakness | Missing privilege bound, config, or control |
| Pivot | Next component or privilege open to abuse |
| Target | Artifact, production, secrets, or data |
| Evidence | Logs, configs, inventory, or test results |
| Existing controls | Current safeguards |
| Proposed control | Controls to add |
| Owner | Responsible team |
| Validation | How effectiveness is verified |

### 10.2. Example Recorded Attack Path

**SC-AP-01: shared runner leading to production**

- Entry point: shared CI runner.
- Initial trust: workflow permitted to run on runner.
- Weakness: runner can read secrets and deploy across multiple namespaces.
- Pivot: steal tokens or tamper with artifacts.
- Target: container registry and production Kubernetes.
- Impact: unauthorized artifact release or data access.
- Proposed controls: runner isolation, short-lived tokens, namespace scoping, artifact verification.
- Validation: build jobs cannot deploy to production; deploy jobs only update assigned namespaces; image digests must pass verification.

### 10.3. Selecting Controls by Root Cause

Never choose controls merely because they are popular. Map controls to root causes:

| Root Cause | Appropriate Control | Verification Evidence |
|---|---|---|
| Developer accounts hold broad permissions | Least privilege, MFA, access reviews | Access lists and audits |
| Unclear dependency source | Registry policy, lockfiles, provenance | Resolved dependencies and source metadata |
| Shared runners | Ephemeral runners and isolation | Runner configs, job permissions, boundary tests |
| Broadly scoped tokens | Short-lived identities and tight scopes | Token policies and audits |
| Mutable artifact tags | Immutable digests and signature verification | Digests, signatures, and deployment records |
| Unowned vendor access | Vendor inventory and access reviews | Contracts, owners, token scopes, review records |

## 11. Step 9 — Creating a Remediation Plan

### 11.1. Ranking by Risk and Dependencies

Prioritize remediation:

1. Credentials or signing keys with evidence of leakage or abuse.
2. Paths able to deploy unauthorized artifacts into production.
3. Broadly privileged runners or identities bridging multiple environments.
4. Dependencies or package sources vulnerable to substitution.
5. Lack of artifact traceability, SBOMs, and provenance.
6. Unowned or non-expiring vendor access.
7. Inventory and monitoring gaps.

Order may shift based on incident evidence. If an active compromise is detected, pivot to incident response and containment before executing long-term improvements.

### 11.2. Sample Remediation Plan

~~~yaml
supply_chain_remediation:
  scope: orchid-commerce
  actions:
    - id: SC-FIX-01
      finding: shared-runner-overprivileged
      owner: devsecops
      priority: high
      control:
        - isolate-production-runner
        - scope-token-per-job
        - use-short-lived-deployment-identity
      validation:
        - build-job-cannot-deploy-production
        - deploy-token-limited-to-assigned-namespace
    - id: SC-FIX-02
      finding: mutable-image-reference
      owner: platform-team
      priority: high
      control:
        - deploy-by-immutable-digest
        - verify-signature-and-provenance
      validation:
        - deployed-digest-matches-approved-artifact
    - id: SC-FIX-03
      finding: missing-artifact-sbom
      owner: application-team
      priority: medium
      control:
        - generate-sbom-at-build
        - attach-sbom-to-artifact-digest
      validation:
        - sbom-digest-matches-release-digest
~~~

This is an illustrative plan. In real environments, add deadlines, change IDs, dependencies, approvers, rollback plans, and evidence from active tooling.

### 11.3. Phasing Rollout

**Phase A — Containment and Privilege Control**

- Revoke exposed tokens.
- Separate runners with differing trust levels.
- Restrict registry and deployment permissions.
- Protect signing services.
- Inspect artifacts and releases showing signs of tampering.

**Phase B — Strengthening Integrity and Traceability**

- Pin dependencies and actions.
- Generate SBOMs.
- Link provenance to source and builder.
- Sign and verify artifacts.
- Deploy using immutable digests.

**Phase C — Continuous Governance**

- Monitor advisories and packages.
- Conduct periodic access reviews.
- Monitor vendor access.
- Detect drift in pipelines and registries.
- Rehearse revoke, rebuild, and redeploy procedures.

## 12. Step 10 — Verifying Control Effectiveness

### 12.1. Source and Identity Tests

- Unauthorized users cannot merge or create releases.
- Sensitive workflow edits require appropriate reviews.
- Tokens cannot access out-of-scope repositories.
- Permission changes are audited and alerted.
- Departing accounts are revoked per procedure.

### 12.2. Dependency Tests

- Package managers use configured registries and namespaces.
- Lockfiles reflect resolved dependencies.
- Out-of-policy packages are detected or blocked per rules.
- New advisories can be mapped to components inside SBOMs.
- Packages of unknown origin are routed to review.

### 12.3. CI/CD Tests

- Build jobs cannot access production secrets unless required.
- Untrusted pull-request runners share no credentials with release runners.
- Tokens hold only per-job permissions.
- Runners are destroyed post-job if architecture mandates ephemeral execution.
- Out-of-allowlist egress is blocked and logged.

### 12.4. Artifact and Deployment Tests

- Artifacts carry immutable digests.
- SBOMs and provenance reference the same digest.
- Signature verification fails when an artifact is altered in test environments.
- Deployments by tag are rejected if policy mandates digests.
- Production records match approved digests.
- Source commit, builder, workflow, and approval are traceable.

### 12.5. Vendor Tests

- Integration credentials carry minimal scopes.
- Expired or revoked tokens are rejected.
- Support access is time-bound and audited.
- Owners and incident notification workflows exist.
- Upon contract termination, permissions and credentials are revoked.

## 13. Step 11 — Measuring and Reporting

### 13.1. Coverage Metrics

- Percentage of repositories with owners and branch protection.
- Percentage of pipelines with dedicated runner identities.
- Percentage of production artifacts with SBOMs.
- Percentage of artifacts with verified signatures and provenance.
- Percentage of deployments referencing immutable digests.
- Percentage of vendor integrations with owners and access reviews.
- Percentage of secrets inventoried with expiration dates.

### 13.2. Risk and Remediation Metrics

| Metric | Meaning |
|---|---|
| Unowned supply chain assets | Supply chain assets lacking owners |
| Overprivileged identities | Identities holding privileges exceeding need |
| Unverified production artifacts | Production artifacts lacking verification evidence |
| Dependency findings | Unresolved vulnerabilities or package risks |
| Runner isolation coverage | Percentage of runners meeting trust boundaries |
| Token revocation time | Time required to revoke credentials during incidents |
| Remediation SLA compliance | Percentage of findings resolved on schedule |
| Provenance coverage | Percentage of artifacts traceable to source and builder |
| Vendor access review coverage | Percentage of vendor integrations with reviewed access |

Do not measure finding counts alone. A supply chain reporting few findings while lacking inventory, provenance, and audits may still harbor severe risk.

### 13.3. Reporting to Stakeholders

- **Development:** dependencies, source, reviews, and fix guidance.
- **DevOps / Platform:** runners, registries, artifacts, deployment identities, and policies.
- **Security / SOC:** attack paths, compromise indicators, tokens, and audits.
- **Vendor owners:** access rights, shared data, and notification obligations.
- **Management:** material risks, owners, deadlines, and decisions needing approval.

## 14. Practice Outcomes and Handover Package

A complete assessment should deliver:

- Asset and identity inventory.
- Flow diagrams of source, dependencies, artifacts, and deployment.
- List of trust relationships and granted privileges.
- Attack paths with evidence and impacts.
- Risk register with priorities and owners.
- Matrix of existing controls and gaps.
- Remediation plan with deadlines and validation criteria.
- Test evidence, audit evidence, and exception statuses.

### 14.1. Completion Criteria

The assessment is considered complete when:

- Scope and data sources are documented.
- Critical assets have owners.
- Primary artifact and credential flows are described.
- Attack paths capable of reaching production are analyzed.
- Findings carry evidence and priorities.
- Proposed controls tie directly to root causes.
- Plans assign owners, deadlines, and verification methods.
- Residual risks and exceptions are documented.

## 15. Supply Chain Surface Assessment Checklist

- [ ] Identified repositories, developer identities, and maintainer privileges.
- [ ] Checked branch protections and review policies.
- [ ] Inventoried direct/transitive dependencies and package sources.
- [ ] Checked base images, actions, plugins, and build tools.
- [ ] Evaluated runner isolation, token permissions, and egress.
- [ ] Inventoried secrets, signing keys, and deployment identities.
- [ ] Linked artifacts to source commits and builders.
- [ ] Bound SBOMs and provenance to immutable digests.
- [ ] Signed and verified artifacts prior to deployment per policy.
- [ ] Restricted production deployments to least-privilege identities.
- [ ] Ensured vendor access has owners, scopes, audits, and revocation workflows.
- [ ] Documented attack paths and blast radii with evidence.
- [ ] Assigned owners, deadlines, and validation to remediation items.
- [ ] Enabled monitoring for source, runner, registry, and deployment changes.
- [ ] Prepared incident procedures for compromised packages, keys, builders, or vendors.

## 16. Self-Check Exercises

**Exercise 1 — Shared Runner**

A runner executes both pull requests from untrusted branches and production releases. The runner can read deployment secrets. Describe the attack path and choose at least three controls to shrink the blast radius.

**Hint:** consider runner isolation, ephemeral runners, per-job tokens, scoping secrets strictly to release workflows, and separating build from deploy. Verify via permission tests and audit logs.

**Exercise 2 — Artifact Lacking Provenance**

An image running in production has a valid signature yet lacks provenance linking it to a source commit. Identify what the signature proves and which evidence remains missing.

**Hint:** a signature binds to the digest and signing key. Verify the key, builder identity, workflow, source commit, approval, and artifact digest before trusting origin.

**Exercise 3 — Vendor Access**

A vendor holds a non-expiring API token with read access across multiple tenants' data. Build a plan to reduce privileges without disrupting the integration.

**Hint:** determine required APIs and data, issue a new tightly scoped credential, migrate consumers, test, revoke the old token, monitor, and update contracts or access reviews.

**Exercise 4 — Dependency Vulnerability**

A transitive package carries a critical advisory, yet it is unclear whether it resides in production artifacts. Identify the evidence required before closing or prioritizing the finding.

**Hint:** reconcile lockfiles, dependency graphs, SBOMs, image digests, runtime inventories, affected version ranges, and execution paths. Never close a finding solely because the package is not declared directly.

## 17. Conclusion

Assessing supply chain surface requires viewing the entire path from developer identities, source, dependencies, and builds through artifacts, deployments, runtime, and vendors. Inventories identify assets and owners; trust relationship diagrams reveal where privileges and data flow; attack paths gauge blast radius; and controls must align with root causes and be verified with evidence. Combining least privilege, runner isolation, dependency governance, SBOMs, provenance, signature verification, and vendor access reviews reduces the chance of the supply chain becoming an entry path to production and strengthens incident response when any link is compromised.
