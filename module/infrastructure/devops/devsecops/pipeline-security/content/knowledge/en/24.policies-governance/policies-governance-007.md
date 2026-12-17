# Component Onboarding, Privilege Modification, and Offboarding Procedures

In the **DEVSECOPS_PIPELINE_SECURITY** module, a CI/CD pipeline is assembled from many components: actions/plugins, reusable workflows, shared libraries, runner images, build tools, dependencies, secret integrations, artifact registries, scanners, and deployment connectors. Every component can introduce code into execution environments, receive credentials, read source, write artifacts, or modify infrastructure. Accordingly, onboarding a new component, altering permissions of an active component, or decommissioning it are all trust-boundary changes requiring governance.

Component onboarding, privilege modification, and offboarding procedures establish a unified lifecycle from initial request until a component enters production or is completely revoked. Every decision must identify the component, origin, owner, usage scope, effective permissions, verification evidence, and safe rollback path. Installing a plugin or adding an action to a workflow is not purely a technical step; it can expand the privileges of every job invoking that component.

This lesson aims to establish auditable processes for three change types:

- **Onboarding:** evaluating and authorizing a new component to enter the pipeline.
- **Privilege modification:** changing permissions, secret access, identities, runner scopes, or resource rights of an existing component.
- **Offboarding:** discontinuing usage, revoking permissions/credentials, removing configurations, and verifying no residual execution or access paths remain.

## 1. Identifying Components Within Governance Scope

A pipeline component is any code, service, identity, image, package, or integration affecting building, testing, releasing, or deploying.

| Component Group | Examples | Risks to Assess |
|---|---|---|
| Pipeline code | Actions, plugins, reusable workflows, shared libraries, templates | Executed code, inherited privileges, update sources |
| Runner/executor | VM images, container images, runner agents, executor plugins | Isolation, host privileges, networking, credentials |
| Build toolchain | Compilers, package managers, build plugins, signing tools | Dependency integrity, script execution, version drift |
| Dependency | Libraries, packages, base images, build actions | Vulnerabilities, typosquatting, licensing, provenance |
| Security tooling | SAST/SCA scanners, secret scanners, policy engines | Result trustworthiness, source/artifact read access |
| Identity integration | OIDC providers, service accounts, deploy identities | Trust policies, audience/subject, effective permissions |
| Secret integration | Secret managers, vault plugins, credential brokers | Secret scope, rotation, auditing, leakage |
| Artifact integration | Registries, package repositories, caches, artifact stores | Read/write/delete, immutability, retention |
| Deployment integration | Kubernetes connectors, cloud deploy plugins, IaC providers | Target scope, approvals, production impact |
| Observability/audit | Log shippers, telemetry agents, audit exporters | Data exposure, log integrity, retention |

Do not govern only directly installed components. An action can invoke other actions; plugins can load libraries at runtime; reusable workflows can reference external templates; runner images can embed binaries and credential helpers. Inventories must record transitive dependencies and dynamically loaded sources whenever they affect trust.

## 2. What Can a Component Impact?

Before onboarding or modifying permissions, map actual capabilities:

- Reading source, pull requests, branch protection metadata, or repository variables.
- Reading/writing caches, artifacts, package registries, or release tags.
- Receiving CI tokens, OIDC tokens, secrets, certificates, or signing requests.
- Executing commands on runner hosts, containers, VMs, or Kubernetes pods.
- Accessing internal networks, metadata endpoints, cloud APIs, or control planes.
- Altering workflows, policies, runner configurations, IAM, or deployment targets.
- Sending logs, source fragments, SBOMs, or reports to external services.
- Downloading and executing additional code/dependencies at runtime.

Assess both declared permissions and effective permissions. A plugin requesting no secrets in its manifest can still inspect process environment variables or filesystems if running inside the same job. A runner label is not a security boundary if multiple job tiers share a host or service account.

## 3. Lifecycle Governance Principles

Apply these principles to every component change:

