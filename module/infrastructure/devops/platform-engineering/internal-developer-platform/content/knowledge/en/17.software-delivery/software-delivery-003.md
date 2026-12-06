# Managing Registries, Publishing Permissions, and Artifact Pull Permissions

A developer has just completed a change in <code>booking-api</code>. The CI pipeline runs tests successfully, builds an OCI image, and prepares to release it to staging. The next question is not merely "where is the image?"—it is: **who is allowed to publish it, who is allowed to pull it, who can overwrite tags, which environments may run this digest, and how do we prove the pulled artifact matches what was verified?**

In an **Internal Developer Platform (IDP)**, the artifact registry sits at the intersection of **build**, **software supply chain**, and **runtime deployment**. Misconfiguration carries high impact: a workflow from an untrusted pull request overwriting a production image, one team reading another team's proprietary package, a cluster sharing an overly broad credential, or cleanup jobs deleting an image needed for rollback.

This lesson belongs to the **Software Delivery** chapter in the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module's goal is to design an IDP as an internal product helping developers self-create services, provision resources, and deploy along golden paths—combining service catalogs, templates, self-service APIs, guardrails, platform operations, and developer experience measurement. Here, we design the **registry as a platform product with clear contracts and permission boundaries** rather than a server address where anyone can push or pull arbitrarily.

The object types, commands, and endpoints prefixed with <code>idp.example</code> in this lesson are **reference models**, not official APIs of OCI registries, Kubernetes, or cloud providers. Concrete behavior must be verified against actual registries, clients, and runtimes.

> **Principle:** An artifact can only be considered ready for use when it has a **trusted content identity**, **verified source and evidence**, **precise distribution permissions**, and **controlled retention/deletion policies**. A successful publish does not mean everyone can pull it, nor does it mean the artifact is permitted in production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the registry's role along the **source → build/test → artifact → release → deployment** path.
2. Distinguish **artifact repository**, **namespace**, **registry instance**, **artifact record**, **tag**, **digest**, and **release eligibility**.
3. Design separate permissions for **push/publish**, **pull/read**, **promote/copy**, **retag**, **delete**, **manage policy**, and **registry administration**.
4. Distinguish developer, CI workload, CD controller, and runtime workload identities when issuing credentials.
5. Define tenant/team/environment boundaries and prevent principals from publishing or pulling artifacts outside their scope.
6. Establish artifact immutability, digest verification, provenance, SBOMs, and signature policies.
7. Design **build once, deploy the same artifact** promotion without creating gate-bypassing release paths.
8. Handle runtime pull permissions, short-lived tokens, credential rotation, caches, mirrors, and outages.
9. Design retention, garbage collection, legal holds, replication, audits, backups, and recovery capabilities.
10. Measure registry reliability, pull success, policy denials, publish latency, costs, and developer friction.
11. Build negative tests, incident runbooks, and a self-service journey for <code>booking-api</code>.

## 2. Running Scenario: Releasing booking-api

Suppose an organization has:

- **System** <code>rental-core</code>, **Service** <code>booking</code>, **Component** <code>booking-api</code>, owned by <code>team-rentals</code>.
- Existing CI integrated by the platform, running builds/tests and publishing artifacts from protected branches.
- An internal registry serving OCI images for multiple teams, potentially alongside other package types.
- Staging/production using CD or GitOps controllers deploying specific digests.
- Security policies requiring trusted build sources and environment-appropriate evidence.
- Production runtimes pulling images through scoped authorized identities, never using CI publish credentials.

A journey model:

~~~mermaid
flowchart TD
    DEV["Developer / Source commit"] --> CI["Trusted CI build + tests"]
    CI --> GATE["Build and supply-chain policy"]
    GATE -->|"Allowed"| PUSH["Scoped publishing identity"]
    PUSH --> REG["Artifact registry: repository booking-api"]
    REG --> RECORD["Artifact catalog: digest + evidence"]
    RECORD --> STAGE["Staging release approval"]
    RECORD --> PROD["Production release gate"]
    STAGE --> CD1["CD staging: pull identity"]
    PROD --> CD2["CD production: pull identity"]
    CD1 --> RUN1["Staging workload"]
    CD2 --> RUN2["Production workload"]
    REG --> CD1
    REG --> CD2
~~~

Responsibilities to distinguish:

- **Developer/team-rentals:** source code, tests, dependencies, and authorized release decisions.
- **Trusted CI:** builds artifacts from verified sources and publishes to the designated namespace.
- **Registry:** stores bytes, storage metadata, and object read/write authn/authz enforcement.
- **Release service/policy:** decides which digests are eligible for staging/production.
- **CD/runtime:** pulls only authorized, approved artifacts and confirms rollout.
- **Platform registry operator:** availability, namespace policy, backups, replication, quotas, incidents, and retention.
- **Security owner:** trust roots, signing, exceptions, vulnerability/attestation policies.

If everyone shares a single <code>registry-admin</code> account, it becomes impossible to tell who published what, revoke individual access, or preserve any of these boundaries.

## 3. What a Registry Is—and What It Is Not

An **artifact registry** is a service that stores and distributes artifacts with addresses, identities, permissions, and lifecycle policies. It may store container images, OCI artifacts, or protocol-specific packages; not every registry supports the same artifact types or metadata capabilities.

| Object | Function | What must not be inferred |
| --- | --- | --- |
| **Registry instance/service** | Storage endpoint, API, and admin control plane | Not a developer-owned service |
| **Namespace/project** | Organizational and policy scope for artifacts | Does not automatically guarantee full physical isolation |
| **Artifact repository** | Collection of artifacts sharing a logical name | Not synonymous with a Git repository |
| **Artifact manifest/index** | Describes content or platform variants | Not proof of a trusted build |
| **Digest** | Content-addressed identity of a specific object | Does not by itself prove safety or authorization to run |
| **Tag** | Convenient reference name; mutable unless locked | Not inherently an immutable identity |
| **Artifact record** | Catalog metadata linking source, build, digest, evidence | Does not replace the registry as byte custody |
| **Release record** | Decision allowing a digest in a given scope | Does not mean already deployed |
| **Deployment record** | Intent and observed runtime revision | Does not make an artifact trusted merely because it ran |

Example image reference by registry/repository/tag:

~~~text
registry.internal.example/org-rental/booking-api:release-1.4.0
~~~

Reference by digest:

~~~text
registry.internal.example/org-rental/booking-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
~~~

These strings are **illustrative examples**, not real artifacts. A digest identifies a specific object by protocol/content. For multi-platform images, distinguish the **image index** digest from component manifest digests; never equate a single platform manifest digest with the entire image index digest.

### 3.1. Three Problems a Registry Must Solve

1. **Integrity:** clients receive bytes matching the trusted reference.
2. **Access control:** principals hold the exact read/write/delete rights for the accessed scope.
3. **Distribution and lifecycle:** artifacts can be published, discovered, pulled, retained, mirrored, and revoked per contract.

Build and runtime layers must enforce their own policies as well; a registry alone cannot evaluate every condition required to run in production.

### 3.2. Registry Differs from Artifact Catalog

The registry confirms blobs/manifests/digests exist. The catalog records which component owns an artifact, which commit/profile built it, its owner, attached reports/signatures/SBOMs, and which release policies approved it. Both must **reconcile**—never treat a catalog record as proof that bytes still exist in the registry.

## 4. Object Model and Relationships

