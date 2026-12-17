# Access Control for Package Upload, Download, Replacement, and Deletion

Artifact registries store packages, container images, build outputs, and components consumed or released by pipelines. A registry often sits between multiple stages: build jobs download dependencies, packaging jobs upload artifacts, scanners read packages, release jobs publish new versions, and deploy jobs download the exact approved artifact. Consequently, registry access permissions directly affect build integrity and control over software entering deployment environments.

An overly broad write or delete token can allow an untrusted job to replace packages, push forged images, delete released versions, or disrupt other teams' operations. Conversely, if all jobs share a single credential, it becomes difficult to determine which job genuinely needs which permissions and hard to revoke a compromised credential without breaking the entire pipeline.

Access control must be designed by **identity, action, scope, and context**. Download, upload, replace, delete, promote, and administer are distinct actions. Each principal should receive only the permissions needed on the specific project, repository, namespace, or package; credentials should be short-lived and scoped per job. Released versions must be protected against overwriting, while replacement or deletion operations require proper controls, approvals, and auditing.

This lesson guides the design of artifact registry permissions in CI/CD pipelines—from principal and scope models to policies for upload/download, replacement, deletion, promotion, retention, and incident response.

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish among read, download, upload, replace, delete, promote, and registry administration permissions.
- Identify principals such as users, service accounts, bots, runners, or workload identities.
- Design RBAC/ABAC scoped by project, repository, namespace, package, and environment.
- Separate credentials across build writers, scanner readers, release publishers, deploy readers, and registry administrators.
- Restrict upload permissions by workflow, branch/ref, artifact type, and verified build origin.
- Protect released versions from overwriting and control tag or manifest replacement.
- Restrict deletion permissions, apply retention/quarantine policies, and ensure recoverability.
- Record audit logs for all sensitive operations and test policies before broad rollout.

## 1. Understanding Actions on an Artifact Registry

### Registry Permissions Are Not a Single Permission

Some registries offer composite roles such as reader, writer, or administrator. When designing pipelines, however, you must understand exactly which actions each role grants. A principal might need to read metadata without downloading contents; a job might need to upload new packages without replacing existing ones.

| Action | Meaning | Risk If Overly Permissive |
|---|---|---|
| Discover/list | List projects, repositories, packages, or tags | Exposes internal package names, project structure, and metadata |
| Read metadata | View versions, manifests, digests, labels, or status | Exposes release information or inventory |
| Download/pull | Download packages, images, or artifacts | Introduces unauthorized content into builds or deployments |
| Upload/push | Create new packages, versions, manifests, or images | Introduces unapproved artifacts into the registry |
| Replace/overwrite | Replace existing content under the same coordinates or tag | Breaks release integrity and reproducibility |
| Delete/unpublish | Delete packages, versions, tags, or manifests | Breaks builds, rollbacks, or dependent deployments |
| Promote/copy | Move artifacts across repositories or environments | Moves unvetted artifacts onto release channels |
| Configure | Modify policies, retention, access controls, or repository settings | Weakens all security boundaries |
| Administer | Manage the registry, principals, tokens, and platform settings | Full takeover of the entire artifact store |

Never assume a role named "writer" allows creation only. On some platforms, write permissions implicitly include overwrite or delete. Read the registry's permission matrix, verify actual API behavior, and test with restricted principals before production use.

### Separating Metadata Permissions from Content Permissions

A scanner may only need to read manifests, metadata, or digests to build an inventory. Some tools must download layers/packages to scan their contents. These two needs may require different permissions.

Grant least privilege by task:

- Allow package listing only if inventorying is required.
- Grant metadata-only read if content download is unnecessary.
- Allow pulls only on the specific repository/package when a scanner needs to fetch files.
- Do not grant push permissions to a scanner merely because it needs to upload scan results; store results in a separate repository or system with restricted write access.

## 2. Defining Principals and Permission Scopes

### Types of Principals in a Pipeline

| Principal | Typical Need | Recommended Permissions |
|---|---|---|
| Developer | Download dependencies, read packages, inspect metadata | Read/pull on required namespaces |
| Pull request job | Download public dependencies or allowed packages | Read-only; no release credentials |
| Build job | Read dependencies and upload temporary build artifacts | Read on dependencies; write to dedicated build repository |
| Scanner job | Read artifacts and write scan results | Read artifacts; write to security-results if needed |
| Release job | Publish approved packages/images | Write to specific release namespace |
| Deploy job | Download released artifacts | Read-only on deployed repository/version |
| Cleanup service | Delete expired caches or temporary artifacts | Delete within managed namespaces per retention policy |
| Registry administrator | Manage principals, policies, repositories, and audits | Admin via separate privileged workflow |