1. **Demonstrated need and owner:** state business purpose, consumers, accountable party, and review date.
2. **Clear identification:** record canonical name, vendor/project, version, digest, origin, and dependencies.
3. **Risk assessment:** evaluate privileges, code origin, data access, networking, and blast radius.
4. **Verification:** validate publisher origin, signatures/checksums, provenance, and appropriate scan evidence.
5. **Bounded scope:** restrict repositories, workflows, runner pools, environments, and resources.
6. **Approval:** obtain approval independent of the requester when warranted by risk.
7. **Enforceable controls:** enforce policies at control planes, IAM, registries, or runners.
8. **Auditing:** retain requests, diffs, approvers, decisions, rollouts, and outcomes.
9. **Revocation plan:** know how to revoke tokens, remove integrations, purge caches, and handle artifacts.
10. **Post-change verification:** verify effective permissions and confirm obsolete access paths are gone.

Never onboard components merely based on popularity, download counts, or prior usage in another repository. Those signals inform assessment but never replace verifying publisher, source, version, and privileges.

## 4. Lifecycle States and Decision Gates

A component lifecycle can track these states:

| State | Meaning | Transition Criteria |
|---|---|---|
| **REQUESTED** | Onboarding or change requested | Requester, owner, and purpose defined |
| **ASSESSING** | Evaluating origin, privileges, and risk | Evidence and scope collected |
| **APPROVED** | Authorized for specific scope/version | Valid approval authority |
| **PILOT** | Trialing within bounded scope | Testing and monitoring enabled |
| **ACTIVE** | Approved for policy-compliant usage | Pilot passed and inventory updated |
| **CHANGE_PENDING** | Version/permission/config change proposed | Diff and impact assessment ready |
| **SUSPENDED** | Paused due to suspicion or unmet conditions | Investigation/recovery decision recorded |
| **RETIRING** | Removing from consumers and revoking access | Consumer migration confirmed |
| **REVOKED** | Credentials/trust/permissions revoked | Execution no longer permitted |
| **RETIRED** | Fully removed and evidence archived | Residual access checks passed |

Never jump directly from REQUESTED to ACTIVE simply because installation succeeded. Emergency updates require an approved break-glass workflow with post-review, still recording actor, scope, and expiration.

## 5. Component Onboarding Dossier

Each request needs enough detail for reviewers to identify exactly what enters the pipeline:

- Canonical name, component type, vendor/maintainer, and official source URL.
- Exact version, digest/checksum, tag/release, and commit SHA if applicable.
- Publisher identity, release signatures, or provenance.
- Intended use, consumers, repositories/projects, and relevant workflows/jobs.
- Direct/transitive dependencies and build/runtime download behavior.
- Requested or reachable permissions, tokens, and secrets.
- Data read, written, transmitted externally, and destination retention.
- Target runners/executors, network endpoints, and resources.
- Vulnerability/license scan results, source reviews, and tests.
- Owner, reviewers, approvers, review cadence, and retirement plan.

Identifiers must prevent confusion between identically named packages across registries. Record namespace, registry, publisher, and digest—never merely `latest`, package name, or branch.

## 6. Verifying Origin and Integrity

Download origin is part of the trust decision. A package bearing the right name from a spoofed publisher or registry can inject malicious code into pipelines.

Verification steps:

- Fetch packages/actions/plugins from allowlisted official registries or repositories.
- Verify publisher, organization, maintainers, and release history.
- Pin immutable versions; prefer commit SHAs or digests over mutable tags.
- Validate checksums/signatures against governed trust roots.
- Verify provenance/attestations when provided by publishers.
- Correlate source commit, build workflow, and release artifact when evidence exists.
- Inspect transitive dependencies, install scripts, and runtime-downloaded binaries.
- Store the approved content digest in the inventory.

If signatures or provenance cannot be verified, document the gap and assess risk. For high-privilege or release-affecting components, lacking origin evidence is grounds for rejection. Never compute a checksum over a freshly downloaded file and treat it as proof of publisher trust; checksums confirm content consistency only against a trusted reference.

## 7. Evaluating Privileges and Access Scope

Review permissions prior to installation or modification. Distinguish requested permissions, granted permissions, and permissions reachable by the running process.

Inspect:

- API permissions/token scopes and rights inherited from workflows/projects/organizations.
- Secrets/variables/environments readable by the component.
- OIDC issuers, audiences, subject claims, and trust policies.
- Filesystems, workspaces, host sockets, container runtimes, and mounted volumes.
- Network egress, DNS, proxies, metadata services, and private endpoints.
- Registry/package permissions: pull, push, overwrite, delete, administer.
- Cloud/IAM/Kubernetes roles and resource scopes.
- Ability to spawn child processes, load code, or invoke other plugins.

