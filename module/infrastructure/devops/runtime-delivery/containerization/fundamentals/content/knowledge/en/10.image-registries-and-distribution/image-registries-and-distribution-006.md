# Pulling or Deploying Images by Digest to Pin Content

In the **Controlled Image Registries and Distribution** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. When an image is stored in a registry, tags give humans readable version names, yet tags can be updated to point to different content. A digest identifies the exact content of a manifest or image index, making it suitable for pinning pulled and deployed images.

Deploying by digest ensures test and production environments use the exact same approved content reference. This reduces the risk of a tag being overwritten between pulls, aids release traceability, and makes deployment configurations auditable. However, a digest only identifies content; it does not on its own prove the image is safe or created by a trusted publisher.

## 1. Tags and Digests in Image References

An image reference typically looks like:

```text
registry.example.com/team/orders-api:1.4.2
```

Here, registry, namespace, and repository specify image location; `1.4.2` is the tag. A registry may allow updating a tag to point to a different manifest. Therefore, two pulls of the same tag at different times may receive different content.

A digest is an identifier computed from the bytes of an image object in the registry, usually formatted as SHA-256:

```text
registry.example.com/team/orders-api@sha256:<64-hex-characters>
```

The portion after `@` is the full digest. For SHA-256, the hex string is 64 characters long. Placeholders in examples must be replaced with actual values obtained from the registry or push output; truncated digests are not valid references.

Tag and digest can be combined in a single reference:

```text
registry.example.com/team/orders-api:1.4.2@sha256:<64-hex-characters>
```

The tag identifies the release for humans; the digest specifies the content requested by the client. When a reference includes a digest, the digest is authoritative for content resolution. Even if the tag is later moved to another manifest, a reference containing the digest still points to the specified content object.

| Characteristic | Tag | Digest |
| --- | --- | --- |
| Human-readable | Yes, typically uses version or release channel | Less friendly, long hash string |
| Can change referenced content | Yes, if registry allows tag updates | No, unless object content changes |
| Best suited for | Searching, categorizing, and choosing releases | Pinning images, reproducible deployments, traceability |
| Guarantees trusted origin | No | No |

## 2. Does a Digest Identify a Manifest or an Image Index?

An OCI image in a registry can be represented by an image manifest or an image index. A manifest references the config and layers of one specific image. An image index (similar to a manifest list) contains descriptors pointing to per-platform manifests, such as `linux/amd64` and `linux/arm64`.

```mermaid
flowchart TD
    A[OCI Image Index digest] --> B[Manifest linux/amd64]
    A --> C[Manifest linux/arm64]
    B --> D[Config AMD64 + layers]
    C --> E[Config ARM64 + layers]
```

If you pin the digest of a multi-architecture image index, the reference pins the list of manifests, and the runtime selects the variant matching the node platform. This is useful when a single deployment configuration runs across clusters containing both AMD64 and ARM64 nodes.

If you pin the digest of a child manifest, the reference points strictly to that specific platform variant. It fits when deploying explicitly for one platform, but will not automatically select a different variant for nodes of another architecture.

| Pinned digest | Meaning | When appropriate |
| --- | --- | --- |
| Image index digest | Pins the set of multi-platform manifests | Multi-architecture clusters or shared deployment references |
| Platform manifest digest | Pins the image for one specific OS/architecture | Homogeneous environments or explicitly targeted platform deployments |

When checking a digest, know whether the tool is displaying the index digest or a child manifest digest. Do not confuse a manifest digest with the image ID Docker displays for the config object or individual layer digests.

## 3. Retrieving the Digest from a Registry After Building or Pushing

After building and pushing an image, record the digest confirmed by the registry. With Docker Buildx:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/orders-api:1.4.2 \
  --push .
```

Buildx prints the pushed result digest in its output. Store this digest along with release metadata, commit, build number, and test results. Do not save only the tag and look it up later, because the tag might have moved in the meantime.

To inspect image metadata from the registry:

```bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
```

Output usually displays the registry object's digest and child manifests by platform. For single-architecture images, the registry may return a manifest directly rather than an index.

After pulling an image, check the repository digests recorded by Docker:

```bash
docker pull registry.example.com/team/orders-api:1.4.2

docker image inspect registry.example.com/team/orders-api:1.4.2 \
  --format '{{json .RepoDigests}}'
