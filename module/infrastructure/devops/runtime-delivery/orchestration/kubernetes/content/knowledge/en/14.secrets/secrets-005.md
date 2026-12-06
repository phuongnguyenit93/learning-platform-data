# ImagePullSecrets for Authenticating with Private Registries

## 1. Why Does a Pod Fail to Pull an Image Even with a Valid Manifest?

An operations team deploys a Deployment using image `registry.example.invalid/team/api:1.0.0`. The Kubernetes API server accepts the manifest, the Deployment/ReplicaSet creates the Pod, yet the Pod stays `Pending` and `kubectl get pods` shows `ErrImagePull` or `ImagePullBackOff`. The root cause may not lie in application code or readiness probes: **the node running the Pod cannot pull the container image from the registry**.

If the registry requires authentication, kubelet and the container runtime need an authorized credential to fetch the image. An **ImagePullSecret** is the standard way to supply registry credentials for image pulls via a Kubernetes Secret.

This lesson belongs to the **Secret** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, focusing on deploying, updating, monitoring, and troubleshooting Kubernetes workloads by desired state. The concepts connect directly to Pods, Deployments, ReplicaSets, ServiceAccounts, RBAC, scheduling, and network connectivity from nodes to registries.

After this lesson, you will be able to:

1. Describe the kubelet → container runtime → private registry flow and the role of `imagePullSecrets`.
2. Explain `kubernetes.io/dockerconfigjson` Secrets, the `.dockerconfigjson` key, and the Docker `auths` JSON structure.
3. Create an ImagePullSecret from test credentials, a Docker config file, or a secret-management pipeline **without putting real credentials in repositories or logs**.
4. Attach the Secret directly on a Pod template or via a ServiceAccount in the same namespace, and understand inheritance timing.
5. Read Events to distinguish missing Secrets, expired tokens, wrong image/tag, registry DNS/TLS issues, and connectivity limits.
6. Design credential rotation, least-privilege RBAC, image caching controls, and safe rollout verification.
7. Practice creating a Secret with **dummy** data, validating a Pod manifest with dry-run, and—if a valid lab registry is available—running a Pod using a private image.

**Safety rule:** All registry names under `example.invalid` in this lesson are **non-usable placeholder endpoints**. Never copy real credentials into examples, shell history, Git, tickets, or debugging replies. Commands using dummy secrets only illustrate structure; they **cannot** authenticate against a real registry.

## 2. Where Does Image Pulling Happen in Kubernetes?

When a Deployment requests a new Pod, each participating component has a distinct responsibility:

```mermaid
sequenceDiagram
    participant U as Deployer
    participant API as API server
    participant S as Scheduler
    participant K as Kubelet on node
    participant R as Container runtime
    participant Reg as Private registry
    U->>API: Apply Deployment referencing imagePullSecrets
    API->>S: Unscheduled Pod
    S->>API: Bind Pod to node
    API-->>K: Pod spec and Secret reference
    K->>API: Fetch referenced Secret data
    K->>R: Pull image with valid credentials
    R->>Reg: Request image manifest/layers over TLS
    Reg-->>R: Allow or deny
    R-->>K: Image ready or pull error
    K->>K: Create container if pull succeeds
    K->>API: Update Pod status and Events
```

In this flow:

- **API server** stores the Pod and Secret, but does not execute the program inside the image.
- **Scheduler** selects a node based on resources and placement constraints; it does not authenticate to registries on kubelet's behalf.
- **Kubelet and the container runtime on the node** perform the image pull. Consequently, a node CA or DNS issue can cause pulls to fail even when `docker pull` succeeds on your laptop.
- **Registry** verifies credentials, repository/tag/digest, and corresponding pull permissions.
- Only once the image is pulled and the container runs do application health probes matter. Readiness/liveness probes cannot fix authentication failures at the image-pull step.

### 2.1. Do Not Confuse In-Pod Secrets with Registry Access Permissions

There are at least four distinct mechanisms/capabilities:

| Mechanism | What Is It Used For? | What Does It Not Do Automatically? |
| --- | --- | --- |
| `spec.imagePullSecrets` | Supplies Secret references to kubelet when pulling images | Does not inject registry tokens into the app's environment |
| `env.valueFrom.secretKeyRef` | Injects a Secret key as an environment variable inside a container | Does not help kubelet authenticate to registries before the container starts |
| Secret volume / CSI secret provider | Presents data needed by the application or authorized tasks | Does not replace `imagePullSecrets` |
| `serviceAccountName` and RBAC | Defines the workload's Kubernetes API identity/rights and ServiceAccount settings | Does not grant private registry pull permissions by default |

The same Kubernetes Secret can be misused if attached directly to the app. For credentials intended solely for **image pulling**, keep them as ImagePullSecrets and do not mount them into containers unless the application actually needs to read them.

### 2.2. Namespace Is a Critical Constraint

A Pod in namespace `registry-lab` must reference an ImagePullSecret **in the same namespace**. A identically named Secret in `default` is not automatically searched or substituted. This is a very common cause of `FailedToRetrieveImagePullSecret`.

When investigating, always gather together:

```text
cluster/context
namespace
Pod or Pod template
image name (registry host:port / repository / tag or digest)
spec.imagePullSecrets
Secret type and name
ServiceAccount in use
node assigned by the scheduler
```

This set of facts forms your "trace map" before blaming a bad password.

