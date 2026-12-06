# Using Versioned Images and Configurations for Updates

## Why Pin Versions During Deployment?

A deployment can only be repeatable and reliably recoverable when operators know the exact application code and configuration used. If a Deployment references an image using a tag that can be overwritten, or if a Pod reads a ConfigMap that always has the same name while its contents change over time, two deployments of the same manifest can run two different sets of contents.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, an application update is a controlled change to the Pod template. Kubernetes creates a new ReplicaSet when the template changes, then orchestrates the rollout according to the Deployment strategy. For a rollout to be traceable and rollback to be reliable, you must pin the exact versions of the image, ConfigMap, Secret, and deployment parameters that the Pod actually uses.

A release can be described by the following components:

- **Image reference:** the repository together with a tag or digest identifying the image.
- **Configuration revision:** the name or version of the ConfigMap, Secret, and external configuration.
- **Pod template revision:** the Pod template stored in the Deployment and ReplicaSet.
- **Release metadata:** the build ID, commit, release timestamp, and traceability information containing no secrets.

An important principle is that each release must reference deterministic inputs. When a rollback is needed, the system can revert to the previously used image and configuration, provided those older versioned resources still exist.

## 1. Image Tags and Image Digests

Kubernetes identifies an image by its repository name along with a tag or digest. These two referencing methods offer different levels of determinism.

| Referencing Method | Example | Characteristics |
|---|---|---|
| Generic tag | registry.example.com/catalog:latest | The tag can be moved to point to different image contents |
| Version tag | registry.example.com/catalog:2.4.1 | Easy to read and trace, though the registry may still allow overwriting the tag |
| Build tag | registry.example.com/catalog:build-1842 | Useful for correlating with a pipeline, yet still depends on the registry's immutability policy |
| Digest | registry.example.com/catalog@sha256:... | Identifies the image contents by digest; independent of mutable tags |

Tags help humans recognize versions, but they are not immutable by default. If a registry allows pushing a different image to the same tag, Pods created at different times can receive different contents. This makes environment reproduction, incident investigation, and rollback difficult.

A digest is the cryptographic hash of the referenced image manifest contents. When using a digest, kubelet requests the exact contents corresponding to that digest. For multi-architecture images, a digest can point to an image index/manifest list; the runtime selects the manifest matching the node's architecture. Therefore, the same index digest can lead to different layers per architecture while still belonging to the same identified content set.

Example of referencing an image by digest:

~~~yaml
containers:
  - name: catalog
    image: registry.example.com/store/catalog@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The digest in the example is a placeholder illustrating the format; it must be replaced with the actual digest provided by the registry or pipeline. Do not fabricate a digest or pick an arbitrary string as a substitute.

### When Should You Use a Tag vs. a Digest?

- Use a version tag to display a human-readable release in documentation, dashboards, or metadata.
- Use a digest in the Pod template to lock down the exact image contents.
- Record the relationship between the release tag, digest, commit, and build in release metadata.
- Enable registry policies that prevent overwriting release tags if organizational workflows require immutable tags.
- Verify that the image has been scanned and signed according to the supply chain process before deployment.

Do not use the `latest` tag for production workloads if the requirement is exact release reproducibility. The `latest` tag can be updated without changing the Pod template, so the Deployment will not necessarily create a new rollout.

## 2. imagePullPolicy and How Kubelet Pulls Images

The `imagePullPolicy` field specifies when kubelet instructs the runtime to pull an image:

| Value | Behavior |
|---|---|
| Always | Kubelet instructs the runtime to check the image with the registry on every container startup; if the image is already present for the matching digest, previously downloaded layers can be reused |
| IfNotPresent | Pulls the image only when it is not already present on the node |
| Never | Does not pull the image; requires the image to already exist on the node, otherwise the container cannot start |

Kubernetes sets a default value based on the image reference at the time the object is created. Typically, the `latest` tag or an omitted tag defaults to `Always`; any tag other than `latest` defaults to `IfNotPresent`; digest references typically default to `IfNotPresent`. A value defaulted into the Pod spec does not automatically change just because a user later edits the tag.

For images pinned by digest, `IfNotPresent` is usually appropriate because the contents do not change for a given digest. `Always` can still be used if the organization wants to verify against the registry on every startup, though it does not make an immutable digest any more deterministic.

Do not confuse `Always` with re-downloading every layer every time. The runtime can reuse cached layers, while still resolving/checking the reference with the registry per policy.

## 3. Versioned ConfigMaps and Secrets

