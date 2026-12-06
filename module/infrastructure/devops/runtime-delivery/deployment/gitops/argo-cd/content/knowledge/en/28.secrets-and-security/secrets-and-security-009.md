# Controlling Image Sources, Manifest Packages, and Dependencies Entering Deployment

An Application can read from an allowed Git repository and still render an unreviewed chart dependency, an init container from a different registry, or a retagged image. Therefore, deployment source controls must cover the entire input chain, not just `spec.source.repoURL`.

This lesson builds control layers for images, manifest packages, and dependencies within the Argo CD pipeline. We distinguish storage location, content identity, proof of who/which build produced an artifact, and the decision to allow deployment; then we practice a Git source using digest-pinned images and an admission guard in a lab namespace.

## 1. Four attributes to verify separately

| Attribute | Question | Example evidence |
| --- | --- | --- |
| Permitted source | Where does the artifact come from and who may put it there? | Repository/registry allowlist, publish rights, and PRs |
| Integrity | Are we using the exact selected content? | Git commit, OCI/image digest, package checksum checked against trusted source |
| Provenance | Who/which build channel produced this content from which inputs? | Signatures and provenance/attestations verified against trust policy |
| Release approval | Is this content allowed in this environment right now? | Reviews, tests, policies, promotion decisions, and time-bound exceptions |

A digest fixes content, yet does not prove the content is good. A valid signature from an untrusted identity does not grant release approval. Even an internal registry can hold unapproved images if any pipeline can push to the same repository.

Argo CD `Synced`/`Healthy` reflect reconciliation and health aspects, not supply-chain verification. To conclude a release is authorized, tie evidence to the exact artifacts and configurations deployed.

## 2. Map all inputs

```mermaid
flowchart LR
    S[Source code and build definition] --> B[Verified build]
    B --> I[Container image and digest-bound evidence]
    G[Reviewed Git config] --> R[Render with known tool/version]
    H[Chart or OCI manifest package] --> R
    D[Dependencies and extra values/bases] --> R
    I --> M[Final image reference in manifest]
    R --> M
    M --> P[CI policy and review]
    P --> A[Argo CD reconciles approved source]
    A --> K[Cluster admission]
    K --> W[Workload and runtime observability]
```

The inventory table must include indirect inputs:

| Input group | Easily overlooked items |
| --- | --- |
| Workload images | `containers`, `initContainers`, sidecars, ephemeral containers, Jobs/CronJobs/hooks, custom workloads creating Pods |
| Git config | Submodules/LFS, remote bases, file generators, scripts/plugins, source overrides |
| Helm | Main chart, subcharts/dependencies, values files, parameter overrides, hook images, and CRDs |
| Kustomize | `resources`/`components`, remote refs, patches, image transformations, generators/plugins |
| OCI manifest packages | Artifact digest, media types/layers/paths, YAML/chart contents inside the package |
| Renderer | Helm/Kustomize/CMP image/version, plugin code, and outbound connections during `generate` |
| Cluster admission | Mutating webhooks adding sidecars/images, policy exemptions, and controllers spawning secondary resources |

Do not just `grep` a directory for `image:` lines and consider it complete. Templates can assemble image strings from values, hooks can appear only under certain flags, or webhooks can inject images post-render. Use proper parsers/renderers and inspect post-admission Pods in the scope under verification.

## 3. `AppProject` limits sources, but it is not an image allowlist

Use a dedicated project with explicit repositories/destinations/kinds, avoiding letting ordinary apps choose a stronger project or edit their own project. `sourceRepos` controls which sources an Application may use; `namespaceResourceWhitelist` controls kinds, not individual `image` fields inside a Deployment.

Example project for the lab:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: source-policy-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/source-policy-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: source-policy-workload
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
```

Replace the Git URL with your real lab repository. This is the source/kind/destination boundary layer per [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/); it does not specify which registry Deployment images must come from, or whether digests or signatures are present.

Also do not treat `sourceRepos` as a firewall for all dependencies. Argo CD docs note the repository allowlist restricts only the initial source, whereas Helm/Kustomize can follow extra sources such as chart dependencies and remote bases. See [Remote bases and Helm chart dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

Combine dependency reviews, credential scoping, and renderer egress limits. A `NetworkPolicy` allowing HTTPS to broad IPs knows nothing about artifact URLs/paths/trust; it is a supporting layer, not a replacement for content verification.

## 4. Images: fully qualified names, digests, and artifact-building identities

### 4.1. Avoid letting the runtime guess sources

Use fully qualified names such as `registry.example.com/approved/lab-web`, rather than `lab-web`, which causes runtimes to apply default registries/namespaces. Allowlists must parse/match exact registries and repositories; naive `startsWith("registry.example.com")` checks can match unintended longer hostnames.

If using regexes, anchor the entire string and escape dots. If your policy engine has a dedicated image-reference parser, prefer that capability. Do not let unusual tag/digest syntax make checkers parse references differently from the runtime.

### 4.2. Pin verified content

Content-addressed deployment form:

```yaml
containers:
  - name: web
    image: registry.example.com/approved/lab-web@sha256:ACTUAL_64_HEX_CHAR_DIGEST
