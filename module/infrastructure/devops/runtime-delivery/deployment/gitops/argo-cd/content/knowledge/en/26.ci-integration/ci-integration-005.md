# Linking Source Commits, Image Digests, and Configuration Commits

During an incident, knowing an image tag or deployment timestamp is usually not enough to answer where the running application was built from. You need to link the source code commit, the published image digest, and the configuration commit that Argo CD actually synced—and only then reconcile that against the workload running on the cluster.

In the **DEVOPS_ARGO_CD** module, Git is the source of desired state and Argo CD reconciles it with Kubernetes. The source commit produces an artifact; the GitOps commit selects that artifact alongside environment configuration; the sync operation applies that desired state. These three identifiers are related, but they are not the same value and must never be used interchangeably.

This lesson designs a traceability record and a small lab using an HTTP image, a Helm chart, and workload annotations. Repository names, registries, URLs, IDs, and placeholders are illustrative and must be replaced with real data before running the lab. Never put credentials into metadata or release records.

## 1. Three Identifiers Answering Three Different Questions

| Identifier | Question | Example Accompanying Metadata |
|---|---|---|
| Source commit | Which source code was used to build? | Repo URL, full SHA, workflow/run ID |
| Image digest | Which artifact contents were selected? | Image repository, manifest/index digest, platform |
| Config commit | Which environment desired state was applied? | GitOps repo, SHA, source path, PR/approval |

A short source SHA helps display readability, while the full SHA and repo URL are better suited for durable reconciliation. A digest without its registry/repository can also lack the context needed to retrieve the artifact in the active environment.

Never treat a tag like `git-abc123` as proof that the image was genuinely built from `abc123`. Tags are assigned by people or tools and can be overwritten depending on registry policy. A digest identifies artifact content, yet a digest alone does not say which source produced it without build evidence.

A GitOps commit might change only replicas, endpoints, or annotations while keeping the same image digest. Conversely, the same image can be referenced across multiple configuration commits and multiple environments. Store the full relationship instead of searching for one SHA to "represent everything."

## 2. The Relationship Model Can Be One-to-Many

```mermaid
flowchart LR
    S[Source commit S] --> B1[Build run 1]
    S --> B2[Build run 2]
    B1 --> D1[Image digest D1]
    B2 --> D2[Image digest D2]
    D1 --> C1[Config commit dev]
    D1 --> C2[Config commit staging]
    D1 --> C3[Config commit prod]
    C3 --> O[Argo CD operation]
    O --> P[Pod and actual runtime image]
```

Rebuilding the same source can produce different digests due to base images, dependencies, build tools, or generated inputs. If your process requires reproducible builds, verify that explicitly; identical source SHAs do not automatically prove two artifacts are identical.

Promoting the same artifact across environments means keeping the selected digest, while config commits may differ because environment configs differ. Never rebuild separately for production and treat it as the staging artifact merely because the source SHA matches.

An Application can use multiple sources. In that case, the configuration record must include each relevant source/revision/path or chart version rather than forcing everything into a single nonexistent config SHA. The lab at the end of this lesson intentionally uses one Git source for both chart and values to make resolved revisions easy to observe.

## 3. Build Records and Deployment Records Have Different Timelines

A build record can be created as soon as an image is published:

```yaml
schemaVersion: 1
source:
  repository: https://git.example.com/commerce/trace-probe.git
  revision: '<FULL_SOURCE_SHA>'
build:
  runId: build-0042
  runUrl: https://ci.example.com/runs/0042
artifact:
  repository: registry.example.com/commerce/trace-probe
  digest: '<ACTUAL_SHA256_DIGEST>'
  platform: linux/amd64
```

A deployment record adds fields known only after promotion and merge:

```yaml
releaseId: rel-trace-probe-0042
artifactReference: registry.example.com/commerce/trace-probe@sha256:<ACTUAL_DIGEST>
configuration:
  repository: https://git.example.com/platform/trace-config.git
  revision: '<POST_MERGE_CONFIG_SHA>'
  path: chart
  pullRequest: https://git.example.com/platform/trace-config/pulls/42
target:
  argocdInstance: management-primary
  application: trace-probe-dev
  clusterId: c001
  namespace: trace-lab
```