## 3. Docker Registry Secrets and the `.dockerconfigjson` Structure

Kubernetes supports Secrets of type **`kubernetes.io/dockerconfigjson`** to carry credentials in Docker config JSON format. Some clusters still accept the legacy `kubernetes.io/dockercfg` type, but new workflows should prefer `dockerconfigjson` unless compatibility requires otherwise.

Illustrative example **containing exclusively dummy credentials**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: pull-demo
  namespace: registry-lab
type: kubernetes.io/dockerconfigjson
stringData:
  .dockerconfigjson: |
    {
      "auths": {
        "registry.example.invalid": {
          "username": "demo-user",
          "password": "not-a-real-token",
          "auth": "ZGVtby11c2VyOm5vdC1hLXJlYWwtdG9rZW4="
        }
      }
    }
```

In the example, `auth` is the base64 representation of `username:password`. **Base64 is not cryptographic encryption**: the original value is trivially recoverable; it is merely an encoding format for transmitting/storing data in JSON.

**Do not apply this illustrative manifest to production.** It illustrates the required key and JSON schema, not a credential issuance workflow. In production, real credentials must be managed via a secret manager or controlled, audited provisioning pipeline.

### 3.1. Distinguishing `stringData` and `data`

| Field | How It Is Declared | How Kubernetes Processes It |
| --- | --- | --- |
| `stringData` | **Plaintext string** value in YAML | API server converts it into Secret byte data when storing; write-only in the API |
| `data` | **Base64** string value | API server decodes and stores it as Secret bytes |
| `.dockerconfigjson` | Required key for `kubernetes.io/dockerconfigjson` Secrets | Content must be parseable JSON; API validation **does not verify** whether pull credentials are valid |
| `type` | Must be `kubernetes.io/dockerconfigjson` for this mechanism | An `Opaque` Secret is not equivalent to Docker-format image pull credentials |

Do not confuse the two base64 layers: Docker config JSON itself may hold a base64 `auth` field; when the JSON is stored under `Secret.data[".dockerconfigjson"]`, the entire JSON is base64-encoded again for the Kubernetes API representation. Neither layer **provides secret encryption**.

### 3.2. `auths`, Registry Endpoints, and Repositories

Registry references commonly take forms like:

```text
registry.example.invalid/team/web:1.0.0
registry.example.invalid:5000/team/web:1.0.0
registry.example.invalid/team/web@sha256:<digest>
```

Kubelet and the container runtime must match the requested registry to the right credential entry. Compare **host, port, and path** against your actual configuration: `registry.example.invalid` and `registry.example.invalid:5000` are not automatically treated as the same endpoint. Some setups support path-based or registry-specific matching rules; never add wildcards without understanding their semantics and permission scope.

A registry repository/namespace path **differs** from a Kubernetes namespace. A registry account allowed to pull `team/web` cannot automatically pull `other-team/db`, even if the Kubernetes Secret sits in the same namespace.

### 3.3. Never Blindly Import Personal Docker Configs

`~/.docker/config.json` may contain:

- `auths`: per-registry credentials or related metadata.
- `credsStore` / `credHelpers`: Docker CLI settings that delegate credential retrieval to a local helper.

A Kubernetes Secret built solely from a file containing `credsStore` with **no usable inline auth** may be valid JSON yet **lack enough information for nodes to authenticate to the registry**. Kubernetes kubelet does not run local developer Docker credential helpers by default.

**Never upload your entire `~/.docker/config.json` to a cluster** if it holds credentials for multiple unrelated registries. Create credentials **scoped strictly to the needed registry/repository and environment**, using short-lived tokens or read-only robot accounts.

## 4. Creating an ImagePullSecret: Demo, Secure Files, and Automation

### 4.1. Method A — `kubectl create secret docker-registry` (Demo with Dummy Values)

To learn the syntax, use placeholders **with no login capability**:

```bash
kubectl --context=kind-lab-k8s -n registry-lab create secret docker-registry pull-demo \
  --docker-server=registry.example.invalid \
  --docker-username=demo-user \
  --docker-password=not-a-real-token
```

This introduces `type: kubernetes.io/dockerconfigjson` and the `.dockerconfigjson` key. The resulting Secret contains dummy data and **cannot pull real images**.

For **real credentials**, avoid passing tokens/passwords via `--docker-password` on the command line because they can be recorded in shell history, CI logs, process listings, or command telemetry. Never pass real passwords through examples in chat or documentation.

### 4.2. Method B — Creating from a Securely Provisioned Docker Config JSON

Suppose a pipeline or secret manager provisions a **dedicated Docker config JSON file** holding only the needed auth at a protected path `/secure/registry/pull-config.json`. This file must be valid Docker config JSON with appropriate `auths`, not a raw standalone token file.

```bash
kubectl --context=kind-lab-k8s -n registry-lab create secret generic pull-credential \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure/registry/pull-config.json
```

Advantage: the credential stays out of `--docker-password` command arguments. However, **the source file and generating system still contain secrets**: never commit the file, never put it in shared directories, restrict read permissions, and clean it up per policy.

You can use an equivalent `kubectl create secret docker-registry ... --from-file=...` form where CLI/file inputs match; the key goal is creating a Secret of the **right type** with key `.dockerconfigjson` and JSON readable by kubelet.

### 4.3. Method C — Managed via Secret Manager / External Secrets / CSI / Pipeline

In production, a common pattern is:

```mermaid
flowchart LR
    IAM["Registry: pull-only robot account / token"] --> M["Controlled secret manager"]
    M --> Sync["Secure sync controller/pipeline"]
    Sync --> KS["Kubernetes Secret in same namespace"]
    KS --> K["Kubelet uses on image pull"]
    K --> REG["Private registry"]
    Deploy["Deployment Pod template"] --> KS
