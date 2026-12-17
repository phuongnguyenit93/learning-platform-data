# Component Allowlists and Exception Mechanisms

CI/CD pipelines frequently use many components supplied by third parties or other teams: actions, plugins, reusable workflows, container images, packages, libraries, compilers, scanners, runner images, and deployment tools. Each component can run code, process source, receive secrets, or produce artifacts. If any component is altered, hijacked, or updated outside control, it can become a vector for injecting malicious code into the pipeline.

An approved component list (allowlist) defines components the organization has evaluated and approved for a specific scope of use. An exception mechanism handles needs not yet met by the allowlist, but must include an owner, justification, boundaries, compensating controls, and an expiration date. The goal is not to freeze every dependency; the goal is to ensure each component has clear origin, version, permissions, and accountability before entering the release path.

An allowlist is effective only when enforced automatically in workflows, repositories, registries, or the CI/CD platform. A documentation page listing recommended tools without blocking unlisted components is merely guidance, not a control.

## 1. Defining the Scope of Managed Components

Before building an allowlist, define what counts as a pipeline component. Not only application packages require governance. Any component downloaded and executed on runners or participating in creating, signing, storing, or deploying artifacts can impact the supply chain.

| Component Group | Examples | Primary Risks |
|---|---|---|
| CI actions and plugins | Marketplace actions, CI plugins, extensions | Executing code inside jobs, accessing tokens and secrets |
| Reusable workflows and pipeline templates | Shared workflows, build/deploy templates | Expanding permissions or altering release logic across many repositories |
| Container images | Build images, scanner images, service images | Substituted images, containing malicious code or vulnerabilities |
| Packages and libraries | Package manager dependencies, SDKs | Dependency confusion, typosquatting, malicious code, or vulnerabilities |
| Build tools | Compilers, linkers, package builders | Tampering with artifacts or leaking source/secrets |
| Security tools | SAST, SCA, secret scanners, image scanners | False results, code execution, or data exfiltration |
| Runner images and agents | VM images, runner agents, bootstrap scripts | Host control, persistence, and cross-job access |
| Deployment integrations | Cloud CLIs, Helm charts, Terraform providers | Modifying resources or accessing production |
| External services | Registries, SaaS build services, signing services | Data leakage, vendor lock-in, and integration permissions |

Scope must cover both direct and indirect components. An action can download other scripts or packages at runtime; a container image can install packages from registries; a reusable workflow can call multiple other actions. An allowlist checking only top-level component names will miss changes inside the dependency chain.

Identify execution points and points receiving sensitive data. Components running in jobs with permission to read source or secrets require stricter evaluation than components used only for documentation or static checks.

## 2. Building a Profile for Each Component

Each allowlist entry needs a record sufficient for operators to pinpoint exactly which component is allowed, under what conditions, and who is accountable.

| Field | Information to Record |
|---|---|
| Component ID | Unique internal identifier |
| Name and type | Package, action, image, workflow, or service name |
| Vendor/maintainer | Maintaining organization or individual |
| Official origin | Verified repository, registry, or release endpoint |
| Allowed version | Version, release, commit SHA, or image digest |
| Usage scope | Repositories, teams, pipelines, jobs, and environments |
| Requested permissions | Read/write access to source, tokens, secrets, network, registries, or cloud |
| Processed data | Source, artifacts, metadata, secrets, or user data |
| Origin evidence | Signatures, provenance, checksums, SBOMs, or release metadata |
| Evaluation results | Risks, vulnerabilities, licenses, behaviors, and tests |
| Internal owner | Technically and operationally accountable team |
| Status | Under review, approved, restricted, exception, blocked, or deprecated |
| Review dates | Last evaluation date and next review date |

Do not record only a URL or display name. Package names can be spoofed across registries; tags can move; repositories can transfer ownership. Record namespaces, registries, owning organizations, and immutable identifiers where supported by the platform.

Profiles must specify where the component is permitted. A scanner approved to run on public source is not automatically approved to process repositories holding sensitive code or production secrets. An action approved for test jobs is not automatically allowed to run in signing or deploy jobs.

## 3. Evaluation Criteria Before Adding to the Allowlist

Approval should be based on risk and intended usage, not merely popularity or download counts.

### 3.1 Origin and Maintainer Identity

- Verify the repository or registry is the project's official source.
- Identify the organization or maintainers responsible for releases.
- Check ownership history, maintainers, and namespace changes.
- Verify release channels and how updates are announced.
- Examine activity levels, review processes, and vulnerability remediation.
- Verify ability to distinguish official releases from forks or mirrors.

Popular projects can still suffer maintainer account or namespace hijacking. Popularity does not replace origin and per-version integrity verification.