These two YAML blocks are illustrative record schemas, not Kubernetes resources. Do not apply them directly or treat placeholders as valid data.

The build job does not yet know the final merge commit of the GitOps repo, so it does not need to guess a config SHA when building the image. A post-merge job or observer can link the real config SHA to the existing build record. Storage can be a release/CI system or a managed artifact store, provided it has proper identity, retention, and queryability.

Do not use an author-editable field in place of review or provenance evidence. Records should reference PRs, test results, and the issuing system so auditors can determine trust levels.

## 4. Embedding Source Information into Images Consistently

OCI defines keys such as `org.opencontainers.image.source` for the source URL and `org.opencontainers.image.revision` for the packaged software revision. You can populate these keys in image metadata using your build tool. See [OCI annotation keys](https://github.com/opencontainers/image-spec/blob/main/annotations.md).

The lab Dockerfile uses image config labels to store this information:

```dockerfile
FROM busybox:1.37.0
ARG SOURCE_REPOSITORY
ARG SOURCE_REVISION
LABEL org.opencontainers.image.source=$SOURCE_REPOSITORY
LABEL org.opencontainers.image.revision=$SOURCE_REVISION
RUN mkdir -p /www && printf '%s\n' "$SOURCE_REVISION" > /www/source-revision.txt
COPY index.html /www/index.html
USER 10001:10001
EXPOSE 8080
CMD ["httpd", "-f", "-p", "8080", "-h", "/www"]
```

`index.html` contains the string `trace-probe`. The lab base version is an example; real environments should select/pin base images per policy. Source info is written into the image and an internal read endpoint to aid reconciliation, containing no secrets.

Distinguish image config labels from annotations on image manifests/indexes or descriptors. They may follow the same key convention while residing in different metadata layers; use tools that inspect the right layer. Failing to see a label in raw manifest output is not enough to conclude the image lacks corresponding metadata in its config.

A revision label is a claim written by the pipeline/build. If a builder can pass any arbitrary source SHA, that label alone does not prove accuracy. It enables fast lookups, while higher assurance requires trusted builders and verifiable provenance.

## 5. Building One Artifact, Capturing the Exact Digest, and Emitting a Record

Assume a Linux runner with Git, Docker Buildx, and `jq`, authorized to push to the lab image repository. Source is checked out at the CI-selected revision with a clean working tree before building.

```bash
set -euo pipefail

: "${SOURCE_REPOSITORY:?SOURCE_REPOSITORY is required}"
: "${IMAGE_REPOSITORY:?IMAGE_REPOSITORY is required}"
: "${CI_RUN_ID:?CI_RUN_ID is required}"
: "${CI_RUN_URL:?CI_RUN_URL is required}"

test -z "$(git status --porcelain)"
SOURCE_REVISION=$(git rev-parse HEAD)
IMAGE_TAG="${IMAGE_REPOSITORY}:git-${SOURCE_REVISION}-${CI_RUN_ID}"

docker buildx build \
  --platform linux/amd64 \
  --build-arg "SOURCE_REPOSITORY=$SOURCE_REPOSITORY" \
  --build-arg "SOURCE_REVISION=$SOURCE_REVISION" \
  --tag "$IMAGE_TAG" \
  --metadata-file build-metadata.json \
  --push .

IMAGE_DIGEST=$(jq -er '."containerimage.digest"' build-metadata.json)
[[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
IMAGE_REFERENCE="${IMAGE_REPOSITORY}@${IMAGE_DIGEST}"

jq -n \
  --arg repo "$SOURCE_REPOSITORY" \
  --arg source "$SOURCE_REVISION" \
  --arg run "$CI_RUN_ID" \
  --arg runUrl "$CI_RUN_URL" \
  --arg image "$IMAGE_REFERENCE" \
  '{schemaVersion:1, source:{repository:$repo, revision:$source}, build:{runId:$run, runUrl:$runUrl}, artifact:{reference:$image}}' \
  > build-record.json
```

`containerimage.digest` is the artifact digest field from Buildx metadata, distinct from `containerimage.config.digest`. Use the right digest type for deployment references; do not grab the config digest by mistake just because both start with `sha256`. See [Buildx metadata file](https://docs.docker.com/reference/cli/docker/buildx/build/#metadata-file).

Tests, scans, or policy checks must bind to the selected image reference prior to promotion. If using separate jobs, pass the image reference and record via managed outputs/artifacts rather than relying on shell variables on an old runner.

Repo and run ID values must come from trusted CI settings with proper format checks; never inject credentials into URLs or build args. A clean `git status` also does not prove full dependency reproducibility: builds also rely on base images and external inputs that should be recorded as required.

## 6. Reconciling Image Metadata and Provenance

Read metadata from the newly published digest:

```bash
docker pull "$IMAGE_REFERENCE"
docker image inspect "$IMAGE_REFERENCE" \
  --format '{{index .Config.Labels "org.opencontainers.image.source"}}'
docker image inspect "$IMAGE_REFERENCE" \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
```

The revision output must match the full source SHA in the build record. For multi-platform images, tools may inspect the config of whichever platform was pulled; know which platform you are verifying.

Provenance describes how and where an artifact was built. Docker Build offers provenance attestations; other systems also attach attestations to artifact subjects. Producing a JSON metadata file or a label is not equivalent to provenance verification. See [Docker provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/).

If using GitHub artifact attestations, verification must validate the exact artifact and trusted build source/repository per policy. An illustrative command, applicable only when the system has issued corresponding attestations:

```bash
gh attestation verify "oci://$IMAGE_REFERENCE" -R ORGANIZATION/REPOSITORY
```

Substitute the appropriate repository and verification mechanism. See [Using artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations). Never treat a passing verify command under an overly permissive policy as proof that the artifact came from the exact workflow your organization expects; constrain identity, issuer, and source predicates appropriately.

Digest identifies content, metadata aids lookup, and verified provenance supplies origin evidence within a trust domain. Each plays a distinct role—and none proves on its own that the artifact is deployed or serving traffic properly.

## 7. Config Commits Selecting Image and Environment Config

The GitOps repo should record the immutable reference and necessary linking metadata. Example values:

```yaml
image:
  repository: registry.example.com/commerce/trace-probe
  digest: sha256:<ACTUAL_64_CHAR_HEX_DIGEST>
trace:
  releaseId: rel-trace-probe-0042
  sourceRepository: https://git.example.com/commerce/trace-probe.git
  sourceRevision: '<FULL_SOURCE_SHA>'
  buildRunUrl: https://ci.example.com/runs/0042
  configRevision: supplied-at-render-time
```

Replace placeholders with real data; digest and source revision are supplied to the PR from verified job artifacts. CI checks on the GitOps repo should cross-check the image reference against the build record, validate rendered output, and verify environment scope before merge.

Do not require a file inside a commit to contain that commit's own SHA. Adding a `configRevision` SHA and committing again produces a new commit with a different SHA—a useless self-referential loop for standard workflows.

There are two clean ways to separate this: record the real config SHA in a post-merge deployment record, or inject the resolved revision into metadata at render time via tool support. The lab uses both Argo CD observation and build environment variables to illustrate this while keeping the config SHA out of the pre-built image.

## 8. Lab Helm Chart Carrying Trace Links Down to Workloads

Lab configuration repo:

```text
trace-config/
├── chart/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/deployment.yaml
└── argocd/
    ├── project.yaml
    └── application.yaml
```

Save the values from section 7 as `chart/values.yaml`, substituting real digest, source SHA, and URL from the build record. `chart/Chart.yaml`:

```yaml
apiVersion: v2
name: trace-probe
version: 0.1.0
type: application
```

`chart/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: trace-probe
  labels:
    app: trace-probe
  annotations:
    trace.example.com/release-id: {{ .Values.trace.releaseId | quote }}
    trace.example.com/source-repository: {{ .Values.trace.sourceRepository | quote }}
    trace.example.com/source-revision: {{ .Values.trace.sourceRevision | quote }}
    trace.example.com/config-revision: {{ .Values.trace.configRevision | quote }}
    trace.example.com/build-run-url: {{ .Values.trace.buildRunUrl | quote }}
spec:
  replicas: 1
  selector:
    matchLabels:
      app: trace-probe
  template:
    metadata:
      labels:
        app: trace-probe
      annotations:
        trace.example.com/release-id: {{ .Values.trace.releaseId | quote }}
        trace.example.com/source-revision: {{ .Values.trace.sourceRevision | quote }}
        trace.example.com/config-revision: {{ .Values.trace.configRevision | quote }}
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
      containers:
        - name: web
          image: {{ printf "%s@%s" .Values.image.repository .Values.image.digest | quote }}
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Use annotations for SHAs, image references, or long URLs rather than cramming everything into labels. These are custom traceability annotations under an illustrative prefix; replace with your organization's prefix. They do not transfer Kubernetes ownership or grant operational rights.

Putting the config revision in the Pod template causes every change to that value to trigger a rollout, even when the image is unchanged. The lab chooses this for clear Pod-level traceability. If you do not want audit-only changes triggering rollouts, write it only at the Deployment level or in observation records and document the corresponding Pod-level traceability trade-off.

The source revision annotation is also declared via values. Reconcile it against the image/build record rather than trusting an annotation solely because it appears on a Pod.

## 9. Injecting the Resolved Config Revision at Render Time

Argo CD provides a build environment in which `ARGOCD_APP_REVISION` holds the resolved revision of the source being rendered. Helm parameters can substitute from the build environment via Argo CD mechanisms. This single-source lab uses it to avoid self-referential SHAs in Git. See [Build Environment](https://argo-cd.readthedocs.io/en/stable/user-guide/build-environment/) and [Helm Build Environment](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#build-environment).

Project `argocd/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: trace-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/trace-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: trace-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
```

Application `argocd/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: trace-probe-dev
  namespace: argocd
spec:
  project: trace-lab
  source:
    repoURL: https://git.example.com/platform/trace-config.git
    targetRevision: main
    path: chart
    helm:
      parameters:
        - name: trace.configRevision
          value: $ARGOCD_APP_REVISION
          forceString: true
  destination:
    server: https://kubernetes.default.svc
    namespace: trace-lab
```

Substitute your real repository URL. The Application CR keeps the variable expression per the render mechanism; the rendered Deployment manifest must contain the actual resolved SHA, never `$ARGOCD_APP_REVISION` or `supplied-at-render-time`. Inspect Argo CD's rendered output rather than reading only the Application field.

Do not mistake this variable for the source SHA of the application repository that built the image. Here, the Application source is the `trace-config` repo, so it represents the configuration commit. The application source SHA still comes from the build record/values and image metadata.

When the source is a Helm repository, target revision / chart version and resolved revision have different semantics than a Git SHA. With multiple sources, store each source/revision and verify variable behavior in your installation context; never force one variable to stand in for every identifier in the release.

## 10. Practicing from Artifact to Configuration Commit

Prepare the lab cluster, Argo CD namespace `argocd`, workload namespace `trace-lab`, repo credentials, and image pull access. Context `management` is the local test cluster in this example. If using a private registry, configure target pull credentials separately rather than putting CI push tokens in values.

Input sequence:

1. Commit application source, build, and publish the image; record source SHA S1, digest D1, and run ID.
2. Reconcile image metadata/provenance per policy; complete required tests for D1.
3. Open a PR in `trace-config` recording D1 and S1 in values; inspect rendered output and target scope.
4. Merge the PR and note the actual config SHA C1; since the Application tracks `main`, check the exact SHA Argo CD receives.
5. Create the Project/Application declaratively according to lab bootstrap permissions.

Local rendering in the config repo must supply a config revision to simulate that field:

```bash
CONFIG_REVISION=$(git rev-parse HEAD)
helm template trace-probe-dev ./chart --namespace trace-lab \
  --set-string "trace.configRevision=$CONFIG_REVISION"
```

Local Helm commands do not know Argo CD's build environment variables. Verify the image reference, source SHA, and config SHA in the output. Then bootstrap and sync the lab:

```bash
kubectl --context management create namespace trace-lab
kubectl --context management apply -f argocd/project.yaml
kubectl --context management apply -f argocd/application.yaml
argocd app get trace-probe-dev --refresh
argocd app manifests trace-probe-dev --source git
argocd app diff trace-probe-dev
argocd app sync trace-probe-dev
argocd app wait trace-probe-dev --sync --health --timeout 180
```

If the namespace already exists, verify scope and skip creation. The baseline Application uses manual sync so learners inspect manifests before applying. Do not sync while placeholders remain or if image/source/config metadata mismatches.

C1 in your record may need updating to the actual post-bootstrap merge/config revision if additional bootstrap commits followed. Rely on the Application's resolved revision evidence rather than assuming a previously noted SHA is still the tip of the tracked branch.

## 11. Reconciling Application, Deployment, and Individual Pods

Read the revisions of the single-source lab Application:

```bash
kubectl --context management -n argocd get application trace-probe-dev \
  -o jsonpath='{.spec.source.targetRevision}{"\n"}{.status.sync.revision}{"\n"}{.status.operationState.syncResult.revision}{"\n"}{.status.operationState.phase}'
```

`targetRevision: main` is the desired ref, not a resolved SHA. Status and latest operation must be read together in time; an older Succeeded operation does not prove the newer config reached the cluster.

Read desired/live image and workload metadata:

```bash
kubectl --context management -n trace-lab rollout status deployment/trace-probe --timeout=180s
kubectl --context management -n trace-lab get deployment trace-probe \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}{.metadata.annotations.trace\.example\.com/source-revision}{"\n"}{.metadata.annotations.trace\.example\.com/config-revision}'
kubectl --context management -n trace-lab get pods -l app=trace-probe -o wide
```

For each Pod being verified, inspect the object or selected fields: UID, owner, source/config revision annotations, image in spec, `imageID` in container status, and readiness. During a rollout both old and new Pods can exist; never pick one arbitrary Pod to represent the entire application.

| Pair to Reconcile | Expectation |
|---|---|
| Build record source S1 ↔ image metadata/provenance | Same source per verified evidence |
| Build record digest D1 ↔ values/rendered image reference | Desired state selects the exact artifact |
| Argo CD resolved config C1 ↔ rendered annotation | Matches the config revision of the lab source |
| Operation result ↔ Deployment/Pod state | Sync ran at right revision and rollout finished per criteria |
| Live Pod ↔ selected artifact | Matching image/platform, not merely matching tag name |

Container runtimes may report `imageID` for a manifest/config differently from a multi-platform index reference. Do not compare two strings from different layers and conclude the artifact is wrong. Keep both the requested reference and runtime `imageID`, using registry metadata or appropriate tools to resolve platforms when needed.

To inspect data baked into the lab image, pick a specific Pod and note its UID before port-forwarding:

```bash
kubectl --context management -n trace-lab port-forward pod/POD_NAME 8080:8080
```

In another terminal, read `http://127.0.0.1:8080/source-revision.txt`; expect S1. Replace `POD_NAME` with the chosen Pod, and do not treat one Pod's endpoint during a rollout as proof that all replicas match. Endpoint data is also written at image build time and must be evaluated alongside the digest and provenance evidence.

## 12. Creating a Post-Deployment Observation Record

An observer with read permissions can append a post-merge/sync record without modifying the commit that defined the config. Example:

```yaml
schemaVersion: 1
releaseId: rel-trace-probe-0042
sourceRevision: '<S1_FULL_SHA>'
artifactReference: registry.example.com/commerce/trace-probe@sha256:<D1>
configuration:
  repository: https://git.example.com/platform/trace-config.git
  resolvedRevision: '<C1_FULL_SHA>'
  path: chart
observation:
  argocdInstance: management-primary
  application: trace-probe-dev
  operationStartedAt: '<ACTUAL_OPERATION_TIMESTAMP>'
  operationPhase: Succeeded
  observedAt: '<ACTUAL_OBSERVATION_TIMESTAMP>'
  clusterId: c001
  namespace: trace-lab
  rolloutComplete: true
  podUids:
    - '<ACTUAL_POD_UID>'
```

This is an illustrative result record, not fields manually filled in by an operator and treated as proof. Data must come from live access-controlled systems; include timestamps because state can change afterward.

An observer does not need permission to edit projects, sync all Applications, or push to registries just to collect results. If a build job also reports deployment status, keep states separate and never end with "deployed" right after pushing an image or merging a PR.

If storing records in an audit repository, the audit record's commit is a distinct identifier from C1. Never go back and modify `configRevision` in commit C1 just to include the new audit SHA; maintain reference links between records instead.

Retention policies must preserve build reports, artifacts/provenance, PR/config history, and observations long enough to answer incident investigations over the required window. A digest still sitting in Git will not pull an image if the registry already garbage-collected that artifact.

## 13. Tests That Catch Broken Links

Do not rehearse only the happy path. Test these in the lab:

| Scenario | What to Catch |
|---|---|
| Values list source S2 while image is still D1 built from S1 | Declared metadata mismatches build/image evidence |
| Same source S1 rebuilt into D2 | Never assume identical source means identical artifact |
| Config C2 changes only replicas, keeps D1 | Source/image need not change just because config SHA changed |
| Application pinned to C1 while PR merged C2 | Desired/live still use old config even though branch moved |
| Old Pod still present during rollout | Do not generalize one Pod's result to all replicas |
| Tag points to new image while Git uses D1 | Digest still selects old artifact; tag does not govern deployment |
| `configRevision` annotation still holds literal variable | Render/substitution mechanism failed to take effect |
| Approval cites a different digest than deployed digest | Promotion and evidence chain is broken |

For mismatched metadata tests, validation gates must block before merge/promotion per policy. Never edit live annotations to make data look consistent; locate the true value and fix the wrong source.

When using image updaters, multiple sources, or Helm/Kustomize overrides, inspect the final manifest. A values file listing D1 overridden by a higher-precedence parameter choosing D2 still deploys something different from the values file. Evidence must extend to the effective render, not stop at the file a reviewer opened.

With `configRevision` in the Pod template, changing replicas may simultaneously change the C2 annotation and trigger a rollout. That is intentional in this lab; real designs must weigh desired Pod-level traceability against rollout cost before choosing where to attach metadata.

## 14. Using the Traceability Chain for Investigation or Rollback

When an error surfaces, start from the live workload: Application/cluster/namespace, Pod UID, and timestamp. Work backward:

```text
Pod/runtime image → image reference/digest → build record/source commit
                 → config revision/PR → approval and sync operation
```

Also trace forward to determine blast radius: which configs select digest D1, which Applications use those configs, and which clusters/namespaces rolled it out. A bad image can appear in many environments; a bad config might affect only one environment even with a good image.

For durable rollback, update the desired reference in the GitOps repo to a verified artifact/config or roll forward deliberately. Keep clear records of the old source commit, old digest, and new recovery config commit. A revert commit is a brand-new commit and will not share the SHA of the prior good config.

Do not rebuild old source and automatically call the new artifact D1. To reuse the old artifact, you need the exact retained digest, still pullable and still compatible with current data and dependencies. For migrated databases, source-image-config links aid investigation but do not automatically roll back database state.

If provenance/metadata evidence conflicts, document what is verified versus what remains suspect. Never pick one convenient UI field and rewrite the rest of the record to match it.

## 15. Completion Criteria and Maintaining Traceability

A traceability chain meets requirements when you can answer with evidence:

- Which repo/full source SHA entered the build and which workflow/run produced the artifact.
- Which image repository/digest was published and verified.
- Which PR/config SHA selected the artifact alongside which environment config.
- Which revision the live Application resolved and synced, to which destination.
- When Deployment/Pods were observed, with which image/platform and rollout state.
- Which metadata is merely declared versus verified within a trust domain.

The lab is complete when S1 is stored in the image/build record, D1 is properly written to config, resolved C1 appears in manifests without self-referencing Git, the workload runs the expected image, and the observation record ties all three identifiers together. Add at least one mismatched-metadata or config-only change test to prove the workflow does not pass only on the happy path.

After changing builders, registries, rendering tools, multi-source setups, or Application management models, repeat this reconciliation. Traceability has value only when identifiers come from the right layers, relationships stay consistent, and records remain retrievable when needed for investigation or recovery.