```

`RepoDigests` can hold repository references by digest. This field may be empty for locally built images or images lacking corresponding repository bindings. The `.Id` field from `docker image inspect` is typically the image config digest, not necessarily the manifest/index digest used to pull from the registry.

## 4. Pulling Images by Digest

Once you have the full digest, use the repository paired with `@sha256:` to pull:

```bash
docker pull registry.example.com/team/orders-api@sha256:<64-hex-characters>
```

Docker asks the registry to return the exact content object matching the specified digest. If the digest does not exist in the repository, was mistyped, or is no longer retained by the registry, the pull fails.

For multi-architecture images, the engine typically selects the matching child manifest for the host platform when the reference is an image index digest. You can specify a platform explicitly when needed:

```bash
docker pull \
  --platform linux/arm64 \
  registry.example.com/team/orders-api@sha256:<index-digest>
```

If the digest belongs to a manifest meant solely for `linux/amd64`, requesting `linux/arm64` cannot convert that manifest into an ARM64 image. Verify the platforms provided by the index before deploying.

### Authenticating When Pulling from a Private Registry

For private registries, the client needs appropriate credentials:

```bash
docker login registry.example.com
docker pull registry.example.com/team/orders-api@sha256:<64-hex-characters>
```

Never hardcode passwords or access tokens inside scripts, Dockerfiles, or commands saved in shared history. Use a credential helper or CI/CD secret mechanism. Ensure deployment nodes or runtimes have read permission on the repository before releasing.

## 5. Running the Exact Pinned Image

After pulling, run the container using the same digest:

```bash
docker run -d \
  --name orders-api \
  -p 127.0.0.1:8080:8080 \
  registry.example.com/team/orders-api@sha256:<64-hex-characters>
```

Do not pull by digest and then run by a mutable tag if the goal is pinning content. If the tag has moved, running by tag could select a different image.

To confirm which reference a container was created from, inspect container config and image ID:

```bash
docker inspect orders-api --format '{{.Config.Image}}'
docker inspect orders-api --format '{{.Image}}'
docker image inspect registry.example.com/team/orders-api@sha256:<64-hex-characters> \
  --format '{{.Id}} {{json .RepoDigests}}'
```

`.Config.Image` shows the image reference used when creating the container; `.Image` is the image ID the container currently uses. Comparing the digest reference with local metadata and release records enables traceability of running content. Never substitute image ID for registry digest in deployment configs if other nodes must pull the image.

## 6. Deploying by Digest in Docker Compose

In Compose, set the `image` field to a digest-based repository reference:

```yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:<64-hex-characters>
    ports:
      - "127.0.0.1:8080:8080"
    restart: unless-stopped
```

Before starting, verify the resolved configuration:

```bash
docker compose config
docker compose pull api
docker compose up -d api
docker compose ps
```

`docker compose pull` downloads the declared image. `docker compose up -d` creates or recreates containers according to the configuration. Because the digest pins content, repeated runs with the same Compose file request the exact same image object, provided the registry still retains the image and nodes can reach the registry.

When releasing a new version, update the digest in the Compose file with the newly tested digest. You do not have to rename tags to swap production content; release metadata should retain both the human-readable version tag and the actual digest.

### Managing Digests via Environment Variables

You can pass the reference through an environment variable to simplify release updates:

```yaml
services:
  api:
    image: ${ORDERS_API_IMAGE}
```

Deployment environment `.env` file:

```dotenv
ORDERS_API_IMAGE=registry.example.com/team/orders-api@sha256:<64-hex-characters>
```

The value must include the full digest. Inspect `docker compose config` output and protect files containing sensitive settings if any exist. Never use environment variables as an excuse to skip recording the deployed digest.

## 7. Deploying by Digest in Kubernetes

In Kubernetes, the container spec's `image` field can reference an image by digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:<64-hex-characters>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
```

When the manifest changes its digest, the Pod template changes and the Deployment creates a new ReplicaSet to roll out. `imagePullPolicy: IfNotPresent` allows nodes to use a locally cached image if that exact reference is already cached; otherwise, kubelet pulls from the registry. With digests, the content of the reference remains fixed even when nodes rely on cache.

Apply the manifest and monitor rollout:

```bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/orders-api
kubectl get pods -l app=orders-api -o wide
kubectl describe deployment orders-api
```

Verify the image reference inside Pods:

```bash
kubectl get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[0].image}{"\n"}{end}'
```

The `.spec.containers[].image` field displays the declared reference. To inspect the image ID/digest reported by the runtime after pulling, check `.status.containerStatuses[].imageID` or run `kubectl describe pod`. How `imageID` is formatted can vary across container runtimes; cross-check against the manifest/index digest and corresponding platform.

