# Artifact Access: Controlling Access to Artifacts in CI/CD

## Lesson Objectives

In the **CI/CD** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson explains how to protect **artifacts** (build and release outputs) using authorization policies based on **subject, action, resource, and context**. The scope includes RBAC, ABAC, repository, environment, object-level, and tenant permissions; server-side enforcement; policy management, auditing, and testing access vulnerabilities across the build–publish–deploy lifecycle.

After this lesson, you will be able to:

- Identify which artifacts are private or sensitive and who needs to read, upload, publish, promote, delete, or deploy them.
- Distinguish **pipeline identity authentication**, **artifact authorization**, and **artifact integrity/provenance verification**.
- Design least-privilege permissions for developers, CI builders, release publishers, deployment workloads, security scanners, and registry admins.
- Protect repository/tenant boundaries, verified branches or tags, staging/production environments, and artifact versions.
- Mitigate risks from untrusted pull requests, long-lived credentials, package poisoning, tag overwrites, signed download links, and permission caching.
- Build policy-as-code, server-side authorization check examples, and negative authorization test matrices across registries, object storage, and deployments.

## 1. What Is an Artifact and Why Must Access Be Authorized Separately?

A CI/CD pipeline can produce many types of artifacts:

| Artifact Type | Example | Unauthorized Access Risk |
| --- | --- | --- |
| Container image | `registry.example/team-a/invoice-api@sha256:...` | Unauthorized parties pull private images, overwrite tags, or inject malicious images |
| Build output | `.jar`, `.zip`, binary, frontend bundle | Altering content to compromise a release |
| Package | Internal library via package registry | Source code exposure or publishing spoofed packages |
| Test report/log | Unit/integration/security scan results | Exposing project details, system names, test data, or accidentally logged secrets |
| SBOM / provenance / attestation | Component inventory, build metadata, origin attestations | Spoofing release evidence or leaking sensitive metadata |
| Deployment manifest | Helm chart, Kubernetes manifests, IaC templates | Altering deploy config and privilege-granting paths |
| Release archive | Files downloaded by customers or deployers | Leaking unreleased builds or distributing unapproved versions |

In this lesson, **artifact access** refers to permissions to operate on those artifacts in storage: upload, read, list, issue download links, delete, modify metadata, promote, or request deployment. Never collapse everything into a single `artifact:*` permission, because **being allowed to download an artifact** does not automatically grant permission to **publish a production release**.

### Three Distinct Protection Layers

1. **Authentication:** knowing whether the caller is a developer, a build job from a given repository, a deployer, or a workload identity; credentials/tokens have been verified.
2. **Authorization:** whether that caller is permitted to perform a **specific action on a specific artifact**, in the requested repository, tenant, and environment.
3. **Integrity & provenance:** whether downloaded bytes match the digest; whether the artifact was signed/attested by a trusted build process and satisfies release policies.

These three layers complement rather than replace one another. An image with a valid digest could still have been uploaded by someone lacking publish rights; an account permitted to publish might still upload malicious content; a valid signature does not prove the current API caller is authorized to view a private artifact.

## 2. Subject–Action–Resource–Context Model

Example request to create an image download link:

```text
subject = {
  kind: "workload",
  id: "deploy-prod",
  issuer: "trusted-ci-issuer",
  repository: "team-a/invoice-api",
  workflow_identity: "release-deploy"
}
action = "artifact:download"
resource = {
  kind: "oci-image",
  digest: "sha256:<digest>",
  repository: "team-a/invoice-api",
  tenant: "team-a",
  classification: "internal",
  environment: "production"
}
context = {
  target_environment: "production",
  release_approval: "approved-release-42",
  session_active: true,
  policy_version: "artifacts-v8"
}
```

Each dimension must come from an **authoritative source**:

| Dimension | Trusted Source | Common Mistake |
| --- | --- | --- |
| Subject | User/workload token verified for issuer, audience, signature, expiry, claims, and session/revocation per policy | Trusting `X-CI-Job` headers or self-declared repository names from the client |
| Action | Server-normalized operation: read, upload, publish, promote, delete, deploy | Sharing a single `write` permission for test uploads and release publishing |
| Resource | Registry/object storage metadata: repo owner, namespace, tenant, digest, classification, state | Taking project/tenant solely from the URL and trusting it immediately |
| Context | Verified workflow/ref/environment, approval, branch protection, policy revision, timestamp | Letting caller send `approved=true` in the request body |

Artifacts may be identified by **repository + package name + version**, **OCI digest**, **object key + version ID**, or another key tuple. To prevent horizontal access, the system must resolve actual metadata rather than merely checking whether the caller holds a generic role.