~~~mermaid
erDiagram
    TEAM ||--o{ COMPONENT : owns
    COMPONENT ||--o{ BUILD_RUN : built_in
    BUILD_RUN ||--o{ ARTIFACT_RECORD : produces
    REGISTRY_INSTANCE ||--o{ ARTIFACT_REPOSITORY : hosts
    ARTIFACT_REPOSITORY ||--o{ ARTIFACT_RECORD : stores
    ARTIFACT_RECORD ||--o{ EVIDENCE : attested_by
    ARTIFACT_RECORD ||--o{ RELEASE_RECORD : allowed_by
    RELEASE_RECORD ||--o{ DEPLOYMENT : used_by
    PRINCIPAL ||--o{ REGISTRY_GRANT : receives
    ARTIFACT_REPOSITORY ||--o{ REGISTRY_GRANT : scoped_to
~~~

### 4.1. Identifiers to Keep Separate

- <code>componentRef</code>: logical component identifier.
- <code>buildRunId</code>: a single CI execution; the same commit may be retried/rebuilt.
- <code>artifactRecordId</code>: catalog record linking artifact and evidence.
- <code>repositoryRef</code>: artifact repository within the registry.
- <code>artifactDigest</code>: content identifier of bytes/manifest.
- <code>releaseId</code>: a usage/promotion decision.
- <code>deploymentId</code>: a rollout to an environment.
- <code>principalRef</code>: authorized workload/user identity.
- <code>grantId</code>: a scoped permission grant with its own lifecycle.

One source commit can yield multiple build runs; one build run can produce multiple artifacts (image, migration bundle, chart); one digest can serve multiple releases or deployments. Never use a tag as the primary key across records.

### 4.2. An Artifact Can Be Shared Without Granting Shared Publish Rights

Team notification may be granted **pull** access to a library package published by team rentals, without permission to **push** new versions into rentals' namespace. Sharing requires a **distribution policy**, never automatically opening write access to consumers.

### 4.3. Data Owners Differ from Registry Operators

The platform team operates the registry, yet does not become the business owner of every artifact. Component teams own quality and release lifecycles; security owns trust criteria; operators own storage and recovery services.

## 5. Actions Requiring Separate Permissions

A major mistake is collapsing all permissions into <code>registry:read</code> and <code>registry:write</code> without defining concrete effects.

| Action | Meaning | Who is typically permitted? |
| --- | --- | --- |
| **List/discover** | Find repositories/tags/metadata | Users authorized to read catalog/scope |
| **Pull/read** | Download manifests, blobs, packages | CD/runtimes, authorized developers |
| **Push/upload** | Upload new blobs/manifests to a repository | Trusted CI publishing identity |
| **Tag/retag** | Move an alias pointing to a digest | Trusted release process per policy |
| **Promote/copy** | Authorize/copy an artifact to another scope | Authorized release service |
| **Delete** | Remove tags/manifests or request cleanup | Lifecycle service/operator with guardrails |
| **Manage grants** | Issue/revoke read/write access | Authorized registry access controller/administrator |
| **Manage policy** | Edit immutability, retention, scanning | Platform/security policy owner |
| **Admin registry** | Configure system, storage, replication | Dedicated operators |
| **Read audit/security evidence** | Investigate history and decisions | Owner/operator/security per scope |

A principal allowed to push **does not automatically** hold rights to delete immutable releases or alter retention. A runtime allowed to pull **does not automatically** hold rights to list every repository.

### 5.1. Repository Creation Differs from Push Permission

Developers can self-request an artifact repository via templates, while the **platform provisioner** creates the namespace/repository after validating owner, naming, tenant, and quota. Afterward, the CI workload receives push permission scoped to that exact repository. There is no need to grant registry project-admin to every developer.

### 5.2. Read Access Also Needs Policy

Artifacts can contain proprietary code, source maps, symbols, internal binaries, or unreleased details. "Pull-only" is not harmless. For cross-team, cross-tenant, or third-party runner/CD access, verify **purpose, trust boundary, and redistribution risk**.

## 6. Identity Model: Who Publishes and Who Pulls?

A secure journey separates multiple identities:

| Principal | Role | Typical registry permissions |
| --- | --- | --- |
| **Human developer** | Author code, request builds, observe | Read within scope; no default release push |
| **Untrusted PR CI job** | Validate untrusted code | No production registry write; restricted pull if needed |
| **Trusted CI publish job** | Publish artifacts after checks | Push to designated repository; no admin |
| **Release/promotion service** | Verify and promote digests | Read source, write/promote to approved target |
| **CD controller** | Deploy authorized revisions | Read artifacts within environment scope |
| **Runtime/node pull identity** | Pull layers when running workloads | Read specific repository/scope; no push |
| **Registry operator** | Maintain storage/service | Operational admin per procedure |
| **Security verifier** | Validate evidence/trust | Read required metadata/artifacts/evidence |
| **Incident responder** | Break-glass per ticket | Temporary scoped/audited access |

### 6.1. Knowing a URL Never Grants Access

Knowing <code>registry.internal.example/org-rental/booking-api</code> or a digest does not grant pull permission. The registry and all associated caches/mirrors must **enforce authn/authz**; proxies must never expose private repositories publicly just because they cache on an internal domain.

### 6.2. CI Publish Identity Differs from Runtime Pull Identity

If a Kubernetes cluster or CD runner holds credentials able to **push**, compromising a workload could allow artifact tampering. Separate these permissions even when tokens hit the same registry endpoint.

### 6.3. Registry Operators Are Not Default Service Owners

Operators manage system health, quotas, replication, and incidents; reading sensitive artifact contents must follow least privilege, logging, and separation of duties. Never cite "infrastructure ownership" to bypass data boundaries.

## 7. Designing Scoped and Conditional Authorization

An authorization decision can be modeled as:

~~~text
ALLOW(action, principal, repository, artifact, context) when:
  principal is authenticated and active;
  principal holds entitlement for action at this scope;
  repository and tenant fall within valid boundaries;
  environment/trust level meets policy;
  artifact/build provenance passes gates if required;
  resource lifecycle permits the operation;
  quota/rate-limit/storage policies are not violated;
  valid approval/exception exists if required by operation.

DENY by default if these conditions cannot be proven.
~~~

### 7.1. Common Granularity Levels

- Registry instance.
- Project/namespace/tenant.
- Repository.
- Artifact reference/digest.
- Specific action: pull, push, delete, manage.
- Context: environment, source trust, CI profile, issuer, expiry, network boundary.

Not every registry supports **native per-digest authorization**. When a backend lacks that capability, the IDP can separate repositories, place a token-issuing proxy in front, or enforce through release/promotion flows. Test actual backend behavior—never mistake a portal policy document for real enforcement.

### 7.2. Centralized Permissions and Provider Permissions Must Match

The IDP might say a caller cannot push, yet a CI identity holding a wildcard registry token can still push directly. In that case, the guardrail exists only in the UI. Sync entitlements to the registry/token issuer, test with real principals, and detect drift.

### 7.3. Illustrative Grant Model

~~~yaml
# Internal permission contract, not a native registry policy
apiVersion: idp.example/v1
kind: RegistryGrant
metadata:
  id: grant-booking-api-ci-publish
  tenant: org-rental
spec:
  principalRef: workload-identity:org-rental/booking-api-protected-build
  repositoryRef: artifact-repo:org-rental/booking-api
  actions:
    - push
    - pull
  constraints:
    sourceTrust: protected-branch
    buildProfileRef: build-profile:go-http-v3
    maxCredentialTtlMinutes: 30
    deleteAllowed: false
  ownerTeamRef: team:org-rental/team-rentals
status:
  phase: Active
  observedGeneration: 1
  conditions:
    - type: ProviderPolicyApplied
      status: "True"
      reason: RegistryPermissionVerified
~~~

<code>sourceTrust</code> must be verified via trusted identity/claims and CI attestations, not a string self-reported by the job. Duration values are illustrative examples, not universal standards.

## 8. Namespaces, Tenancy, and Isolation

A multi-team registry needs clear **naming conventions**, **entitlements**, and **quotas**.

### 8.1. An Example Naming Model

~~~text
registry.internal.example/
  org-rental/
    booking-api
    notification-worker
    reporting-job
  org-platform/
    approved-build-tools
    base-images
~~~

Namespaces can be partitioned by tenant/team or environment depending on governance. Path names **do not enforce isolation on their own**; real access control resides in registry authz and infrastructure layers.

### 8.2. Boundaries to Evaluate

| Boundary | Risk | Mitigation |
| --- | --- | --- |
| **Team** | Team A overwrites Team B's image | Repository-scoped publish grants |
| **Tenant/business unit** | Reading/pulling confidential packages | Tenant isolation and read ACLs |
| **Environment** | Dev job alters production artifact | Trusted sources, promotion gates, scoped targets |
| **CI trust level** | Fork PR obtains publish token | Separate untrusted/trusted jobs |
| **Artifact type** | Unscanned packages/plugins executed | Policies by media type/capability |
| **Network** | Registry endpoint exposed outside allowed zones | TLS, network restrictions, auth |
| **Storage/capacity** | One team fills backend storage | Quotas, alerts, cleanup policies |
| **Operations** | One user deletes a shared project | Admin separation, approvals, audit |

### 8.3. Are Environment-Specific Repositories Necessary?

Two common options:

- **Single immutable repository, promotion via release metadata/entitlement:** staging and production pull the same digest without copying bytes.
- **Separate repositories per trust zone/environment:** promotion copies/replicates verified artifacts from build zones to production zones with stricter access policies.

Choose based on backend capabilities, network/compliance needs, and release model. Even with separate repositories, preserve **build once**: promotion transfers **verified identical content**, never rebuilding from branches. If a registry rewrites manifests and alters digests, verify content, record the new identity explicitly, and regenerate/re-verify evidence; never assume digests stay identical across every copy tool.

## 9. Artifact Publishing Flow from Trusted CI

A typical publish flow:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant CI as Trusted CI
    participant IDP as IDP Access/Policy
    participant REG as Artifact Registry
    participant VERIFY as Verifier/Catalog
    Dev->>CI: Merge protected commit
    CI->>CI: Build + tests + package
    CI->>IDP: Request publish entitlement by build identity
    IDP->>IDP: Validate component, branch, profile, policy
    IDP-->>CI: Scoped short-lived credential / token reference
    CI->>REG: Push blobs and manifest
    REG-->>CI: Manifest digest and publish result
    CI->>VERIFY: Test/evidence refs + claimed digest
    VERIFY->>REG: Verify manifest digest/object
    VERIFY->>VERIFY: Check provenance/signature/SBOM policy
    VERIFY-->>IDP: ArtifactRecord Published/Verified
    IDP-->>Dev: Artifact digest, status, and diagnostics
~~~

Check ordering may vary: some policies publish to a **quarantine repository** first before scanning/verifying and promoting; others scan during build before pushing to a trusted repository. Choose a model with **no bypasses** and define clear meanings for <code>Published</code>, <code>Verified</code>, and <code>ReleaseEligible</code>.

### 9.1. Where Are Publish Gates Enforced?

1. **Pre-build/publish admission:** is caller/team/component authorized for the repository?
2. **Trusted source:** commit/repository verified, not an untrusted PR.
3. **Build/test quality:** profile and required checks pass.
4. **Credential issuance:** only trusted CI workloads receive narrowly scoped publish tokens.
5. **Registry enforcement:** tokens cannot push outside their namespace or delete artifacts.
6. **Post-publish verification:** digest, bytes, and evidence are reconciled.
7. **Release gate:** independent policy decides where the artifact may deploy.

Never let developers set <code>testsPassed: true</code> or <code>signatureVerified: true</code> when creating artifact records.

### 9.2. Disallow "Push from Laptop" to Release Repositories by Default

Developers can build locally for debugging, but **release namespaces** should only accept artifacts from trusted pipelines or a governed exception process. If developer-pushed test artifacts are needed, isolate them in a separate sandbox scope with explicit quotas/retention—never equate them with trusted release artifacts.

### 9.3. Registry Write Credentials Must Never Live in Source Repos

Never commit plaintext tokens to Git, bake them into images, or print them in job logs. Prefer workload identities/short-lived tokens scoped by repository/action, or organization-approved credential mechanisms with rotation, revocation, and audit.

## 10. Immutable Identity: Tags, Manifests, and Digests

Tags like <code>latest</code>, <code>main</code>, and <code>staging</code> are convenient for humans, yet mutable in what they point to.

~~~text
T0: booking-api:staging → digest A
T1: booking-api:staging → digest B
T2: a runtime using cache may still run digest A

Identical tags do not prove all workloads run the same bytes.
~~~

For traceable deployments, resolve and persist the **approved digest**.

### 10.1. Release Tag Rules

- Distinguish **mutable** tags (e.g., <code>dev</code>) from **immutable** tags (e.g., release tags).
- Test that the registry actually enforces immutability—do not leave it on paper.
- Any alias/tag change must audit old digest → new digest.
- Deployments should pin digests once approved by release policy.
- If the registry grants separate delete permissions for tags/manifests, understand GC effects and recovery steps.

### 10.2. What Does a Digest Prove?

A digest lets clients verify received bytes match the addressed content. It **does not by itself prove**:

- The source commit was reviewed.
- A trusted builder created it.
- Dependencies have no vulnerabilities.
- Test suites passed.
- The artifact holds production approval.

Those guarantees require provenance, test evidence, SBOMs, signatures/attestations, and policy.

### 10.3. Multi-Architecture Images

An OCI index may reference manifests for <code>linux/amd64</code>, <code>linux/arm64</code>, etc. The release identity may be the **index** digest while runtimes pull the platform-specific manifest. Ensure all approved platforms carry required evidence; never test one architecture and claim the entire index is verified.

## 11. Artifact Records and Sources of Truth

A catalog record may look like:

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: artifact-booking-api-build-381
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  artifactType: oci-image
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  build:
    buildRunRef: build-run:org-rental/build-381
    buildProfileRef: build-profile:go-http-v3
  registry:
    repositoryRef: artifact-repo:org-rental/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    sbomRef: sbom:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
status:
  phase: Published
  lastVerifiedAt: "2026-12-01T08:30:00Z"
  conditions:
    - type: RegistryObjectExists
      status: "True"
      reason: DigestVerified
    - type: ReleasePolicySatisfied
      status: "Unknown"
      reason: PromotionNotEvaluated
~~~

The catalog record is a **projection/logical decision**. Only the live registry confirms the object still exists; the verifier confirms evidence/trust; the release service decides promotion; the runtime confirms digest deployment. Never collapse everything into a single Boolean <code>available</code>.

### 11.1. Track Desired, Effective, and Observed Values

- **Desired:** build requested publishing artifact type X to repository Y.
- **Effective:** platform approved target Y, build profile policies, and quotas.
- **Observed:** manifest digest D exists and registry confirms; signatures/evidence confirmed separately by verifier.

If a pipeline exits zero yet registry lookup cannot find D, never report <code>Published=True</code> from exit code alone.

### 11.2. An Artifact Record Does Not Replace Tag History

Retain tag → digest audit history with timestamps, CI run IDs, and actors. During investigations, a tag may have moved since deployment; **deployment records must capture the digest resolved at execution time**.

## 12. Artifact Pull Permissions at Deployment and Runtime

Access typically involves two stages:

1. **Deployment admission/CD:** verify the digest is permitted for the target environment.
2. **Runtime pull:** the actual node/runtime or workload identity downloads manifests/layers using real credentials and network paths.

Both must succeed, yet they **differ**. A CD controller might read metadata fine while runtime nodes lack registry pull access—resulting in a merged GitOps PR and approved release stuck in <code>ImagePullBackOff</code> or equivalent.

### 12.1. Least-Privilege Runtime Permissions

| Principal | Should have | Should not have |
| --- | --- | --- |
| Staging runtime pull identity | Pull permitted repository/digest for staging | Push/delete/admin or broad production reads |
| Production runtime pull identity | Pull approved production release artifacts | Build/publish roles, cross-tenant reads |
| CD controller | Verify/resolve release and deployment metadata | Unnecessary registry admin |
| Developer CLI | Pull debug artifacts per permissions and data policy | Pull arbitrary private images of other teams |
| Shared build runner | Pull trusted base images/dependencies | Pull unrelated release artifacts |

In Kubernetes, pulls may use node identities or imagePullSecrets/service accounts depending on infrastructure. Never assume Pod runtime identity automatically equals the image-pull identity; verify how the cluster/container runtime acquires credentials.

### 12.2. Using Pull Secrets

- Scope secrets to the exact namespace.
- Avoid sharing one cluster-wide wildcard secret when isolation is possible.
- Synchronize rotation with workload scheduling and caches.
- Never commit plaintext credentials into GitOps manifests.
- Monitor expired tokens, wrong scopes, or unreachable registries.
- Test fresh pods pulling without cached layers.

A deployment succeeding on a node with a cached image **does not prove** current pull permissions work. Test on clean nodes or cache-bypassing workflows when verifying access.

### 12.3. Using Digests in Deployments

~~~yaml
# Illustrative Kubernetes Deployment; excludes policies/probes
apiVersion: apps/v1
kind: Deployment
metadata:
  name: booking-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: booking-api
  template:
    metadata:
      labels:
        app: booking-api
    spec:
      containers:
        - name: booking-api
          image: registry.internal.example/org-rental/booking-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
~~~

This manifest alone cannot guarantee the digest is properly signed or authorized. CD/admission and the registry must enforce permissions, attestations, and runtime checks.

## 13. Release and Promotion Do Not Open Push Permissions

The desired flow:

~~~mermaid
flowchart LR
    CI["Trusted CI"] --> BUILD["Build/test image D"]
    BUILD --> PUB["Publish D to build repository"]
    PUB --> VERIFY["Verify digest + evidence"]
    VERIFY --> STAGE["Allow staging deployment of D"]
    STAGE --> TEST["Staging smoke/contract checks"]
    TEST --> PROD["Production promotion approval for D"]
    PROD --> PULL["Production runtime pull D"]
~~~

Promotion should only change the **eligibility/distribution scope** of an already-built, verified artifact. Never grant developers production push access or rebuild images just because environments differ.

### 13.1. Two Promotion Styles

**Policy-based promotion:** one immutable repository stores digest D; the release service records "D is production-eligible," and CD pulls/runs D once approved.

**Copy-based promotion:** artifact D is copied/mirrored from a build/trust zone to a target registry/repository. The promotion service must verify source D, target bytes/manifest, and matching evidence. If image rewriting or recompression alters the digest, maintain an **explicit verified equivalence mapping** rather than falsely claiming the same digest.

### 13.2. Trust Increases Step by Step

An artifact should not become <code>production-eligible</code> merely because a <code>prod</code> tag exists. The release service must check:

- Approved source commit and trusted build identity.
- Required tests/evidence bound to the exact artifact.
- Signatures/provenance verified against trust policy.
- Vulnerability/license gates per service class/environment.
- Valid deployment target/owner and approval.
- Artifact still exists, digest is unchanged, and it is not revoked/quarantined.

### 13.3. What If Policy Changes After Release?

A previously eligible digest may become noncompliant when a new vulnerability or compromised signing identity surfaces. The system must **reevaluate eligibility** and trigger notifications/incident workflows—without blindly deleting a production-running artifact before evaluating recovery and impact.

## 14. SBOMs, Provenance, Signatures, and Verification

These four concepts are related but not interchangeable.

| Evidence | Question it helps answer | What it does not prove alone |
| --- | --- | --- |
| **SBOM** | Which components/dependencies exist within scan scope? | Free of vulnerabilities |
| **Provenance** | Who/which engine built it, from which inputs? | That the builder is automatically trusted |
| **Signature** | Who signed the digest/statement; is it intact? | Whether policy accepts that signer |
| **Test report** | Which suites ran and what were the outcomes? | That unrun suites would pass |
| **Vulnerability scan** | Which flaws were detected at scan time? | Absence of unknown risks |
| **Release decision** | In which scopes is the artifact permitted by policy? | That runtime deployment succeeded |

### 14.1. Illustrative Attestation Subject

~~~json
{
  "subject": {
    "name": "registry.internal.example/org-rental/booking-api",
    "digest": {
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  },
  "predicate": {
    "sourceRef": "repository:org-rental/booking-api",
    "commit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
    "builderIdentity": "ci-builder:org-rental/trusted-pool",
    "profile": "build-profile:go-http-v3",
    "buildRunRef": "build-run:org-rental/build-381"
  }
}
~~~

This is a minimal representation, **not a complete standard attestation format**. In production, use tool-supported formats, issuers/trust roots, signature validation, subject digest, builder identity, and verification policies.

### 14.2. Signatures Must Be Checked at Decision Points

Signing in CI without verifying during promotion/deployment is insufficient. Conversely, forcing developers to manually inspect signatures creates unnecessary friction. The IDP should provide **policy-driven verification** with clear error codes and remediation steps.

### 14.3. Quarantine and Revocation

If an artifact is found untrustworthy, you can:

1. Mark it <code>Quarantined</code> in release policy/catalog.
2. Block **new promotions/deployments** and block pulls where policy requires and backend supports enforcement.
3. Locate active deployments running the digest and assess risk.
4. Coordinate replacement with a verified digest and check rollback options.
5. Delete bytes only when dependency/retention/forensic policies allow.

Do not assume flipping a catalog flag instantly stops every runtime pull, especially when images are cached on nodes. Reconcile registry enforcement with deployment/runtime policies.

## 15. Credential Lifecycle: Issue, Use, Revoke

Registry access must be managed as a credential product with a complete lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Authorized: Policy approved
    Authorized --> Issued: Credential generated
    Issued --> Active: Access verified
    Active --> Expiring: TTL nearing end
    Expiring --> Active: Rotated
    Active --> Revoked: Explicit revocation
    Expiring --> Expired: TTL elapsed
    Revoked --> [*]
    Expired --> [*]
    Requested --> Denied: Policy violation
~~~

### 15.1. Attributes of a Credential

- Principal/issuer/audience.
- Repository/namespace scope.
- Actions: read/pull, push, delete if genuinely required.
- TTL and rotation/revocation mechanism.
- Source identity claim: trusted CI, workload, user.
- Issuance timestamp, issuer, policy version.
- Audit references and anomaly alerts.

Depending on the registry, use IAM, workload federation, token services, robot accounts, or tightly controlled long-lived credentials. Never impose a single mechanism across providers with differing capabilities.

### 15.2. Token Services Must Not Ignore Repository Scope

With OCI Distribution/registry auth, token exchange relies on resource scopes and challenges. The authorization server must verify actual permissions **for every requested scope**—never blindly issue a token because a client asked for <code>repository:org-rental/*:push</code>.

### 15.3. Rotation Across Multiple Runtimes

Swapping a token in a secret store is **not enough** if nodes or CI runners still hold the old credential. Rotation requires:

1. Creating a new credential with exact scope.
2. Updating secret/identity distribution targets.
3. Verifying new jobs and pods pull successfully.
4. Revoking the old credential after an approved transition window.
5. Checking logs/metrics for principals still presenting the old token.
6. Auditing results and handling caches/leaks.

Never print new credentials in verification logs. Confirm rotation via pull success and secret-redacted telemetry.

## 16. Self-Service APIs for Registry Permissions

Portals and templates should not force developers into admin consoles to request repositories or pull credentials. A hypothetical set of endpoints:

~~~http
POST /api/v1/artifact-repositories
POST /api/v1/registry-grants
POST /api/v1/registry-grants/{grantId}:revoke
GET  /api/v1/artifact-repositories/{repositoryId}
GET  /api/v1/artifacts/{artifactRecordId}
POST /api/v1/releases:promote
GET  /api/v1/operations/{operationId}
~~~

These paths illustrate the IDP API, not the actual OCI Distribution API.

### 16.1. Requesting a Logical Repository

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRepositoryClaim
metadata:
  name: booking-api
spec:
  componentRef: component:org-rental/booking-api
  productRef: platform-product:org-rental/oci-registry-standard
  visibility: private
  retentionClass: service-release
  expectedArtifactTypes:
    - oci-image
~~~

The IDP verifies component/owner, tenant, class, quota, naming, and capabilities; the controller provisions the mapping in the registry. Developers **cannot arbitrarily pick** provider admin accounts, storage buckets, or encryption keys.

### 16.2. Requesting a Read-Only Grant for Runtime

~~~json
{
  "principalRef": "workload-identity:org-rental/staging-booking-puller",
  "repositoryRef": "artifact-repo:org-rental/booking-api",
  "actions": ["pull"],
  "environmentRef": "environment:org-rental/staging",
  "reason": "Deploy booking-api staging"
}
~~~

The server must verify that the principal actually belongs to that environment/component and that the caller is authorized. A service owner cannot grant access to arbitrary runtime principals simply by typing a ref.

### 16.3. Asynchronous Response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-registry-grant-02

{
  "operationId": "op-registry-grant-02",
  "grantId": "grant-staging-booking-pull",
  "phase": "Provisioning",
  "links": {
    "operation": "/api/v1/operations/op-registry-grant-02",
    "grant": "/api/v1/registry-grants/grant-staging-booking-pull"
  }
}
~~~

**Accepted is not Active.** The controller must verify backend policy/token delivery took effect. Clients monitor the operation/grant status and run a safe pull check if required by the product contract.

### 16.4. Never Return Plaintext Tokens in Resource Status

If the system issues machine credentials, use secure exchange mechanisms and bounded token references—never embed tokens in catalog responses or persistent logs. Status should describe permissions and verification sources without containing secrets.

## 17. Error Taxonomy and Handling

A good API returns clear error codes so developers know whether to fix permissions, fix source, or contact platform support.

| Illustrative code | When it occurs | Retry/next action |
| --- | --- | --- |
| <code>REPOSITORY_NOT_FOUND</code> | Repository missing or hidden by policy | Check ref/permissions; do not leak existence if unauthorized |
| <code>PULL_NOT_AUTHORIZED</code> | Principal lacks read grant | Request scoped entitlement |
| <code>PUBLISH_NOT_AUTHORIZED</code> | CI/user lacks push grant | Use trusted workflow or check role |
| <code>UNTRUSTED_BUILD_IDENTITY</code> | Job came from unapproved source/trust level | Run protected build |
| <code>ARTIFACT_TAG_IMMUTABLE</code> | Attempt to overwrite protected tag | Create a new release tag |
| <code>ARTIFACT_DIGEST_MISMATCH</code> | Data/evidence mismatches digest | Block, investigate integrity |
| <code>ARTIFACT_QUARANTINED</code> | Digest blocked by policy | Review security remediation |
| <code>RELEASE_POLICY_BLOCKED</code> | Missing evidence/approval | Check violations and next actions |
| <code>REGISTRY_QUOTA_EXCEEDED</code> | Storage/bandwidth quota exceeded | Safe cleanup or request quota |
| <code>TOKEN_EXPIRED</code> | Credential expired | Rotate/exchange token |
| <code>REGISTRY_RATE_LIMITED</code> | Request limit exceeded | Backoff, optimize pulls |
| <code>REGISTRY_UNAVAILABLE</code> | Backend/service failure | Bounded retry, platform incident |
| <code>PUBLISH_RESULT_UNKNOWN</code> | Timeout after upload, commit status unclear | Read/HEAD digest before retrying |
| <code>ARTIFACT_NOT_REPLICATED</code> | Target registry/mirror lacks digest | Track replication status, do not deploy early |
| <code>RETENTION_HOLD_ACTIVE</code> | Artifact cannot be deleted | Inspect deployment/hold references |
| <code>CROSS_TENANT_ACCESS_DENIED</code> | Invalid tenant scope | Check sharing workflow and approval |

Codes are **suggestions**, not HTTP standards. Map HTTP status consistently: 401 unauthenticated, 403 unauthorized (or 404 to prevent existence leakage), 409 conflict, 422 syntactically valid yet constraint-violating, 429 rate-limited, 5xx appropriate backend failures.

### 17.1. Illustrative Error Envelope

~~~json
{
  "error": {
    "code": "PUBLISH_NOT_AUTHORIZED",
    "category": "authorization",
    "message": "Build identity is not authorized to publish to the requested repository.",
    "retryable": false,
    "repositoryRef": "artifact-repo:org-rental/booking-api",
    "fieldErrors": [
      {
        "path": "publish.repositoryRef",
        "reason": "WRITE_SCOPE_NOT_GRANTED"
      }
    ],
    "nextActions": [
      {
        "action": "USE_TRUSTED_BUILD_PROFILE",
        "label": "Publish using a registered trusted CI workflow"
      }
    ],
    "requestId": "req-registry-381"
  }
}
~~~

Provide enough detail to fix the issue without leaking registry secrets, other tenants' repositories, or internal security configurations.

### 17.2. Pull Failures Can Span Multiple Layers

A pod failing to pull an image may result from:

1. Missing tag/digest.
2. Runtime identity lacking permissions.
3. Expired token or unpropagated imagePullSecret.
4. DNS/TLS/network path errors.
5. Registry outage or rate limiting.
6. Incompatible image CPU architecture for the node.
7. Admission policy blocking signature/provenance.
8. Manifest/index incompatibility with the container runtime.

Never assume every <code>ImagePullBackOff</code> means "bad password." Runbooks should inspect controlled events, registry logs, policy decisions, and artifact digests.

## 18. Retention, Tag Cleanup, and Garbage Collection

Artifact storage is finite, yet accidentally deleting a running image or rollback candidate prolongs incidents.

### 18.1. Reference Types to Check Before Deletion

- Deployments currently running the digest.
- Releases approved for staging/production.
- Rollback candidates within the support window.
- Incident/forensic holds, compliance/legal holds.
- SBOMs, signatures/provenance, and test evidence retained per policy.
- Pending replication targets or mirrors.
- Artifacts legitimately consumed by other teams.
- Image indexes and child manifests/layers requiring consistency.

### 18.2. Deleting a Tag Does Not Always Delete Bytes

Many registries use content-addressed blob stores with separate garbage collection. Deleting a tag may leave manifests/layers intact; conversely, faulty GC could remove content still needed by another reference. Understand provider semantics and test in a sandbox before automating cleanup.

### 18.3. Purpose-Based Retention Classes

| Illustrative class | Artifact | Rules to publish |
| --- | --- | --- |
| **Ephemeral PR** | Experimental build artifacts | Short TTL, never for production |
| **CI candidate** | Branch builds not yet released | Retain for investigation within a reasonable window |
| **Staging release** | Artifacts tested on staging | Retain per rollout/rollback needs |
| **Production release** | Digests deployed/eligible for production | Retain per lifecycle, audit, and rollback |
| **Security hold** | Incident-related artifacts | Never GC while hold is active |
| **Shared dependency** | Multi-team base images/libraries | Check reverse dependencies before delete |

Never assign fixed TTL day counts without product and legal input. For production artifacts, checking **real references and retention policies** matters more than tag age.

### 18.4. Protected Deletion Workflow

~~~mermaid
flowchart TD
    ASK["Delete/GC candidate"] --> AUTH["Check permissions and class"]
    AUTH --> REFS["Query catalog + registry + runtime references"]
    REFS --> HOLD{"Active deployment, rollback, hold, or consumer?"}
    HOLD -->|"Yes"| BLOCK["Blocked + reason + owner"]
    HOLD -->|"No"| MARK["Mark eligible + grace period"]
    MARK --> VERIFY["Final reference reconciliation"]
    VERIFY --> SAFE{"No remaining references?"}
    SAFE -->|"No"| BLOCK
    SAFE -->|"Yes"| DELETE["Delete/GC per provider contract"]
    DELETE --> OBS["Verify removal + audit/tombstone"]
~~~

Multi-replica registries must check replication state and recoverability before cleanup; "tag absent on one node" does not guarantee safe deletion.

## 19. Replication, Mirrors, and Multi-Region Distribution

A single central registry can introduce latency or a single point of failure for clusters in other regions. Mirrors/replication improve performance and availability, yet introduce consistency and permission challenges.

### 19.1. Source and Replica

- Define the **authoritative source** for artifacts and release policies.
- Clarify whether replicas are read-only or allow publishing under special rules.
- Disallow arbitrary bidirectional writes without conflict resolution.
- Preserve digests and sufficient metadata to verify artifacts on replicas.
- Sync security policies, visibility, entitlements, and quarantines.
- Track replication lag and readiness conditions per target digest.

### 19.2. "Released" Does Not Mean "Arrived at Mirror"

~~~yaml
# Illustrative artifact distribution status
artifactRef: artifact:org-rental/artifact-booking-api-build-381
sourceRegistryRef: registry:org-rental/primary
targetRegistryRef: registry:org-rental/production-region-b
status:
  phase: Replicating
  conditions:
    - type: SourceVerified
      status: "True"
    - type: TargetDigestAvailable
      status: "False"
      reason: ReplicationPending
    - type: TargetSignatureVerified
      status: "Unknown"
      reason: AwaitingArtifact
~~~

If production runtime operates in the target region, deployment should not report Ready before the target holds the digest and valid pull permissions. Policy-approved fallbacks to pull from the source may exist, with documented network and trust constraints.

### 19.3. CDNs/Caches Do Not Solve Authz Automatically

A caching proxy optimizes repeated layer pulls, yet must honor cache keys and permissions. Never serve private artifacts to unauthorized callers merely because bytes sit in cache. Shared caches must account for manifest/metadata authentication, tenant isolation, and invalidation.

### 19.4. Migrating Registry Backends

When switching registry providers, developer-facing <code>ArtifactRecord</code> and component IDs may remain intact if contracts hold, while runtime image references and distribution endpoints change. Verify digests/evidence, test pulls from the new target, preserve retention and rollbacks, then cut over identity/authority. Never simply flip DNS without testing auth and manifest compatibility.

## 20. Registry Availability, Backups, and Recovery

A **registry outage** impacts builds/publishes, new rollouts, and autoscaling/cluster rescheduling; running workloads may keep serving if no fresh pulls are needed. Assess impact by operation type.

### 20.1. What Must Be Protected

- Artifact blobs/manifests and resolution metadata.
- Repository/name/digest mappings.
- Access policies and identity configurations.
- Tag history, release records, and audit logs.
- SBOM/provenance/signature references and trust policies.
- Replication configs, backup snapshots, and recovery procedures.

### 20.2. Minimum Recovery Drill

A drill can simulate:

1. Primary registry unreachable.
2. Identify running deployments and scale-outs needing pulls.
3. Fail over per documented runbook—never opening anonymous pull.
4. Verify digest D on replica; check permissions and signatures.
5. Run a staging rollout test via the new endpoint.
6. Restore primary and reconcile consistency.
7. Record recovery timings, bottlenecks, and missing artifacts.

Having backups does not equal having DR. Verify **actual restore and pulls** against product recovery targets.

### 20.3. Emergency Paths Must Not Silently Disable Guardrails

During incidents, teams may need temporary elevated access, mirror switches, or break-glass credentials. Every exception requires scope, owner, proper approval, expiration, audit, and revocation—never open global public push access to production "to move fast."

## 21. Auditing, Traceability, and Forensics

When an unexpected digest appears in production, you must be able to answer:

- Which principal/identity requested the build?
- Which trusted CI run published the manifest?
- What were the source commit, profile/toolchain, and pipeline version?
- Who signed/verified the artifact, under which trust policy?
- How many times did tag aliases change?
- Which release/promotion authorized production?
- Which CD controller deployed the digest, when, and where?
- Which runtime pulled it, using which principal and scope (if backend logs it)?
- Was the artifact subsequently rotated, quarantined, revoked, or deleted?

### 21.1. Illustrative Audit Record

~~~json
{
  "eventType": "ArtifactPublished",
  "timestamp": "2026-12-01T08:30:00Z",
  "actor": "workload-identity:org-rental/booking-api-protected-build",
  "onBehalfOfTeam": "team:org-rental/team-rentals",
  "artifactRepositoryRef": "artifact-repo:org-rental/booking-api",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "buildRunRef": "build-run:org-rental/build-381",
  "policyVersion": "registry-publish-policy-v3",
  "decision": "Allowed",
  "requestId": "req-build-381"
}
~~~

Audits should carry **correlation IDs** across IDP, CI, registry, release, and CD; never log credentials, plaintext tokens, or private application data.

### 21.2. Scoping Audit Read Access

Security incident audits may expose IPs, service identities, and sensitive workflow metadata. Grant developers access to their owned scopes, operators/security to investigation scopes, and log accesses to sensitive audit records per policy.

### 21.3. Audits Do Not Replace Current State

Yesterday's <code>Published</code> event does not prove an artifact still resides in the registry today. Current state requires registry readback; audits provide historical traceability.

## 22. Sharing Artifacts Across Multiple Teams

A platform product can provide **approved base images**, packages, or build tools to many teams. Distinguish **publishing owners** from **consuming teams**.

~~~mermaid
flowchart TD
    OWNER["Platform base-image owner"] --> REPO["approved-base-images repository"]
    REPO --> B1["Pull grant: booking-api CI"]
    REPO --> B2["Pull grant: notification CI"]
    REPO --> B3["Pull grant: reporting CI"]
    B1 --> BUILDA["Trusted build profile A"]
    B2 --> BUILDB["Trusted build profile B"]
    B3 --> BUILDC["Trusted build profile C"]
~~~

Consumers may pull base images per policy, but cannot retag or push into the owner's namespace. When a vulnerability hits a base image, the owner notifies dependents via the catalog dependency graph and ships a patched release; consuming teams rebuild their artifacts through the standard workflow.

### 22.1. Read Scope and Data Sensitivity

A shared library may be distributed organization-wide, whereas an internal package with proprietary schemas or source maps may need an allowlist. Tie read policies to **purpose, data classification, and tenant**, rather than blindly assigning <code>visibility=internal</code> to everything.

### 22.2. Requesting Access

A consumer owner submits a <code>RegistryGrant</code> naming repository, pull action, principal, and purpose. The server verifies:

- Does the repository owner permit distribution?
- Does the principal belong to a valid service/tenant?
- Are the artifact type and environment appropriate?
- Are owner/security approvals present when required?
- Does access have an expiration/quota?
- Has the provider policy been applied and observed?

When access expires, revoke the grant without deleting the artifact; **grant** and **artifact** lifecycles are independent.

## 23. Quotas, Performance, and Cost Allocation

A shared registry serves traffic from multiple teams and environments.

| Load source | Metrics | Recommended guardrails |
| --- | --- | --- |
| CI pushes | Bytes uploaded, concurrent pushes | Per-repository/team quotas, concurrency limits |
| Runtime pulls | Requests, throughput, p95/p99 latency | Caches/mirrors, fair rate limits |
| Storage | Total bytes, blob/manifest counts | Retention classes and safe GC |
| Replication | Pending bytes, lag, failures | Capacity and per-region alerts |
| Scanning/evidence | Scan backlog, verification latency | Queue/capacity and policy timeouts |
| Authentication | Token grants, failure rates | Abuse detection and credential hygiene |
| Garbage collection | Eligible bytes, GC duration | Maintenance windows/chunking |
| Egress/cost | Bytes per zone/region/tenant | Local mirrors and allocation policies |

### 23.1. Capacity and Noisy Neighbors

If one team runs 1,000 builds and throttles the registry, another team cannot perform an urgent deploy. The platform needs quotas, scheduling, caches, fair rate limits, and scaling. Do not scale storage alone while overlooking connection or metadata API bottlenecks.

### 23.2. Cost Allocation

Registry costs span storage, requests/throughput, replication, inter-region egress, and scanning. Costs can be allocated by measured bytes/requests or fixed reservations/cost centers. Avoid **double counting** shared blobs referenced across repositories; publish cost allocation rules transparently.

### 23.3. Key Developer Experience Metrics

| Metric | Meaning |
| --- | --- |
| **Time to published artifact** | Build completion to resolvable digest |
| **Time to verified artifact** | Includes policy/evidence validation |
| **Publish failure rate by cause** | Separates code/policy/quota/registry outages |
| **Pull success rate by environment** | Whether runtimes reliably retrieve artifacts |
| **Pull latency/cache hit** | Deploy and scale-out speed |
| **Token issuance latency/failure** | Permission friction |
| **Unauthorized attempt rate** | Security signal requiring context analysis |
| **Registry availability** | Read/write endpoint uptime |
| **Replication lag** | Target region deployment readiness |
| **Stale catalog vs registry objects** | Accuracy of artifact metadata |
| **Artifact retention safety violations** | GC deleting referenced artifacts |
| **Support tickets/100 operations** | Manual assistance burden |

Segment by class/tenant/environment and attach reason codes. Spiking pull denials may signal security catching abuse or widespread credential misconfiguration—never conflate the two.

## 24. Common Incidents and Required Playbooks

### 24.1. Case A — CI Publish Fails with 403

**Check:** component → repository mapping, CI principal, source trust, token scope/TTL, policy version, and native registry grants. Do not reflexively grant registry admin to the job.

**Fix:** update valid grants/rotation or fix source workflow; verify by testing push within the allowed repository and confirming out-of-scope pushes fail.

### 24.2. Case B — Production Cannot Pull Digest

**Check:** digest/repository existence; release eligibility; target mirror replication; runtime/node identity and pull secret; TLS/DNS/network; architecture compatibility; registry rate limits. If cached on some nodes, test on a fresh node.

**Fix:** fix credentials/network/mirror and retry deploying the approved digest. Never retag another artifact to mask the error.

### 24.3. Case C — Artifact Digest Mismatch

**Impact:** could stem from bad references, transport/rewrite, or integrity breach. Halt related promotions; compare registry objects and evidence, check builder/CI run/replication and audits. If compromise is suspected, trigger a security incident. Never deploy merely because the image "runs."

### 24.4. Case D — Leaked Publish Credential

1. Revoke/rotate tokens per incident procedure.
2. Scope affected repositories, actions, and time window.
3. Audit modified manifests/tags, logs, and CI run correlations.
4. Quarantine unverified artifacts.
5. Identify potentially impacted deployments/consumers.
6. Restore or republish trusted artifacts; re-verify releases.
7. Investigate leak root cause and narrow scopes.

**Do not** just change a password and close the incident; previously published artifacts or moved tags may remain active.

### 24.5. Case E — Garbage Collection Deleted a Rollback Image

Halt the faulty GC job, check backups/replicas, restore the digest/evidence or select another verified rollback candidate. Investigate dependency graphs, retention classes, and races between release/promotion and cleanup. Never push a freshly built image under the old tag and pretend it is the historical artifact.

### 24.6. Case F — Registry Outage During Production Scale-Out

Running workloads may continue serving, while new nodes fail to pull. Assess availability/impact, fail over to an authorized mirror while preserving trust/authz, restore the registry, and test pulls. Never enable global anonymous pull in an emergency without formal approval and strict constraints.

## 25. Testing Permission and Lifecycle Contracts

| Test | Expectation |
| --- | --- |
| Trusted CI for booking pushes to own repository | Succeeds per profile and quota |
| Untrusted PR attempts to push to release repository | Rejected by registry/issuer |
| Booking CI attempts to push to notification repo | Rejected—not just by the portal |
| Staging runtime pulls permitted digest | Succeeds via scoped identity |
| Staging runtime attempts push | Rejected |
| Another tenant knows image URL/digest | No implicit read access |
| Expired token | New pulls/pushes blocked; rotation path works |
| Overwriting protected release tag | Rejected or requires governed workflow |
| Artifact missing mandatory provenance | Not release-eligible |
| Signature binds to different digest | Verification fails, blocked |
| CI job exits 0 yet manifest missing | Never marked Published/Verified |
| Registry timeout after push | Reconciles object/digest before retrying |
| Duplicate/delayed registry events | No duplicate records or backward status regression |
| Mirror copy alters digest | Detected, mapping/evidence verified |
| Release approved, target mirror not synced | Deployment not Ready without valid pull path |
| Pull works on cached node, fails on clean node | Surfaces credential/network defect |
| GC requested on production-running artifact | Blocked by reference/retention |
| Orphan artifact past retention with no holds | Eligible for GC per policy/verification |
| Revoke consumer grant | Consumer loses new pulls; artifact intact |
| Incident break-glass grant expires | Access revoked and audited |
| Multi-arch image has evidence for one platform only | Never marks full index verified |
| Registry read API unavailable | Returns Unknown/Stale, never assumes deleted |

**Important:** tests must hit **real backends with real principals**, not just mocked IDP APIs. Negative paths are as valuable as happy paths.

### 25.1. Cross-Tenant Testing

Create at least two services across two teams/tenants with cross-access blocked. Verify list, read, pull, push, delete, grant, and audit endpoints all enforce scope. Do not test "push forbidden" alone; list/tag metadata endpoints can also leak project names or release details.

### 25.2. Release Promotion Testing

Use digest D in a build repository, verify provenance/SBOM/signature, promote per policy, and deploy D. Test an unverified digest, a quarantined digest, an untrusted-builder artifact, and an unapproved release; every one must fail with the exact reason.

## 26. End-to-End Example: booking-api from Build to Production

### 26.1. Declaring the Artifact Repository

Team rentals requests an artifact repository linked to its catalog component. The platform provisions <code>org-rental/booking-api</code> with private visibility, retention class, and published quotas. The CI publishing identity gets scoped push access; production runtime gets an environment-scoped pull-only identity.

### 26.2. Build and Publish

Trusted CI runs on protected commit C:

~~~text
Component: booking-api
Source commit: 2e7b4a8...
Build profile: go-http-v3
Test suites: required checks Passed
Artifact: registry.internal.example/org-rental/booking-api@sha256:aaa...
Registry object: Verified present
SBOM/provenance/signature: Present and verified by policy
~~~

CI publishes digest D. The catalog records an ArtifactRecord linking source, build run, evidence, and digest. The portal shows **Published/Verified**, without conflating it with ProductionReady.

### 26.3. Staging Deployment

The release service evaluates staging eligibility. CD deploys **digest D**, and the runtime uses the staging pull identity. Status may show:

~~~yaml
deployment:
  desiredDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
status:
  phase: Progressing
  observedDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  conditions:
    - type: ArtifactPullAllowed
      status: "True"
      reason: RegistryGrantVerified
    - type: DesiredRevisionReady
      status: "False"
      reason: RolloutPending
~~~

At this moment, the runtime may still be serving old digest B. Never report "staging is running D" until the controller observes full convergence.

### 26.4. Production Promotion

After staging verification and approval, the release service authorizes D for production. If the target region uses a registry mirror, wait for mirror confirmation of D or an approved pull fallback. CD deploys D and verifies digest and runtime readiness. **Never rebuild from the same commit** just because the environment changed.

### 26.5. When a New Vulnerability Surfaces

Security policy reevaluates D. If new releases must stop, mark release eligibility revoked/quarantined per workflow. Query the catalog to find where D still runs in production/staging; coordinate with owners to build D2 and deploy cleanly. Do not delete D from the registry while forensics/rollbacks still need it without a plan.

### 26.6. Reading the Journey on the Portal

~~~text
Component              booking-api
Source                 commit 2e7b4a8...
Build                  build-381 / Succeeded
Artifact               sha256:aaa... / Published and Verified
Registry repository    org-rental/booking-api / Private
Staging release        Eligible / Running digest D
Production release     Approved / Running digest D
CI publish identity    Scoped to booking-api repository
Runtime pull identity  Scoped read-only, per environment
Retention              Protected by active deployments
~~~

Each line links to its source and verification timestamp; the dashboard is a projection, never replacing the registry/CI/CD as sources of truth.

## 27. Anti-Patterns and Solutions

| Anti-pattern | Consequence | Solution |
| --- | --- | --- |
| Every team shares a registry admin password | Over-privileged, hard to audit | Per-workload scoped identities |
| Devs push directly to production repos | Bypasses trusted builds | Publish releases via trusted CI |
| Cluster pull token has push rights | Runtime compromise threatens supply chain | Pull-only credentials |
| Hiding push button in portal only | API/registry still permit pushes | Enforce at issuer and registry |
| Using <code>latest</code> as deploy identity | Untraceable bytes | Pin digests |
| Assuming release tags are immutable | Unauthorized overwrites | Registry immutability rules and tests |
| Treating digest as proof of safety | Unknown build origin | Provenance/signature/policy |
| Signing artifacts without verifying | False trust | Enforce verification at release/admission |
| SBOM exists without digest binding | Evidence mismatches artifact | Subject linkage + verification |
| Rebuilding images during production promotion | Differs from tested staging artifact | Build once, promote same content |
| Mirror copying without verification | Digest/evidence drift | Verify target objects/trust |
| Runtime uses CI credentials | Wrong permission scope | Identity separation |
| Every tenant can list all repositories | Metadata leakage | Tenant-aware listing/authz |
| No quotas | Noisy neighbors and runaway costs | Per-team storage/rate limits |
| GC based solely on tag age | Deletes rollback images | Dependency-aware retention |
| Quarantine in catalog only | Runtime can still pull/deploy | Enforce across registry/CD/admission |
| Deleting artifacts when revoking pull grants | Breaks other consumers | Separate grant lifecycle from artifacts |
| Token rotation untested on clean nodes | Cached layers mask pull errors | Fresh-node pull tests |
| No tag → digest audit history | Inaccurate release investigations | Tag history and correlation |
| Registry outage → enable anonymous pull | Loss of access control | Policy-compliant DR/failover |
| Explaining every pull error as "bad token" | Slows incident resolution | Layered diagnostics |
| Published = ReleaseEligible = Running | False greens | Separate status by layer |

## 28. Practice Exercise: Designing the IDP's Registry Product

**Context:** an enterprise operates a shared OCI registry for 12 teams. Existing CI builds/tests images and publishes them; staging and production runtimes live on separate clusters. Two teams develop <code>booking-api</code> and <code>notification-worker</code>. The organization wants to offer the artifact registry through its service catalog and templates, replacing a shared password with controlled self-service permissions.

### 28.1. Exercise A — Model and Ownership

1. Diagram **Component → BuildRun → ArtifactRecord → Repository → Registry Instance** and **ArtifactRecord → Release → Deployment**.
2. Identify the platform product owner, registry operator, component owner, and security policy owner.
3. Separate canonical artifact record ID, artifact repository ref, tag, and digest.
4. Define boundaries when one repository is shared across multiple artifact types or producers.
5. Design namespaces for booking and notification with tenant/team isolation.
6. Specify where ownership lives and which authoritative source confirms bytes/digests.

### 28.2. Exercise B — Authorization

1. Build a permission matrix for developers, untrusted PR CI, trusted CI publish, release service, CD controller, and production runtime.
2. Write a RegistryGrant allowing trusted booking CI to push/pull only the booking repository.
3. Write a pull-only grant for production runtime scoped to the exact environment.
4. Verify the booking team cannot push notification images.
5. Design token issuance/rotation/revocation ensuring untrusted PRs lack production secrets.
6. Describe how to prevent principals from self-requesting project admin roles via API.
7. Design error responses for <code>PUBLISH_NOT_AUTHORIZED</code> and <code>PULL_NOT_AUTHORIZED</code>.

### 28.3. Exercise C — Publish and Promotion

1. Design the flow: protected commit → CI tests → OCI image → registry digest D.
2. Select policies for immutable tags, digest verification, and provenance.
3. Define Published, Verified, ReleaseEligible, and DeploymentReady states.
4. Describe staging and production sharing D with environment configs attached at runtime.
5. If using mirrors, define target digest/manifest/evidence checks required before deployment.
6. Handle a registry push timeout occurring after the object was already written.
7. Block release when signer identity is outside the trust policy.

### 28.4. Exercise D — Lifecycle and Operations

1. Propose retention policies for PR candidates, staging releases, and active production digests.
2. Write pre-GC dependency checks protecting rollback candidates.
3. Design the error response when an operator attempts to delete an artifact under security hold.
4. Describe recovery if the primary registry goes down during production autoscaling.
5. Write a runbook for runtime pull failures caused by tokens or networking.
6. Choose 5 metrics covering speed, availability, security, and developer experience.

### 28.5. Reference Answers

**Ownership:** the registry operator manages storage/endpoints/quotas; team rentals owns booking code and artifact lifecycle; security owns trust/policy; the release service determines production eligibility. Never equate infrastructure admin with data/package ownership.

**Access:** untrusted PRs cannot push to protected repositories; trusted CI gets scoped push; runtime gets pull-only; CD gets minimum required rights. Both API and registry enforce authz by principal, repository, action, and environment.

**Publish:** CI builds D, registry confirms content, verifier checks evidence bound to D, release policy decides eligibility; the portal prohibits developers from self-asserting <code>signatureVerified</code>.

**Promotion:** staging and production share D; if mirroring alters manifests/digests, verify mappings or handle per policy—never claim identical bytes without proof.

**Retention:** inspect deployments/rollbacks/security holds/replication before GC; rotate tokens independently of deleting artifacts.

**Metrics:** time to verified artifact, pull success per environment, publish authorization errors, stale artifact-record rate, and manual support tickets per 100 operations.

## 29. Self-Check Questions

**Question 1.** If a developer can view a repository in the catalog, can they automatically pull artifacts?  
**Answer:** Not necessarily. Metadata visibility and byte pull permissions can be distinct.

**Question 2.** Should CI publish credentials be reused as runtime image pull secrets?  
**Answer:** No. Runtimes require scoped, read-only identities with independent lifecycles.

**Question 3.** Is tag <code>v1.4.0</code> always immutable?  
**Answer:** No. The registry must enforce tag immutability, and this must be tested.

**Question 4.** Does a digest prove an artifact passed security scans?  
**Answer:** No. Digests identify content; scans/evidence/trust are verified separately.

**Question 5.** Does a multi-architecture OCI image share one digest across all child manifests?  
**Answer:** The image index has its own digest, while each platform manifest has its own digest; identify the release subject and matching evidence carefully.

**Question 6.** Does a successful publish mean production deployments can pull and run it?  
**Answer:** No. Release eligibility, authorization, mirror availability, and runtime rollout are still required.

**Question 7.** Should a read-scoped credential automatically list every repository?  
**Answer:** No; list/discover also requires permissions scoped by the backend.

**Question 8.** Does a pod running on a node with a cached image prove the pull token is still valid?  
**Answer:** No. Test with a fresh pull.

**Question 9.** CI publish times out. Should it blindly retry pushing right away?  
**Answer:** No. Reconcile manifest/digest/operation status first to avoid duplicates or conflicts.

**Question 10.** Does an SBOM prove software has no vulnerabilities?  
**Answer:** No. It lists components within tool scope; policy/scanning/triage are still needed.

**Question 11.** If a mirror has the same tag, does that prove it holds the same artifact?  
**Answer:** No. Verify digest/bytes and matching metadata/evidence.

**Question 12.** Can a production digest be deleted simply because it lacks the <code>latest</code> tag?  
**Answer:** No. Check deployment/rollback/retention/hold references first.

**Question 13.** Does revoking notification's pull binding delete booking's shared artifact?  
**Answer:** No. Usage grants and artifact lifecycles are separate.

**Question 14.** Can a registry operator freely inspect every artifact's contents simply as an infrastructure admin?  
**Answer:** Technical access must be governed by purpose, least privilege, and audit—never treated as data ownership.

**Question 15.** Do 401, 403, and 404 on pull always share the same root cause?  
**Answer:** No. Distinguish authentication, authorization, and API existence-hiding rules.

**Question 16.** When an artifact is quarantined, is flipping a catalog flag enough?  
**Answer:** Not reliably. Enforce across release/CD/admission/registry and account for node caches.

**Question 17.** Why protect delete permissions separately from push?  
**Answer:** Deletion can break active deployments, rollbacks, or audits; it is not part of normal publishing.

**Question 18.** Does a successful runtime pull mean the application is Ready?  
**Answer:** No. Deployment, health, and dependency checks per contract are still needed.

## 30. Checklist for Implementing a Registry as a Platform Product

- [ ] Artifact types, registry backend, namespaces, and support owners are defined.
- [ ] ArtifactRepositoryClaim binds to component, owner, and environment/tenant policies.
- [ ] Naming conventions, quotas, and visibility rules are clear.
- [ ] Separate identities exist for untrusted PRs, trusted CI, release service, CD, and runtime.
- [ ] Push/pull/delete/manage permissions are enforced separately at the registry/backend.
- [ ] Shared admin credentials and secrets in Git/logs/images are eliminated.
- [ ] Short-lived scoped tokens or approved secure credential mechanisms are in place.
- [ ] Both positive and negative access tests run with real principals.
- [ ] Artifact content is identified by digest, not merely by tag.
- [ ] Tag immutability and tag history are enforced and tracked.
- [ ] Build/test evidence, SBOMs, provenance, and signatures bind to exact digests.
- [ ] Release/promotion policies verify trust/evidence, rejecting client-supplied Booleans.
- [ ] Staging/production share the same artifact when required by build once–deploy many.
- [ ] CD/runtimes use pull-only credentials tested from uncached nodes.
- [ ] Mirrors/replication include target verification and lag visibility.
- [ ] Artifact lifecycle/GC checks active deployments, rollbacks, shared consumers, and holds.
- [ ] Backup/restore, registry failover, and pull verification drills exist.
- [ ] Quarantine, revocation, emergency access, and incident runbooks are documented.
- [ ] Audits link principal, buildRun, digest, release, deployment, and policy version.
- [ ] Error taxonomy includes request/operation IDs and remediation steps.
- [ ] Metrics track publish/pull availability, latency, quotas, and developer support.
- [ ] Do not treat STEP 4 Markdown completion as proof that production controls are deployed.

## 31. Summary

Managing artifact registries in an IDP goes beyond handing out an image storage URL. It requires designing **a software storage and distribution product with strict trust boundaries**: trusted CI holds **publish** rights to exact repositories; runtimes/CD hold **pull** rights to approved artifacts; the release service enforces eligibility; operators manage infrastructure, storage, retention, and incidents; and developers view artifacts, status, and errors without needing admin privileges.

**Immutable digests, principal–action–scope authorization, provenance/SBOM/signature verification, no-rebuild promotion, safe retention, verified replication, and end-to-end audits** allow a shared registry to serve many teams without eroding guardrails. Every permission and state must be verified at the actual backend, not merely rendered in a portal.

When the **service catalog** links component–build–artifact–release–deployment, **templates** and **self-service APIs** provision standard repositories and grants, existing CI/CD executes within permissions, and the platform measures time to verified artifacts alongside reliable pulls, the IDP becomes a **trustworthy internal developer platform operated as a product**, enabling teams to deliver software to the right environments without forcing everyone to become a registry or secrets-management expert.