```

Required components:

1. Registry credentials issued strictly with **read/pull** permissions and governed by expiry/rotation policies.
2. Credential sync mechanism scoped to the right namespace with least-privilege Kubernetes RBAC.
3. Secret configured with `type: kubernetes.io/dockerconfigjson` and a valid `.dockerconfigjson` key.
4. Deployment/ServiceAccount referencing the **exact Secret name**.
5. Rotation, revocation, auditing, and overlap transition procedures.
6. Verification that real workloads pull with the new credential before deleting the old credential.

Different secret managers use their own CRDs/fields and sync behaviors. This lesson does not assume External Secrets Operator or any specific plugin is preinstalled.

### 4.4. Distinguishing Creation from Consumption

`kubectl create secret ...` only creates the Secret in the API server. **No Pod automatically receives that Secret simply because it is named `pull-credential`.** It must be attached via `spec.imagePullSecrets` or the chosen ServiceAccount.

Likewise, `kubectl create secret docker-registry` can succeed even if the registry host is wrong, the token is expired, or the image does not exist. Real authentication is only proven when kubelet pulls **a genuinely private image requiring registry authorization**.

## 5. Attaching ImagePullSecrets Directly to Pods or Deployments

### 5.1. Pod-Level Reference

A Pod using a private image and Secret `pull-credential`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-image-test
  namespace: registry-lab
spec:
  restartPolicy: Never
  imagePullSecrets:
    - name: pull-credential
  containers:
    - name: worker
      image: registry.example.invalid/lab/busybox:1.36
      imagePullPolicy: Always
      command: ["/bin/sh", "-c"]
      args:
        - "echo image-pull-success; sleep 300"
```

**This is a skeleton manifest for learning, not a runnable workload until you substitute a real registry, image, and credentials.** The `example.invalid` domain will not resolve to a real registry. When testing with a real lab registry, ensure the repository holds an image compatible with `/bin/sh`, such as an authorized mirror of BusyBox.

Prerequisites:

- Pod and Secret reside in the same namespace `registry-lab`.
- `imagePullSecrets[].name` matches the Secret name.
- The Secret holds credentials matching the registry being pulled.
- Nodes can reach the registry's DNS, network, and TLS endpoint.
- The credential has pull permission for the **specific repository/tag/digest**.
- The image exists and matches node OS/architecture, admission policies, and container runtime.

### 5.2. For Deployments, Place It in the Pod Template

In a Deployment, the field does not go directly under `Deployment.metadata` or `Deployment.spec`, but under **`Deployment.spec.template.spec.imagePullSecrets`**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: private-web
  namespace: registry-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: private-web
  template:
    metadata:
      labels:
        app: private-web
    spec:
      imagePullSecrets:
        - name: pull-credential
      containers:
        - name: web
          image: registry.example.invalid/team/web:1.0.0
          imagePullPolicy: Always
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
```

Here:

- The Deployment controller/ReplicaSet creates two Pods from the template.
- Kubelet on each node uses the referenced Secret when pulling images.
- If pulling fails, the Pod may never start a container, so `kubectl logs` has no application logs yet.
- Editing `imagePullSecrets` in the **Pod template** alters `spec.template`, triggering a rolling update. Changing Secret data alone does not make the Deployment create new Pods.

### 5.3. One Pod Using Multiple Secrets When Needed

```yaml
spec:
  imagePullSecrets:
    - name: registry-team-a
    - name: registry-shared
```

Each Secret can contain credentials for one or more registries. This is not a wildcard permission booster: credentials inside each Secret still govern which repositories can be pulled. Avoid placing too many credentials in one namespace, as that widens exposure if Pod creation or Secret read rights are abused.

**Never specify a Secret name from another namespace:** the API accepts only a Secret name here, not `other-namespace/pull-credential`.

## 6. Attaching via ServiceAccount: Suitable for Multiple Workloads in One Namespace

If several Pods pull from the same registry, `imagePullSecrets` can be set on a dedicated **ServiceAccount**. When a new Pod uses that ServiceAccount and does not define its own image pull secrets list, ServiceAccount admission can populate the ServiceAccount's list onto the Pod at creation time.

### 6.1. Dedicated ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-puller
  namespace: registry-lab
imagePullSecrets:
  - name: pull-credential
```

New Pod selecting the ServiceAccount:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: via-service-account
  namespace: registry-lab
