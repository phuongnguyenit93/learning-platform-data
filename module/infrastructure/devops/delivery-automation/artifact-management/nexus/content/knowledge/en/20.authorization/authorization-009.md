# Separating Release Publishing from Deletion or Data Overwriting

## 1. Objectives and Scope

In Sonatype Nexus Repository, permission to publish artifacts and permission to modify or delete artifacts carry very different impacts. A CI publisher needs to push tested releases into a repository; that does not mean the pipeline should be allowed to delete components, alter already-released content, or administer repositories.

This lesson belongs to the **Authorization** chapter and focuses on **separating release publishing permissions from deletion or data overwriting**. It covers designing roles/privileges across the artifact lifecycle, configuring Hosted/Group repositories, deployment policies, format differences, CI service accounts, auditing, and controlled error remediation.

After this lesson, you will be able to:

1. Distinguish `add`, `edit`, `delete`, `read`, `browse`, and repository administration permissions.
2. Design publisher roles scoped strictly to publishing into assigned Hosted repositories.
3. Separate release publishing from delete/redeploy/overwrite and configuration administration.
4. Use deployment policies and format-specific controls to protect released artifacts.
5. Design a traceable staging → validation → promotion/release workflow.
6. Test positive and negative permissions using dedicated service accounts.
7. Audit and handle deletion or rollback requests without granting broad destructive permissions to CI.
8. Apply appropriate models for Maven, npm, Docker, PyPI, APT, Yum, NuGet, and Raw.

> **Guiding principle:** an account allowed to release a version is not automatically allowed to delete or alter that version after release. Destructive permissions must be restricted by role, repository, timing, and approval workflow.

## 2. Why Separate Publish from Delete/Overwrite?

A released artifact is an input to CI/CD, production deployments, SBOM/signature verification, audits, incident response, and rollbacks. If a single token holds both publish and delete/redeploy permissions, a compromised pipeline can alter content under the same version without cutting a new release, delete active production components, break dependency graphs, or destroy investigative evidence.

Separating permissions limits the impact of compromised credentials and clarifies accountability. Publishers complete the release job; destructive actions require an operator or a separate workflow with approval and auditing.

### 2.1. Classifying Operations

| Operation | Purpose | Impact | Appropriate Role |
|---|---|---|---|
| Read | Download assets | Does not modify repository | Consumer |
| Browse | View components/metadata | Does not modify repository | Developer/auditor |
| Add | Create new components/assets | Adds data | Publisher |
| Edit | Update allowed data/config | Can alter existing content | Scoped operator |
| Delete | Delete assets/components | Can break consumers/builds | Repository operator via approval |
| Redeploy/overwrite | Re-upload same version/tag/path | Risks altering released artifacts | Exception workflow only |
| Repository administration | Create/delete/edit recipes, members, blob stores/policies | Impacts many consumers | Nexus administrator/operator |

The exact meaning of `add`, `edit`, and `delete` privileges depends on format and API. Never assume privileges behave identically across Maven, Docker, Raw, npm, or PyPI. Check the privilege matrix and test on the exact repository/build.

### 2.2. Overview Permission Flow

~~~mermaid
flowchart TD
    A["CI builds artifact"] --> B["Test, scan, checksum, attest"]
    B --> C{"Release gate passed?"}
    C -->|No| D["Stop pipeline / keep in staging"]
    C -->|Yes| E["Publisher: add to release Hosted"]
    E --> F["Consumer: read via Group"]
    F --> G["Production uses release"]
    G --> H{"Deletion/change requested?"}
    H -->|No| I["Keep artifact immutable"]
    H -->|Yes| J["Ticket + owner + impact review"]
    J --> K["Independent operator approves/executes"]
    K --> L["Audit + verify consumers + rollback record"]
~~~

Publisher and operator are two distinct responsibilities. In small organizations, the same person may fill both roles per process, yet credentials and usage timing should still be separated.

## 3. Permission Model Under Least Privilege

### 3.1. Recommended Roles

