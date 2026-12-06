# Tracing Declared Versions to Actually Running Workloads

A workload declaration in Git only describes what a team wants to deploy. To know which exact version a cluster is running, you must trace the full chain from source code and build artifacts, through rendered manifests and objects in the Kubernetes API, down to ReplicaSets, Pods, and the images actually used by the container runtime.

This chain contains several distinct kinds of versions. A Git commit identifies source code state; a tag or digest identifies an image; a Helm release revision identifies a release update; a Deployment revision identifies a Pod template change; while `generation` and `resourceVersion` belong to Kubernetes object management mechanisms. Mixing up these values can lead operators to falsely conclude the cluster is running the new declaration while Pods are still using an old image.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, this traceability helps learners understand the relationship between workload declarations, desired state, and actual state on the cluster; it also supports rollout verification, drift detection, and release incident diagnosis.

## 1. The Traceability Chain from Source Code to Container

A deployment workflow typically includes these layers:

1. **Source code and Git commit:** identifies code changes, deployment configs, and review history.
2. **Build artifact:** pipeline builds the image, attaches tags and digests, and may record metadata on commit, build ID, and build timestamp.
3. **Input manifest:** YAML file or template describing the workload. Manifests may be processed through Helm, Kustomize, or another rendering tool.
4. **Live object in Kubernetes API:** declared state after the manifest is applied, along with admission policies and API server defaulting.
5. **Deployment and ReplicaSet:** the Deployment controller creates or updates a ReplicaSet to realize the Pod template corresponding to a revision.
6. **Pod and container:** the ReplicaSet creates Pods; kubelet and the container runtime launch containers on nodes.
7. **Runtime state:** Pod, container status, `imageID`, restart counts, and readiness status show how the workload is actually behaving.

~~~mermaid
flowchart TD
    A["Git commit and source code"] --> B["CI builds image"]
    B --> C["Image tag and digest"]
    A --> D["Source manifest"]
    C --> D
    D --> E["Helm / Kustomize render"]
    E --> F["Kubernetes API: Deployment"]
    F --> G["Deployment revision"]
    G --> H["ReplicaSet"]
    H --> I["Pod"]
    I --> J["Container runtime and imageID"]
    J --> K["Actual state on node"]
~~~

Each layer answers a different question:

| Layer | Question to Answer | Data to Store or Inspect |
|---|---|---|
| Source | Which commit did the change come from? | Repository, commit SHA, pull request, or source tag. |
| Build | Which build produced the image? | Build ID, image tag, image digest, OCI labels, and pipeline results. |
| Render | Which configuration did the pipeline intend to send to the cluster? | Rendered manifest, values, or overlays used. |
| API object | Which desired configuration is stored in the cluster? | Deployment spec, metadata, generation, and annotations. |
| Rollout | Which revision is the Deployment at? | ReplicaSet, revision annotation, and Pod template. |
| Pod | Which ReplicaSet created the Pod? | Owner reference, labels, template, and Pod status. |
| Runtime | Which image is the container running? | Container image, imageID, node, state, and restart count. |

Not every system automatically stores links across all layers. If a pipeline does not record the commit SHA or build ID in metadata, Kubernetes cannot deduce which commit built an image. Reliable traceability must be designed into the build and deploy process from the start.

## 2. Distinguishing Version Types in Kubernetes and Release Workflows

Several fields have similar names or meanings yet serve different purposes.

### 2.1. Git Commit and Image Tag/Digest

A Git commit SHA identifies a snapshot of a repository. It answers where code or manifest changes originated. One commit can produce multiple images for different architectures or components; conversely, one image can be reused across multiple deployments.

An image tag such as **1.4.2**, **staging**, or **latest** is a human-readable reference. Depending on registry policy, a tag can be updated to point to a different image. Therefore, looking at the tag in a Deployment alone does not prove which built bytes are actually running.

An image digest is a content-hash identifier, typically formatted as **sha256:...**. When an image is declared by digest, the reference points strictly to the content matching that digest. This is a more reliable way to pin a deployment artifact:

~~~yaml
containers:
  - name: api
    image: "registry.example.com/catalog-api@sha256:<64-hex-digest>"
~~~

