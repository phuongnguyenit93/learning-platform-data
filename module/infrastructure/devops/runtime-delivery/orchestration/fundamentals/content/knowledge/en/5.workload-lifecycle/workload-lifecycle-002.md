# Image Pulling and Handling Registry Dependencies

Before a container can run inside a Pod, the node must have the corresponding image. If the image is not in the local cache, the container runtime must pull the image from a registry such as Docker Hub, GitHub Container Registry, or an organization's private registry. Consequently, the ability to start a workload depends on the image name, access permissions, network connectivity, TLS certificates, storage capacity, and registry availability.

A Pod configuration can be syntactically valid and still fail to run if the node cannot fetch the image. Kubernetes typically surfaces this situation through statuses such as `ErrImagePull` and `ImagePullBackOff`. Understanding the image pulling workflow and how to diagnose related errors helps shorten startup times, prevent rollout disruptions, and protect the software supply chain.

## Images and registries

A container image is an immutable package containing the filesystem and metadata required to create a container. Images are typically composed of multiple layers; layers can be shared across multiple images to reduce download size and storage usage.

A **registry** is a service that stores and distributes images. A registry can host many repositories; each repository stores image versions identified by a tag or a digest. An image reference typically has the form:

```text
registry.example.com/team/api:v2.4.1
```

Where:

- `registry.example.com` is the registry address.
- `team/api` is the repository path.
- `v2.4.1` is the tag indicating the image version.

If the registry part is omitted, the runtime typically resolves the image against a configured default registry, commonly Docker Hub. For example, `nginx:1.27` is a short name, whereas `registry.example.com/team/api:v2.4.1` specifies both the registry and repository explicitly.

Tags are convenient for humans but can be moved to point to a different image. Tags such as `latest` are especially mutable and make deployment results difficult to reproduce. A digest is a content-addressable identifier, typically formatted as `sha256:...`, bound to a specific image manifest. Using a digest ensures the workload references the exact tested content:

```yaml
containers:
  - name: api
    image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

In this example, the digest string is only an illustrative value; in real deployments, use the actual digest provided by the registry. Both a tag and a digest can appear in the same reference for readability, but the digest determines the exact image content to pull.

## Image pulling flow on a node

The Pod is assigned to a node by the scheduler before kubelet on that node asks the container runtime to prepare the container. When the image is not cached or the policy requires checking the registry, the runtime contacts the registry, authenticates if needed, fetches the manifest and missing layers, stores the image in local storage, and prepares the filesystem for the container.

```mermaid
flowchart TD
    A[Pod assigned to node by scheduler] --> B[Kubelet reads image reference and pull policy]
    B --> C{Image needs to be pulled from registry?}
    C -->|No| H[Runtime uses existing image]
    C -->|Yes| D[Resolve registry and authenticate]
    D --> E[Connect to registry via DNS and network]
    E --> F[Fetch manifest and missing layers]
    F --> G[Store image and prepare filesystem]
    G --> H
    H --> I[Runtime creates and starts container]
```

Image pulling happens on the node running the Pod, not on the machine running `kubectl`. Therefore, successfully pulling an image on an administrative workstation does not prove worker nodes can reach the registry. Each node needs proper network routing, DNS, certificates, and credentials.

The runtime can reuse previously downloaded layers. When multiple images share layers, subsequent pulls typically only need to fetch missing layers. However, an image existing on one node does not mean it exists on every node in the cluster. When a Pod is scheduled onto another node, that node may have to pull the image again.

## Image pull policies

The `imagePullPolicy` field in a container spec governs when kubelet instructs the runtime to pull or verify an image:

| Policy | Behavior |
|---|---|
| `Always` | Every time the container starts, the runtime resolves the image reference with the registry to determine the digest; layers already in the cache can still be reused. |
| `IfNotPresent` | Pulls the image only if it is not already present on the node. |
| `Never` | Never requests an image pull; if the node lacks the matching image, the container cannot start. |

If `imagePullPolicy` is omitted, Kubernetes assigns a default value when the object is created:

- If the image reference has no tag or uses the `latest` tag, the default is `Always`.
- If a tag other than `latest` is used, the default is `IfNotPresent`.
- If a digest is specified without a tag, the default is `IfNotPresent`.

The default value is determined at object creation time and does not automatically change simply because an operator later edits the image reference. Therefore, explicitly declare the policy for critical workloads rather than relying on assumptions about defaults.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api:v2.4.1
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
```

`IfNotPresent` fits well when images are identified by immutable tags or digests and the cluster should leverage node caching. With mutable tags, caching can cause nodes to run different image contents across separate Pod creations. `Always` checks the registry on every container start, but does not force re-downloading every layer if the digest and layers are already cached.

`Never` is typically suited only to environments where the deployment process guarantees images are pre-loaded onto the exact target nodes. If the scheduler can place Pods on arbitrary nodes, this policy easily leads to Pod failures due to missing images.

