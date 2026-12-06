# Promoting the Same Verified Artifact Across Environments

Promotion means changing which environment is permitted to deploy an artifact that has already been selected and verified. If dev tested image A, but the pipeline rebuilds a different image for staging and builds yet another one for production, the evidence from dev does not directly prove what will run in production.

In GitOps with Argo CD, a clear structure separates two responsibilities: CI builds and publishes an artifact with a specific identity; the promotion process updates each environment's desired state to reference that artifact. Argo CD reconciles desired state with the cluster, while verification gates decide when an artifact qualifies for the next environment.

This lesson focuses on keeping the artifact unchanged across environments, allowing intentional environment-specific configurations to differ, and recording evidence tied to the exact artifact, config revision, and target.

## 1. What does "the same artifact" mean?

For a container image, a strong form of identification is the repository and digest of the manifest or image index:

~~~text
registry.example.com/payments@sha256:<REAL_DIGEST>
~~~

The same tag is not enough:

~~~text
dev:     payments:release-42 → digest A
staging: payments:release-42 → digest B
prod:    payments:release-42 → digest C
~~~

The tag name is identical, yet the contents can differ if the registry allows tag overwrites. Conversely, two reference names can point to the same artifact if their underlying contents/manifests are genuinely identical and verified.

A promotion flow that preserves the same artifact:

~~~text
Source commit S
    → CI builds/publishes artifact A
    → dev runs A and verifies
    → staging runs A and verifies
    → production runs A and verifies post-deployment
~~~

If multi-architecture artifacts are needed, you can keep a single selected image index and record the platform manifests belonging to that index. Do not confuse amd64 and arm64 using different platform manifests with arbitrarily rebuilding per environment. [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/).

An artifact can also be a chart package, an OCI bundle, or a set of rendered manifests. You must state explicitly which artifact type is being preserved; "same release" may refer to a collection of jointly identified artifacts.

## 2. Same artifact does not mean identical configuration

An application typically needs differences across environments:

| Component | Valid Differences Example |
|---|---|
| Namespace/destination | payments-dev and payments-prod |
| Replicas/resources | One replica in dev, multiple replicas in prod |
| Endpoints | Environment-specific databases and services |
| Credential references | Secrets managed separately per environment |
| Logging/feature flags | Values approved for each environment |
| Network/storage | Target ingress, storage class, and policies |

These differences do not necessarily require rebuilding code. If the application supports runtime configuration, the artifact can stay identical while config changes per environment.

What needs to be verified is:

~~~text
Artifact A
    + environment configuration E
    + desired config revision C
    + target T
    → approved deployment result
~~~

Do not copy the entire dev overlay to prod just to "keep them the same." You could accidentally carry over debug logging, low replica counts, test endpoints, or inappropriate permissions.

If an application forces environment configuration to be baked into the build, you must acknowledge that each build may be a different artifact. You can adjust the configuration architecture where appropriate, or manage a release bundle containing multiple separate artifacts; do not use the same label to mask differences.

## 3. Four identities that should be recorded separately

| Identity | Meaning |
|---|---|
| Source code commit | Code used to build the application |
| Build/publish record | Pipeline, toolchain, and artifact creation result |
| Artifact digest | Content of the selected artifact |
| GitOps config commit | Environment desired state, parameters, and artifact reference |

Example:

~~~yaml
releaseId: payments-candidate-42
sourceCommit: "<FULL_SOURCE_COMMIT>"
buildRun: "<BUILD_RUN_ID>"
artifact:
  repository: registry.example.com/payments
  digest: "sha256:<REAL_DIGEST_A>"
promotions:
  dev:
    configCommit: "<DEV_CONFIG_COMMIT>"
    verification: "<DEV_EVIDENCE_ID>"
  staging:
    configCommit: "<STAGING_CONFIG_COMMIT>"
    verification: "<STAGING_EVIDENCE_ID>"
  prod:
    configCommit: "<PROD_CONFIG_COMMIT>"
    verification: "<PROD_EVIDENCE_ID>"
~~~

This is an illustrative release record, not a built-in Argo CD schema. Do not include tokens or secret values in general records.