The image is only part of a release. The same image can behave differently if configuration changes. If a Pod references a ConfigMap with a fixed name and the ConfigMap contents are edited in place, new Pods can receive the new configuration while an older ReplicaSet still references the same name.

So that each release has a deterministic configuration, you can create new ConfigMaps and Secrets per version or release identifier:

- catalog-config-v2-4-1
- catalog-db-v7
- catalog-tls-2026-12

Versioned names should be easy to trace and contain no sensitive data. You can use a release ID or a checksum of non-secret configuration. Do not put secret values, hashes easily guessed from secrets, or credential contents into names, labels, or annotations.

### Immutable ConfigMaps

A ConfigMap can set `immutable: true` to prevent data modification after creation:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v2-4-1
  namespace: store
immutable: true
data:
  APP_ENV: production
  LOG_LEVEL: info
  CACHE_PROFILE: balanced
  app.yaml: |
    request:
      timeoutSeconds: 5
    cache:
      warmupMode: critical-set
~~~

When configuration changes are needed, create a new ConfigMap with a new versioned name and update the Pod template to reference the new name. You cannot change `immutable` back to `false` or update the `data` of an already immutable object. Retain old ConfigMaps for as long as rollback capability is still required.

### Versioned Secrets

Credentials can also be managed by version or revision, but actual values must be supplied through a secret manager or secure pipeline:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db-v7
  namespace: store
type: Opaque
stringData:
  username: <injected-at-deploy-time>
  password: <injected-at-deploy-time>
~~~

The placeholders in the example are not usable credentials. Do not commit Secrets with real values to Git. If using External Secrets Operator or Secrets Store CSI Driver, clearly determine which version from the provider the workload references and the update/rotation mechanism of that integration.

## 4. Does Changing a ConfigMap Automatically Trigger a Rollout?

Modifying the contents of a ConfigMap or Secret does not change the Deployment's Pod template. Therefore, the Deployment controller does not automatically create a new ReplicaSet solely because the contents of a referenced object changed.

How a Pod receives configuration also differs:

| Configuration Delivery Method | Behavior When ConfigMap/Secret Changes |
|---|---|
| Environment variable | Values in the environment of a running container do not update automatically; a new Pod must be created to pick up new values |
| Standard volume mount | Kubelet can update projected volume contents after a synchronization delay; the application must re-read the file or support reload |
| Volume mount via subPath | Does not receive automatic updates from ConfigMap/Secret changes |
| New versioned ConfigMap/Secret name | The Pod template is updated to reference the new name, creating a new revision and triggering a rollout |

For configuration critical to application behavior, using versioned object names generally ensures each ReplicaSet references a deterministic configuration set. This approach also makes rollback clearer.

### Checksum Annotations for Non-Secret Configuration

Another option is to compute a checksum of non-secret configuration contents and place that checksum in a Pod template annotation. When the contents change, the checksum changes and the Deployment creates a new revision:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256-<computed-config-checksum>"
~~~

The checksum must be computed by the pipeline or rendering tool from the actual configuration contents. Because the annotation resides in the Pod template, changing it triggers a rollout. Do not place ConfigMap contents directly in annotations because metadata may have broader read permissions.

For Secrets, do not place a direct hash of a password or low-entropy token into an annotation. That hash value could be used for offline password-guessing checks. Use a version ID from a secret manager, a random revision ID, or a key-managed HMAC mechanism if you need to trigger a rollout.

## 5. Updating Image and Configuration in the Same Release

A release often requires changing both the image and the configuration together. Updating only one part can produce an incompatible combination—for example, a new image requiring a new configuration key while the Pod still uses the old ConfigMap.

The deployment workflow can be broken into steps:

1. Build the image from an identified commit.
2. Scan, sign, and push the image to the registry.
3. Retrieve the actual digest of the image after pushing.
4. Create the new ConfigMap/Secret revision using an appropriate protection mechanism.
5. Validate the schema and compatibility between the new image and configuration.
6. Update the Pod template to reference the digest along with the new configuration names.
7. Monitor the rollout, readiness, and application errors.
8. Clean up old configuration resources only when no revision still needs them for rollback.

This order ensures the resources needed by new Pods already exist before the Deployment creates those Pods. If the Pod template references a ConfigMap or Secret that does not yet exist, the Pod may fail to start.

### Release Diagram