### Private Registries in Kubernetes

If the registry requires authentication, create an image pull secret per cluster policy and reference it in the Pod spec:

```yaml
spec:
  imagePullSecrets:
    - name: registry-credentials
  containers:
    - name: api
      image: registry.example.com/team/orders-api@sha256:<64-hex-characters>
```

The secret must exist in the same namespace as the Pod. Secret access must be restricted and rotated according to security policy. Digest pinning does not replace registry authentication; nodes still need pull access whenever the object is absent from cache.

## 8. Multi-Architecture Image Indexes and Platform Selection

An image index digest can encompass manifests for multiple platforms. When deploying the same reference across AMD64 and ARM64 nodes, the runtime picks the matching manifest if the index contains the corresponding variant.

```text
orders-api@sha256:<index-digest>
        |
        +-- linux/amd64 -> manifest digest A
        |
        +-- linux/arm64 -> manifest digest B
```

This makes it convenient for one Deployment or Compose file to use a single reference across architectures. However, sharing an index digest does not mean every node downloads identical layer bytes: each platform selects a different manifest and layers. The index digest pins the set of choices; a manifest digest pins one specific variant.

Verify platforms:

```bash
docker buildx imagetools inspect registry.example.com/team/orders-api@sha256:<index-digest>
```

If an image lacks a manifest matching the node, Pods or containers may fail during pull with a missing manifest/platform error. Build and publish all required platforms or schedule workloads onto nodes with matching architectures.

## 9. Promoting the Same Digest Across Environments

A controlled release workflow typically builds an image once, then tests and promotes that exact digest across environments:

```mermaid
flowchart TD
    A[Commit source] --> B[CI build image]
    B --> C[Push version tag]
    C --> D[Capture digest from registry]
    D --> E[Scan and verify image]
    E --> F[Deploy staging by digest]
    F --> G[Test and approve]
    G --> H[Deploy production with same digest]
    H --> I[Save release record and rollout status]
```

Recommended steps:

1. CI builds the image from a specific commit and pushes it to the registry.
2. Record version tag, digest, commit, builder, and release timestamp.
3. Run vulnerability scans, generate SBOMs, and verify signatures/provenance per policy.
4. Deploy staging by digest; execute smoke and integration tests.
5. After approval, deploy the exact same digest to production.
6. Record digest, platform, rollout status, and related configuration.

Promoting the same digest prevents cases where staging tested content A while production pulled a tag that had moved to content B. If copying images across registries, verify the digest in the target registry; certain media type conversions or manifest rewrites can alter the digest. Whenever a digest changes, treat it as a new reference object and re-verify content/metadata before promoting.

## 10. Updating Images and Rollback

Digest pinning does not mean freezing an image forever. When releasing patches or new versions, CI produces a new digest. The deployment workflow updates the reference from the old digest to the new digest, tests, and monitors rollout.

For example, in Kubernetes, update the image reference:

```bash
kubectl set image deployment/orders-api \
  api=registry.example.com/team/orders-api@sha256:<new-digest>

kubectl rollout status deployment/orders-api
```

If the rollout encounters problems, roll back to the previous revision:

```bash
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api
```

Rollback only succeeds if the old image digest is still retained in the registry or cached appropriately on nodes, and if configurations and data remain compatible. Registry retention policies must preserve digests still referenced by active releases or rollback windows. Do not delete old images immediately after shipping a new version if the system still requires rollback or incident investigation.

With Docker Compose, rolling back usually means reverting the configuration file to the previous release digest and re-running `docker compose up -d`. Maintain immutable config files or release artifacts for every release.

## 11. Pull Policy, Cache, and Registry Availability

Digests make content references immutable, yet they do not eliminate registry operational requirements. Nodes still need registry access whenever an image is absent from local cache. If the registry goes down or credentials expire, new Pods may fail to start despite having the exact digest.

In Kubernetes:

- `IfNotPresent` uses an image already present on the node if the runtime recognizes the exact reference; otherwise, it pulls.
- `Always` makes kubelet query the registry to resolve the reference at container startup, though existing layers can still be reused by digest.
- `Never` never pulls; containers only run if the matching image already exists on the node.

For digest-pinned images, `IfNotPresent` is usually a sound choice for clusters with reliable registry access and managed caches. `Always` may fit policies requiring registry verification on every launch. `Never` is used only when a controlled image preloading process exists.

Ensure the registry has high availability, valid TLS, stable DNS/networking, valid credentials, and adequate retention. A digest cannot fetch an image if the object has been deleted from the registry and no accessible copy remains.

