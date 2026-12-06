# Defining the Deployment Unit and Immutable Artifact Identity

## 1. Why Must the Exact Artifact Be Identified Before Deployment?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary to choose how to deliver a new version to users based on downtime requirements, resources, and risk level. Every strategy relies on one foundational question: **which exact version is being deployed, and which version can be restored?**

A successful deploy command is not enough to prove the system is running the exact version that was tested. If a pipeline tests the image `catalog:1.4.2`, but that tag is overwritten with different content before production pulls the image, the operations team could release an artifact that was never verified. If rollback only stores the tag name `stable`, that tag may already point to new content and no longer represent the previous version.

Therefore, before choosing a deployment strategy, three things must be defined:

1. **Deployment unit:** the smallest component that can be released and operated as an independent unit.
2. **Artifact identity:** the identifier that pinpoints the exact content that was built and tested.
3. **Release record:** the information linking the artifact to source code, configuration, environment, deployment run, and rollback plan.

The goal is to ensure that the artifact tested is the exact same artifact promoted through staging and production; when a rollback is needed, the team can restore the exact content that was running previously. This makes traffic shifting, health checks, and release observation meaningful and unambiguous.

## 2. Distinguishing Source Code, Artifact, Configuration, and Release

These concepts are related, but they cannot be used interchangeably.

| Component | Meaning | Example |
|---|---|---|
| Source code | Content maintained and modified by the development team | Git repository, commit `a1b2c3d` |
| Artifact | Built, packaged output ready to be placed into a runtime environment | OCI container image, `.jar` package, function deployment file, VM image, frontend bundle |
| Deployment configuration | Settings that control how an artifact runs in a specific environment | Environment variables, ConfigMap, Secret, replica count, CPU/RAM limits, dependency service addresses |
| Deployment unit | Component released, scaled, monitored, and recovered under a defined lifecycle | The `catalog` service with its image, configuration, and Kubernetes resources |
| Release | A single event of putting an artifact together with its configuration and related changes into service | `catalog` version 1.4.2 deployed to production at 10:30 |

For example, a Kubernetes service can be packaged as a container image. A `Deployment` describes the desired state of the Pods, while a `Service` provides a stable access address. The image contains the program and required runtime components; manifests, ConfigMaps, and Secrets define how the program runs in each environment.

Production-specific configuration or sensitive secrets should not be baked into the image. The same image should be able to run in test, staging, and production environments using the corresponding configuration. Secrets must be managed using the platform's appropriate mechanism with restricted access.

### 2.1. Choosing Deployment Units Along Operational Boundaries

A good deployment unit has boundaries clear enough that the team can:

- Identify the running version and the responsible owner.
- Release or restore it without forcing unrelated components to redeploy.
- Measure its health, errors, latency, and resource usage independently.
- Identify API contracts, data schemas, and dependencies that must remain compatible while two versions coexist.
- Choose a strategy appropriate for the component's criticality and serving capabilities.

In a microservice architecture, a single service is typically an independent deployment unit if it has its own pipeline, configuration, monitoring, and release lifecycle. In a monolithic application, the entire application may be one unit. A static frontend, a queue-processing worker, or a function may also have its own release lifecycle.

Do not assume a single repository corresponds to a single deployment unit. A monorepo may produce multiple artifacts for multiple services; conversely, a single service may require an application image along with a configuration bundle or deployment chart. Base the boundary on actual release and operational boundaries.

### 2.2. An Artifact Does Not Include Everything in a Release

A release may consist of multiple components with different lifecycles:

| Component | Recommended Management Approach |
|---|---|
| Application image | Version and immutable digest |
| Helm chart or manifest | Versioned in Git or a registry; record the corresponding commit or digest |
| Environment configuration | Version-controlled, change-controlled, and free of plaintext secrets |
| Database migration | Ordered, traceable scripts with a compatibility plan |
| Feature flag | Per-environment values with an owner and change history |
| Secret | Stored in a secret manager or platform security mechanism, referenced by a controlled name/version |

Consequently, recording the image digest is necessary but not sufficient to reproduce an entire release. To restore a release, you must know the image, configuration version, applied migrations, and any related behavioral control changes.

## 3. Artifact Identity: Tags Can Change, Digests Identify Content

### 3.1. Tags Are Human-Readable Names, Not Immutable Identifiers

Container registries allow attaching tags to images, for example:

~~~text
registry.example.com/catalog:1.4.2
registry.example.com/catalog:staging
registry.example.com/catalog:latest
~~~