~~~mermaid
flowchart TD
    C[Commit source and config] --> B[Build image]
    B --> S[Scan, sign, and push to registry]
    S --> D[Retrieve image digest]
    C --> V[Create ConfigMap/Secret revision]
    D --> T[Update Pod template]
    V --> T
    T --> R[Deployment creates new ReplicaSet]
    R --> H[Readiness and rollout checks]
    H --> Q{Does release meet criteria?}
    Q -- Yes --> A[Mark release successful]
    Q -- No --> U[Rollback to previous template]
~~~

For Secrets managed by an external system, the revision creation step must follow the provider's mechanism. Do not copy real credentials into manifest files merely to synchronize them with the image.

## 6. Example Deployment Using Image Digest and Versioned ConfigMap

The example below deploys an image by digest and references a version-named ConfigMap and Secret:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: store
  labels:
    app: catalog
spec:
  replicas: 3
  revisionHistoryLimit: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
      annotations:
        release.example.com/id: "catalog-2.4.1-build-1842"
    spec:
      containers:
        - name: app
          image: registry.example.com/store/catalog@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          imagePullPolicy: IfNotPresent
          envFrom:
            - configMapRef:
                name: catalog-config-v2-4-1
          env:
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-db-v7
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-db-v7
                  key: password
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
~~~

The ConfigMap, Secret, and digest names are examples. Before applying the Deployment, the pipeline must create or verify the corresponding configuration objects in the `store` namespace. The release annotation is metadata for traceability, not the source of image verification; the digest is the reference that determines image contents.

With this Deployment:

- The image digest determines the image contents.
- The versioned ConfigMap provides non-secret configuration.
- The versioned Secret identifies the referenced credential set.
- The release ID links the Pod template to the build.
- Any change to the image digest, ConfigMap name, Secret name, or annotation in the Pod template creates a new Deployment revision.

If only the contents of a same-named ConfigMap change without modifying the Pod template, the Deployment does not automatically create a revision. This is why versioned objects or a checksum trigger should be used.

## 7. Tracking Revisions and Rollouts

A Deployment manages ReplicaSets based on the Pod template. When the Pod template changes, the controller creates a new ReplicaSet and adjusts replica counts between the old and new ReplicaSets according to the rollout strategy.

Common commands:

~~~bash
# View current image in the Deployment
kubectl get deployment catalog -n store -o wide

# View Pods and actual images in the Pod spec
kubectl get pods -n store -l app=catalog -o wide
kubectl describe pod <pod-name> -n store

# View ReplicaSets belonging to the rollout
kubectl get replicasets -n store -l app=catalog

# Monitor the rollout
kubectl rollout status deployment/catalog -n store

# View revision history
kubectl rollout history deployment/catalog -n store

# View details of a specific revision
kubectl rollout history deployment/catalog -n store --revision=3
~~~

Rollout status indicates progress toward the desired state, but it must be combined with readiness, logs, metrics, and functional checks. A Ready Pod does not prove all business flows work properly; the readiness endpoint only reflects conditions defined by the application.

### The Pod Template Is the Basis for Revision Creation

A Deployment revision is created when the Pod template changes. Changing fields outside the template, such as the number of replicas, does not necessarily create a new revision. Changing the contents of a ConfigMap referenced by its existing name also does not change the Pod template.

The release ID annotation in the template helps operators correlate a ReplicaSet with a build or release. Do not put sensitive information into annotations.

## 8. Rollback Requires Retaining Old Images and Configurations

A Deployment can be rolled back to a previous revision:

~~~bash
kubectl rollout undo deployment/catalog -n store

# Or select a specific revision
kubectl rollout undo deployment/catalog -n store --to-revision=3
~~~

Rollback reverts the Pod template to the contents of the selected revision. It does not automatically restore database data, reverse schema migrations, or restore ConfigMap/Secret contents if old objects were modified or deleted.

With versioned ConfigMaps and Secrets, older revisions continue referencing the exact old names. Therefore, these objects must be kept until the rollback window expires and no ReplicaSet or Pod still needs them.

If you use a single ConfigMap with the same name and update its contents in place, rolling back the Deployment may still point to that name yet receive the new contents. In that case, rolling back the Pod template does not restore the old configuration. This is one of the operational reasons why versioned configuration is valuable.

### revisionHistoryLimit Does Not Clean Up ConfigMaps/Secrets

`revisionHistoryLimit` limits how many old ReplicaSets a Deployment retains in its history. It does not automatically delete ConfigMaps, Secrets, or external resources referenced by Pods. A separate cleanup process is needed that checks references from Pod templates, ReplicaSets, Jobs, or other workloads.

Do not delete old ConfigMaps/Secrets immediately after a new rollout succeeds if the organization still needs the ability to roll back to an earlier revision. Also do not delete a Secret solely because its name does not appear in currently running Pods; an older ReplicaSet may still need it during a rollback.