spec:
  serviceAccountName: registry-puller
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/lab/busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - "echo registry-auth-test; sleep 300"
```

`automountServiceAccountToken: false` is recommended when the Pod **does not need Kubernetes API access**. Disabling ServiceAccount token mounts into containers **is separate** from kubelet using the ServiceAccount's ImagePullSecret to pull images. Do not remove `automountServiceAccountToken: false` just to pull private images.

### 6.2. Inheritance Behaviors to Know

1. The ServiceAccount must exist **in the same namespace** as the Pod.
2. The Pod must reference the right `serviceAccountName` (or use the namespace's default ServiceAccount per policy).
3. The `imagePullSecrets` list is applied when the **Pod is created**; modifying the ServiceAccount later does not automatically update already-existing Pods.
4. If a Pod declares its own `spec.imagePullSecrets`, **do not assume Kubernetes automatically merges** all ServiceAccount Secrets into it. Inspect the **actual admitted Pod object** to see the final list kubelet will use.
5. In Deployments, to have all new replicas inherit the ServiceAccount, set `serviceAccountName` inside `spec.template.spec`.
6. Never casually attach Secrets to the `default` ServiceAccount in production namespaces for convenience: that grants registry credentials to every new Pod defaulting to it.

To inspect a Pod after creation:

```bash
kubectl --context=kind-lab-k8s -n registry-lab \
  get pod via-service-account \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.imagePullSecrets[*].name}{"\n"}'
```

This checks references **without printing Secret contents**.

### 6.3. Do Not Confuse RBAC with Registry Permissions

A ServiceAccount **does not need RBAC `get secrets`** just for `imagePullSecrets` to work normally. Kubelet fetches the referenced Secret through node/API authorization; the Pod does not call the API server to read the Secret itself.

Conversely, anyone with Pod creation rights in a namespace may be able to request image pulls using Secrets present in that namespace depending on cluster policies. Therefore, the security boundary is not merely "who has `get secrets`"; you must also control Pod/Deployment creation rights, allowed ServiceAccounts, admission policies, and registry credential scopes.

## 7. `imagePullPolicy` and Caching: Why a Running Pod Does Not Prove Valid Auth

Kubelet and the container runtime may already cache images on a node. Outcomes depend on `imagePullPolicy` and whether registry authentication is exercised when a pull is required.

| Policy | General Behavior | Risk of Misinterpretation |
| --- | --- | --- |
| `Always` | Whenever starting a container, kubelet queries the registry to resolve the image; cached layers/digests may be reused | May not re-download every layer, yet typically interacts with the registry |
| `IfNotPresent` | If the image is already cached locally, uses it without pulling | A Pod running on node A does not prove credentials still work on node B where the image isn't cached |
| `Never` | Uses only images already present on the node | Cannot be used to verify an ImagePullSecret against a registry |

When `imagePullPolicy` is omitted at object creation, Kubernetes applies tag-based defaults (e.g., `:latest` or omitted tag typically defaults to `Always`; other tags typically default to `IfNotPresent`). Defaults are applied when creating the Pod/Pod template per API rules and **should not be assumed to change automatically** if you later edit the tag.

**In private registry verification labs**, use `imagePullPolicy: Always` to ensure kubelet checks the registry per runtime mechanics, while remembering that node caches and credential providers can still influence outcomes. Stronger proof requires an **authentically private** image lacking anonymous pull access, verified alongside Pod Events and registry audit logs when available.

### 7.1. Tags and Digests

Examples:

```text
registry.example.invalid/team/web:1.0.0
registry.example.invalid/team/web@sha256:<digest>
```

Tags can be overwritten to point to different image contents if the registry allows it. Digests pinpoint exact image contents; pinning by digest improves reproducibility and supply-chain traceability. However, **digests do not bypass authentication**: nodes still need valid credentials to fetch manifests/layers of a private image.

Avoid changing image tags or semantics while purely testing credentials, as introducing another variable makes failures harder to isolate.

### 7.2. Alternative Ways Nodes Obtain Credentials

ImagePullSecrets are one mechanism, not the only option. In platform-managed clusters, nodes and container runtimes may use:

- Kubelet credential provider plugins fetching dynamic tokens from configured systems.
- Node identities or managed Kubernetes/cloud registry integrations.
- Node-level registry authentication managed by the platform team.

When node-level auth is configured, Pods can pull private images without declaring ImagePullSecrets. Before scattering extra Secrets, check your cluster's design. However, **never** treat standard Kubernetes ServiceAccount RBAC as direct registry access without an explicit integration mechanism.

## 8. Lab A: Creating and Inspecting a Secret Using Dummy Credentials

This section can be run on a lab cluster **without a real private registry**. Its goal is practicing **Secret type, namespace, references, and dry-run**, not achieving a live login.

### 8.1. Prerequisites and Cluster Verification

You need permissions to create Namespaces, Secrets, and ServiceAccounts; running dry-runs on a Pod manifest also requires appropriate cluster permissions. Examples assume context `kind-lab-k8s`: **replace it with your verified lab context**. Never run these commands against production.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace registry-lab
```

If `registry-lab` already exists, verify ownership and existing resources before using it. Never overwrite someone else's namespace just due to a name collision.

### 8.2. Create a Validly Formatted Dummy Secret

Use only the **public fake values** below:

```bash
kubectl --context=kind-lab-k8s -n registry-lab create secret docker-registry pull-demo \
  --docker-server=registry.example.invalid \
  --docker-username=demo-user \
  --docker-password=not-a-real-token
```

This creates a Kubernetes Secret of the exact registry data type. It does not contact the registry. If `AlreadyExists` appears, stop and inspect the existing object; do not overwrite a Secret managed by someone else.

Check metadata/type **without printing secret data**:

```bash
kubectl --context=kind-lab-k8s -n registry-lab \
  get secret pull-demo \
  -o jsonpath='{.metadata.name}{"\n"}{.type}{"\n"}'
kubectl --context=kind-lab-k8s -n registry-lab get secrets
```

