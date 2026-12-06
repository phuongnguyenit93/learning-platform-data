# Separating Permissions for Building, Publishing Artifacts, and Changing Environments

## Why Separate These Three Permission Types?

An application change typically passes through multiple steps: fetching source code, building an image, running tests, scanning for vulnerabilities, publishing the image to a registry, selecting a version for release, and updating the runtime environment. If every step uses a single credential with permissions to read/write source, push any image, and deploy to production, a bug in a build script or a leaked token can compromise the entire release chain.

Separation of duties (SoD) partitions permissions by purpose and responsibility boundary. In a Kubernetes deployment workflow, at least three activities should be separated:

1. **Build:** turn controlled source code into a testable artifact, such as a container image.
2. **Publish artifact:** place the built and verified artifact into an official registry or artifact repository along with metadata, signatures, and provenance evidence.
3. **Change environment:** select an approved artifact and update the configuration of staging, production, or another environment to run that artifact.

All three activities can be automated within the same CI/CD system, yet they should not share permissions by default. The workflow must ensure that build jobs do not automatically hold production access, publishers cannot alter clusters, and pipelines or operators changing environments can only deploy verified artifacts.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, separating these permissions governs the workload lifecycle from image to Deployment while reducing supply chain risks, limiting the blast radius of compromised credentials, and producing auditable evidence for every release.

## 1. Three Stages and Responsibility Boundaries

| Stage | Inputs | Outputs | Required Permissions |
|---|---|---|---|
| Build | Source commit, dependencies, build definition | Candidate image or package, test results, initial SBOM/provenance | Read source, fetch dependencies, run build/test; no production permissions |
| Publish artifact | Built artifact, check results, and metadata | Official artifact in registry, digest, signatures, and attestations | Write to assigned repository/package path; no cluster modifications |
| Change environment | Published artifact digest, release manifest, and approval | Environment change or GitOps configuration update | Read artifact, write scoped environment config, or call restricted deployment API |

~~~mermaid
flowchart LR
    S[Source repository] --> B[Build and test]
    B --> A[Artifact candidate]
    A --> V[Verify scans, SBOM and provenance]
    V --> P[Publish immutable artifact]
    P --> R[Release selection by digest]
    R --> G[Environment approval]
    G --> E[Change environment]
    E --> K[Kubernetes reconciles workload]
~~~

Build creates a candidate. Publish turns the candidate into an official artifact with a stable identifier. Promotion/change environment selects that exact artifact for a target environment. Separating these stages allows the exact same image digest to be tested in staging and then released to production without rebuilding.

## 2. Build: Producing Artifacts from Verified Source

The build pipeline should run from a specific commit or revision. Results must be linkable to the exact source, build definition, and dependencies used.

Key responsibilities:

- Check out the exact protected commit or tag.
- Resolve dependencies via lockfiles or pinned versions.
- Run unit tests, integration tests, and required quality checks.
- Build the container image or package.
- Generate an SBOM describing software components in the artifact.
- Record source commit, builder identity, build ID, and build timestamp.
- Optionally generate provenance/attestations describing how the artifact was created.

A build job typically needs read access to source code and access to dependency registries. It does not need permission to edit production Deployments, create IAM roles, or modify firewalls. If a build needs access to private dependencies, issue a short-lived read-only token scoped to the specific repositories/packages.

### Builds Must Have Deterministic Inputs

A build can become non-reproducible if it uses unpinned dependencies, base images with mutable tags, build scripts fetching uncontrolled external content, or arbitrary secrets pulled from the runner environment.

Record:

| Attribute | Purpose |
|---|---|
| Source commit SHA | Identifies exact source |
| Build definition revision | Identifies pipeline/build scripts |
| Base image digest | Identifies the base image |
| Dependency lockfile/checksum | Identifies dependencies |
| Builder identity/version | Identifies the build environment |
| Build ID/time | Correlates runs and logs |
| Test results | Proves required checks executed |

Reproducible builds allow verifying whether two builds from identical inputs yield equivalent content. Not all builds are deterministic by default; timestamps, file ordering, dependency downloads, or compiler environments can alter artifacts.

## 3. Publish Artifact: Moving Candidates into the Official Repository

Publishing is the boundary between pipeline-built artifacts and artifacts permitted as release inputs. The publisher must verify that the artifact originated from a valid build, passed policies, and carries proper metadata before writing it to the official registry.

Typical steps:

