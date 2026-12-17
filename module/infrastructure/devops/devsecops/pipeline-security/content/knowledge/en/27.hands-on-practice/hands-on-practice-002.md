# Classifying Assets and Threat Modeling Each Pipeline Stage

This hands-on lab helps you map assets, trust boundaries, and threats across a CI/CD pipeline. In `DEVSECOPS_PIPELINE_SECURITY`, a pipeline must be viewed as a privileged processing chain: source code and workflows supply inputs; runners execute them; dependencies and caches contribute materials; artifacts are verified, signed, and published; and deployment identities deliver artifacts to target environments. A weakness in an early stage can propagate its impact to production if downstream stages trust outputs without verification.

You will walk through a simulated scenario for a payment service, classify assets by sensitivity and impact, draw data flows, segment trust boundaries, build a stage-by-stage threat model, and translate findings into testable controls. The output must specify which assets are critical, who can influence them, what could happen, which controls prevent or detect abuse, and what evidence proves the controls work.

## 1. Objectives and Deliverables

After this lab, you can:

- Enumerate technical assets, identities, data, and configurations affecting pipeline integrity.
- Classify assets by confidentiality, integrity, availability, and impact on releases.
- Identify actors, entry points, trust boundaries, and data/privilege paths.
- Build threat models covering source, workflows, runners, dependencies, caches, artifacts, signing, registries, and deployment.
- Evaluate risk using likelihood, impact, and confidence in assumptions.
- Select preventive, detective, containment, and recovery measures for each threat.
- Define evidence required to verify control effectiveness.

The final deliverable comprises four parts: an asset inventory, a data flow/trust boundary diagram, a threat register, and a control verification plan. Every item must have an owner and verification status. A list of risks without specific assets, actors, or impact paths is insufficient as a threat model.

## 2. Practice Scenario

You are a member of the DevSecOps team at a fictional company, Acme. The team operates `payments-api`, a transaction-processing API. Source resides in a Git repository; CI runs on pull requests and on merges into protected branches. The workflow builds container images, downloads dependencies, runs tests and scans, generates SBOM/provenance, signs the image, publishes to a registry, and deploys to staging and production.

Assumed architecture:

- Developers open pull requests; reviewers approve changes before merge.
- The Git platform runs workflows on hosted runners for pull requests and a dedicated runner pool for releases.
- Builds pull packages from an internal registry and allowlisted public registries according to a lockfile.
- Package/build caches may be used to reduce pipeline runtime.
- The artifact is a container image referenced by digest in release records.
- The signing service accepts requests from authenticated release jobs.
- Deployment jobs use OIDC to obtain short-lived credentials for staging or production.
- The production environment requires approval and only accepts protected release tags.
- CI logs, IAM audits, registry audits, and deployment audits are shipped to a centralized system.

In this exercise, assume there is no evidence yet that all of the above controls are configured properly. You must verify rather than trust by default. All organization names, repositories, services, and addresses in the examples are fictional data.

## 3. Defining Scope and Assumptions

Before analyzing, state the scope clearly so the team does not model infrastructure outside the target boundary.

| Field | Practice Value |
|---|---|
| Service | `payments-api` |
| Repository | `acme/payments-api` |
| Artifact | Container image `payments-api` |
| Release target | Staging and production |
| CI entry points | Pull request, merge to protected branch, release tag |
| Build environment | Hosted runners for PRs; separately managed release runners |
| Identity | CI workload identity, signer identity, deploy identity |
| Dependency source | Internal registry and allowlisted public registries |
| Security gates | Tests, SAST, SCA, image scan, provenance, signature, approval |

Record missing assumptions—for example, whether runners are ephemeral; whether caches are shared between PR and release; whether the signer can sign any repository; whether the deployment role is scoped to a namespace or cluster; and whether the registry enforces immutable digest/tag policies. Do not invent answers without evidence. Assign each assumption to a verifier and set a due date.

## 4. Step 1 — Build the Asset Inventory

The asset inventory must cover both physical/tangible and logical assets. Beyond source and artifacts, identities, workflow policies, runner images, cache keys, signing trust roots, and audit logs are all assets requiring protection.

Review at least the following categories:

| Category | Example Assets | Why It Matters |
|---|---|---|
| Source | Repository, commits, branches, tags, PRs, submodules | Determines what content is built |
| Pipeline definition | Workflow YAML, reusable workflows, actions, build/deploy scripts | Determines what code runs and which permissions are used |
| Identity | Developer accounts, CI identity, OIDC trust, signer, deploy role | Grants access and ability to mutate systems |
| Runner | Runner host/image, agent, workspace, toolchain, network | Where code executes and credentials are handled |
| Dependency | Packages, base images, compilers, plugins, lockfiles | Influences artifact contents and behavior |
| Cache | Package cache, build cache, action cache, workspace cache | Can reuse data or become poisoned |
| Artifact | Binary/image, archives, SBOM, provenance, test/scan reports | Outputs that get signed, published, and deployed |
| Registry | Package namespaces, image repositories, tags, digests, access policies | Stores and distributes artifacts |
| Deployment | Environments, clusters, namespaces, services, manifests, migrations | Where artifacts cause real-world impact |
| Governance | Branch rules, environment approvals, policies, exceptions | Governs release conditions |
| Evidence | CI logs, IAM audits, registry audits, deployment records | Supports investigation and control proof |

For each asset, document owner, location, identifier, source of truth, dependencies, read/write permissions, and consequences if exposed, altered, or disrupted. Avoid generic entries like "runner" or "secret"; specify the runner pool/identity and secret reference or key ID.

## 5. Step 2 — Classify Assets

Choose a simple, consistent classification scale aligned with organizational policy. The table below is an illustrative practice model, not a mandatory standard.

| Level | Meaning | Examples |
|---|---|---|
| Public | Can be disclosed publicly without significant impact | Public release notes, public package metadata |
| Internal | Internal organizational use only | Workflow design, service inventory, non-sensitive build metadata |
| Confidential | Exposure could cause harm or aid attacks | Unreleased source, topology, internal logs, SBOM of sensitive products |
| Restricted | Exposure or modification could lead to takeover, release forgery, or production impact | Private keys, tokens, signing identity, deploy credentials, administrative trust policies |

Evaluate three primary properties:

- **Confidentiality:** impact if unauthorized parties read the asset.
- **Integrity:** impact if the asset is modified, substituted, or forged.
- **Availability:** impact if the asset cannot be used when needed.

For pipelines, integrity usually carries high priority: modified workflows, substituted dependencies, or forged artifacts can introduce malicious code into production. Availability remains important because outages in registries, signers, or the CI control plane can block releases and incident fixes. Confidentiality is especially critical for credentials, source code, and log data.

### Worksheet: Asset Inventory

Fill in at least ten representative assets. Add rows as needed for your architecture.

| Asset ID | Asset/Identifier | Owner | Class | C | I | A | Primary Read/Write Access | Impact if Compromised |
|---|---|---|---|---|---|---|---|---|
| A-01 | Repository `acme/payments-api` | Source owner | Confidential | High | Very high | High | Developers/reviewers | Source or workflow modified |
| A-02 | Release workflow | CI owner | Confidential | Medium | Very high | High | Workflow maintainers | Job runs unauthorized code/permissions |
| A-03 | Production deploy identity | IAM owner | Restricted | Very high | Very high | High | Federated release jobs | Production resources altered |
| A-04 | Signing identity | Signing owner | Restricted | Very high | Very high | High | Signing service | Forged artifacts signed |
| A-05 | Release runner image | Runner owner | Confidential | Medium | Very high | High | Platform automation | Build output tampered with |
| A-06 | Package lockfile | Application owner | Internal | Low | High | Medium | Source/build jobs | Dependency resolution altered |
| A-07 | Build cache | CI owner | Internal | Medium | High | Medium | Build jobs | Cache poisoning or data leakage |
| A-08 | Container image digest | Release owner | Internal | Medium | Very high | High | Registry consumers | Wrong artifact deployed |
| A-09 | Provenance/SBOM | Supply-chain owner | Internal | Low | Very high | Medium | Build/verify/consumers | Origin cannot be verified |
| A-10 | IAM/registry audit | Security operations | Confidential | High | Very high | High | Security/auditors | Loss of traceability |

The `C/I/A` scale may use `Low/Medium/High/Very high`. If an asset has multiple versions or environments, create separate rows. For example, a staging deploy identity and a production deploy identity should not be combined if their permissions differ.

