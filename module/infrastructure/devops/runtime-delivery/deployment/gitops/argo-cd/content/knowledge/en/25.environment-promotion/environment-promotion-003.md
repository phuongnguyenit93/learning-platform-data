# Updating Image Digests or Versions via Pull Request

A new image pushed to a registry does not automatically become the version permitted to run in an environment. In a GitOps workflow, CI publishes an artifact, a pull request proposes a deployment configuration change, and Argo CD reconciles the state accepted in Git. The pull request connects build evidence with the deployment decision.

This lesson guides you through retrieving the exact image identity, creating a narrowly scoped PR, inspecting the rendered manifest, and verifying everything from the merge commit down to the live Deployment and Pods. The lab uses a dedicated staging namespace and manual sync so each step can be observed.

## 1. Distinguish four identities

| Identity | What it identifies | Representation Example |
| --- | --- | --- |
| Source commit | Source code used for the build | SHA of the application repository |
| Image tag | Reference name managed by the registry | `demo-web:build-1042` |
| Image digest | Content of a specific image manifest/index | `demo-web@sha256:...` |
| Config commit | GitOps configuration selecting the image and deployment parameters | Post-merge SHA of the configuration repository |

Source commit and image digest are not interchangeable. Rebuilding the same source can produce a different artifact if build inputs are not pinned. A config commit is not an image digest either: a commit may adjust a timeout while keeping the same image.