### 3.2 Runtime Permissions and Behavior

Determine whether the component can:

- Read or modify source code, workflows, and configurations.
- Access environment variables, tokens, or secrets.
- Make outbound network calls or download additional code.
- Spawn processes, containers, or background services.
- Write artifacts, packages, releases, or repository statuses.
- Access the runner host, container sockets, or metadata endpoints.
- Invoke cloud APIs or deployment environments.

Evaluate permissions in the actual job context. An action accessing the entire job environment carries higher risk than a tool receiving only a filtered input file. If a component requests broader permissions than its task warrants, seek alternatives or isolate it into a dedicated job.

### 3.3 Security and Release Quality

- Review vulnerability history and how maintainers handle patches.
- Inspect release signatures, checksums, and provenance.
- Check SBOMs or dependency lists when available.
- Scan packages, images, and source code with appropriate tools.
- Evaluate pinning of transitive dependencies and download sources.
- Review release notes and permission or behavior changes across versions.
- Assess artifact reproducibility or verifiability.

Do not demand identical assurance levels for every component. A tool with artifact signing or production access needs stronger assurance than a formatter running in a secret-free job.

### 3.4 Licensing, Data, and Terms of Service

For packages, libraries, and services, review licenses, commercial usage rights, distribution obligations, data sent to vendors, and retention terms. A component may be source-safe yet conflict with organizational data or licensing policies.

## 4. Classifying Risk Levels and Approval Statuses

Standardize decisions using the following tiers:

| Level | Description | Examples |
|---|---|---|
| Low | Limited permissions, non-sensitive data, stable origin | Read-only formatters or static analysis tools |
| Medium | Executes code in jobs, has source read or dependency download access | Test actions, scanners, package manager plugins |
| High | Can read secrets, write repositories/registries, or call cloud APIs | Publish actions, release management integrations |
| Very High | Can alter workflows, sign artifacts, administer runners, or deploy to production | Runner bootstraps, signing integrations, privileged deployment actions |

Allowlist statuses can include:

- **Approved:** permitted within documented scope and version.
- **Approved with restrictions:** permitted with repository, job, permission, or environment limits.
- **Pending review:** under evaluation; not yet allowed in release pipelines.
- **Exception:** temporarily permitted under an approved exception record.
- **Blocked:** prohibited due to risk, unverified origin, or policy violation.
- **Deprecated/Retiring:** being replaced; barred from new pipelines with a retirement deadline.

Statuses require effective dates and review dates. Approved status does not mean all future versions are automatically permitted. New versions, new maintainers, or permission changes may require re-evaluation.

## 5. Pinning Versions and Immutable Identifiers

Allowlists must define exact permitted content. Recording only names and version tags can be insufficient since tags can move or registry contents can be replaced.

Principles:

- Pin GitHub Actions or Git components to full commit SHAs where supported by the platform.
- For container images, prefer digests over tags alone.
- For packages, use lockfiles and checksum/integrity metadata.
- For binaries, verify checksums or signatures from official sources.
- For reusable workflows, pin refs/commits and review changes.
- For runner images, record verified image digests or build identifiers.
- Never auto-approve all new versions just because a package name is on the allowlist.

Example referencing an action by commit:

~~~yaml
steps:
  - name: Run approved scanner
    uses: vendor/security-scan@FULL_REVIEWED_COMMIT_SHA
~~~

Example image by digest:

~~~yaml
jobs:
  scan:
    container:
      image: registry.example/security/scanner@sha256:APPROVED_DIGEST
~~~

Placeholder strings must be replaced with verified actual identifiers. Avoid moving tags like `latest` for components affecting builds or releases unless corresponding content controls exist.

Version pinning fixes content but does not prove safety. Combine it with origin verification, change review, vulnerability scanning, and behavioral inspection.

## 6. Verifying Origin and Integrity

Before executing a component, pipelines should verify it comes from an approved source and content has not been altered.

Evidence may include:

- Maintainer or release-system digital signatures.
- Checksums obtained via an independent trusted channel.
- Provenance describing builder, source, workflow, and artifact creation process.
- SBOMs describing bundled dependencies.
- Attestations verified by organizational policy.
- Registries enforcing publish access controls and immutability/anti-overwrite protections.
- Audit records of approvers and versions admitted to the allowlist.

Never download a binary from a URL and treat a checksum from that exact same URL as independent proof. If the release channel is compromised, both binary and checksum can be altered simultaneously. Prefer signatures or metadata verified against an established trust root.