```

This is a placeholder; substitute the real digest of the approved artifact before render/apply. Tags like `1.8.2` are helpful for humans, yet can be moved if the registry permits. `imagePullPolicy: Always` does not make a tag immutable. Kubernetes describes how digests fix content in [Images](https://kubernetes.io/docs/concepts/containers/images/).

Do not treat arbitrary tar checksums, local image IDs, or config digests as the manifest digest Kubernetes pulls. For multi-arch images, clarify whether you pin the image index or platform manifest, and verify supported node platforms. Runtime `imageID` may report a platform digest differing from the pinned index digest; do not assume a mismatch without checking which object was hashed.

### 4.3. Internal registries need separate release zones

You can separate build/quarantine areas from approved/release areas. Promotion transfers/copies vetted content into the permitted destination and re-verifies digests and associated evidence after registry operations.

Do not assume every mirroring tool preserves bytes/digests, signatures, or OCI referrers identically. Verify actual output. If digests or attached evidence formats change, verify the target artifact per trust policy rather than marking "signed upstream" and skipping checks at the new destination.

Separate credentials by role: build publisher, promoter, verifier, and node pull. Nodes with pull rights should not hold push rights; Git editors should not automatically modify artifacts under digest/retention policies.

### 4.4. Verify signatures by trusted key or identity

Example checking an image digest using a public key distributed by the platform over an authenticated channel:

```powershell
$imageRef = 'registry.example.com/approved/lab-web@sha256:ACTUAL_64_HEX_CHAR_DIGEST'
if ($imageRef.Contains('ACTUAL_64_HEX')) { throw 'Resolve the approved artifact digest first' }
cosign verify --key C:/lab-trust/image-release.pub $imageRef
if ($LASTEXITCODE -ne 0) { throw 'Image signature verification failed' }
```

This is a verification example; it neither signs nor publishes images. Do not take a public key supplied by the untrusted artifact itself and treat it as the publisher's key. Command success proves the signature conditions checked by the verifier; it does not prove functional tests or full provenance meet policy.

With keyless signing, constrain certificate identity and OIDC issuer to the intended release workflow. Do not allow any identity/any issuer just to make `verify` pass. Per [Cosign verification](https://docs.sigstore.dev/cosign/verifying/verify/), digest in payload and identity are conditions that must be verified appropriately.

Provenance also requires verifying subject digest, builder, source revision, build parameters/materials, and organizational expectations. Merely seeing an SBOM file or an attestation does not mean their contents were evaluated. See [SLSA artifact verification](https://slsa.dev/spec/v1.2/verifying-artifacts).

## 5. Manifest packages, Helm charts, and OCI artifacts

### 5.1. Package does not equal container image

An OCI artifact used as an Application source can hold YAML or a Helm chart. The manifest package digest fixes package contents; it does not fix all container images referenced inside if they remain mutable tags.

Example OCI source by digest where supported by Argo CD:

```yaml
source:
  repoURL: oci://registry.example.com/approved/manifests/lab-web
  targetRevision: sha256:ACTUAL_MANIFEST_PACKAGE_DIGEST
  path: .
```

Placeholders must be replaced with real artifact digests. Check media types/layers/paths and release support. Do not conflate general OCI source configuration with all Helm repository credential configurations, as conventions differ. See [Argo CD OCI sources](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Package artifacts must be scanned/reviewed: resource kinds, namespaces, privileges, hooks, webhooks, CRDs, image references, and diffs against the prior approved version. "Downloaded over HTTPS" verifies only transport/server per trust, not package contents.

### 5.2. Helm chart versions and dependency locks

Pinning exact chart versions narrows selection, yet registries/repositories can allow republishing the same name/version. Immutability policies or package/checksum/signature checks against trusted evidence are needed.

Example `Chart.yaml` in a reviewed internal chart:

```yaml
apiVersion: v2
name: lab-stack
version: 0.1.0
dependencies:
  - name: approved-cache
    version: 3.2.1
    repository: https://charts.example.com/approved