Never share a single service account across all jobs. If a build job can delete release packages, a scanner can publish images, and a deploy job can replace manifests, a single leaked credential creates far greater blast radius than the task requires.

### Multi-Layer Scoping

Scopes should be narrowed in the following order:

1. **Registry/tenant:** storage platform or organization.
2. **Project/team:** team owning the packages.
3. **Repository/namespace:** package or image area.
4. **Package/artifact:** specific package or image name.
5. **Version/tag/digest:** specific version or content if supported by the platform.
6. **Action:** pull, push, overwrite, delete, promote, or administer.
7. **Context:** source repository, workflow, branch/ref, environment, audience, and lifetime.

Not every registry supports scoping down to individual versions or actions. If the finest scope is the repository, split repositories by trust tier or environment to establish equivalent boundaries.

### RBAC and ABAC

RBAC assigns roles to principals—such as reader or publisher on a repository. ABAC adds attribute-based conditions such as source repository, branch, workflow identity, environment, artifact type, or timestamp.

Example policy logic:

```text
ALLOW pull
  WHEN principal.type == "ci-workload"
   AND principal.repository == "org/service-a"
   AND resource.repository IN ["dependencies/runtime", "release/service-a"]
   AND token.audience == "artifact-registry"

ALLOW push
  WHEN principal.workflow == "release"
   AND principal.ref is protected
   AND resource.repository == "release/service-a"
   AND artifact.provenance is verified

DENY delete
  FOR all ordinary CI workloads
```

This illustrates policy intent, not a specific vendor's policy syntax. When implementing, map conditions to claims and policies supported by your registry. If the registry cannot verify workflow/ref, enforce controls in a broker or publishing service that verifies identity before issuing write credentials.

### Deny by Default and Handling Inherited Permissions

Start from deny-by-default. Grant explicit permissions per principal and scope. Check inherited roles from the organization, project, group, or repository levels, because a broad parent permission can nullify child-level restrictions.

- Inspect both direct and inherited permissions.
- Avoid registry-wide wildcards.
- Do not allow every repository in the organization to publish to release namespaces.
- Revoke stale group memberships and unused tokens.
- Assign owners to every repository and policy.
- Periodically review inactive or high-privilege principals.

## 3. Separating Identities and Credentials by Role

### Prefer Short-Lived Workload Identities

If the platform supports OIDC federation or workload identity mechanisms, use them to issue short-lived tokens to jobs. Tokens should be bound to issuer, audience, subject, and claims covering repository/workflow/ref/environment.

Avoid storing long-lived registry credentials in shared repository secrets whenever federation is available. If static tokens must be used:

- Store them in a controlled secret manager or secret store.
- Restrict scope and expiration.
- Never share the same token across multiple repositories or trust tiers.
- Rotate and revoke on a schedule or during incidents.
- Never print tokens, Authorization headers, or credential files in logs.
- Never pass tokens through artifacts, caches, or workspaces.

### Per-Job Credential Separation

A sound separation model:

- Build job: pull dependencies, push artifacts to a dedicated build repository.
- Scan job: pull artifacts by digest, push reports to a results repository.
- Release job: read scanned artifacts, push to the release namespace.
- Deploy job: pull approved digests, no push/delete rights.
- Cleanup job: delete only caches or temporary versions per retention policy.
- Admin job: modify policies or manage principals through a dedicated administrative pipeline.

If the registry only offers broadly scoped tokens, consider isolating repositories or using a publishing broker to constrain actions.

### Never Issue Release Credentials to Untrusted Pull Requests

Workflows triggered by forks or unreviewed branches can execute arbitrary code. Never grant such jobs push, overwrite, delete tokens, or access to release namespaces. Even when a workflow only intends to run tests, build scripts or dependency installs can read any credential exposed in the process environment.

Issue credentials only after verifying execution origin and approvals, as close to actual use as possible. Never expose release tokens in a shared job prior to branch checks or conditions controllable by untrusted code.