Enforce least privilege by job and execution phase. If a component only reads packages, grant read-only access to the required namespace. If it publishes artifacts, grant write credentials only inside the publish job after gates pass. Never grant org-wide admin rights for a single-repository operation.

## 8. Risk Tiering and Approval Tiers

Review rigor reflects privilege and blast radius:

| Level | Example | Minimum Review |
|---|---|---|
| Low | Formatters or linters without secret/network access | Owner review, dependency/license scan |
| Medium | Actions reading source, fetching dependencies, or posting reports | Owner and security/platform review per policy |
| High | Plugins reading secrets, writing registries, issuing OIDC, or running on shared runners | Security, platform/IAM owners, and sandbox testing |
| Very high | Components governing runners, policy engines, signing, IAM, or production deploys | Multiple independent approvers, threat review, controlled rollout |

Evaluate code origin, effective permissions, isolation level, accessible data, networking, dependency complexity, incident history, update mechanisms, and compromise impact. A tiny plugin executing inside an admin-privileged controller can carry higher risk than a large library confined to a sandbox.

Requesters must never self-approve their own changes. Platform administrators do not automatically bypass security review when altering trust roots or runner fleets.

## 9. Onboarding Actions, Plugins, and Reusable Workflows

Actions, plugins, and shared workflows execute code with job or controller privileges. Before enabling:

- Inspect source or published artifacts, entrypoints, and install scripts.
- Audit token, secret, environment-variable, and filesystem access.
- Inspect dependencies, dynamic downloads, telemetry, and outbound networking.
- Pin actions/libraries by verified commit SHA or immutable version.
- Review release history, maintainers, and security disclosure practices.
- Test in isolated repositories and sandboxed runners.
- Confirm outputs, artifacts, and caches neither leak data nor cross trust boundaries.
- Enforce consumer and version allowlists; monitor active versions.

Reusable workflows require schema-validated input/output contracts. Never forward all caller secrets or permissions unnecessarily. Validate caller repositories/refs to prevent the workflow from acting on its own elevated rights for out-of-scope callers (confused deputy).

### Version Updates

Every version bump is a new change request. Inspect diffs, changelogs, dependencies, permissions, and digests. Never bulk-update production consumers automatically whenever upstream releases. Canary first and preserve prior versions for rollback.

## 10. Onboarding Runner Images and Executors

Runners are where source and dependencies execute. Treat runner images, agents, and executors as privileged components.

Runner image dossiers should include:

- Base image, OS version, package inventory, and image digest.
- Runner agent/executor versions and preinstalled plugins.
- Users, groups, capabilities, service accounts, and host privileges.
- Container runtime, sockets, mounts, workspaces, and cleanup behavior.
- Network placement, egress policies, DNS, and metadata access.
- Patch levels, vulnerability scans, hardening baselines, and endpoint protection.
- Image build pipeline, source, signer, and provenance.

Never pull images from public registries merely because a tag looks familiar. Verify registry, publisher, digest, and build origin. Separate untrusted, trusted build, release, and production deploy pools; never relabel a weak runner to make it privileged.

### Modifying Runner Permissions

Changing service accounts, networking, labels, executors, host mounts, or roles constitutes a privilege change. Produce before/after diffs, assess which jobs can schedule on the runner, and verify effective permissions post-rollout. When adding cloud permissions, verify IAM on the cloud side and record session/request IDs.

## 11. Onboarding Dependencies and Build Tools

Dependencies can execute install scripts, plugin hooks, or arbitrary code during builds. Assess:

- Package manager/registry and source namespace.
- Lockfiles, checksums, signatures, and version resolution.
- Transitive dependencies, optional dependencies, and install hooks.
- Vulnerabilities, licenses, maintainer health, and release cadence.
- Native/binary extensions and dynamically fetched code.
- Build reproducibility and dependency inventory tracking.
- Registry access and credentials required to fetch packages.

Prefer lockfiles and immutable digests. Never use publish credentials to pull dependencies. When private registries require credentials, issue scoped, time-bound read-only tokens and keep them out of lockfiles, build logs, and artifacts.