## Authenticating with private registries

Public registries may allow image pulls without logging in, whereas private registries usually require credentials. Kubernetes supports declaring Secrets of type `kubernetes.io/dockerconfigjson` or `kubernetes.io/dockercfg` and referencing them in `imagePullSecrets`.

Example of creating a Secret from a previously prepared and secured Docker config:

```bash
kubectl create secret generic regcred \
  --namespace production \
  --from-file=.dockerconfigjson=/secure/path/config.json \
  --type=kubernetes.io/dockerconfigjson
```

The configuration file must contain valid credentials for the registry and be provisioned through the organization's secrets management workflow. Never place passwords or tokens directly into manifests stored in Git, build logs, or commands that may be recorded in shell history. Base64 in the data field of a Kubernetes Secret is only an encoding representation, not encryption; configure encryption at rest, RBAC, and appropriate credential rotation workflows.

A Pod references the Secret in the same namespace:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-api
  namespace: production
spec:
  imagePullSecrets:
    - name: regcred
  containers:
    - name: api
      image: registry.example.com/private/api:v1.8.0
      imagePullPolicy: IfNotPresent
```

`imagePullSecrets` must point to a Secret in the Pod's namespace. A Secret in the `default` namespace is not automatically usable by a Pod in the `production` namespace.

If multiple Pods in a namespace share a registry, you can configure `imagePullSecrets` on the ServiceAccount used by the workloads. Pods created with that ServiceAccount can receive the corresponding image pull secret list via Kubernetes admission:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: workload-runner
  namespace: production
imagePullSecrets:
  - name: regcred
```

In the Pod template, specify the ServiceAccount:

```yaml
spec:
  serviceAccountName: workload-runner
  containers:
    - name: api
      image: registry.example.com/private/api:v1.8.0
```

If a Pod already existed before the ServiceAccount was updated, modifying the ServiceAccount does not automatically update the running Pod. Inspect the Pod template and recreate Pods when applying the new configuration.

Some platforms also support a kubelet credential provider or node identity integration with cloud registries. This approach can avoid storing static credentials in every namespace, though configuration and access permissions depend on the runtime, Kubernetes version, and provider. Grant least-privilege image pull permissions to the identity used by the node.

## Dependencies required for a successful image pull

Pulling an image depends on more than whether the Secret is valid. The node must complete several steps before the container starts.

| Dependency | What to check | Common error indicators |
|---|---|---|
| Image reference | Are the registry, repository, tag, or digest accurate and present? | `manifest unknown`, `not found`. |
| Authentication | Are credentials valid, unexpired, and issued for the correct registry? | `unauthorized`, `authentication required`. |
| Authorization | Does the account have pull permission for that repository or project? | `denied`, `forbidden`. |
| DNS | Can the node resolve the registry hostname? | `no such host`, name resolution errors. |
| Network connectivity | Do firewalls, routes, proxies, and egress policies allow reaching the registry? | Timeout, connection refused, network unreachable. |
| TLS | Does the node trust the registry CA and is the system clock valid? | `x509: certificate signed by unknown authority`, expired certificate errors. |
| Node storage | Does the filesystem storing images have sufficient space and inodes? | Layer write errors, out of space, or image garbage collection. |
| CPU architecture | Does the image have a manifest matching the node's architecture? | `no matching manifest for ...`. |
| Registry rate limits | Is the account or IP address being rate-limited? | HTTP `429 Too Many Requests`, throttling. |

For internal registries, also verify CA certificates, proxies, internal DNS, and network paths across all node pools. One node may pull an image successfully while another fails due to differing subnets, security groups, firewalls, or runtime settings.

## Common image pull errors

### `ErrImagePull`

This status indicates that the most recent image pull attempt failed. The specific cause usually appears in the Pod's events. Inspect the detailed message to distinguish between image name errors, authentication, networking, TLS, or registry rate limits.

### `ImagePullBackOff`

When an image pull fails, kubelet retries with exponential backoff, increasing the wait interval between attempts. During that waiting period, the Pod may display `ImagePullBackOff`. This is a retry-waiting state after a pull failure, not the root cause. Fixing the underlying registry or credential error allows the next attempt to succeed.

### `manifest unknown` or `not found`

This message typically indicates that the repository, tag, or digest does not exist or has not been published by the registry. Verify spelling of the image reference, repository path, tag, and build/push results. For frequently updated tags, confirm the pipeline pushed the expected tag before rollout.

### `unauthorized` or `denied`

Verify that the Pod references the correct `imagePullSecrets`, that the Secret is in the same namespace, that the Docker config structure is valid, and that the token has pull permission on the repository. An expired token or a token with push-only permissions can also cause this error.

### DNS, timeout, or TLS errors

Verify DNS and connectivity from the node to the registry, as well as proxies, firewalls, routes, and the container runtime's trusted CAs. If the registry uses an internal CA, trust configuration must exist on the nodes or in the credential provider/runtime as supported by the platform. Installing the CA on the machine running `kubectl` does not make the nodes trust that certificate.