The dev/staging/prod config commits may differ while the artifact digest remains the same. Multiple applications might also share a config repo commit while referencing different artifacts. A Git SHA does not automatically substitute for artifact identity.

## 4. Dividing responsibilities across CI, promotion, and Argo CD

~~~mermaid
flowchart LR
    S["Source code commit"] --> C["CI build / test / publish"]
    C --> A["Artifact A with digest"]
    A --> D["Dev promotion"]
    D --> V1["Dev verification tied to A and config"]
    V1 --> ST["Staging promotion PR keeping A"]
    ST --> V2["Staging verification tied to A and config"]
    V2 --> P["Prod promotion PR keeping A"]
    P --> V3["Post-deployment prod verification"]
    G["GitOps desired state"] --> AR["Argo CD reconciliation"]
    D --> G
    ST --> G
    P --> G
~~~

### CI creates the artifact

CI is responsible for building from the selected source, running appropriate checks, publishing the artifact, and recording the digest from the registry. If provenance/SBOM or signatures exist, attach them to the exact artifact following your trust workflow.

Once artifact A is selected, promotion steps must not silently re-invoke the application build and pull a new artifact under the same release name.

Rebuilding the same source commit also does not guarantee identical bytes: base images, network-fetched dependencies, timestamps, or the build environment may have changed.

### Promotion updates desired state

Promotion selects the specific artifact, target, and corresponding config, passing through defined reviews and gates. The result is typically a commit or PR updating the image digest or release reference in the target environment.

### Argo CD performs reconciliation

Argo CD retrieves the selected config, renders, diffs, and syncs according to operations and policies. It does not automatically know all business-test evidence solely from Synced/Healthy status.

Argo CD's CI automation documentation describes the flow of build/publish, updating Git configuration, and syncing. When autosync is configured appropriately, the pipeline may only need to update Git instead of also holding permission to trigger target syncs. [Automation from CI](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

## 5. Evidence-based promotion workflow

Promoting A from dev to staging should answer:

1. Which artifact is being proposed?
2. Who/which CI job built that artifact from which source?
3. Did dev evidence genuinely test A?
4. What config will staging use?
5. Is the diff within the approved scope?
6. After sync, is staging actually running A?
7. Do the required functional/load/observability checks pass?
8. If they fail, what is the desired source and recovery plan?

A gate might require:

~~~text
Selected artifact digest: A
Rendered config revision: C
Environment/target: staging/T
Test suite and version: Q
Result: PASS
Observation window: sufficient per policy
Approval: tied to the exact A/C/T tuple
~~~

No reported errors does not mean successful testing occurred. Unrun tests, missing metrics data, or an unobservable target must be distinguished from PASS.

Latency, error rate, and observation duration thresholds must be defined by operations per service; do not treat a generic number as a guarantee for every system.

## 6. Prepare the artifact before modifying GitOps

You can inspect registry digests with an appropriate tool. For example, if you have Docker Buildx and read access:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/payments:candidate-42
~~~

Inspect the manifest/index-level digest and published platforms. Do not take a single layer digest or a local Docker image ID instead of the artifact identity to deploy. [Docker imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/).

After obtaining the digest:

- Record it from a trusted registry source.
- Verify identity/provenance and relevant security policies.
- Ensure targets have permissions and network routes to pull it.
- Retain the artifact for the required rollout and rollback window.
- Verify compatible architectures and runtime.
- Record the digest so subsequent steps do not merely re-resolve a mutable tag.

If a candidate tag moves to B after A has been approved, promoting A must still use digest A from the record—do not read the tag again and treat the new result as A.

## 7. Lab: one artifact across dev, staging, and prod

The lab uses three namespaces on a single lab cluster to focus on promotion. You can scale this to three clusters by changing destination mappings; the artifact identity principle stays the same.

`prod` names in the lab do not imply using real production infrastructure.

### 7.1. Prerequisites

You need:

- An application artifact A published by CI with a real digest.
- An older artifact D0 to observe version transition; if you only have one artifact, you can still check references but won't fully simulate a change.
- Application images compatible with the lab manifest; the examples below assume HTTP port 8080 and endpoint `/healthz`.
- A GitOps repo readable by Argo CD.
- Namespaces `payments-dev`, `payments-staging`, `payments-prod` bootstrapped.
- AppProject and target rights scoped only to the needed repos, destinations, and resources.
- Appropriate per-namespace registry credentials if needed.
- Manual sync during practice, with autosync not yet enabled.
- No other promotion overwriting lab paths during testing.