The bracketed value is a placeholder; during deployment, replace it with the real digest provided by the registry or pipeline. For multi-architecture images, the digest in the manifest may be the manifest list/index digest, whereas the runtime reports the manifest digest for the node's architecture. When comparing, account for how registries and runtimes resolve multi-architecture images.

An immutable image tag enforced by registry policy is also helpful, yet the digest remains more direct evidence of artifact identity. Tags are convenient for humans; digests are suited for verifying exact content.

### 2.2. Deployment Revision

The Deployment controller creates ReplicaSets to manage Pods. When the Pod template in a Deployment changes, the controller typically creates a new ReplicaSet and records a revision for that rollout. The **deployment.kubernetes.io/revision** annotation on a ReplicaSet reflects the corresponding revision number.

Rollout history can be viewed with:

~~~bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production --revision=4
~~~

Revisions distinguish Pod template versions managed by a Deployment. They are not Git commit SHAs, image tags, Helm revisions, or counters for every Deployment attribute change. For instance, changing replica counts may not create a new revision because the Pod template did not change.

Revision history is also bounded. A Deployment retains old ReplicaSets according to **revisionHistoryLimit**; once old ReplicaSets are pruned, corresponding revision details may no longer be viewable or available for rollback. Thus, in-cluster revisions do not replace release history stored in source control and pipelines.

### 2.3. metadata.generation

For Kubernetes objects that support generation, **metadata.generation** increments when the spec changes. This value represents the generation of the object's desired configuration.

Controllers can record **status.observedGeneration** to indicate which generation they have observed and processed. If `generation` is greater than `observedGeneration`, the controller may not have finished processing the new configuration or updated the corresponding status yet.

For example:

~~~bash
kubectl get deployment catalog-api -n production \
  -o jsonpath='{.metadata.generation}{"\t"}{.status.observedGeneration}{"\n"}'
~~~

Generation does not reveal which commit or image build this is. It only helps compare the current desired configuration against the level the controller has observed.

### 2.4. metadata.resourceVersion

**metadata.resourceVersion** is an API-server-managed value supporting change tracking and optimistic concurrency control on objects. It can change whenever the object is updated, even if the change does not create a new Deployment revision.

Do not use `resourceVersion` as an application version number, rollout revision number, or timestamp. This value is opaque to clients; do not try to parse its ordering or internal meaning outside the API contract.

### 2.5. Helm Release Revision and Kustomize Output

With Helm, a release maintains its own revision counter incrementing on install/upgrade/rollback operations. A Helm revision describes Helm's release history. A Deployment created by Helm still has its own Kubernetes rollout revision. These two numbers can differ.

The concepts **Chart version**, **appVersion**, and image tag also play distinct roles:

- Chart version identifies the Helm chart package version.
- `appVersion` is metadata describing the chart's application version; it does not automatically force images to use the same value.
- Image tag or digest identifies the artifact referenced by containers.
- Helm release revision identifies a release change event.

With Kustomize, image tags can be swapped via overlays or the `images` field. Therefore, inspect the post-build/rendered manifest, not just the original base files.

## 3. Designing Metadata to Preserve Version Provenance

Kubernetes stores objects and user-supplied metadata, but does not automatically build complete application provenance history. Pipelines should inject traceability information into rendered manifests and Pod templates.