1. Receive the candidate artifact and metadata from the build job.
2. Verify mandatory test, scan, and policy results.
3. Generate or verify SBOM, provenance, and signatures per procedure.
4. Push the artifact to the official repository.
5. Capture the digest returned by the registry and record it in release metadata.
6. Verify the artifact can be pulled and signatures/attestations validate cleanly.

The publisher should only have push permissions to its assigned repository. It does not need permission to delete the entire registry, manage users, alter retention policies, or deploy workloads. Registry administration should belong to a separate platform/security team.

### Use Digests Instead of Mutable Tags

Tags like `latest`, `stable`, or `prod` can be repointed over time. If a manifest references only a tag, the same configuration may run a different image on a subsequent deployment.

Image digests identify image content:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.internal/catalog/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
~~~

The digest above is an illustrative value, not a pullable image. In a real release, the pipeline must retrieve the actual digest from the registry and update the manifest with that value. Never compute a digest from a tag name.

Human-readable tags such as `v2.7.1` remain helpful, provided they are protected against overwriting. Production Deployments should reference digests to guarantee immutable content.

## 4. Change Environment: Promotion and Deployment

Changing an environment selects a published artifact and modifies that environment's configuration. This can be executed by a CD pipeline calling the Kubernetes API directly or by updating a Git repository watched by a GitOps controller.

Responsibilities:

- Select a verified release version/digest.
- Identify the target environment and its specific configuration.
- Verify approvals, change windows, or policies when required.
- Update the appropriate Deployment/Helm values/Kustomize overlay/GitOps manifest.
- Monitor rollout, health checks, and smoke tests.
- Record outcome, release ID, and approving person/pipeline.

Promotion pipelines need permission to change only the target environment. Staging permission does not imply production permission. When using GitOps, a promotion pipeline may only need permission to open a pull request or update a protected configuration branch; the GitOps controller holds the permission to reconcile Kubernetes resources.

### Carrying the Same Artifact Across Environments

A safe release flow typically follows:

1. Build the image once from the source commit.
2. Publish the image and record its digest.
3. Deploy that exact digest to development or test.
4. Run integration, acceptance, performance, or security verification as required.
5. Promote the same digest to staging.
6. Collect results and request production approval.
7. Promote the same digest to production via an auditable configuration change.

Do not rebuild the image just to move from staging to production. Rebuilding can yield an artifact different from the one tested. Environment changes should primarily adjust deployment configurations, not alter approved binary contents.

## 5. Permission Matrix for Pipelines and Humans

A reference permission model:

| Identity | Source Repository | Artifact Registry | Kubernetes/GitOps | Environment Approval |
|---|---|---|---|---|
| Build job | Read source | No write to release repo, or write only to isolated candidate repo | No access | No |
| Publisher job | Read required metadata | Push to assigned repository | No access | No |
| Release/promotion job | Read release metadata | Pull/read artifact | Write specific environment config or narrow deploy permission | Initiate/attach approval only |
| GitOps controller | Read-only config source | Pull artifact by digest | Reconcile resources within assigned scope | Does not self-approve releases |
| Application operator | Per repo permissions | Typically read-only | Operational permissions within namespace | Per organizational policy |
| Platform administrator | Administer platform repos | Role-based registry admin | Cluster/platform admin | Manage policies and approver groups |
| Security/release approver | Review source/policy when needed | Verify signatures/attestations | No standing deploy privileges needed | Approve per environment |

Actual matrices depend on CI/CD providers and organizational structures. The essential rule is scoping every identity to least privilege and avoiding a single admin token shared across all jobs.

## 6. Separate Credentials for Each Stage

Credentials form one of the most critical boundaries. Never pass a single token capable of reading source, pushing images, editing GitOps repositories, and calling the Kubernetes API into every job.

### Build Credentials

A build job may need:

- Read token for the source repository.
- Read-only token for package/dependency registries.
- Temporary credentials to pull private base images.

Never put production credentials, registry admin tokens, or `cluster-admin` kubeconfigs into the build environment. Build scripts come from source code that can be modified by a pull request; if a job holds broad secrets, untrusted source code can steal them.

For pull requests from forks or untrusted sources, restrict secrets, write permissions, and network access. Separate unprivileged check workflows from privileged release workflows.

### Publisher Credentials

The publisher needs push permissions to designated repositories or artifact namespaces. Whenever the registry supports repository-scoped tokens, workload identity, or short-lived credentials, use them.

Do not grant image deletion or retention modification permissions unless needed. Separating push permissions from cleanup administration reduces the chance of accidentally deleting artifacts currently in production use.