Kubernetes accepts images by tag or digest. Tags can be reassigned; digests pin the referenced content. If an image reference includes both a tag and a digest, the digest is used to pull. See [Container images](https://kubernetes.io/docs/concepts/containers/images/#image-names).

You should use readable tags to look up builds and digests to specify deployment artifacts when exact content identification is needed. If using only version tags, you must have registry policies protecting tag immutability and evidence of which artifact the tag pointed to at review time.

A syntactically valid digest does not prove the artifact is trustworthy or tested. The PR still needs source/build links, quality checks, and environment-appropriate approval.

## 2. Change flow through a pull request

```mermaid
flowchart LR
    C[Verified source commit] --> B[CI build and push]
    B --> R[Registry holds image digest]
    R --> P[PR updates environment config]
    B --> P
    P --> V[Render check and review]
    V --> M[Merge into Argo CD tracked source]
    M --> A[Argo CD diff and sync]
    A --> K[Deployment rollout]
    K --> E[Runtime verification]
```

CI does not need cluster admin permissions just to propose a new image. With auto-sync, once configuration is merged and Argo CD detects the change, syncing can occur without CI calling a deployment API. With manual sync, there is a separate deployment step. See [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

Clearly separate states:

| State | What is known | What cannot yet be concluded |
| --- | --- | --- |
| Image pushed | Artifact likely exists in the registry | Whether the cluster has pull access, matching platform, or release approval |
| PR opened | Desired state change has been proposed | Whether it has been reviewed, merged, or deployed |
| PR merged | Target source contains the change | Whether the Application tracks the right source/commit or has synced |
| Argo CD Synced | Resources match compared desired state | Whether rollout completed and business behavior is healthy |
| Rollout complete | Deployment met corresponding rollout conditions | Whether all business flows, data, and consumers work properly |

## 3. Retrieve the digest from a published artifact

### 3.1. Use structured build output

If the pipeline uses Docker Buildx and already has a Dockerfile, registry login, and suitable build configuration, you can capture build/push metadata:

```powershell
$imageTag = 'registry.example.com/team/demo-web:build-1042'
docker buildx build --push --tag $imageTag --metadata-file build-metadata.json .
$buildMetadata = Get-Content -LiteralPath build-metadata.json -Raw | ConvertFrom-Json
$imageDigest = $buildMetadata.'containerimage.digest'
if ($imageDigest -notmatch '^sha256:[0-9a-f]{64}$') {
  throw 'No valid image digest from build/push'
}
$imageDigest
```

This is an example executed in a prepared build workspace, not a requirement to rebuild artifacts during promotion. The metadata must belong to the exact job, source, and image being proposed. Buildx documents `containerimage.digest` in [Write build result metadata](https://docs.docker.com/reference/cli/docker/buildx/build/#write-build-result-metadata-to-a-file---metadata-file).

Do not mistakenly use `containerimage.config.digest`, a layer digest, or a local image ID as the registry image digest. Select the value of the published artifact, then verify it via the registry.

### 3.2. Cross-check registry and platforms

After obtaining the reference, inspect the registry source:

```powershell
$imageRepository = 'registry.example.com/team/demo-web'
$newDigest = 'sha256:REPLACE_WITH_NEW_DIGEST_HEX'
$newImage = $imageRepository + '@' + $newDigest
docker buildx imagetools inspect $newImage
```

Substitute the real digest before running. The output should identify the artifact, media type, and platforms compatible with the target nodes. This tool reads manifests on the registry; see [docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/).

For multi-architecture images, a digest may identify an image index containing multiple per-platform manifests. Nodes pull the appropriate manifest from the index. Thus, during runtime verification, distinguish the index digest pinned in the Pod spec from the platform image digest reported by the container runtime.

Checking the registry from a CI runner does not prove cluster nodes have the credentials, CA certificates, or network connectivity required. Cluster pull conditions must be prepared and observed separately.

## 4. Choose a single owner for the image reference

| Configuration Style | Recommended Update Location | Additional Checks |
| --- | --- | --- |
| Plain Deployment | `spec.template.spec.containers[].image` for the target container | Do init containers or sidecars use different images? |
| Kustomize | Image transformer in the environment overlay or designated source | Does the Application have another image override? |
| Helm | Values actually used by the chart to set the image | Does the chart support digests, and what is the override precedence? |
| Helm chart version | `source.targetRevision` of the chart source | Chart version is not synonymous with image version |

Do not maintain the image version in three places simultaneously and expect reviewers to guess which value wins. If architecture requires multiple layers, render the final manifest using the actual Application configuration and state the effective value source explicitly.

A promotion PR should modify only the target environment. If the image sits in a shared base and all environments track the same branch, a PR modifying the base may alter desired state in multiple places. Choose separate overlays, values, or revisions per your release design.

## 5. Lab: update staging's image via PR

### 5.1. Prerequisites

The lab uses a Deployment and Service in a test namespace. You need **two published and tested images** of a small HTTP application:

- Same image repository, two distinct digests referred to as `D1` and `D2`.
- Both run on the lab node platform, listen on HTTP port `8080`, and respond successfully to `GET /`.
- The app fits lab resource limits; adjust resource requests upfront if necessary.
- Nodes have permissions/network/CA to pull; for private registries, configure image pull credentials via platform mechanisms before establishing the baseline.
- Have source commit, build, and test evidence for `D2`.

This lesson focuses on PRs and deploying existing artifacts; it does not define a complete web application or build pipeline. If you do not yet have images meeting these prerequisites, prepare them through your build workflow before running the rollout steps.

| Component | Illustrative Value |
| --- | --- |
| Config repository | `https://git.example.com/team/demo-web-config.git` |
| Image repository | `registry.example.com/team/demo-web` |
| Kubernetes context | `gitops-lab` |
| Argo CD namespace | `argocd` |
| Argo CD CLI context | `lab-control` |
| Workload namespace | `image-pr-staging` |
| Application/project | `image-pr-staging` |

Replace URLs, contexts, and digests with real values and use a lab cluster, not production. Names must not belong to existing resources. Do not type a random 64-character hex string and assume it is a pullable digest.

Repository structure:

```text
demo-web-config/
├── apps/demo-web/staging/
│   ├── deployment.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

### 5.2. Create baseline manifests using D1

`apps/demo-web/staging/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pr-image-demo
  labels:
    learning.example.com/lab: image-pr
spec:
  replicas: 2
  progressDeadlineSeconds: 180
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: pr-image-demo
  template:
    metadata:
      labels:
        app: pr-image-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/team/demo-web@sha256:REPLACE_WITH_OLD_DIGEST_HEX
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

Replace the entire image reference with the real repository and digest `D1`. If a private registry requires `imagePullSecrets`, add a reference to credentials already provisioned in the namespace per lab procedures prior to initial deployment. Do not bundle credential creation or ServiceAccount changes into a later image-only upgrade PR.

`IfNotPresent` with a digest does not make the digest's contents mutable; it allows using an already-cached copy when valid. Likewise, `Always` does not turn a tag into an immutable identity. Updating a tag in the registry without changing the Pod template does not guarantee every Pod is updated.

`apps/demo-web/staging/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: pr-image-demo
spec:
  selector:
    app: pr-image-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

The Service defaults to ClusterIP; the lab does not create an ingress or public endpoint. For both digests, the application must satisfy the HTTP contract described above.

### 5.3. Project and Application tracking the config branch

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: image-pr-staging
  namespace: argocd
spec:
  description: Lab nang image staging qua pull request
  sourceRepos:
    - https://git.example.com/team/demo-web-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: image-pr-staging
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
  name: image-pr-staging
  namespace: argocd
spec:
  project: image-pr-staging
  source:
    repoURL: https://git.example.com/team/demo-web-config.git
    targetRevision: main
    path: apps/demo-web/staging
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: image-pr-staging
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Replace the Git URL with the real source. The project only permits Deployments and Services in the lab namespace; it does not grant permission to manage Namespaces or credentials. See [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

`main` here is the configuration branch that PRs will merge into. The Application does not track PR branches. This lesson does not enable automated sync yet so you can inspect the diff after merge before syncing. In real systems with auto-sync enabled, a detected merge can trigger deployment per app policy; see [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### 5.4. Deploy D1 for a baseline comparison state

Review, merge, and push the initial files, confirm the context and names do not belong to another system, then create the lab namespace:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace image-pr-staging
```

If the namespace already exists, verify ownership and existing credentials/sources before using it. For a standalone seeded flow, from the config repository:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get image-pr-staging --refresh --argocd-context lab-control
argocd app manifests image-pr-staging --argocd-context lab-control
argocd app diff image-pr-staging --argocd-context lab-control
```

If the Application is already managed by App of Apps or ApplicationSet, use its controlling source instead of competing applies. Output must show only the lab Deployment and Service in the lab namespace with image `D1` and no placeholders.

Fetch the merged config commit from `origin/main`, keep the branch stable during verification, then sync that revision:

```powershell
git fetch origin
$baselineConfigCommit = git rev-parse origin/main
argocd app sync image-pr-staging --revision $baselineConfigCommit --argocd-context lab-control
argocd app wait image-pr-staging --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-staging rollout status deployment/pr-image-demo --timeout=240s
```

Stop if pull, probe, or resource errors occur, or if the revision changed unexpectedly. Only begin the PR to upgrade to D2 after the D1 Deployment has a working baseline.

## 6. Create a PR changing only staging's image

### 6.1. Branch from a fresh, clean state

In a config repository checkout with no unsaved changes, update the branch and create a promotion branch:

```powershell
git status --short
git switch main
git pull --ff-only
git switch -c promote/staging-build-1042
```

The branch name is an example; use an appropriate name for real proposals. If the checkout contains someone else's changes, do not reset or delete them just to proceed.

Edit only the image field of container `web` in `apps/demo-web/staging/deployment.yaml`:

```yaml
image: registry.example.com/team/demo-web@sha256:REPLACE_WITH_NEW_DIGEST_HEX
```

Replace with the real reference for `D2`, keeping the Deployment/Service identity, selectors, replicas, ports, probes, resources, and destination untouched. Do not run a repository-wide string replace, as that could alter sidecars, other environments, or documentation.

A bot should use a structure-aware YAML processor, target the exact kind/name/container, and inspect the final diff. If it cannot find exactly one authorized target, the bot should stop instead of guessing.

### 6.2. Inspect diff and verify scope

```powershell
git diff --stat
git diff -- apps/demo-web/staging/deployment.yaml
git diff --name-only
```

For the lab, expect only one file and one image field changing from D1 to D2. If a formatter introduces extra changes, clarify what is formatting versus semantics; do not make promotion PRs harder to review with unrelated structural edits.

You can validate syntax locally using platform tools. Valid syntax still does not verify registry reachability, matching image platforms, container startup, or target destination correctness.

Commit and push the branch:

```powershell
git add -- apps/demo-web/staging/deployment.yaml
git commit -m "Promote staging web image to build 1042"
git push -u origin promote/staging-build-1042
```

Open a pull request from this branch into `main` through your Git provider's UI or CLI. This lesson does not require the bot to have direct merge permissions; proposal creation and approval/merge permissions should be designed independently per environment.

## 7. What should the PR help reviewers check?

### 7.1. Specify the exact artifact and environment

Example PR description, substituting real values for placeholders:

```text
Goal: upgrade staging web container from D1 to D2.

Application: image-pr-staging
Destination: lab cluster / namespace image-pr-staging
Changed file: apps/demo-web/staging/deployment.yaml
Container: web
Old image: full repository@digest D1
New image: full repository@digest D2

Artifact provenance:
- Source repository and built commit
- Link to corresponding build/push job
- Test results and artifact check evidence per policy
- Supported platforms

Scope:
- Changes only the image of container web
- Does not change selectors, Service, replicas, credentials, or destination

Deployment:
- Application tracks main, manual sync in lab
- Verify manifest/diff and rollout post-merge

Recovery:
- New PR reverting image to D1 after evaluating data compatibility
- D1 must remain available and pullable by the cluster
```

For production, add evidence that the exact same digest was accepted in the preceding environment along with post-deploy observation criteria. Promotion does not require rebuilding D2 just because the destination environment differs.

### 7.2. Verify the effective configuration

Reviewers should cross-check the actual rendered image and live Application. Using a suitable Argo CD CLI, you can preview the diff at the PR commit without modifying the app source:

```powershell
$prHead = git rev-parse HEAD
argocd app diff image-pr-staging --revision $prHead --argocd-context lab-control
```

Run from the PR branch after committing and make sure Argo CD can fetch the pushed commit. The command compares the desired manifest at the PR revision against live state; it does not sync and does not replace the Git diff between PR base and head. If live state has drifted, the diff may include that drift. See [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

In the lab currently on D1, the expected workload change is only image D2. If other changes appear, investigate the cause before merging. Do not overlook Application parameter/image overrides that cause the edited file not to be the effective value.

### 7.3. Reviews must bind to the exact content being merged

If an author or bot pushes a new commit after review, checks must be re-run and review policies satisfied for the new content. Approving a digest in a comment does not automatically approve all subsequent changes on the PR.

Git providers can enforce required checks/reviews, push restrictions, and bypass controls. For example, GitHub provides branch protection for pre-merge requirements; see [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). With other Git servers, use equivalent verified controls.

Do not let jobs running untrusted PR code use production write/merge credentials or registry credentials capable of publishing official artifacts. A PR-creating bot only needs permissions scoped to creating proposals.

## 8. Post-merge: identify the exact config commit

The PR head SHA, merge commit, and squash commit can differ. After the PR is accepted and merged, retrieve the actual commit on the branch tracked by the Application:

```powershell
git fetch origin
$mergedConfigCommit = git rev-parse origin/main
git show --stat $mergedConfigCommit
git show "${mergedConfigCommit}:apps/demo-web/staging/deployment.yaml"
```

Confirm the selected commit contains the approved D2 and no unintended changes outside the deployment plan. In a repository with concurrent changes, do not assume `origin/main` head is always the merge commit of your PR; verify against merge metadata and Git history.

Refresh the Application and inspect its revision and destination:

```powershell
$app = argocd app get image-pr-staging --refresh --argocd-context lab-control -o json | ConvertFrom-Json
[pscustomobject]@{
  Tracking = $app.spec.source.targetRevision
  ComparedRevision = $app.status.sync.revision
  Path = $app.spec.source.path
  Server = $app.spec.destination.server
  Namespace = $app.spec.destination.namespace
  Sync = $app.status.sync.status
}
```

The app still tracks `main` and the staging path. The compared revision should match the commit you verified. An Application pinned to an old SHA will not automatically advance to a new commit just because a PR merged; in that case, update the pin through the source owning the Application. See [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

You do not need to switch the Application to the PR branch to deploy the merged version. What needs updating is the official tracked source content or the environment's managed pin.

## 9. Inspect diff, then sync the exact approved content

```powershell
argocd app manifests image-pr-staging --argocd-context lab-control
argocd app diff image-pr-staging --argocd-context lab-control
```

Expect the Deployment to change its image from D1 to D2 while Service and workload identity remain unchanged. If the desired manifest still shows D1, inspect overrides, revisions, and paths before syncing.

If the branch advanced after your check, evaluate the new revision or explicitly select/pin a snapshot per your workflow. Never assume a sync command without an explicit revision will always deploy the exact commit you reviewed earlier.

Within a lab window where the source is held steady and the desired revision verified, explicitly sync the verified config commit:

```powershell
argocd app sync image-pr-staging --revision $mergedConfigCommit --argocd-context lab-control
argocd app wait image-pr-staging --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-staging rollout status deployment/pr-image-demo --timeout=240s
```

`--revision` selects the snapshot for the operation, without changing the Application's `main` branch tracking. If `main` advances to another commit, syncing an older snapshot does not mean the app is Synced against the new branch head. Re-read status and handle per policy rather than declaring success based on an older operation.

In auto-sync systems, merging may already have triggered an operation before the operator runs inspection commands. In that case, inspect the running or completed operation and revision; do not trigger extra operations just to repeat pipeline steps.

## 10. Verify from Deployment to Pods and runtime behavior

### 10.1. Deployment desired image

```powershell
$deployment = kubectl --context gitops-lab -n image-pr-staging get deployment pr-image-demo -o json | ConvertFrom-Json
[pscustomobject]@{
  Image = ($deployment.spec.template.spec.containers | Where-Object name -eq 'web').image
  Generation = $deployment.metadata.generation
  ObservedGeneration = $deployment.status.observedGeneration
  DesiredReplicas = $deployment.spec.replicas
  UpdatedReplicas = $deployment.status.updatedReplicas
  AvailableReplicas = $deployment.status.availableReplicas
}
```

The image must be the D2 reference. Compare observed generation and current rollout status rather than reading a stale condition as the result for the new Pod template.

Updating the image field in the Pod template causes the Deployment to initiate a rollout because the template changed. Changing only a tag in the registry without changing the image string in the template does not automatically trigger a rollout. See [Updating a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment).

### 10.2. Images of serving Pods

Once rollout completes, inspect Pods:

```powershell
$pods = kubectl --context gitops-lab -n image-pr-staging get pods -l app=pr-image-demo -o json | ConvertFrom-Json
foreach ($pod in $pods.items) {
  if ($null -ne $pod.metadata.deletionTimestamp) { continue }
  $container = $pod.spec.containers | Where-Object name -eq 'web'
  $containerState = $pod.status.containerStatuses | Where-Object name -eq 'web'
  [pscustomobject]@{
    Pod = $pod.metadata.name
    Node = $pod.spec.nodeName
    SpecImage = $container.image
    ImageID = $containerState.imageID
    Ready = $containerState.ready
    Restarts = $containerState.restartCount
  }
}
```

Active Pods from the new rollout must have spec image D2 and ready containers per lab criteria. During rollout, old or terminating Pods may still match the same selector, so check the owner ReplicaSet and replacement status if results appear unsettled.

`imageID` is runtime-dependent and may show the platform-specific manifest digest rather than matching the multi-architecture index digest pinned in the spec verbatim. Cross-check with the registry manifest/index and node architecture; do not misdiagnose an artifact mismatch solely because the two digest types differ.

Do not take `Running` as a substitute for readiness. A Pod may be running while failing probes or restarting containers. A successful rollout must also be linked to functional checks.

### 10.3. Lab HTTP check

Open port-forward in a separate terminal:

```powershell
kubectl --context gitops-lab -n image-pr-staging port-forward service/pr-image-demo 18080:80
```

In another terminal:

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:18080/'
```

The endpoint should return success per the contract of both images. If the application exposes a verified version/build endpoint, also use it to confirm the version. Do not assume every image returns its version at `/`.

Port-forwarding to a Service does not test full ingress/load balancers or every replica. For real services, add checks covering critical access paths and behaviors per defined release evidence. Stop port-forward after finishing observation.

## 11. Using Kustomize, Helm, or version tags

### 11.1. Kustomize: change the image in the environment overlay

If the base defines an image named `registry.example.com/team/demo-web`, the staging overlay can specify:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: registry.example.com/team/demo-web
    digest: sha256:REPLACE_WITH_NEW_DIGEST_HEX
```

Substitute the real digest. The PR changes the `digest` field in the staging overlay, then renders to inspect the final container. Avoid simultaneously keeping a `newTag` or another override elsewhere that obscures meaning. Kustomize's image type includes a digest field; see [Kustomize image type](https://github.com/kubernetes-sigs/kustomize/blob/master/api/types/image.go).

Argo CD also supports image overrides in `source.kustomize.images`; if an Application uses it, check the effective value instead of editing only the overlay file. See [Kustomize in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Local commands like `kustomize edit set image` should only run inside the target overlay, and you must inspect the diff since the tool may reformat or modify additional fields. Do not run it on a shared base if the goal is only to upgrade staging.

### 11.2. Helm: the chart must actually support digests

A values file may look like this **if the chart defines and uses those corresponding keys**:

```yaml
image:
  repository: registry.example.com/team/demo-web
  digest: sha256:REPLACE_WITH_NEW_DIGEST_HEX
```

This is not a universal contract for all charts. Some charts use different key names or only `image.tag`; adding a `digest` key that templates do not read will not change the image.

Render using the exact chart, version, and values of the Application. Argo CD applies override precedence `parameters > valuesObject > values > valueFiles > values.yaml`, so an old parameter can override new values. See [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

If a PR bumps `source.targetRevision` of a Helm chart source, you are changing the chart version. A new chart may alter many resources beyond the image. Review the full manifest diff and changelog as broadly as necessary rather than calling it an image-only PR.

### 11.3. Using version tags when policy permits

A PR may change `demo-web:1.4.2` to `demo-web:1.4.3`, given registry tag protection and corresponding digest evidence. You should still record the actual artifact that the version represents.

If a reference has both a tag and a digest:

```text
repository:1.4.3@sha256:D1
```

Changing only the tag while keeping digest D1 still pulls content D1. Real YAML must use a valid full digest; the line above illustrates the relationship only. Reviewers must check both parts and avoid leaving readable but misleading version labels.

## 12. PR-creating bots must handle races and idempotency

A reliable promotion bot should have a clear contract:

- Read artifacts only from authorized builds/jobs, never from an arbitrary string in an untrusted PR.
- Verify registry/repository, digest format, platforms, and test evidence per policy.
- Target the exact file/kind/name/container/environment, restricting the diff to authorized targets.
- If the new digest equals the current digest, exit without creating an empty commit or PR.
- If a PR already exists for the same app/environment/digest, reuse or update it by convention to avoid spamming proposals.
- If the target branch advances, update while preserving other changes and re-validate; never force-push over the main branch.
- If an older build finishes after a newer build, enforce version-selection policy to avoid unintended downgrades.
- When a PR's head changes, re-run checks and satisfy review requirements for the new content.

Pseudocode illustrating intent, not tied to a specific CI provider:

```text
artifact = retrieve approved build result
verify artifact and environment scope
checkout latest config branch
current = read image of target container
if current == artifact.reference: exit with no changes
update exact configuration field
render and inspect diff/identity/destination
commit to proposal branch
open or update PR with source/build/artifact evidence
wait for environment's review/merge mechanism
```

Decouple source build triggers from config check triggers so a bot writing an image does not create an infinite build–commit loop. When using a separate config source, Argo CD's read access and the bot's PR write access can be granted independently.

## 13. Roll back with a new PR

If D2 exhibits issues, evaluate whether reverting to D1 is safe, especially if incompatible migrations or data changes occurred. If permitted, create a new PR returning only that environment's image to D1 while keeping other needed configurations intact.

After review and merge, repeat the chain: identify the config commit, inspect manifests/diff, sync per policy, and verify rollout and behavior. Keep artifact D1 present in the registry and ensure the cluster retains permissions to pull it.

Do not merely run `kubectl rollout undo` and treat it as the new desired state. If Git still selects D2, the next reconciliation cycle can push the workload back to D2. Likewise, a rollback action in the Argo CD UI does not automatically create a PR updating your Git source.

Do not rebuild a "D1 version" just to roll back and re-attach an old tag. To restore exact known-good content, use the artifact with the recorded digest. Rolling back an image does not automatically restore databases, volume data, or external side effects.

## 14. Diagnosing common failures

| Symptom | First Check | Resolution |
| --- | --- | --- |
| PR merged but Argo CD shows no diff | Application repository, path, branch, or pin | Check tracked source; update pin via owning source if needed |
| Diff still shows D1 | Kustomize/Helm overrides, edited container, rendered revision | Fix the owner of the effective value; do not force live images to mask source errors |
| D2 digest invalid or not found | Build metadata, registry repository, and manifest inspect | Pick the real published artifact, not a local/config/layer digest |
| `ImagePullBackOff` | Pod events, registry auth/CA/network, digest/platform | Fix pull conditions or artifact; CI registry access alone is not enough |
| `CrashLoopBackOff` after pull | Container logs and entrypoint/config/probe contract | Investigate the app; halt promotion to subsequent environments until criteria pass |
| Rollout hangs | Readiness, resources/scheduling, quotas, progress conditions | Fix the underlying cause; do not relax probes arbitrarily just to turn green |
| Pod spec shows D2 but `imageID` has a different digest | Multi-arch index and node-platform manifest | Compare appropriate digest/runtime types before concluding mismatch |
| Merging one PR syncs extra changes | Branch advanced post-review or operation lacked revision pin | Evaluate actual snapshot and authorized deployment scope |
| Registry tag updated but no rollout | Pod template unchanged | Update image reference via PR per workflow |
| PR changed tag yet old content still runs | Reference still contains digest D1 or tag cache/policy | Inspect full image string and selected artifact |
| Bot repeatedly proposes same digest | Missing no-op/idempotency or duplicate triggers | Compare current state and reuse existing proposals appropriately |

When collecting evidence, never dump image pull Secrets or tokens. Pod events, selected image references, config commits, and conditions are usually sufficient to pinpoint the failing step without leaking credentials.

## 15. Completion criteria and lab cleanup

You complete this lesson when you have a consistent chain of evidence:

1. D2 belongs to the right repository, exists in the registry, and has build/test/platform evidence.
2. The PR modified only the target container/environment's image and passed required reviews.
3. The actual merge/config commit contains the approved artifact, and the Application reads that source.
4. Argo CD renders manifests with image D2, a properly scoped diff, and the operation processes the right revision.
5. Deployment/Pods roll out to D2, containers become ready, and lab HTTP checks pass.
6. You can create a rollback PR to D1 without altering unrelated configuration.

When cleaning up, stop port-forwarding, identify which source owns the Application, and prevent recreation through that source. Explicitly decide whether to preserve or delete the Deployment/Service, inspect live finalizers, and check deletion cascade behavior. Clean up the lab namespace only when no resources need to be retained; shared registry/Git credentials and artifacts needed for rollback continue under platform policy.