## 9. Configuration and Database Schema Compatibility

A new image may require new configuration or a new database schema. Deployments must consider ordering and compatibility between the old and new versions.

Several principles apply:

- **Backward-compatible config:** the new image should be able to read the current configuration during the transition phase if the rollout may run two versions side by side.
- **Expand-and-contract migration:** add columns or tables first, deploy an application compatible with both old and new schemas, and only remove old structures in a separate release.
- **Feature flags:** enable new behavior after code and configuration have been stably deployed.
- **Safe defaults:** if a new key is not yet present, the application should have a clear default or fail fast with a diagnostic message.
- **Pre-rollout validation:** check configuration schemas, required values, and compatibility bounds with the image.

Not every change can be rolled back simply. A migration that deletes or transforms data may be irreversible. For such changes, backups, recovery plans, and multi-version compatibility procedures are required.

## 10. Controlling Drift Between Declared and Actual Contents

The same manifest can produce different runtime results if it references mutable inputs:

| Input | Source of Drift | Mitigation |
|---|---|---|
| Image tag | Registry allows tag overwriting | Pin digest and protect tags |
| Same-named ConfigMap | Contents modified in place | Versioned names or checksum-triggered rollout |
| Same-named Secret | Credentials rotated in place | Version ID or versioned name; define reload mechanism |
| Secret manager alias | Alias points to a new secret version | Pin version if exact reproducibility is needed; track provider revision |
| Helm values or Kustomize input | Rendered values vary across environments | Store release artifacts and rendered configs securely |
| Admission mutation | Webhook adds/modifies Pod fields | Inspect actual Pod spec and record appropriate metadata |

To investigate a running Pod, inspect the Pod spec, the `imageID` reported by the runtime, referenced ConfigMap/Secret names, release annotations, and configuration status reported by the application. Avoid printing Secret contents to the terminal just to determine a version.

### ImageID and Image Reference

The `image` field in the Pod spec is the declared reference. The `imageID` field in container status reflects the image identifier used by the runtime, which typically includes the digest. When you need to verify the actual image contents, compare `imageID` against the approved digest in the release record.

Example:

~~~bash
kubectl get pod <pod-name> -n store -o jsonpath="{.status.containerStatuses[*].imageID}"
~~~

The format of `imageID` depends on the container runtime. Inspect the actual output rather than assuming all runtimes return the exact same string.

## 11. Ensuring Image Provenance and Integrity

Pinning a digest identifies image contents, but does not by itself prove the image is secure or built from trusted source code. Supply chain workflows can add:

- Vulnerability and license scanning before promoting an image.
- Generating an SBOM tied to the image digest.
- Signing images or artifacts and verifying signatures in pipeline/admission policies.
- Storing provenance including commit, builder, workflow, and build parameters.
- Restricting push/pull permissions and separating registries between build and production environments.
- Blocking non-compliant images before creating workloads.

These steps add evidence of provenance and quality. Tags or digests should not be treated as a substitute for scanning, signature verification, or registry access controls.

## 12. Repeatable Release and Rollback Workflow

A release workflow can be standardized as follows:

1. Select the target commit and configuration version.
2. Build the image once, scan it, and push it to the registry.
3. Retrieve the digest from the registry; store it alongside the human-readable tag, commit, and build ID.
4. Create the new ConfigMap/Secret revision through a secure channel.
5. Render the manifest so the Pod template references the image digest and versioned configuration.
6. Validate the manifest, policies, resource requests, and deployment permissions.
7. Apply the change and monitor the rollout.
8. Verify readiness, logs, metrics, and key business flows.
9. Record a release record containing the image digest, config revision, Deployment revision, and verification results.
10. On failure, roll back the Pod template to the previous release record and verify that older configuration resources still exist.

The release record should store non-secret metadata, for example:

~~~yaml
release:
  id: catalog-2.4.1-build-1842
  sourceCommit: 7f3a1c2
  image:
    reference: registry.example.com/store/catalog
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  configuration:
    configMap: catalog-config-v2-4-1
    secretRevision: catalog-db-v7
  deploymentRevision: 12
~~~

This is an example of release metadata, not a required Kubernetes API object. Do not store passwords, tokens, or private keys in the release record. If the secret manager provides a revision ID, store that ID instead of secret contents.

## 13. Troubleshooting Image or Configuration Update Failures

When a rollout fails, determine whether the failure occurred during image pull, configuration referencing, application startup, or readiness checks:

~~~bash
# View Deployment and rollout status
kubectl describe deployment catalog -n store
kubectl rollout status deployment/catalog -n store

# View Pods, nodes, and images
kubectl get pods -n store -l app=catalog -o wide

# View container image and imageID
kubectl get pod <pod-name> -n store -o jsonpath="{range .status.containerStatuses[*]}{.name}{' '}{.image}{' '}{.imageID}{'\n'}{end}"

# View events and logs
kubectl describe pod <pod-name> -n store
kubectl logs <pod-name> -n store -c app --previous

# Check configuration resource names
kubectl get configmaps -n store
kubectl get secrets -n store

# View ReplicaSets and revision history
kubectl get replicasets -n store -l app=catalog
kubectl rollout history deployment/catalog -n store
~~~

Do not run commands that print entire Secrets to the terminal or logs. Only verify names, metadata, revisions, and reference permissions during routine investigation.

| Symptom | Possible Cause | Resolution |
|---|---|---|
| ImagePullBackOff | Wrong repository/tag/digest, missing registry permissions, or unreachable registry | Check image reference, pull secret, DNS/network, and registry events |
| ErrImagePull | Image does not exist or digest is wrong | Cross-check digest from registry and release record |
| Pod CreateContainerConfigError | Referenced ConfigMap/Secret or key does not exist | Check name, namespace, and key in the Pod template |
| Pod uses old config | Environment variable came from old Pod or file has not reloaded | Check Pod UID, volume projection, subPath, and reload mechanism |
| Rollout creates no new ReplicaSet | Only contents of same-named ConfigMap/Secret changed; Pod template unchanged | Use versioned references or checksum annotations |
| New ReplicaSet is not Ready | Incompatible image/config, failing probes, or insufficient resources | Inspect logs, events, startup/readiness probes, and resource usage |
| Rolled back yet behavior remains new | Old ConfigMap/Secret was overwritten or deleted | Restore the proper config revision; retain old resources for rollback |
| Pods run different images | Mutable tag used, differing node caches, or Pods belong to different revisions | Check imageID, digest, and ReplicaSet of each Pod |

## 14. Common Deployment Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using `latest` in production | Difficult to determine image contents and reproduce releases | Pin digests |
| Overwriting version tags | Same manifest can pull different contents | Registry immutability and digests |
| Editing ConfigMap in place and expecting a Deployment rollout | Pod template does not change, so no new revision is created | Versioned ConfigMap or checksum annotation |
| Using the same Secret name for all credential revisions | Rollback may receive new credentials or rotated values | Version IDs and controlled rotation workflows |
| Deleting old ConfigMaps/Secrets right after release | Rollback to an old revision cannot start | Retain resources per retention policy |
| Using a direct password checksum | May create an oracle for offline secret guessing | Use secret revision IDs or key-managed HMAC |
| Checking only rollout status | Misses business logic errors even though Pods are Ready | Combine smoke tests, metrics, and logs |
| Placing release ID outside the Pod template | Creates no revision for ReplicaSet-level traceability | Place release metadata inside the Pod template |

## 15. Self-Check Questions

1. Why do image tags not guarantee immutable contents? **A registry may allow overwriting a tag to point to a different image; a digest locks down the referenced contents.**
2. Does `imagePullPolicy: Always` mean re-downloading all layers every time? **No. The runtime checks the reference against the registry, but can reuse cached layers.**
3. Does modifying a ConfigMap automatically create a Deployment revision? **No. The Pod template must change—for example, referencing a new versioned name or changing a checksum annotation.**
4. Why should immutable and versioned ConfigMaps be used? **They prevent in-place edits and ensure each Pod template references a deterministic configuration.**
5. Does rolling back a Deployment restore overwritten Secret contents? **No. Rollback only restores the Pod template; old Secret revisions must be retained or restored from a secret manager.**
6. Should a password hash be put into an annotation to trigger a rollout? **No. The hash could be used for secret guessing; use a safe revision ID or key-managed HMAC.**
7. What does `imageID` help verify? **It shows the image identifier actually used by the runtime; the digest should be cross-checked against the approved release record.**

A reproducible update requires locking down both the image and the configuration. Digests identify image contents; versioned or revisioned ConfigMaps and Secrets define configuration data; the Pod template ties them together into a Deployment revision. During rollout, verify `imageID`, Pod status, and application behavior. During rollback, ensure the old image and configuration resources still exist and remain compatible with existing data. This management approach makes releases traceable, comparable, and recoverable using the exact tested inputs.