### Organizing Permissions by Scope

```text
role: artifact-reader
permission: artifact:download
scope: tenant=team-a, repository=team-a/invoice-api

role: artifact-builder
permissions: artifact:upload_draft, artifact:read_draft
scope: repo=team-a/invoice-api, environment=ci

role: release-publisher
permissions: artifact:publish, artifact:promote
scope: repo=team-a/invoice-api, environment=production
requires: approved_release + protected_ref
```

These are **policy examples**, not ready-to-enforce configuration for any specific product. When implementing, map permissions to real IAM/registry/API primitives and verify how the engine combines allow/deny rules, enforces tenant isolation, and handles inheritance.

## 3. Trust Boundaries in the Pipeline

```mermaid
flowchart LR
    DEV[Developer / Pull request] --> SCM[Source repository]
    SCM --> CI[CI runner / Builder]
    CI -->|Upload draft| REG[(Artifact Registry)]
    CI --> ATTEST[Build provenance / SBOM]
    ATTEST --> REG
    REVIEW[Release approval] --> REL[Release publisher]
    REG -->|Read verified digest| REL
    REL -->|Promote approved digest| PROD[(Production repository)]
    PROD -->|Pull exact digest| DEPLOY[Deployment workload]
    IAM[Identity & Policy Service] --> CI
    IAM --> REG
    IAM --> REL
    IAM --> DEPLOY
    REG --> AUDIT[(Audit)]
    REL --> AUDIT
    DEPLOY --> AUDIT
```

Key trust boundaries:

1. **Contributor → repository:** a pull request, even from a fork or someone with code read access, is not inherently trusted to receive secrets or publish permissions.
2. **Source control → CI runner:** branch contents can alter build scripts; a runner executing untrusted code must have isolated permissions and resources.
3. **CI runner → artifact registry:** the runner needs permission to **upload into an appropriate temporary namespace**, not permission to delete or overwrite arbitrary packages.
4. **Draft → release:** promotion requires build evidence, approval, a protected branch/ref, and an independent publisher's permissions.
5. **Registry → deployment:** deployment must only be authorized to pull **the exact approved image/digest**, not simply trust a mutable tag.
6. **Artifact metadata → tenant:** owner, repository, and classification must be established by the artifact management system; clients cannot alter metadata to claim another team's artifacts.

A pipeline may span multiple cloud accounts or organizations. Those boundaries must be reflected in role trust policies, registry access rules, network endpoints, and authorization checks at every step.

## 4. Permission Matrix and Separation of Duties

Divide operations by responsibility rather than using one full-privilege token for the entire pipeline:

| Principal | Download Draft | Upload Draft | Publish/Promote Production | Delete Production | Deploy Production |
| --- | --- | --- | --- | --- | --- |
| Developer granted repo access | Yes within own repo | Usually not directly; per workflow | Not by default | No | No |
| Untrusted pull-request job | Public artifacts or allowed fixtures only | Isolated temporary area only if needed | **No** | **No** | **No** |
| Trusted build job | Yes per repo | Yes, build namespace only | No | No | No |
| Security scanner | Yes within approved scope | May write reports to dedicated area | No | No | No |
| Release publisher | Read verified digests | No need to write drafts | Yes with valid approval/ref/provenance | Not by default | No |
| Production deployer | Download approved images/manifests only | No | No | No | Yes per granted environment |
| Registry administrator | Per duties | Per duties | Per policy/approval | Special audited privilege | Not by default |

**SoD (Separation of Duties)** can mandate that whoever produced a build cannot unilaterally approve and promote it when changes are high sensitivity. Workflows do not always require two humans for every project, but they must clearly specify **where the independent check sits**, which guardrails protect releases, and why risk is accepted for any exceptions.

### Actions That Need Distinct Names

- `artifact:list`: view metadata and listings; even listings can leak sensitive information.
- `artifact:download`: fetch bytes, OCI layers, log files, SBOMs; may require distinct permissions by classification.
- `artifact:upload_draft`: create new blobs/manifests in the CI area; does not automatically become a release.
- `artifact:publish`: mark an artifact eligible for distribution or create a package version in the registry.
- `artifact:promote`: copy/publish a **verified digest** from staging to production.
- `artifact:overwrite_tag`: move a tag pointing to a digest; must be restricted since it alters deployed content.
- `artifact:delete`: delete artifacts/blobs/versions; impacts recovery, auditing, and retention.
- `artifact:manage_acl`: modify repository access policies; higher risk than normal file downloads.
- `deployment:execute`: deploy an approved artifact to a target environment, controlled separately.