For actions or workflows, verify repository, maintainers, and commit. For images, verify registry, digest, and provenance. For packages, verify namespace, lockfile, and integrity hash. For SaaS services, verify tenant, endpoint, OAuth scopes, and audit mechanisms.

## 7. Enforcing the Allowlist in the Pipeline

Allowlists must become testable and enforceable policies. Enforcement can span multiple layers:

| Enforcement Layer | Mechanism |
|---|---|
| Repository | Policies checking referenced actions, workflows, and dependencies |
| CI platform | Organization policies restricting permitted actions/plugins |
| Package manager | Internal registries, namespace allowlists, lockfiles, and integrity checks |
| Container registry | Pull only from permitted registries; verify digests and signatures |
| Runner | Standard images, tool inventories, restricted ad-hoc software installs |
| Network | Egress allowlists to approved registries, mirrors, and endpoints |
| Admission/deploy | Admit only images/artifacts with policy-compliant digests, signatures, and provenance |
| Audit | Log components, versions, origins, and policy outcomes |

Use policy-as-code to validate workflow configs and manifests before merging. Checks should detect:

- Actions absent from the allowlist.
- Actions using moving tags or unpinned refs.
- Images using disallowed tags or untrusted registries.
- Packages missing from lockfiles or fetched from external registries.
- Reusable workflows from unapproved sources.
- Components requesting permissions broader than approved limits.
- Yanked versions or versions with vulnerabilities exceeding policy thresholds.

When policies block a change, error messages must clearly identify the component, declaration location, reason, and review request path. Developers should never have to guess why a build failed.

## 8. Separating Permissions by Component Type and Task

A component approved for one purpose does not automatically receive permissions across every stage.

Examples:

- Lint actions only need source read and check status write permissions.
- Scanners need source read and possibly permission to send metadata to an approved analysis service.
- Pull-request-creating actions need branch or pull request write permissions, not deploy rights.
- Publish actions need write permissions solely for the target package or registry.
- Signing services should be invoked only by protected release workflows.
- Deployment actions receive roles strictly for the target environment and service.

Separate jobs by trust level and assign dedicated permissions. Do not place every action into a single job holding repository-wide write tokens and production secrets. When a component needs high privileges, run it after security gates on dedicated runners with short-lived credentials and heightened auditing.

Also assess transitive dependency permissions. An action can invoke a package manager and download other code; a container image can run an entrypoint installing plugins. Component profiles should record dependency origins and how that chain is verified.

## 9. Onboarding New Components to the Allowlist

A standard approval workflow can include:

1. **Request:** proposing team states purpose, pipeline, repository, and problem solved.
2. **Identification:** exact name, namespace, registry, repository, maintainers, and version.
3. **Permission analysis:** determine source, secrets, network, filesystem, processes, and APIs accessible to the component.
4. **Origin assessment:** inspect releases, signatures, checksums, provenance, and maintainer history.
5. **Security assessment:** scan vulnerabilities, dependencies, behaviors, and processed data.
6. **License/data assessment:** review terms, outbound data, and compliance requirements.
7. **Isolated trial:** run in a test environment without production secrets, observing network and file access.
8. **Decision:** approve, approve with restrictions, request more info, or reject.
9. **Allowlist recording:** version/digest, scope, owner, permissions, evidence, and review date.
10. **Policy enforcement:** add rules so only approved versions and scopes are permitted.
11. **Monitoring:** track updates, vulnerabilities, maintainer shifts, and vendor advisories.

High-privilege components require independent review by security/platform teams. Requesters must not self-approve exceptions for components they control when policy requires separation of duties.

## 10. Managing Updates and Version Changes

An approved component can change significantly across updates. Update workflows must evaluate diffs and new evidence rather than merely bumping version numbers.

Inspect:

- Release notes and functional changes.
- Permission or API changes.
- New dependencies or transitive dependency shifts.
- Changes in binary download sources or endpoints.
- Signatures, checksums, and provenance of the new version.
- Newly disclosed vulnerabilities.
- Changes in maintainers, repository ownership, or licenses.
- Impact on artifacts, runners, and job permissions.

Updates can be categorized:

- Security patches or minor bug fixes: automatically open pull requests, while still running policy checks and reviews.
- Minor updates: inspect changes, run regressions, and verify origin.
- Major updates: re-evaluate permissions, behavior, compatibility, and usage scope.
- Maintainer or release-origin changes: treat as a new component until verified.
- Versions with critical vulnerabilities: block or require upgrade within policy SLAs.

Never auto-advance the allowlist to the latest version without recording the verified version. Maintain rollback capability to a prior version if an update breaks functionality, but never roll back to a version confirmed malicious or unacceptably vulnerable.