```

Generate/review `Chart.lock` during intentional dependency updates. During reproduction, use `helm dependency build` with the approved lock rather than re-resolving full version ranges. Without a lock, build can behave like update; see [helm dependency build](https://helm.sh/docs/helm/helm_dependency_build/).

`Chart.lock` does not prove every byte of every package is trusted content. Do not interpret lock digest fields as signatures or complete content hashes for all tarballs. Record package checksums/digests and verify provenance/source per separate policy.

If using Helm provenance, verify packages against controlled public keyrings and matching `.prov` files. See [Helm Provenance and Integrity](https://helm.sh/docs/topics/provenance/). Do not assume Argo CD rendering a chart automatically runs all `helm verify` steps CI used; verify integration/version and where enforcement actually occurs.

### 5.3. Review the final manifests, not only primary values

Charts can add hook Jobs, init containers, or sidecars under a different values branch. Inspect the full rendered inventory with real values/parameters/namespaces/Kubernetes version. An `image.repository` key in values does not guarantee all subcharts use that same registry.

With multi-source Apps, record each source's order/identity alongside chart version, values Git SHA, and effective overrides. A values source change can alter images or privileges without changing the chart version. A chart source's signature does not automatically cover values coming from another repository.

## 6. Kustomize, Git, and renderer dependencies

With Kustomize, prefer reviewed bases/components and pin remote refs to immutable commits whenever external sources are required. Branches or tags can move per upstream policy. A fixed config commit can still render differently if a remote base tracks a branch.

You can vendor dependencies into controlled sources or internal mirrors alongside upstream revision/checksum info and update workflows. Vendoring stabilizes inputs, yet does not automatically make dependencies trustworthy; inspect contents and license/retention per organizational process.

Also review Git submodules/LFS, Helm dependency URLs, OCI layers, and downloads executed by CMPs/plugins. Allow renderers to access only genuinely needed sources; do not let plugins download and run tools from mutable URLs during `generate`.

Pin and manage renderer versions/images. Different Helm/Kustomize/CMP versions can produce different outputs from the exact same source revision. CI should use rendering versions/configs compatible with Argo CD and compare identical inputs rather than relying on whatever tool version happens to sit on a laptop.

Pre-rendered YAML packages generated in CI can reduce runtime dependencies during Argo CD generation. When choosing that model, maintain clear linkage across source code, renderer, output artifact, signature/provenance, and deployed commit/package. Do not commit massive generated output without traceability to the pipeline that produced it.

## 7. Git Source Integrity in Argo CD

### 7.1. Capabilities by version

Current docs describe `AppProject` `.spec.sourceIntegrity` and the Git GnuPG method, introduced in the Argo CD 3.5 line. Legacy `signatureKeys` is being replaced and is not used alongside `sourceIntegrity`. Check installed controller/server/CRD versions and release docs; do not infer field availability from apiVersion `v1alpha1`.

```powershell
argocd version --client
kubectl --context gitops-lab explain appprojects.spec.sourceIntegrity --api-version=argoproj.io/v1alpha1
```

A local binary does not prove server/controller run the same version. If unsupported, use the source-verification path designed for older releases or plan upgrades separately; do not drop policies and claim enforcement. See [Source Integrity overview](https://argo-cd.readthedocs.io/en/stable/user-guide/source-integrity/).

### 7.2. Example explicit Git policy

The fragment below targets the lab project on a supported version after the platform has loaded the trusted public key into the Argo CD keyring:

```yaml
spec:
  sourceIntegrity:
    git:
      policies:
        - repos:
            - url: https://git.example.com/lab/source-policy-config.git
          gpg:
            mode: head
            keys:
              - VERIFIED_LAB_KEY_ID