## 6. Step 3 — Identify Actors and Capabilities

An actor is any person, system, or component that can interact with the pipeline. For each actor, determine access paths, existing permissions, and trust limits.

Actors in this scenario:

- Internal developers authorized to open PRs and read source.
- Contributors from forks or external sources.
- Reviewers/maintainers authorized to approve and merge.
- CI orchestration service authorized to launch workflows.
- Job tokens / OIDC workload identities issued per claims.
- Runner processes and third-party actions executing inside jobs.
- Package registries/mirrors supplying dependencies.
- Signing service signing artifacts/attestations.
- Release managers/approvers approving production releases.
- Deployment controller and cloud/Kubernetes APIs.
- Attackers who may compromise accounts, poison dependencies, alter actions, or exploit runners.

Do not merely list "attacker" as an actor. Describe concrete capabilities: opening PRs, modifying branches, writing caches, pushing packages, requesting OIDC tokens, assuming roles, calling the signer, moving tags, or updating deployments. If an actor requires elevated permissions to realize a threat, document the assumed escalation path.

## 7. Step 4 — Draw Data Flows and Trust Boundaries

Draw the flow from source to deployment. Mark where data crosses into another system, where identities are issued, and where trust levels can change.

```mermaid
flowchart LR
    DEV[Developer / Fork PR] -->|Source + review| GIT[Git repository]
    GIT -->|Commit + workflow| CI[CI orchestration]
    CI -->|Job + token claims| RUN[Runner pool]
    RUN -->|Fetch locked packages| DEP[Dependency registry]
    RUN <-->|Read/write cache| CACHE[Cache store]
    RUN -->|Build output| ART[Artifact store]
    ART --> VERIFY[Test / Scan / SBOM / Provenance]
    VERIFY --> SIGN[Signing service]
    SIGN --> REG[Release registry]
    REG -->|Digest + approval| DEPLOY[Deployment control plane]
    DEPLOY --> STAGE[Staging]
    DEPLOY --> PROD[Production]
    CI --> LOG[Central audit / evidence]
    RUN --> LOG
    REG --> LOG
    DEPLOY --> LOG
```

Mark trust boundaries at least at the following points:

1. External organization/fork into the repository.
2. Source/review into CI orchestration.
3. CI control plane issuing tokens to jobs.
4. Untrusted jobs entering privileged runners or shared caches.
5. Runner downloading dependencies from registries/mirrors.
6. Build output moving into the artifact store.
7. Artifacts and evidence entering the signing service.
8. Release registry handing artifacts to the deployment control plane.
9. Staging separated from production.

For each boundary, document traversing data, sending/receiving principals, authentication mechanism, policy checks, granted permissions, and logs proving the transaction. If a boundary lacks clear authentication or auditing, mark it as a gap.

## 8. Step 5 — Threat Model Stage by Stage

Use STRIDE as a checklist to avoid missing threat categories. You may add supply-chain, insider, availability, and misconfiguration threats. You do not need to force every threat into all six STRIDE categories; pick the categories matching the asset and attack path.

| STRIDE | Pipeline Questions | Example |
|---|---|---|
| Spoofing | Can an actor, runner, signer, or source be spoofed? | Workflow outside the repository trusted as a release job |
| Tampering | Can source, workflows, caches, artifacts, or policies be modified? | PR cache restored by a release job |
| Repudiation | Can an action be denied due to missing audit trails? | Missing actor/session records for publish operations |
| Information disclosure | Can secrets, source, or sensitive logs be read? | PR job prints tokens or reads production secrets |
| Denial of service | Can CI, registries, signers, or deployments be made unavailable? | Job flood exhausts the runner pool |
| Elevation of privilege | Can execution pivot from low privilege to release/production privilege? | `pull_request_target` runs PR code with write tokens |

Every threat must include: affected asset, actor/entry point, preconditions, attack path, impact, existing controls, gaps, and verification evidence. Do not write "could be hacked" without describing the specific mechanism of impact.

## 9. Threat Model for the Source and Review Stage

Primary assets: repository, commits, branches/tags, PR metadata, CODEOWNERS, and review records.

Threats to examine:

- A maintainer account is compromised and the attacker merges workflow or build script changes.
- Branch/tag protections are disabled or bypassed via administrative privileges.
- A PR from a fork triggers a workflow with access to secrets.
- A commit enters a release without required reviews.
- A release tag is moved after approval.
- Submodules or source archives are fetched from uncontrolled sources.

Recommended controls:

- Protected branches/tags, required reviews, and CODEOWNERS for workflow/build/deploy files.
- Separate repository administration permissions from routine merge permissions.
- Do not provide secrets or production identities to workflows executing untrusted PR code.
- Record commit SHA and resolved ref in the build record.
- Audit branch/tag ruleset changes, force pushes, and permission changes.
- Pin submodules and verify additional source origins.

Verification: open a test PR modifying a workflow in a sandbox environment; verify that required reviews are enforced, the PR job receives no production secrets, and protected tags cannot be moved by regular developers.

## 10. Threat Model for the Workflow and Orchestration Stage

Primary assets: workflow YAML, triggers, reusable workflows, actions, permissions, environments, and job dependency graphs.

Threats to examine:

- Unsafe triggers such as `pull_request_target` or `workflow_run` run untrusted code in a privileged context.
- Event inputs are interpolated directly into shell commands, causing command injection.
- `permissions: write-all` or broad write scopes allow modifying source/packages.
- Third-party actions referenced by mutable tags change code outside review.
- Release jobs lack mandatory security gate dependencies or have skip paths.
- Reusable workflows receive broader secrets/permissions than needed.
- Concurrency or reruns allow an older/different artifact to be promoted.

Recommended controls:

- Declare least-privilege permissions at workflow and job levels.
- Separate PR, build, sign, publish, and deploy workflows by trust level.
- Pin actions and reusable workflows by full commit SHA.
- Use environment protections and required reviewers for production.
- Avoid interpolating untrusted inputs into commands; use environment variables and validation.
- Use `needs` to ensure releases depend on test/scan/provenance gates.
- Scan workflows using linters and policy-as-code.

Verification: run static analysis on workflows; run a test execution with a failing gate and confirm publish/deploy do not execute; inspect resolved action SHAs and effective permissions per job.

## 11. Threat Model for the Identity and Secrets Stage

Primary assets: CI job tokens, OIDC trust, cloud roles, registry credentials, signing identities, secret managers, and Kubernetes service accounts.

Threats to examine:

- OIDC trust policies check only the organization without binding repository/workflow/ref/environment.
- Long-lived tokens leak in logs, caches, workspaces, or processes.
- PR jobs can request production roles.
- Signing jobs and deploy jobs share the same identity.
- Deploy roles hold administrative IAM/RBAC permissions or wildcard resources.
- Secret managers allow jobs to read secrets belonging to other services/environments.

Recommended controls:

- Use workload identity/OIDC with restricted issuer, audience, subject, and workflow claims.
- Use temporary credentials, short session durations, and documented revocation procedures.
- Separate staging, production, signing, publish, and build roles.
- Scope resources/actions tightly and forbid self-escalation permissions.
- Do not pass secrets to jobs that do not need them; log masking does not replace reducing secret scope.
- Audit issuance, exchange, assume-role, secret access, and API actions.

Verification: attempt to assume a role from an unauthorized ref/repository and confirm denial; verify build jobs cannot read production secrets; verify deploy roles cannot alter IAM or resources outside the service.

## 12. Threat Model for the Runner Stage

Primary assets: runner hosts/images, agents, workspaces, processes, filesystems, networks, metadata services, and ephemeral credentials.

Threats to examine:

- Persistent runners retain files, processes, or credentials from prior jobs.
- PR jobs execute on runners with production privileges or internal network access.
- Runner images/toolchains are tampered with or contain malicious packages.
- Jobs access Docker sockets, host paths, or metadata endpoints unnecessarily.
- Runner registration tokens leak, enabling rogue runner registration.
- Malicious jobs exhaust CPU, disk, memory, or runner capacity.

Recommended controls:

- Use ephemeral runners for jobs with differing trust levels.
- Separate runner groups across PR, build, release, and deploy.
- Build runner images from managed pipelines, pin digests, and scan baselines.
- Run as unprivileged users with restricted filesystems and network egress.
- Drain/revoke runners on suspected compromise; reprovision rather than merely wiping workspaces.
- Monitor registration, job assignment, processes, and cleanup.