If the image does not expose the HTTP interface shown in the example, adjust probes/ports to match the real artifact before verifying. Do not treat sample manifests as a contract for all applications.

### 7.2. Repository structure

~~~text
gitops/
├── apps/
│   └── payments/
│       └── base/
│           ├── deployment.yaml
│           └── kustomization.yaml
├── environments/
│   ├── dev/kustomization.yaml
│   ├── staging/kustomization.yaml
│   └── prod/kustomization.yaml
└── argocd/
    └── applications/
~~~

The base holds shared resources. Each overlay owns the artifact reference and environment-specific configuration.

### 7.3. Application base

`apps/payments/base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
  labels:
    app.kubernetes.io/name: payments
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
    spec:
      containers:
        - name: application
          image: application-image
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
          envFrom:
            - configMapRef:
                name: payments-config
~~~

`apps/payments/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
~~~

`application-image` is a placeholder name for overlays to replace, not a real artifact to apply directly. The base has no environment ConfigMap yet; only render or deploy complete overlays.

### 7.4. Dev receives artifact A

`environments/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments-dev
resources:
  - ../../apps/payments/base
images:
  - name: application-image
    newName: registry.example.com/payments
    digest: "sha256:<REAL_DIGEST_A>"
configMapGenerator:
  - name: payments-config
    literals:
      - APP_ENV=dev
      - LOG_LEVEL=debug
~~~

### 7.5. Staging initially holds artifact D0

`environments/staging/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments-staging
resources:
  - ../../apps/payments/base
images:
  - name: application-image
    newName: registry.example.com/payments
    digest: "sha256:<REAL_DIGEST_D0>"
configMapGenerator:
  - name: payments-config
    literals:
      - APP_ENV=staging
      - LOG_LEVEL=info
~~~

### 7.6. Prod initially holds artifact D0 and specific config

