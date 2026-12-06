# Selecting Applications, Images, and Mapping Helm or Kustomize Parameters

Automatically finding a new image is not enough to update the right application. The tool must select the right Application, track the right image repository, and write to the exact parameters that Helm or Kustomize actually uses. An error at any link in the chain can cause no changes, update the wrong container, or push the same unintended version to multiple environments.

In the **DEVOPS_ARGO_CD** module, Git holds the desired state while Argo CD reconciles it with Kubernetes. Argo CD Image Updater is an additional controller for detecting matching image versions and recording updates according to configuration. Argo CD remains responsible for rendering, diffing, syncing, and observing resources; detecting a new image does not automatically prove the workload deployed successfully.

This lesson uses the `ImageUpdater` CRD configuration per current stable documentation, two separate labs for Helm and Kustomize, plus a comparison with legacy annotations. Illustrative URLs, registries, images, tags, contexts, and files must be replaced with real lab data. Do not put secrets into public YAML or use examples to expand auto-update scope to production.

## 1. Viewing the entire image selection and write-back chain

```mermaid
flowchart LR
    A[Application in managed namespace] --> B[Name and label rules]
    B --> C[Image alias and repository to track]
    C --> D[Candidate matching policy]
    D --> E[Helm or Kustomize mapping]
    E --> F[Write-back to right repo, branch, and file]
    F --> G[Argo CD render and diff]
    G --> H[Sync and inspect workload]
```

Do not collapse different names in the chain into a single “image name”:

| Component | Example | What it is used for |
|---|---|---|
| Application name | `storefront-dev` | Select the managed Argo CD object |
| Application label | `environment: dev` | Restrict the set of Applications |
| Image alias | `web` | Identify an image configuration inside the updater |
| Registry/repository | `registry.example.com/training/web` | Where artifact versions are queried |
| Container name | `frontend` | Field on the Kubernetes workload |
| Helm key | `frontend.image.tag` | Input the chart reads when rendering |
| Kustomize image name | `registry.example.com/training/api` | Image key for the transformer to replace |
| Write-back target | `helmvalues:/helm-lab/values.yaml` | File storing changes when using Git |

The alias `web` does not automatically match a container named web, does not automatically find Helm key web.image, and is not the Deployment name. That relationship must be explicitly designed and verified via rendered manifests.

A good map can be read in both directions: from the new image to the field that will change, and from a container in the manifest back to the input the updater is allowed to edit. When both cannot be determined, you should not enable automatic update cycles.

## 2. Confirming version, CRD, and namespace before writing configuration

Do not confuse the Image Updater schema with the Argo CD version. Having Argo CD installed does not mean the cluster already has the Image Updater controller/CRD. The lesson examples use `apiVersion: argocd-image-updater.argoproj.io/v1alpha1` and `kind: ImageUpdater`; check your installation before applying.

Read-only commands on the lab management cluster, using illustrative context `management`:

```bash
kubectl --context management get crd imageupdaters.argocd-image-updater.argoproj.io
kubectl --context management explain imageupdater.spec.applicationRefs --recursive
kubectl --context management -n argocd get deployment argocd-image-updater \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
kubectl --context management -n argocd get applications
```

Substitute the Deployment name if your installation uses a different name. If the CRD is missing or lacks fields shown in the examples, determine the corresponding version/controller first; do not drop fields or switch to random annotations just to get the YAML accepted.