Expected type is `kubernetes.io/dockerconfigjson`. `kubectl get secrets` shows name, type, number of data keys, and age **without displaying values directly**.

**Do not practice by running** `kubectl get secret pull-demo -o yaml` and pasting it into tickets; `data` still holds decodable encoded credentials. Even in a lab, build minimal-exposure inspection habits.

### 8.3. Reference Directly in a Pod, Running Dry-Run Only

Save `private-image-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-image-test
  namespace: registry-lab
  labels:
    app.kubernetes.io/name: image-pull-lab
spec:
  restartPolicy: Never
  imagePullSecrets:
    - name: pull-demo
  containers:
    - name: worker
      image: registry.example.invalid/lab/busybox:1.36
      imagePullPolicy: Always
      command: ["/bin/sh", "-c"]
      args:
        - "echo private-image-pulled; sleep 300"
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Validate **without creating the Pod**:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=client -f private-image-pod.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server -f private-image-pod.yaml
```

Server-side dry-run verifies API/schema/admission checks, **but does not pull images or test registry tokens**. Lab A **stops at dry-run** to avoid deliberately creating Pods that fail DNS lookup on `example.invalid`.

### 8.4. Create a ServiceAccount and Inspect Inheritance Config

Save `registry-puller-sa.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-puller
  namespace: registry-lab
imagePullSecrets:
  - name: pull-demo
```

On the lab cluster only:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f registry-puller-sa.yaml
kubectl --context=kind-lab-k8s apply -f registry-puller-sa.yaml
kubectl --context=kind-lab-k8s -n registry-lab \
  get serviceaccount registry-puller -o yaml
```

In a Pod template using that ServiceAccount, configure:

```yaml
spec:
  serviceAccountName: registry-puller
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/lab/busybox:1.36
```

This is a **Pod spec excerpt**, not a complete Pod manifest. When creating an actual Pod from it, inspect the Pod's `spec.imagePullSecrets` to confirm the list was populated from the ServiceAccount. Do not apply Pods pointing to the dummy hostname in Lab A.

### 8.5. Check Permissions Before Acting

```bash
kubectl --context=kind-lab-k8s -n registry-lab auth can-i get secrets
kubectl --context=kind-lab-k8s -n registry-lab auth can-i create secrets
kubectl --context=kind-lab-k8s -n registry-lab auth can-i create pods
kubectl --context=kind-lab-k8s -n registry-lab auth can-i patch deployments
```

These return `yes/no` regarding RBAC/authorization for the **caller running the commands**, not the registry pull rights of the registry token. If `no`, ask an authorized owner to perform the action; never grant yourself `cluster-admin` to bypass policy.

## 9. Lab B (Optional): Verifying Pulls Against a Real Lab Private Registry

Do this section only when you have a **valid test registry**, an image pushed to it, a read/pull-scoped token/robot account, and cluster nodes able to reach the registry. A real registry is not required to complete Lab A.

### 9.1. Security Preparation Outside the Repository

Have the platform team or secret manager provide a Docker config JSON file **solely for the lab registry**. Do not share credential contents with others, print the file to the console, or commit it to a repository.

Example path of a protected file provided by a pipeline:

```text
/secure/registry/pull-config.json
```

Replace with the actual authorized path in your environment, then create the Secret. If you already created `pull-demo` with dummy credentials, **choose a new name** to avoid confusion:

```bash
kubectl --context=kind-lab-k8s -n registry-lab create secret generic pull-credential \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure/registry/pull-config.json
```

Never run `cat` or `kubectl get secret -o yaml` to "verify" the token. Verify type and name as in Lab A; if the source file only contains `credsStore` without usable auth, fix the **credential source** rather than assuming Secret creation proves registry auth.

### 9.2. Update the Pod Manifest for the Real Lab Image and Secret

In `private-image-pod.yaml`:

- Change `imagePullSecrets[].name` to `pull-credential`.
- Change `image` to a real repository/tag or digest on the lab registry reachable by nodes.
- Ensure the image contains `/bin/sh` and `sleep` if keeping the sample `command`; otherwise adjust the keepalive command appropriately.
- Ensure nodes trust the registry's TLS certificate and have network connectivity to the endpoint.

Once the real registry is ready, apply:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f private-image-pod.yaml
kubectl --context=kind-lab-k8s apply -f private-image-pod.yaml
kubectl --context=kind-lab-k8s -n registry-lab \
  get pod private-image-test -o wide
kubectl --context=kind-lab-k8s -n registry-lab \
  describe pod private-image-test
```

When the image pull succeeds and the container becomes Ready:

```bash
kubectl --context=kind-lab-k8s -n registry-lab \
  wait --for=condition=Ready pod/private-image-test --timeout=180s
kubectl --context=kind-lab-k8s -n registry-lab \
  logs pod/private-image-test -c worker --tail=20
```

Expected indicators: Pod Events show pull/pulled/created/started steps depending on caching and runtime; container logs include `private-image-pulled`. This provides practical evidence of an image pull, though you must still account for image caching and check registry audit logs if you need **proof** that the new credential was actively used.

### 9.3. Observing Pull Failures

If the Pod hits `ErrImagePull` or `ImagePullBackOff`:

```bash
kubectl --context=kind-lab-k8s -n registry-lab \
  describe pod private-image-test
kubectl --context=kind-lab-k8s -n registry-lab \
  get pod private-image-test -o yaml
kubectl --context=kind-lab-k8s -n registry-lab \
  get secret pull-credential -o jsonpath='{.type}{"\n"}'
```