Even if a registry only provides coarse permissions like pull/push/delete, an **orchestration/release service** may be needed to enforce additional business boundaries.

## 5. Pipeline Identities and Short-Lived Credentials

### 5.1. Never Use One Static Secret Across All Jobs

Common anti-pattern: placing a token with push/delete access across the entire registry into a secret variable accessible to all workflows, then letting pull-request jobs run contributor scripts. If a script is modified, the token can be abused far beyond build scope.

Instead:

1. Classify jobs into **untrusted PR**, **trusted branch build**, **release publisher**, and **deployer**.
2. Each job receives a **separate workload identity**, with least privilege and short lifetime.
3. When using OIDC federation, the IAM service must verify **issuer, audience, subject, and claims binding repo/workflow/ref/environment** before issuing credentials.
4. Only trusted jobs meeting verified conditions may exchange for publish/deploy permissions.
5. Never let untrusted fork/PR jobs access release secrets or privileged signing credentials.
6. Every credential needs TTL, scope, issuance logging, and revocability; never print tokens to build logs.

**An OIDC token does not by itself grant registry permissions.** It provides verifiable identity assertions; the IAM trust policy and the granted role's permissions determine what the job can actually do.

### 5.2. Example Trust Policy for a Release Workload

Illustrative declarative **example**, not direct syntax for any specific cloud IAM:

```yaml
policy_id: cicd-publisher-trust
subject_kind: oidc_workload
trusted_issuer: https://ci-issuer.example
required_audience: artifact-publisher
required_claims:
  repository: team-a/invoice-api
  workflow_identity: verified-release-workflow
  ref_type: protected_tag
  environment: production
granted_role: release-publisher
permission_scope:
  repository: team-a/invoice-api
  actions:
    - artifact:read_draft
    - artifact:promote
session_max_seconds: 900
requires:
  - approved_release
  - artifact_digest_verified
  - provenance_verified
```

**Never trust client-declared** `protected_tag` or `approved_release`. The role issuer must verify signed claims, and the promotion handler must check approval state from an authoritative decision system; environment claims may vary across CI providers.

### 5.3. Workflows from Untrusted Branches

Workflows on branches or pull requests can run contributor-modified code. When the source is untrusted, avoid:

- Granting production credentials, release tokens, signing keys, or registry write permissions.
- Using PR-supplied artifacts as privileged scripts without verifying content and provenance.
- Automatically granting publish permissions simply because a payload branch/tag name matches a string like `main` or `release`.
- Trusting artifact-bundled metadata such as `approved=true`, `repository=team-a`, or `tenant=prod`.

Split workflows into **untrusted build/test** producing only temporary artifacts and **trusted promotion** checking digest/provenance, approvals, and policies prior to copying or publishing.

## 6. Artifact-Level Authorization and Content Immutability

### Tag/Version vs. Digest

```text
registry.example/team-a/invoice-api:stable
registry.example/team-a/invoice-api@sha256:<digest>
```

A **tag** or version alias can change its target content if the registry permits overwrites. A **content digest** binds the referenced bytes/manifest, enabling exact deployment of the approved version. Where registries support immutable tags/versions, enable them for release areas per policy; overwrite prevention must be enforced by the server/registry, not just by convention.

A digest in a request must still undergo **existence, namespace, and permission checks**. Knowing a digest must never allow a caller to pull a private artifact belonging to another tenant. For OCI images, pull permissions also cover manifests and layers/blobs; the registry must consistently protect all retrieval endpoints.

### Origin Attestation Does Not Equal Read/Write Authorization

A trusted release workflow may require:

- Artifact digest matches the build output and manifest.
- Provenance/attestation was generated by a trusted builder, binding the right source repo, commit, workflow, and release.
- Signatures and certificates/trust roots verify against policy; do not merely check that a `signature` field is present.
- Source code came from an appropriate ref or commit, and the build passed required tests and approvals.
- The registry stores the artifact in an allowed namespace and refuses to promote any digest outside the approved scope.

When signature verification succeeds, the system only has evidence of integrity/origin under trust policy. It **does not replace** checking whether the user/workload is authorized to promote or deploy.

## 7. Policy-as-Code Example for Artifact Access

Let's construct an illustrative policy for a multi-tenant artifact store. Caller identity and artifact metadata must come from verified tokens/registries, never untrusted JSON.

