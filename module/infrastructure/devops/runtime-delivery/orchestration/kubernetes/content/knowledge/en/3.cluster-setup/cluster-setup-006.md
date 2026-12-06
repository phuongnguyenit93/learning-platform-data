# Configuring Registry Access and Pulling Images in a Practice Environment

In Kubernetes, declaring an `image` for a container **does not mean the image already exists on the worker node**. After the scheduler assigns a Pod to a node, **kubelet** instructs the container runtime (typically containerd or CRI-O) to check, pull, and start the image. If the registry is unreachable, lacks permissions, or the image is unsuitable, the Pod may get stuck in `ErrImagePull` or `ImagePullBackOff` even though the Deployment and API resources were created successfully.

This lesson belongs to the **Cluster Setup** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Within Kubernetes operations ranging from Pods, Deployments, and Services to networking, scheduling, RBAC, and autoscaling, registry configuration is a foundational step for deploying workloads by **desired state** in a repeatable way and troubleshooting safely.

**Learning outcomes:** After this lesson, you will be able to distinguish public and private images; configure `imagePullSecrets` in the right namespace; run test Pods/Deployments; understand the effects of `imagePullPolicy` and node caching; trace authentication, authorization, network, TLS, tag, and CPU architecture errors; and know how to protect and rotate credentials used for pulling images.

## 1. How Does a Registry Participate in the Pod Startup Flow?

A **container registry** stores images as manifests and data layers (*layers*). An image reference typically consists of:

```text
registry.example.com/team/catalog:1.2.3
|------------------| |----------| |---|
      registry         repository   tag

registry.example.com/team/catalog@sha256:<digest>
                                           ^ content-based reference
```

Here, `registry.example.com` is an illustrative hostname, **not an existing registry**. A reference without a registry hostname, such as `nginx:stable-alpine`, is usually interpreted by the runtime as an image on Docker Hub according to the runtime's image name resolution rules.

| Concept | Meaning in Deployment |
| --- | --- |
| **Registry** | Server/service providing images, which may be public or require authentication |
| **Repository** | Image group by name, e.g., `team/catalog` |
| **Tag** | Version reference label, e.g., `1.2.3`; many registries allow tags to be overwritten |
| **Digest** | Identifier based on the image manifest's content; useful when deploying an exact verified artifact |
| **Pull** | Worker node fetches required metadata/layers to run the image |
| **Push** | Build/CI machine uploads the image to the registry; a separate operation and permission from pull |
| **Image cache** | Images/layers already on a node may be reused depending on pull policy |
| **`imagePullSecrets`** | Reference to a Secret holding registry credentials used by kubelet when pulling images |

### 1.1. Who Actually Pulls the Image?

```mermaid
sequenceDiagram
    participant O as Operator / CI
    participant A as kube-apiserver
    participant S as Scheduler
    participant K as Kubelet on node
    participant R as Container runtime
    participant G as Registry
    O->>A: kubectl apply -f workload.yaml
    A-->>O: Stores declaration in API
    S->>A: Binds Pod to an eligible node
    K->>A: Watches Pod and receives configuration
    K->>A: Reads imagePullSecrets references (if any)
    K->>R: Requests image preparation
    R->>G: Resolves image, authenticates, and pulls layers when needed
    G-->>R: Manifest + image layers
    R-->>K: Image is ready
    K->>R: Starts container
    K->>A: Updates Pod status / Events
```

This diagram is a logical model, not showing every internal CRI call or how the runtime manages cache. Two important points:

1. **Running `kubectl apply` on the operator's machine does not pull the image onto nodes.** The Kubernetes API accepts the desired state; pulling occurs on the node that will run the Pod.
2. **Logging into Docker on a laptop does not log worker nodes into the registry.** A laptop's Docker environment and the cluster's container runtime generally have separate configurations and credential stores.

Pulling also depends on DNS, proxy/NAT/egress, TLS certificates, registry permissions, version/tag/digest, CPU architecture, and cluster admission policies.

## 2. Preparing the Practice Environment

### 2.1. Prerequisites