### Dependency Updates

Updates require review and scanning. When version changes alter the package graph, regenerate SBOMs and evidence. Never assume patch releases are inherently safe or behavior-preserving. For critical dependencies, inspect changelogs, source diffs, signatures, and provenance before promoting.

## 12. Onboarding Secret, Identity, and Signing Integrations

Integrations bridge CI to external systems. Evaluate both sides: permissions requested by pipelines and trust policies at target systems.

- Use OIDC/workload identities wherever supported.
- Constrain issuers, audiences, subjects, repositories, workflows, refs, and environments.
- Provision separate roles/service accounts by capability and environment.
- Issue short-lived credentials revoked automatically after jobs finish.
- Scope secrets by project/environment/job and audit every read.
- Never place private signing keys in workspaces or runner images.
- Use KMS/signing services enforcing signer identity and subject digest policies.
- Verify rotation, revocation, audit logs, and credential incident workflows.

When onboarding a new integration, test both allow and deny paths. Prove that unauthorized repositories/refs fail to obtain tokens or sign artifacts—never verify only the happy path.

## 13. Step-by-Step Onboarding Workflow

An intake workflow can proceed as follows:

1. **Request:** requester defines purpose, consumers, owner, and timeline.
2. **Inventory check:** verify whether an approved component/version already exists for reuse.
3. **Source verification:** validate publisher, registry, digest, signatures, and provenance.
4. **Permission review:** catalog effective permissions, secrets, identities, networks, and resources.
5. **Security assessment:** scan, review source, licenses, dependencies, and threat models.
6. **Sandbox test:** verify behavior, outputs, networking, cleanup, and failure modes.
7. **Approval:** owner/security/platform/IAM approvers sign off per risk tier.
8. **Controlled rollout:** pilot narrowly while monitoring logs and policy decisions.
9. **Activation:** add to allowlists/inventories, pin versions, and confirm consumers.
10. **Periodic review:** monitor owners, versions, CVEs, permissions, and upstream health.

Never install into production runners or controllers prior to completing required reviews. Use secretless sandboxes for experimentation.

## 14. Privilege Modification Workflow for Active Components

Privilege edits can expand or narrow component capabilities. Every edit requires assessment and auditing, including privilege reductions.

### Pre-Change

- Identify current principals/identities and permissions.
- Specify newly requested resources/actions and rationale.
- Identify impacted consumers, jobs, workflows, and environments.
- Compute effective permissions across inherited roles, groups, tokens, runners, and targets.
- Propose narrowest permissions and expiry if temporary.
- Prepare positive/negative tests, rollbacks, and owners.

### Approval and Execution

- Require independent review when adding write, admin, secret, signing, or production rights.
- Bind change requests to diffs and resource scopes.
- Apply edits at the authoritative source (IAM/CI control plane/secret manager), not merely workflow labels or variables.
- Issue credentials post-approval and solely within steps requiring them.
- Verify live permissions via tests or decision audits.
- Log actor, before/after state, timestamp, policy version, and outcome.

### Post-Change

- Confirm authorized jobs perform intended actions.
- Confirm out-of-scope jobs/identities are denied.
- Inspect logs, token lifetimes, secret accesses, and network paths.
- Update inventories, owners, and review dates.
- Revoke unneeded privileges promptly and inspect previously issued sessions/tokens.

Removing a permission from workflow YAML has not revoked access if cloud roles, project tokens, or runner host credentials still permit the action.

## 15. Managing Credentials and Secrets During Privilege Changes

When permissions change, determine whether active credentials require rotation or revocation. Existing tokens may retain old rights until expiry even after policy updates.

- Issue new credentials matching the narrowed scope if needed.
- Migrate consumers and verify operation.
- Revoke old tokens/keys and check active sessions.
- Purge credentials from runner variables, files, caches, and old secret bindings.
- Confirm secret manager audits and IAM logs show no unexpected access.
- Check backups/logs/artifacts for leaked copies under sensitive-data procedures.
- Record key ID/version and revocation time without logging credential values.

For OIDC, update trust policies and inspect session durations/audiences/subjects. For signing keys, key rotation, trust-store updates, and pre/post-cutover artifact signature checks may be required.