### Promotion Credentials

A promotion job needs to read artifacts and modify the target environment. Two common patterns exist:

- Updating a protected GitOps repository/branch/path.
- Calling the Kubernetes API using a ServiceAccount or identity with scoped RBAC.

With GitOps, the promotion job does not necessarily need a kubeconfig. For direct deployments, use separate identities per cluster/namespace and grant only the required verbs and resources.

### Credential Rotation

Pipeline credentials should have an owner, expiration, and revocation procedure. Prefer OIDC/workload identity to exchange short-lived tokens for needed permissions instead of static long-lived secrets. Where static secrets are unavoidable, store them in a secret manager, restrict readers, rotate periodically, and never print them to logs.

## 7. Pull Permissions Differ from Deploy Permissions

A workload needs permission to pull an image from a registry, yet pull permission does not equate to permission to alter Kubernetes objects.

- Kubelet/container runtime or cluster identity mechanisms need permission to pull images.
- The GitOps controller or CD identity needs permission to create or update workload resources.
- Running applications should never receive registry push credentials just to pull their own images.

Depending on the cluster, image pulls may use `imagePullSecrets`, node identities, or provider workload/registry integrations. Separate image read permissions from push and registry administration permissions.

Example ServiceAccount that disables automatic mounting of the Kubernetes API token:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-runtime
  namespace: catalog
automountServiceAccountToken: false
~~~

This is an illustrative runtime identity. How authentication for image pulls works depends on cluster and registry configuration; never attach push credentials to application Pods.

## 8. Separating Permissions in a GitOps Workflow

GitOps reduces the number of pipelines holding direct cluster access. Rather than having a CD job run `kubectl apply`, the job updates a repository containing desired state. An in-cluster controller reads the repository and reconciles resources.

~~~mermaid
flowchart TD
    C[CI build and test] --> P[Publisher pushes image]
    P --> D[Digest and release metadata]
    D --> M[Promotion job opens config change]
    M --> A[Protected review and approval]
    A --> G[Merge environment config]
    G --> R[GitOps controller reads config]
    R --> K[Kubernetes API: reconcile workload]
    K --> H[Rollout and health verification]
~~~

In this model:

- CI has no cluster permissions.
- The publisher only writes images to the registry.
- The promotion job has write access only to the target environment's repository/path.
- Reviewers approve changes according to policy.
- The GitOps controller has permissions to reconcile assigned resources inside the cluster.

The GitOps controller generally needs source read access and Kubernetes API write access. Scope reconciliation by cluster/namespace and separate controllers or projects where stronger boundaries are needed. Do not grant `cluster-admin` across all repositories just because a controller reconciles workloads.

### Protecting Environment Repositories

- Protect the production branch against direct pushes.
- Require pull requests and reviews from authorized roles.
- Optionally require two approvers for high-risk changes.
- Use `CODEOWNERS` or equivalent ownership rules for production directories.
- Require CI validation, policy checks, and signature/provenance verification.
- Retain commit history and link commits to release IDs.

Approvals should come from independent identities as required by policy. A job should not create a change and self-approve that same change under the same identity where separation of duties is enforced.

## 9. Separating Permissions in Direct CD Models

Not every organization uses GitOps. A CD pipeline may deploy directly via the Kubernetes API. In that case, restrict permissions carefully:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-release-writer
  namespace: catalog
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: [""]
    resources: ["services", "configmaps"]
    verbs: ["get", "list", "watch"]
~~~

This Role illustrates permission to update Deployments and read Services/ConfigMaps in the `catalog` namespace. It does not grant permission to create Roles, read Secrets, delete namespaces, or administer the cluster. Actual required permissions depend on the deployment tool: Helm, Kustomize, or controllers may need additional resources/verbs. Audit actual needs instead of granting broad rights up front.

Binding for the pipeline's ServiceAccount:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-release-writer
  namespace: catalog
subjects:
  - kind: ServiceAccount
    name: release-deployer
    namespace: delivery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: deployment-release-writer
~~~

This example assumes the `release-deployer` ServiceAccount exists in the `delivery` namespace. In real environments, identities may be mapped from OIDC or the CI provider. Never store long-lived ServiceAccount tokens inside repositories.

## 10. Verifying Artifacts Before Promotion

An image existing in an artifact registry does not mean it is approved. Before promotion, the release process should verify:

- The digest matches release metadata.
- The source repository and commit are eligible for release.
- The build ran on a trusted workflow/builder.
- Required tests passed.
- Vulnerability scans satisfy policy.
- An SBOM was generated and bound to that exact digest.
- Provenance/attestations carry a trusted signature and builder identity.
- Image signatures are valid and unrevoked per policy.
- The artifact is permitted in the target environment.

### SBOM, Provenance, and Signatures

| Evidence | Question Answered |
|---|---|
| SBOM | Which packages/components does the artifact contain? |
| Provenance | From which source, builder, and process was the artifact created? |
| Signature | Who or what system signed the artifact? Has content changed since signing? |
| Scan result | Which vulnerabilities or violations did scanners detect at check time? |
| Release approval | Who authorized placing this artifact into this environment? |

Evidence must be linked by digest, not merely by tag. Signatures verify integrity and signer identity against a trust policy; they do not independently prove an image is vulnerability-free. Scan results are also point-in-time and scoped, so specify when re-scans are required.

### Cluster Admission Policies

An admission controller or policy engine can reject non-compliant images, for example:

- Accept images only from approved registries.
- Require image references by digest.
- Require valid signatures from trusted signers.
- Require provenance/attestations meeting policy.
- Block images exceeding defined risk thresholds.

Admission policies provide a final enforcement layer at the cluster, though exceptions, caching, and fallback behavior when verification services are temporarily unavailable must be designed. Do not rely solely on pipelines if users can still run `kubectl set image` under other identities.

## 11. Promotion Is Not Rebuilding

Promotion changes which environment uses an existing artifact. The artifact digest stays constant while configuration values vary by environment:

| Attribute | Can Vary by Environment? |
|---|---|
| Image digest | No, when promoting the same artifact |
| Replica count | Yes |
| Resource requests/limits | Yes, based on capacity and SLOs |
| Hostname/Ingress route | Yes |
| Database/API endpoints | Yes |
| Secret reference | Yes, per environment identity and secrets |
| NetworkPolicy | Possibly, per permitted flows in the environment |
| Feature flags | Possibly, per release plan |

Never bundle production secrets inside images or artifacts. Images should stay immutable; configurations and secrets are supplied per environment at deployment time.

### Release Manifest

A release manifest can record artifact and promotion details:

~~~yaml
release:
  id: catalog-api-2026.12.02-rc3
  source:
    repository: platform/catalog-api
    commit: 4a1b2c3d4e5f
  artifact:
    image: registry.example.internal/catalog/api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    sbom: sbom/catalog-api-2026.12.02-rc3.spdx.json
    provenance: attestations/catalog-api-2026.12.02-rc3.json
  target:
    environment: staging
    namespace: catalog
  approval:
    change: CHG-2026-1202
~~~

Values are illustrative. Release manifests should be stored under access control and linked to reviewed commits or signatures. Never put secret values or kubeconfigs into the manifest.

## 12. Risk-Based Approval and Change Management

Not every deployment requires manual approval. Promotion across test environments can be automated if policies pass, whereas production or high-risk changes require additional approval.

Deciding factors:

- Target environment and impact scope.
- Change risk level, such as database migrations or network policies.
- Test, scan, and SLO outcomes in earlier environments.
- Change windows, customer requirements, or compliance rules.
- Rollback feasibility and blast radius.

An approval record should include release ID, digest, environment, change/ticket ID, approver identity, timestamp, rationale, and conditions. Do not simply record an unattributed `approved=true` flag lacking identity or history.

### Separation of Duties in Approvals

For sensitive production changes, the release creator may not be permitted to approve it. Policies may require:

- PR authors cannot self-approve their own PRs.
- A `CODEOWNER` or application owner reviews application changes.
- A platform/security owner reviews policy, identity, or cluster-scoped resource changes.
- A change approver confirms timing and production scope.
- Emergency changes carry a break-glass record and retrospective.

Approval rigor should match risk. Overly heavy processes for trivial changes encourage unmanaged workarounds; overly lax production processes undermine separation of duties.

## 13. Multi-Environment Promotion and Drift Control

A release typically progresses through development, test, staging, and production. Each environment keeps separate configurations while referencing the same artifact digest to ensure tested content matches released content.

~~~text
Build once
   |
   v
Publish digest sha256:...
   |
   v
Deploy to development
   |
   v
Integration and security verification
   |
   v
Promote same digest to staging
   |
   v
Acceptance and release approval
   |
   v
Promote same digest to production
~~~

During an emergency fix, procedures may allow skipping intermediate environments, provided the rationale, minimum checks, and approver are explicitly recorded. Never silently swap a digest inside an already-approved production manifest.