```

Substitute the real key ID; do not import private signing keys into `repo-server`. Merge the fragment into the existing project while preserving source/destination/kind restrictions. Review who can edit policies and keyrings, as they alter trusted identities.

`head` mode verifies the target commit/tag per its semantics; `strict` verifies history per tool policy, impacting repos with unsigned legacy history or rotated keys. Do not turn on `strict` on a multi-year repository and then fix errors by rewriting history en masse. Choose modes per threat model and test on a lab repository first.

Policies must match actual source URLs. Unmatched sources should not be considered verified. With multi-source Apps, map each source to policies rather than using one passing Git signature as evidence for all sources.

Git GPG applies to checked Git sources; it does not automatically verify images in manifests or Helm/OCI packages. Current docs also note limitations for `ApplicationSet` Git generators when `project` is templated and for local syncs when enforcing source integrity. Cross-check [Git GnuPG verification](https://argo-cd.readthedocs.io/en/stable/user-guide/source-integrity-git-gpg/) before applying.

A `head` signature does not mean every change in the tree passed the right human reviews; signers can still sign bad content or merge unsuitable inputs. Git branch protection, PR reviews, and signer permissions remain part of acceptance decisions.

## 8. Placing checkpoints in CI and the cluster

CI gives early feedback while PRs are under review; admission guards requests hitting the cluster API, including requests bypassing Argo CD. The two layers complement each other, yet both must share understanding of artifacts and active policies.

| Checkpoint | What should be checked | Limits to understand |
| --- | --- | --- |
| PR/CI | Sources, locks, render, full image inventory, signatures/provenance, and policies | Can be bypassed if users have other deploy paths or modify the workflow itself |
| Argo CD | Configured source/destination/kind, revision, and integrity | Does not automatically verify every container image/chart dependency |
| Admission | Final objects sent to API, after relevant mutations | Depends on matched kinds/subresources, exemptions, and enforced policy |
| Runtime | Running images, readiness, behavior, and accessed sources | Does not replace earlier authorization decisions |

Pod policies inspect images on Pods spawned by Deployments/controllers, yet the API may accept the Deployment before Pod creation is denied. Thus Argo CD can sync the declarative resource while the Deployment stays unhealthy. Watch rollout status/events, not just operation phase.

To verify signatures/provenance right at admission, you need an engine/controller capable of verifying against deployed, operated trust policies. A CEL regex checking an image name makes no registry calls, verifies no signatures, and knows no scan results. Do not call string-matching examples "image verification."

Exceptions must have an owner, rationale, artifact/namespace/time scope, and audit trail. Do not grant permission to attach `skip-verification=true` annotations to the same people the policy aims to constrain.

## 9. Lab: pin images from an allowed source and block out-of-policy references

### 9.1. Scope and prerequisites

The lab uses a dedicated Git repo/config namespace rather than testing in production or altering shared policies. The platform prepares Argo CD, a lab registry, read trust/credentials, a workflow-released HTTP lab image, and permission to create lab-only admission policies.

| Component | Illustrative value |
| --- | --- |
| Kubernetes / Argo CD CLI context | `gitops-lab` / `lab-control` |
| Config repo | `https://git.example.com/lab/source-policy-config.git` |
| Application/project | `source-policy-lab` |
| Application namespace | `argocd` |
| Workload namespace | `source-policy-workload` |
| Sole image repository permitted by guard | `registry.example.com/approved/lab-web` |
| Image digest | Real verified digest, replacing all placeholders |
| Admission API | `ValidatingAdmissionPolicy` `v1` supported by cluster |

The lab image must serve HTTP 8080 returning success on `GET /`, match node architecture, have suitable resources/probes, and have pull credentials if required. The word "approved" in the repository name is a lab convention; publisher/promoter rights and verification give that convention meaning.

Check the API first per [Kubernetes Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/). The feature has been stable since Kubernetes 1.30, yet you must still confirm availability and actual cluster config:

```powershell
kubectl --context gitops-lab api-resources --api-group=admissionregistration.k8s.io
kubectl --context gitops-lab explain validatingadmissionpolicies.spec --api-version=admissionregistration.k8s.io/v1
```

If the cluster lacks this capability, use a policy engine already operated by the platform or complete only CI analysis. Do not install cluster controllers/CRDs or alter shared API server settings just to make a demo work.

### 9.2. Preparing namespace and ownership

Administrators confirm the namespace/target name does not belong to another app, then create it cleanly and add the label activating the lab policy:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace source-policy-workload
kubectl --context gitops-lab label namespace source-policy-workload learning.example.com/image-source-policy=enforced-lab
```

If the namespace already exists, check ownership and workloads first; do not delete and recreate. Permissions to change namespace labels, policies, and bindings belong to the platform, not the workload Application. The lab matches both namespace name and opt-in label to avoid affecting another namespace accidentally carrying the same label.

Keep configuration sources clearly separated:

```text
source-policy-config/
├── apps/lab-web/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
├── control/
│   ├── project.yaml
│   └── application.yaml
└── platform-lab/
    ├── image-source-policy.yaml
    └── image-source-binding.yaml