```text
ALLOW artifact:download iff
  caller is authenticated
  AND caller holds read scope for artifact.repository + artifact.tenant
  AND artifact.visibility permits the current caller
  AND artifact.state is not quarantined/revoked
  AND all classification and data boundary conditions are met

ALLOW artifact:upload_draft iff
  caller is a trusted builder for the target repository
  AND creation targets only the granted CI staging namespace
  AND upload does not overwrite an existing release artifact

ALLOW artifact:promote iff
  caller is an authorized release publisher for the target repo + environment
  AND commit/ref/workflow identity verified per policy
  AND release approval is valid and unexpired
  AND digest exists in the verified staging namespace
  AND provenance, integrity, tests, and classification meet requirements
  AND promotion executes atomically or with safe idempotency

Otherwise DENY; if required data is missing or PDP cannot evaluate,
grant no permission and perform no operation.
```

### Decision Table

| Caller / Action | Resource/Context | Expectation |
| --- | --- | --- |
| Builder A / upload draft | Repo A, A's CI namespace | **ALLOW** |
| Builder A / upload draft | Repo B's namespace | **DENY** |
| Untrusted PR job / promote | Production repo A | **DENY** |
| Publisher A / promote | Digest A, approved release, protected ref | **ALLOW** |
| Publisher A / promote | Digest A but expired approval | **DENY** |
| Publisher A / promote | Digest belonging to repo B | **DENY** |
| Publisher A / promote | Digest mismatching attestation | **DENY** |
| Production deployer / pull | Permitted digest in production | **ALLOW** |
| Production deployer / push/delete | Production repository | **DENY** |
| Repo A developer / download | Private artifact of repo B | **DENY** |
| Anonymous / download | Published public artifact, unblocked | **ALLOW** if public policy allows |
| Anonymous / download | Private SBOM or logs | **DENY** |
| Scanner / upload report | Repo A report area | **ALLOW** within dedicated scope |
| Scanner / delete package | Any release artifact | **DENY** |
| Repo A admin / change ACL | Repo B artifact | **DENY** unless special cross-tenant admin role |
| Any caller / action | PIP/policy unable to verify critical attributes | **Not ALLOW; fail closed** |

Specific rules for **public** artifacts may allow unauthenticated downloads, while still verifying the resource was genuinely published as public. Avoid inferring public status simply because object storage returns a URL that does not require cookies.

## 8. Server-Side Authorization Checks: TypeScript Example

The example below illustrates **deciding whether to issue a download link** and **promoting a release**. Authentication, metadata lookup, IAM, and approval functions are assumed properly implemented; this is not a standalone runnable app.

```typescript
type Caller = {
  principalId: string;
  principalKind: "user" | "workload";
  issuer: string;
  repositoryScopes: ReadonlySet<string>;
  artifactReadScopes: ReadonlySet<string>;
  releasePublisherScopes: ReadonlySet<string>;
};

type Artifact = {
  digest: string;
  tenantId: string;
  repositoryId: string;
  visibility: "public" | "private";
  state: "draft" | "verified" | "released" | "quarantined";
  classification: "standard" | "sensitive";
};

type TrustedReleaseContext = {
  environment: "staging" | "production";
  repositoryId: string;
  approvedTenantId: string;
  approvedArtifactDigest: string;
  protectedRefVerified: boolean;
  approvalActive: boolean;
  provenanceVerified: boolean;
  digestVerified: boolean;
  buildChecksPassed: boolean;
};

function canDownloadArtifact(
  caller: Caller | null,
  artifact: Artifact
): boolean {
  if (artifact.state === "quarantined") return false;
  if (artifact.visibility === "public" &&
      artifact.state === "released" &&
      artifact.classification === "standard") return true;
  if (!caller) return false;

  const scope = artifact.tenantId + "/" + artifact.repositoryId;
  if (!caller.repositoryScopes.has(scope)) return false;
  return caller.artifactReadScopes.has(scope);
}

function canPromoteArtifact(
  caller: Caller,
  artifact: Artifact,
  ctx: TrustedReleaseContext
): boolean {
  if (caller.principalKind !== "workload") return false;
  const scope = artifact.tenantId + "/" + artifact.repositoryId;
  if (!caller.repositoryScopes.has(scope)) return false;
  if (!caller.releasePublisherScopes.has(scope)) return false;
  if (artifact.state !== "verified") return false;
  if (ctx.repositoryId !== artifact.repositoryId) return false;
  if (ctx.approvedTenantId !== artifact.tenantId) return false;
  if (ctx.approvedArtifactDigest !== artifact.digest) return false;
  if (ctx.environment !== "production") return false;
  return ctx.protectedRefVerified &&
    ctx.approvalActive &&
    ctx.provenanceVerified &&
    ctx.digestVerified &&
    ctx.buildChecksPassed;
}

async function issueArtifactDownload(req: Request, res: Response) {
  const caller = await authenticateOptionalCaller(req);
  // Server-sourced metadata; never trust client-submitted tenant/repo.
  const artifact = await registry.findByDigest(
    req.params.repositoryId, req.params.digest
  );
  if (!artifact) return res.status(404).end();
  if (!canDownloadArtifact(caller, artifact)) {
    return res.status(404).end(); // Conceal existence per contract.
  }
  const url = await storage.createShortLivedReadUrl({
    objectKey: await registry.canonicalObjectKey(artifact),
    expiresInSeconds: 60
  });
  res.set("Cache-Control", "private, no-store");
  return res.status(200).json({ download_url: url });
}
```