Tags are convenient for humans and pipelines, but registries usually allow a tag to be updated to point to a different image. If a pipeline pushes a new image to the `staging` tag, that tag may no longer point to the content the team tested the day before. `latest` is also just an ordinary tag, not a guarantee that it is the newest approved build.

Version-style tags like `1.4.2` make lookups easier, but they are only safe when the registry process genuinely prevents tag overwrites and the team controls push permissions. Do not infer immutability from naming conventions alone.

### 3.2. Digests Identify Content by Cryptographic Hash

For OCI images, the registry provides a digest, typically formatted as `sha256:<hex-string>`. Illustrative example:

~~~text
registry.example.com/catalog@sha256:0123456789abcdef... 
~~~

The string above only illustrates the format; when deploying, you must use the full digest returned by the registry. Referencing by digest binds to the identified content, so moving a tag to another image does not alter the old digest.

| Reference Style | Strengths | Risks or Limitations |
|---|---|---|
| `catalog:latest` | Short, convenient during experimentation | May point to different content on the next pull; hard to reproduce and roll back |
| `catalog:1.4.2` | Readable, easy to correlate with a release | Can still be overwritten if the registry does not lock tags |
| `catalog@sha256:...` | Identifies exact content; suitable for deployment and rollback | Hard for humans to read; requires storing the digest alongside metadata for traceability |

In environments requiring release control, store both the human-readable tag and the digest. The tag helps operators recognize the version; the digest serves as the deterministic deployment reference.

### 3.3. Multi-Architecture Images

An image may support multiple CPU architectures, such as `linux/amd64` and `linux/arm64`. In that case, the registry may store an OCI image index / manifest list pointing to platform-specific manifests. The digest recorded for the index may differ from the digest of the platform manifest that a node actually pulls.

Therefore, when verifying the running image on a multi-architecture cluster:

1. Record the digest of the image index published by the pipeline.
2. Identify the CPU architecture of the node running the Pod.
3. Inspect the image reference in the Pod spec and the `imageID` reported by the runtime.
4. Understand that `imageID` may display the platform manifest digest rather than the original index digest.

This difference does not automatically mean the wrong artifact is running. You must cross-check against the manifest structure and node architecture.

## 4. Building and Recording Traceable Artifacts

A reliable build process should link the artifact back to its source code and build environment. The minimum record for each artifact should include:

| Field | Purpose |
|---|---|
| Artifact name and digest | Pinpoint the exact content being released |
| Repository and commit | Trace back to the source code that produced the artifact |
| Pipeline run and build timestamp | Locate logs, results, and the user or system that triggered the build |
| Builder and dependency versions | Support investigating differences between builds |
| Base image and lockfile | Control critical build inputs |
| Test and security scan results | Provide evidence before approving a release |
| SBOM and provenance (if available) | List software components and describe the artifact's origin/build process |
| Signature and signer identity | Support verifying that the artifact came from a trusted pipeline |

A digest identifies content, but by itself it does not prove that the content is safe, vulnerability-free, or produced by a trusted pipeline. Signatures, provenance, SBOMs, tests, and verification policies provide complementary forms of evidence. The team must clearly define which evidence is mandatory before permitting deployment.

### 4.1. Example: Building and Pushing an Image

The example below uses Docker Buildx to build a multi-architecture image and push it to a registry:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  --tag registry.example.com/catalog:1.4.2 \
  .
~~~

After pushing, query the registry to retrieve the digest:

~~~bash
docker buildx imagetools inspect registry.example.com/catalog:1.4.2
~~~

Record the full digest in the build metadata or release record. Do not fabricate a digest from a tag name, and do not substitute a digest from a different build run. The CI/CD pipeline should pass the digest returned by the registry directly to the testing and deployment stages, rather than re-resolving the tag in each environment.

### 4.2. Build Once, Promote the Same Artifact

The workflow should look like this:

1. Build the artifact from an identified commit.
2. Push the artifact to the registry and retrieve its digest.
3. Test that exact artifact by its digest.
4. Approve the artifact and its associated evidence.
5. Promote the same digest through staging and then production.
6. Record the digest, configuration, approver, and post-deployment results.

Do not rebuild separately from the same commit for each environment and assume the resulting images are identical. Builders, dependencies, package download timing, or base images can change. If technical constraints force separate builds, you must establish equivalence evidence and clearly record which artifact passed each test stage.

## 5. Declaring Immutable Artifacts in Kubernetes

