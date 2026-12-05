# Keeping Deployment Configuration Traceable Back to Source Versions

When a Spring service fails after a deployment, the first question is usually: “Which source code is this Pod running, and which configuration did it load?”. An image tag like `latest`, a fixed ConfigMap name, or a note saying “deployed new version” is not enough to answer that question.

In the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module, traceability must cover application source code, manifests, ConfigMap/Secret sources, RBAC permissions, and actual Pod state. An application reporting Ready only indicates one operational condition; it does not prove that every input matches the intended release.

This lesson builds a concrete traceability chain for the `catalog` application: from source version to image, configuration, rendered manifest, and live running instances.

After this lesson, you will be able to:

- Distinguish Git commit, image digest, configuration revision, and Deployment revision.
- Place traceability metadata on the right objects and Pod template.
- Maintain versioned configuration and explicitly identify the ConfigMap name Spring will read.
- Store inputs, rendered outputs, and deployment evidence as a release record.
- Detect drift, handle dynamic updates, and define rollback scope.

## 1. Traceability requires a linked chain, not just a version label

Suppose the deployment team records:

```text
Application: catalog
Version: 1.4.2
Status: Ready
```

This information still leaves unanswered:

- Which commit was `1.4.2` built from?
- Are all Pods running the exact same image contents?
- Which branch or commit did the applied manifests come from?
- Which environment overlay was used?
- Was the ConfigMap edited after the Pod started?
- Did an external Secret or out-of-cluster setting change independently?
- Was there a direct hotfix via `kubectl edit` or another controller?

The target model to aim for:

```mermaid
flowchart TD
    A[Application source commit] --> I[Image with deterministic digest]
    M[Deployment source commit] --> R[Render with recorded tool and inputs]
    C[Configuration version] --> R
    I --> R
    R --> B[Manifest artifact stored and hashed]
    B --> D[Deployment and resources on cluster]
    D --> P[Live running Pods]
    P --> E[Evidence of image, loaded config, and health]
    B --> H[Release record]
    E --> H
```

A release ID, such as `rel-20261124-01`, serves as the key linking these pieces of evidence. It does not replace the identifiers of each layer.

## 2. Do not confuse different kinds of revisions

| Identifier | What does it identify? | Cannot substitute for |
| --- | --- | --- |
| Application source commit | Source snapshot used for building | Built image contents |
| Image digest | Referenced image or image index contents | Configuration external to the image |
| Deployment source commit | Manifest/template/overlay snapshot in the repository | CI parameters outside the repository |
| Configuration revision | A configuration snapshot identified by the owning team | Kubernetes `resourceVersion` |
| Manifest artifact hash | Packaged file contents ready to deploy | Proof that every object applied successfully |
| Deployment revision | Pod template history inside the Deployment | Git commit or whole-system version |
| Pod UID | One specific Pod incarnation | Stable application identity |
| Release ID | Record correlation key for one release | Independent evidence of each input |

Kubernetes `resourceVersion` serves API object concurrency control. Do not interpret it as a Git SHA or a business version portable across clusters.