```

The Application reads only `apps/lab-web`. `platform-lab` holds cluster-scoped resources governed by platform sources/permissions; do not let the workload project deploy its own admission policies.

## 10. Admission guard for repository and digest syntax

### 10.1. Policy checks regular, init, and ephemeral containers

`platform-lab/image-source-policy.yaml`:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-image-source-policy
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: [v1]
        operations: [CREATE, UPDATE]
        resources:
          - pods
          - pods/ephemeralcontainers
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.matches('^registry[.]example[.]com/approved/lab-web@sha256:[0-9a-f]{64}$'))
      message: 'Containers must use the approved lab repository with an explicit sha256 digest.'
    - expression: >-
        !has(object.spec.initContainers) ||
        object.spec.initContainers.all(c,
          c.image.matches('^registry[.]example[.]com/approved/lab-web@sha256:[0-9a-f]{64}$'))
      message: 'Init containers must use the approved lab repository with an explicit sha256 digest.'
    - expression: >-
        !has(object.spec.ephemeralContainers) ||
        object.spec.ephemeralContainers.all(c,
          c.image.matches('^registry[.]example[.]com/approved/lab-web@sha256:[0-9a-f]{64}$'))
      message: 'Ephemeral containers must use the approved lab repository with an explicit sha256 digest.'
```

Replace the literal registry/repository in all three expressions if your lab uses different names. `^...$` anchors and literal escaped dots prevent matching spoofed hostnames with the same prefix. The lab intentionally requires tagless `repository@sha256` syntax; this is a narrow syntax rule, not the full grammar of all valid Kubernetes image references.

This policy checks only reference syntax. Any well-formed digest string under that repository passes this condition, even if the artifact does not exist or has not been verified. Selecting accepted digests still relies on lab verification/PRs; production enforcement of exact digest lists or signatures requires corresponding policy layers.

Expand to multiple repositories with reviewed policy structures rather than relaxing to `.*` just to let a new sidecar pass. If a mutating webhook injects an image outside this rule, Pod creation can be rejected; sidecar dependencies must also be included in inventories and rollout paths.

### 10.2. Binding applies only to the lab namespace

`platform-lab/image-source-binding.yaml`, initially running in observation mode:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-image-source-binding
spec:
  policyName: lab-image-source-policy
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: source-policy-workload
        learning.example.com/image-source-policy: enforced-lab
```

The policy/binding are cluster-scoped, yet namespace conditions narrow workload requests. Without a matching binding, the policy object existing alone does not mean requests are checked. `Audit` action also requires audit logging configured/collected so operators can observe it; it does not create a dashboard by itself.

Platform reviews and applies via its owning source:

```powershell
kubectl --context gitops-lab apply --dry-run=server -f platform-lab/image-source-policy.yaml
kubectl --context gitops-lab apply --dry-run=server -f platform-lab/image-source-binding.yaml
kubectl --context gitops-lab apply -f platform-lab/image-source-policy.yaml
kubectl --context gitops-lab apply -f platform-lab/image-source-binding.yaml
kubectl --context gitops-lab get validatingadmissionpolicy lab-image-source-policy -o jsonpath='{.status.typeChecking.expressionWarnings}'
kubectl --context gitops-lab get validatingadmissionpolicybinding lab-image-source-binding -o yaml
```

Inspect type warnings and test requests before switching modes. API acceptance of the policy object does not prove expressions are right or the binding matches. Do not set `failurePolicy` to `Ignore` just to hide a CEL error.

Once observed working properly in the lab, change only the binding's actions in the owning source to:

```yaml
validationActions:
  - Deny
```

Re-apply the binding, then run negative tests. `Warn`/`Audit` record violations without blocking; only a `Deny` result naming the exact policy proves the guard is rejecting requests. Do not combine `Deny` and `Warn` in the same binding. See [validation actions](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/#validation-actions).

## 11. Workload source and Application using the selected digest

### 11.1. Kustomization pulls no external dependencies

`apps/lab-web/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

`apps/lab-web/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/approved/lab-web@sha256:ACTUAL_64_HEX_CHAR_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

`apps/lab-web/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: lab-web
spec:
  selector:
    app: lab-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Substitute real digest/registry, pull identity/probes/resources matching your working fixture. Without a verified artifact, pause rollout rather than substituting a random image just to get a Pod Ready.