## 16. Offboarding: Preparation and Dependency Mapping

Offboarding is more than deleting a config line. Components may still be called indirectly, cached, hold active credentials, or underpin artifacts.

Prior to retirement:

- Locate every workflow, repository, shared library, and runner referencing the component.
- Locate transitive dependencies, includes/templates, plugin hooks, and scheduled jobs.
- Identify related secrets, tokens, service accounts, IAM roles, deploy keys, and integrations.
- Identify artifacts/caches/images created or fetched by the component.
- Identify logs, reports, SBOMs, provenance, and retention obligations.
- Confirm replacement consumers and migration plans.
- Define retirement date, owner, and rollback plan if migration fails.

Base discovery on usage logs, control planes, and code search. Searching a single repository cannot prove zero consumers remain.

## 17. Retirement and Revocation Workflow

Sequence offboarding to prevent lingering active credentials or lost evidence:

1. Mark the component RETIRING and block onboarding new consumers.
2. Notify owners/consumers and migrate to replacement versions/components.
3. Remove triggers or references from workflows under change review.
4. Halt new jobs/schedules; let active runs finish or cancel per incident/change plans.
5. Revoke associated tokens, keys, certificates, OIDC trusts, and service accounts.
6. Remove permissions across registries, cloud, Kubernetes, secret managers, and repositories.
7. Remove runners/plugins/images or connectors from pools/control planes.
8. Purge obsolete caches/configs/runtime artifacts per retention policies.
9. Verify no active processes, sessions, webhooks, callbacks, or consumers remain.
10. Archive evidence, update the inventory, and mark RETIRED.

If compromise is suspected, prioritize revoking credentials and isolating the component immediately under incident procedures rather than waiting for migration. Preserve evidence before destroying hosts or artifacts unless doing so escalates risk.

## 18. Revoking Privileges and Checking Residual Access

Post-removal, verify zero residual access across every system:

- CI platform: app installations, runner registration tokens, project/group tokens, webhooks, and deploy keys.
- Cloud IAM: role trusts, access keys, federated credentials, STS sessions, and resource policies.
- Secret manager: ACLs, leases, tokens, certificates, secret bindings, and rotation schedules.
- Kubernetes: service accounts, RoleBindings/ClusterRoleBindings, kubeconfigs, and namespace secrets.
- Registries: pull/push/delete tokens, robot accounts, package permissions, and immutable tag policies.
- Source control: bot/app access, branch-protection bypasses, webhooks, and deploy keys.
- Networking: firewall rules, security groups, egress allowlists, DNS records, and private endpoints.
- Signing: key grants, signer identities, certificates, trust stores, and revocation status.

Check both long-lived credentials and previously issued sessions. Policy updates do not automatically invalidate existing tokens/sessions if platforms lack revocation support. Record revocation timestamps and verification results at authoritative systems.

## 19. Caches, Artifacts, and Data Post-Retirement

Components may leave caches or artifacts consumed by other pipelines. Classify them:

- Dependency/build caches: inspect namespaces, writers, readers, trust domains, and TTLs.
- Release artifacts: retain per retention/compliance rules; verify digests/provenance before continued use.
- Container/runner images: mark deprecated, block fresh pulls, and handle mutable tags.
- SBOMs/provenance/reports: preserve evidence per retention linked to digests and builders.
- Workspaces/temp files: clean after confirming no jobs rely on them.
- Secrets/logs: never purge arbitrarily if needed for evidence; handle under sensitive-data rules.

Never delete released artifacts solely because the tool that built them is retired. Assess whether artifacts were affected by compromise, preserve evidence, and quarantine/revoke/replace per risk assessment.

## 20. Managing Replacements and Migrations

When replacing a component, never transfer prior permissions automatically to its successor.

- Compare capabilities, permissions, data handling, and dependencies.
- Verify replacement origin/version/digest.
- Design input/output contracts and compatibility tests.
- Grant fresh least-privilege permissions rather than cloning entire secret scopes.
- Pilot with limited consumers and watch logs/decisions.
- Migrate consumers in batches, recording versions and cutover dates.
- Verify rollback paths and retain prior versions for approved windows.
- Post-cutover, revoke old credentials and retire the legacy component.

If old and new components overlap during transition, separate identities and permissions. Never leave both holding production write access longer than needed.

