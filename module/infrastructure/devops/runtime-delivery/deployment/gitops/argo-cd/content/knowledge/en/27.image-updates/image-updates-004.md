# Constraining Versions with Update Strategies and Tag Filters

A registry can simultaneously hold stable releases, release candidates, debug images, branch tags, and tags pointing back to the same content. “Pick the latest image” is therefore not a clear enough policy. You must define the allowed set of versions, how items in that set are ordered, and how changes reach Argo CD's desired state.

This lesson uses Argo CD Image Updater to constrain candidates via update strategies and tag filters. We distinguish SemVer, build time, lexical order, and digest, then test a policy allowing only stable patch updates in the 1.26 branch. Candidate selection is tested before enabling write-back.

## 1. Version scope and syntax in use

Argo CD and Argo CD Image Updater are two separate components. Argo CD reconciles manifests; Image Updater finds matching images and updates configuration via the chosen write-back method. Installing Argo CD does not automatically include the Image Updater controller/CRD.

Examples in this lesson use the v1.x `ImageUpdater` CRD configuration per current stable documentation. Check the controller version **and installed CRD** before use:

```powershell
argocd-image-updater version
kubectl --context gitops-lab get crd imageupdaters.argocd-image-updater.argoproj.io
kubectl --context gitops-lab explain imageupdaters.spec.applicationRefs.images.commonUpdateSettings --api-version=argocd-image-updater.argoproj.io/v1alpha1
```

The version command on your machine reports the local binary, which does not prove the controller runs the same version. Cross-check the controller's image/version against platform deployment records.