## 4. Download (Pull) Permissions

### Read-Only Scoped to Required Repositories

Jobs downloading dependencies or artifacts need read permissions only. Scope should cover only the packages the workflow genuinely uses.

- Pull dependencies from approved repositories.
- Download artifacts by specific digest or version.
- Read metadata needed for signature/provenance verification.
- Grant no push, overwrite, delete, or admin permissions.
- Avoid listing the entire registry if only a specific package is needed.

For deploy jobs, pull access should be restricted to the release repository and approved artifact digests. If the registry lacks digest-level scoping, use separate repositories/projects and verify the digest after downloading.

### Verifying Origin and Integrity After Download

Read permissions only govern who can download—they do not prove content safety. Consumers must:

- Verify package coordinates and registry source.
- Check digest/checksum against trusted metadata.
- Verify signatures or attestations against trust policy.
- Verify provenance linking the artifact to source revision and builder.
- Ensure versions/tags were not modified outside policy.
- Record the exact digest ingested into the build or deployment.

Never rely solely on tags like `stable` or `latest`. For released artifacts, use immutable digests so jobs fetch the exact verified content.

### Restricting Downloads and Sensitive Data

Some internal packages may contain source code, models, configuration, or data that not every repository should access. Grant access by team/project and purpose. Never distribute a single org-wide reader credential to all runners when packages have different access classifications.

## 5. Upload (Push) Permissions

### Only Trusted-Origin Jobs May Publish

Uploading creates an object that downstream jobs can consume. Therefore, push permissions must be bound to controlled build/release workflows:

- The source workflow has been reviewed and protected.
- The ref/branch or tag complies with policy.
- The artifact was built on a runner matching the trust tier.
- Required scans and security gates have passed.
- Provenance identifies the builder, source revision, and critical parameters.
- Package name, version, and destination repository are on an allowlist.
- The digest is recorded prior to publishing or promoting.

Never allow a test job from a pull request to push into a repository trusted by deploy jobs. Use a dedicated experimental namespace with restricted read/write permissions.

### Separating Temporary Artifact Uploads from Release Packages

An organization might structure namespaces as follows:

| Repository/Namespace | Who Can Write | Who Can Read | Purpose |
|---|---|---|---|
| build-temp/service-a | Service A build job | Scanners, release pipeline | Intermediate artifacts with short retention |
| security-results/service-a | Scanner job | Security team, release gate | Scan reports and metadata |
| release/service-a | Approved release job | Deploy jobs, authorized consumers | Released packages/images |
| cache/service-a | Cache publisher per trust tier | Build jobs in same trust tier | Reusable cache, never a release source |

Repository names are illustrative. What matters is enforcing permission boundaries via registry policy rather than relying solely on naming conventions.

### Verifying Artifacts Before Granting Push

A push job should verify:

- Package/version follows conventions and does not collide with an existing release.
- Artifact digest is computed and stored.
- SBOM/provenance/signatures are generated or attached.
- Scan results and approvals bind to the exact same digest.
- Destination repository does not belong to another project's namespace.
- Token permits pushing only to the designated scope.

If the registry supports quarantine or staging repositories, upload there first and promote after verification. Otherwise, use a temporary repository with restricted reader scope and allow only the release service to publish into the official repository.

## 6. Controlling Package Replacement or Overwriting

### Release Versions Should Be Immutable

Replacing an existing package under the same version or tag breaks reproducibility. Two consumers fetching the same coordinates at different times may receive different content. This undermines builds, rollbacks, SBOMs, signatures, and incident investigations.

For releases:

- Disable overwrite/replace if supported by the registry.
- Each release version may be created only once.
- Record the digest immediately upon publish.
- Use the digest as the deployment identifier.
- If a package fix is required, publish a new version following versioning rules.
- Protect release tags from being moved or deleted.
- Verify that copy/promote does not alter the content digest.

### Distinguishing Version, Tag, and Manifest

Some ecosystems allow multiple tags to point to the same image digest; tags can be updated without changing image content. Package versions in other registries may be locked immutable or allowed to be republished depending on policy. Therefore, distinguish:

- **Version/package coordinate:** name and version used by package managers for resolution.
- **Tag/alias:** label that can point to a different digest or manifest.
- **Manifest:** description of artifact contents or layer set.
- **Digest:** hash-based content identifier.
- **Signature/attestation:** evidence regarding the signer or artifact creation process.