Details to complete in real implementations:

- `Caller` must come from authenticated credentials; `repositoryScopes` and `artifactReadScopes` must be fresh, handling revoked grants, expiry, and data classification. Issuer/workload identity roles must be fully checked by policy, not just inspecting `principalKind`.
- `Artifact` must resolve from a **verified namespace**; endpoints must prevent taking a real digest from tenant B and looking it up under tenant A.
- If `artifact.state` or `classification` cannot be reliably loaded/verified, never default to allowing reads.
- **Public artifacts** require a dedicated publishing policy and may use a public CDN; accompanying metadata, SBOMs, or logs do not automatically become public alongside the image.
- `TrustedReleaseContext` must be constructed by the backend from verified approval/workflow data; approval and provenance must bind **the exact tenant, repository, and digest**. Never trust body flags like `approvalActive=true` or `provenanceVerified=true`.
- Actual promotion requires transactions, idempotency/compare-and-swap, immutable tag protection, and committed audits; `canPromoteArtifact` is solely the decision step and **is insufficient to ensure atomic writes**.
- The server must authorize **before issuing a signed URL** and account for revocation capabilities on issued URLs. Download permissions on registries/storage must also consistently restrict blobs, manifests, and redirect endpoints.

## 9. Signed URLs, Caching, and Artifact Exposure Risks

Many systems issue **pre-signed URLs** or temporary download tokens to avoid streaming all bytes through the API. A signed URL is typically a **bearer capability**: anyone holding an unexpired URL can access it within its allowed scope, even without an application session.

Design requirements:

| Concern | Requirement |
| --- | --- |
| **Issuing URL** | Check authorization before issuing; only for verified objects/keys/versions |
| **Constraints** | Read-only permission, short TTL, specific HTTP method; appropriate scope or conditions |
| **URL leakage** | Never log full signed URLs, embed in analytics/referrers, or send to unrelated parties |
| **Revocation** | Define expiration, object deletion/locking, or storage policy mechanisms; never promise instant revocation while a URL remains valid |
| **Proxy/CDN cache** | Separate public/private artifacts; cache keys must reflect permissions or disable caching for private content |
| **Redirects** | Check target URLs and permissions on redirect/storage paths, avoiding checks at the initial API while leaving blob endpoints open |

**ALLOW caching** can also introduce bugs: a decision for tenant A/repo A must never be reused for tenant B/repo B or a delete action. Keys must reflect subject, action, resource, tenant, revision, and influencing ABAC conditions. For publishing or deletion, prefer live permission checks over long-lived cached ALLOWs.

### Metadata Caching vs. Bytes Caching

Artifact bytes addressed by digest are generally treated as **immutable content**, which can be cached efficiently once a user is authorized. However, **permission to access those bytes** can still change—for example, an artifact moving from public to private or being quarantined. CDNs/object stores need appropriate caching, purging, and revocation policies.

Never assume that because bytes are immutable, **download permissions** are immutable too.

## 10. Protecting Releases and Deployments

A minimal architecture should separate:

```text
CI build -> untrusted/draft artifacts
    -> verify digest + tests + provenance
    -> trusted release approval
    -> promote exact immutable digest
    -> production artifact repository
    -> deployment workload pulls exact digest
    -> workload starts only if deployment policy allows
```

### Critical Control Steps

1. **Build:** job only has write access to the temporary area of the exact repository/tenant, with no production credentials.
2. **Verify:** check digest, provenance/attestation, and security scan conditions per policy; results must bind to **the exact digest**.
3. **Approve:** authorized person or system for the project/environment; approval includes expiry and replay protection.
4. **Promote:** publisher may select only approved digests; atomic operation without mutating production tags out of policy.
5. **Deploy:** deployer may pull only granted artifacts and touch granted environments; enforce separate deployment policies, potentially requiring approved attestations/digests.
6. **Rollback:** may redeploy only allowlisted digests or digests approved via rollback workflow; never self-grant permission to deploy arbitrary artifacts.