`get pod -o yaml` shows the Secret **name** and container status without containing Secret values. Still, review output before sharing in case internal metadata is sensitive.

**Do not rely on `kubectl logs` before the image pulls:** the container has not been created yet, so there are typically no application logs. Events and pull status messages are the right starting point.

If you run live apply without updating `registry.example.invalid` per Section 9.2, failure is **expected**; it is not evidence of a Kubernetes Secret bug.

### 9.4. Clean Up Test Resources

Before deleting, verify the exact context, namespace, and objects created during the lab:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n registry-lab \
  get pods,serviceaccounts,secrets
```

Only if `registry-lab` **was created exclusively for this lesson**, contains no other teams' workloads/credentials, and holds nothing to retain, delete the entire namespace:

```bash
kubectl --context=kind-lab-k8s delete namespace registry-lab
```

Deleting a namespace removes **all namespaced resources** inside it, not only dummy Secrets or test Pods. If sharing a namespace, verify ownership and delete only your authorized demo Pods, ServiceAccounts, and Secrets; never delete production Secrets or external registry accounts. Deleting a Kubernetes Secret **does not revoke** issued registry tokens; real credentials must be revoked at the registry or secret manager.

## 10. Troubleshooting ImagePullSecrets and Registry Failures by Root Cause

Use the table below alongside `kubectl describe pod` and real Events rather than guessing from a bare `ImagePullBackOff` status.

| Symptom | Possible Cause | Verification and Action |
| --- | --- | --- |
| `FailedToRetrieveImagePullSecret` | Pod references a nonexistent Secret, wrong namespace, or Secret read failure | Check `spec.imagePullSecrets`, Pod namespace, Secret name/type, Events |
| `ErrImagePull` / `ImagePullBackOff` | Generic pull failure; kubelet retrying with backoff | Read the **underlying Event message** rather than treating this as root cause |
| Registry returns `401 Unauthorized` | Missing, expired, or wrong credentials, or server did not receive proper auth | Check registry host/path, rotation status, robot identity; check registry audit logs |
| Registry returns `403 Forbidden` | Authenticated, yet lacks pull permission on repository/tag or denied by policy | Check ACL/token scope and repository; never grant push/admin rights as a workaround |
| `manifest unknown` / `not found` | Wrong repository/tag/digest or image not yet pushed | Compare image reference against authorized registry catalog |
| `x509: certificate signed by unknown authority` | Node/container runtime does not trust the registry's CA | Install trusted CA **on nodes/runtime** via platform process; never disable TLS verification |
| `no such host` | Node DNS cannot resolve registry hostname | Check node DNS, proxy, host/port, firewall, private DNS |
| Timeout / connection refused | Node cannot reach registry; proxy/network/port failure | Check **node** egress, routing, firewall, registry health, and endpoint |
| `429 Too Many Requests` | Registry rate limit/quota hit | Check quotas, token scope, pull pacing/caching, and registry policies |
| Pull works on laptop, fails on node | Laptop has different credential helper, CA, or network than nodes | Compare node/runtime config, registry URL, auth source, and connectivity |
| Old Pods run while new Pods hit `ImagePullBackOff` | Old image cache, revoked credentials, different node, or new tag | Check `imagePullPolicy`, Pod node, image digest, and rotation timing |
| Secret has right type yet still 401 | JSON `auths` lacks usable credentials or targets wrong registry | Inspect Docker config generation via secure channel without printing auth/tokens |
| Pod uses SA yet `imagePullSecrets` is empty | SA in wrong namespace/name or Pod created before SA was edited | Inspect ServiceAccount and Pod spec; recreate Pod via controller if needed |
| Workload `imagePullSecrets` edited yet still fails | Deployment has not created new Pods or image/policy differs from expected | Check Pod template, rollout status, actual Pods, and Events |
| `CreateContainerConfigError` | Other container/Secret/ConfigMap config error, not necessarily image pull | Read Events and references instead of blaming the registry |
| Pull succeeds, Pod `CrashLoopBackOff` | Image pulled, yet process inside container crashes | Pivot to logs/`lastState`/probes; do not tweak ImagePullSecret needlessly |

### 10.1. Safe Investigation Workflow Without Exposing Credentials

Verify context first, then substitute your actual namespace and Pod name:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n registry-lab get pods -o wide
kubectl --context=kind-lab-k8s -n registry-lab describe pod private-image-test
kubectl --context=kind-lab-k8s -n registry-lab \
  get pod private-image-test \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.imagePullSecrets[*].name}{"\n"}{.spec.containers[*].image}{"\n"}'
kubectl --context=kind-lab-k8s -n registry-lab get serviceaccounts
kubectl --context=kind-lab-k8s -n registry-lab get secrets
```

Step-by-step workflow:

1. **Right cluster and namespace?** Never assume Secret names are cluster-unique.
2. **Right Pod/image?** Match registry host/port, repository, and tag/digest against the registry catalog.
3. **Which Secret is the Pod using?** Inspect admitted `spec.imagePullSecrets` and ServiceAccount.
4. **Does the Secret exist with the right type?** Check metadata/type without printing `data`.
5. **Can the node reach the registry and trust its CA?** Remember image pulling runs before the app container.
6. **Does the registry accept the token and scope?** Rely on registry logs/audits; never send tokens to support staff.
7. **Is caching or another node credential provider active?** Check `imagePullPolicy` and how the node authenticates.
8. **After fixing, do new Pods use the new config?** Verify rollout/Pod template, Events, and Ready condition.