If mutable tags are used for experimental channels, restrict who can update them and audit every move. Production channels should reference immutable digests.

### Exception Replacement Workflow

If replacement is unavoidable due to an accidental publish or incident:

1. Identify the package/version/tag and current digest.
2. Identify consumers, deployments, and workflows that used that digest.
3. Open an incident/change record and assign an owner.
4. Evaluate whether publishing a new version can replace overwriting.
5. If overwrite is mandatory, require independent approval and temporary elevated access.
6. Preserve the old artifact, old digest, reason, and evidence before replacing.
7. Execute the operation via a dedicated principal, not a general build token.
8. Record the new digest and regenerate signatures/provenance/SBOM if content changed.
9. Notify consumers and check caches that may still hold old content.
10. Revoke temporary permissions and verify audit logs.

Never silently replace a signed artifact. Old signatures no longer attest to new content once the digest changes.

## 7. Restricting Deletion and Managing Lifecycle

### Deletion Is a Privileged Action

Deleting packages/versions can break reproducible builds, rollbacks, active deployments, or incident investigations. Therefore:

- Routine CI build/release jobs do not need delete rights.
- Deploy jobs have no delete permissions.
- Developers may request deletion but should not arbitrarily delete releases themselves.
- Cleanup services delete only within temporary namespaces according to retention policy.
- Release packages require approval or a separate administrative process.
- Registry administrators should not use admin accounts for daily operations.

If the registry allows deleting a tag while retaining the manifest, or deleting a version while retaining blobs, understand the exact behavior and impact. Delete semantics vary across products.

### Using Retention Instead of Manual Deletion

For caches and temporary artifacts, define retention policies by data class:

- Caches have short lifetimes and can be regenerated.
- Temporary build artifacts are kept long enough for scanning, release, and investigation.
- Security reports are retained per audit requirements.
- Release artifacts are retained per rollback and support policies.
- Artifacts linked to incidents or legal holds are exempt from automatic cleanup.

Retention jobs should run under a separate principal with scoped namespace and delete actions. Policy configurations must be reviewed and audited; never allow arbitrary pipelines to alter retention rules.

### Quarantine Before Deletion

When a package is suspected or no longer permitted for use:

- Block downloads or mark it as quarantined.
- Preserve digest, metadata, provenance, scan results, and audit logs.
- Identify dependent consumers and artifacts.
- Notify owners and the security team.
- Delete via formal process once investigation/retention needs expire.
- Maintain recoverability in case of accidental deletion.

Quarantine prevents usage during investigation while preserving evidence. If the registry lacks a quarantine feature, apply a deny policy or proxy block by package/version/digest.

### Protecting Artifacts That Must Be Retained

Release artifacts may be required for rollbacks or reproducibility. Use retention locks, immutable repositories, object locks, or protected backups if supported by the platform. Audit who has permissions to break retention locks or delete backups; those rights must sit outside routine pipeline credentials.

## 8. Promoting Artifacts Across Stages

### Promoting Exact Verified Content

A secure workflow typically separates uploading from releasing:

1. The build job pushes the artifact to a temporary repository.
2. The scanner reads the artifact by digest.
3. Security gates verify scan results, signatures, provenance, and policy.
4. An approver or policy engine authorizes promotion.
5. The release service copies/promotes the exact digest to the release repository.
6. The deploy job pulls exclusively from the release repository.

Promotion must preserve the digest. If the registry converts manifests, recompresses layers, or generates a new artifact, verify the resulting digest and generate appropriate provenance for the destination object.

### Separating Promote Permissions from Push Permissions

Never allow a build job to self-promote an artifact into a release namespace simply because the build succeeded. Build jobs produce candidates; a release principal holds promote rights after gates pass. Deploy principals only read promoted artifacts.

If the registry lacks a distinct promote permission, use an intermediary service or pipeline that can read candidates and write releases. Credentials for that service are issued only to an approved step.

### Never Using Mutable Tags as Proof of Promotion

Record source and destination digests, repositories, timestamps, principals, and approvals. If a tag is updated to point to a new digest, verify that consumers pull the exact promoted digest. Release records must link source commit, build run, scan results, provenance, and deployment.

## 9. Auditing and Monitoring Registry Permissions

### Recording Sensitive Operations

Audit logs should capture at minimum:

- Principal and identity type.
- Action: list, read, pull, push, replace, delete, promote, or configure.
- Resource: registry, project, repository, package, version/tag/digest.
- Outcome: allowed/denied, success/failure.
- Timestamp and request/correlation ID.
- Source IP/network or workload context if provided by the platform.
- Repository, workflow, ref, run ID, and environment claims if available.
- Before/after digests for replacement or promotion operations.
- Approval/change ticket for privileged operations.

Never log tokens, passwords, or secret contents into audit logs. Protect logs from alteration or deletion by principals with package push permissions.

### Detecting Anomalous Behavior

Alert when:

- A pull request job attempts to push or delete.
- A build job accesses an out-of-scope release repository.
- A principal downloads packages from unrelated namespaces.
- A release version is overwritten or a tag is moved outside normal workflow.
- Bulk deletions or retention policy changes occur.
- A token is used from an unexpected workflow, ref, or network.
- A new principal gains admin or wildcard permissions.
- A deployed artifact digest differs from scan/approval records.
- A credential continues operating after job completion or expiration.

Monitor denied events as well: denied attempts can reveal misconfigured workflows or out-of-scope access attempts.

### Periodic Permission Reviews

On a regular schedule, review:

- Principals lacking owners or belonging to deleted workflows.
- Legacy static tokens and long-lived credentials.
- Overly broad inherited roles.
- Repositories lacking owners.
- Unjustified delete/overwrite/admin permissions.
- Service accounts shared across multiple repositories.
- Expired exceptions that have not been revoked.

Every permission needs an owner, justification, and review date. When teams or pipelines change, update policies rather than leaving old permissions indefinitely.

## 10. Example Permission Design for a Build and Release Flow

Suppose Service A has a dependency repository, build artifacts, and release images. A principal model can look like:

| Principal | Dependency Repo | Build-Temp | Release Repo | Security-Results | Delete Rights |
|---|---|---|---|---|---|
| PR workflow | Pull | No push, or push to isolated sandbox | No | No | No |
| Trusted build | Pull | Push | No | No | No |
| Scanner | Pull | Pull | No | Push reports | No |
| Release workflow | Pull | Pull | Push/promote, no overwrite | Read reports | No |
| Deploy workflow | None or minimal pull | No | Pull | Read status if needed | No |
| Cleanup service | No | Delete per retention | No | Per separate retention | Managed scope only |
| Registry admin | Task-scoped | Task-scoped | Task-scoped | Task-scoped | Admin via privileged workflow |

Reference flow:

```mermaid
flowchart LR
    PR["PR job<br/>read-only"] --> DEP["Dependency registry"]
    BUILD["Trusted build<br/>build-temp writer"] --> TEMP["Build-temp repository"]
    TEMP --> SCAN["Scanner<br/>read-only"]
    SCAN --> RESULT["Security results"]
    RESULT --> GATE{"Release gate"}
    GATE -->|Pass + approval| REL["Release publisher"]
    REL --> RELEASE["Immutable release repository"]
    RELEASE --> DEPLOY["Deploy job<br/>read-only"]
    CLEAN["Cleanup service"] --> TEMP
```

Principals are distinct identities. Never share the build-temp writer token with scanners or deploy jobs. The cleanup service holds delete permissions only in the temporary repository and must obey retention rules.

Descriptive policy example:

```yaml
principals:
  trusted-build:
    allow:
      - action: pull
        scope: dependency/service-a/*
      - action: push
        scope: build-temp/service-a/*
    deny:
      - action: overwrite
      - action: delete
      - action: administer

  release-publisher:
    require:
      workflow: protected-release
      approval: release-gate
      provenance: verified
    allow:
      - action: promote
        scope: build-temp/service-a/*
      - action: push
        scope: release/service-a/*
    deny:
      - action: delete
```

This illustrative policy expresses intent. Translate it into actual syntax and enforcement mechanisms of your registry or publishing broker. Verify that push permission does not implicitly include overwrite; if it does, enforce immutable repositories or additional control layers.

## 11. Testing Upload, Download, Replace, and Delete Permissions

Test using test principals and staging repositories—never real release artifacts. Every operation must verify both allow paths and deny paths.