Render using a Kustomize version compatible with Argo CD:

```powershell
kubectl kustomize apps/lab-web
```

Expect the exact Deployment/Service, exact image digest, no placeholders, and no uninventoried hooks/sidecars/remote dependencies. This is a small fixture you control; complex charts need rendering with real values and parsers/policies traversing the full inventory.

### 11.2. Manual sync Application

Save the complete `AppProject` from section 3 into `control/project.yaml`. `control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-policy-lab
  namespace: argocd
spec:
  project: source-policy-lab
  source:
    repoURL: https://git.example.com/lab/source-policy-config.git
    targetRevision: main
    path: apps/lab-web
  destination:
    server: https://kubernetes.default.svc
    namespace: source-policy-workload
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Commit via PR with digest and render evidence, merge to `main` per branch policy, and record the approved Git SHA. The Git source tracks `main` in the lab to observe promotion via commits; the image is already digest-pinned. If choosing to pin Application Git SHAs, update the pin via the owning source and record the exact approved revision.

Once the namespace/admission guard is confirmed by the platform, seed Project/Application:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get source-policy-lab --refresh --argocd-context lab-control
argocd app manifests source-policy-lab --argocd-context lab-control
argocd app diff source-policy-lab --argocd-context lab-control
```

The fixture contains no Secrets; for sources with decrypted secrets, do not output full manifests to shared logs. Verify repo/path/destination/revision, post-override images, and inventory before syncing.

Sync only when source/diff match expectations:

```powershell
argocd app sync source-policy-lab --argocd-context lab-control
argocd app wait source-policy-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n source-policy-workload rollout status deployment/lab-web --timeout=240s
```

Do not use force/replace or loosen policies to bypass unexplained admission errors. If the Deployment applies yet Pods are blocked, inspect events/status and the guard or other policy's reason.

### 11.3. Link evidence to source and final Pods

```powershell
$app = argocd app get source-policy-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.status.sync.revision
$app.status.sync.status
$app.status.health.status
kubectl --context gitops-lab -n source-policy-workload get deployment lab-web -o jsonpath='{.spec.template.spec.containers[*].image}'
kubectl --context gitops-lab -n source-policy-workload get pods -l app=lab-web -o 'custom-columns=NAME:.metadata.name,IMAGES:.spec.containers[*].image,INIT_IMAGES:.spec.initContainers[*].image,IMAGE_IDS:.status.containerStatuses[*].imageID'
```

Cross-check the approved `main` commit, effective manifests, and post-mutation Pods. Reading only the Deployment template misses sidecars injected by admission on Pods. If runtime `imageID` uses a platform manifest, cross-check index/platform relationships against artifact evidence rather than editing desired images to match an unverified string.

Record readiness and HTTP test results per lab contract. `wait` does not prove a digest is signed; `cosign` passing does not prove the workload functions. Both evidence sets must be linked via the same image reference/digest and revision.

## 12. Test rejection conditions with server dry-run

### 12.1. A Pod fixture for admission testing