Verification: run a test job to confirm workspace cleanup; confirm PRs cannot select production runners; attempt to reach disallowed endpoints from a sandbox runner and confirm blocking/logging.

## 13. Threat Model for the Dependency and Cache Stage

Primary assets: lockfiles, package registries, mirrors, base images, build tools, plugins, and caches.

Threats to examine:

- Dependency confusion or hijacked package namespaces.
- Package/version overwrites or altered source registries.
- Install scripts execute arbitrary code during build jobs.
- Lockfiles fail to pin integrity or package managers silently update dependencies.
- Cache poisoning from PRs or untrusted branches.
- Overly broad restore keys cause release jobs to consume caches from other sources.
- Base image/toolchain `latest` tags change without review.

Recommended controls:

- Frozen lockfiles, checksum/integrity verification, and registry allowlists.
- Pin base images/toolchains by digest/version.
- Isolate caches by repository and trust level; include lockfile/toolchain/config digests in keys.
- Prevent PRs from writing caches read by trusted release jobs.
- Run SCA/SBOM scans and monitor registry audits.
- Restrict network egress and privileges of install/build scripts.

Verification: create package/cache fixtures in a test environment; confirm cache keys change when lockfiles change; attempt to read caches from a disallowed trust level and verify no restore occurs.

## 14. Threat Model for the Build and Artifact Stage

Primary assets: build invocations, materials, output directories, artifact stores, digests, and build records.

Threats to examine:

- Build scripts alter outputs after testing or after digest computation.
- Artifacts are overwritten under the same name/tag.
- Artifacts are built from a different commit than the reviewed commit.
- Build outputs contain unexpected files or secrets.
- Artifacts uploaded from untrusted runs are downloaded by name in release jobs.
- Builds are non-reproducible and lack provenance to explain differences.

Recommended controls:

- Compute digests after the final packaging step.
- Store artifacts immutably or by digest; do not promote using mutable tags.
- Bind producer run/job, commit, workflow, and builder identity.
- Generate provenance and SBOM from the actual artifact.
- Separate build permissions from publish/deploy permissions.
- Inspect file manifests and strip secrets from artifacts.

Verification: modify an artifact after testing in a sandbox and verify digest mismatch fails the gate; attempt to download an artifact from another run and confirm producer/run ID mismatch.

## 15. Threat Model for the Scan, Signing, and Provenance Stage

Primary assets: test/scan reports, scanner configurations/databases, SBOMs, provenance, signing keys/identities, and verification policies.

Threats to examine:

- Scanner fails yet the pipeline passes due to `continue-on-error` or `|| true`.
- Reports belonging to a different digest/source are accepted as evidence.
- Vulnerability databases are stale or rule sets were altered.
- Signer identity is abused to sign artifacts that bypassed gates.
- Attestations have valid signatures but false subject/builder/source claims.
- Signing keys or certificates leak and historical signatures are not re-evaluated.

Recommended controls:

- Fail-closed gates on missing reports, scanner errors, or evidence mismatches.
- Bind evidence to digest/source snapshot, tool version, and timestamp.
- Verify signer, issuer, subject, builder, and provenance claims.
- Separate the signing service from build runners; issue short-lived identities.
- Maintain key/certificate history and revocation/denylist procedures.
- Store evidence immutably and audit every signing request.

Verification: supply a mismatched artifact digest, stale report, and non-allowlisted signer; verify that verification/promotion is denied and the decision log records the cause.

## 16. Threat Model for the Registry and Deployment Stage

Primary assets: registry namespaces, package/image digests, tags, deploy identities, environment approvals, deployment manifests, and runtime resources.

Threats to examine:

- Tags are moved after approval, causing deployment of different content.
- Registry write tokens are abused to replace packages/images.
- Deployment roles hold permissions across multiple services/namespaces/accounts.
- Production jobs obtain OIDC tokens from unauthorized branches/events.
- Staging approvals are reused as production approvals.
- Deployment controllers continue running after a CI job is canceled.
- Runtime manifests allow unpinned image tags or overly privileged service accounts.

Recommended controls:

- Deploy by verified digest, without resolving mutable tags after approval.
- Enforce registry immutability, access controls, and push/retag/delete auditing.
- Separate roles per environment/service/resource with short-lived sessions.
- Enforce protected release tags and production environment approvals.
- Enforce admission policies restricting registries, digests, service accounts, and security contexts.
- Verify runtime digests, rollout state, and deployment audits after application.

Verification: change a tag in a test environment after approval and verify deployment still requires the approved digest; attempt to access production using the staging role and verify denial.

## 17. Step 6 — Score and Prioritize Risks

Scoring determines what to address first, not false precision. Use a 1-to-5 scale for likelihood and impact; document assumptions and evidence.

| Score | Likelihood | Impact |
|---|---|---|
| 1 | Rare, requires multiple unlikely conditions | Minor impact, easy recovery |
| 2 | Infrequent, limited controls exist | Localized impact, no sensitive privileges |
| 3 | Plausible under realistic conditions | Significant service or release impact |
| 4 | Likely if controls are missing | Impacts production, credentials, or multiple consumers |
| 5 | Indicators observed or clear exploit path | Can forge releases, compromise production, or cause widespread impact |

Illustrative risk score = `Likelihood × Impact`. Groupings may be: 1–4 low, 5–9 medium, 10–16 high, 17–25 critical. Organizations may use alternative methodologies; do not replace expert judgment or policy severity ratings.

### Sample Threat Register

| ID | Stage | Threat | L | I | Score | Priority Control |
|---|---|---|---:|---:|---:|---|
| T-01 | Source | Untrusted PR alters release workflow | 3 | 5 | 15 | CODEOWNERS, protected branches, separate PR workflows |
| T-02 | Workflow | Mutable action tag code swapped | 3 | 4 | 12 | Full SHA pinning, review, and action allowlist |
| T-03 | Identity | OIDC trust allows unprotected branch to assume production role | 3 | 5 | 15 | Restrict issuer/audience/subject/ref/environment |
| T-04 | Runner | Persistent runner retains credentials from prior job | 3 | 5 | 15 | Ephemeral runners, cleanup, pool isolation |
| T-05 | Dependency/cache | PR poisons cache restored by release job | 4 | 4 | 16 | Cache namespaces by trust level, digest-based keys |
| T-06 | Artifact | Artifact replaced under same tag/name | 3 | 5 | 15 | Digest binding, immutable registry, pre-deploy verification |
| T-07 | Signing | Signer signs artifact bypassing gates | 2 | 5 | 10 | Signing policy, evidence verification, signer isolation |
| T-08 | Deployment | Staging deploy role holds production permissions | 2 | 5 | 10 | Environment- and resource-scoped roles |

Scores are illustrative only. If a threat has been observed in an incident, likelihood must be re-evaluated. If impact could affect payment data or the entire release chain, do not lower the score merely because exploitation has not yet been observed.

## 18. Step 7 — Turn Threats into Controls and Evidence

A useful threat model must lead to verifiable actions. For each threat, record control owner, implementation approach, test procedure, and required evidence.

| Threat | Preventive Control | Detective Control | Verification Evidence |
|---|---|---|---|
| PR workflow accesses production secrets | Separate workflows/identities, no secrets for PRs | Audit secret access and OIDC exchanges | Run events, job permissions, IAM audits |
| Action tampered with | SHA pinning, allowlists, and update reviews | Dependency scanner/allowlist checks | Resolved action SHA, review records |
| Runner persistence | Ephemeral runners, clean images, cleanup | Host telemetry and drift detection | Runner lifecycle, image digest, cleanup results |
| Cache poisoning | Namespace/key separation per trust boundary | Cache writer/reader audits | Cache keys, writer runs, integrity metadata |
| Artifact substitution | Immutable digests, producer binding | Pre-promote/pre-deploy digest verification | Build records, registry manifests, deploy digests |
| Signer abuse | Isolated signer, policy-gated identity | Signing audits and anomaly alerts | Sign requests, signer IDs, attestation verification |
| Overprivileged deploy | IAM/RBAC resource scoping | Cloud/Kubernetes audits | Policy snapshots, denied requests, API audits |

Controls need an owner and status: planned, implemented, verified, or exception. `Implemented` only means configured; `Verified` requires tests and evidence showing proper behavior. Exceptions must have a rationale, approver, scope, expiry, and compensating controls.