If environments are managed by GitOps, drift from manual edits may be reverted by the controller. Emergency changes must be documented and synced back to the configuration source immediately afterward. Avoid letting promotion pipelines and operators continuously edit the same Deployment without clear ownership.

## 14. Rollback and Safe Releases

Rollbacks should reference a previously verified artifact digest stored in release history. Never rely on mutable tags like `previous` if those tags can be overwritten.

A rollback procedure:

1. Identify the failing release ID and digest.
2. Select a prior verified digest still present in the registry.
3. Verify compatibility with current configuration and database schemas.
4. Create an emergency-level change record/approval.
5. Promote the older digest to the target environment.
6. Monitor rollout, error rate, latency, and business health.
7. Record the rollback reason and final state.

Image rollbacks do not automatically reverse database migrations, processed messages, or business data. For schema changes, use backward-compatible migrations (expand/contract) so old and new versions can run concurrently during transition.

### Progressive Delivery

Canary or blue/green deployments can shrink blast radius:

- Canary shifts a fraction of traffic to the new digest while monitoring SLIs.
- Blue/green maintains two versions and switches traffic once the new version passes checks.
- Rollout pauses or analysis gates halt promotion when error rates or latencies cross thresholds.

These strategies require suitable controllers or routing capabilities. Simply running multiple replicas in a Deployment does not create canary traffic splitting.

## 15. Audit Trails and Release Evidence

Every release should be able to answer:

- Which source commit built the artifact?
- Which build workflow and builder identity ran?
- Which tests, scans, and policies passed?
- Which artifact digest was published?
- Who or what system signed the artifact?
- Who requested and approved promotion?
- Which environment/namespace changed?
- Which Deployment revision rolled out?
- What were the post-deploy smoke test and SLO results?

Link these items via release ID and digest. Store pipeline runs, artifact metadata, signed provenance, PRs/commits, approval records, GitOps sync revisions, and Kubernetes rollout statuses.

Kubernetes Events help visualize orchestration, yet do not replace API server audit logs. To identify who directly altered a resource, enable and retain Kubernetes audit logs per policy. CI/CD providers also need audit logs for workflow, secret, and environment protection changes.

## 16. Handling Credential and Pipeline Incidents

When credential compromise is suspected:

1. Identify the credential's identity and permissions.
2. Revoke or rotate tokens/secrets according to risk severity.
3. Inspect audit logs across source, registry, CI/CD, and the Kubernetes API.
4. Determine which artifacts or environments could have been modified.
5. Verify signatures, digests, and provenance of running images.
6. Pause pipelines or lock promotions if integrity cannot be confirmed.
7. Re-issue under new identities and document the incident.

If a build job is compromised, publisher credentials must not exist in the build environment so an attacker cannot overwrite official artifacts directly. If publisher credentials are leaked, repository-scoped push permissions limit impact. If a promotion token is leaked, RBAC and environment protections must limit which clusters and namespaces can be altered.

### Break-Glass

Break-glass is emergency access to resolve incidents when normal processes cannot respond in time. Such access should:

- be time-bound with an accountable owner;
- require strong authentication and a reason/ticket;
- be fully audited;
- be scoped to specific resources and environments where possible;
- be reviewed post-incident and revoked immediately when no longer needed.

Never use break-glass accounts for routine deployments or to bypass approvals.

## 17. Example Three-Stage Workflow

The pseudocode below illustrates passing digests and metadata across jobs. Exact syntax depends on the CI/CD platform:

~~~yaml
stages:
  - build
  - verify
  - publish
  - promote

build:
  stage: build
  permissions:
    source: read
  script:
    - build-image
    - run-unit-tests
    - generate-sbom
  outputs:
    - image-candidate
    - sbom
    - build-metadata

verify:
  stage: verify
  needs: [build]
  script:
    - scan-image
    - verify-tests
    - create-provenance

publish:
  stage: publish
  needs: [verify]
  permissions:
    registry: push:catalog/api
  script:
    - publish-image
    - capture-registry-digest
    - sign-image-and-attestations
  outputs:
    - release-digest
    - signature-reference

promote-staging:
  stage: promote
  needs: [publish]
  permissions:
    registry: read:catalog/api
    environment-config: write:staging/catalog
  script:
    - verify-signature-and-provenance
    - update-staging-config-with-digest
    - wait-for-rollout
    - run-smoke-tests