## 12. Digests Do Not Replace Security Verification

A digest confirms content identity, not the creator, build process, or safety of an image. An image with vulnerabilities or malware still has a valid digest.

Before deploying a digest, combine these controls:

| Control | Purpose |
| --- | --- |
| Image signature | Verify the image was signed by a trusted identity |
| Provenance/attestation | Inspect source, workflow, and builder that produced the image |
| SBOM | Know which packages and components reside inside the image |
| Vulnerability scanning | Detect known vulnerabilities in packages and base images |
| Admission policy | Block non-compliant workloads before execution |
| Registry access control | Restrict who can push, pull, or delete images |

For example, a workflow can require an image to hold a valid signature and provenance from an approved CI pipeline before an admission controller allows Pods to run that digest. Exact verification tools depend on the platform; follow your organization's trust roots and policies.

## 13. Common Errors When Pulling or Deploying by Digest

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `manifest unknown` or digest not found | Wrong digest/repository or registry deleted the object | Retrieve digest from release record and check retention |
| `no matching manifest` | Digest points to a manifest unsupported by the node platform | Check index and platforms; build/publish target architectures |
| Pull fails with `unauthorized` | Missing permissions or expired registry credentials | Check `docker login`, `imagePullSecret`, and repository permissions |
| Staging and production run different content | One environment uses a mutable tag or a different digest | Compare release records, image references, and runtime `imageID` |
| Rollback fails to pull old image | Registry garbage collected or deleted the old digest | Adjust retention and preserve needed release artifacts |
| Digest changes after cross-registry copy | Manifest/media type converted or regenerated | Verify digest at the target registry and update release records |
| `docker image inspect .Id` mismatches registry digest | `.Id` is the config digest, not manifest/index digest | Check `RepoDigests` and `imagetools inspect` |
| Pod fails to start despite right digest | Node lacks registry reachability, disk space, or runtime fails | Check Pod events, kubelet/runtime logs, and image cache |

When investigating, record full repository, digest, platform, node, spec image reference, and runtime-reported `imageID`. Avoid altering tags or clearing caches before capturing evidence for troubleshooting.

## 14. Digest Deployment Checklist

| Item | What to confirm |
| --- | --- |
| Digest source | Obtained from push output or a trusted registry |
| Full digest | Full SHA-256 string used, never truncated |
| Object type | Known whether digest is an image index or platform manifest |
| Platform | Image has a variant matching target node architecture |
| Registry access | Nodes/engines have valid TLS, DNS, networking, and credentials |
| Deployment config | Compose/Kubernetes uses `repository@sha256:...` reference |
| Release record | Records tag, digest, commit, platform, and test results |
| Supply chain | Signature, provenance, SBOM, and scans verified per policy |
| Rollback | Previous digest retained and data remains compatible |
| Retention | Registry does not delete digests still deployed or needed for rollback |

## Common Misconceptions

**"Version tags like `1.4.2` are always immutable."** Registries can allow overwriting tags. When content must be pinned, use digests and consider immutable tag policies.

**"Index and child manifest digests are identical."** The index and each child manifest are distinct objects with separate digests. An index digest fits multi-architecture references; a manifest digest pins a single platform.

**"Using a digest guarantees an image is safe."** A digest only identifies content. Signatures, provenance, SBOMs, and vulnerability scans must still be verified per policy.

**"Pulling by digest and running by tag keeps the same content."** The tag may have moved to another image. Use the exact same digest in run commands and deployment configurations.

**"Pinning a digest makes the registry unnecessary."** Nodes still need to pull when the image is uncached. The registry must retain the object and grant runtime pull access.

**"One index digest means every node runs the exact same manifest."** AMD64 and ARM64 nodes can select different child manifests from the same index digest. The index pins the multi-architecture set of options.

**"Rollback can always use the old digest."** The registry might have deleted older objects. Retention policies and release records must span the required rollback window.

## Conclusion

Pulling and deploying images by digest pins the referenced content, eliminates reliance on mutable tags, and supports promoting the exact same release across staging and production. Capture the digest from push output or the registry, clarify whether it identifies an image index or a specific manifest, and use `registry/repository@sha256:...` consistently across Docker, Compose, and Kubernetes.

For reliable deployments, verify platform compatibility, registry access, credentials, retention, and rollout health—while also checking signatures, provenance, and image contents per security policy. Previous digests must be retained as long as rollback remains possible. Combining digest pinning with release metadata and controlled update workflows lets operations teams know precisely which image was tested and is running in every environment.