`environments/prod/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments-prod
resources:
  - ../../apps/payments/base
images:
  - name: application-image
    newName: registry.example.com/payments
    digest: "sha256:<REAL_DIGEST_D0>"
replicas:
  - name: payments
    count: 2
configMapGenerator:
  - name: payments-config
    literals:
      - APP_ENV=prod
      - LOG_LEVEL=info
~~~

Replace all placeholder digests and repositories with real artifacts before rendering or syncing. Differences in namespace, ConfigMap, or replicas are intentional; the three manifests are not expected to be identical.

Kustomize provides image, replica, and composition transformations for this use case. [Kubernetes Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

### 7.7. Render to inspect scope

~~~bash
kubectl kustomize environments/dev > rendered-dev.yaml
kubectl kustomize environments/staging > rendered-staging.yaml
kubectl kustomize environments/prod > rendered-prod.yaml

rg 'image:' rendered-dev.yaml rendered-staging.yaml rendered-prod.yaml
~~~

Confirm each command succeeds and outputs are non-empty. Expect dev to use A, and staging/prod to use D0. No placeholder names should remain in the output, namespaces should be correct, and ConfigMap references should be rewritten appropriately.

A shared base can impact all three environments. Therefore, a promotion PR must verify that outputs of untargeted environments do not change unexpectedly; do not just check changed filenames.

## 8. Map Applications per environment

| Application | Source path | Namespace |
|---|---|---|
| payments-dev | environments/dev | payments-dev |
| payments-staging | environments/staging | payments-staging |
| payments-prod | environments/prod | payments-prod |

Example staging Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: payments-lab
  source:
    repoURL: https://github.com/example/payments-gitops.git
    targetRevision: main
    path: environments/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
~~~

Create the remaining Applications with corresponding mappings, keeping names and destinations accurate. Projects, namespaces, credentials, and permissions must be prepared beforehand. The example omits automated sync so learners can act deliberately.

Tracking `main` is a lab choice. When you need to hold an exact config revision across a long approval stage, you can use desired pinning or suitable serialization/gate mechanisms. A revision-specific sync operation does not by itself alter the Application's branch-tracking desired policy.

If Applications are managed by a root app or ApplicationSet, modify promotion-related fields in that controlling source; do not use live patches as a second release source.

## 9. Verify dev is actually running A

Before using dev evidence as a gate:

~~~bash
argocd app get payments-dev --refresh
argocd app diff payments-dev
argocd app sync payments-dev
argocd app wait payments-dev --sync --health --timeout 180
~~~

Then inspect the target:

~~~bash
kubectl --context=target-lab -n payments-dev \
  rollout status deployment/payments --timeout=180s

kubectl --context=target-lab -n payments-dev get pods \
  -l app.kubernetes.io/name=payments -o json |
  jq '.items[] | {
    pod: .metadata.name,
    requested: [.spec.containers[].image],
    running: [.status.containerStatuses[]? | {
      name: .name,
      imageID: .imageID,
      ready: .ready
    }]
  }'
~~~

Compare the requested image against digest A. Runtime `imageID` formatting depends on the container runtime and platform; if A is an index digest, check the corresponding platform manifest relationship rather than blindly comparing strings.

Continue with functional checks via the appropriate service interface, not just readiness. Save results linked to artifact A, the actually applied GitOps config revision, and the dev target.

"dev Healthy" evidence is insufficient if dev is still running D0, or if new Pods have not finished replacing old Pods. You must confirm the workload is at the right version and rollout has completed according to criteria.

## 10. Promote A to staging via a scoped Git change

After the dev gate, update **only staging's artifact reference**:

~~~diff
 images:
   - name: application-image
     newName: registry.example.com/payments
-    digest: "sha256:<REAL_DIGEST_D0>"
+    digest: "sha256:<REAL_DIGEST_A>"
~~~

Preserve `APP_ENV=staging`, `LOG_LEVEL=info`, namespace, and target-specific configurations. Do not copy the dev overlay wholesale.

A promotion PR should include:

~~~text
Artifact: repository@digest A
Build source: source commit and build record
Dev evidence: exact A/config/target
Target environment: staging
Config changes: modified files and fields
Artifact being replaced: D0
Render/diff result: expected scope
Post-sync verification:
Recovery plan:
~~~

Do not review only a single digest line: inspect whether the PR modifies the shared base, other images, charts/values, or sensitive out-of-scope fields.

After merging, record the real config commit. Refresh and diff the Application and ensure it selects the approved desired state.

In a lab without concurrent changes:

~~~bash
argocd app get payments-staging --refresh
argocd app diff payments-staging
argocd app sync payments-staging
argocd app wait payments-staging --sync --health --timeout 180
~~~

This sync command does not lock the branch against a new commit. Production needs appropriate gates and concurrency controls; if inputs changed beyond the approved set, re-evaluate or hold the exact desired revision.

The CLI supports syncing to a specific revision:

~~~bash
argocd app sync payments-staging --revision "<APPROVED_CONFIG_COMMIT>"
~~~

This selects a revision for the operation and retains parameter overrides per CLI semantics; it does not automatically change `spec.source.targetRevision` away from the branch. You must inspect desired state afterward and avoid automation applying an unintended revision. With multiple sources, specify all corresponding revisions completely. [app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Verify staging similarly to dev, plus integration and environment-appropriate tests. Staging results only count as evidence for A if the runtime and config match the recorded tuple.

## 11. Promote to prod keeping A while reviewing prod config

After the staging gate:

- Select **A again from the approved record**, rather than resolving a tag or blindly reading "current staging."
- Update prod's digest from D0 to A.
- Preserve the approved namespace, replicas, and prod config.
- Render and evaluate all changes.
- Verify dependencies, data migrations, and rollback capability.
- Merge according to permission/review policies.
- Sync within permitted windows/operations.
- Verify runtime and business behavior post-deployment.

A sync window is a time condition, not evidence that an artifact passed staging. Promotion approval, time policies, and sync permissions must be treated as separate layers. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Lab operation example:

~~~bash
argocd app get payments-prod --refresh
argocd app diff payments-prod
argocd app sync payments-prod
argocd app wait payments-prod --sync --health --timeout 180

kubectl --context=target-lab -n payments-prod \
  rollout status deployment/payments --timeout=180s
~~~

Compare requested/runtime artifacts, rollout status, logs/metrics, and service checks. If the application requires an observation period after Ready, record results after that window.

Expected final table:

| Environment | Artifact | Config | Verification Status |
|---|---|---|---|
| dev | A | Dev config | PASS with corresponding evidence |
| staging | A | Staging config | PASS with corresponding evidence |
| prod | A | Prod config | Verified post-deployment |

The three configs may differ; the promoted artifact is A.

## 12. Prevent stale approvals and concurrent promotions

An error-prone scenario:

~~~text
10:00 staging verifies A
10:10 prod PR for A is approved
10:15 staging moves to B
10:20 bot reads current staging digest and updates prod
~~~

If the bot grabs B, the approval for A has been misused. You must promote the exact identity A recorded in the request and evidence, not read a moving pointer.

An approval should bind at least:

~~~text
artifact digest
approved config/release inputs
environment/target
test evidence
approver/policy
timestamp and expiration conditions if applicable
~~~

Coordination safeguards can include:

- Serialize promotions targeting the same environment/Application.
- Verify the current artifact still matches the expected prior state before updating.
- Ensure PR contents were not modified after approval without a fresh gate.
- Use immutable candidate/release records instead of "latest staging."
- Make operations idempotent: if A is already correctly applied, verify/complete rather than triggering a new build.
- Halt on desired state conflicts instead of forcing an overwrite.
- Re-evaluate evidence if charts, configs, targets, or critical conditions change.

Not every config change requires re-running the entire test suite in the exact same way; policy should specify which changes invalidate a gate. However, never silently attach an old PASS to a different set of inputs.

## 13. Different registries across environments

An organization may require separate dev, staging, and prod registries. Copying artifacts must not become an implicit rebuild.

The process must make clear:

1. Select source artifact A by digest.
2. Copy/mirror with a verified tool and format.
3. Verify the digest, manifest/index, and platforms at the destination.
4. Verify required layers/artifacts are pullable.
5. Preserve or establish evidence/signatures per target trust policy.
6. Record source/target mapping and artifact identity.
7. Verify the target has permissions to pull the destination reference.

Do not assume a retag/copy operation across all tools and registries always preserves the manifest digest. Media-type conversions, re-packing, or generating a different index can change the identity.

If the destination digest differs, explain the exact relationship and evidence; do not claim "exact same artifact bytes" simply because the version name matches. When the goal is preserving the artifact by digest, choose a copy method that preserves manifests and verify it.

SBOMs, provenance, signatures, or OCI referrers should not be assumed to be copied automatically alongside the primary image. Check the capabilities and policies of your actual tools and registries.

## 14. Application artifacts vs. configuration artifacts

There are at least two models:

| Model | Preserved Artifact | Environment Differences |
|---|---|---|
| Image + runtime configuration | Image digest A | Values, ConfigMap/Secret references, resource policies |
| Rendered manifest bundle | Specific bundle artifact | Bundle may already be environment-specific or retain defined transforms |

If you already rendered production namespaces/domains into a bundle, the dev and prod bundles may differ even when using the same image. State "same image" clearly instead of calling every output the same artifact.

With Helm, pin both the chart and image when they are release components that must stay fixed. Changing the chart in prod while keeping only image A can alter resources, security, or lifecycle; staging testing a different chart does not prove the new prod combination.

With multiple sources, record the revisions of the chart, values, and dependencies. With ApplicationSet, control Application generation inputs and child sources. A single digest in values does not freeze the entire system.

## 15. When verification fails

### Before prod receives A

If staging fails:

- Stop promotion of A to prod.
- Identify whether the failure is in the artifact, config, dependency, or target.
- Record FAIL/blocked with the exact inputs.
- If code is fixed and produces artifact B, B is a new candidate.
- If only config is fixed, record the new config and re-run appropriate gates.
- Do not overwrite tag A to point to B while keeping A's evidence.

### After prod has received A

Assess blast radius and the response plan. You may need to pause rollout, reduce traffic, or restore the prior artifact D0 via a desired-state change reviewed appropriately for the incident severity.

Recovery is not merely a temporary runtime action:

~~~text
Update prod desired source to known-good set
    → review diff and data conditions
    → controlled sync
    → verify runtime/service
    → keep Git source and automation consistent
~~~

If you only roll back live while Git/root/ApplicationSet still requests A, automation may reapply A. Autosync documentation specifies constraints around rollbacks; choose an appropriate GitOps flow and verify actual operations. [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

The old artifact must still be pullable. Rolling back an image does not automatically undo schema or data migrations. Migration/hook images must also be identified and verified as part of the release.

## 16. Observability and promotion records

Track all layers thoroughly:

| Layer | Evidence |
|---|---|
| CI | Source, build run, artifact digest, and artifact checks |
| GitOps | PR/merge commit, env path, and approved diff |
| Argo CD | Desired/resolved source, operation, and sync result |
| Kubernetes | Workload/Pod spec, rollout, and runtime image report |
| Service | Functional checks, error/latency, and appropriate data checks |
| Governance | Approval matching inputs/target, exceptions, and accountable owner |

Synced does not mean the artifact was definitely tested in the previous environment. Healthy also does not substitute for a business test.

If a shared repo gets a new commit that only edits staging, dev might report a new config repository revision while its image digest remains A. Thus, do not judge whether an artifact changed solely by whether a commit is newer or older.

Record desired artifact and observed artifact separately. During rollout, D0 and A Pods may temporarily coexist; the completion point must align with rollout and observation criteria.

## 17. Mistakes that invalidate "verified" claims

| Mistake | Consequence |
|---|---|
| Rebuilding per environment under the same release ID | Test evidence is not firmly tied to final contents |
| Promoting only mutable tags | Reference may change after approval |
| Copying the entire dev overlay to prod | Carries inappropriate configuration |
| Approving A then bot picks latest staging | May deploy B using A's approval |
| Checking only green Argo CD status | Misses runtime identity and service tests |
| Pinning main image while ignoring migration/sidecar | Release still contains unverified artifacts |
| Changing chart in prod while keeping image A | Manifest/security/lifecycle combination not equivalently verified |
| Failing to retain old artifacts | Rollback hits pull errors |
| Patching live without fixing desired source | Automation may reapply faulty state |
| Two promotions force-overwriting the same path | Loses decisions and evidence of one candidate |
| Marking PASS when metrics/tests have no data | Fails to prove the gate was met |
| Same source commit but building a new image | Insufficient to call it the same artifact |

## 18. Lab completion criteria

Learners should have:

1. Identity of artifact A and corresponding CI/source record.
2. Evidence that dev actually runs A.
3. Staging PR promoting only A while preserving staging config.
4. Staging evidence tied to A/config/target.
5. Prod PR taking A from the approved record.
6. Rendered output with accurate namespaces/resources and no unintended changes.
7. Evidence that prod runs the corresponding artifact and passes post-rollout checks.
8. Distinction between desired config revision and artifact digest.
9. Clear concurrency/stale-approval prevention and retry plans.
10. Recovery plan with old artifact retention and documented data constraints.

If practicing on a cluster, clean up lab namespaces and resources according to lifecycle policy, keeping connections and permissions intact until cleanup completes. Do not purge registry artifacts needed for audit or rollback outside an approved plan.

## 19. Self-check questions

1. Why does the same source commit not guarantee two builds produce the same artifact?
2. Does the same image digest require identical replicas/endpoints across environments?
3. Which three questions do source commit, config commit, and artifact digest answer?
4. Why must an approval for A not be used to deploy latest staging?
5. What must be verified beyond Application Synced/Healthy?
6. If the chart changes in prod while image A stays the same, is staging evidence still sufficient?
7. What must be verified when copying across registries to preserve artifact identity?
8. How should runtime `imageID` and index digest be compared for multi-architecture images?
9. When config changes while the artifact stays the same, which gates need re-evaluation?
10. Why must a rollback stay synchronized with the GitOps desired source?

## References

- [Argo CD Automation from CI](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/): separating build/publish, updating Git, and syncing.
- [Argo CD Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/): configuration management and immutable inputs.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/): tags/digests, pull policy, and image platforms.
- [Docker imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting artifact digests and manifests/indexes.
- [Kubernetes Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): overlays and image transformations.
- [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/): sync operations and revisions.
- [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/), [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): sync conditions and automation interactions.