promote-production:
  stage: promote
  needs: [promote-staging]
  environment:
    name: production
    approval: required
  permissions:
    registry: read:catalog/api
    environment-config: write:production/catalog
  script:
    - verify-same-digest-as-staging
    - update-production-config-with-digest
    - wait-for-rollout
    - verify-service-sli
~~~

This is pseudocode illustrating permission boundaries, not a runnable configuration file for a specific CI provider. In real implementations, use the CI/CD platform's native permission and environment-protection syntax while ensuring each job runs under an independent identity. Outputs from build/publish must pass via integrity-protected artifacts or metadata rather than variables modifiable by untrusted jobs.

## 18. Pre-Release Review Checklist

**Build**

- Source commit and build definition are identified.
- Untrusted pull requests have no access to secrets or sensitive write permissions.
- Dependencies/base images are pinned and checked.
- Mandatory tests and scans passed.
- SBOM/provenance are generated or planned.

**Publish**

- Publisher uses a separate, short-lived, repository-scoped credential.
- Artifact is written to the official registry.
- Digest is captured from the registry and stored in release metadata.
- Tags cannot be overwritten, or production does not rely on mutable tags.
- Signatures/attestations verify cleanly.

**Change environment**

- Promotion references a published digest.
- Target environment and namespace configurations are accurate.
- Approvals are granted by independent identities when required by policy.
- Pipelines can modify only the assigned repository/path or Kubernetes resources.
- Rollouts, smoke tests, and SLIs are verified.
- Prior rollback digest and compatibility have been reviewed.

**Audit and operations**

- Release ID links source, build, artifact, approval, and deployment.
- Audit logs meet retention requirements.
- Credential rotation and break-glass procedures exist.
- Each pipeline/job and resource has an owner.

## 19. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| One token used for build, publish, and deploy | Compromised credential compromises the entire chain | Separate identities and least privilege per job |
| Build job holds production kubeconfig | Untrusted build code can alter environments | Grant no cluster permissions to build jobs |
| Publisher holds registry admin permissions | Can delete repositories or alter policies | Grant push only to assigned repositories |
| Deploying via mutable tags | Same manifest can run different content | Pin image digests and protect tags |
| Rebuilding when promoting to production | Production artifact differs from tested artifact | Build once, promote the same digest |
| Self-approving promotions | Loses independent control | Protected environments and separate approver identities |
| GitOps controller holds cluster-wide `cluster-admin` | Repository compromise affects multiple tenants | Separate projects/controllers and restrict RBAC |
| Secrets printed to logs | Credentials can be harvested from retained logs | Masking, redaction, and secret managers |
| Not saving provenance/SBOMs | Hard to trace origin and evaluate dependency risks | Attach evidence to digests |
| Rollback changes only image while ignoring schema | Older version incompatible with newer data | Backward-compatible migrations and rollback plans |

## 20. Self-Check

1. Why should build jobs not hold production deployment permissions? **Because build code and dependencies may be untrusted; separating permissions limits blast radius if a job or token is compromised.**
2. What permissions does a publisher need? **Permission to push artifacts to assigned repositories and write required metadata; no permission to modify Kubernetes clusters.**
3. Why should images be deployed by digest? **Digests identify immutable content, preventing tags from being repointed to different images.**
4. How does promotion differ from building? **Promotion selects an already-published artifact and changes an environment to use it; it does not recreate binaries/images.**
5. How does GitOps help separate deployment permissions? **Pipelines update a configuration repository; the GitOps controller reconciles resources inside the cluster under separate permissions.**
6. What roles do SBOMs, provenance, and signatures play? **SBOMs list components; provenance describes origin/build process; signatures verify signer identity and integrity.**
7. What must a production approval record capture? **Release ID/digest, environment, approver identity, timestamp, change record, and decision.**
8. Is image pull permission the same as deploy permission? **No. Pull allows runtimes to fetch images; deploy allows modifying Kubernetes resources.**
9. Does rolling back an image reverse database migrations? **No. Separate backward-compatible migration and recovery strategies are required.**
10. Why is an end-to-end release ID needed? **To link source, build, artifact, approval, environment change, and rollout results in an audit trail.**

Separating permissions across building, publishing artifacts, and changing environments establishes clear boundaries across the release chain. Builds create candidates from verified source; publishers place policy-compliant artifacts into registries and record digests plus evidence; promotions select exact digests to alter environments through GitOps or scoped deploy permissions. Use separate identities, short-lived credentials, risk-appropriate independent approvals, and end-to-end audit trails to minimize blast radius, ensure tested artifacts match released artifacts, and enable precise incident investigations.