In Kubernetes, the `spec.template.spec.containers[].image` field of a Pod template specifies the image a container will use. To deploy exact content, use a digest-based image reference.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app.kubernetes.io/name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/version: "1.4.2"
      annotations:
        delivery.example.com/source-commit: "a1b2c3d"
        delivery.example.com/image-digest: "sha256:REPLACE_WITH_FULL_DIGEST"
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog@sha256:REPLACE_WITH_FULL_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
~~~

`REPLACE_WITH_FULL_DIGEST` is a placeholder and must be replaced with a valid full digest before applying the manifest. The example assumes the image exposes a `/readyz` endpoint on port 8080. The readiness probe ensures Kubernetes only routes eligible Pods to the appropriate Service endpoints; it does not verify the origin or security of the image.

`app.kubernetes.io/version` is a human-readable label for filtering and observing versions. The digest is placed in an annotation because the `:` character in a digest string is invalid in Kubernetes label value syntax. Annotations also help operators look up the artifact bound to a Pod template. Ensure version and commit values are populated from authentic pipeline metadata.

When an image is referenced by digest, the exact content is determined regardless of where any registry tag points. `IfNotPresent` allows nodes to reuse a cached image if it matches the digest; Kubernetes still requires the exact referenced content. Pull policies do not replace signature or artifact provenance verification.

### 5.1. Deploying and Verifying the Declared Image

Apply the manifest and wait for the rollout:

~~~bash
kubectl apply -f catalog-deployment.yaml
kubectl rollout status deployment/catalog
~~~

Inspect the image reference in the Pod template:

~~~bash
kubectl get deployment catalog \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="app")].image}{"\n"}'
~~~

Inspect the declared image and the image ID reported by the runtime on the Pods:

~~~bash
kubectl get pods -l app.kubernetes.io/name=catalog \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
~~~

The custom-columns command above illustrates the case where the application container is first in the list. If a Pod has sidecars or multiple containers, specify the correct container when inspecting. On multi-architecture clusters, interpret `imageID` according to the platform manifest type as explained earlier.

Do not simply glance at a tag in an admin UI and conclude that all Pods are running the same content. Inspect the Pod template, container statuses, and release metadata; when running multiple replicas, verify that all Ready Pods belong to the expected version.

## 6. How Immutable Artifacts Support Each Deployment Strategy

Artifact identity makes deployment strategies measurable and recoverable. Without identifying the old and new images, teams struggle to know which requests went to which version or what content they are rolling back to.

| Strategy | How Artifact Identity Is Used | Key Control Points |
|---|---|---|
| **Recreate** | Record old and new digests; update the Deployment to the new digest | There is downtime during replacement; rollback requires redeploying the old digest and waiting for Pods to become Ready |
| **Rolling Update** | Old and new Pods run two known digests during the transition period | Both versions may serve requests simultaneously; APIs, events, and schemas must be compatible |
| **Blue-Green** | Blue and green Deployments reference two distinct digests; Service switches its selector to the verified group | Keep the old group along with its digest and configuration long enough for rollback; verify live routing after cutover |
| **Canary** | Stable and canary use distinct digests; telemetry must be attributable to each version | Only increase weight when sample size is sufficient and metrics meet thresholds; on failure, drain traffic from the exact canary digest |

### 6.1. Rolling Update and Mixed-Version Runtime

During a Rolling Update, Kubernetes incrementally creates new Pods and terminates old Pods according to `maxSurge`, `maxUnavailable`, and readiness status. At some point, two digests coexist behind a single Service. Therefore, recording only the final digest is insufficient for investigating an error that occurs mid-rollout.

Attach version identifiers to logs, metrics, or traces to distinguish requests handled by old versus new Pods. Verify API, schema, cache, and message contract compatibility before starting. If a rollout stalls, identify which Pod is not Ready and its image digest before deciding whether to proceed or roll back.

### 6.2. Blue-Green and Canary

For Blue-Green, the blue and green groups should have clear identifying metadata. Before switching the Service, validate green with smoke tests and health checks; after switching, verify that the new backend is actually receiving requests. If errors are detected, route traffic back to the healthy blue group and monitor in-flight connections.

For Canary, attach version labels or attributes in telemetry to compare stable against canary. A 5% routing rule does not guarantee exactly 5% of requests in every short window; actual distribution depends on the controller, load-balancing algorithm, and connection characteristics. Evaluate sufficient request volume, observation duration, error rate, p95 latency, and business metrics before increasing traffic weight.

## 7. Rollback Must Point to a Known Artifact and Configuration

Effective rollback requires answering four questions:

1. **Which artifact to revert to?** Store the previous digest, reference tag, and corresponding release record.
2. **Which configuration to use?** Store the manifest version, Helm chart, ConfigMap, and parameters affecting behavior.
3. **Is the data compatible?** Identify applied migrations, newly written data, and any consumers using the new schema/API.
4. **Has recovery actually succeeded?** Verify Ready Pods, endpoints, successful requests, error rate, latency, and business metrics.

Example of updating a Deployment back to the previous image digest:

~~~bash
kubectl set image deployment/catalog \
  app=registry.example.com/catalog@sha256:REPLACE_WITH_OLD_FULL_DIGEST
kubectl rollout status deployment/catalog
~~~

Replace the placeholder with the old digest saved in the release record. You can use `kubectl rollout undo deployment/catalog` to revert to the previous revision if the rollout history is still valid; afterward, still inspect the image reference and actual cluster state. Do not rely on `previous`, `stable`, or `latest` tags without tag-locking and content-verification mechanisms.

Rolling back an image does not automatically undo database migrations, committed transactions, emitted messages, or external side effects. For schema changes, follow the **expand–migrate–contract** sequence:

1. **Expand:** add new structures in a way that allows the old version to continue reading and writing.
2. **Migrate:** migrate data in a controlled manner; if necessary, support compatible reads and writes while both versions run together.
3. **Cutover:** shift traffic and observe the new version.
4. **Contract:** remove old structures only after the rollback window has closed and you confirm no dependent consumers remain.

If the contract step has already removed data or structures needed by the old version, restoring the old digest may break the application. In that situation, a data recovery procedure or a pre-prepared forward-fix is required.

## 8. Hands-On Lab: Releasing the Same Digest Across Two Environments

The objective of this lab is to prove that staging and production use the exact same artifact, observe the serving version, and successfully revert to the previous digest. Perform this in a test namespace or cloud sandbox account.

### Step 1: Build and Record

- Select a specific commit of the demo `catalog` application.
- Build the image and push it to the registry with a human-readable version tag.
- Retrieve the full digest from the registry.
- Save the commit, pipeline run, digest, test results, and security scan results in the release record.

### Step 2: Test in Staging by Digest

- Deploy the image using a `repository@sha256:...` reference.
- Wait for readiness and run smoke tests.
- Send continuous requests; record the response version, error rate, and p95 latency.
- Read back the Pod spec and image ID to confirm the exact image was pulled.

### Step 3: Promote the Same Digest to Test Production

- Use the exact digest tested in staging.
- Change only necessary environment configuration; do not rebuild the image.
- Deploy using the assigned strategy: Recreate, Rolling Update, Blue-Green, or Canary.
- During deployment, monitor Ready Pod counts, version identifiers in responses/logs, and error request counts.

### Step 4: Inject a Controlled Failure and Roll Back

- Use a prepared test version containing a readiness failure or application error.
- Record the detection time, alert signals, and scope of affected requests.
- Halt the rollout or drain traffic according to the strategy being practiced.
- Restore the previous digest along with its compatible configuration.
- Confirm that endpoints resume serving, and error rate and latency return to acceptable levels.

### Step 5: Submit Evidence

| Evidence | Required Details |
|---|---|
| Release record | Commit, pipeline run, tag, digest, build timestamp, and check results |
| Staging and production | Digest deployed in each environment; explanation if any difference exists |
| Kubernetes state | Image reference, Ready Pods, image ID, and observed serving version |
| Release outcome | Timeline, failed requests, p95 latency, and traffic changes |
| Rollback outcome | Restored digest, corresponding configuration, and proof of service stability |
| Data assessment | Migrations, API/event contracts, and cross-version compatibility |

## 9. Pre-Release Authorization Checklist

- [ ] Deployment unit and responsible owner are defined.
- [ ] Artifact has a human-readable tag and a full digest from the registry.
- [ ] Pipeline records commit, build source, dependencies, and test results.
- [ ] Security evidence matching team policy is available (e.g., scan, SBOM, provenance, or signature).
- [ ] Staging and production use the exact same approved digest.
- [ ] Configuration and secrets are managed separately and traceable to the release.
- [ ] Labels or metadata exist to distinguish versions in logs, metrics, and traces.
- [ ] Health checks, capacity, and data compatibility have been verified.
- [ ] Previous release digest and configuration are saved for rollback.
- [ ] Stop criteria, decision maker, and recovery verification method are defined.

**Expected outcome:** learners can identify which unit is being deployed, which commit produced the artifact, which digest identifies its content, which configuration the environment is running, and which digest is required for rollback. Once these facts are clear, Recreate, Rolling Update, Blue-Green, and Canary can be compared and operated based on evidence rather than tag names or assumptions.