| Role | Scope | Key Permissions | Do Not Grant |
|---|---|---|---|
| release-consumer | Read Group | Read/browse | Add/edit/delete |
| release-publisher-team-a | One Team A Hosted | Add; edit if format/workflow requires and verified | Delete, repository admin, access to other repos |
| release-approver | Release process | Approve promotion/exceptions | Default Nexus-wide admin |
| artifact-operator | Assigned repositories | Exceptional delete/redeploy after approval | Unrelated system admin |
| security-auditor | Needed metadata/audits | Read/browse/search/audit per entitlement | Publish/delete |
| nexus-admin | Entire instance | System config, realms, repositories, roles | Routine CI usage |

Role names are suggested conventions. Create roles matching real teams, environments, and repositories; do not share one publisher account across all pipelines.

### 3.2. Release Flow Model

~~~mermaid
flowchart TD
    A["Build artifact"] --> B["Test + scan + SBOM"]
    B --> C["Calculate digest/checksum"]
    C --> D["Release approval"]
    D --> E["CI release publisher"]
    E --> F["Hosted release repository"]
    F --> G["Read-only verification via Group"]
    G --> H["Record release manifest"]
    H --> I["Deploy by version/digest"]
    I --> J{"Need destructive change?"}
    J -->|No| K["Keep release immutable"]
    J -->|Yes| L["Ticket + independent operator"]
    L --> M["Audit + consumer verification"]
~~~

### 3.3. Hosted, Proxy, and Group

**Hosted** is typically the push/upload target for CI. It can be separated by maturity:

~~~text
maven-snapshots
maven-releases
npm-internal
docker-release
pypi-internal
~~~

Separating snapshots from releases allows distinct policies and permissions. Publishers may hold upload permissions for snapshots during development, while only release pipelines can `add` to release Hosted after gates pass.

**Proxy** caches artifacts from remotes. CI consumers normally need only `read`; do not grant cache edit/delete permissions to build jobs. Cache invalidation or remote URL updates are operational tasks.

**Group** consolidates Hosted/Proxy repositories so consumers read from a single URL:

~~~text
maven-public
  ├── maven-releases
  ├── maven-snapshots
  └── maven-central-proxy
~~~

Consumers only need `read`/`browse` on the Group. Publishers upload to specific Hosted repositories. Do not grant `add`/`delete` on the Group or all members when a pipeline only needs to release into one Hosted repository.

### 3.4. Staging and Release

| Zone | Repository | Who Writes? | Policy |
|---|---|---|---|
| Staging | Testing Hosted | CI build/test | Allows repeated publishes per convention |
| Release | Production Hosted | Approved release publisher | Disable redeploy/immutable tag/version where supported by format |

Promotion from staging to release must preserve digests/checksums, metadata, and provenance. Check format behavior and required privileges of your promotion API/tool. Do not allow CI to automatically delete release artifacts when promotion fails.

## 4. Privileges and Permission Scope

Repository-view privileges typically follow the pattern:

~~~text
nx-repository-view-<format>-<repository>-read
nx-repository-view-<format>-<repository>-browse
nx-repository-view-<format>-<repository>-add
nx-repository-view-<format>-<repository>-edit
nx-repository-view-<format>-<repository>-delete
~~~

Exact examples depend on format/repository. Create privileges from Administration → Security → Privileges and verify names/scopes on your instance.

### 4.1. Safe Mindset When Granting Permissions

- **Read/browse:** grant to consumers per required Group or repository.
- **Add:** grant to publishers to create new artifacts/components on Hosted.
- **Edit:** grant only when format upload/update operations genuinely require it; verify this permission does not expand destructive capabilities unexpectedly.
- **Delete:** do not grant to routine CI publishers. Reserve for operators with approval workflows.
- **Repository admin:** separate from artifact publishing permissions; unnecessary for Maven deploy or Docker push.

Do not assume removing `delete` alone guarantees immutability. If the format allows overwriting the same version/tag via `add`/`edit` or deployment policy still permits redeploy, enforce additional controls at the repository and CI levels.