| Test Scenario | Expected Outcome |
|---|---|
| PR job pulls approved dependency | Allowed |
| PR job pushes to release repository | Denied |
| Trusted build pushes to its own service's build-temp | Allowed |
| Trusted build pushes to another service's repository | Denied |
| Trusted build overwrites an existing version | Denied |
| Scanner pulls artifact by digest | Allowed |
| Scanner pushes image to release repository | Denied |
| Deploy job pulls approved release digest | Allowed |
| Deploy job pushes, replaces, or deletes a package | Denied |
| Release publisher promotes without scan/approval | Denied |
| Release publisher promotes exact digest after gate | Allowed |
| Cleanup service deletes expired cache within scope | Allowed and audited |
| Cleanup service deletes a release artifact | Denied |
| Developer changes retention or grants admin rights | Denied without role/approval |
| Expired token or wrong audience | Denied |
| Principal uses token from invalid workflow/ref | Denied |
| Production tag moved outside workflow | Alert or policy block |
| Deployed digest differs from scanned digest | Deploy gate rejects |
| Revoked principal continues calling registry | Denied |

### Acceptance Criteria

- Each job has a distinct principal or an identity with distinct equivalent scope.
- Download/pull does not implicitly grant upload, replace, delete, or admin.
- Upload is restricted to designated namespaces.
- Release versions are immutable or overwrites are independently controlled.
- Delete is absent from routine pipeline credentials.
- Promotion requires provenance, scans, and approvals per policy.
- Tokens have expiration, audience, and least-privilege scope.
- Audit logs record principal, action, resource, and outcome.
- Allow/deny tests cover both valid and out-of-scope actions.
- Procedures exist for credential revocation, quarantine, and artifact recovery.

## 12. Responding When Credentials or Artifacts Are Abused

When unauthorized push, overwrite, or deletion is detected:

1. Revoke tokens/sessions or workload identities of involved principals.
2. Block new requests from compromised workflows/runners.
3. Identify affected repositories, packages, versions, tags, and digests.
4. Compare audit logs against release records and provenance.
5. Identify consumers that downloaded or deployed affected artifacts.
6. Quarantine suspicious packages/tags/digests to prevent further use.
7. Restore artifacts from backups or rebuild from verified sources and dependencies.
8. Regenerate signatures, provenance, and SBOMs for new artifacts.
9. Check consumer caches and enforce digest verification before resuming.
10. Rotate related credentials and review inherited permissions.
11. Determine root cause: overly broad token, untrusted workflow, misconfigured policy, or compromised registry.
12. Update policies, add regression tests, and preserve investigative evidence.

If an artifact has already been deployed, inspect running environments and decide on rollback or redeployment per incident procedures. Deleting a package from the registry does not automatically revoke already-downloaded or running copies.

## 13. Registry Permission Review Checklist

- [ ] Enumerated list/read/pull/push/replace/delete/promote/configure/administer actions.
- [ ] Verified actual meaning of each role on the registry in use.
- [ ] Separated principals across developers, PR, build, scan, release, deploy, cleanup, and admin.
- [ ] Scoped permissions by project/repository/namespace/package and context where supported.
- [ ] Applied deny-by-default policies; reviewed inherited permissions and wildcards.
- [ ] Ensured PR jobs hold no release credentials or push/delete permissions.
- [ ] Restricted build jobs to push only into service-specific temporary repositories.
- [ ] Restricted scanners and deploy jobs to required read permissions only.
- [ ] Ensured release publishers act only after security gates and approvals.
- [ ] Protected release versions from overwriting; governed mutable tags separately.
- [ ] Restricted delete to cleanup services or admins per retention policy.
- [ ] Promoted artifacts by digest with provenance preserving content.
- [ ] Enforced token scoping, audience, expiration, and revocation procedures.
- [ ] Verified audit logs record principal, action, resource, result, and related digest.
- [ ] Configured alerts for overwrites, deletes, new admin privileges, and out-of-scope access.
- [ ] Tested allow/deny behaviors on staging repositories.
- [ ] Established quarantine, recovery, rebuild, and incident response procedures.

Access control over package upload, download, replacement, and deletion is an integral part of the CI/CD trust chain. When each job operates under its own identity, permissions are scoped by action and repository, release artifacts cannot be arbitrarily overwritten, and deletion is governed by retention and auditing, the registry becomes an auditable control point. Artifacts should only be consumed or deployed by verified digest, with consumer permissions sufficient to read the exact content without being able to alter release sources.