### 10.2. Never Fix a 401/403 by Over-Permitting Accounts

If a robot account is only allowed to pull `team/web`, a `403` pulling `team/db` means that repository is unauthorized. The right fix is verifying the image reference, intended usage, and granting the **exact read/pull scope** if approved. Never promote a robot account to admin or put a registry admin token into an ImagePullSecret.

Similarly, `kubectl auth can-i get secrets` does not tell you whether registry credentials are valid. Kubernetes RBAC and registry ACLs are **two distinct authorization layers**.

## 11. Rotating and Operating the ImagePullSecret Lifecycle

### 11.1. Credentials Have a Lifecycle Independent of Running Containers

When a registry token expires:

- **Already running** containers keep operating; they do not re-pull images simply because a token expired.
- Newly created Pods or containers needing uncached images on a node can fail.
- Updating a Secret does not make kubelet restart running Pods; Kubernetes does not roll out Deployments just because Secret data changes.
- With a new Secret, subsequent image pulls can use the new credential depending on when controllers/kubelet pick it up, registry connectivity, and image policy.

Because of this, credential breakages often surface during **scale-ups, rollouts, node replacements, or node failure recoveries**, rather than right when the token was revoked.

### 11.2. Verifiable Rotation Workflow

A production workflow should favor **creating a new versioned Secret and switching references** via the official deployment source:

1. Issue a new registry token with **pull-only** scope and a reasonable lifetime, while keeping the old token active.
2. Sync it into a new Secret, e.g., `pull-credential-v2`, in the target namespaces without committing credentials.
3. Check type/metadata and test pulling from an authorized test Pod while accounting for image caching.
4. Update `Deployment.spec.template.spec.imagePullSecrets` or the ServiceAccount via GitOps/CI.
5. Roll out under observation: confirm new Pods become `Ready`, Events show no pull errors, and registry audit logs show the new token was accepted where observable.
6. Revoke the old token only after confirming no workloads/namespaces/nodes still depend on it and having a rollback plan.
7. Delete the old Secret per credential lifecycle policy, update inventory, and record effective dates and audits.

If an External Secrets controller manages the Secret, update the source secret manager or authoritative CR; **never patch controller-managed Secret data directly**, as reconciliation will overwrite it.

### 11.3. Can Secrets Be Updated in Place?

Yes, if the Secret is not marked `immutable` and the operator has permission, yet reusing the same name makes it hard to prove which Pods used which credential version during a transition window. Using a new Secret and Pod template revision improves control and auditability.

If forced to update in place, check caching, propagation timing, plans for Pods needing pulls, and test with a fresh Pod in a lab namespace. Never treat `kubectl apply` returning success as proof that the registry accepted the new token.

### 11.4. Immutable ImagePullSecrets

Kubernetes Secrets can declare `immutable: true`. Then `data` cannot be edited in place; rotating requires creating a **new Secret** and updating references. This pairs well with versioned-secrets policies and prevents accidental edits, while requiring cleanup of stale versions only after every consumer has migrated.

## 12. Defense in Depth for ImagePullSecrets

### 12.1. Least-Privilege Principles

| Layer | What to Restrict | Why? |
| --- | --- | --- |
| **Registry** | Token scoped strictly to pull specific repositories; no push/delete/admin | Limits blast radius on artifacts and supply chain if leaked |
| **Kubernetes RBAC** | Restrict Secret create/update/get/list/watch; restrict Pod/Deployment creation | Secrets hold decodable credentials |
| **Namespace** | Separate Secrets and permissions per environment/team | Prevents reusing production tokens in dev |
| **ServiceAccount** | Bind pull Secrets to dedicated SAs rather than modifying `default` casually | Prevents unrelated Pods from inheriting shared tokens |
| **Storage/etcd** | Encrypt Secrets at rest, protect etcd/backups, enforce TLS in transit | Base64 in Secrets is not data encryption |
| **Pipeline/secret manager** | Control token storage/logs; govern issuance, rotation, and auditing | Prevents leaks in Git, terminals, and CI artifacts |
| **Node/runtime** | Accurate TLS trust store, node identity, network egress | Image pulling happens at the node level before the app starts |
| **Image supply chain** | Pin digests; scan/sign/verify images per policy | Valid auth does not guarantee a safe image |

**Specifically:** a user permitted to `list secrets` in a namespace can read the data of all Secrets returned by the API, so `list/watch` must be scrutinized carefully alongside `get`. Protecting credentials goes far beyond avoiding printing base64 on screen.

### 12.2. Never "Fix" Registry TLS by Disabling Verification

When nodes report `x509` errors, the cause is usually a missing trust chain or wrong endpoint certificate. Because kubelet/runtime pulls the image, adding a CA file **inside the application container** cannot fix pulling: the container hasn't even been created yet.

Fix this by managing registry CAs **on nodes or the container runtime** through platform-supported mechanisms, consistently across all nodes, and verifying certificate SANs, expiry, and DNS. Avoid "insecure registry" flags or skipping TLS verification as a quick fix, except in tightly controlled labs with explicit risk acceptance.