Deployment revisions are created on Pod template changes, not on every ConfigMap, Service, or RBAC change. Revision history also has a retention limit. See [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 3. Keep deployment sources clear enough to rebuild the output

### 3.1. Identify repositories and source paths

If application code and manifests live in two separate repositories, record both:

```text
app-source:
  repository: catalog
  revision: application source commit

deployment-source:
  repository: platform-config
  revision: deployment config commit
  path: apps/catalog/overlays/lab
```

If in the same repository, they can share the same commit while still requiring both the build path and render path.

An illustrative layout:

```text
apps/catalog/
├── base/
│   ├── deployment.yaml
│   ├── service.yaml
│   └── access.yaml
└── overlays/
    ├── lab/
    │   ├── kustomization.yaml
    │   └── config.yaml
    └── production/
        ├── kustomization.yaml
        └── config.yaml
```

Directory layout organizes sources; traceability also depends on locking the exact commit, overlay, and parameters.

### 3.2. Record full commit SHAs and source state

The following illustrative commands run in the checked-out configuration repository:

```powershell
git rev-parse --verify HEAD
git status --porcelain
kubectl version --client -o yaml
```

The full commit SHA is the primary identifier. Branches and tags may also be recorded for lookup convenience, but never use a branch name in place of the render's commit.

If sources contain uncommitted changes or unmanaged input files, recording only `HEAD` inadequately describes the inputs. Pipelines should reject ambiguous inputs or capture an additional snapshot via a defined process.

Also record inputs that can affect output:

- Version of kubectl/Kustomize or rendering tool in use.
- Overlay and environment parameters.
- Supplied image digest.
- Values files, patches, or CI parameters actually participating in rendering.
- Render dependency versions, remote bases, or charts if any.
- References to external configuration sources.

Locking the main repository commit while still referencing a remote base on a moving branch leaves an unpinned input.

### 3.3. Avoid the “commit containing its own SHA” cycle

Do not require a file inside a commit to contain the final SHA of that very commit. Modifying a file to insert the SHA creates a new commit with a different identifier.

A clean workflow is:

1. Check out the locked source commit.
2. Render from that snapshot.
3. CI injects commit metadata into the **output artifact**.
4. Store the artifact and release record outside the source snapshot being identified.

The source commit and the metadata-enriched artifact are two distinct objects linked by the release record.

## 4. Keep images traceable to build sources

Manifests should reference images by digest when exact content identification is needed:

```yaml
containers:
  - name: app
    image: registry.example.com/training/catalog@sha256:1111111111111111111111111111111111111111111111111111111111111111
```

The registry and digest in this lesson are illustrative data. Replace them with real addresses and digests returned by the build/push pipeline; an all-`1` string does not represent a supplied image.

Even a meaningful tag like `1.4.2` can be overwritten if the registry permits it. `imagePullPolicy: Always` controls pull behavior; it does not turn a tag into an immutable content identifier. See [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/).

On the build side, link the image digest to:

- Application source repository and commit.
- Build ID or CI job URL.
- Build inputs needed to explain the output.
- Checks and test results from that build.

You can use OCI metadata such as `org.opencontainers.image.source` and `org.opencontainers.image.revision` per [OCI Image Specification — Annotations](https://github.com/opencontainers/image-spec/blob/main/annotations.md).

OCI fields and Pod annotations are pipeline- or user-supplied information. Cross-check them against actual build artifacts; having a Git SHA string in metadata does not by itself prove the image was built from that SHA.

## 5. Configuration outside the image must also be identified

### 5.1. Create versioned ConfigMaps

Example configuration revision `cfg0024`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-cfg0024
  namespace: spring-cloud-lab
  labels:
    app.kubernetes.io/name: catalog
  annotations:
    platform.example.com/config-revision: cfg0024
immutable: true
data:
  catalog.config-revision: cfg0024
  catalog.message: "Message for configuration cfg0024"
```

When contents change, create a new ConfigMap, such as `catalog-config-cfg0025`, then update the reference in the Pod template. Retain the old version for the required rollback window.

`immutable: true` prevents editing `data` and `binaryData` of the existing object. It does not prevent someone with sufficient permissions from deleting and recreating an object with the same name. Thus, non-reuse naming conventions, access control, and content evidence must still be maintained consistently. See [Kubernetes — Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

`catalog.config-revision` in `data` is a marker for the application to report which revision it loaded. It helps detect drift, though it is not a cryptographic hash proving the entire configuration payload.

### 5.2. Spring Cloud Kubernetes must read the exact versioned name

An application reading ConfigMaps via the API must point explicitly to the newly created name:

```yaml
env:
  - name: SPRING_APPLICATION_NAME
    value: catalog
  - name: SPRING_CONFIG_IMPORT
    value: "kubernetes:"
  - name: SPRING_CLOUD_KUBERNETES_CONFIG_NAME
    value: catalog-config-cfg0024
```

Do not rename the Kubernetes object while leaving the client reading the default name `catalog`. Source name selection is described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

The example assumes only this ConfigMap supplies the verified business properties. When using multiple `sources`, profile-specific ConfigMaps, Config Server, or other sources, record every source and precedence order.

Environment variables, system properties, or command-line arguments can override values from imported sources. Having the right ConfigMap name alone is not enough to conclude that is the final value used by the application. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

### 5.3. Do not confuse name hashing with the client automatically finding the source

Kustomize `configMapGenerator` can append a hash to names and update recognized Kubernetes references. This behavior is described in [Declarative Management Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

However, a string `value` in `SPRING_CLOUD_KUBERNETES_CONFIG_NAME` is not inherently a ConfigMap reference that every transformer automatically rewrites. When the application reads via the API, inspect the rendered manifest to ensure:

- The actual generated ConfigMap name is known.
- The client's configuration value points to that exact name.
- Namespaces and extra sources do not alter the selection.
- The pipeline did not accidentally disable hashing or reuse a name just to keep an old reference working.

This lesson uses explicit versioned names to make links clear; it does not require selecting a specific generator mechanism.

## 6. Putting traceability info into the Pod template

The following Deployment snippet is an example of **rendered output enriched with release metadata**. Two commits are clearly distinguished: application code commit and deployment source commit.

Pre-deployment assumptions:

- The `spring-cloud-lab` namespace already exists.
- The `catalog` ServiceAccount and RBAC allowing ConfigMap reads per the client's actual mechanism are prepared.
- The image includes a compatible Spring Cloud Kubernetes Config starter, web server, Actuator, and the verification logic from section 7.
- The image uses port `8080`, and default probe paths are accessible.
- Discovery, library-based Secret reads, and Kubernetes Pod Health Contributor are not used in this example.
- The versioned ConfigMap has been created before the workload.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: spring-cloud-lab
  annotations:
    platform.example.com/release-id: rel-20261124-01
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
      app.kubernetes.io/instance: catalog-lab
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/instance: catalog-lab
        app.kubernetes.io/version: "1.4.2"
        platform.example.com/release-id: rel-20261124-01
      annotations:
        platform.example.com/release-id: rel-20261124-01
        platform.example.com/app-revision: c4e9b2176d8a0f3b5c7e9d1a2b4c6d8e0f123456
        platform.example.com/manifests-revision: 8f2c4a6e0d1b3f597a9c2e4d6b8f0a1c3e5d7b90
        platform.example.com/config-revision: cfg0024
    spec:
      serviceAccountName: catalog
      containers:
        - name: app
          image: registry.example.com/training/catalog@sha256:1111111111111111111111111111111111111111111111111111111111111111
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_APPLICATION_NAME
              value: catalog
            - name: SPRING_CONFIG_IMPORT
              value: "kubernetes:"
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_NAME
              value: catalog-config-cfg0024
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_FAIL_FAST
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
              value: "false"
            - name: MANAGEMENT_HEALTH_KUBERNETES_ENABLED
              value: "false"
            - name: SERVER_PORT
              value: "8080"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
              value: health
            - name: RELEASE_ID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['platform.example.com/release-id']
            - name: EXPECTED_CONFIG_REVISION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['platform.example.com/config-revision']
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
```

Resources and probe parameters must be verified against the workload. RBAC depends on the client and ConfigMap read mode; do not grant config write permissions to the application just to support traceability.

Metadata choices:

- Release ID in labels helps find Pods belonging to a release.
- Full commit SHAs and explanatory details go in annotations.
- The selector uses only stable labels, not release IDs or versions that change on every release.
- Metadata that must appear on Pods goes in `spec.template.metadata`. Annotations placed only on `Deployment.metadata` do not propagate to Pods.

Annotations can carry traceability data, yet Kubernetes does not check whether a Git commit exists or matches the image. See [Kubernetes — Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/).

## 7. Confirming loaded configuration at the application layer

The manifest says the application “should read cfg0024”. We need proof that the application actually loaded that revision.

An illustrative startup check:

```java
package com.example.catalog;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class ReleaseConfigurationVerifier implements ApplicationRunner {

    private static final Logger log =
        LoggerFactory.getLogger(ReleaseConfigurationVerifier.class);

    private final Environment environment;

    public ReleaseConfigurationVerifier(Environment environment) {
        this.environment = environment;
    }

    @Override
    public void run(ApplicationArguments args) {
        String expected =
            environment.getRequiredProperty("EXPECTED_CONFIG_REVISION");
        String loaded =
            environment.getRequiredProperty("catalog.config-revision");
        String releaseId =
            environment.getRequiredProperty("RELEASE_ID");

        if (!expected.equals(loaded)) {
            throw new IllegalStateException(
                "Loaded configuration revision differs from release expectation"
            );
        }

        log.info("releaseId={} loadedConfigRevision={}", releaseId, loaded);
    }
}
```

The marker is verified before completing normal startup. Do not add fallback values that make both sides match even if the ConfigMap was never read.

This check has limits: if the marker is mistyped along with content or overridden by another source, it does not catch every discrepancy automatically. Keep the marker consistent with managed configuration artifacts and run appropriate business checks.

You can combine Actuator's build information or Git information if the image generated the corresponding metadata files. Do not assume Actuator automatically infers the Git commit simply because the application runs inside a cluster. See [Spring Boot — Git Commit and Build Information](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

Log only non-sensitive identifiers needed for correlation. Never dump the entire environment, ConfigMap, or Secret to prove configuration.

## 8. Storing the release record alongside the rendered artifact

A release record should link the following items:

```yaml
releaseId: rel-20261124-01
application: catalog
environment: lab

appSource:
  repository: https://git.example.com/team/catalog.git
  revision: c4e9b2176d8a0f3b5c7e9d1a2b4c6d8e0f123456

deploymentSource:
  repository: https://git.example.com/platform/platform-config.git
  revision: 8f2c4a6e0d1b3f597a9c2e4d6b8f0a1c3e5d7b90
  path: apps/catalog/overlays/lab

image:
  reference: registry.example.com/training/catalog
  digest: sha256:1111111111111111111111111111111111111111111111111111111111111111

configuration:
  revision: cfg0024
  configMapName: catalog-config-cfg0024
  namespace: spring-cloud-lab

render:
  artifact: rendered.yaml
  sha256: "REPLACE_WITH_ACTUAL_ARTIFACT_SHA256"
  toolVersionsArtifact: tool-versions.txt

deployment:
  targetCluster: training-cluster
  namespace: spring-cloud-lab
  workload: deployment/catalog
  executionId: "REPLACE_WITH_ACTUAL_PIPELINE_EXECUTION"
  result: "REPLACE_WITH_OBSERVED_RESULT"
```

This is a **record format proposed by the lesson**, not a Kubernetes resource to pass to `kubectl apply`. Illustrative repositories, cluster, and identifiers must be replaced with data from your practice run.

After deployment, append or link to evidence:

- Start/end timestamps and the person or system executing.
- Apply, rollout, and business verification outcomes.
- Pod UID, observed image/imageID, and loaded configuration revision.
- Deviations introduced by admission or other controllers.
- Related deployment failures, rollbacks, or hotfixes.

Separate “expected” data from “observed” data. A pipeline job starting a deployment does not mean the release succeeded.

### 8.1. Hashing the exact artifact to be deployed

A rendered file must be frozen before hashing and deploying:

```powershell
$artifactPath = (Resolve-Path -LiteralPath .\release\rendered.yaml).Path
$artifactHash = (Get-FileHash -LiteralPath $artifactPath -Algorithm SHA256).Hash.ToLowerInvariant()

$artifactHash
```

After this step, if file contents change, regenerate the hash and update the record. Consistent encoding, newline conventions, and renderer versions help explain byte-level differences.

Do not embed the hash of the whole artifact inside the artifact itself and re-compute the same hash without an explicit exclusion rule. The simple approach in this lesson stores the hash in the external release record.

Hashing checks whether file contents match the stored copy. To trust the hash source, link the record to the pipeline run and trusted artifact storage; do not treat a manually typed value as independent proof.

## 9. Render and deploy workflow with clear checkpoints

A practice workflow can include:

1. Lock the application source commit and the image digest built from it.
2. Lock the deployment source commit, overlay, and additional inputs.
3. Create or select the versioned ConfigMap, keeping external-to-image sources identified.
4. Render manifests; inject release metadata into the exact Pod template.
5. Inspect the final output, save the artifact, and compute its hash.
6. Apply that exact saved artifact.
7. Read cluster state and application data; record results in the release record.

With Kustomize, you can inspect output from checked-out sources via:

```powershell
kubectl kustomize .\apps\catalog\overlays\lab
```

This command renders from current input configuration; it does not invent Git SHAs, build IDs, or release records. If CI has a post-render step injecting metadata, that step's output is the final artifact that must be stored and hashed.

### 9.1. Re-verifying the hash before applying

The commands below assume the namespace and required ServiceAccount/RBAC are ready, and `release/rendered.yaml` is the frozen bundle containing the release resources.

```powershell
$artifactPath = (Resolve-Path -LiteralPath .\release\rendered.yaml).Path
$expectedHash = "REPLACE_WITH_HASH_FROM_RELEASE_RECORD"
$actualHash = (Get-FileHash -LiteralPath $artifactPath -Algorithm SHA256).Hash.ToLowerInvariant()

if ($actualHash -ne $expectedHash.ToLowerInvariant()) {
    throw "Artifact hash does not match the release record"
}

kubectl config current-context

kubectl apply --dry-run=server -f $artifactPath
if ($LASTEXITCODE -ne 0) {
    throw "Server dry-run failed"
}

kubectl diff -f $artifactPath
if ($LASTEXITCODE -gt 1) {
    throw "Unable to compare the release artifact with the cluster"
}

kubectl apply -f $artifactPath
if ($LASTEXITCODE -ne 0) {
    throw "Applying the release artifact failed"
}

kubectl rollout status deployment/catalog -n spring-cloud-lab --timeout=300s
if ($LASTEXITCODE -ne 0) {
    throw "Rollout did not complete within the observation window"
}
```

Fill in the real hash before running; the placeholder intentionally blocks the workflow from proceeding. Confirm the context and namespace match the target environment before write operations.

`kubectl diff` returns `0` when no differences exist, `1` when differences exist, and greater than `1` on error. Having differences is not by itself a deployment error. See [kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/).

Do not re-render from newer sources right before applying while keeping the old artifact's release record. If using `kubectl apply -k` in another workflow, ensure inputs are genuinely identical to the saved render.

### 9.2. A multi-resource bundle is not an atomic transaction

An apply may create the ConfigMap yet fail to update the Deployment. If a later step fails, record precisely which parts changed and which did not.

Do not mark the entire release successful merely because one resource was created or the first command returned success. Do not immediately delete old ConfigMaps before knowing whether any Pods or rollback plans still reference them.

## 10. Tracing backward from a Pod to the release record

### 10.1. Finding the exact Pod of a release

```powershell
kubectl get pods -n spring-cloud-lab -l "app.kubernetes.io/name=catalog,platform.example.com/release-id=rel-20261124-01" --show-labels
kubectl get deployment catalog -n spring-cloud-lab -o yaml
kubectl rollout history deployment/catalog -n spring-cloud-lab
```

During a rollout, Pods from old and new releases may coexist. Do not sample an arbitrary Pod and attribute its data to the entire Deployment.

Select a specific Pod to inspect:

```powershell
$podName = "catalog-replace-with-actual-pod-name"
$pod = kubectl get pod $podName -n spring-cloud-lab -o json | ConvertFrom-Json

$pod.metadata.uid
$pod.metadata.annotations.'platform.example.com/release-id'
$pod.metadata.annotations.'platform.example.com/app-revision'
$pod.metadata.annotations.'platform.example.com/manifests-revision'
$pod.metadata.annotations.'platform.example.com/config-revision'

$appSpec = $pod.spec.containers | Where-Object { $_.name -eq 'app' }
$appStatus = $pod.status.containerStatuses | Where-Object { $_.name -eq 'app' }

$appSpec.image
$appStatus.imageID
$appStatus.ready
$appStatus.restartCount
```

Compare:

| Observed data | Evidence to cross-check |
| --- | --- |
| Release ID | Release record |
| App revision | Build record and image source |
| Manifests revision | Rendered source snapshot |
| `spec.containers[].image` | Image reference in the artifact |
| `status.containerStatuses[].imageID` | Runtime/registry image info |
| ConfigMap name in env | Client config in the artifact |
| Application's loaded config marker | Expected config version and config artifact |

The `imageID` format depends on the runtime. With multi-architecture images, understand the relationship between image index and platform-specific image; do not assume every digest string observed across layers must look identical.

### 10.2. Reading the ConfigMap and confirming the application

In the example, the ConfigMap holds non-sensitive data:

```powershell
kubectl get configmap catalog-config-cfg0024 -n spring-cloud-lab -o yaml
kubectl logs $podName -n spring-cloud-lab -c app
```

Compare `immutable`, data, name, and namespace against the release's configuration snapshot. You may also record UID/resourceVersion to identify the observed object, though never use them in place of source identifiers.

Logs from `ReleaseConfigurationVerifier` must show the corresponding release and loadedConfigRevision. Combine with readiness and business checks to confirm the application operates properly within the test scope.

Never save raw `kubectl get deployment -o yaml` output back into source control as a replacement for managed manifests. Runtime output contains status, UIDs, managed fields, and values added by the API/admission controllers. It is useful as state evidence, yet distinct from deliberate deployment sources.

## 11. Managing drift and out-of-pipeline changes

Drift occurs when live running state diverges from the source or artifact considered desired. Examples:

- Changing the image with `kubectl set image` without updating sources.
- Editing a same-named ConfigMap without creating a new configuration revision.
- Modifying RBAC directly to fix a `403` without recording the change.
- Another controller mutating the Pod spec or image.
- A Secret rotating while the release record does not track that provider version.

When discrepancy is detected:

1. Collect evidence for the exact workload, release, and timestamp.
2. Identify who or which system owns the diverging field.
3. Distinguish intentional controller mutations from out-of-band manual changes.
4. Port valid hotfixes back to source and cut a new version/record, or restore desired state via the active management workflow.
5. Record the time window during which runtime state did not match source.

If a GitOps controller is present, go through its management mechanism. Parallel manual applies may be overwritten by the controller or leave two actors fighting over the same field.

`managedFields` and audit logs can aid investigation, yet do not automatically establish a complete link back to a Git commit. Annotations holding commit SHAs can also be hand-edited; always trace back to the release record and artifacts.

## 12. Configuration Watcher changes configuration within a Pod's lifetime

With immutable ConfigMaps and rollouts, each Pod is created with an explicit configuration reference. That is a straightforward model to trace.

If you choose Configuration Watcher and dynamic configuration refresh, a Pod can keep its UID and image while its configuration state changes. In that case, reading the `config-revision` annotation from Pod creation time alone is insufficient.

For each dynamic update, record:

- Configuration source, applied version, and timestamp.
- Target Pods/instances.
- Refresh outcome and any errors.
- Configuration revision confirmed active by the application.
- Origin of the change in the configuration management system.

Do not edit an annotation to “claim it refreshed” before having evidence the application applied it successfully. Declared metadata and effective state must be kept distinct.

Configuration Watcher has its own watch and refresh-triggering mechanism, described in [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html). Choose dynamic updates when required by functionality, while designing matching observability and configuration history.

For Secrets, record non-sensitive references or versions from the secrets management system. Never put Secret values into Git, annotations, or release reports; nor should you assume a public checksum of sensitive data is a safe way to record it.

## 13. Rollback must restore a compatible input set

A release can be described as a tuple:

```text
R = (
  image digest,
  manifest artifact,
  configuration references,
  required secret/provider versions,
  external compatibility conditions
)
```

`kubectl rollout undo` only reverts the Pod template in Deployment history. It does not automatically restore modified ConfigMaps, rotated Secrets, independently altered RBAC, or database migrations.

Example rollback executable while revision history is retained:

```powershell
kubectl rollout history deployment/catalog -n spring-cloud-lab
kubectl rollout undo deployment/catalog -n spring-cloud-lab --to-revision=2
kubectl rollout status deployment/catalog -n spring-cloud-lab --timeout=300s
```

Before running, confirm which release revision `2` corresponds to and whether its references are still valid. Do not treat revision numbers as standalone source identifiers.

To keep rollbacks verifiable:

- Keep old image digests accessible.
- Retain old versioned ConfigMaps for the required window.
- Retain artifacts and release records of prior releases.
- Verify compatibility with current Secrets, dependent services, and data.
- Record the rollback as a new deployment action with observed outcomes.

A checksum annotation on the Pod template can help trigger rollouts when config changes, yet it does not preserve contents of an overwritten mutable ConfigMap. Checksums do not replace snapshots or versioned config references.

## 14. Practice lab and completion criteria

In a test environment:

1. Prepare an image and two immutable config versions `cfg0024` and `cfg0025` with distinct markers.
2. Create release A pointing to the image digest and `catalog-config-cfg0024`; save sources, artifact, and hash.
3. Deploy A, then trace backward from the Pod to commits, image, and loaded configuration.
4. Create release B switching config to `catalog-config-cfg0025`, updating metadata and saving a separate artifact.
5. Observe the window where Pods A and B coexist; inspect each Pod by release ID.
6. Execute the rollback workflow to input set A, then re-verify image and configuration marker.
7. Explain which data is declarative, which is runtime evidence, and what rollback does not restore.

The lab meets its goal when someone else can use the release record to answer:

- Which release does this specific Pod belong to?
- Which application source commit is its image linked to?
- Which sources and inputs rendered the applied manifest?
- Do existing artifacts match the deployed contents by hash?
- Which configuration revision did the application confirm loading?
- Were there any out-of-source edits or dynamic updates afterward?
- Within what compatibility bounds can you revert to a known input set?

Traceability comes from keeping these links consistent across releases, operations, configuration updates, and rollbacks.