- A working practice cluster, `kubectl` connected to the right context, and permissions to create namespaces, Deployments/Pods/ServiceAccounts/Secrets within your granted scope.
- Worker nodes have a network path to the test registry, including DNS, HTTPS port, and proxy/NAT if required by infrastructure.
- For a private registry: an **actually existing repository** and credentials with **pull/read** permission; nodes do not need push permission.
- A secure place to hold temporary credentials (such as a secrets manager or personal practice machine); avoid copying tokens into Git, chat, manifests, or logs.

Commands below use standard `kubectl` syntax. Snippets using `$VARIABLE`, `mktemp`, `printf`, and `rm` target a **Bash** shell on Linux/macOS/WSL; if running in PowerShell, adapt environment variable syntax and temporary directory handling accordingly.

Check the context before changing the cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
```

Create a dedicated namespace for the exercise (only if permitted and not yet existing):

```bash
kubectl create namespace image-lab

# Check part of the required permissions in the namespace
kubectl auth can-i create deployments -n image-lab
kubectl auth can-i create pods -n image-lab
kubectl auth can-i create secrets -n image-lab
```

`kubectl auth can-i` checks permissions of the current `kubectl` identity against the Kubernetes API; it **does not check** registry credentials or worker node egress capability. If creating the namespace or an operation is denied by cluster policy, use a practice namespace provided by an administrator and substitute it for `image-lab` in the commands; do not escalate permissions yourself.

## 3. Practice A — Pulling a Public Image

The goal is to confirm a Pod can be created, scheduled, and run an image from a public registry without needing a Secret.

### 3.1. Creating the Deployment

Save `public-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: public-web
  namespace: image-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: public-web
  template:
    metadata:
      labels:
        app: public-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          imagePullPolicy: Always
          ports:
            - containerPort: 80
              name: http
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
```

The example uses the `stable-alpine` tag for easy practice, yet **this tag can change over time**; when exact reproducibility of a release is needed, use an approved image and pin its digest. `imagePullPolicy: Always` instructs the runtime to verify the reference against the registry at container startup, though layers already present on the node can still be reused; it **does not mean re-downloading every byte** on every run.

Apply and wait for the workload to converge:

```bash
kubectl apply --dry-run=server -f public-web.yaml
kubectl apply -f public-web.yaml
kubectl -n image-lab rollout status deployment/public-web --timeout=120s
kubectl -n image-lab get deployment public-web
kubectl -n image-lab get pods -l app=public-web -o wide
kubectl -n image-lab get events --sort-by=.metadata.creationTimestamp
```

Expected: the Deployment has one `READY` replica, the Pod shows `READY 1/1`, and there are no pull error events. If a node lacks resources or the cluster enforces strict image/container security policies, the Pod may fail to run despite a valid manifest; rely on Events to identify the cause.

### 3.2. Verifying Which Image the Node Actually Ran

```bash
# View status of each container and pull/start events
kubectl -n image-lab describe pods -l app=public-web