Standard NetworkPolicies apply to Pod traffic; connections from the node's container runtime to the registry may follow a different path. When pulls time out, inspect **node egress, private DNS, firewalls, NAT/proxies, and registry health**, rather than looking only at Pod NetworkPolicies.

### 12.3. Never Mix Image Pull Rights with Runtime Secrets

ImagePullSecrets exist strictly for pulling images. If an application needs database credentials or API keys to run, treat them as a separate dependency with its own Secret/runtime secret provider, permissions, and rotation workflow. Never reuse registry tokens as application identities or pass `.dockerconfigjson` into application environment variables.

### 12.4. Preventing Credential Leaks While Debugging

Never share:

```bash
# DO NOT run these commands for screenshots or ticket pastes:
kubectl get secret pull-credential -o yaml
kubectl get secret pull-credential -o jsonpath='{.data}'
```

These are **examples of commands not to share output from**, not practice steps. `data` fields in their output contain decodable base64.

Instead, share:

```text
Permitted context/namespace
Pod name/UID and node
Secret name (if policy permits) and Secret type
Image registry/repository/tag after redacting sensitive internal info
Reviewed Event reasons/messages
Token rotation timestamp and non-disclosing pull test results
```

If a credential may have leaked, never merely delete a local file: **revoke the token/robot account or rotate the credential** at the registry and check audit logs per incident response procedures.

## 13. Scenarios and Additional Practice Exercises

### Exercise 1 — Separating Namespace and Registry Scope

A Deployment in namespace `payments` uses image `registry.example.invalid/payments/api:2.0`, yet the matching ImagePullSecret exists only in `default`. Which Secret will the Pod reference? What is the right fix if the payments team should only pull from its own repository?

### Exercise 2 — Valid Secret Yet Pod Still Gets `401`

`kubectl create secret docker-registry` succeeds, yet the Pod reports `401 Unauthorized`. List at least six hypotheses: wrong host/port, expired token, Docker config containing only a credential helper, wrong image tag/repository, missing pull permissions, unreachable node connectivity, or caching misleading earlier checks.

**Distinguish:** `401` relates to authentication, whereas DNS/TLS produce distinct errors; never lump every pull failure into a credential error.

### Exercise 3 — Pods Running with a Revoked Token

A Deployment has three Ready Pods. Its robot account token is revoked; the existing Pods keep running. Later, a node is drained and the new Pod fails to pull the image. Explain why this is not contradictory and write a rotation/verification runbook to minimize downtime.

### Exercise 4 — ServiceAccount and `imagePullSecrets`

A new Pod selects `serviceAccountName: registry-puller`, while its Pod template also sets a different `imagePullSecrets` list. Can you assume Kubernetes automatically merges both lists? Which field on the created Pod should you inspect to see what kubelet actually uses?

### Exercise 5 — Kubernetes Rights vs. Registry Rights

A ServiceAccount has `get pods` permission but lacks `get secrets`. Can a Pod using that SA pull an image with a validly attached ImagePullSecret? If so, what authority does kubelet use to fetch the Secret? Why must Pod creation rights in a namespace still be controlled even when users lack direct Secret read permissions?

### Exercise 6 — Caching Masking Broken Auth

A Pod with `imagePullPolicy: IfNotPresent` runs on node A yet fails on node B. Outline how to inspect caches, image tags/digests, registry tokens, and node CA/networking, and how to design a test that genuinely verifies a new credential.

### Exercise 7 — Choosing Between Pod Field and ServiceAccount

You operate 20 Deployments sharing the same registry. Compare setting `imagePullSecrets` on every Pod template versus using a dedicated ServiceAccount. Propose namespace boundaries, a rotation workflow, and how to update new Pods without granting credentials to unrelated apps.

### Exercise 8 — `ImagePullBackOff` Runbook

Write an on-call runbook: from verifying context → Pod Events → Secret type/references → registry authorization → node TLS/network → image policy/caching → fixing the source of truth → verifying rollout/Ready. Which outputs **must never** be shared because they may expose credentials?

## 14. Key Takeaways

- **ImagePullSecrets handle authentication when kubelet/container runtime pulls images**, before the application container starts.
- Registry Secrets should use **`type: kubernetes.io/dockerconfigjson`** with key **`.dockerconfigjson`**; base64 is data representation, not cryptographic encryption.
- **Pods and Secrets must share the same namespace**; references via `spec.imagePullSecrets` or ServiceAccounts apply when new Pods are created.
- **ServiceAccount RBAC differs from registry ACLs**. Pods do not need `get secrets` permission just for kubelet to pull images, yet Pod creation and Secret read rights still require control.
- **Successful Secret creation does not prove credentials work**. Verify with a real private image pull on an appropriate node, inspecting Events, TLS, networking, and caching.
- **`ErrImagePull`/`ImagePullBackOff` are symptoms**, not single root causes; distinguish 401, 403, missing manifests, DNS, CAs, and rate limits.
- **Rotate with verification**: issue a new pull-only token, sync a new Secret, update references, verify Pods Ready and registry audit logs, and only then revoke the old token.
- **Never apply quick hacks that leak tokens, grant admin rights, or disable TLS**. Keep a single source of truth for credentials and Pod templates, adhering to safe operations.

### References

- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Images and Image Pull Policy](https://kubernetes.io/docs/concepts/containers/images/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/)
- [Kubernetes — Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [Kubernetes — Kubernetes Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Image Credential Provider Configuration](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/)
- [kubectl create secret docker-registry](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_docker-registry/)