Standard labels in the **app.kubernetes.io/** group help classify and locate workloads:

| Label | Common Meaning |
|---|---|
| app.kubernetes.io/name | Application name. |
| app.kubernetes.io/instance | Application instance name, useful when deploying multiple instances. |
| app.kubernetes.io/version | Human-readable application version. |
| app.kubernetes.io/component | Component role, such as api, worker, or frontend. |
| app.kubernetes.io/part-of | Larger system the application belongs to. |
| app.kubernetes.io/managed-by | Management tool, such as Helm. |

For build and source metadata, you can use annotations under an organization-owned domain, such as:

- **delivery.example.com/source-revision:** Git commit SHA.
- **delivery.example.com/build-id:** Pipeline build ID.
- **delivery.example.com/image-digest:** Approved artifact digest.
- **delivery.example.com/deployed-at:** Timestamp when the pipeline deployed.
- **delivery.example.com/source-repository:** Repository URL or repository identifier.

Replace the example domain with your organization's domain. Do not place tokens, passwords, or sensitive data in labels or annotations because metadata is readable by anyone with read access to the resource.

Example Deployment with traceability metadata:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
  labels:
    app.kubernetes.io/name: catalog-api
    app.kubernetes.io/instance: catalog-api-production
    app.kubernetes.io/version: "1.4.2"
    app.kubernetes.io/component: api
    app.kubernetes.io/managed-by: delivery-pipeline
  annotations:
    delivery.example.com/source-revision: "7d4c9f1a"
    delivery.example.com/build-id: "build-1842"
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog-api
      app.kubernetes.io/instance: catalog-api-production
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog-api
        app.kubernetes.io/instance: catalog-api-production
        app.kubernetes.io/version: "1.4.2"
      annotations:
        delivery.example.com/source-revision: "7d4c9f1a"
        delivery.example.com/build-id: "build-1842"
        delivery.example.com/image-digest: "sha256:<64-hex-digest>"
    spec:
      containers:
        - name: api
          image: "registry.example.com/catalog-api@sha256:<64-hex-digest>"
~~~

The values above are illustrative examples. The pipeline should populate the actual commit, build ID, and digest from the build output. Annotations are placed in both Deployment metadata and **spec.template.metadata.annotations** because the two locations serve different purposes:

- Deployment metadata describes the Deployment object itself.
- Metadata inside the Pod template is copied to ReplicaSets and Pods created from that template, making it possible to trace backwards from running workloads.

If the commit SHA is only placed in Deployment metadata, that value is not automatically copied into the Pod template. When you need to trace from a Pod back to a build, place provenance on the Pod template or maintain an equivalent linking mechanism.

Do not patch the commit SHA onto the Pod template as an isolated ad-hoc update after deploying. The pipeline should render provenance values alongside the manifest in an inspectable artifact, and then apply that exact artifact. That way, metadata changes on the Pod template are also an intentional part of the rollout.

## 4. Tracing Through Deployment, ReplicaSet, and Pod

A Deployment does not launch containers directly. The usual management chain is Deployment → ReplicaSet → Pod → container. Each tier has its own metadata and status.

~~~mermaid
flowchart TD
    D["Deployment catalog-api"] -->|"controller creates"| R1["ReplicaSet revision 3"]
    D -->|"controller creates"| R2["ReplicaSet revision 4"]
    R1 --> P1["Old Pod"]
    R2 --> P2["New Pod A"]
    R2 --> P3["New Pod B"]
    R2 --> P4["New Pod C"]
    P2 --> C2["Container imageID"]
    P3 --> C3["Container imageID"]
    P4 --> C4["Container imageID"]
~~~

During a rollout, two ReplicaSets can coexist: the old ReplicaSet scales down Pods while the new ReplicaSet scales up Pods. During this transition, some traffic may still hit old Pods if they remain Ready and selected by the Service.

### 4.1. Checking What the Deployment Declares

First, confirm the right cluster context and namespace. The same Deployment name can exist across multiple namespaces or clusters.

~~~bash
kubectl config current-context
kubectl get deployment catalog-api -n production -o yaml
~~~

In the Deployment, inspect:

- **spec.replicas:** desired Pod count.
- **spec.selector:** labels the Deployment uses to identify workload Pods.
- **spec.template:** Pod template, including labels, annotations, image, command, environment, volumes, and container settings.
- **metadata.generation:** current spec generation.
- **status.observedGeneration:** generation observed by the controller.
- **status.updatedReplicas:** number of replicas updated to the latest Pod template.
- **status.readyReplicas:** number of Ready replicas.
- **status.availableReplicas:** number of replicas ready and meeting availability criteria.
- **status.conditions:** progress or error conditions of the Deployment.

You can quickly inspect several fields:

~~~bash
kubectl get deployment catalog-api -n production \
  -o jsonpath='generation={.metadata.generation} observed={.status.observedGeneration} desired={.spec.replicas} updated={.status.updatedReplicas} ready={.status.readyReplicas} available={.status.availableReplicas}{"\n"}'
~~~

If **updatedReplicas** is less than **spec.replicas**, the rollout has not yet updated all desired Pods. If **readyReplicas** or **availableReplicas** is below the desired count, check whether new Pods started and passed readiness.

### 4.2. Finding ReplicaSets and Revisions

List ReplicaSets by application label:

~~~bash
kubectl get replicasets -n production \
  -l app.kubernetes.io/name=catalog-api \
  -o wide
~~~

Inspect revisions and Pod templates further:

~~~bash
kubectl get replicasets -n production \
  -l app.kubernetes.io/name=catalog-api \
  -o yaml
~~~

Cross-check each ReplicaSet across these details:

- Which Deployment the owner reference points to.
- The **deployment.kubernetes.io/revision** annotation.
- Desired, current, and Ready replica counts.
- Which image, labels, and provenance annotations the Pod template contains.
- The template hash in the ReplicaSet name or controller-managed labels.

Do not simply pick the ReplicaSet with the newest name and conclude that version is currently serving. During a rollout, the new ReplicaSet may not have Ready Pods yet, while the old ReplicaSet may still handle most traffic. Compare replica counts and statuses of both.

### 4.3. Finding Pods Belonging to Each ReplicaSet

You can filter Pods by application label:

~~~bash
kubectl get pods -n production \
  -l app.kubernetes.io/name=catalog-api \
  -o wide --show-labels
~~~

To determine ownership relationships, inspect the Pod's `ownerReferences`:

~~~bash
kubectl get pod <pod-name> -n production -o yaml
~~~

Pods created by a ReplicaSet usually carry an owner reference pointing to that ReplicaSet. The ReplicaSet in turn has an owner reference pointing to the Deployment. The owner reference chain provides a reliable basis for tracing from a Pod back to its higher-level workload.

Labels help filter and group resources, yet are not always sufficient to prove ownership. A selector can match more Pods than intended if loosely designed. When tracing a specific Pod, check `ownerReferences` along with namespace and resource name.

### 4.4. Checking Actual Images and Container States

On a Pod, distinguish two groups of information:

- The Pod template or **spec.containers[].image** indicates the requested image.
- **status.containerStatuses[].imageID** indicates the image identifier the container runtime reports using.

Inspect detailed status:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl get pod <pod-name> -n production -o yaml
~~~

Check these fields:

- **spec.nodeName:** node running the Pod.
- **spec.containers[].image:** image reference in Pod spec.
- **status.containerStatuses[].image:** image reference reported by the runtime for the container.
- **status.containerStatuses[].imageID:** actual image identifier per the runtime.
- **status.containerStatuses[].ready:** whether the container is ready.
- **status.containerStatuses[].restartCount:** how many times the container has restarted.
- **status.containerStatuses[].state:** current state, such as running, waiting, or terminated.

If the Pod has init containers, also inspect **status.initContainerStatuses**. A Pod can be in the `Running` phase while a container is not yet Ready or an init container has not completed; therefore, inspect individual container states.

For multi-architecture images, the runtime's `imageID` may be the digest for the node's CPU architecture rather than the index digest in the manifest. Cross-check against registry metadata and node architecture, avoiding treating two different digest strings as definitive proof of the wrong image without checking resolution behavior.

## 5. End-to-End Release Tracing Workflow

Suppose a team releases **catalog-api 1.4.2** and wants to confirm all three replicas in the `production` namespace are running the exact approved build.

### Step 1: Lock Down the Release Source

From the pipeline or source control system, record:

- Repository and commit SHA.
- Build ID.
- Image repository, tag, and digest.
- Artifact scan or approval results per organizational policy.
- Deployment manifest or package produced from that commit.

Do not rely solely on an image tag as evidence if tags can be overwritten. Store the digest from the build output to compare in later steps.

### Step 2: Inspect the Rendered Manifest

If using Helm, render the exact chart, values, and chart version for the release. If using Kustomize, build the exact environment overlay. Store the rendered output alongside commit/build info in the pipeline.

Example with Helm:

~~~bash
helm template catalog-api ./chart \
  --namespace production \
  -f values-production.yaml > rendered.yaml
~~~

Example with Kustomize:

~~~bash
kubectl kustomize overlays/production > rendered.yaml
~~~

Compare the rendered manifest against the live object:

~~~bash
kubectl diff -f rendered.yaml
~~~

Diff helps detect discrepancies before applying. Differences do not necessarily indicate errors: the API server may add defaults, admission webhooks may mutate Pods, or another controller may manage certain fields. Understand the source of every difference.

### Step 3: Verify the Right Cluster and Live Deployment

~~~bash
kubectl config current-context
kubectl get deployment catalog-api -n production -o yaml
kubectl rollout status deployment/catalog-api -n production --timeout=120s
kubectl rollout history deployment/catalog-api -n production
~~~

Compare image, labels, annotations, and generation in the live Deployment against the rendered manifest. Then inspect **observedGeneration**, **updatedReplicas**, **readyReplicas**, and **availableReplicas**.

A successful rollout status shows that the Deployment met its rollout conditions at check time. It does not prove the code has no business logic bugs or that every replica runs the exact digest if the manifest uses a mutable tag.

### Step 4: Cross-Check ReplicaSet and Pods

~~~bash
kubectl get replicasets -n production \
  -l app.kubernetes.io/name=catalog-api -o wide

kubectl get pods -n production \
  -l app.kubernetes.io/name=catalog-api -o wide
~~~

Pick the target ReplicaSet by owner reference, revision, template, and provenance annotations. Confirm Pods are owned by that ReplicaSet. If Pods from an old ReplicaSet remain, investigate whether they persist because rollout is incomplete, the Deployment is paused, old Pods fail to terminate, or another issue occurred.

### Step 5: Compare imageID Against the Built Artifact

For each Pod serving traffic, check `image` and `imageID` for all main containers, sidecars, and init containers if present. Compare runtime digests against the digest or multi-architecture manifest provided by the registry.

If a Deployment specifies a tag and that tag has been moved, `imageID` may differ from an earlier deployment's image even though the image string in spec looks identical. This is why pinning digests or enforcing immutable tags via registry policy is essential.

### Step 6: Save Release Evidence

A release record may include:

| Field | Example |
|---|---|
| Environment | production |
| Cluster context | prod-cluster |
| Namespace | production |
| Workload | Deployment/catalog-api |
| Source revision | 7d4c9f1a |
| Build ID | build-1842 |
| Image digest | sha256:... |
| Deployment revision | 4 |
| Deployment generation | 12 |
| ReplicaSet | catalog-api-7d8c9f1a |
| Pod | Names of each Pod belonging to the ReplicaSet |
| Runtime imageID | Image ID reported by each container |
| Rollout result | Success or failure details |
| Verification time | Timestamp of verification |

These fields enable on-call engineers or incident responders to reconstruct the release path without guessing from Pod names.

## 6. Detecting Drift and Mismatch Scenarios

Drift is divergence between the state desired by the management system and the state existing on the cluster. Drift can arise from manual `kubectl` edits, a pipeline using wrong values, admission webhooks, other controllers, or GitOps auto-sync loops.

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Manifest in Git is new, yet live Deployment is still old | Pipeline has not applied, deployed to wrong cluster/namespace, or sync step has not run. | Verify commit, context, namespace, rendered manifest, and pipeline status. |
| Generation is greater than observedGeneration | Controller has not finished processing or status is not yet updated. | Inspect conditions, events, and controller status. |
| Deployment has new revision, yet Pods do not use new image | Rollout incomplete, new Pods failing, or new ReplicaSet not ready. | Check ReplicaSets, Pods, events, logs, and updated/ready replicas. |
| Old and new Pods coexist | Rolling update in progress or old Pods failed to terminate/be replaced. | Compare owner references, revisions, replica counts, and rollout status. |
| Spec has right tag, yet imageID differs from expected build | Tag was overwritten, node used cached image, or registry resolves tag to different content. | Check digest in registry and runtime `imageID`. |
| Manual edits revert after a few minutes | GitOps controller or another manager is reconciling back to declared source. | Check annotations/managedFields, sync status, and controller logs. |
| Pod has extra sidecars or config differing from rendered manifest | Admission webhook or policy mutated the Pod on creation. | Compare live Pod against Pod template and inspect admission configuration. |
| Helm revision differs from Deployment revision | These are two independent counters in two different systems. | Check Helm release history and Deployment rollout history separately. |

### 6.1. Do Not Confuse Running with the Right Version

Pod phase `Running` only indicates the Pod has been assigned to a node and at least one container is running or starting under the Pod status definition. It does not prove:

- The container is Ready.
- Every container in the Pod is healthy.
- The running image matches the approved build.
- The application handles business logic correctly.
- The Pod belongs to the latest ReplicaSet.

To confirm a rollout, check Deployment conditions, replica counters, Pod owner references, container readiness, and `imageID`.

### 6.2. Do Not Confuse resourceVersion with Release History

`resourceVersion` serves API concurrency and watches. It is not a human-readable configuration version number. To see which rollout revisions a Deployment created, inspect ReplicaSets and rollout history. To find the source commit, inspect pipeline-recorded provenance. To verify image content, check the digest.

### 6.3. Do Not Assume Deployment Revision Covers Every Change

Deployment revisions mainly track Pod template changes. Changing replica counts or certain metadata outside the template may not generate a new revision. Thus, revision is not a full snapshot of the Deployment object's entire history.

Additionally, if a ConfigMap or Secret is updated while the Pod template stays unchanged, existing Pods may continue running with previously loaded configuration or pick up changes depending on how they are mounted. Determine whether the application reads configuration via environment variables, volumes, or a custom reload mechanism; do not assume every config change triggers a new rollout.

## 7. Structuring Workflows for End-to-End Traceability from the Start

A verifiable release pipeline should produce and retain a consistent set of evidence:

1. **Build once, promote the same artifact:** build the image once, record its digest, and promote that exact digest across staging and production.
2. **Reproducible rendering:** retain chart version, values, overlays, tool versions, and rendered manifests.
3. **Attach provenance:** inject source revision, build ID, and image digest into annotations of both the workload and Pod template.
4. **Apply from one clear source of truth:** use a pipeline or GitOps controller to own deployments; minimize manual edits and log exceptions.
5. **Post-deployment verification:** verify Deployment generation is observed, rollout completes, Pods belong to the intended ReplicaSet, and runtime `imageID` matches the artifact.
6. **Preserve evidence:** record cluster, namespace, revision, digest, Pods, and verification timestamp.
7. **Retain history long enough:** configure revision history and store release metadata outside the cluster so investigations remain possible after old ReplicaSets are pruned.

When using GitOps, distinguish the tool's sync status from runtime state. An application may report `Synced` because live objects match tracked manifests, yet Pods may still not be Ready or the runtime image may not match the intended build if provenance and digests are unverified. Conversely, manually editing an object introduces drift and will be reconciled back by the GitOps controller.

When using Helm, record the chart version, release name, namespace, release revision, values, and rendered manifest. Do not substitute Helm revision for Deployment revision; correlate both via pipeline run or release metadata.

## 8. On-Call Traceability Checklist

When asked to confirm "which version is running in production?", check in order:

- [ ] Correct cluster context and namespace.
- [ ] Identified approved commit SHA and build ID.
- [ ] Obtained artifact image digest from registry.
- [ ] Obtained rendered manifest for the target environment.
- [ ] Live Deployment has expected image, labels, and provenance annotations.
- [ ] Generation observed by controller; Deployment conditions report no rollout errors.
- [ ] ReplicaSet revision and Pod template match the release.
- [ ] Each Pod's owner reference points to the expected ReplicaSet.
- [ ] All containers are in a healthy state and Ready.
- [ ] Runtime `imageID` cross-checked against artifact digest, accounting for multi-arch images.
- [ ] Verification evidence stored with timestamp, cluster, and namespace.

If any step mismatches, stop concluding at the last verified layer and investigate the next layer. For instance, confirming that the Deployment spec holds tag `1.4.2` only proves the API stores an image reference; inspect Pods and `imageID` before concluding containers actually run that artifact.

## 9. Self-Check Questions

1. How do Git commit, image tag, image digest, Helm release revision, and Deployment revision answer different questions?
2. Why are **metadata.generation** and **status.observedGeneration** useful when checking whether a controller has processed a new configuration?
3. Why can **metadata.resourceVersion** not be used as a release version number?
4. Starting from a running Pod, which relationships and fields must you check to trace back to the Deployment?
5. Why can the image string in a Pod spec look identical while the `imageID` differs across two runs?
6. Why must provenance annotations appear inside the Pod template when tracing a build source from a Pod?
7. In what ways can a rollout report completion yet still fail to prove business functionality works properly?

Version traceability means linking evidence across multiple layers, from declared source to runtime. Git shows where changes originated; pipelines and registries show which artifact was built; the Kubernetes API and Deployment revisions show which configuration was orchestrated; ReplicaSets and `ownerReferences` show which rollout created a Pod; `imageID` and container status show what the runtime actually executes. When every layer carries clear metadata and is verified together per release, teams can determine accurately what a cluster is running, detect divergence early, and shorten incident investigation times.