In this CRD model, Applications are selected within the same namespace as the ImageUpdater CR. The controller also needs appropriate watch scope and RBAC. The lab places both Applications and CRs in `argocd`, while workloads reside in another namespace. See [Installation and namespace scope](https://argocd-image-updater.readthedocs.io/en/stable/install/installation/).

The Application's namespace is where the Argo CD control object is stored; `spec.destination.namespace` is where the workload runs. Placing a label selector on Pods in the destination namespace will not match the Application if the Application's own metadata lacks that label.

## 3. Selecting Applications intentionally by name and label

Start with an exact name, then add labels to express opt-in and environment. Example metadata of a Helm Application:

```yaml
metadata:
  name: storefront-dev
  namespace: argocd
  labels:
    environment: dev
    team: commerce
    tutorial.example.com/image-updates: enabled
```

Corresponding selection rule:

```yaml
applicationRefs:
  - namePattern: storefront-dev
    labelSelectors:
      matchLabels:
        environment: dev
        team: commerce
        tutorial.example.com/image-updates: enabled
    images:
      - alias: web
        imageName: registry.example.com/training/web:~1.4
```

`namePattern` uses glob syntax; do not treat it as a regular expression. When a label selector is present, the Application must also satisfy the rule's label conditions. With overlapping rules in the same CR, current versions select the more specific rule; do not assume image lists from all rules are automatically merged. See [Application selection](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/).

In the lab, keep strictly one rule per Application and do not let multiple ImageUpdater CRs own the same Application. This choice avoids relying on tie-breaking between rules or having controllers alternate writing different configurations.

Only broaden `storefront-dev` to a pattern like `storefront-*` when every Application shares the same values contract and is permitted to receive that policy. Apps with different chart versions, different environments, or shared values files must be inventoried first. Similar names do not prove identical parameter structures.

If an Application is generated by an ApplicationSet, place opt-in labels in the ApplicationSet template and verify the child Application receives them. Editing the child Application's metadata directly can be overwritten by its managing source.

## 4. Selecting image repository, alias, and version scope

Each image entry needs a unique alias within the application reference and the repository identifier to track. The lab uses short alphanumeric aliases for easy cross-referencing. An alias does not change when a new tag is selected.

```yaml
images:
  - alias: web
    imageName: registry.example.com/training/web:~1.4
    commonUpdateSettings:
      updateStrategy: semver
  - alias: metrics
    imageName: registry.example.com/training/metrics:~2.1
    commonUpdateSettings:
      updateStrategy: semver
```

With semver, `~1.4` is a branch constraint for 1.4 in the example, not a literal tag named `~1.4` required in the registry. Separate the selection constraint from the currently rendered tag such as `1.4.0`. A semver policy is unsuitable for Git-SHA-only tags; pick a strategy/filter matching your build convention. See [Update strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/).

Image Updater matches against images reported by the Application and distinguishes full repositories, including the registry. By default it does not update an image absent from the relevant status; `forceUpdate` is an option for well-justified cases, not a fix for every mapping error. See [Updating container images](https://argocd-image-updater.readthedocs.io/en/stable/basics/update/).

Inspect the images the Application currently knows about:

```bash
kubectl --context management -n argocd get application storefront-dev \
  -o jsonpath='{.status.summary.images}'
```

If a chart uses a registry mirror or Kustomize alters the repository, compare the actually rendered reference against `imageName`. Do not treat `web`, `docker.io/example/web`, and `registry.example.com/training/web` as automatically representing the same artifact.

Registry credentials for the updater to list tags/metadata differ from kubelet image pull permissions in the workload namespace, and also differ from Git write credentials. Prepare all three permission flows within their required scopes. Do not work around registry auth errors by granting the Git writer extra cluster admin permissions.

## 5. Mapping Helm parameters from how the chart assembles images

Read the template first, then choose the keys. If the chart has:

```yaml
image: {{ printf "%s:%s" .Values.frontend.image.repository .Values.frontend.image.tag | quote }}
```

Then the mapping for the frontend image is:

```yaml
manifestTargets:
  helm:
    name: frontend.image.repository
    tag: frontend.image.tag
```

`name` is the updater configuration field name, while the value `frontend.image.repository` is the chart key path. It does not require the chart to use a key named `name`. Guessing defaults like `image.name` or `image.tag` can create a key in values that the template never reads.

If the chart reads the full reference from a single field, use the other mapping form:

```yaml
manifestTargets:
  helm:
    spec: frontend.image.fullReference
```

The corresponding template must read `.Values.frontend.image.fullReference`. `spec` takes the full image reference and takes precedence over name/tag mapping. Choose one form according to the chart contract; do not set all three expecting the chart to figure it out. See [HelmTarget in the ImageUpdater API](https://github.com/argoproj-labs/argocd-image-updater/blob/master/api/v1alpha1/imageupdater_types.go).

A chart may use lists, for example a full reference at `extraContainers[1].image`. Index-based mapping requires the exact current list order; if someone edits the chart and inserts an item earlier, you must re-verify the target container. For charts you maintain, role-based stable keys are usually easier to maintain than relying on list positions.

In particular, a chart assembling `repository + ':' + tag` and a chart assembling `repository + '@' + digest` are two different contracts. Do not map a digest into any tag-named field and assume the output is valid. When switching policy to digest, check the final reference format and the capabilities of the chart and updater version in use.

## 6. Helm lab with two images and separate keys

Prepare a GitOps lab repo, branch `image-mapping-lab`, containing:

```text
helm-lab/
├── Chart.yaml
├── values.yaml
└── templates/deployment.yaml
```

`helm-lab/Chart.yaml`:

```yaml
apiVersion: v2
name: image-mapping
version: 0.1.0
type: application
```

`helm-lab/values.yaml`:

```yaml
replicaCount: 1
frontend:
  image:
    repository: registry.example.com/training/web
    tag: "1.4.0"
metrics:
  image:
    repository: registry.example.com/training/metrics
    tag: "2.1.0"
```

`helm-lab/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: storefront
  template:
    metadata:
      labels:
        app: storefront
    spec:
      containers:
        - name: frontend
          image: {{ printf "%s:%s" .Values.frontend.image.repository .Values.frontend.image.tag | quote }}
        - name: metrics
          image: {{ printf "%s:%s" .Values.metrics.image.repository .Values.metrics.image.tag | quote }}
```

This is a minimal manifest to focus on mapping. Use two real lab images with suitable processes; add probes and resource/security policies if running the workload. Do not assume any arbitrary metrics image can serve as this sidecar.

Application `storefront-application.yaml` managed from an appropriate declarative source:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: storefront-dev
  namespace: argocd
  labels:
    environment: dev
    team: commerce
    tutorial.example.com/image-updates: enabled
spec:
  project: image-mapping-lab
  source:
    repoURL: https://git.example.com/platform/image-mapping-config.git
    targetRevision: image-mapping-lab
    path: helm-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: image-mapping-lab
```

Project `image-mapping-lab` must exist and allow only the lab repo/destination/resources; the destination namespace, repo read credentials, and image pull permissions must also be prepared. The Application does not declare automated sync so learners can review diffs before syncing intentionally.

Before enabling the updater, render the baseline locally and override a single key to prove the mapping:

```bash
helm template storefront-dev ./helm-lab --namespace image-mapping-lab
helm template storefront-dev ./helm-lab --namespace image-mapping-lab \
  --set-string frontend.image.tag=1.4.1
```

In the second output, the frontend container must change to 1.4.1 while the metrics container stays at 2.1.0. This command only tests the chart/input relationship, saves no changes, and does not prove the candidate exists in the registry.

## 7. Declaring ImageUpdater for Helm and choosing the Git write-back file

Sample `helm-updater.yaml`:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: storefront-dev-images
  namespace: argocd
spec:
  commonUpdateSettings:
    updateStrategy: semver
    forceUpdate: false
  writeBackConfig:
    method: git:secret:image-update-git
    gitConfig:
      branch: image-mapping-lab
      writeBackTarget: helmvalues:/helm-lab/values.yaml
  applicationRefs:
    - namePattern: storefront-dev
      labelSelectors:
        matchLabels:
          environment: dev
          team: commerce
          tutorial.example.com/image-updates: enabled
      images:
        - alias: web
          imageName: registry.example.com/training/web:~1.4
          manifestTargets:
            helm:
              name: frontend.image.repository
              tag: frontend.image.tag
        - alias: metrics
          imageName: registry.example.com/training/metrics:~2.1
          manifestTargets:
            helm:
              name: metrics.image.repository
              tag: metrics.image.tag
```

Secret `image-update-git` is a Git write credential prepared in namespace `argocd` and readable by the updater ServiceAccount per policy. The sample contains no credential material. Private registries require separate registry credentials configured in the installation.

Lab mapping table:

| Alias | Tracked repository | Repository key | Tag key | Target file |
|---|---|---|---|---|
| `web` | `registry.example.com/training/web` | `frontend.image.repository` | `frontend.image.tag` | `helm-lab/values.yaml` |
| `metrics` | `registry.example.com/training/metrics` | `metrics.image.repository` | `metrics.image.tag` | `helm-lab/values.yaml` |

A write-back path starting with `/` is interpreted relative to the repo root per updater behavior, not the Pod's filesystem root. `helmvalues:` selects writing to a specific values file; Helm mapping still needs to specify the keys inside it. Consult [ImageUpdater Git write-back examples](https://argocd-image-updater.readthedocs.io/en/stable/examples/).

A new web candidate must only change the frontend's repository/tag fields per the update decision; it must not cause metrics to receive the web tag. If both images have eligible candidates, both can be updated together according to each entry's policy, so inspect the diff per image rather than expecting every commit to change only one line.

Keep this values file dedicated to the lab scope. If multiple environments read the same values file, writing to the right key can still cause multiple Applications to pick up the change. Shared file scope must be evaluated alongside selector scope.

## 8. Kustomize lab: image key and target overlay

Add an independent Application `backend-dev` to the lab repo with this layout:

```text
kustomize-lab/
├── base/
│   ├── deployment.yaml
│   └── kustomization.yaml
└── overlays/dev/
    └── kustomization.yaml
```

`kustomize-lab/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
    spec:
      containers:
        - name: api
          image: registry.example.com/training/api:3.2.0
```

`kustomize-lab/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
```

`kustomize-lab/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: registry.example.com/training/api
    newTag: "3.2.0"
```

The Kustomize `images` transformer replaces image references by matching name, using `newName`/`newTag` or `digest` depending on configuration. The `name` field here is the image name to match against, not container name `api` or Deployment name `backend`. See [Kubernetes Kustomize image customization](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/#customizing).

Application `backend-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: backend-dev
  namespace: argocd
  labels:
    environment: dev
    team: commerce
    tutorial.example.com/image-updates: enabled
spec:
  project: image-mapping-lab
  source:
    repoURL: https://git.example.com/platform/image-mapping-config.git
    targetRevision: image-mapping-lab
    path: kustomize-lab/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: image-mapping-lab
```

Render locally from the repo root:

```bash
kubectl kustomize kustomize-lab/overlays/dev
```

The Deployment image is expected to be `registry.example.com/training/api:3.2.0`. Use a real lab image and appropriate operational settings before syncing. The Application does not use extra `spec.source.kustomize.images` in the baseline, making it easy to observe a single image control source.

Choose to write to the dev overlay instead of the shared base to limit blast radius. Changing the image in base can affect every overlay inheriting it; even when the updater selector only picks backend-dev, a shared file can cause other apps to pick up the change on their next render.

## 9. Kustomize mapping and registry-change scenario

Sample `kustomize-updater.yaml` owns only backend-dev, without overlapping the Helm CR:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: backend-dev-images
  namespace: argocd
spec:
  commonUpdateSettings:
    updateStrategy: semver
    forceUpdate: false
  writeBackConfig:
    method: git:secret:image-update-git
    gitConfig:
      branch: image-mapping-lab
      writeBackTarget: kustomization:/kustomize-lab/overlays/dev
  applicationRefs:
    - namePattern: backend-dev
      labelSelectors:
        matchLabels:
          environment: dev
          team: commerce
          tutorial.example.com/image-updates: enabled
      images:
        - alias: api
          imageName: registry.example.com/training/api:~3.2
          manifestTargets:
            kustomize:
              name: registry.example.com/training/api
```

`manifestTargets.kustomize.name` receives the image key to replace. The `kustomization:` write-back target points to the directory containing the kustomization, not directly to deployment.yaml or the container name. Thus candidate 3.2.1 is written via the overlay's image configuration and verified in the built manifest.

An independent variant is when base uses image `quay.io/example/api`, while the organization wants to track a mirror/fork at `registry.example.com/training/api`. Then the mapping uses two different names:

```yaml
images:
  - alias: api
    imageName: registry.example.com/training/api:~3.2
    manifestTargets:
      kustomize:
        name: quay.io/example/api
```

The variant's kustomization can explicitly represent the repository change:

```yaml
images:
  - name: quay.io/example/api
    newName: registry.example.com/training/api
    newTag: "3.2.0"
```

Here `imageName` is the repository to search for candidates, while the target name is the original name for the transformer to match. Do not replace the target with alias `api` just because it looks shorter. If the mapping does not match the original name, adding another images entry may still fail to update any desired container.

The registry-change variant must be rendered and cross-checked beforehand. If the new image does not yet appear in Application status, `forceUpdate` may be needed during an evaluated transition; do not enable it by default for every app. Keep the baseline without force when the Application already reports the tracked image properly. Consult [Custom images with Kustomize](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#custom-images-with-kustomize).

This is a variant for understanding name relationships; do not apply it simultaneously as a second rule onto backend-dev already managed by the lab CR. When changing an image contract, edit the declarative source, verify ownership, and switch configurations intentionally.

## 10. Distinguishing parameter mapping, target file, and render precedence

Three questions must be answered separately:

1. Which artifact in the registry does the updater track?
2. Which input of the rendering tool receives the new reference?
3. Where is that input change saved, and is it read by the Application?

| Setting | Role | Not a substitute for |
|---|---|---|
| `images[].imageName` | Select repository/constraint | Helm key or transformer's original image name |
| `manifestTargets.helm` | Select repository/tag/full-reference keys | Path to the values file |
| `manifestTargets.kustomize.name` | Select image name to override | Path to the overlay |
| `writeBackConfig.gitConfig.branch` | Select Git branch to write to | Ensuring the Application tracks that branch |
| `writeBackTarget` | Select write type/file/directory | Verifying the final rendered manifest |

Default Git write-back may use `.argocd-source-<appName>.yaml`; to edit values or Kustomization directly, pick the corresponding target. The `argocd` method modifies parameters on the Application, unlike saving a Git commit, and changes can be overwritten by the Application's declarative source. See [Update methods](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/).

In the lab, Applications track the same `image-mapping-lab` branch that the updater writes to. If an Application pins an old commit, the updater writing to a branch does not change that commit. If writing to a proposal/PR branch, changes only reach the tracked branch after the corresponding merge flow; do not treat any arbitrary push as having changed the desired state used by Argo CD.

With Helm, a correct values file can still be shadowed by higher-priority parameters. Argo CD applies the order `parameters > valuesObject > values > valueFiles > chart values.yaml`; among multiple values files, later files take higher precedence. See [Helm values precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

For example, chart values already moved frontend tag to 1.4.1, but the Application still has parameter frontend.image.tag=1.4.0. Rendering can stay at 1.4.0; do not fix this by making the updater write to even more places. Pick one effective image management source and clean up/handle overrides per your assigned process.

With Kustomize, also check image overrides declared on the Application and related overlay/patch layers. Argo CD has `source.kustomize.images`; this source must be part of your control map. Consult [Argo CD Kustomize options](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

If an Application uses a chart from a Helm repository or multiple sources, do not assume the first repoURL is automatically the Git repo/file to write to. Identify the chart source, values source, ref/path, and capabilities of your updater version; the two single-source Git labs in this lesson do not represent every multi-source structure.

## 11. Layer-by-layer verification practice before expanding selectors

Prerequisites:

- Controller/CRD with the right schema running in the management cluster, watching namespace argocd, with required RBAC.
- Lab repo/branch containing both manifest sets; Project and workload namespace provisioned with proper scope.
- Registry has real lab images at web 1.4.0, metrics 2.1.0, and api 3.2.0, with appropriate read/pull permissions.
- Credential `image-update-git` in argocd allowing the updater to write to the lab branch; do not use broad admin credentials just to bypass permission errors.
- No other CR or bot simultaneously owns the same lab Applications/fields.

### 11.1. Recording baseline and target Application set

Create Applications from managed declarative sources in the lab, replacing URLs/images with real data first:

```bash
kubectl --context management apply -f storefront-application.yaml
kubectl --context management apply -f backend-application.yaml
argocd app get storefront-dev --refresh
argocd app diff storefront-dev
argocd app sync storefront-dev
argocd app get backend-dev --refresh
argocd app diff backend-dev
argocd app sync backend-dev
```

Inspect manifest output and image status after baseline. Workloads must be able to run properly; if pull/runtime fails, fix the root cause before relying on status to test the updater.

```bash
kubectl --context management -n argocd get applications \
  -l 'environment=dev,team=commerce,tutorial.example.com/image-updates=enabled' \
  --show-labels
kubectl --context management -n argocd get application storefront-dev \
  -o jsonpath='{.status.summary.images}'
kubectl --context management -n argocd get application backend-dev \
  -o jsonpath='{.status.summary.images}'
```

The selector command lists candidates by label; still verify namePattern and namespace for each CR. Record repo, branch, path, container, and baseline image for each Application.

### 11.2. Validating schema before saving CRs

```bash
kubectl --context management apply --dry-run=server -f helm-updater.yaml
kubectl --context management apply --dry-run=server -f kustomize-updater.yaml
```

Server dry-run validates schema/admission/permissions at resource submission; it does not run the full image selection loop, prove Helm keys are read by templates, or confirm push credentials succeed. The earlier local render checks remain necessary.

Once targets and mappings are verified, enable only the lab scope:

```bash
kubectl --context management apply -f helm-updater.yaml
kubectl --context management apply -f kustomize-updater.yaml
kubectl --context management -n argocd get imageupdaters
kubectl --context management -n argocd get imageupdater storefront-dev-images -o yaml
kubectl --context management -n argocd get imageupdater backend-dev-images -o yaml
```

Read status/conditions and logs per your installation. The CR being persisted by the API server is not proof that both Applications were selected or all three images updated.

### 11.3. Publishing controlled candidates and inspecting Git diff

Use lab CI/registry to publish candidates web 1.4.1 and api 3.2.1; leave metrics without a new candidate to observe independence. If higher versions already exist within the same constraint, the updater may select them, so record the real tag set before forming expectations.

After the controller processes, fetch the lab branch and read the commit diff created by the updater. Expectations:

| Target | Expected change | What must stay untouched |
|---|---|---|
| Helm web | frontend.image.tag updated to chosen candidate | metrics tag, replicas, and fields outside image ownership |
| Kustomize API | Image override in dev overlay updated to candidate | Shared base and other overlays |
| Applications outside selector | Untouched by these two CRs | Those apps' desired images |

Inspect Argo CD manifests after refresh, not just Git files:

```bash
argocd app get storefront-dev --refresh
argocd app manifests storefront-dev --source git
argocd app diff storefront-dev
argocd app get backend-dev --refresh
argocd app manifests backend-dev --source git
argocd app diff backend-dev
```

Because the baseline does not enable automated sync, review and approve the lab diff before syncing. After syncing, check the actual Deployment/Pods in the right cluster/namespace, including image spec, readiness, and rollout. An update log or Git commit alone does not prove every Pod is already running the candidate.

### 11.4. Testing a mapping error and proving detection

On a separate test branch/clone, mistakenly point the web mapping to a key the chart does not read, such as frontend.image.version. Render the same input set and confirm the frontend container does not change as expected. This test explains why merely checking valid YAML or verifying a key was written is insufficient.

Do not test errors by letting a production updater write arbitrarily. For Kustomize, test a mismatched name on a local copy and inspect build output. Afterward keep the lab declarative source on the correct mapping; do not add forceUpdate to mask key/name errors.

## 12. Comparing legacy annotations without mixing two config styles

Older documentation commonly configured everything via Application annotations. The CRD version has a `useAnnotations` mechanism to read legacy style when supported; do not assume legacy annotations always work without a selecting CR. See [Migration Guide](https://argocd-image-updater.readthedocs.io/en/stable/configuration/migration/).

| Meaning | Legacy annotation after prefix `argocd-image-updater.argoproj.io/` | CRD field |
|---|---|---|
| Image list | `image-list` | `applicationRefs[].images` |
| Helm repository key | `<alias>.helm.image-name` | `manifestTargets.helm.name` |
| Helm tag key | `<alias>.helm.image-tag` | `manifestTargets.helm.tag` |
| Full reference key | `<alias>.helm.image-spec` | `manifestTargets.helm.spec` |
| Kustomize image name | `<alias>.kustomize.image-name` | `manifestTargets.kustomize.name` |

Example annotations for reading comprehension, not to be applied alongside the lab CR:

```yaml
metadata:
  annotations:
    argocd-image-updater.argoproj.io/image-list: web=registry.example.com/training/web:~1.4
    argocd-image-updater.argoproj.io/web.helm.image-name: frontend.image.repository
    argocd-image-updater.argoproj.io/web.helm.image-tag: frontend.image.tag
```

When `useAnnotations: true` is chosen, CR settings for images/manifestTargets, commonUpdateSettings, and writeBackConfig no longer control those parts. Determine the full effective annotation and write-back settings; do not declare two different mappings and guess which wins.

A migration must pick a clear owner/config mode, cross-check each alias/key, and verify rendering before enabling. Never let an old CR, new CR, and ApplicationSet simultaneously write different image values.

## 13. Diagnosing by break point in the mapping chain

| Symptom | Priority check | Resolution direction |
|---|---|---|
| CR saved but no target Application | Namespace, namePattern, labels on Application, watch/RBAC | Narrow down to the exact target object first |
| App selected but image skipped | Full repository and status.summary.images | Determine actual image rendered/reported |
| Candidate not found | Tag/constraint/strategy and registry credentials | Compare real tag set against policy |
| New key written but container stays old | Whether template reads that key | Fix mapping per chart contract |
| Values changed but render unchanged | Higher-precedence parameter/valuesObject/file overrides | Choose a single effective image source |
| Kustomization gets new entry but image unchanged | Target name vs original image | Fix transformer key, rebuild overlay |
| Wrong sidecar changed | Two aliases pointing to same key or swapped keys | Cross-check alias-container-key table |
| Dev update changes staging | Shared values file or base | Re-evaluate target file and reuse scope |
| Git has new commit but app stays old | Application branch/ref, refresh, and resolved revision | Check which commit the app actually reads |
| Image flips back and forth every cycle | Competing CR/bot/overrides owning one app or field | Establish a single owner, resolve source conflict |
| Push rejected | Credentials, branch protection, competing writer | Fix write-back flow, do not force push |
| Desired image right but Pods not ready | Sync/rollout/pull/runtime in target cluster | Switch to workload operations troubleshooting |

Separate evidence by layer: CR spec, matched Applications, image status, candidate policy, written commit/parameter, final manifest, and actual Pod. An “updated” log entry only proves the step that log describes, not the whole chain.

Do not change selector, strategy, credentials, and mapping all at once just to see an image change. Start with one Application and one image, prove the target is right, then add the next image or broaden patterns. When no new candidate exists, still prove the mapping via controlled test renders.

When investigating version/schema differences, use docs matching the exact release alongside the installed CRD. Capabilities like detailed status, plugins, multiple-sources, and PR write mode can differ between releases; do not infer from a single-source Helm example that every source type behaves identically.

## 14. Completion criteria and preserving the mapping contract on chart changes

A configuration is ready within an approved scope when you can prove:

- Each ImageUpdater selects the right Application by namespace, name, and labels, with control apps verified out of scope.
- Each image has a clear alias, exact repository, and candidate selection policy fitting release conventions.
- Each alias has an explicit render target: Helm keys or Kustomize image name; the intended container changes in output.
- Write-back file/overlay and branch are actually read by the Application, with credentials scoped strictly to the role.
- Higher-precedence overrides are identified; no unintended multiple sources compete over image ownership.
- Git/parameter diffs contain only allowed changes; manifests, sync, and rollout are verified separately.

When upgrading a chart version, renaming values keys, reordering container lists, or switching registries, treat mapping as something that must be re-verified. The API server can still accept an old CR even after chart keys change, because the CR schema knows nothing about your chart templates.

When pausing a scope, edit the selector/opt-in declarative source or owner config via your active management mechanism and confirm the controller observed the change. Stopping selection for future cycles does not undo already-written commits or abort an in-progress sync; fixing desired state requires separate decisions and evidence.

Accurate mapping is the ability to connect the selected Application with the tracked artifact and the exact input generating the image in manifests. When this chain is explicit and verified layer by layer, scaling image updates preserves application boundaries, environment isolation, and configuration ownership.