## 11. Exception Mechanisms: When Needed and Who Approves?

Exceptions are needed when a project has a valid business need for a component not yet on the allowlist or not fully meeting policy—for example, trialing a new scanner, a plugin supporting legacy systems, or an emergency patch using a version not yet through standard review.

Exceptions must never serve as ungrounded control bypasses. Each request must document:

- Exact component and version.
- Consuming pipelines, repositories, jobs, and environments.
- Purpose and why approved components cannot fulfill it.
- Permissions and data accessible to the component.
- Unresolved risks and existing evidence.
- Compensating controls.
- Technical and business owners.
- Authorized approver.
- Start date and expiration date.
- Revocation or termination conditions.

Approval authority must match privilege level. An exception for reading source in an isolated job might be approved by a platform/security owner. Exceptions for components capable of reading secrets, editing workflows, signing artifacts, or deploying to production require higher approval and potentially two independent reviewers.

Never allow indefinite exceptions. If the need becomes long-term, the component must undergo formal evaluation for allowlist admission or be replaced with a compliant alternative.

## 12. Compensating Controls for Exceptions

Compensating controls must directly mitigate the component's specific risk path. Examples:

| Unresolved Risk | Compensating Controls |
|---|---|
| Release origin lacks provenance | Verify checksums via independent channel, internal mirror, content review, and scope limits |
| Component requires write permissions | Run in dedicated job, short-lived tokens, per-repository/package permissions |
| Component not yet fully evaluated | Use only in sandboxes free of production secrets and production data |
| Version cannot be pinned by digest | Internal mirror, content snapshot, checksum verification, and network restrictions |
| Unclear transitive dependencies | Fetch via registry proxy, lock versions, scan dependencies, and monitor changes |
| Vendor processes sensitive data | Minimize sent data, use sanitized/redacted data, restrict tenant and retention |
| Scanner can send results externally | Use approved endpoints, control egress, and specify uploaded payloads |

Compensating controls must never grant broader permissions. For instance, if an untrusted action needs to run for a trial, do not grant production secrets just to test functionality. Use synthetic data and isolated runners.

Record concrete evidence showing compensating controls work. "Reminded developers to be careful" or "temporary use only" are not enforceable technical controls.

## 13. Operating, Expiring, and Revoking Exceptions

Exceptions must follow a lifecycle like access grants:

1. Create a record and unique identifier.
2. Approve scope, permissions, and duration.
3. Enforce policy confining the component to the exact repository/job.
4. Monitor usage and alert on out-of-scope references.
5. Review prior to expiration.
6. Renew only with fresh justification and re-approval.
7. Revoke upon expiration, component compromise, end of need, or failure of compensating controls.
8. Verify no pipelines still reference the exception.
9. Update allowlist, inventory, and audit logs.

When an exception expires, pipelines should automatically block that version or demand re-approval. Never silently leave an exception active simply because a legacy workflow still uses it.

During revocation, determine whether the component is cached, mirrored, or baked into runner images. Deleting the allowlist entry alone is insufficient if runners can still pull or run the old version from cache. Update policies at enforcement points and verify new jobs are rejected.

## 14. Blocking Prohibited or Suspected Compromised Components

Allowlists also need a denylist or `Blocked` status to react rapidly to components discovered to be malicious, hijacked, or unacceptably vulnerable.

When alerted:

- Identify the exact affected namespace, version, commit, or digest.
- Block pulling or execution across CI, registry proxies, and runner images.
- Locate referencing repositories and workflows.
- Identify built or released artifacts containing that component.
- Evaluate whether to rebuild, re-sign, or yank releases.
- Revoke tokens or credentials the component may have accessed.
- Preserve evidence, logs, and provenance for investigation.
- Notify owners via approved internal processes.
- Add checks preventing reuse of the blocked version.

Do not block solely by package name if attackers can publish the same name in another namespace. Use full identifiers including registry, namespace, version, and digest. For actions, record repository and commit SHA; for images, record registry and digest.

## 15. Example: Exception Request for a New Action

A team wants to use a new action to generate SBOMs in a pipeline. The action is not yet on the allowlist and requests source read and artifact write permissions. The team needs it before full evaluation finishes.

Handling workflow:

**Request Details**

- Purpose: generate SBOMs for a pilot repository.
- Scope: one repository and one test workflow.
- Version: identified full commit SHA.
- Permissions: read source and write artifacts to a test area.
- Data: pilot repository source, no production secrets.
- Owner: project platform team.

**Evaluation and Compensating Controls**