### `no matching manifest`

The registry may contain an image built for only one CPU architecture while the node uses another. For clusters with both `amd64` and `arm64`, build and push multi-platform image manifest lists or select images matching the node architecture. If a workload has specific architecture constraints, use node selectors or affinity to restrict placement.

### Throttling or registry unavailability

Many Pods starting simultaneously can place heavy load on a registry or hit pull rate limits. Use a registry mirror/cache close to the cluster, pace rollouts, limit concurrent startups, and coordinate quotas with the registry provider. Mirrors must be synchronized and properly secured; do not allow a mirror to become an untrusted image distribution point.

## Step-by-step diagnosis

When a Pod fails to start because of an image, start with Kubernetes events and trace down to the execution node.

```bash
# View Pod and assigned node
kubectl get pods -n production -o wide

# View detailed messages and Pod events
kubectl describe pod private-api -n production

# View latest events in the namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Inspect declared ServiceAccount and image pull secrets
kubectl get pod private-api -n production -o yaml
kubectl get serviceaccount workload-runner -n production -o yaml

# Verify Secret exists and has the right type, without printing credentials
kubectl get secret regcred -n production -o jsonpath='{.type}'
```

Do not print `.data` of a Secret to the terminal or paste its contents into tickets or logs. If you need to verify a Docker config, use a controlled verification process that does not expose tokens.

After identifying the node running the Pod, inspect kubelet and container runtime logs on that node using the platform's administration tools. On self-managed clusters, you can verify DNS, routes, proxies, certificates, and filesystem capacity directly on the node. On managed clusters, direct node access may be restricted; in that case, use provided logs/metrics and the provider's support guidance.

A practical diagnostic sequence:

1. Read `Events` to obtain the full pull error message.
2. Check the image reference and verify the image exists in the registry.
3. For private registries, check the namespace, Secret, ServiceAccount, and pull permissions.
4. Check whether the node can resolve the hostname and connect to the registry over TLS.
5. Check node architecture, disk space, inodes, and registry limits.
6. After fixing the root cause, watch the Pod to confirm the new pull succeeds and the container transitions to running.

## Optimizing image pull time and rollout reliability

Large images increase download time, extraction time, and disk consumption on nodes. When rolling out many replicas simultaneously, nodes may pull the same image at once, creating network spikes and registry load. Improvements include:

- **Reduce image size:** use an appropriate base image, multi-stage builds, and exclude build tools and unnecessary files from the runtime image.
- **Use digests:** pin deployment content so nodes run the exact tested image.
- **Use a registry close to the cluster:** place a registry mirror or cache in the same network region to reduce latency and egress load.
- **Pace rollouts:** configure `maxSurge` and `maxUnavailable` appropriately to limit how many new Pods start concurrently.
- **Use caching intentionally:** choose `IfNotPresent` for immutable images; know which nodes hold caches and avoid relying on mutable tags.
- **Pre-stage images when needed:** in edge or bandwidth-constrained environments, distribute images to nodes through a separate managed workflow before deploying workloads.
- **Track metrics:** measure pull duration, failure rates, image sizes, filesystem usage, and retry counts to detect issues before large rollouts.

Do not rely on pre-pulling an image onto a single node if the scheduler can place Pods on other nodes. If using a pre-pull mechanism, ensure every eligible node has the exact image and digest.

## Securing the image supply chain

Images pulled from a registry become the code and filesystem running in the cluster. Therefore, registry security is part of workload security.

- Grant pull access only to required repositories and scope credentials by namespace or workload.
- Use time-limited tokens and rotate credentials periodically; prefer workload/node identities or credential providers when supported by the platform.
- Scan images for vulnerabilities and enforce policies blocking non-compliant images before deployment.
- Verify image signatures or provenance if supported by the build pipeline and registry.
- Prefer digests to deploy exact tested content; manage tags according to clear release conventions.
- Restrict write access to release repositories and log push/pull history for auditing.

A successful pull only proves that the node retrieved the image; it does not prove that the image is safe or trustworthy. Verification of provenance, signatures, vulnerabilities, and release permissions must occur in the CI/CD pipeline and through appropriate admission policies.

## Key takeaways

Kubernetes pulls images on the Pod's assigned node through the container runtime. Success depends on the image reference, pull policy, caching, registry authentication, DNS, networking, TLS, storage capacity, and CPU architecture. `imagePullSecrets` lets Pods use private registry credentials; the Secret must reside in the same namespace and be protected as sensitive data.

When encountering `ErrImagePull` or `ImagePullBackOff`, read events to find the root error, then check the image, access permissions, node connectivity, and runtime conditions in order. Use digests, lean images, registry caches, and controlled rollouts to improve reproducibility and reduce startup time. At the same time, verify image provenance and security before allowing workloads to run in the cluster.