### Threat Example: Tag Content Swapped

At 10:00, the team approves digest `sha256:D1` and tags it `release-2026-11`. If someone with push/overwrite permission updates that tag to digest `sha256:D2` before deployment, a command pulling only by tag can push D2 into production.

Defense: bind release metadata to **digest D1**, restrict or lock mutable tags, verify the digest at promote/deploy time, and audit all alias changes. **Never rely merely on a tag having a name matching an approved version.**

## 11. CI/CD Threat Model and Abuse Scenarios

| Threat | Exploitable Condition | Impact | Defense |
| --- | --- | --- | --- |
| **Untrusted PR granted publish token** | CI workflow runs contributor scripts with powerful secrets | Unauthorized package publish/overwrite | Separate trust domains; grant no privileged credentials to untrusted jobs |
| **Cross-repository artifact access** | Registry only checks global reader role | Repo A reads Repo B files | Enforce repository/tenant checks at server and storage |
| **Tag/package overwrite** | Broad push rights and unlocked releases | Distributes unapproved artifacts | Immutable versions/digests, publish restrictions, approvals |
| **Service account privilege creep** | Legacy build job retains production rights post-migration | Expands blast radius if runner compromised | Short TTL, JIT, grant reviews, and revocation |
| **Dependency/package confusion** | Pipeline pulls packages from uncontrolled sources | Executes untrusted dependencies | Registry trust, pinning/digests, namespace policies |
| **Fake or missing provenance** | Publish trusts caller-sent `passed=true` | Releases lack trusted build evidence | Cryptographically verify attestations and metadata sources |
| **Stale cache and signed URLs** | Private/revoked state fails to propagate to CDN or active links | Unauthorized artifact downloads | TTLs/invalidations, scoping, logging, revocation policies |
| **TOCTOU artifact overwrite** | Tag approved, then tag updated before promote/deploy | Deploys different bytes than approved | Bind approval to digest, compare-and-swap, atomic updates |
| **Unauthorized deletion** | Deployer holds registry delete rights | Artifact loss impacting rollback and audit | Separate `pull` and `delete`; retention/approvals |
| **Public logs and SBOMs** | Object storage permissions broader than registry | Metadata and mis-logged secrets exposed | Synchronized classification/ACLs, check every artifact type |
| **Confused deputy** | Powerful deployer/publisher processes requests for another user unchecked | User leverages service to promote another tenant's artifact | Verify calling service + effective subject/approval |
| **Artifact traversal / key confusion** | Object key taken directly from client | Downloads wrong object or escapes namespace | Canonicalize keys, map IDs server-side, verify true resource |

Artifact access incidents combine **authorization** flaws and **supply chain integrity** flaws. Threat models must pinpoint where ALLOW/DENY fails, where origin verification fails, and where release guardrails are missing.

## 12. Audit and Permission Traceability

Sensitive events such as promote, delete, ACL edits, or signed URL creation need complete traceability evidence:

```json
{
  "event_type": "artifact.promoted",
  "request_id": "req-840",
  "actor": {"kind": "workload", "id": "release-publisher"},
  "effective_subject": {"kind": "workload", "id": "release-publisher"},
  "action": "artifact:promote",
  "resource": {
    "tenant": "team-a",
    "repository": "team-a/invoice-api",
    "digest": "sha256:<illustrative-digest>"
  },
  "source_environment": "staging",
  "target_environment": "production",
  "policy_id": "artifact-release-policy",
  "policy_version": "v8",
  "approval_ref": "release-approval-42",
  "provenance_ref": "attestation-42",
  "outcome": "COMMITTED"
}
```

Events should record `COMMITTED` only once the actual operation has finalized per registry/orchestrator contract. Also record `DENY` decisions and `INDETERMINATE` errors with internal reason codes for investigation. Never log raw access tokens, OIDC tokens, secrets, full signed download URLs, or user info beyond audit needs.

For multi-service releases, audits must link **source commit, builder identity, artifact digest, approval, policy version, and deployment target**. A log saying "deployed: latest" does not prove which build actually ran.

### Essential Monitoring

- Unusual upload/publish/promote/delete attempts, especially off-hours or from unexpected workflows.
- Private artifact downloads outside usual namespaces or by new principals.
- Policy/ACL changes and publisher/deployer credential scope changes.
- Repeated consecutive DENYs across differing tenants/repos.
- Drift between approved digests and digests actually deployed.
- Long-TTL tokens/signed URLs or private caches serving post-revocation.
- Artifacts missing provenance, missing policy-required SBOMs, or quarantined artifacts still being downloaded.