Current docs distinguish CRD-based v1.x from primarily annotation-based v0.x. `spec.namespace` has been removed from the current API; the namespace for finding Applications comes from `ImageUpdater.metadata.namespace`. Do not copy old fields or arbitrarily mix the two models. See [Image Updater Overview](https://argocd-image-updater.readthedocs.io/en/stable/).

If a system still runs v0.x or an older v1.x CRD, follow its corresponding documentation and a dedicated migration plan. This lesson does not require upgrading your system's controller/CRD just to run an example.

## 2. From registry to a selected image

Policy logic can be visualized as follows:

```mermaid
flowchart LR
    R[Selected image repository] --> T[Tags or fixed tag]
    T --> F[Constraint and allow/ignore filters]
    F --> P[Platform and access conditions]
    P --> S[Candidate selection strategy]
    S --> W[Configuration write-back]
    W --> A[Argo CD render and sync per policy]
    A --> K[Workload rollout and runtime checks]
```

This is a conceptual model, not a guarantee of internal API call order across every version. Some strategies must read additional manifest metadata/digests, whereas `digest` tracks one designated tag.

There are three independent questions:

1. **Considered:** which tags/references fall within policy?
2. **Selected:** which candidate wins under the strategy?
3. **Deployed/accepted:** do write-back, review, sync, and runtime checks pass?

A tag matching a regex does not prove it passed testing. A selected image does not prove Git was written or the cluster pulled it successfully. Keep these states separate when observing and reporting results.

## 3. Choosing the right strategy

| Strategy | Data used for selection | Suitable for | What NOT to assume |
| --- | --- | --- | --- |
| `semver` | Semantic version order within constraint | Tags like 1.26.2, limiting major/minor/patch | Push time determines a higher version |
| `newest-build` | Image build timestamp metadata | Commit/build tags without SemVer | The most recently tagged/pushed image is always the newest build |
| `alphabetical` | Lexical order of tag strings | Fixed-convention names whose alphabetical order matches release order | `build-10` is automatically treated as numerically larger than `build-9` |
| `digest` | Digest of one designated tag | Mutable tags like a managed development channel | It automatically finds the highest SemVer across multiple tags |
| `calver` | Calendar/numeric components per layout | Date/calendar-based tags with a defined format | The layout is the current tag or a SemVer constraint |

Current stable docs list the names above. `latest` is a legacy alias for `newest-build`, and `name` is a legacy alias for `alphabetical`; use the current names and verify support by version. See [Update strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/).

`latest` can also be a **tag name**. Do not confuse `updateStrategy: newest-build` with tracking the `latest` tag using `digest`: those two policies select different data.

## 4. SemVer constraints bound the release branch

### 4.1. Choosing constraints by intent

| Intent | Example constraint | Main scope |
| --- | --- | --- |
| Only 1.26 patches | `1.26.x` | Releases within minor 1.26 |
| Minors within major 1 | `1.x` | Does not automatically accept major 2 |
| Explicit lower/upper bounds | `>=1.26.0 <1.27.0` | Explicit range expression |
| One specific version | `1.26.2` | Matches exact version per parser rules |

In the CRD, the constraint goes into the tag portion of `imageName` when using `semver`:

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web:1.26.x
    commonUpdateSettings:
      updateStrategy: semver
```

`1.26.x` here is a version selection setting for the updater, not an image tag for Kubernetes to pull directly. The updater picks a concrete tag and writes that value into deployment configuration.

Operators/version constraints rely on the SemVer library used by the tool; for complex ranges, test with the matching binary version rather than hand-writing string comparisons. See [Masterminds SemVer constraints](https://github.com/Masterminds/semver#checking-version-constraints).

### 4.2. Stable vs. prerelease are two separate decisions

Tag `1.26.9-rc.1` is not automatically permitted merely because its numeric part is 1.26.9. Tracking prereleases requires a constraint that permits them per parser rules, such as the documented `1.26.x-0` form. Even then, tag filters can still exclude it.

A configuration opening prereleases in the constraint while `allowTags` only accepts `X.Y.Z` will still exclude RC tags. Conversely, a regex accepting `-rc` does not by itself make a stable SemVer constraint allow prereleases.

A `v` prefix can be normalized by SemVer as the corresponding version, whereas regex sees the raw tag name. A constraint can accept `v1.26.2` while a regex written only for `1.26.2` excludes it. Policies should standardize tag naming conventions to avoid two patterns causing hard-to-trace discrepancies.

## 5. allowTags and ignoreTags are two different pattern types

### 5.1. Allow filter is a match function

Image-level configuration:

```yaml
commonUpdateSettings:
  updateStrategy: semver
  allowTags: 'regexp:^1[.]26[.][0-9]+$'
```

`regexp:` specifies the matching function. Use `^` and `$` to anchor the full tag name as intended; writing only a substring `1.26` lets the regex match unexpected partial names. `[.]` in the example matches a literal dot, avoiding `.` matching any character or YAML/shell escaping issues.

`allowTags: any` performs no name filtering. When no filter is configured, do not assume the tool automatically selects only tags the organization considers stable. An invalid match function/regex is not a way to allow all tags; docs note tags will fail to match to prevent wrong selections. See [Filtering tags](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#filtering-tags).

### 5.2. Ignore filter is a list of globs

```yaml
commonUpdateSettings:
  ignoreTags:
    - '1.26.3'
    - '*-debug'
    - '*-rc.*'
```

In the CRD, `ignoreTags` is a list of strings. Elements are globs, not regular expressions. `*-debug` means something different from a regex; do not paste `regexp:...` here expecting it to behave like an allow filter.

Glob syntax follows Go's `path.Match` referenced by the tool; see [path.Match](https://pkg.go.dev/path#Match). The same `*` character has different semantics between glob and regex, so explicitly note the pattern type during reviews.

If a tag matches both allow and ignore, it is excluded from the eligible set. `ignoreTags: ['*']` can prevent considering any tag for the image within that config scope. It does not revert a previously written or deployed image. See [Ignoring certain tags](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#ignoring-certain-tags).

### 5.3. Constraints do not mean the same thing across all strategies

| Strategy | Part after `:` in `imageName` |
| --- | --- |
| `semver` | Version constraint |
| `digest` | Specific tag to track |
| `calver` | Calendar layout for the strategy |
| `newest-build`, `alphabetical` | Not used as a SemVer constraint to restrict the tag set |

Therefore, changing `updateStrategy` from semver to newest-build while leaving `imageName: repo:1.26.x` does not preserve the 1.26 patch restriction. Design an appropriate allow filter or keep semver if the goal is picking the highest version in the branch.

Filters determine the candidate set by name; strategies determine how to pick within that set. Do not try to simulate full SemVer comparisons with regex when the tool already provides the proper strategy.

## 6. Other strategies and common reasoning mistakes

### 6.1. newest-build by build date

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web
    commonUpdateSettings:
      updateStrategy: newest-build
      allowTags: 'regexp:^main-[0-9a-f]{12}$'
```

This sample only considers tags with prefix `main-` and exactly 12 hex characters. It does not prove those 12 characters belong to an authorized source commit or a build that passed tests; CI/registry policies must enforce that.

The strategy reads build timestamps, not job completion order or retag/push time. Reproducible builds can keep identical timestamps, making timestamps no longer represent release order. Multiple tags pointing to the same image can also share the same build time; do not rely on tie-breaking to assume your preferred tag wins.

Reading manifest metadata can issue requests/pulls counted against registry limits. Narrow filters shrink the candidate set checked, yet do not guarantee avoiding rate limits or reducing requests by a fixed ratio.

### 6.2. alphabetical needs lexically sortable names

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web
    commonUpdateSettings:
      updateStrategy: alphabetical
      allowTags: 'regexp:^build-[0-9]{6}$'
```

Use fixed numeric width such as `build-000009` and `build-000010` so lexical order matches numeric order. `build-9` and `build-10` lack that property. Do not use alphabetical to infer SemVer or zero-padding-free dates.

### 6.3. digest tracks a mutable channel

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web:development
    commonUpdateSettings:
      updateStrategy: digest
```

The updater follows the content pointed to by tag `development` and writes the digest-pinned image on relevant changes. It does not look for `1.26.2` or restrict major versions by digest name.

Permission to move the channel tag is therefore permission affecting deployment candidates. Digest specifies content, not that the channel has been approved. For production requiring review, changes must still pass through appropriate approval gates.

### 6.4. calver uses a supported layout

If the binary/CRD in use supports calver per current docs:

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web:vYYYY-0M-0D
    commonUpdateSettings:
      updateStrategy: calver
```

Here `vYYYY-0M-0D` is a layout, not a current version like `v2026-12-01`. The layout defines how date/number fields are parsed and compared; do not replace it with a SemVer constraint. When a system does not support calver yet, do not copy new fields/strategies and let the controller silently ignore errors. Consult the [calver](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/#calver-update-to-the-newest-calendar-version) section for your exact version.

## 7. Lab policy: stable 1.26 patches only, excluding one blocked release

Use a dedicated lab image repository you control, with this fixed set of tags:

| Tag | SemVer 1.26.x? | Allow regex `^1[.]26[.][0-9]+$`? | Ignore exact 1.26.3? | Considered? |
| --- | --- | --- | --- | --- |
| `1.26.1` | Yes | Yes | No | Yes |
| `1.26.2` | Yes | Yes | No | Yes |
| `1.26.3` | Yes | Yes | Yes | No |
| `1.26.9-rc.1` | Prerelease not enabled | No | No | No |
| `1.27.0` | No | No | No | No |
| `2.0.0` | No | No | No | No |
| `v1.26.4` | Version may normalize | No | No | No |
| `1.26.4-debug` | Not an allowed stable tag | No | No | No |
| `latest` | No | No | No | No |

The expected result of the lab policy is `1.26.2`. For this conclusion to hold, the test repository must contain no extra tags that also satisfy every condition. If a valid `1.26.8` already exists in the registry, the policy will not stay at 1.26.2 just because the lesson table didn't list it.

Blocking version 1.26.3 is a simulated policy scenario, not a security statement about any product. All tags used to run the lab must point to a platform-compatible lab HTTP image; never assign arbitrary version tags to an unrelated image and deploy it to a real environment.

## 8. Testing selection with the test command before write-back

You need the Image Updater binary matching the controller, a readable lab registry, and platform credentials/CA. The updater's registry credentials differ from node pull credentials. Never place passwords in command lines or logs to test patterns.

PowerShell example, each command below on a single line:

```powershell
$imageRepository = 'registry.example.com/lab/tag-policy-demo'
argocd-image-updater test $imageRepository --update-strategy semver --semver-constraint '1.26.x' --allow-tags 'regexp:^1[.]26[.][0-9]+$' --ignore-tags '1.26.3' --platforms 'linux/amd64'
if ($LASTEXITCODE -ne 0) { throw 'Image policy test command failed' }
```

Substitute real lab repository/platform values. Inspect the output: only stable candidates in the right branch and not ignored are eligible; with the fixture above this must be 1.26.2. Do not treat exit code 0 alone as proof the right tag was selected.

Test each change individually to see its effect:

```powershell
argocd-image-updater test $imageRepository --update-strategy semver --semver-constraint '1.26.x' --allow-tags 'regexp:^1[.]26[.][0-9]+$' --platforms 'linux/amd64'
argocd-image-updater test $imageRepository --update-strategy semver --semver-constraint '1.26.x' --allow-tags 'regexp:^1[.]26[.][0-9]+$' --ignore-tags '*' --platforms 'linux/amd64'
```

The first command removes ignore so the fixture allows selecting 1.26.3. The second excludes all tags so there are no candidates; it does not ask to roll any workload back to a previous version. Re-run the baseline policy after each experiment if preparing to enable real configuration.

`test` simulates candidate selection from the registry using parameters; it creates no commits and does not prove CRD schema validity, correct Application matching, write-back operation, or cluster pull/deploy readiness. See [Command test](https://argocd-image-updater.readthedocs.io/en/stable/install/cmd/test/).

Do not replace this command with `run` against unreviewed configuration; the controller/write-back loop can make real changes. The help output of your exact binary is where to confirm supported flags, registry configs, and credential injection methods.

## 9. Preparing the lab Application to enforce the policy

### 9.1. Scope and prerequisites

This section performs a controlled update on a test Kustomize Application. Argo CD, the corresponding Image Updater controller/CRD, and registry access/connectivity must already be provisioned by the platform. This lesson does not reinstall or upgrade shared components.

| Component | Illustrative value |
| --- | --- |
| Config repository | `https://git.example.com/lab/tag-policy-config.git` |
| Image repository with fixture | `registry.example.com/lab/tag-policy-demo` |
| Application/project | `tag-policy-lab` |
| Namespace for Application/ImageUpdater CR | `argocd` |
| Workload namespace | `tag-policy-workload` |
| Kubernetes context | `gitops-lab` |
| Argo CD CLI context | `lab-control` |

Fixture tags must point to a lab image serving HTTP on port 8080 where `GET /` succeeds and matches node platform. Adjust workload resources/probes or pull credentials from baseline if needed. Without a suitable fixture, complete only the analysis/registry-test portions rather than running a rollout with placeholders.

Config source tree:

```text
tag-policy-config/
├── apps/web/lab/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    ├── application.yaml
    └── image-updater.yaml
```

The Application reads only `apps/web/lab`. Control files are administered separately; the workload project lacks permission to create ImageUpdater/AppProject/Application resources.

### 9.2. Baseline Kustomize using 1.26.1

`apps/web/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
images:
  - name: registry.example.com/lab/tag-policy-demo
    newTag: 1.26.1
```

`apps/web/lab/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tag-policy-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tag-policy-demo
  template:
    metadata:
      labels:
        app: tag-policy-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/lab/tag-policy-demo:1.26.1
          imagePullPolicy: Always
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

`apps/web/lab/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: tag-policy-demo
spec:
  selector:
    app: tag-policy-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

Replace every registry/repository with real lab values. `imagePullPolicy: Always` does not make mutable tags immutable; in the lab, stable tags must not be reassigned. For deployments needing strict content identity, manage digests and artifact provenance per workflow.

Render the baseline:

```powershell
kubectl kustomize apps/web/lab
```

Output must contain only the properly named Deployment/Service, image 1.26.1, and no placeholders. Argo CD detects Kustomize from the kustomization at path; Kustomize source overrides are a separate render input. See [Kustomize in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

### 9.3. Project/Application with manual sync

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: tag-policy-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/tag-policy-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: tag-policy-workload
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
```

`control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: tag-policy-lab
  namespace: argocd
  labels:
    learning.example.com/image-policy: patch-lab
spec:
  project: tag-policy-lab
  source:
    repoURL: https://git.example.com/lab/tag-policy-config.git
    targetRevision: main
    path: apps/web/lab
  destination:
    server: https://kubernetes.default.svc
    namespace: tag-policy-workload
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Replace the Git URL. `https://kubernetes.default.svc` targets the cluster hosting lab Argo CD. The Project restricts source/destination/kinds for workloads; Image Updater's permission to update Applications is a separate permission layer. See [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

The lab uses `argocd` write-back to observe source image overrides directly and **does not enable automated sync**. The lab Application must not have another parent/ApplicationSet reconciling away this source override. In systems with a Git owner for Applications, choose a compatible write-back flow rather than letting two actors fight over writes.

### 9.4. Seeding and verifying the initial workload

Review/commit/push the workload and control project/app before creating the ImageUpdater CR. An administrator verifies the context/name does not belong to another app, then creates a dedicated namespace:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace tag-policy-workload
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
```

If the namespace already exists, verify ownership/contents before using it—do not delete it just to re-run the command. Check spec/manifests/diff:

```powershell
argocd app get tag-policy-lab --refresh --argocd-context lab-control
argocd app manifests tag-policy-lab --argocd-context lab-control
argocd app diff tag-policy-lab --argocd-context lab-control
```

Once source and inventory are right, sync the baseline:

```powershell
argocd app sync tag-policy-lab --argocd-context lab-control
argocd app wait tag-policy-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n tag-policy-workload rollout status deployment/tag-policy-demo --timeout=240s
```

Ensure the workload is at 1.26.1 and healthy before enabling the updater. Read the image Argo CD has recognized:

```powershell
$app = argocd app get tag-policy-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.status.summary.images
$app.spec.source
```

By default, the updater only updates images recognized in application status per its mechanism. Do not enable `forceUpdate` just to hide a wrong image name, source mapping, or unrenderable app.

## 10. Declaring an ImageUpdater CR scoped to one app/one image

After the baseline policy test selects 1.26.2 accurately, create `control/image-updater.yaml`:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: patch-policy-lab
  namespace: argocd
spec:
  writeBackConfig:
    method: argocd
  applicationRefs:
    - namePattern: tag-policy-lab
      labelSelectors:
        matchLabels:
          learning.example.com/image-policy: patch-lab
      useAnnotations: false
      images:
        - alias: web
          imageName: registry.example.com/lab/tag-policy-demo:1.26.x
          commonUpdateSettings:
            updateStrategy: semver
            forceUpdate: false
            allowTags: 'regexp:^1[.]26[.][0-9]+$'
            ignoreTags:
              - '1.26.3'
          manifestTargets:
            kustomize:
              name: registry.example.com/lab/tag-policy-demo
```

Substitute the real image repository. The CR namespace matches the Application namespace, not the workload namespace. Do not add `spec.namespace`. An exact `namePattern` combined with labels narrows the selected applications; this configuration is not meant to manage every app in the namespace.

`alias: web` is an image identifier in updater configuration, not inherently meaning the container is named web. `manifestTargets.kustomize.name` specifies the exact original image name in Kustomize. If using Helm, map the exact parameters the chart actually uses, never assuming every chart shares the same keys.

`useAnnotations: false` preserves CRD configuration for the lab. If set to true, the controller reads annotation configuration in compatibility mode; do not expect CR-level images/common settings to keep working as before. See [Reading configuration from Application annotations](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/#reading-configuration-from-application-annotations).

Review and deploy the CR via its owning management source. For standalone lab seeding:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/image-updater.yaml
kubectl --context gitops-lab -n argocd get imageupdaters.argocd-image-updater.argoproj.io patch-policy-lab
```

Only one ImageUpdater CR is allowed to manage this lab app. Multiple CRs matching the same Application can overwrite each other; do not rely on CR apply order as a policy coordination mechanism.

## 11. Verifying all three layers: selection, write-back, and deployment

### 11.1. Did the controller pick the right candidate?

Read selected CR status instead of printing credentials/Secrets:

```powershell
$updater = kubectl --context gitops-lab -n argocd get imageupdaters.argocd-image-updater.argoproj.io patch-policy-lab -o json | ConvertFrom-Json
[pscustomobject]@{
  Generation = $updater.metadata.generation
  ObservedGeneration = $updater.status.observedGeneration
  Apps = $updater.status.applicationsMatched
  Images = $updater.status.imagesManaged
  LastChecked = $updater.status.lastCheckedAt
  LastUpdated = $updater.status.lastUpdatedAt
}
$updater.status.conditions
$updater.status.recentUpdates
```

On schemas/versions supporting these fields, expect the controller to have observed the current config generation and matched exactly one app/image. Check error conditions and update timestamps, as recent updates may only reflect the latest cycle.

`Ready=True` alone is insufficient if partial errors exist; inspect conditions/messages and per-object outcomes. The status structure is documented at [Monitoring status](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/#monitoring-status).

If status lacks sufficient detail on an older version, inspect controller logs within a narrow time window filtering by CR/app/alias name. Do not enable trace logging and publish unreviewed output, especially when registry/auth scripts handle sensitive data.

### 11.2. Did write-back alter the render source?

```powershell
$app = argocd app get tag-policy-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.spec.source.kustomize.images
argocd app manifests tag-policy-lab --argocd-context lab-control
argocd app diff tag-policy-lab --argocd-context lab-control
```

Expect the source override to pick 1.26.2 and the rendered Deployment manifest to show that image. The workload remains on 1.26.1 before manual sync. The `newTag` in the lab Git file can stay at 1.26.1 because `argocd` write-back modifies Application source parameters without creating a Git commit.

This is also why you cannot look only at the config Git SHA to conclude an image hasn't changed: the same SHA can render differently when parameter overrides change. Always record the effective post-render value.

`argocd` write-back persists on the Application object; settings can be lost if the app is recreated or its Git Application definition reapplies. For workflows needing Git to capture every change/promotion, use Git write-back/PRs per a verified design. See [Update methods](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/).

### 11.3. Sync only after the diff is right

The lab diff must only change the image from 1.26.1 to 1.26.2; it must not select 1.26.3, RCs, 1.27, or alter other resources/destinations. After confirming:

```powershell
argocd app sync tag-policy-lab --argocd-context lab-control
argocd app wait tag-policy-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n tag-policy-workload rollout status deployment/tag-policy-demo --timeout=240s
kubectl --context gitops-lab -n tag-policy-workload get deployment tag-policy-demo -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
kubectl --context gitops-lab -n tag-policy-workload get pods -l app=tag-policy-demo
```

The desired image must be 1.26.2 and new Pods must pass readiness. You can add HTTP checks per the lab contract. The updater successfully updating parameters does not prove the image exists for nodes, pull credentials work, or the application functions properly.

During observation, keep fixture/policy stable. If another eligible tag is published, the desired image may continue changing on a later cycle; results must be tied to the candidate/policy/output at the time of inspection.

## 12. Freezing and changing policies in a controlled manner

### 12.1. Temporarily blocking new candidates

To temporarily pause tag evaluation for the lab image, edit the CR source owning the configuration:

```yaml
commonUpdateSettings:
  updateStrategy: semver
  forceUpdate: false
  allowTags: 'regexp:^1[.]26[.][0-9]+$'
  ignoreTags:
    - '*'
```

Review/apply the change, then verify the controller observed the new generation. The previously written 1.26.2 config can still remain. Freezing does not automatically revert commits/PRs/source overrides or abort running operations.

A broken regex can also cause zero tags to be considered, yet it is a poor freeze method: it makes intent hard to distinguish from a bug. Use an explicit pause/filter mechanism supported by your version and log reason/expiration in your management system.

### 12.2. Unblocking a tag is not automatic release approval

Removing `1.26.3` from ignore can make it the winning candidate in the fixture. Before doing so, require evidence that the block reason has been resolved and that tag remains an authorized artifact. If immutable tags do not swap content, “fixing the image under the same tag” violates semver assumptions; publish a new version per policy instead.

Changing the constraint from `1.26.x` to `1.x` opens up subsequent minor versions. That widens automatic version-selection authority and requires a different review than a PR bumping one specific patch.

When switching strategies, re-verify the meaning of `imageName`, allow/ignore filters, and ordering data. Do not leave the old constraint string in place assuming it still applies to the new strategy.

### 12.3. Rolling back while the updater stays active

If you only revert the source/override back to 1.26.1 while policy still picks 1.26.2, the controller can select 1.26.2 again on the next cycle. Before rolling back, decide how to freeze or adjust policy for that image, wait for the config to take effect, then perform the rollback via the config's owning source.

In the `argocd` write-back lab, manage the override present on the Application itself, not just `newTag` in Git. With Git write-back, edit the exact file/branch written by the tool and preserve the accepted desired state in Git. Never enable multiple bots/CRs editing the same image and let them compete.

Do not infer from constraints that the updater is a data-aware rollback engine. Moving an image back to an older version requires separate compatibility/migration assessment, verifying the artifact is still pullable, and runtime testing.

## 13. Configuration inheritance and migration

Common settings can live at the `spec`, application reference, or image level; more specific settings can override parent levels. A global policy that looks strict can still be altered by an image-level setting. Review effective configuration, not just a single block at the top of the file.

The lab places strategy/force/filter at the image level for readability. When using hierarchy, check which fields inherit, which are overridden, and inspect the live CR after defaulting/migration.

Current documentation notes that CRs created under CRD v1.0–v1.3 may have persisted default values across levels, causing inheritance differences after upgrading to CRD v1.4. Upgrading the CRD alone does not fix all stored values. This is why you must inspect live specs and the migration guide instead of blindly deleting/recreating resources. See [Migration Guide](https://argocd-image-updater.readthedocs.io/en/stable/configuration/migration/) and version notes on the Overview page.

`useAnnotations: true` is a different configuration-reading mode, not a way to sprinkle a few annotations onto an existing CRD policy. When switching modes, verify where strategy, filters, write-back, and app selection actually come from, and resolve conflicts systematically.

## 14. Platforms, registry permissions, and artifact quality

### 14.1. Tag filters do not verify platforms for every strategy

Do not treat `--platforms` in semver test runs or `platforms` in a CR as a universal guarantee. Per docs, platform filtering applies to strategies reading metadata such as newest-build/digest; semver/alphabetical do not rely on that field to check manifest platforms the same way. See [Image platforms](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#image-platforms).

For the semver lab, platform compatibility is a fixture condition you must verify separately. The cluster still needs to resolve/pull an image matching node architecture. An updater running on amd64 does not prove arm64 workloads are supported.

### 14.2. Publishing and policy-editing permissions influence candidates

Someone permitted to publish tags matching a policy can introduce new candidates even without sync permissions. Someone editing an ImageUpdater CR can widen version scope or alter write-back. Include registry rights, policy-editing rights, Git/PR rights, and Argo CD policies when evaluating release permissions.

Separate the updater's registry read credential, workload/node pull credentials, and Git write credentials if write-back is used. Never grant registry write or cluster admin just so the updater can list tags.

### 14.3. Filters are not proof of testing or signatures

Tag `1.26.2` can satisfy SemVer yet be untested or published with bad content. Regex only inspects the name. If the organization requires image signatures/attestations, use verification/admission mechanisms and build provenance supported by your version, kept distinct from tag filters.

For production requiring per-artifact approval, a `1.26.x` policy can act as a scope guardrail while selection/merge still flows through PRs. Never turn “within allowed minor” into “every patch is compatible and safe for the service”.

## 15. Diagnosing in selection order

| Symptom | Check first | Interpretation / resolution |
| --- | --- | --- |
| No app matched | CR namespace, exact name/labels, and selection rule | Fix scope; do not change namePattern to `*` to test across all apps |
| App matched but image not managed | Source type, image in status, alias/mapping | Fix identity/source; do not reflexively set forceUpdate |
| No tag selected | Constraint, regexp function, glob ignore, and registry auth | Distinguish no candidates from unreadable registry |
| Unexpected RC appears | Prerelease constraint and allow filter at effective level | Tighten both version policy and tag convention |
| `v1.26.2` excluded | Regex only allows tags without v prefix | Standardize convention or adjust allow intentionally |
| New minor selected despite imageName 1.26.x | Strategy ignores SemVer constraint or settings overridden | Read effective strategy, redesign filter/constraint |
| Newly pushed tag skipped by newest-build | Build date metadata, shared-image tags, or fixed timestamps | Do not equate push time with build order |
| Alphabetical picks wrong numeric order | Non-fixed-width names or mixed schemes | Standardize tags or choose appropriate strategy |
| Test picks right tag but app unchanged | CR schema/selector, mapping, write-back permissions | Inspect post-selection layers |
| App override changed but no Git commit | Write-back method is argocd | May be expected for the lab; pick git method if Git history is needed |
| Git updated but app keeps old image | Branch/pin/path/override/render | Inspect the Application's effective source |
| Image right but Pods not Ready | Pull credentials/platform/probes/resources/runtime | Troubleshoot workload, do not loosen filters to “try a newer build” |
| Frozen yet image didn't revert | Freeze only blocks new candidates | Perform separate config rollback per ownership |
| Image oscillates back and forth | Multiple CRs/bots/parents editing app or tied tag conventions | Establish one owner and deterministic policy ordering |

## 16. Completion criteria and lab cleanup

The lesson meets its goal when you can explain which strategy fits your tag scheme, prove candidate 1.26.2 wins under the fixture policy, and explain why each other tag was excluded. You must distinguish SemVer constraints, regexp allow filters, and glob ignore lists, plus the effect of more specific-level settings.

For the controller portion, provide evidence that the CR matches strictly one Application/image, source overrides/renders pick the right version, the diff stays within expected scope, and post-sync rollout meets lab criteria. A passing `test` command alone does not complete those steps.

When cleaning up, stop the updater from continuing to write via the CR's owning source before modifying/deleting the Application. Confirm freeze/CR removal takes effect, clean up remaining source overrides or Git write-back changes, then explicitly choose to keep or delete workloads per actual finalizers/cascade behavior. Only clean up lab resources/namespaces with verified ownership; never delete shared CRDs, controllers, credentials, or artifacts still needed by other environments.