### 4.2. Content Selectors

If a Hosted repository stores packages for multiple teams, use a Content Selector (when supported by format/edition) to scope privileges by repository/path/coordinate. For example, Team A publishers can only act on namespace:

~~~text
com/acme/team-a/**
~~~

Selectors must be attached to appropriate privileges. Test `add`/`edit`/`delete` separately; a selector designed for `read` does not automatically restrict write privileges. If layouts cannot be scoped safely, splitting Hosted repositories by team is easier to audit.

## 5. Repository Policies Protecting Immutable Releases

### 5.1. Disable Redeploy

Nexus provides deployment policies for several formats, typically including Allow redeploy and Disable redeploy. Some Docker configurations offer options allowing redeploy only for specific tags such as `latest`. Option names and enforcement vary by format/version. Check the UI/API of the repository in use rather than treating this as a global toggle with identical semantics across all formats.

### 5.2. Immutable Releases and Versioning

A release should have an immutable identifier:

| Format | Release Identifier |
|---|---|
| Maven | GAV (groupId, artifactId, version, classifier/extension) |
| npm | Package name and version |
| PyPI | Normalized project name and version/distribution |
| NuGet | Package ID and version |
| Docker | Image path + tag + manifest digest |
| Raw | Path/object name and checksum |
| APT | Package/version/architecture + Release metadata |
| Yum | NEVRA + repodata + signature |

If content needs to change, release a **new version** and keep references to the old version. Never reuse the same version to hotfix an already-released binary.

### 5.3. Docker as a Special Case

Docker image tags are often mutable depending on repository policy. Tags like `latest`, `stable`, or `production` can point to different manifests when redeployed. For reproducible releases:

- Use dedicated version tags, e.g., `1.8.4`.
- Record manifest digests in release manifests/deployment records.
- Enable Disable redeploy for release tags if appropriate; allow mutable aliases only where permitted by policy.
- Production consumers pin digests rather than relying solely on `latest`.
- Separate permission to publish release tags from permission to update aliases.

Tag immutability does not replace signature/provenance verification. Digests identify content; permissions to move tags and delete images still must be controlled separately.

## 6. Format-Specific Safeguards

Not all formats handle overwrites identically. The table below is a design checklist; exact features depend on recipe/build.

| Format | Identifier | Controls to Check | Permission Model |
|---|---|---|---|
| Maven | GAV + classifier/extension | Release/Snapshot repositories, deployment policy, redeploy behavior | Publisher add; separate edit/delete |
| npm | Name + version | Version immutability and dist-tags; avoid republishing same version | CI publishes Hosted; operator handles unpublish |
| Docker | Image path + tag + digest | Disable redeploy, mutable aliases, manifests/indexes | Publisher pushes release tags; separate alias role |
| PyPI | Project + version + wheel/sdist | Uploading same version, release files, index metadata | Twine publisher on Hosted; separate delete |
| NuGet | Package ID + version | Package versions, symbols, client behavior | Publisher on Hosted; delete via change |
| Raw | Path/object key | HTTP PUT overwrite semantics and path scope | Add/edit via path selector; operator delete |
| APT | Package/version/architecture | Hosted signing, distribution/component, metadata rebuild | Publisher uploads DEB; separate key/metadata admin |
| Yum | NEVRA + repodata | Metadata generation, RPM package signing, metadata signing | Publisher PUTs RPM; separate signing/config permissions |

### 6.1. Maven

Separate Maven Releases and Maven Snapshots. For release repositories, choose a deployment policy that disallows redeploy where supported by recipe/version. Release CI holds deploy permission to releases after gates; developer snapshots write only to snapshots. Do not grant `delete` privileges to all Maven publishers.

One Maven component contains multiple assets such as POM, JAR, sources, javadoc, and signatures. Deleting an individual asset can leave a component incomplete. When removing artifacts is necessary, operators must evaluate the entire component and consumer dependencies first.

### 6.2. npm

`npm publish` binds to a package version. Use a new version for every new release. Dist-tags like `latest` are updatable distribution pointers, not substitutes for immutable versions.

Separate package-publishing service accounts from accounts with admin/unpublish permissions. Test behavior with the real npm client and Nexus recipe; do not allow release pipelines to delete already-released versions.

### 6.3. Docker

Separate the Hosted endpoint used for push from the Group endpoint used for pull. Publishers only have push permission on assigned image repositories. Separate permission to update mutable tags from version tags; pin production by digest.

If cleanup policies exist, avoid deleting tags or manifests still referenced by deployments/rollbacks. Test multi-architecture indexes and child manifests before cleaning up.

### 6.4. PyPI and NuGet

Publishers upload to Hosted; consumers install via Group. Released package versions should remain immutable. In Python, a version can contain multiple wheels and sdists; in NuGet, there may be primary packages and symbol packages. Deleting an asset/version impacts consumers, lockfiles, and reproducibility.

### 6.5. APT, Yum, and Raw

APT Hosted generates signed metadata; Nexus does not sign individual DEBs. Yum RPM package signatures and metadata signatures are two distinct layers. Separate package upload permissions from permissions to swap signing keys/rebuild metadata when workflows allow. For Raw, use path-specific scope and test whether PUT overwrites objects at the same path.

## 7. Designing CI/CD Service Accounts

### 7.1. One Principal per Purpose

Avoid sharing a single `ci` account across build, release, cleanup, and admin:

| Service Account | Responsibility | Nexus Permissions |
|---|---|---|
| ci-dependency-reader | Resolve dependencies | Read/browse Group |
| ci-snapshot-publisher | Publish snapshots | Add to snapshot Hosted |
| ci-release-publisher | Publish releases | Add to release Hosted after gates |
| ci-container-publisher | Push Docker images | Add/push to target Docker Hosted |
| cleanup-operator | Clean up artifacts per policy | Only needed cleanup/delete privileges, separate job |
| nexus-config-operator | Administer configuration | Repository/security admin within assigned scope |

You do not strictly need one account per pipeline if they share scope/trust boundaries, yet never merge publishers with destructive/admin roles merely for convenience.

### 7.2. Credential Management

- Use User Tokens or service credentials supported by Nexus/format.
- Store tokens in a CI secret manager; mask logs.
- One token per app/job or group of jobs sharing an owner.
- Set expiry/rotation and revoke if runners/jobs become untrusted.
- Never commit tokens into source code, Docker images, sample Maven settings, or `.npmrc`.
- Never use administrator accounts for deployments.

### 7.3. Release Manifest

A release manifest should minimally record repository URL and format; package/component identity and version/tag; asset paths, SHA-256, or manifest digests; build ID, source commit, pipeline run; approval/change reference; signing key ID or provenance reference; publish timestamp and publisher identity.

## 8. Promotion and Rollback Without Standing Delete Permissions

A faulty release does not always require deleting artifacts. Less destructive strategies:

1. Halt rollout or revert deployment to the prior digest/version.
2. Mark the faulty release in the release metadata/catalog.
3. Publish a new fixed version.
4. Move mutable aliases/dist-tags if policy allows, keeping the old version for auditing.
5. Delete packages only upon formal request, dependency impact assessment, and approval.

### 8.1. Deletion Request Workflow

A deletion request should document artifact coordinates/name/tag/digest and repository; reason (legal, security, accidental publish, cleanup, or corruption); affected environments and consumers; owner, approver, operator; backup/retention evidence; and post-deletion verification results.

Operators check whether any dependent components or release records still reference the artifact. If only a single asset is wrong, evaluate whether deleting that asset breaks the component. Never delete blob files directly on the filesystem/object store in place of the Nexus API/UI.

### 8.2. Exception Overwrites

1. Open a change ticket with a specific owner and justification.
2. Identify repository, component, version, and assets.
3. Save checksums/digests and a copy of the old artifact if policy allows.
4. Identify consumers that may have cached the old version.
5. Obtain approval from someone who does not directly run the publish pipeline.
6. Operator executes within a controlled window.
7. Verify checksums, metadata, and consumers.
8. Record audit evidence and close the exception.

Do not turn an exception into a permanent default deployment policy.

## 9. Creating Permissions in the Nexus UI

Menu names may differ between Nexus One UI and Classic UI; follow the menus of your running build.

### 9.1. Create Read/Browse Privileges for Group

1. Open Administration → Security → Privileges.
2. Choose the `repository-view` privilege type.
3. Select the exact format/Group repository.
4. Create `read` and `browse` privileges per consumer needs.
5. Add privilege names to the consumer role.

### 9.2. Create Publisher Privileges for Hosted

1. Choose the `repository-view` privilege type.
2. Select the format and exact release Hosted repository.
3. Enable only `add`; add `edit` only if testing shows the workflow requires it.
4. Do not select `delete`.
5. Do not add repository administration privileges.
6. Create the publisher role and assign it to the service account/LDAP group.

### 9.3. Create a Destructive Operator Role

1. Create a dedicated role for operators.
2. Assign `delete` privileges only on specific repositories.
3. Separate repository configuration management permissions from artifact deletion.
4. Never assign this role to CI build/release accounts.
5. Tie permissions to change/approval and auditing.

If the UI privilege generator cannot express the exact scope, consider separating repositories or using supported Content Selectors. Do not resolve this with broad wildcard deletes.

## 10. REST API and Permission Automation

Nexus provides a Security Management API to manage users, roles, and privileges. Endpoints/payloads vary by version; use System → API on your instance to obtain the OpenAPI spec.

Safe automation workflow:

1. Read current roles/privileges before making changes.
2. Create roles with clear names, owners, and purposes.
3. Attach repository-scoped privileges accurately.
4. Assign roles to service accounts/groups.
5. Run positive/negative tests using real principals.
6. Record configuration diffs and audit references.

Example listing roles (read-only; endpoint depends on Nexus version):

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_AUDIT_USER" \
  -H "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/security/roles"
~~~

Do not run POST/PUT/DELETE against production based solely on examples. Verify your instance's schema, use minimal-scope service credentials, and obtain internal approvals for privilege mutations.

## 11. Testing Permissions: Positive and Negative

Every release publisher role must be tested in both directions:

| Test | Principal | Operation | Expected |
|---|---|---|---|
| P01 | Release publisher | Add new version to assigned Hosted | PASS |
| P02 | Release publisher | Read/verify artifact after publish | PASS if workflow needs |
| N01 | Release publisher | Delete newly published component | DENY |
| N02 | Release publisher | Redeploy same release version | DENY per immutable policy |
| N03 | Release publisher | Publish to another team's Hosted | DENY |
| N04 | Release publisher | Modify repository configuration | DENY |
| P03 | Consumer | Pull/download via Group | PASS |
| N05 | Consumer | Upload to Hosted | DENY |
| P04 | Approved operator | Delete artifact within ticket scope | PASS |
| N06 | Operator | Delete artifact outside scope | DENY |

### 11.1. Distinguishing Status Codes

- **401:** credentials/token invalid, missing, or rejected by authentication policy.
- **403:** principal identified but lacks required privileges.
- **404:** wrong URL/content; some endpoints may hide unauthorized resources.
- **409/400:** may indicate redeploy conflict, validation error, or malformed request; depends on format/API.

Record HTTP status, secret-scrubbed endpoint, repository, principal, client version, and request timestamp. Never log `Authorization` headers or tokens.

### 11.2. Safe Redeploy Testing

Perform in a staging/canary repository:

1. Publish artifact version `1.0.0`.
2. Record checksum/digest.
3. Attempt to republish the same version with different content.
4. Verify the server rejects it or behaves per policy.
5. Test a new version `1.0.1` and verify it succeeds.
6. Use a read-only consumer to re-download and compare digests.

Never use active production releases for overwrite tests.

## 12. Auditing, Monitoring, and Detecting Unauthorized Changes

Monitor:

- Which principal uploaded artifacts, to which repository, coordinates/paths, and when.
- Uploads/redeploys of the same version or mutable tags.
- Component/asset deletions and requesters/approvers.
- Changes to deployment policies or repository configurations.
- Changes to roles/privileges/content selectors or role assignments to service accounts.
- Token creation, rotation, revocation, or anomalous credential usage.
- Sudden drops in repository storage or unexplained changes in component counts.

Ship logs/audits to a centralized system per Nexus edition/deployment capabilities. Correlate events with CI build IDs, commits, release tickets, and publisher accounts for traceability. Alert when publishers invoke delete, update the same version, or operate outside repository scope.

## 13. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Publisher logs in yet upload returns 403 | Missing `add` privilege or wrong role mapping | Check principal and Hosted privileges |
| Publisher can upload and also delete | Role holds broad delete/wildcard or user has another role | Compute effective permissions across all roles; remove excess privileges |
| Publisher cannot upload due to missing edit | Format/client workflow requires `edit` beyond `add` | Test in staging; grant `edit` only on exact repo if proven needed |
| Redeploying same Maven release rejected | Disable redeploy is active | Expected release protection; cut a new version |
| Redeploying Docker tag succeeds unexpectedly | Hosted policy permits mutable tags/redeploy | Configure tag policy, separate aliases, pin digests, split roles |
| npm publish of same version fails | Package version already exists/immutability | Bump version; do not delete to republish as a routine workflow |
| User has permission on another Hosted yet cannot publish | Privilege scope is per repository | Assign publisher role to the exact Hosted repo |
| Consumer download 403 | Missing `read`/`browse` on Group/member permissions | Grant read scope on Group/member per design |
| Content Selector blocks mistakenly | Selector/path pattern mismatch | Test positive/negative fixtures |
| CI release token leaked | Secret exposure | Revoke/rotate token, inspect audits and modified artifacts |
| Deleting component breaks builds | Consumers depended on deleted artifact | Restore per backup/restore runbook, update dependency plan |
| Group still shows old artifact after promote | Cache/metadata or member order | Check membership, cache, digest/version |
| 401 during CI deploy | Credential/realm/token issue | Check token, expiry, auth policy |
| 403 on ticketed delete | Operator lacks delete privilege or selector scope | Verify approval/scope; do not use shared admin tokens |

### 13.1. Effective Roles from Multiple Sources

When a user holds overly broad permissions, the cause may be another role assigned directly, through an LDAP group, or via external mappings. Audit all role assignments and the anonymous role if requests lack credentials.

Never inspect only one role and draw conclusions. Compute the effective privilege set across all role/principal mappings, then test with the exact credentials the pipeline uses.

## 14. Hands-On Exercise: A Release Publisher Unable to Delete or Overwrite

**Context:** An organization has Maven Hosted `maven-releases`, Maven Group `maven-public`, Docker Hosted `docker-release`, and Docker Group `docker-public`. CI currently uses account `ci-admin` which can deploy, delete, and edit repository policies. Security requires restricting the release account.

### Task A — Survey Permissions

1. List every role assigned to `ci-admin`, including LDAP/external mappings.
2. List the privileges of those roles, looking for `add`/`edit`/`delete` and repository admin.
3. Identify CI jobs needing Maven publish, Docker push, consumer read, or cleanup.
4. Build a table of current permissions vs. minimum required permissions.

### Task B — Create New Roles

1. Create `ci-maven-release-publisher` with `add` on `maven-releases`.
2. Add `edit` only if the Maven deployment workflow proves it is needed.
3. Do not grant `delete` or repository admin.
4. Create `ci-docker-release-publisher` with push permissions on `docker-release`.
5. Configure Docker redeploy policy protecting version tags.
6. Create `release-consumer` with `read`/`browse` on Groups.
7. Create a separate `artifact-operator` for exceptional deletes.

### Task C — Migrate Pipelines

1. Create separate tokens for the Maven publisher and Docker publisher.
2. Update the CI secret store; never store tokens in repositories.
3. Run a test publish to staging/canary.
4. Verify release artifacts through the Group using read-only credentials.
5. Revoke `ci-admin` from the pipeline after verification.
6. Save release manifests containing digests/checksums and build identities.

### Task D — Negative Tests

- Maven publisher deploys a new version to Maven Releases: PASS.
- Maven publisher redeploys the same GAV with different content: DENY per policy.
- Maven publisher deletes a component: DENY.
- Docker publisher pushes a new version tag: PASS.
- Docker publisher updates a mutable alias when unassigned: DENY.
- Docker publisher deletes an image/tag: DENY.
- Consumer pulls via Group: PASS.
- Consumer pushes to Hosted: DENY.
- Operator deletes an artifact outside ticket scope: DENY.

### Deliverables

| Evidence | Requirement |
|---|---|
| Role matrix | User/service account → role → privilege |
| Repository policy | Redeploy policy and format-specific settings |
| CI config | Uses only narrowly scoped publisher tokens |
| Release manifest | Version, path, checksum/digest, build ID |
| Positive tests | Publish and consumer download succeed |
| Negative tests | Delete/overwrite/repository admin denied |
| Audit record | Includes publisher identity, timestamp, and release reference |

**Pass criteria:** publishers can complete releases yet cannot delete, overwrite outside policy, or administer repositories; operators execute destructive actions under change control; consumers continue downloading artifacts via Groups.

## 15. Production Checklist

- [ ] Publishers and destructive operators are separate roles/credentials.
- [ ] CI does not use `nx-admin` or shared admin accounts.
- [ ] Read/browse granted only to consumers on required Groups/repositories.
- [ ] Add restricted to specific Hosted repositories.
- [ ] Edit granted only when workflows prove necessary and tested.
- [ ] Delete omitted from publisher roles.
- [ ] Repository administration separated from artifact publish/delete.
- [ ] Deployment policies/redeploy controls verified per format.
- [ ] Maven snapshots and releases separated.
- [ ] Docker version tags/digests and mutable aliases have separate policies.
- [ ] npm/PyPI/NuGet release versions managed under immutable principles.
- [ ] Raw paths, APT distributions/signing, and Yum Repodata/signing protected within scope.
- [ ] Content Selectors tested positive/negative if used.
- [ ] CI tokens stored in a secret manager, with owned expiry/rotation/revocation.
- [ ] Release manifests store version, checksum/digest, build ID, and provenance.
- [ ] Exceptional delete/redeploy requires ticket, approval, and backup/impact assessment.
- [ ] Positive/negative tests run after every role/policy change.
- [ ] Audit logs record publisher, artifact, repository, and destructive actions.
- [ ] Rollback plan exists to deploy prior versions rather than relying on artifact deletion.

## 16. Official References

1. [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): roles, privileges, authorization, and least privilege.
2. [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html): Hosted/Proxy/Group and repository configuration.
3. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): deployment policies and fields per format.
4. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven Hosted/Proxy/Group and release/snapshot workflows.
5. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker authentication, push/pull, and repository settings.
6. [Sonatype — Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html): redeploy/tag policies for Docker Hosted.
7. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): managing users, roles, and privileges.
8. [Sonatype — User Tokens](https://help.sonatype.com/en/user-tokens.html): tokens for service/client authentication and lifecycle.

**Key takeaway:** granting publish permissions does not mean granting delete or overwrite permissions. Publishers need only `add` on specific Hosted repositories; consumers need only `read`/`browse` via Groups; deletion, exceptional redeploys, and repository administration must be separated into independent roles. Use deployment policies and version/digest immutability per format, test both allowed and denied actions, store release manifests, and audit every destructive action. When rolling back, prefer redeploying a prior version/digest rather than deleting release artifacts already consumed downstream.