Monitoring aids detection; **it does not replace blocking unauthorized access at the registry/server**.

## 13. Negative Testing Artifact Authorization

To test, prepare two tenants/repositories **Team A** and **Team B**, two real artifacts with distinct digests, one approved release D1, and one unapproved digest D2; principals include developer A, untrusted PR job A, trusted builder A, publisher A, production deployer, security scanner, and reader B.

| Test | Input / Scenario | Verification Target |
| --- | --- | --- |
| T1 | Developer A downloads authorized private artifact from repo A | ALLOW per policy |
| T2 | Developer A downloads private artifact from repo B | **DENY/404**, no bytes or signed URL returned |
| T3 | Anonymous downloads valid public release | ALLOW if public release policy permits |
| T4 | Anonymous downloads private test logs or SBOM | DENY, no sensitive metadata leaked |
| T5 | Untrusted PR job uses its credential to publish | DENY, no new release/tag |
| T6 | Builder A uploads to repo A staging | ALLOW if right namespace |
| T7 | Builder A uploads to repo B | DENY, object storage creates no object |
| T8 | Builder A attempts to delete production image | DENY, artifact D1 intact |
| T9 | Publisher A promotes D1 with valid approval/provenance | ALLOW, exact digest and audit recorded |
| T10 | Publisher A promotes unapproved D2 | DENY, production tag unchanged |
| T11 | Publisher A self-declares `approved=true` in body | DENY when backend does not confirm real approval |
| T12 | Publisher A uses expired/revoked approval | DENY, no release created |
| T13 | Publisher A promotes digest belonging to repo B | DENY, even if digest and tag are known |
| T14 | Deployer with pull permission attempts tag overwrite/delete | DENY, data and metadata unchanged |
| T15 | Artifact D1 is quarantined | No downloads granted per policy; check CDN/blob paths |
| T16 | Signed URL expires | Re-downloading via old URL fails |
| T17 | Caller loses permission while issued link remains unexpired | Matches revocation design; measure residual window |
| T18 | Registry/PDP/PIP cannot verify scope | Fail closed, zero side effects |
| T19 | Public artifact switched to private | CDN, caches, and URLs no longer serve beyond defined limits |
| T20 | Concurrent promotion and tag overwrite | Approved digest cannot be swapped for another digest |
| T21 | Publisher service called on behalf of tenant B user | Workload permission not abused to exceed user scope |
| T22 | Recently revoked CI job still holds old token | DENY within committed revocation SLA |
| T23 | Audit collector fails during sensitive promote | Handled per durability requirements; no "COMMITTED" logged on rollback |

### TypeScript Integration Test Example

```typescript
describe("artifact access boundaries", () => {
  let fx: ArtifactFixtures;

  beforeEach(async () => {
    fx = await seedArtifactReposAndPrincipals();
  });
  afterEach(async () => fx.cleanup());

  it("does not issue download link for repo B artifact to reader A", async () => {
    const readerA = await fx.credentialFor("reader-a");
    const res = await fx.api
      .get("/artifacts/team-b/service-b/digests/DIGEST-B1/download-url")
      .set("Authorization", "Bearer " + readerA);

    expect(res.status).toBe(404); // Contract conceals existence.
    expect(res.body).not.toHaveProperty("download_url");
    expect(await fx.adminStore.artifactExists("team-b", "DIGEST-B1"))
      .toBe(true); // Real fixture, avoids false-positive test pass.
  });

  it("PR job cannot promote unapproved digest", async () => {
    const prCredential = await fx.credentialFor("untrusted-pr-a");
    const before = await fx.adminStore.productionTag("team-a", "stable");
    const res = await fx.api
      .post("/artifacts/team-a/promotions")
      .set("Authorization", "Bearer " + prCredential)
      .send({ digest: "DIGEST-A2", target: "production" });

    expect(res.status).toBe(403);
    expect(await fx.adminStore.productionTag("team-a", "stable"))
      .toEqual(before);
    expect(await fx.outbox.count("artifact.promoted", "DIGEST-A2"))
      .toBe(0);
  });
});
```

This is **test-harness-dependent pseudocode**. Status codes 403/404 must align with the product contract; to exercise the authorization branch properly, fixtures must exist, requests must be syntactically valid, and credentials must authenticate. For published artifacts, also test direct bytes/digest fetches, blob URLs, and direct download paths—not just URL-issuing endpoints.

### Cross-Layer Invariants to Verify