# View image reference in spec and actual container imageID
kubectl -n image-lab get pods -l app=public-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{"spec: "}{.spec.containers[0].image}{"\n"}{"imageID: "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
```

The `imageID` field can display the digest/reference per the runtime; it helps verify the artifact actually run, though output formatting varies by environment. Events such as `Pulling`, `Pulled`, or `Container image ... already present on machine` (depending on configuration) help distinguish downloading from cache reuse.

**Verification limitation:** a Pod starting successfully when a node already caches the image does not prove the node can always pull the image from the registry in the future. With `IfNotPresent`, the runtime can skip contacting the registry if the image is already stored on the node. To test registry access, use an appropriate pull policy and review Events; for deeper diagnostics, test on a node without cache inside your test environment.

## 4. Practice B — Accessing a Private Registry Using imagePullSecret

Suppose an organization has a registry `registry.example.com` and an image pushed to `registry.example.com/training/web:1.0.0`. These names are **placeholders**: before running, replace them with a real registry, repository, and tag/digest you have permission to use.

### 4.1. Why Use a Secret of Type dockerconfigjson?

Kubernetes supports a `kubernetes.io/dockerconfigjson` Secret containing a `.dockerconfigjson` key formatted like a Docker config, for example:

```json
{
  "auths": {
    "registry.example.com": {
      "auth": "<base64-of-username:token>"
    }
  }
}
```

This **illustrates the format only**, not a valid credential file for deployment. Base64 data is only an encoding, **not security encryption**. Tokens should have pull-only permissions scoped to required repositories, short lifetimes, and a rotation plan. Secrets created in a namespace are used by Pods in the **same namespace** when properly referenced.

One way to create the Secret for the exercise is **reading a Docker config file that already holds valid credentials**:

```bash
kubectl -n image-lab create secret generic regcred \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure-path/docker-config.json
```

Replace the placeholder path with the **actual file path on the machine running `kubectl`**. The Docker config file must contain `auths` and authentication details usable by nodes. If Docker uses `credsStore`/`credHelpers`, credentials may live in the machine's password store **without being embedded in the config file**; copying `~/.docker/config.json` directly into a Secret may fail in that case. Best practice is generating a dedicated file for that exact registry and a pull-only account.

For a Bash exercise with the Docker CLI, one way to avoid passing a token directly on the `kubectl` command line is creating a **temporary** config and importing from the file:

```bash
# REGISTRY_USER and REGISTRY_TOKEN must be provided securely beforehand.
# Never write real tokens into examples, history, Git, or CI logs.
umask 077
REGISTRY_AUTH_DIR="$(mktemp -d)"

printf '%s' "$REGISTRY_TOKEN" | docker --config "$REGISTRY_AUTH_DIR" \
  login registry.example.com --username "$REGISTRY_USER" --password-stdin

kubectl -n image-lab create secret generic regcred \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson="$REGISTRY_AUTH_DIR/config.json"

# Remove only the temporary directory created for this exercise
rm -f "$REGISTRY_AUTH_DIR/config.json"
rmdir "$REGISTRY_AUTH_DIR"
```

This requires the Docker CLI to be available, the registry to allow token/password login, and the generated temporary file to store credentials under `auths`; if Docker is configured with a special credential helper, check how to export credentials before creating the Secret. Do not print `config.json`, base64-encoded Secret data, or tokens to the screen/CI logs. Use your organization's secret management solution if available.

**Scope note:** Secrets stored in Kubernetes are not automatically protected from anyone with permission to read Secrets. Restrict RBAC, protect encryption keys, and enable Secret encryption at rest in etcd per cluster policy; never commit Secrets holding credentials to a repository, even as base64-encoded YAML.

### 4.2. Checking That the Secret Exists Without Reading Credentials

```bash
kubectl -n image-lab get secret regcred
kubectl -n image-lab get secret regcred \
  -o jsonpath='{.type}'
```

The second output must be `kubernetes.io/dockerconfigjson`. Avoid running `kubectl get secret regcred -o yaml` in logs, shared docs, or livestreams because the data can be extracted and decoded.

### 4.3. Attaching imagePullSecret Directly to a Pod

Create `private-check.yaml` and **replace the placeholder image address** before applying:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-check
  namespace: image-lab
  labels:
    app: private-check
spec:
  imagePullSecrets:
    - name: regcred
  containers:
    - name: app
      image: registry.example.com/training/web:1.0.0
      imagePullPolicy: Always
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
```

`imagePullSecrets` lives under **`Pod.spec`**, at the same level as `containers`, not inside `containers[0]`. In a Deployment, the corresponding path is `Deployment.spec.template.spec.imagePullSecrets`. The Secret name must exist in the **Pod's namespace**, which in this example is `image-lab`.

Run and observe:

```bash
kubectl apply --dry-run=server -f private-check.yaml
kubectl apply -f private-check.yaml
kubectl -n image-lab get pod private-check -w
```

`-w` continuously watches until you stop it with Ctrl+C. Afterward:

```bash
kubectl -n image-lab describe pod private-check
kubectl -n image-lab get pod private-check \
  -o jsonpath='{.status.containerStatuses[0].imageID}'
kubectl -n image-lab get events \
  --sort-by=.metadata.creationTimestamp
```

If the Pod has a valid `imageID` and Events record a successful pull, image pulling succeeded. **This is different from the application running healthily:** a container can stop due to command, config, or dependencies right after the image is pulled. If the test image is a one-shot application, the Pod may terminate instead of staying `Running`.

### 4.4. Using a ServiceAccount to Reuse imagePullSecrets

When multiple Pods in the same namespace need the same registry, you can attach the Secret reference to a dedicated **ServiceAccount** instead of repeating `imagePullSecrets` in every Pod template. Save the following manifest as `registry-reader.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-reader
  namespace: image-lab
imagePullSecrets:
  - name: regcred
```

Apply:

```bash
kubectl apply -f registry-reader.yaml
kubectl -n image-lab get serviceaccount registry-reader -o yaml
```

Then a Pod can use it:

```yaml
spec:
  serviceAccountName: registry-reader
  containers:
    - name: app
      image: registry.example.com/training/web:1.0.0
```

The snippet above is only an **excerpt from a Pod spec**, not a complete manifest. ServiceAccount admission can inject the ServiceAccount's `imagePullSecrets` into **newly created Pods** if the Pod has not specified its own list. Modifying a ServiceAccount does not immediately update existing Pods; to apply changes, recreate Pods or roll out the Deployment per your organization's workflow. There is no need to alter the namespace's `default` ServiceAccount if only one application needs a private registry.

**Distinguish permissions:** `imagePullSecrets` supplies credentials to **pull images**; a Pod's ServiceAccount/RBAC defines permissions against the **Kubernetes API**. Those are two separate mechanisms. Some managed clusters use node identities or credential provider plugins for kubelet; check the provider's actual configuration rather than assuming cloud permissions inside a running container resolve image pulling before the container starts.

## 5. How Do You Use Self-Built Images?

A typical workflow includes:

1. **Build** the image from source with a Dockerfile, scan for vulnerabilities, and test.
2. **Tag** the image with the full address of the target registry.
3. **Push** from the build/CI machine using credentials with repository write permissions.
4. **Pull on worker nodes** using read-only credentials or an identity mechanism supported by the cluster.
5. **Deploy** the manifest with the verified tag/digest and monitor the rollout.

Illustrative Docker CLI syntax; repository and path must actually exist before running:

```bash
# Run in a project directory containing a Dockerfile
docker build -t registry.example.com/training/web:1.0.0 .
docker login registry.example.com
docker push registry.example.com/training/web:1.0.0
```

Do not share the same full push/delete token across both CI and the runtime cluster. Images running in Pods are fetched on **nodes**; `docker pull` succeeding on a laptop only verifies credentials and connectivity from that laptop.

### When Can Local Images Substitute for a Registry?

In test clusters, some tools let you load images directly from the development machine onto nodes, such as:

```bash
# Examples only when using the corresponding tool
kind load docker-image local-web:0.1 --name <kind-cluster-name>
minikube image load local-web:0.1
```

After loading the image, a Pod can use `image: local-web:0.1` with `imagePullPolicy: IfNotPresent` to use the node's cache. These commands **do not test** network paths to a registry or pull credentials; a Pod can still fail if scheduled onto another node lacking the image, or if `imagePullPolicy: Always` forces the runtime to query a registry that does not host the local image. For scenarios evaluating registry access, use a real registry.

## 6. Choosing imagePullPolicy and Managing Cache Appropriately

| `imagePullPolicy` | Basic Behavior | When to Use / Watch Out For |
| --- | --- | --- |
| `Always` | Every time a container starts, kubelet tells the runtime to verify the image reference; layers matching by digest can be reused | Useful when tags may change or to enforce registry checks; does not eliminate network/auth failures |
| `IfNotPresent` | Pulls only when the matching image is not yet on the node | Reduces registry calls when cached; can mask auth errors or differences across nodes |
| `Never` | Does not pull from a registry; uses only images already on the node | Useful for offline labs with preloaded images; missing images cause startup failures |

If `imagePullPolicy` is omitted, Kubernetes typically defaults to `Always` when the tag is `latest` or unspecified, and `IfNotPresent` for non-`latest` tags or digest references. Defaults are applied **when the object is created**; changing a tag later does not necessarily change an already-set `imagePullPolicy`.

**Recommendation for workloads requiring reproducibility:** reference verified images by digest, e.g., `registry.example.com/training/web@sha256:<actual-digest>`. Tags help humans understand versions, but do not guarantee immutable contents if the registry allows overwriting tags. Update digests through a controlled deployment pipeline instead of silently overwriting the same tag; track image provenance and vulnerability scan results.

**Do not confuse three status layers:**

- `Pod.status.phase` may remain `Pending` while the image has not finished pulling.
- The `STATUS` column of `kubectl get pods` may display specific reasons like `ErrImagePull` or `ImagePullBackOff`.
- `Deployment.status` tracks ready/available replicas; the Deployment existing or `apply` succeeding does not prove the image was pulled and the app can serve traffic.

## 7. Diagnosing Image Pull Failures

Start from **Pod Events** and the image reference, then check the registry, node, and security config. Do not repeatedly recreate Secrets or increase replicas before knowing the error class.

### 7.1. Basic Investigation Commands

```bash
kubectl -n image-lab get pods -o wide
kubectl -n image-lab describe pod private-check
kubectl -n image-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n image-lab get pod private-check \
  -o jsonpath='{.spec.containers[*].image}'
kubectl -n image-lab get pod private-check \
  -o jsonpath='{.spec.imagePullSecrets[*].name}'
```

These commands show which node the Pod was assigned to, which image it is trying to pull, and whether `regcred` is referenced. **You do not need to read token values** to diagnose most common failures.

| Symptom/Events | Possible Causes | Verification and Remediation |
| --- | --- | --- |
| `ErrImagePull` then `ImagePullBackOff` | Initial pull failure; kubelet applies backoff on retries | Read `Events` details for the root error; fix the issue and observe the next retry |
| `unauthorized`, HTTP 401 | Missing/wrong credentials, expired token, or mismatched auth config | Check Secret type, same namespace, registry host, and token validity |
| `denied`, `forbidden`, HTTP 403 | Identity may be valid but lacks repository permissions | Check pull/read permissions, org policies, and account/repository access |
| `manifest unknown`, `not found`, HTTP 404 | Wrong repository or tag/digest; some registries hide unauthorized resources as 404 | Match image reference against actual artifact in registry, verify permissions |
| `FailedToRetrieveImagePullSecret` | Referenced Secret missing or inaccessible | Check Secret name, namespace, Pod spec, and ServiceAccount admission |
| `x509: certificate signed by unknown authority` | Node/runtime does not trust the registry's TLS certificate | Configure trusted CA per runtime/node guide, or fix certificate chain |
| `no such host`, DNS lookup failed | Node cannot resolve registry hostname | Check DNS from node network, CoreDNS if relevant, and upstream DNS |
| `i/o timeout`, `connection refused` | Registry unreachable from node, wrong proxy/firewall/NAT/egress | Test route and HTTPS from the worker node network, not just a laptop |
| HTTP 429 / rate limit | Registry enforces pull rate limits | Check rate limit policy, proper credentials, cache/mirror, and rollout frequency |
| `no matching manifest for linux/arm64` (or other arch) | Image lacks variant for the node's architecture | Check node architecture and multi-platform manifest list |
| `ErrImageNeverPull` | `Never` policy used while node lacks the image | Preload the right image on the node or change pull policy/image reference |
| Image pulled yet `CrashLoopBackOff` | Process/container error after pull, not a registry error | Inspect `kubectl logs`, entrypoint, config, probes, and resource limits |
| `ImagePolicyWebhook`/admission denied | Security policy blocks image/tag/signature/registry | Check admission error and use an image compliant with approved policy |

To view node architecture, run:

```bash
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,ARCH:.status.nodeInfo.architecture,OS:.status.nodeInfo.operatingSystem,CRI:.status.nodeInfo.containerRuntimeVersion
```

### 7.2. Three Typical Failure Cases

**Case A — Secret exists yet pull fails:** The Pod in namespace `image-lab` references `regcred`, but the Secret only exists in `default`. Running `kubectl get secret regcred` without `-n` can mislead. Check `kubectl -n image-lab get secret regcred`, then create the credential in the right namespace via an approved procedure.

**Case B — One node works, another reports 401:** The Pod on the first node uses an already cached image under `IfNotPresent`, while the Pod on the second node must contact the registry and fails. Check `imagePullPolicy`, Events per Pod/node, and actual registry permissions. One `Running` Pod does not prove the cluster-wide pull configuration is valid.

**Case C — Image pulled successfully yet Service has no Ready endpoints:** This is a failure **after image pull**: wrong startup command, container crash, or failing readiness probe. Inspect `kubectl describe pod`, `kubectl logs`, and Service labels/selectors before changing registry credentials.

## 8. Security Principles for Operating with Registries

1. **Minimize permissions and secret scope:** use pull-only tokens for runtime, scoped by repository and expiration; keep CI push tokens separate.
2. **Protect credentials across their entire lifecycle:** import via a secret manager or access-controlled temporary files; never place them into source manifests, command history, screenshots/logs, or shared Docker config files. Enable Secret encryption at rest in etcd and enforce RBAC per org policy.
3. **Use HTTPS and valid certificates:** fix CA/trust at the registry and node level when using an internal CA. Avoid disabling TLS verification or configuring insecure registries just to bypass `x509` errors.
4. **Restrict allowed registries:** combine admission policies, vulnerability scanning, image provenance, and signatures where supported; maintain version update workflows.
5. **Reproducible deployments:** pin digests or enforce immutable tags; record image digests, CI results, and manifest versions for each release.
6. **Verify pull capability across nodes:** account for CPU architecture, cache, egress, DNS, proxy, and CA trust differences across node pools; never verify only on a laptop.
7. **Monitor operational signals:** alert on `ImagePullBackOff` Pod counts, registry errors, rising pull latency, rate limits, and expiring tokens; assess impact before rotating credentials.

### 8.1. Rotating imagePullSecrets

A controlled procedure includes: creating new minimal-privilege credentials in the registry; creating a new Secret such as `regcred-v2` in the right namespace; updating `imagePullSecrets` in the Deployment's **Pod template** or the ServiceAccount used by new Pods; rolling out Pods via rolling update; verifying pulls on eligible nodes; and then revoking the old token and deleting the old Secret once confirmed unused.

For a standalone Pod, many parts of `spec` are immutable; the practical approach is **recreating the Pod** with the new Secret. For a Deployment, updating `spec.template` alters the Pod template and enables a controlled rollout. Merely changing the contents of an existing Secret will not cause running containers to re-pull images; plan when new Pods start and how transitions occur.

In a practice session with no long-term dependencies, you can remove test objects after verification:

```bash
kubectl -n image-lab delete pod private-check --ignore-not-found
kubectl -n image-lab delete deployment public-web --ignore-not-found
kubectl -n image-lab delete serviceaccount registry-reader --ignore-not-found
kubectl -n image-lab delete secret regcred --ignore-not-found
```

Only delete the `image-lab` namespace if you **created it specifically** for this exercise, verified it contains no one else's resources, and have no data left to keep:

```bash
kubectl delete namespace image-lab
```

## 9. Self-Check Exercises

1. Why does `docker login` succeeding on your laptop not guarantee Pods in a cluster can pull private images?
2. Where in a Pod must `imagePullSecrets` be declared, and which namespace must the Secret live in?
3. Why can the `stable-alpine` tag with `imagePullPolicy: IfNotPresent` produce inconsistent results across two nodes?
4. A Pod reports `ImagePullBackOff` and Events record `x509: certificate signed by unknown authority`. Which layer should be fixed? Should TLS verification be disabled?
5. When should you create a ServiceAccount with `imagePullSecrets` rather than repeating the configuration in every Pod?
6. If `imageID` is populated yet the Pod repeatedly enters `CrashLoopBackOff`, what is the next investigation step?
7. Explain the difference between credentials used for `docker push` in CI and credentials used to pull images on worker nodes.

**Answer hints:** (1) Nodes use their own runtime, network, and credentials. (2) Inside `Pod.spec` or `Deployment.spec.template.spec`, referencing a Secret in the **same namespace**. (3) Differing caches can leave one node running an older image while another pulls a newer build. (4) Inspect the certificate chain and CA trust of the registry/nodes; do not disable TLS. (5) When multiple workloads share the same pull setup and centralized management within an appropriate scope is desired. (6) Check logs, command, config, resources, and probes since the image has already been pulled. (7) CI needs write permissions to publish artifacts; runtime only needs read permissions to run.

**Chain to remember:** **Manifest → Pod assigned to node → kubelet/CRI inspects image → authenticate and reach registry → pull or reuse cache → start container → update Pod status.** Always verify each stage via Pod spec, Events, `imageID`, and Ready conditions to pinpoint whether an error belongs to **registry**, **scheduling**, **runtime**, or **application**.