## 21. Component Governance Schema

Inventories benefit from machine-readable schemas supporting policies, audits, and lifecycle queries.

Example YAML:

```yaml
apiVersion: security.example.internal/v1
kind: PipelineComponent
metadata:
  componentId: comp-0184
  name: artifact-publisher
  type: reusable-workflow
spec:
  source:
    registry: scm.example.internal/platform/pipeline-library
    revision: "<FULL_COMMIT_SHA>"
    digest: "sha256:<APPROVED_DIGEST>"
    publisher: platform-security
  ownership:
    owner: team-platform
    reviewers:
      - team-security
  consumers:
    repositories:
      - repo-184
  permissions:
    ciToken:
      contents: read
      packages: write
    identity:
      audience: artifact-registry
      subject: "<PROTECTED_WORKFLOW_SUBJECT>"
  lifecycle:
    state: ACTIVE
    approvedAt: "<UTC_TIMESTAMP>"
    reviewAt: "<UTC_TIMESTAMP>"
    retirementPlan: "change-REQ-1842"
```

This structure is illustrative, not a formal schema. Define types, enums, identity references, timestamps, digest formats, and authoritative sources. Never embed secret values. Reconcile inventory permission records against live control-plane effective permissions; inventory files alone do not prove actual rights.

## 22. Privilege Modification Request Example

Privilege modification requests should state before/after permissions and verification tests:

```text
Change ID: REQ-1842
Component: artifact-publisher@<APPROVED_REVISION>
Principal: workload:release-pipeline
Resource: registry/project/payments
Action before: packages:read
Action requested: packages:write
Reason: publish the verified release digest
Scope: protected main workflow, release job only
Duration: short-lived identity per job
Approver: platform owner + security reviewer
Positive test: approved release can publish the requested digest
Negative test: pull request workflow and other repositories are denied
Rollback: revoke new grant and restore read-only policy
```

This illustrates request content; approvals must reside in change authorities. Never grant org-wide write permissions when write access is needed only for one repository/package namespace.

## 23. Example Policy Check for Component Privileges

Pseudocode illustrating whether a component action is allowed:

```python
def allow_component_action(component, request, policy):
    return all([
        component.state == "ACTIVE",
        component.digest in policy.approved_component_digests,
        request.repository_id in component.allowed_consumers,
        request.workflow_revision in policy.allowed_workflows,
        request.action in component.allowed_actions,
        request.resource in component.allowed_resources,
        request.identity.subject == component.expected_subject,
        request.identity.audience == component.expected_audience,
    ])
```

This is pseudocode. State, digest, consumers, workflow revisions, and identity claims must come from authoritative sources and independent verifiers rather than workflow-supplied values. Reject new requests when state is RETIRING, SUSPENDED, REVOKED, or RETIRED.

## 24. Integrating Procedures with GitHub Actions

In GitHub Actions, governed components include action references, reusable workflows, environments, repository permissions, GitHub Apps, self-hosted runners, and secrets.

- Enforce action/reusable workflow allowlists pinned by reviewed commit SHAs.
- Host reusable workflows in protected repositories; track callers/consumers and versions.
- Scope `GITHUB_TOKEN` permissions at workflow/job levels.
- Monitor app installations, repository access, runner groups, and environment reviewers.
- Use CODEOWNERS/rulesets for workflows, policies, and inventories.
- Bind approvals to change requests and diffs; audit admin bypasses.
- Upon retirement, remove workflow references, app access, runner registrations, and secret scopes; check for lingering webhooks/tokens.

Removing an action reference alone does not strip all permissions. GitHub App installations, deploy keys, runner groups, and cloud trust policies can persist independently of workflow files.

## 25. Integrating Procedures with GitLab CI and Jenkins

GitLab CI:

- Track include/component references, CI templates, runners, project/group variables, and job-token allowlists.
- Protect branches/tags hosting shared templates and require owner reviews.
- Verify runner tags/protected flags and project scopes before enabling consumers.
- On privilege edits, inspect group inheritance, protected variables, environments, and downstream pipelines.
- On retirement, remove includes/triggers, runner assignments, tokens, and integrations; check child pipelines/consumers.

Jenkins:

- Govern plugins, shared libraries, agent templates, and credential bindings via inventory.
- Review plugin publishers, versions, dependencies, script approvals, and controller permissions.
- Separate Install/Upgrade Plugin, Configure, Manage Credentials, and Script Approval rights.
- On privilege edits, check folder/job roles, agent service accounts, and credential scopes.
- On retirement, remove plugin/library references, revoke credentials, delete agents/templates, and check dependent jobs.

Features and audit specifics vary by version/tier. Verify effective permissions on live instances via tests rather than inferring from role names or YAML alone.

## 26. Pre- and Post-Change Testing

Every request requires tests matching the change type.

| Scenario | Expected Outcome |
|---|---|
| Component from untrusted publisher | Intake rejected |
| Digest differs from approved version | Not installed or blocked from running |
| Action requests out-of-scope permissions | Policy denies |
| PR/fork invokes workflow holding production secrets | Secrets/identities withheld |
| Unlisted consumer invokes reusable workflow | Request rejected |
| Runner image digest changes unapproved | Runner excluded from trusted pool |
| New component transmits data to disallowed endpoint | Egress blocked and alerted |
| Write permission granted to approved release job | Positive test passes in scope |
| Different job attempts to reuse same identity | Negative test denies |
| Old tokens post-privilege change | Tokens/sessions revoked or verified expired |
| Component in RETIRING/REVOKED state | New requests rejected |
| Plugin removed yet indirect consumers remain | Retirement incomplete |
| Cache holds outputs from old component | Unused unless integrity/trust verified |
| Audit source disconnected | Telemetry alert emitted |

Post-change, test both valid and denied paths. A passing positive test does not prove privileges are bounded; negative tests must confirm out-of-scope actors/resources are blocked.

## 27. Lifecycle Auditing and Evidence

Retain these events:

- Requests, business/technical rationale, and owners.
- Component ID, type, source, version, digest, publisher, and dependency inventory.
- Risk assessments, review findings, test outcomes, and approval events.
- Before/after permissions, principals, resources, policy versions, and effective times.
- Pilot/rollout scopes, consumers, workflow revisions, and runner identities.
- Secret/identity issuances, accesses, rotations, and revocation references.
- Retirement plans, consumer migrations, cleanup outcomes, and residual access checks.
- Artifact/cache dispositions and retention decisions.
- Related exceptions/incidents and final outcomes.

Audit records require correlation IDs and reliable timestamps. Ship logs outside runners/repositories so components cannot erase evidence by tampering locally. Never store secret values, tokens, or private keys in evidence.

## 28. Periodic Monitoring and Drift Detection

Once a component reaches ACTIVE, continuously monitor:

- Unapproved version/digest changes.
- Material changes to publishers, maintainers, or registries.
- Newly disclosed vulnerabilities, licenses, or advisories.
- Consumers expanding beyond allowlists.
- Expanding permissions, secret scopes, OIDC trust, or network access.
- Drift in runner images/plugins/toolchains from baselines.
- Deprecation or end-of-support announcements.
- Active status of owners and validity of review dates.
- RETIRING components still receiving requests or holding credentials.

Drift alerts must generate tickets/alerts with owners and severities. For source or privilege changes risking compromise, suspend components, quarantine runners, or revoke credentials per incident policy. Never auto-update inventories simply because control planes changed.

## 29. Responding to Component Incidents

When a publisher is compromised, a package turns malicious, a plugin reveals a critical flaw, or credentials are abused:

1. Identify component ID, version/digest, consumers, and effective permissions.
2. Suspend or block affected versions at registries/policy engines.
3. Revoke related tokens, signing grants, OIDC trusts, or credentials.
4. Isolate runners/jobs running the component while preserving needed evidence.
5. Trace runs that consumed the version/digest and resulting artifacts.
6. Verify provenance, SBOMs, signatures, and deployment histories of affected artifacts.
7. Quarantine/rebuild/replace artifacts per risk assessment.
8. Notify owners/consumers and guide migration to safe versions.
9. Record timeline, audit evidence, and recovery decisions.
10. Add tests, detections, and update intake criteria to prevent recurrence.

Never bump a version and declare the incident closed. Trace affected credentials/sessions and artifacts, inspect downstream consumers, and revoke residual privileges.