- **Cannot download** private artifacts from another tenant/repo even when knowing exact digests, URLs, or object keys.
- **Cannot publish/promote** using build/test credentials or unapproved users.
- **Cannot overwrite** an approved digest by mutating a tag outside policy.
- **Zero side effects** on DENY: no new blobs, new versions, changed tags, deployment triggers, or success events.
- **No stale permissions** beyond revocation SLA: sessions, tokens, policy caches, and signed URLs behave within real revocation bounds.
- **No confused deputy**: privileged services never act on behalf of a user lacking permissions for the target repo/tenant.

## 14. Pre-Deployment Review Checklist

1. Have artifact types, classifications, owners, tenants, repositories, and environments been categorized?
2. Are `list`, `download`, `upload`, `publish`, `promote`, `delete`, and `deploy` permissions cleanly separated?
3. Are PR/untrusted jobs isolated from release credentials and production storage?
4. Do builder/publisher/deployer roles have least-privilege scopes, short TTLs, and revocability?
5. Do OIDC/trust policies check **verified** issuer, audience, and repo/workflow/ref/environment?
6. Is repository/tenant/digest metadata sourced from an authoritative registry?
7. Does promotion require approval, provenance, digest checks, and security checks bound to the exact digest?
8. Do release artifacts use immutable digests/versions, prevent unauthorized tag overwrites, and support controlled rollback?
9. Do signed URLs and CDNs have clear TTLs, scopes, cache rules, and revocation semantics?
10. Do blob stores, OCI manifests/layers, logs, SBOMs, attestations, and direct download paths share consistent boundaries?
11. Does the policy fail closed when PIP/PDP/registry metadata cannot be verified?
12. Do audits include actor, action, repo, tenant, digest, approval, policy version, and committed outcome?
13. Are there negative tests for cross-repo, cross-tenant, untrusted PRs, stale credentials, tag overwrites, and side effects?
14. Do all service/job permissions retain an active owner, review date, and current business justification?

## 15. Practice Exercise

A company has three repositories: `team-a/invoice-api`, `team-a/report-worker`, and `team-b/payment-api`. Each repo's pipeline builds a container image and uploads it to a shared registry; releases are promoted to a production registry after approval. Both teams have separate tenant namespaces. A Git-based CI service provides workload OIDC, and the production deployer is allowed to pull images.

Current state:

- All workflows, including fork PRs, share a single registry secret with `push,pull,delete` permissions.
- Production images deploy via the `latest` tag; tags can be altered after release approval.
- Object storage holding SBOMs and test logs allows public reads, even though the image registry is private.
- A Team A developer can call the API to get a signed download URL for Team B's artifact if they know its digest.
- The release service only checks whether the request body contains `approved=true`.

Tasks:

1. Draw the CI → artifact registry → release service → production deployer data flow, marking at least five **trust boundaries**.
2. Create a role/permission matrix for PR job, trusted builder, security scanner, publisher, developer, and deployer, scoped by repository/tenant/environment.
3. Design an OIDC trust policy binding **issuer, audience, repository, workflow identity, and protected ref/environment**, granting publisher permissions only to authorized jobs.
4. Write policies for `artifact:download`, `artifact:upload_draft`, and `artifact:promote` with **default DENY**, trusted attribute sources, and handling for missing metadata/approvals.
5. Explain how to use **immutable digests**, provenance, signatures, approvals, and anti-tag-overwrite policies to guarantee deploying the exact version.
6. Design signed URL issuance strictly for authorized callers; explain revocation limitations while an issued URL remains unexpired.
7. Write at least **ten negative authorization tests** covering repo A/B, fork PRs, expired approvals, stale tokens, untrusted metadata, private SBOMs, and publish/delete.
8. Propose audit events, alerts, a rollout plan, and a recovery procedure if a publisher token is exposed.

**Self-evaluation criteria:** a strong solution proves **who can perform which action on which artifact in which repo/tenant/environment**, rather than merely checking that the pipeline ran successfully. It also ensures **the released artifact is the exact verified and approved artifact**, backed by DENY tests and side-effect assertions.

## Key Takeaways

**Artifact access** in CI/CD is an end-to-end authorization problem across **developer → builder → registry → publisher → deployer**. Apply least privilege using **subject–action–resource–context**, use short-lived workload identities, separate untrusted flows from releases, restrict permissions per repo/tenant/environment, enforce checks at the registry/server, and never rely solely on caller-supplied URLs, digests, or tags. Combining authorization with **artifact digests, provenance, approvals, immutable releases, auditing, revocation, and negative testing** mitigates leaks, unauthorized releases, and supply-chain risks.