## 19. Step 8 — Practice Testing Selected Trust Boundaries

Perform exercises in authorized sandboxes for repositories, runners, and cloud accounts. Never use production credentials or intentionally inject malicious payloads into real systems.

**Test A: PR and workflow permissions**

1. Create a sandbox repository or test branch.
2. Open a PR from a fork/test branch modifying a workflow file.
3. Inspect job event, token permissions, environment, and secret availability.
4. Confirm the workflow cannot receive production identities or secrets.
5. Verify branch protection/CODEOWNERS requires review for workflow changes.
6. Save the run ID, workflow revision, and permission snapshot.

**Test B: OIDC trust**

1. Use a test identity with very narrow permissions.
2. Attempt token exchange from an authorized repository/ref/environment.
3. Attempt from an unauthorized ref or repository.
4. Confirm the provider rejects mismatched claims.
5. Verify audits capture issuer, audience, subject, principal, and timestamp.

**Test C: Cache isolation**

1. Create a synthetic cache entry in the PR trust level.
2. Run a test release job with a separate cache namespace.
3. Confirm the release job does not restore the PR entry.
4. Modify the lockfile/toolchain digest and confirm the cache key changes.
5. Record cache writer/reader run IDs and outcomes.

**Test D: Artifact digest binding**

1. Build a sample artifact and compute its digest.
2. Create test evidence bound to that digest.
3. Modify the artifact contents in the sandbox and compute the new digest.
4. Run the verification gate with the old evidence.
5. Confirm the gate rejects due to subject digest mismatch.

**Test E: Deployment scope**

1. Use the staging deploy role in the sandbox.
2. Attempt to read or update an authorized staging resource.
3. Attempt to access production resources or IAM administration.
4. Confirm out-of-scope operations are denied and audited.

Do not perform these tests on real systems without explicit approval and scope. All test credentials must be synthetic or temporary with zero production access.

## 20. Threat Register Template to Complete

Use the table below to record your team's results. Each threat must reference an asset ID and trust boundary.

| Threat ID | Stage/Boundary | Asset ID | Actor/Entry Point | Threat Scenario | Existing Control | Gap | L | I | Owner | Verification Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| T-09 | Runner/cache | A-05/A-07 | PR job | PR cache restored by release job | Branch-based cache key | Shared trust scope | 4 | 4 | CI owner | Writer/reader audit, sandbox test | Open |
| T-10 | Sign/deploy | A-03/A-04 | Release workflow | Deploy job can invoke signer and deploy role | OIDC | Role scope unclear | 3 | 5 | IAM owner | Trust policy, signer audit, denied test | Open |

When adding threats, do not leave actor, asset, or owner blank. If undetermined, write `unknown` and create an investigation action. Mark status `open`, `mitigating`, `verified`, `accepted`, or `closed` per organizational workflow.

## 21. Asset Inventory Template Storable as YAML

```yaml
service: payments-api
inventory_version: 1
assets:
  - id: A-01
    name: source-repository
    identifier: acme/payments-api
    owner: source-platform
    classification: confidential
    confidentiality: high
    integrity: very_high
    availability: high
    trust_boundary: source-to-ci
    critical_dependencies:
      - branch-protection
      - workflow-review
  - id: A-02
    name: production-deploy-identity
    identifier: payments-api-production-role
    owner: iam-security
    classification: restricted
    confidentiality: very_high
    integrity: very_high
    availability: high
    trust_boundary: ci-to-production
    critical_dependencies:
      - oidc-trust-policy
      - environment-approval
      - release-provenance
```

This is an illustrative schema. Replace values with actual identifiers in authorized environments and confirm owners. Do not place secret values, private keys, or tokens into the inventory; store only IDs/references. If the organization maintains a CMDB or asset catalog, link records rather than creating duplicate sources of truth.

## 22. Trust-Boundary Review Template

For each boundary, answer the following questions:

| Question | Required Details |
|---|---|
| Who sends data/privilege across the boundary? | Principal, service, workflow, or actor |
| What data crosses? | Source, inputs, packages, artifacts, token claims, reports |
| What is the authentication mechanism? | OIDC, signatures, mTLS, access tokens, repository policies |
| What does authorization check? | Repository, ref, environment, action, resource scope |
| Is the data transformed? | Build, repackage, scan, sign, promote, deploy |
| What are the integrity controls? | Digests, checksums, signatures, immutable storage |
| Which logs prove the transaction? | CI audits, IAM audits, registry/deployment events |
| What happens if controls fail? | Fail closed, quarantine, alert, manual review |
| Who is responsible? | Owner and escalation contact |

A boundary is considered reviewed only when answers are backed by evidence or have open remediation actions. A clean diagram without identified principals, policies, and audits does not prove a trust boundary.

## 23. Lab Evaluation Rubric

Use the following rubric for self-assessment or peer review.

| Criterion | Meets Expectations | Needs Improvement |
|---|---|---|
| Asset inventory | Covers source, workflows, identities, runners, dependencies/caches, artifacts, signers, registries, deployment, and evidence | Missing privileged assets or release-impacting components |
| Classification | Includes C/I/A, owner, and impact | Labels applied without impact justification |
| Data flow | Clear source-to-deploy flows and trust boundaries | Missing principals/data/permissions at boundaries |
| Stage threats | Each stage has concrete actors, scenarios, and assets | Generic attack names only |
| Risk ranking | Includes likelihood/impact, rationale, and owner | Scores lack assumptions or prioritization |
| Controls | Includes preventive, detective, and containment/recovery | Controls unlinked to threats or lacking owners |
| Verification | Includes safe tests and expected evidence | Marked "configured" or "checked" without proof |
| Governance | Includes exceptions, review dates, and statuses | Open risks lack accountable owners |

A critical threat should not be closed solely because a control was configured. Actual behavior must be verified via safe tests, logs/audits, or policy evaluations. When direct testing is infeasible, record the reason, compensating evidence, and confidence level.

## 24. End-of-Lab Review Questions

1. Which assets, if altered, can change the artifact or release decision?
2. Which boundaries allow untrusted code to approach credentials or privileged runners?
3. Are any caches, registries, or reusable workflows shared across trust levels?
4. Are artifacts identified by digest at every step, or are tags/names still used?
5. Can you prove provenance, scan reports, and approvals describe the same digest?
6. Which identities hold broader permissions than their duties and provide indirect escalation paths?
7. If a runner is compromised, which logs and evidence identify other affected jobs?
8. Which threat carries the highest impact and which control must be deployed first?
9. What evidence proves controls operated properly, and who retains that evidence?
10. Which risks are temporarily accepted, who approved them, and when must they be re-reviewed?

## 25. Lab Submission Checklist

- [ ] Asset inventory includes identifiers, owners, classifications, C/I/A, permissions, and impacts.
- [ ] Actor list describes realistic capabilities and entry points.
- [ ] Data-flow map illustrates source-to-deploy, identity flows, and trust boundaries.
- [ ] Threat model covers source, workflows, identities, runners, dependencies, caches, builds, artifacts, signing, registries, and deployment.
- [ ] Every threat links asset, actor, preconditions, attack path, and impact.
- [ ] Risk ranking includes likelihood/impact, assumptions, and prioritization rationale.
- [ ] Every control has an owner, status, and verification evidence.
- [ ] Tests are executed in sandboxes without production credentials.
- [ ] Gaps/unknowns have owners and deadlines.
- [ ] Exceptions have approvers, scopes, expiries, and compensating controls.
- [ ] Documentation contains no secret values, tokens, or private keys.
- [ ] Results are stored in the appropriate asset/risk management system with a review date.

## 26. Lab Conclusion

A pipeline threat model is valuable when it connects assets to actors, trust boundaries, attack paths, and testable controls. Start with a complete inventory, classify by confidentiality/integrity/availability, and map data flows from source to deployment. Analyze each stage for spoofing, tampering, disclosure, disruption, and privilege escalation; prioritize paths that turn untrusted changes into signed artifacts or production deployments.

The final outcome is not just a list of threats. It must be an actionable plan with owners and evidence: which permissions to narrow, which boundaries to verify, which caches/artifacts to isolate, which gates must fail closed, and which tests prove controls operate as intended. When the threat register is reviewed regularly alongside workflow, runner, dependency, identity, and deployment architecture changes, threat modeling becomes an ongoing DevSecOps practice rather than a one-off document.