## 30. Component Governance Metrics

Metrics assessing process quality:

- Percentage of components with owners, sources, versions/digests, and consumer inventories.
- Percentage of components with verified provenance/signatures.
- Percentage of components with reviewed permission scopes.
- Count of piloted components and rejection rate post-assessment.
- Lead time from request to approval/activation.
- Percentage of permission changes with before/after evidence and negative tests.
- Count of deprecated/unsupported or unowned components.
- Count of credentials/integrations surviving retirement.
- Percentage of retirements passing residual access checks.
- Count of out-of-allowlist consumers blocked.
- Incidents/drift counts by publisher, component type, and runner pool.
- Time from compromise detection to suspend/revoke.

Never speed up intake by skipping source verification or security reviews. Optimize through solid inventories, clear schemas, automated tests, and risk-tiered approvals.

## 31. Common Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Recording names without digests | Cannot tell exact code executed | Pin revisions/digests and store provenance |
| Using mutable tags like `latest` | Content can change unreviewed | Pin immutable versions and monitor drift |
| Installing plugins into controllers pre-review | Expands control-plane rights | Intake and sandbox-test first |
| Granting org-wide permissions for one job | Large blast radius | Scope by repo/job/resource |
| Ignoring transitive dependencies | Dynamically loaded code evades review | Inventory and scan dependency graphs |
| Changing permissions only in YAML | Old IAM/tokens still work | Revoke at authority and test effective access |
| Removing references while keeping tokens | Offboarded components keep access | Revoke credentials/sessions and check audits |
| Checking only direct consumers | Misses shared workflows/indirect triggers | Combine code search, control planes, and usage logs |
| Deleting artifacts without retention checks | Loses evidence or breaks releases | Classify artifacts and retain needed evidence |
| Copying old permissions to replacement components | Successor gets over-privileged | Review capabilities and grant fresh least privilege |
| Missing owners or review dates | Legacy components linger unmanaged | Mandatory owners and periodic reviews |

## 32. Onboarding, Privilege Modification, and Offboarding Checklist

- [ ] Component classified with a unique component ID.
- [ ] Request specifies purpose, owner, consumers, and usage scope.
- [ ] Publisher, source, version, digest, and signatures/provenance verified.
- [ ] Transitive dependencies, install hooks, and dynamic downloads evaluated.
- [ ] Effective permissions, secrets, identities, networks, and resources mapped.
- [ ] Risk review and approvals align with blast radius.
- [ ] Pilot/sandbox includes positive and negative tests.
- [ ] Inventory/allowlists updated upon activation.
- [ ] Every permission edit includes before/after diffs, owner, approver, and rollback.
- [ ] Old tokens/sessions/secrets revoked when privileges change.
- [ ] Retirement includes consumer inventory, migration, and end date.
- [ ] Credentials, OIDC trusts, roles, webhooks, runners, and integrations revoked.
- [ ] Caches/artifacts/reports handled per integrity and retention policies.
- [ ] Residual access checks run across CI, IAM, registries, secret managers, and networks.
- [ ] Audit evidence stored outside component/runner control.
- [ ] Drift, vulnerabilities, deprecations, and owner reviews monitored periodically.

## 33. Self-Assessment Questions

1. From which publisher/registry does a new component originate, and which digest is approved?
2. Which source, secrets, tokens, filesystems, or networks can it access at runtime?
3. Are effective permissions checked at both the CI control plane and target systems?
4. Who are the owner, reviewers, and approvers for high-privilege components?
5. Does the component pull uninventoried dependencies or dynamic code?
6. When modifying privileges, does the system check legacy tokens/sessions and inherited rights?
7. Do negative tests confirm out-of-scope consumers are denied?
8. During offboarding, how do you uncover indirect consumers and scheduled jobs still referencing the component?
9. Which credentials, OIDC trusts, runner registrations, and webhooks must be revoked?
10. How do you prove zero residual access remains while legacy artifacts/caches are handled properly?

Component onboarding, privilege modification, and offboarding procedures govern the full lifecycle of every link in CI/CD. When origins are verified, permissions are tightly scoped, changes undergo approval and testing, and retirements revoke credentials alongside residual access checks, organizations can evolve pipelines while preserving trust boundaries, traceability, and release artifact integrity.