1. Verify source repository, maintainers, and commit.
2. Check whether the action downloads external scripts or dependencies.
3. Pilot in an ephemeral runner without secrets.
4. Scope token to source read and test artifact write.
5. Restrict network to approved registries or endpoints.
6. Scan outputs and confirm SBOMs correlate to commits.
7. Document findings and boundaries in the exception record.

**Approval and Termination**

- Security/platform owner approves the exception for a short window.
- Policy permits the action strictly in the pilot repository and test workflow.
- Alerting triggers on any out-of-scope references.
- Before expiration, the team completes formal evaluation or migrates to an approved tool.
- If unapproved, revoke the exception and remove references from workflows.

This exception does not permit the action in signing, publishing, or production deploy jobs. If needs change, a new evaluation and approval are required.

## 16. Metrics for Tracking Allowlist and Exception Quality

Helpful metrics for evaluating effectiveness:

- Percentage of active components with profiles and owners.
- Percentage of actions/images/packages pinned with immutable identifiers.
- Count of non-allowlisted components blocked by policy.
- Count of `Approved` components overdue for review.
- Count of open, expiring-soon, and expired exceptions.
- Average time from request to decision.
- Percentage of exceptions with compensating controls and test evidence.
- Count of blocked versions still appearing in caches or runner images.
- Percentage of dependencies and images with verified provenance/signatures.
- Count of repositories using high-risk components without additional controls.
- Time from supply chain alert to blocking the affected version.

Do not optimize by driving exception counts down at any cost. A healthy process reaches fast, grounded decisions, rejects when necessary, and helps teams find approved alternatives. A low number of exceptions that live forever signals weak governance.

## 17. Common Pitfalls

- **Maintaining only a documentation list:** no automated policy blocking unlisted components.
- **Approving by name alone:** omitting namespace, registry, version, or digest.
- **Trusting version tags:** tags can move and content can be substituted.
- **Ignoring transitive dependencies:** permitted components can fetch unreviewed code.
- **Judging by popularity:** download counts do not prove origin or safe behavior.
- **Approving organization-wide by default:** failing to restrict repositories, jobs, data, and permissions.
- **Neglecting runtime privileges:** actions or plugins can read secrets and call networks.
- **Exceptions without expiration dates:** temporary grants become permanent.
- **Requester self-approval:** lacking separation of duties for high-privilege components.
- **Paperwork-only compensating controls:** lacking technical constraints or evidence.
- **Overlooking caches and mirrors:** blocked versions can still execute.
- **Failing to re-evaluate on maintainer changes:** trust origin shifts while status stays `Approved`.

## 18. Criteria for Completing a Third-Party Component Governance Cycle

Allowlists and exception mechanisms are operational when:

1. Component scope covers actions, workflows, images, packages, tools, runners, and integrations affecting pipelines.
2. Every component has an identifier, origin, version, permissions, data scope, owner, and evidence.
3. Evaluation criteria cover maintainers, origin, behavior, vulnerabilities, dependencies, licenses, and data.
4. Versions are pinned or verified using suitable digests/checksums/signatures.
5. Policies are enforced at required download, build, runner, and deploy points.
6. Component permissions are scoped by job and environment.
7. Approval workflows have accountable individuals and evidence.
8. Exceptions carry rationale, scope, compensating controls, approvers, and expiration dates.
9. Automatic expiration, revocation, and version blocking mechanisms exist.
10. Components can be located across repositories, caches, runner images, and artifacts.
11. Audit trails cover additions, edits, approvals, rejections, and revocations.
12. Allowlists are reviewed upon updates, vulnerabilities, or maintainer changes.

Where allowlist enforcement is infeasible at a point, document the gap and compensating controls. Never treat a manually maintained list as sufficient if pipelines can still pull and run arbitrary components.

## 19. Reference Frameworks and Documentation

The following resources support third-party component and supply chain governance:

- **NIST SP 800-161 Rev. 1, Cybersecurity Supply Chain Risk Management Practices:** managing cybersecurity risks across supply chains.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** practices for developing and securing software pipelines.
- **SLSA:** build assurance levels and provenance.
- **OWASP CI/CD Security Cheat Sheet:** pipeline risks and mitigations.
- **OWASP Software Component Verification Standard (SCVS):** framework for verifying software components.
- **OpenSSF Scorecard:** automated checks on open-source project security practices.
- **Sigstore documentation:** software artifact signing and verification.
- **CycloneDX and SPDX:** SBOM formats describing components and dependencies.

These frameworks aid evaluation but do not replace contextual decisions. Organizations must define risk thresholds, approval scopes, approvers, and enforcement suitable for their CI/CD platforms. The goal is allowing only components with known origins and versions into pipelines, while ensuring every exception has boundaries, evidence, and an end date.