Create `tests/pod-approved.yaml` in a separate lab workspace outside the Application's source path. This is a dry-run test request; do not put standalone Pods into workload inventory:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-source-check
  namespace: source-policy-workload
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: registry.example.com/approved/lab-web@sha256:ACTUAL_64_HEX_CHAR_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: [ALL]
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 128Mi
```

Substitute the real digest and keep a dedicated unused namespace/name. The runner needs lab Pod-create permission to submit the request; dry-run still passes authentication/authorization/admission. Other cluster policies can also reject requests, so read the exact cause rather than assuming every error means the image guard worked.

```powershell
kubectl --context gitops-lab create --dry-run=server -f tests/pod-approved.yaml
if ($LASTEXITCODE -ne 0) { throw 'The approved fixture was rejected; inspect the actual policy/error' }
```

Expect the request to be accepted under lab conditions. No Pod is created and no image is pulled in this test. It does not prove the image exists, its signature is valid, or the container runs.

### 12.2. Variants that must be rejected

Starting from the valid fixture, create separate files changing only the condition under test:

| Test file | Image change | Expected outcome |
| --- | --- | --- |
| `pod-tag-only.yaml` | `registry.example.com/approved/lab-web:1.8.2` | Blocked for lacking digest per lab rule |
| `pod-wrong-repo.yaml` | Different repository, keeping valid digest format | Blocked for being outside permitted repository |
| `pod-lookalike-host.yaml` | `registry.example.com.evil.invalid/approved/lab-web@sha256:...` | Blocked because hostname does not match whole string |
| `pod-unapproved-init.yaml` | Valid regular container, add `initContainer` using tag or different repo | Blocked by `initContainers` rule |

Ellipses in the table represent the digest portion; use real 64-hex digests in test files rather than letting invalid placeholder syntax become an unintended cause of rejection.

Example command for one negative case:

```powershell
kubectl --context gitops-lab create --dry-run=server -f tests/pod-tag-only.yaml
$testExitCode = $LASTEXITCODE
if ($testExitCode -eq 0) { throw 'Tag-only request unexpectedly passed; verify binding mode/scope' }
```

A nonzero exit code alone is not enough: the message must name the lab policy/binding and violated validation. Missing namespace, missing RBAC, or schema errors do not prove the image admission guard rejected the image. Re-run the valid fixture for a positive test under the same conditions.

For ephemeral containers, the rule matches `pods/ephemeralcontainers`, yet you must test an `UPDATE` request against that exact subresource on a permitted lab Pod. Use server dry-run for that request per cluster client/runbook rather than injecting a real out-of-policy debug image just to test. Testing ordinary Pod updates does not substitute for subresource testing.

Do not use `kubectl apply --dry-run=client` to prove admission enforcement: client dry-run does not invoke server validation like the test above. Also do not treat a passing Deployment dry-run as proof all future Pods will pass, because the controller has not created Pods during that request.

### 12.3. Test Git sources and integrity separately

`AppProject` must reject unlisted source repos, yet test requests must use harmless lab repositories and a separate admin-controlled Application. Do not point a live running app's repo at an untrusted source just to run a negative test.

If Source Integrity is enabled, prepare a commit signed with the right key and an unsigned/wrong-key commit in a lab repo, and verify comparison/sync are blocked per your configured release. Record matched policy, target revision, and actual error state. Do not switch to `none` mode to "fix" negative tests.

A failed verification on a new source does not automatically delete or roll back previously deployed workloads. It blocks new deployments per the mechanism; incident responses need separate desired-state/runtime actions.

## 13. Chain of evidence for a release

A useful release record links the following objects:

```text
Service/environment: lab-web / lab
Config repository + approved commit: actual URL and SHA
Package source: no external package used in this fixture
Dependencies: list or confirmation fixture has no remote dependencies
Renderer: actual tool/version/config
Image: verified repository@sha256:digest
Signature/trust: key fingerprint or identity/issuer and verification result
Provenance: subject/builder/source/policy result if required by system
Admission: policy/binding revision, scope, and positive/negative cases
Deployment: Application identity, effective revision, Pod image/imageID, and rollout result
```

This is an evidence structure, not a boilerplate "passed" claim to copy into PRs. Populate with actual results and keep links to runs/artifacts/commits with appropriate access controls. Do not store tokens, registry credentials, or secret manifests in the record.

If using charts/OCI, add chart version/package digest and values revision. With multi-source Apps, record the source vector rather than a single shared SHA. If source overrides change outside Git, record those inputs and resolve ownership; the same Git SHA may no longer produce the same manifests.

CI reports should bind to exact head/merge results. Old approvals/checks do not automatically carry over to PRs whose images, lockfiles, values, or policies changed. When merge queues/rebases change the outcome, run checks per system policy on the final accepted content.

## 14. Promotion, exceptions, and artifact revocation

### 14.1. Promotion reuses vetted artifacts

Promote the exact approved digest across environments when design permits, alongside reviewed environment configurations. Do not rebuild the same version per environment and compare only tag names; when bytes differ, new evidence is needed.

Image Updater can propose new digests/tags via Git write-back/PRs, yet SemVer/regex filters only narrow candidates. Workflows still must verify artifacts, render, and approve changes. If a bot updates source overrides directly outside Git, design an equivalent control rather than letting it bypass PR gates.

With packages/mirrors, identify when verification occurs and the final trust source. A proxy cache storing content is not automatically an approved zone; caches can fetch mutable references or serve stale metadata.

### 14.2. Exceptions must stay narrowly scoped

Occasionally an emergency image is needed before passing every normal step. A governed exception should specify service/environment, exact digest, rationale, approver, expiration, and removal conditions. Keep audits and compensating checks in place; do not disable admission cluster-wide.

Permissions to edit namespace labels, `AppProject` integrity/`sourceRepos`, trust keyrings, policies/bindings, and verification workflows are privileges that alter deployment boundaries. Do not let subjects governed by a policy grant themselves broad exceptions via arbitrary labels/annotations.

When using image-verifying webhooks, decide failure behavior when verifiers/registries/transparency services go down and operate their availability. Fail-open creates a bypass around "must verify"; fail-closed needs an owned recovery plan. Do not silently flip modes mid-incident and forget to restore them.

### 14.3. Revocation does not mean admission stopped everything already running

A once-permitted digest can later become unacceptable. Update trust/revocation/deny policies per design, identify running workloads using it, and remediate via Git/operations. Standard admission applies to new requests; it does not automatically terminate running Pods.

Digest pinning prevents changing content under the same reference, yet does not stop an artifact from having bugs. Valid signatures also do not guarantee signers/build systems were never compromised. When a builder/key is compromised, assess the entire affected artifact scope and do not re-sign suspicious content just to keep gates passing.

Rollbacks need older artifacts to remain pullable and compatible with current data/config. Maintain retention for images, packages, signatures/provenance, and dependencies of supported releases. Deleting a buggy tag might not block digest pulls or clear node caches; responses must rely on real policy/runtime controls.

## 15. Diagnosis across control layers

| Symptom | Check first | Interpretation/remediation |
| --- | --- | --- |
| Right repo yet unexpected image appears | Full render, subcharts/hooks/init, and mutations | Trace indirect sources; `sourceRepos` is not an image allowlist |
| Same Git SHA renders differently | Remote refs, lock/package bytes, values/overrides, and renderer | Pin/record all inputs, not just the main Git commit |
| Dependency build picks new version | Lock existence/accuracy and update vs. build step | Do not use an update step when reproducing old releases |
| Same chart version yet different bytes | Repo immutability/package checksum/provenance | Verify target content, not just version strings |
| `cosign verify` passes yet artifact disallowed | Trust identity/key and provenance/promotion policy | Signature and release approval are separate conditions |
| Source Integrity has no effect | Version/schema, repo URL match, and policy mode/keyring | No policy match does not mean verified |
| Admission policy exists yet requests pass | Binding/scope/actions, subresources, and exemptions | `Warn`/`Audit` do not `Deny`; check namespace labels and actual requests |
| Deployment synced yet no Pods appear | Pod admission/events and controller status | API accepting template does not prove Pods are allowed |
| Pods blocked after adding service mesh | Mutated sidecar/init images | Add approved dependency to inventory/policy; do not open all registries |
| Image digest right yet `ImagePullBackOff` | Artifact/manifest existence, registry auth/trust/platform, and network | Pull errors are not fixed by unpinning digests |
| Runtime `imageID` differs from desired digest | Multi-arch index vs. platform manifest | Cross-check artifact relationship rather than naive string compare |
| Rollback fails to run | Retention/dependencies/credentials and compatibility | Prepare full recovery artifacts/configs, not just `git revert` |

Do not fix a registry permission error by opening `sourceRepos`, fix a bad signature by trusting every key, or fix a CEL typo by leaving fail-open indefinitely. Identify which decision layer rejected the request and fix the root cause in the owning source.

## 16. Completion criteria and lab cleanup

You meet the objective when you can inventory direct and indirect images/packages/dependencies, distinguish digests from signatures/provenance, and identify each enforcement layer. You must be able to explain why an allowed repo, fixed chart version, or `Healthy` app alone does not prove the full chain is authorized.

For the lab, you need verified image digest evidence, right manifest/source revision, guard scoped to the right namespace, valid requests passing, and bad requests rejected by the lab policy in `Deny` mode. Post-sync, final Pods and rollouts must match the approved source. Advanced Source Integrity/verification is marked complete only when genuinely configured and verified on a supported version.

When cleaning up, confirm which namespaces/apps/records belong solely to the lab. Clean up workloads/Applications per ownership/finalizers/cascade, then lab-specific policy bindings/policies via platform sources. Do not delete shared policies or public trust keys serving other releases.

Removing bindings or opt-in labels can strip a namespace's guardrails; do not use that for cleanup while workloads still need protection. Do not delete images/packages/signatures serving other environments or within rollback retention. Revoke lab credentials/identities through their issuing systems rather than merely deleting files from a checkout.