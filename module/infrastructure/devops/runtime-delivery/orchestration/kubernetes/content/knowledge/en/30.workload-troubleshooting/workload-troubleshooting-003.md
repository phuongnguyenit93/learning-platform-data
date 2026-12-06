# ErrImagePull, ImagePullBackOff, and Registry Authentication Failures in Kubernetes

## Learning Objectives

A Deployment is accepted by the API server, yet its Pods never start. `kubectl get pods` displays `ErrImagePull`, then switches to `ImagePullBackOff` minutes later. Operators often try deleting Pods, restarting the Deployment, or recreating image pull Secrets without reading kubelet's actual error message. Such actions may **fail to resolve the root cause** while increasing registry request volume and disrupting rollouts.

This lesson belongs to the **Workload Troubleshooting** chapter of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Its goal is operating Kubernetes across Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling using the principles of **desired state, observed state verification, and fixing the right layer**.

Direct topic: **ErrImagePull, ImagePullBackOff, and registry authentication failures**. The emphasis goes beyond memorizing a Secret creation command—you will learn to separate **pull identity**, **registry access path**, **image reference**, and **runtime failures** so you can return workloads to Ready while protecting credentials.

After this lesson, you will be able to:

1. Explain the flow: Pod scheduled → kubelet instructs container runtime to pull image → registry serves manifest/layers → container starts.
2. Distinguish `ErrImagePull`, `ImagePullBackOff`, `InvalidImageName`, `ErrImageNeverPull`, `CreateContainerConfigError`, and `CrashLoopBackOff`.
3. Read `Pod.status.containerStatuses[].state.waiting.reason/message` and `Failed`/`BackOff` Events to pinpoint causes **for the actual pull request**.
4. Classify issues across image name/tag/digest, repository permissions, expired/incorrect credentials, wrong-namespace Secrets, DNS/egress/proxy, TLS/x509, registry rate limits, CPU architecture, and registry outages.
5. Understand `imagePullSecrets` on Pods or ServiceAccounts, `kubernetes.io/dockerconfigjson` Secrets, differences from ServiceAccount tokens, and node-level credential providers.
6. Explain `imagePullPolicy: Always`, `IfNotPresent`, `Never`, and caching effects; never rely on node cache to mask broken credentials in production.
7. Remediate or roll back a Deployment using a verified image version without stalling rollouts or exposing credentials.
8. Practice in a lab namespace: one Pod using a valid public image and one Pod using an **intentionally nonexistent tag**, observing `ErrImagePull`/`ImagePullBackOff` and cleaning up safely.
9. Design CI/CD, registry access, image pinning, and operational runbook checklists to prevent recurrence.

## 1. Where Does Image Pull Sit in the Pod Lifecycle?

### 1.1. From Desired State to Container Runtime

~~~mermaid
flowchart LR
    A["Deployment/Job/Pod<br/>declared"]
    B["API server<br/>persists PodSpec"]
    C["Scheduler<br/>assigns Pod to node"]
    D["Kubelet on node"]
    E["CRI container runtime<br/>containerd/CRI-O..."]
    F["Registry<br/>auth + manifest + layers"]
    G["Container created"]
    H["App startup/readiness"]
    A --> B --> C --> D --> E
    E <--> F
    E --> G --> H
~~~

Key points:

- The **API server** does not proactively download images for Pods. It validates objects via authorization/admission and stores the PodSpec.
- The **scheduler** picks a node from requests, constraints, and cluster state; successful scheduling does not mean the node can pull the image.
- **Kubelet** on the assigned node initiates the image pull through the **Container Runtime Interface (CRI)**.
- The **registry** serves image manifests, metadata, and layers, potentially enforcing authentication and repository permissions.
- Only after the image is available to the runtime does kubelet proceed to create and start containers per Pod configuration.

Thus, a Pod with `spec.nodeName` populated and phase `Pending` can still be failing image pull. A Pod not running yet does not mean the scheduler is still searching for a node.

### 1.2. Distinguishing Three Types of Connections

| Connection | Initiated By | Purpose | Common Failures |
|---|---|---|---|
| `kubectl` → Kubernetes API server | User laptop or CI runner | Apply Pod/Deployment, read status | RBAC, kubeconfig, API TLS. |
| **Node/kubelet/runtime** → image registry | Node running the Pod | Authenticate and pull manifests/layers | Registry DNS, node egress, token, x509, rate limits. |
| **Running container** → downstream Service/API | App process inside Pod | Query DNS, database, HTTP API | NetworkPolicy, app auth, downstream timeouts. |

When an app **has no container created yet**, you cannot run `kubectl exec` inside it to test `curl registry`. Testing connectivity from **your laptop** likewise does not prove nodes can reach the registry, since routing, DNS, proxies, and identities differ between the two.

### 1.3. Anatomy of an Image Reference

An image reference identifies registry, repository, and version:

~~~text
registry.example.com/team/api:1.4.2
└───────────────┘ └──────┘ └───┘
   Registry host   repository tag

registry.example.com/team/api@sha256:<digest>
                                    └─ manifest/content digest
~~~

Elements to check:

- `registry.example.com` is the registry host/port, possibly including project prefixes inside the repository path.
- `team/api` must match the **exact** repository path and pull permissions; many registries enforce case-sensitivity rules on paths and tags.
- `:1.4.2` is a tag; tags can be moved if registry policy permits, or may not yet be published.
- `@sha256:...` is a digest targeting specific manifest content, requiring both the right digest format and existence in the registry.
- When an image omits a registry host, the runtime applies its own default registry/naming rules; **never guess** it pulls from an internal registry simply because the organization normally uses one.

**Supply-chain protection:** in production CI/CD, prefer images already built, scanned, and published; use digests or immutable release references instead of `latest` or casually overwritten tags.

### 1.4. Do Not Confuse Image Pull with Application Start

~~~text
Pod scheduling
    |
    +-- Pending, no node yet
    |     → FailedScheduling / insufficient resources
    |
    +-- Pod assigned to node, kubelet attempts image pull
          |
          +-- Reference/registry/pull fails
          |     → ErrImagePull → ImagePullBackOff
          |
          +-- Image present
                |
                +-- Container/config creation fails
                |     → CreateContainerConfigError / CreateContainerError
                |
                +-- Process ran then exited
                |     → Error / CrashLoopBackOff / Completed ...
                |
                +-- Process running, not Ready
                      → probes/app/dependencies
~~~

Classify layers using Pod status and Events before choosing a fix command. Never blindly raise CPU requests, open **Pod** NetworkPolicies, or add application RoleBindings when the fault lies in **node → registry**.

## 2. Distinguishing ErrImagePull and ImagePullBackOff

### 2.1. `ErrImagePull`: Failure on an Image Pull Attempt

When kubelet/runtime fails to pull an image per configuration, the container's waiting status may display:

~~~text
NAME                 READY   STATUS         RESTARTS   AGE
preview-api-abc123   0/1     ErrImagePull   0          15s
~~~

`ErrImagePull` is a **waiting state reason** indicating an image pull failed. It does not specify whether the cause was **401 Unauthorized**, **404 Manifest Unknown**, DNS failure, or TLS handshake error.

**Never conclude an `imagePullSecret` is missing solely from `ErrImagePull`.** Always read `waiting.message` and Events.

### 2.2. `ImagePullBackOff`: Kubelet Delaying the Next Retry

If image pulls keep failing, kubelet applies **exponential backoff** to avoid hammering the registry continuously:

~~~text
NAME                 READY   STATUS             RESTARTS   AGE
preview-api-abc123   0/1     ImagePullBackOff   0          2m
~~~

`ImagePullBackOff` reflects **waiting before retrying**; the underlying root cause is typically the same failure recorded in earlier `Failed` events. In standard Kubernetes, backoff grows up to a cap, though exact timing depends on kubelet version and configuration.

Do not delete and recreate Pods dozens of times just to reset backoff; that erases history, spikes registry requests, can worsen rate limits, and fixes neither a bad token nor a missing tag.

### 2.3. How the Two States Connect

~~~mermaid
flowchart TD
    A["Kubelet needs image"]
    B{"Can runtime pull?"}
    C["Image present; proceed to<br/>create/start container"]
    D["Pull failed<br/>ErrImagePull"]
    E["Emit Events: Failed<br/>with error details"]
    F["Backoff before retry<br/>ImagePullBackOff"]
    G{"Has the underlying error<br/>been resolved?"}
    A --> B
    B -->|"Yes"| C
    B -->|"No"| D --> E --> F --> G
    G -->|"No"| B
    G -->|"Yes"| B
~~~

The diagram is a conceptual loop: kubelet continuously reconciles toward PodSpec, yet **the observed reason changes with timing**. One `kubectl get pods` snapshot cannot replace Event history.

### 2.4. Commonly Confused States

| Reason / Status | Nature | Clues |
|---|---|---|
| `ErrImagePull` | Image pull failed; container not yet created/started | `kubectl describe pod`, `Failed` Events, image reference. |
| `ImagePullBackOff` | Backing off between failed image pull attempts | Earlier Events, `waiting.message`, registry/auth/node. |
| `InvalidImageName` | Image string format rejected by runtime | Fix `image:` string, template, or mutation webhook. |
| `ErrImageNeverPull` | `imagePullPolicy: Never` yet image is absent on the node | Check policy and node image cache; not a general auth fix. |
| `CreateContainerConfigError` | Image may exist, but container config is missing/invalid (e.g., Secret key) | Pod Events, env/volume references, SecurityContext. |
| `CreateContainerError` | Runtime cannot create/start container after image is ready | Runtime/node errors, mounts, permissions. |
| `CrashLoopBackOff` | Container **already started** and exited repeatedly | `kubectl logs --previous`, exit code, probes, app. |
| `FailedScheduling` | Pod has not been placed on a node | Scheduler Events, requests, taints, PVC topology. |
| `ImageInspectError` or runtime metadata error | Kubelet/runtime cannot inspect image metadata | Runtime/node diagnostics; do not assume auth by default. |

`STATUS` in `kubectl get pods` is a **synthesized display column**, not always equal to Pod `status.phase`. Often `status.phase` stays `Pending` while `STATUS` displays `ImagePullBackOff`; check `containerStatuses[].state.waiting` for precision.

### 2.5. Why Can Restart Count Be 0?

When an image cannot be pulled, the container process **has never started**, so `RESTARTS=0` is expected. `ImagePullBackOff` does not count as a process crash. Never use restart count to decide whether an image pull failure occurred.

## 3. Diagnostic Workflow in the First 60 Seconds

### 3.1. Preserve Context Before Making Changes

Collect:

~~~bash
# Always verify cluster/context and namespace first.
kubectl config current-context
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME get deployment,replicaset

# Pick the exact Pod from the list; do not guess names.
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.lastTimestamp
~~~

Look for:

- Is the Pod assigned to a **NODE** yet? If not, investigate scheduler constraints first.
- Which container failed: app, init, or sidecar? A multi-container Pod can pull one image cleanly while another fails.
- What is the exact `Image:` on the live Pod—does it match the manifest/CI output or did a mutating webhook rewrite it?
- Do `Events` show `Pulling`, `Failed`, `BackOff`, or other messages?
- Which Deployment/ReplicaSet revision spawned the Pod? Is only one Pod failing or every Pod sharing that image?

Never paste raw `kubectl describe`/Events output into public tickets without redacting internal registry hostnames, repository paths, identities, tokenized URLs, or sensitive metadata.

### 3.2. Extract Waiting Reason/Message from the Pod API

~~~bash
kubectl -n NAMESPACE_NAME get pod POD_NAME -o jsonpath='{range .status.containerStatuses[*]}{.name}{" | "}{.state.waiting.reason}{" | "}{.state.waiting.message}{"\n"}{end}'
~~~

Output resembles:

~~~text
api | ImagePullBackOff | Back-off pulling image "registry.example.com/team/api:1.4.2"
sidecar |  | 
~~~

**Also inspect init containers** if the Pod uses init or init-based sidecar containers:

~~~bash
kubectl -n NAMESPACE_NAME get pod POD_NAME -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" | "}{.state.waiting.reason}{" | "}{.state.waiting.message}{"\n"}{end}'
~~~

For containers that have no status yet (e.g., awaiting scheduling or admission), the output list may be empty; do not assume "no errors".

### 3.3. Read the Exact Image Stored in PodSpec

~~~bash
kubectl -n NAMESPACE_NAME get pod POD_NAME -o jsonpath='{range .spec.initContainers[*]}INIT {.name}{" -> "}{.image}{"\n"}{end}{range .spec.containers[*]}APP {.name}{" -> "}{.image}{"\n"}{end}'
~~~

Compare the failing Pod's image against:

- Current Deployment/StatefulSet/Job template.
- Release/commit image digest just published by CI.
- When the registry tag appeared or was garbage-collected.
- Scheduled node's architecture (e.g., `linux/amd64` or `linux/arm64`).

If the live PodSpec differs from GitOps manifests or expected Dockerfile builds, investigate **template rendering, mutating admission, image rewrite policies, chart values, or controller revisions** before rushing to create Secrets.

### 3.4. Events: Read `Failed` Details Before `BackOff`

Illustrative example:

~~~text
Type     Reason   Message
Normal   Pulling  Pulling image "registry.example.com/team/api:1.4.2"
Warning  Failed   Failed to pull image "...": unauthorized: authentication required
Warning  Failed   Error: ErrImagePull
Normal   BackOff  Back-off pulling image "..."
Warning  Failed   Error: ImagePullBackOff
~~~

**Read the sequence chronologically**, not just the final line:

- `unauthorized`, `authentication required` → missing/invalid credentials or lacking repo permissions.
- `manifest unknown`/`not found` → nonexistent tag/digest/repository; some registries mask "not found" on permission denials.
- `dial tcp`/`no such host`/`i/o timeout` → DNS, routing, proxy, or registry availability.
- `x509: certificate signed by unknown authority` → node runtime does not trust the CA/registry certificate.
- `toomanyrequests`/`429` → registry rate limit or quota.
- `no match for platform` → image manifest does not support the node's OS/architecture.

**Events have finite retention and get aggregated**, so long incidents may require node/kubelet/runtime logs fetched by platform owners if Events expire. Never assume days-old Events stay around indefinitely.

### 3.5. Diagnostic Branching Flowchart

~~~mermaid
flowchart TD
    A["Pod ErrImagePull / ImagePullBackOff"]
    B["Read NODE, image, waiting.message, and Failed Events"]
    C{"Message category?"}
    D["401/403/denied<br/>secret, scope, repo, node identity"]
    E["404/manifest unknown<br/>name/tag/digest/publish"]
    F["DNS/timeout/TLS<br/>node egress, proxy, CA"]
    G["429/quota<br/>rate limit, concurrency, mirror"]
    H["platform/architecture<br/>node OS/CPU manifest"]
    I["Fix at right source + verify<br/>image pull and rollout"]
    A --> B --> C
    C -->|"Auth"| D --> I
    C -->|"Not found"| E --> I
    C -->|"Network/TLS"| F --> I
    C -->|"Throttling"| G --> I
    C -->|"Manifest platform"| H --> I
~~~

Practical workflow: **classify using evidence** before touching image references, registry credentials, or networking. A `pull access denied` message could mean insufficient permissions or a misspelled repository; verify registry-side logs/permissions through authorized channels to separate them.

## 4. Causes from Image Name, Tag, Digest, and Manifest

### 4.1. Wrong Repository or Image Path

Example:

~~~yaml
containers:
  - name: api
    image: registry.example.com/prod/payments-ap:1.4.2
~~~

If the actual repository is `prod/payments-api`, a one-character typo causes the registry to miss the manifest or return a generic denial hiding repository existence depending on credential permissions.

**Safe procedure:**

1. Read the image reference from the live Pod and rendered manifest.
2. Match against the **published registry artifact from CI**, not just documentation or Dockerfile names.
3. Verify **repository path + tag/digest + registry host** all match the same release.
4. If renaming is needed, update the Deployment/Helm/Kustomize/GitOps source of truth and trigger a controlled rollout.
5. Never probe multiple private repository names using another account's credentials.

### 4.2. Tag Not Yet Pushed, Deleted, or Moved

A CI pipeline might apply a Deployment before the image push completes:

~~~text
CI timeline:
  10:01 Build image -> registry.example.com/team/api:git-abc
  10:02 Apply Deployment api:git-abc
  10:03 Manifest/layers push finishes

Result:
  Pod created at 10:02 hits manifest unknown.
  Kubelet retries once registry receives image and Pod may self-recover.
~~~

The true fix is **pipeline ordering**: wait for push completion, verify manifest availability (using authorized registry tooling), and only then promote the Deployment.

Conversely, if the registry garbage-collected a deleted image/tag, kubelet retries forever without success. Restore the artifact per retention policy or roll back to a **verified existing digest**.

### 4.3. Immutable Digests Still Require Valid Registry and Platform Support

~~~yaml
# Syntax illustration; the digest below is a placeholder, DO NOT apply.
image: registry.example.com/team/api@sha256:<VALID_64_HEX_CHARACTER_DIGEST>
~~~

Digest pinning prevents unexpected tag drift, yet:

- A digest can point to a **multi-architecture index** or a **platform-specific manifest**.
- An `arm64` node cannot run a manifest built solely for `linux/amd64` if the runtime lacks compatible architecture support.
- The registry can still enforce authentication and repository permissions on digest pulls.
- If the registry purges that index or manifest, pulls still fail.
- Never type fake digests by hand; pull them directly from CI/registry records of published manifests.

Errors like `no match for platform in manifest`, `no matching manifest for linux/arm64`, or `image operating system ... cannot be used` call for checking **node OS and architecture**, rather than recreating pull Secrets when auth already succeeded.

### 4.4. Inspecting Node Architecture

Once `NODE` is known from `kubectl get pods -o wide`:

~~~bash
# Only when authorized to read Node objects.
kubectl get node NODE_NAME \
  -o jsonpath='{.metadata.labels.kubernetes\.io/arch}{" "}{.metadata.labels.kubernetes\.io/os}{"\n"}'

# Or inspect node/labels within permitted RBAC scope.
kubectl get node NODE_NAME --show-labels
~~~

Common labels include `kubernetes.io/arch` and `kubernetes.io/os`; registries/clients may also report `linux/amd64` or `linux/arm64` in error messages. Restricted namespace users may **lack Node read access**—ask platform owners for architecture details via proper channels rather than requesting `cluster-admin`.

### 4.5. Reference Syntax Errors vs. Registry Responses

| Signal | Initial Diagnosis | First Action |
|---|---|---|
| `InvalidImageName` | Invalid image reference format | Check `:`/`@` delimiters, characters, and rendered Helm templates. |
| `manifest unknown` | Reference missing at registry | Verify release push completed, repo/tag/digest accuracy. |
| `name unknown`/`repository does not exist` | Wrong path or hidden due to missing read permission | Cross-check repo path and read permissions with registry owner. |
| `no match for platform` | Node OS/architecture lacks a matching manifest | Build multi-arch index or schedule onto matching nodes per policy. |
| `unsupported media type` | Incompatible runtime/registry/manifest format | Check runtime version, registry support, and manifest media type. |
| `content digest mismatch` | Corrupted artifact/cache/registry or inconsistent content | Escalate supply-chain/registry integrity; never disable digest checks. |

**Never** disable signature verification, digest checks, or allow untrusted external sources just to bypass integrity errors.

## 5. Registry Authentication: Who Supplies Credentials to Kubelet?

### 5.1. Private Registries Require Both "Right Identity" and "Right Permission"

Registries authenticate via username/password, robot tokens, scoped repository tokens, cloud IAM node identities, or kubelet credential provider plugins. Even after authentication, the token must hold **pull/read permission** for the specific repository path.

Distinguish:

| Component | What It Represents | Used to Pull Images? |
|---|---|---|
| **User's kubeconfig** | Identity calling Kubernetes API | Does not supply registry credentials to kubelet. |
| **Pod ServiceAccount** | Workload identity calling Kubernetes API | Not automatically a valid credential for every registry. |
| **Pod `imagePullSecrets`** | Reference to a Secret holding registry credentials | Yes, when kubelet/runtime uses matching credentials accepted by registry. |
| **ServiceAccount `imagePullSecrets`** | Default pull secrets attached for Pods using that SA | Can be injected at Pod creation depending on config and admission. |
| **Kubelet/node credential provider** | Node/plugin/cloud-provider identity or token | Can authenticate registry without Pod imagePullSecrets on supported platforms. |
| **Node image cache** | Image layers already cached on disk | Can avoid network pulls, not a durable registry access mechanism. |

**Bottom line:** `kubectl apply` succeeding as an admin user **does not prove** kubelet can pull images from a private registry.

### 5.2. Reading imagePullSecrets References on a Pod

~~~bash
kubectl -n NAMESPACE_NAME get pod POD_NAME \
  -o jsonpath='{.spec.imagePullSecrets[*].name}{"\n"}'

kubectl -n NAMESPACE_NAME get pod POD_NAME \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
~~~

If a Pod omits `serviceAccountName`, Kubernetes typically assigns the namespace's `default` ServiceAccount via defaulting/admission. Even if `imagePullSecrets` is empty, **node-level credentials** or public images may be in use; do not assume pulls are guaranteed to fail.

**Do not** use `Error` statuses from ServiceAccount token mounts or app code to directly infer registry failures. Image pulls occur **before the container runs**, handled by kubelet/CRI.

### 5.3. Declaring imagePullSecrets in the Right Namespace

Example Pod config:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-api-example
  namespace: app-demo
spec:
  imagePullSecrets:
    - name: registry-pull
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
~~~

This is an **illustrative manifest**—do not create Pods pointing to fictitious private references. Secret `registry-pull` must exist in **namespace `app-demo`**, where the Pod runs; a Secret of the same name in `dev` or `default` **cannot be referenced across namespaces by a Pod in `app-demo`**.

Common mistake:

~~~text
Secret registry-pull in namespace tools
Pod private-api in namespace app-demo
Pod.imagePullSecrets = registry-pull

=> kubelet/PullImage will NOT automatically look up tools/registry-pull.
~~~

Entries under `imagePullSecrets` specify only **names**, not namespaces, because Pod and Secret must reside in the same namespace.

### 5.4. Secret Type `kubernetes.io/dockerconfigjson`

Kubernetes supports Secrets storing Docker registry config:

~~~yaml
# STRUCTURAL EXAMPLE — do not copy as real credentials.
apiVersion: v1
kind: Secret
metadata:
  name: registry-pull
  namespace: app-demo
type: kubernetes.io/dockerconfigjson
data:
  .dockerconfigjson: BASE64_OF_PROTECTED_CONFIG_JSON_WITH_CREDENTIALS
~~~

`.dockerconfigjson` holds JSON configuration with an `auths` map binding registry hosts and credentials, stored Base64-encoded under `data`. **Base64 is encoding, not encryption.** Secret objects hold sensitive data; access requires RBAC, encryption at rest, and proper auditing.

Legacy formats like `kubernetes.io/dockercfg` exist for compatibility; new setups typically prefer `kubernetes.io/dockerconfigjson` per platform guidance.

### 5.5. How to Inspect a Secret **Without Printing Credentials**

~~~bash
# Only with authorized RBAC in the target namespace.
kubectl -n NAMESPACE_NAME get secret registry-pull \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

# Read general metadata without dumping data/auth/tokens:
kubectl -n NAMESPACE_NAME get secret registry-pull \
  -o jsonpath='{.metadata.name}{" "}{.type}{"\n"}'
~~~

Never run:

~~~bash
# ANTI-PATTERN — DO NOT RUN / DO NOT PASTE INTO TICKETS
kubectl -n NAMESPACE_NAME get secret registry-pull -o yaml
kubectl -n NAMESPACE_NAME get secret registry-pull -o jsonpath='{.data.\.dockerconfigjson}'
~~~

If `auths` hosts or token scopes need inspection, platform/security owners should inspect within secure environments, **never printing auth strings/passwords** or sharing decoded JSON in chat or CI logs. For 401/403 incidents, registry IAM/audit logs can pinpoint causes without exposing tokens.

### 5.6. Creating Secrets Safely via Automation

An approach for **authorized administrators, after obtaining protected config from a secret manager**, that avoids printing credentials to stdout:

~~~bash
# WORKFLOW ILLUSTRATION — RUN ONLY AFTER APPROVAL IN A TRUSTED ENVIRONMENT
kubectl -n NAMESPACE_NAME create secret generic registry-pull \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/SECURE_PATH/dockerconfig.json
~~~

**Warning:** this command **creates a real Secret** and expects a file holding real credentials, so **never run it in public labs** or without authorization. Avoid `--dry-run=client -o yaml` or `get secret -o yaml` variants that dump Base64 credentials to stdout/CI logs. In real operations, prefer approved provisioning flows (such as external secret operators or CI secret managers), never commit configs to repos, never include `data` manifests in PRs, and securely delete temporary files.

If your organization uses `kubectl create secret docker-registry`, avoid passing passwords/tokens directly on command-line arguments or in shell history. Prefer CI secret management and node-level/short-lived credential mechanisms where supported.

**Never rely on an app Pod to populate its own `imagePullSecret`**, because the container must pull its image **before it can run**. Credentials must be provisioned beforehand.

### 5.7. ServiceAccounts Can Supply Default imagePullSecrets

Example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-puller
  namespace: app-demo
imagePullSecrets:
  - name: registry-pull
~~~

Consuming Pod:

~~~yaml
spec:
  serviceAccountName: app-puller
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
~~~

Kubernetes defaulting/admission can populate pull secrets from the ServiceAccount onto the Pod if unspecified on the Pod, though always **read the live Pod object** to confirm. Updating `ServiceAccount.imagePullSecrets` **does not automatically modify existing Pods' PodSpecs**; redeploy workloads via their controller/source of truth when needed.

**Do not confuse `automountServiceAccountToken: false` with disabling `imagePullSecrets`.** That flag controls mounting the Kubernetes API token inside the container; kubelet can still use pull secrets referenced in PodSpec to pull images.

### 5.8. Choosing Pod-Level vs. ServiceAccount-Level

| Approach | Best When | Risk |
|---|---|---|
| `spec.imagePullSecrets` on Pod template | Only specific workloads access a private registry | Must be declared across every relevant template/Helm chart. |
| `ServiceAccount.imagePullSecrets` | A group of workloads shares a pull identity per policy | Overly shared SA → every Pod using it can pull unintended repositories. |
| **Node credential provider / cloud identity** | Cloud-managed registries and configured node pools | Broad node IAM permissions may let co-located Pods access unrelated repos. |

**Principle of least privilege:** scope credentials by team/environment/registry/repository with rotation and auditing; never share one global robot account pulling every production image across sandboxes.

## 6. Layer-by-Layer Diagnosis of 401/403 and Registry Auth Failures

### 6.1. Authentication and Authorization Differ on Registries

A typical registry flow:

~~~mermaid
sequenceDiagram
    participant K as Kubelet / runtime
    participant R as Registry
    participant A as Auth/token service
    K->>R: Request manifest for repository/tag
    R-->>K: 401 + auth challenge (if required)
    K->>A: Send credentials, request pull scope
    A-->>K: Token or auth/scope error
    K->>R: Send token and request manifest/layers
    R-->>K: 200 manifest/layers or 401/403/404
~~~

This is a conceptual diagram of token-based registry authentication; specifics vary across registries, proxies, credential providers, and token flows.

- **401 Unauthorized** usually signals missing or invalid credentials/tokens, though it can also be the normal initial auth challenge.
- **403 Forbidden** usually indicates the identity was recognized yet **lacks permission** on the repository/scope, though error formatting varies by registry.
- **404/manifest unknown** may mean nonexistent name/tag/digest, or the registry intentionally hides existence when permissions are missing.
- Errors may wrap multiple layers: `failed to authorize: failed to fetch oauth token ...` or `insufficient_scope: authorization failed`.

**Do not guess from a single HTTP status code.** Capture the full `waiting.message`/Events and cross-reference registry audit/IAM logs via authorized owners—never paste real tokens into tickets.

### 6.2. Registry Authentication Error Matrix

| Symptom | Causes to Inspect | Priority Action |
|---|---|---|
| `no basic auth credentials` | Pull secret not applied, wrong registry host, provider returned no token | Read Pod `imagePullSecrets`, Secret metadata, and node credential provider. |
| `unauthorized: authentication required` | Missing/expired/wrong credentials | Verify identity/expiry via secret manager/registry audit; rotate per policy. |
| `denied: requested access to the resource is denied` | Wrong repo path or missing pull permission | Verify repo name and grant `pull/read` for the identity. |
| `insufficient_scope` | Token lacks `repo:pull` scope | Fix registry IAM/token scope and service identity; avoid wildcards. |
| `403 Forbidden` | Repo/org/project/IP policy, token, or cloud IAM | Check registry audit, repo policy, node identity/egress IP. |
| `pull access denied, repository does not exist` | Repo nonexistent or masked due to missing access | Verify published artifact and permissions together. |
| `invalid username/password` | Stale/rotated credentials or typo | Check Secret provisioning, rotation, expiry; do not print passwords. |
| `401` on only some nodes | Differing node credential provider/IAM or cache/proxy | Compare node pools, service account/instance profile bindings, and rollouts. |
| Works locally, fails in cluster | Laptop Docker config differs from node/Kubernetes Secret | Inspect the credential path used by **kubelet**, not laptop `docker login`. |

### 6.3. Verify Secret Type, Namespace, and Name

Suppose a Pod references `registry-pull` in namespace `orders-preview`:

~~~bash
kubectl -n orders-preview get pod POD_NAME \
  -o jsonpath='{.spec.imagePullSecrets[*].name}{"\n"}'

kubectl -n orders-preview get secret registry-pull \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

kubectl -n orders-preview get serviceaccount SA_NAME \
  -o jsonpath='{.imagePullSecrets[*].name}{"\n"}'
~~~

Expect Secret type `kubernetes.io/dockerconfigjson` for modern Docker JSON secrets. A matching Secret type **does not prove** the inner credentials are valid, match the exact registry hostname, or hold pull scope; verify those inside a secure pipeline/secret manager.

When seeing Events like `FailedToRetrieveImagePullSecret`, or messages stating the Secret is missing:

1. Verify the **Pod's namespace**, not an operator deployment's namespace.
2. Check exact Secret name, typos, and provisioning status.
3. Check the ServiceAccount name and namespace used by the Pod.
4. Check credential source-of-truth/ExternalSecret synchronization if used.
5. Never copy production Secrets into sandboxes just to test.

### 6.4. Multiple imagePullSecrets on One Pod

~~~yaml
spec:
  imagePullSecrets:
    - name: registry-internal
    - name: vendor-registry
~~~

Kubernetes/runtimes can evaluate multiple credential sources matching the image registry; attempt ordering and credential merging depend on kubelet/runtime/credential provider specifics. **Do not rely on list order to guess which secret wins**, and avoid bundling overly broad registry hosts into one Secret.

What matters is that the exact image host (including port and provider-specific repository pattern) has valid, unexpired credentials authorized to pull the artifact.

### 6.5. Authentication in Cloud-Managed Registries

In clusters using managed registries, pulls may rely on:

- **Node pool/VM/instance** identity with registry pull permissions.
- Kubelet credential provider plugins fetching short-lived tokens.
- Managed Kubernetes integration between cluster/node identity and the registry.
- A rotated `imagePullSecret` delivered by an external secret workflow.

**Do not assume** the cloud workload identity an app uses for storage/queues is automatically used by kubelet to pull images. Pod workload identity is typically supplied **after the container starts**, whereas registry auth happens **before container creation**. Exact node/plugin behavior depends on cloud provider and cluster setup.

Questions to ask platform owners:

- Does the `sandbox` node pool identity have `pull` permission on the target registry/project/repository?
- Do the cluster and credential provider support short-lived auth and rotation?
- Do newly autoscaled nodes inherit the same identity, DNS, proxy, and CA trust as older nodes?
- Is node egress IP blocked by a registry firewall/allowlist?
- Does private registry/private endpoint segmentation block new node pools?

### 6.6. Expired Credentials Surfacing Only After Node Replacements

A long-running Pod runs off a cached image, so everything appears fine. After a node drain, the scheduler places the Pod onto a fresh node; kubelet must authenticate and pull, only to fail because the token expired:

~~~text
Node A: cached image + Running Pod
Node B: newly autoscaled, no cached image
Registry token: expired

New Pod on Node B → ImagePullBackOff
~~~

This is why testing rollouts/failovers on **fresh nodes without cached images** matters far more than trusting old Running Pods.

Countermeasures:

- Short-lived credentials with **automated rotation** ahead of expiry.
- Monitoring pull failures by node pool/repository.
- Ensuring image digests stay within retention windows needed for rollback/recovery.
- Testing node credential providers/managed identities during scale-out.
- Never disable token expiry or deploy perpetual high-privilege tokens to avoid incidents.

### 6.7. Why Not Use a Single "Registry Admin Token"?

An admin token hides permission bugs while expanding blast radius:

- One compromised Pod/Secret can read, push, or delete across many repositories.
- Sandboxes could pull private images holding proprietary software or sensitive data.
- Rotation impacts every workload at once.
- Audit logs lose team/namespace attribution.

Good design uses **pull-only** tokens scoped to specific repos/paths and environments, with expiry/rotation, no credential printing, and platform-managed node plugins or secret delivery.

## 7. Networking, DNS, Proxies, TLS, and Rate Limits

### 7.1. Node Egress Is the Path to Inspect

When containers have not launched, in-container tests cannot run. Distinguish:

~~~text
Laptop/CI -> registry              May succeed
Node kubelet/runtime -> registry   May FAIL
App Pod -> registry                Does not exist yet / irrelevant
~~~

A `NetworkPolicy` applied to a **Pod's** network namespace normally does not directly govern kubelet's image pulls on the **host/node**, though CNI/cloud/firewall/node egress policies can affect the path to the registry.

**Do not open Pod egress NetworkPolicies** when Events show kubelet cannot resolve the registry. Investigate actual node DNS, firewalls, routes, NAT, private endpoints, and proxies.

### 7.2. Classifying Node → Registry Errors

| Example Event/Message | Cause Category | Verify |
|---|---|---|
| `lookup registry... no such host` | DNS resolution failure | Node resolver, private DNS zone, hostname typo. |
| `dial tcp ... i/o timeout` | Egress/network/registry unreachable | Node routes, firewalls, NAT, proxy, registry health. |
| `connection refused` | Registry endpoint not listening / wrong port | Host/port, load balancer, firewall. |
| `TLS handshake timeout` | TLS/network/proxy/endpoint stall | Proxy, network latency, registry availability. |
| `x509: certificate signed by unknown authority` | Node runtime does not trust CA | Registry cert chain, container runtime trust store. |
| `x509: certificate is valid for ... not ...` | Registry cert hostname mismatch | DNS alias/hostname/SNI/cert SAN. |
| `server gave HTTP response to HTTPS client` | Registry/proxy speaks HTTP where client expects HTTPS | Registry endpoint/proxy config; do not disable TLS hastily. |
| `toomanyrequests` or `429 Too Many Requests` | Registry rate limit | Pull quota, concurrent CI deploys, mirror/cache, credential tier. |
| `503 Service Unavailable` | Registry or upstream outage | Provider status, retry budget, failover registry. |
| `unexpected EOF`/layer download interrupted | Blob transfer interrupted by proxy/cache or registry | Network stability, blob availability, storage integrity. |

Never lock in a diagnosis solely from one keyword. A misconfigured proxy can return `401`, a firewall can cause `timeout`, and a stale registry mirror can return `404` even when the origin holds the artifact. Compare **node → runtime-configured endpoint** against the real artifact origin.

### 7.3. Proxies and Registry Mirrors

Clusters may use:

- Corporate HTTP(S) proxies for node outbound traffic.
- Container runtime registry mirrors/caches in front of origin registries.
- Private registries behind private DNS and private network endpoints.
- Edge pull-through caches rather than origin registries.

Thus, "CI can pull the image" does not prove kubelet hits the same endpoint. Platform owners should inspect:

1. Node/container runtime registry configuration and mirror mappings.
2. Proxy environment/systemd settings for kubelet and container runtime per OS.
3. `NO_PROXY` exclusions for internal endpoints and cluster/registry hosts per network design.
4. DNS resolution on the **node** itself, not just Pod DNS.
5. Trusted CA store on the node, certificate chain, and hostname.

**Never hand-edit container runtime configs on a production node** without a runbook/owner; managed node pools typically overwrite them on upgrades/recreation.

### 7.4. Registry x509 Certificate Errors

`x509: certificate signed by unknown authority` suggests the node/runtime does not trust the cert chain—for instance, an internal CA missing on new nodes or TLS interception by a proxy.

Remediation:

- Verify registry hostname, SANs, and certificate validity/rotation with security owners.
- Distribute the CA certificate via approved node bootstrap/managed image automation.
- Test on a canary node with the same image/runtime config.
- Never set `insecure_skip_verify` or configure insecure registries arbitrarily.
- Never embed private keys, tokens, or private CA material inside ConfigMaps or Pod logs.

**Distinction:** Kubernetes API TLS errors on a laptop and **registry TLS errors on nodes** are separate connections; fixing `certificate-authority-data` in a user's kubeconfig will not update CA trust for `containerd`.

### 7.5. Rate Limits and Registry Throttling

Public and private registries may throttle pull requests or bandwidth by:

- Egress IP/NAT: multiple nodes sharing one public NAT IP.
- Token/account or repository access quotas.
- Concurrent manifest/layer downloads.
- Bandwidth, storage backend, or API request budgets.

`ImagePullBackOff` here is kubelet protecting against retry storms—**not a reason to delete Pods en masse**. Instead of running repeated `kubectl delete pod`:

1. Pause simultaneous rollouts adding registry pressure if safe for the app.
2. Verify `429`/limit details and quota windows with the provider/registry owner.
3. Use a trusted registry mirror/cache or pull-through cache if provided by the platform.
4. Throttle CI deployment concurrency and pre-pull images under change control.
5. Use valid images and retained tags/digests; never loop pulls just to "keep caches warm".
6. For private registries, verify token scopes/rate tiers without bypassing via admin tokens.

### 7.6. Do Not Confuse `NetworkPolicy` with Kubelet Traffic

Suppose a namespace enforces default-deny egress: Pods cannot call the Internet, yet kubelet can still pull images over node egress. Conversely, opening Pod egress in `NetworkPolicy` **will not fix** node firewalls or private DNS used by kubelet.

Some clusters enforce stricter host/CNI/cloud egress controls, so confirm implementation specifics. Still, start from **node/runtime and Events**, rather than spinning up unrelated Pods in the namespace and guessing.

## 8. ImagePullPolicy, Image Cache, and Why Failures Can Appear Intermittent

### 8.1. The Three Main Policies

| `imagePullPolicy` | Meaning | When Appropriate | What Not to Do |
|---|---|---|---|
| `Always` | Every container start, kubelet verifies image reference/digest per pull semantics and reuses cached layers if valid | Production policies requiring tag/digest verification or mutable-tag rollouts by design | Do not use to hammer a broken image tag repeatedly. |
| `IfNotPresent` | Attempts pull only if image is absent on the node | Immutable tags/digests in environments with reliable caching | Never treat cached starts as proof credentials/registry still work. |
| `Never` | Never pulls; runtime uses local images only | Strictly offline/preloaded environments under managed distribution | Never use to hide auth failures if new nodes lack images. |

When `imagePullPolicy` is omitted at object creation, Kubernetes applies defaults based on tag/reference (`:latest` typically defaults to `Always`; non-latest tags typically default to `IfNotPresent`). **The defaulted field persisted on the object does not automatically rewrite itself** if you later change the image tag; inspect the live PodSpec/Deployment template.

### 8.2. `Always` Does Not Mean Re-Downloading Every Layer

If matching layers and digest already exist locally, the runtime can reuse cached content. However, it still must verify/resolve the reference per pull semantics, so registry availability and auth remain required to confirm tags.

Do not treat `Always` as a fix for `ImagePullBackOff`. With a wrong token, missing manifest, or unreachable registry, forcing pulls on every start **simply repeats the failure**.

### 8.3. `IfNotPresent` Can Let Some Nodes Succeed While Others Fail

~~~text
Node A: image@sha256:abc already cached
Node B: fresh node, image not cached
imagePullPolicy: IfNotPresent

Pod on A: starts from cache
Pod on B: must pull image and hits 401/timeout
~~~

This commonly surfaces after:

- Cluster Autoscaler provisions a new node.
- Pods are evicted/drained onto another node.
- Kubelet image garbage collection evicts cached images.
- Node pool OS/runtime upgrades or architecture changes.

A Pod running on node A **does not prove** image pull works for disaster recovery. Test image pulls from a **fresh uncached node** in staging rather than trusting canaries on warm nodes.

### 8.4. Why Not Switch to `Never` to "Fix" an Incident?

`imagePullPolicy: Never` turns pull errors into `ErrImageNeverPull` on any node lacking the image. It couples workloads to local node caches and breaks reproducible scheduling and rollbacks. Use only in offline/preloaded setups with **verified image distribution mechanisms**.

### 8.5. The `latest` Tag Is Not a Versioning Strategy

With a mutable `latest` tag:

- Two Pods created minutes apart can pull **different images** if the tag moves.
- Rollbacks cannot reliably reproduce earlier state once the tag points elsewhere.
- Registry caches/mirrors can expose tag updates at different times.
- CI validation cannot cleanly bind to the exact running manifest.

Use immutable version tags and digests; track release artifacts, push times, platform manifests, and retention so rollbacks always target images **that still exist and remain pullable**.

## 9. Deployment, StatefulSet, Job, and Init Containers: Knowing Where to Fix

### 9.1. Fix the Controller Template, Not Individual Pods

Suppose a Deployment with two replicas specifies a bad tag:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: orders-preview
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/payments-api:missing-release
~~~

This is an **illustrative broken manifest**, not production-ready; do not apply directly. The Deployment controller manages ReplicaSets, which manage Pods. Deleting a failing Pod merely causes the controller to recreate it with **the exact same broken image**.

**Right approach:** update `spec.template.spec.containers[].image` in your Deployment/Helm/Kustomize/GitOps source of truth, or roll back to a revision verified to hold a valid image.

### 9.2. Identify Which Rollout/Revision Is Failing

~~~bash
kubectl -n NAMESPACE_NAME get deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME rollout status \
  deployment/DEPLOYMENT_NAME --timeout=120s

kubectl -n NAMESPACE_NAME describe deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME get replicasets \
  -l app=APP_NAME -o wide
kubectl -n NAMESPACE_NAME get pods \
  -l app=APP_NAME -o wide
~~~

Use the workload's actual labels—do not assume every chart uses `app=APP_NAME`. When unsure, read `spec.selector` on the Deployment and `metadata.ownerReferences` on the Pod.

Cross-reference:

- Which image tag/digest does the new ReplicaSet/revision specify?
- How many Pods in the old ReplicaSet remain Ready?
- What are `maxSurge`/`maxUnavailable` on the Deployment? Do they preserve availability while the new revision fails pulls?
- Has `ProgressDeadlineExceeded` appeared? That signals a stalled rollout, not the pull error itself.
- Is an HPA changing desired replicas mid-rollout?

### 9.3. Fix the Image Reference via GitOps/Source of Truth

For example, once the valid release is verified in the registry:

~~~yaml
# Corrected Pod template snippet in source of truth.
spec:
  containers:
    - name: api
      image: registry.example.com/team/payments-api:1.4.2
      imagePullPolicy: IfNotPresent
~~~

In production, ship changes via reviewed commits/releases and let the controller/GitOps sync them. There is no need to force-restart Pods separately once the Pod template changes; the controller rolls out a new revision per strategy.

### 9.4. Deployment Rollback When a New Release Is Broken

Read-only checks first:

~~~bash
kubectl -n NAMESPACE_NAME rollout history deployment/DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME describe deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME get replicasets -l app=APP_NAME
~~~

If your organization **permits direct kubectl operations**, and you verified the prior revision's image remains in the registry with valid credentials, you can roll back:

~~~bash
# MUTATING COMMAND — only after approval, verified namespace/context.
kubectl -n NAMESPACE_NAME rollout undo deployment/DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME rollout status \
  deployment/DEPLOYMENT_NAME --timeout=180s
~~~

**Warning:** GitOps/Helm controllers may re-apply the broken image if the source of truth remains unfixed. Rolling back via API without fixing the commit/chart/values triggers a "reconciliation war".

If the old revision's image was purged by registry retention or tokens expired, `rollout undo` will still hit **ImagePullBackOff**. Always confirm the target image **still exists and is pullable by nodes** before relying on rollback.

### 9.5. StatefulSet: Never Apply Deployment Habits Mechanically

StatefulSets carry stable identities, PVCs, and ordered updates. A Pod stuck on image pull during an update can block remaining ordinals under `OrderedReady`, depending on update strategy.

Procedure:

1. Inspect `kubectl describe statefulset` and which Pod ordinal is affected.
2. Compare `updateRevision`/`currentRevision`, `partition`, and Pod template.
3. Update image/credentials in the StatefulSet source of truth only after understanding rollout strategy.
4. If deleting a stuck Pod after fixing the template is required, follow the owner's StatefulSet runbook with full awareness of PVC and bootstrap order risks.
5. Never force-delete multiple stateful Pods or delete PVCs to "force re-pull an image".

### 9.6. Job/CronJob: Bad Images Can Cause Missed Schedules

A Job has `parallelism` and `backoffLimit`, yet pull failures keep Pods from ever running until the Job hits its deadline. A CronJob continuing on schedule may spawn failing Jobs or hit quota ceilings.

~~~bash
kubectl -n NAMESPACE_NAME get cronjob,job,pod
kubectl -n NAMESPACE_NAME describe job JOB_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.lastTimestamp
~~~

When fixing a CronJob image, note:

- Updating `CronJob.spec.jobTemplate` affects only Jobs **created afterward**.
- Existing Jobs/Pods keep their original template and do not auto-update like Deployments.
- Retries can duplicate work if partial side effects happened; ensure idempotency.
- Never manually trigger production financial/data Jobs just to test an image pull without duplicate protection.

### 9.7. A Single Pod Can Use Multiple Distinct Images

Example:

~~~yaml
spec:
  initContainers:
    - name: migrate-schema
      image: registry.example.com/team/migrator:1.4.2
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
    - name: telemetry
      image: vendor.example.org/agent:3.0
~~~

A `401` on a vendor sidecar image keeps the Pod unready even when the main API image pulls cleanly. A failing init container image prevents app containers **from ever starting**.

Therefore always inspect:

~~~bash
kubectl -n NAMESPACE_NAME get pod POD_NAME -o yaml
kubectl -n NAMESPACE_NAME describe pod POD_NAME
~~~

In automation, check `.status.initContainerStatuses`, `.status.containerStatuses`, and `.spec.*Containers[].image`. Never assume the first container is the one failing.

### 9.8. Ephemeral Debug Containers Also Require Pullable Images

Attaching an ephemeral debug container to a Pod requires pulling the debug image onto the node if not already cached. If the registry/debug image is unreachable, the debug container fails to start too. For a Pod already in `ImagePullBackOff`, you cannot rely on execing into a non-existent app container to debug.

Node-level debugging may require elevated privileges and host access; only platform owners should run it per runbook. Exhaust Events and registry/backend diagnostics before requesting node access.

## 10. Safe Lab: Valid Image vs. Nonexistent Tag

### 10.1. Goal, Scope, and Prerequisites

This lab creates two Pods in a **dedicated `image-pull-lab` namespace**, requiring no private registry, Secret, in-container Kubernetes API token, or network exposure:

1. `pull-ok` uses the public image `registry.k8s.io/pause:3.10` with a published tag.
2. `pull-bad-tag` uses the same repository with tag `training-tag-khong-ton-tai-20261129` to produce a **manifest/tag not found** error in a reachable registry.
3. Use `kubectl describe pod` and waiting reason/message to compare both.
4. Do not pull images in bulk, run load generators, or print credentials.
5. Clean up the entire namespace once evidence is gathered and ownership is confirmed.

**Run only in an authorized sandbox/staging cluster.** Never create failing Pods in production just to practice; registry rate limits can impact every tenant sharing a NAT IP.

### Step 1 — Verify Context and Permissions

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Once confirmed you are on the right sandbox:

~~~bash
kubectl create namespace image-pull-lab
kubectl auth can-i create pods -n image-pull-lab
kubectl -n image-pull-lab get pods
~~~

If you cannot create namespaces, request a **dedicated lab namespace**; never alter RBAC yourself or test inside live workload namespaces.

### Step 2 — Pod with a Valid Image

Save as `pull-ok.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pull-ok
  namespace: image-pull-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      imagePullPolicy: IfNotPresent
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 32Mi
~~~

This `pause` Pod serves no traffic and creates no Service. In clusters enforcing `Restricted` Pod Security Standards, default `pause` security contexts may fail policy—**do not relax PSA labels yourself**; ask platform owners for an allowlisted demo Pod or skip live execution.

~~~bash
kubectl apply --dry-run=server -f pull-ok.yaml
kubectl apply -f pull-ok.yaml
kubectl -n image-pull-lab get pod pull-ok -o wide
kubectl -n image-pull-lab describe pod pull-ok
~~~

If the cluster permits pulling from `registry.k8s.io`, node DNS/egress works, architecture matches, and quota has room, the Pod normally reaches Running. Remember **server-side dry-run does not pull images**, so a passing dry-run does not prove `registry.k8s.io` is reachable.

### Step 3 — Pod with a Bad Tag (Single Instance Only)

Save `pull-bad-tag.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pull-bad-tag
  namespace: image-pull-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: pause
      image: registry.k8s.io/pause:training-tag-khong-ton-tai-20261129
      imagePullPolicy: Always
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 32Mi
~~~

The chosen tag intentionally matches no official release; this exercises **nonexistent image errors**, not password/token brute-forcing. Never create extra copies or retry across multiple namespaces.

Validate and apply **only after server dry-run passes lab policy**:

~~~bash
kubectl apply --dry-run=server -f pull-bad-tag.yaml
kubectl apply -f pull-bad-tag.yaml
kubectl -n image-pull-lab get pod pull-bad-tag -o wide
kubectl -n image-pull-lab describe pod pull-bad-tag
~~~

**Expected result:** kubelet attempts the pull; Events record `Pulling` then `Failed` due to nonexistent tag/manifest, showing `ErrImagePull` or `ImagePullBackOff`. If network/CA/rate-limit errors hit first, the message will reflect that category instead; **never doctor outputs to force a textbook state**.

### Step 4 — Read the Exact Waiting Reason

~~~bash
kubectl -n image-pull-lab get pod pull-bad-tag \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" | "}{.state.waiting.reason}{" | "}{.state.waiting.message}{"\n"}{end}'

kubectl -n image-pull-lab get events \
  --field-selector involvedObject.name=pull-bad-tag \
  --sort-by=.lastTimestamp
~~~

If your cluster's Events API implementation omits Events under that field selector, use:

~~~bash
kubectl -n image-pull-lab describe pod pull-bad-tag
kubectl -n image-pull-lab get events --sort-by=.lastTimestamp
~~~

Record **reason, message, node, image, and timestamps**; no need to wait long for high retry counts. Recheck shortly afterward to observe `ImagePullBackOff` once kubelet applies backoff.

### Step 5 — Understand Why `logs` and `exec` Do Not Work

~~~text
Pod pull-bad-tag:
  container state: Waiting
  image: absent
  process: never launched

kubectl logs: no app logs because container never started
kubectl exec: no container/process to exec into
kubectl describe pod + Events: primary diagnostic sources
~~~

Do not interpret `kubectl logs` reporting "container waiting" as a logging bug. It is the natural consequence of image pull failing **before a container process exists**.

### Step 6 — Counter-Example on Authentication

Both Pods use **public images** with no pull secrets:

- `pull-ok` can run if node egress and image policy allow it.
- `pull-bad-tag` fails because the tag does not exist, **not automatically because an `imagePullSecret` is missing**.

Never create dummy Secrets, put corporate registry credentials into labs, or probe accounts/tokens with repeated requests. For real private-registry 401/403 failures, follow Section 6 with proper owners and auditing.

### Step 7 — Controlled Cleanup

~~~bash
kubectl config current-context
kubectl -n image-pull-lab get pod -o wide
kubectl get namespace image-pull-lab
~~~

Only if **you created the namespace exclusively for this lab**:

~~~bash
kubectl delete namespace image-pull-lab
~~~

If using a shared lab namespace, delete only `pull-ok` and `pull-bad-tag` owned by this exercise, leaving the namespace and team policies intact.

### 10.2. Acceptance Table

| Check | Expected Result | Meaning |
|---|---|---|
| Approved context/namespace | Right sandbox, only two demo Pods | Zero production risk. |
| `pull-ok` | Reaches Running when network/image/PSA allow | Node → registry can pull public images. |
| `pull-bad-tag` | Waiting with Failed Events | Missing tag/repo or another registry error observed. |
| Waiting reason | `ErrImagePull` then `ImagePullBackOff` may appear | Separates pull failure from retry backoff. |
| Pod logs | Unavailable before container starts | Identifies the right evidence source. |
| No credentials | No dockerconfigjson/tokens created or printed | Keeps lab free of Secret leaks. |
| Cleanup | Only owned Pods/namespace deleted | Prevents endless registry retries. |

**Do not treat the lab as failed if cluster policy blocks public registries.** Record the policy reason from Events, switch to a platform-approved allowlisted image, or analyze sample error messages without deploying live Pods.

## 11. Production Runbook for ImagePullBackOff

### 11.1. Step 0 — Assess Impact Before Modifying Anything

Before running any mutating command:

- Which cluster and namespace are affected? Dev, staging, or production?
- Is one Pod, one ReplicaSet, or **every workload** failing pulls?
- Are older-revision Pods still Ready and serving traffic?
- Do Service/Ingress/Gateway still have Ready endpoints, and have error rates/latency breached SLOs?
- Did a recent image rollout, Secret rotation, node pool upgrade, egress firewall edit, or registry cert change occur?
- Are HPA/Jobs/CronJobs multiplying failing Pods rapidly?
- Which platform/registry owner can check auth/network without exposing credentials?

If multiple unrelated services fail pulling from one registry simultaneously, suspect a **registry or node-infrastructure outage**, not individual app bugs; prevent teams from mass-restarting workloads.

### 11.2. Step 1 — Freeze the Snapshot with Read-Only Commands

~~~bash
kubectl config current-context
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.lastTimestamp

kubectl -n NAMESPACE_NAME get deployment,replicaset
kubectl -n NAMESPACE_NAME describe deployment DEPLOYMENT_NAME
~~~

Record Pod UID/name, Node, image string, container name, failure timestamps, and Events. When escalating outside the platform team, **sanitize** private registry hostnames/paths, tokenized URLs, and IAM identifiers per policy.

### 11.3. Step 2 — Classify the Root Error

| Specific Signal | Diagnostic Category | Remediation Direction |
|---|---|---|
| `manifest unknown`/`not found` | Image reference/artifact | Check CI push/tag/digest/garbage collection. |
| `unauthorized`/`no basic auth credentials` | Credential provisioning / registry auth | Pod/SA `imagePullSecrets`, same-namespace Secret, token expiry, node plugin. |
| `denied`/`insufficient_scope` | Repo permissions/identity | Registry IAM scoped pull, repo path, project policy. |
| `x509` | Node runtime CA/trust | Certificate chain, hostname, node bootstrap, platform owner. |
| `no such host`/`i/o timeout` | Node DNS/egress/network | Routes, proxy, firewall, NAT, private endpoints. |
| `429`/`toomanyrequests` | Rate limit | Throttle rollout concurrency, use mirror/cache, provider quota. |
| `no matching manifest for platform` | Node OS/architecture | Multi-arch build or schedule onto matching nodes. |
| `InvalidImageName` | Image reference syntax | Helm values / chart rendering / image rewrite. |

If an error fits none of these patterns, **do not force-label it auth**. Read verbatim `waiting.message` and platform-supplied kubelet/runtime logs.

### 11.4. Step 3 — Scope: Node, Image, Repo, or Namespace

Run targeted, controlled comparisons—never bulk test runs:

| Observation | Priority Lead |
|---|---|
| **All Pods with same image** fail across many nodes | Reference, registry outage, shared repo access/credentials. |
| Only Pods on a **new node pool** fail | Node IAM/credential provider/CA/DNS/proxy/platform. |
| Only **one namespace** fails | Pull Secret provisioning, ServiceAccount, namespace policy, repo identity. |
| Only **one repository** fails while others succeed | Repo name, token scope, artifact retention/manifest, repo policy. |
| Only **one tag/digest** fails | Artifact unpublished/deleted/architecture mismatch. |
| Only after **credential rotation** | Secret version, expiry, sync, node token cache/refresh. |
| Only during **HPA scale-out or node drain** | Image cache hid an earlier bug; fresh nodes must pull. |

**Avoid premature certainty:** multi-node failures can stem from a shared NAT/proxy, while single-namespace failures can come from selectors pinning that namespace onto one bad node pool. Use this table to pick the next check, not replace direct evidence.

### 11.5. Step 4 — Fix at the Proper Source

**Branch A: Wrong image reference**

1. Verify the published release artifact and manifest digest exist.
2. Fix the tag/digest in GitOps/Helm/Deployment template.
3. Apply/roll out carefully to staging/canary before production.
4. Watch Ready replicas and registry pull events.

**Branch B: Registry 401/403**

1. Verify Pod/SA references a pull Secret in the same namespace, or uses the right node credential provider.
2. Ask registry/security owners to check token expiry, scopes, and repo policies **without leaking credentials**.
3. Rotate/regenerate credentials via secret manager/approved automation.
4. Update Secret provisioning and workload template/SA if required; verify on a new Pod.
5. Never paste tokens into `kubectl describe` notes, chat, tickets, CLI history, or committed configs.

**Branch C: TLS/Network**

1. Have platform owners test connectivity **from node/runtime** to the actual registry endpoint.
2. Check DNS, proxy, CA chain, firewall, NAT, private endpoints, and mirrors.
3. Validate on a canary node / managed node image, then roll out node config per policy.
4. Never disable TLS verification or open cluster-wide Internet egress as a "quick fix".

**Branch D: Registry 429/Outage**

1. Pause concurrent rollouts/CI deploys where safe without violating SLOs.
2. Check provider status and rate-limit reset windows.
3. Route via approved mirrors, pull-through caches, or redundant registries.
4. Resume rollouts only after pull error rates drop and canary node pulls pass.

### 11.6. Step 5 — Choose Rollout/Rollback Based on Availability

| State | Recommended Decision |
|---|---|
| New revision fails, old revision still Ready | Preserve old capacity; roll back or fix template after verifying artifact. |
| All Pods fail after node replacement | Prioritize fixing registry/node auth/CA while keeping healthy running Pods untouched—do not mass-delete. |
| One StatefulSet Pod fails to start | Check update ordering, Pod ordinal, PVCs; follow StatefulSet runbook. |
| Job never ran due to bad image | Fix image in CronJob/Job source and assess safe business retry. |
| HPA scales replicas while Pods fail pulls | Shed/stabilize load risk, check Service endpoints/SLOs, fix pulls before raising capacity targets. |

If pausing a rollout via deployment controls, log the action and ensure it does not block hotfixes until resumed. Never delete all old ReplicaSets or force-rollout without a verified pullable image.

### 11.7. Step 6 — Verify Recovery with New Pods

Verification checks:

~~~bash
kubectl -n NAMESPACE_NAME get deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME rollout status \
  deployment/DEPLOYMENT_NAME --timeout=180s
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME get events --sort-by=.lastTimestamp
~~~

Confirm:

- Containers no longer show `ErrImagePull`/`ImagePullBackOff`.
- New Pods start on target nodes and reach Ready.
- Deployment `availableReplicas` meets desired count; new ReplicaSet is stable.
- Service/EndpointSlices hold live Ready endpoints if exposed.
- SLOs, latency, and error rates return to normal.
- HPA scale-outs or rollouts on fresh nodes do not re-trigger auth/registry failures.
- Old Pulling/Failed Events linger until TTL expiry; **do not mistake stale Events for an ongoing outage** once live state recovers.

### 11.8. If the Incident Persists

Request platform owners to supply evidence of:

- Kubelet logs around the `PullImage` timestamp.
- Container runtime logs/CRI error codes and registry mirror configuration.
- Node DNS/CA/proxy/egress connectivity checks.
- Redacted IAM/registry audit denial codes and token service trace IDs.
- Artifact metadata (manifest digest, platform index, retention status).

Host commands such as `crictl pull`, `journalctl -u kubelet`, reading runtime configs, or inspecting credential providers require host privileges and risk exposing Secrets. **Restrict them to authorized node diagnostic runbooks**—never ask app engineers to SSH into worker nodes just because a Pod shows `ImagePullBackOff`.

## 12. Preventing Image Pull Failures in CI/CD and Operational Design

### 12.1. Deploy Only After the Registry Confirms the Artifact

~~~mermaid
flowchart LR
    A["Build + Unit tests"]
    B["Scan + provenance/signature checks"]
    C["Push image manifest/layers"]
    D["Verify tag/digest available<br/>using target pull identity"]
    E["Promote immutable reference"]
    F["Canary Deployment"]
    G["Ready/SLO + scale/failover check"]
    H["Full rollout"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

A sound pipeline ensures:

1. Build success **does not mean published**; confirm manifest/layer push completion.
2. CI records the registry image digest alongside the release commit/artifact.
3. Registry retention preserves images needed for active rollbacks.
4. Verification tests pull permissions using the **target node/workload identity**, not just CI build credentials.
5. Canary pulls run on an uncached node in staging whenever possible.
6. Deployments monitor readiness/SLOs; a rollout timeout is never marked green just because `apply` exited 0.

### 12.2. Credential Lifecycles Must Have Clear Ownership

| Question | Required Control |
|---|---|
| Who issues registry tokens? | Explicit secret manager / registry IAM owner. |
| Where are tokens used? | Node credential provider or namespaced Secrets scoped to exact repos. |
| When do tokens expire? | Expiry inventory and automated rotation. |
| What if a token is revoked abruptly? | Registry audit/incident runbook, canary pull check, rollback plan. |
| Who can read Secrets? | Least-privilege RBAC, Secret encryption at rest, audit logging. |
| When a workload moves namespaces? | Provision Secret/SA in target namespace before deployment. |
| When node pools scale or change OS? | Validate IAM, DNS, CA, proxy, mirrors, and runtime config. |

**Never share** a single registry admin account across every namespace. Scoping credentials per team/repo contains the blast radius if a Pull Secret leaks or a CI token is revoked.

### 12.3. Immutable Image References and Retention

When deploying by digest, verify:

- The digest points to a build that passed security scans.
- The registry holds a multi-arch index/manifest matching all node pools.
- Every rollout and rollback target environment can pull that digest.
- Garbage collection/retention will not prune actively needed images.
- Promotion across staging and production registries preserves integrity and provenance.

Digest pinning eliminates mutable-tag drift, yet **cannot fix 401s, DNS, or x509 failures**. Supply-chain controls complement registry access policies rather than replacing them.

### 12.4. Separate Pull Availability from App Availability in Observability

Track:

- **Pull failure rate** by node pool, registry, repository, and auth/network class.
- **Image pull latency** and retry counts.
- **Pod time to Ready** after rollout/scale-out, broken down by image wait time.
- **Ready replicas** and Deployment rollout progress.
- **Service endpoints** and 5xx/p95 latency during rollouts.
- **Registry audit/429s** and token expiration forecasts.
- **Node scale-out tests** on fresh uncached node pools.

Exact metric names and labels vary by Kubernetes version, runtime, cloud provider, and telemetry stack. Never assume unverified standard metric names; build dashboards from metrics actually collected in your environment.

### 12.5. Limiting the Blast Radius of a Registry Outage

In DR planning:

- Keep healthy existing Pods running to serve traffic wherever possible; avoid system-wide force redeploys.
- Maintain maintenance schedules and capacity headroom so mass Pod recreation is unnecessary during registry outages.
- Consider registry mirrors/redundancy inside the same trust boundary with integrity verification.
- Separate CI build identities from node pull identities.
- Keep rollback images retained in registries with valid trust chains.
- Rehearse node pool replacement and cluster recovery in staging ahead of real DR events.

Local caches help resilience, yet **caching alone is not a DR strategy**: new/replacement nodes must pull images, and stale node caches cannot recover a cluster after full node replacement.

## 13. Practical Scenarios and How to Reason Through Them

### 13.1. Scenario A — CI Deploys Before Image Push Completes

**Context:** A pipeline applies a Deployment referencing `registry.example.com/payments/api:pr-125` right after build while the push job runs asynchronously. Early Pods hit `ErrImagePull` (`manifest unknown`); minutes later the push finishes and newer attempts succeed.

**Reasoning:**

- The root cause is **CI/CD ordering**, not node IAM or ServiceAccounts.
- Because the manifest eventually arrives, kubelet retries make the bug appear "self-healing", yet slow pushes keep re-triggering outages.
- Rollouts can time out with `ProgressDeadlineExceeded` before the push finishes.

**Durable fix:** promote only after push finishes and the manifest/digest verifies under target pull permissions; pass the immutable digest to deployment manifests to prevent mutable-tag races.

### 13.2. Scenario B — Right Secret Name, Wrong Namespace

**Context:** An app team creates `registry-pull` in namespace `tools`, while their Deployment runs in `payments-staging` referencing `registry-pull` in Pod spec. Events show `FailedToRetrieveImagePullSecret` or `unauthorized`.

**Reasoning:**

- `imagePullSecrets` resolves Secrets **strictly within the Pod's own namespace**.
- Registry credentials do not replicate across namespaces automatically.
- Another namespace's `default` ServiceAccount cannot bridge it.

**Fix:** have the secret provisioning workflow create the Secret properly in `payments-staging` with the right type, host, scope, and rotation; inspect new PodSpecs without printing Base64 tokens.

### 13.3. Scenario C — Existing Pods Run, New Node Reports 401

**Context:** HPA scales up under load and the scheduler places a new Pod onto a newly autoscaled node. Existing Pods stay Running; only new Pods hit `ImagePullBackOff` with `unauthorized`.

**Possibilities:**

1. Old Pods ran off cached images; the fresh node had to authenticate and pull.
2. The new node pool uses a different IAM role/credential provider.
3. The registry token expired while old nodes still held cached layers.
4. The new node uses a different proxy/CA/DNS path whose proxy error surfaces as auth failure.

**Checks:** compare node pools and runtime pull events; verify read-only pull rights of the node identity via platform owners; check token rotation/registry audit; run one risk-controlled canary Pod on a test node.

**Never** raise HPA `maxReplicas` to fix auth failures—higher desired replicas just spawn more unpullable Pods.

### 13.4. Scenario D — Registry Returns 429 After Mass Rollout

**Context:** Dozens of namespaces deploy simultaneously after a base image update, all routing outbound via one NAT IP. The registry returns `429 Too Many Requests`.

**Fix:**

- Pace rollout concurrency across teams/regions.
- Use an approved internal mirror, pull-through cache, or registry proxy.
- Verify authenticated rate tiers and registry provider limits.
- Roll out base image updates progressively under monitoring.
- Never delete Pods repeatedly to "restart pulls", which amplifies request storms.

This is a **capacity/registry access bottleneck**, not a reason to give every namespace a new `ClusterRoleBinding`.

### 13.5. Scenario E — Private Registry Using Internal CA on New Nodes

**Context:** A node pool upgrades its OS image. New Pods fail with:

~~~text
failed to do request: Head "https://registry.internal.example/v2/...":
x509: certificate signed by unknown authority
~~~

**Reasoning:** the node's container runtime does not trust the registry certificate chain. `kubectl` working on a laptop against the Kubernetes API server is unrelated.

**Fix:** platform team checks node bootstrap CA bundles, runtime registry trust settings, and cert/hostname chains; rolls out fixes via managed node images/provisioners; tests on a canary node.

**Never** mark the registry insecure, disable TLS verification, or copy private CA keys into Pods to bypass the error.

### 13.6. Scenario F — amd64-Only Image Scheduled onto arm64 Node

**Context:** Registry authentication succeeds, yet kubelet reports `no matching manifest for linux/arm64`. The Deployment runs fine on amd64 nodes and fails when scaling onto arm64 nodes.

**Solution:**

- Build and publish signed, verified multi-platform image indexes covering target architectures.
- If the app does not support arm64, configure `nodeSelector`/affinity per scheduling policy—**never** spoof architecture labels.
- Ensure amd64 pool capacity handles HPA/rollouts; pinning to amd64 can leave Pods Pending if that pool fills up.
- Verify init and sidecar images also publish manifests for the target platform.

**Never** try forcing an amd64 binary onto arm64 when unsupported by the runtime; fix image builds/scheduling instead of tweaking registry passwords.

### 13.7. Scenario G — Deploy "Succeeded" Yet ReplicaSet Is Not Ready

**Context:** `kubectl apply -f deployment.yaml` prints `configured`, and CI turns green. Afterward, Deployment Available replicas remain 0 because Pods hit `ImagePullBackOff`.

**Cause:** `apply` only verifies the API server stored the object—**it does not prove nodes can pull the image or processes become Ready**.

**Pipeline improvement:**

~~~bash
kubectl -n NAMESPACE_NAME apply -f deployment.yaml
kubectl -n NAMESPACE_NAME rollout status \
  deployment/DEPLOYMENT_NAME --timeout=180s
~~~

Pipelines must check rollout exit status alongside health probes/SLOs. On rollout timeout, pause/roll back appropriately and capture Events. Never ignore rollout timeouts just because `apply` exited 0.

### 13.8. Scenario H — Secret Rotated Yet No New Pods Created

**Context:** Credentials in `registry-pull` were rotated while all existing Pods stayed Running. The team assumes the fix works because no `ErrImagePull` appears.

**Issue:** running Pods do not re-pull immediately. Unchanged running Pods do not prove the new Secret works, node providers refreshed, or the registry accepts the new credential.

**Verification:** test with a canary Pod or controlled rollout on an uncached test node using the same ServiceAccount/template; inspect waiting reasons and registry audit logs. Leave healthy existing Pods running rather than restarting the whole cluster.

### 13.9. Scenario I — Private Image Pulls on Dev Laptop, Fails in Cluster

**Context:** A developer runs `docker pull registry.example.com/team/api:2.0` cleanly on a laptop, yet cluster Pods stay in `ImagePullBackOff`.

**Reasoning:** Docker CLI uses **local credentials** on the developer's machine, which says nothing about kubelet/CRI credentials, trust stores, or cluster networking.

**Fix:** inspect Pod `imagePullSecrets`/SA, node identity, and registry hosts in approved Secrets; check registry audit/token scopes and node DNS/TLS. Never commit `~/.docker/config.json` containing real credentials into Git or tickets.

### 13.10. Scenario J — Sidecar Image Fails Even When App Image Pulls Cleanly

**Context:** Container `api` uses a public image, yet an observability sidecar pulls from a private registry and receives 403. Pods show `0/2 Ready`, or an init-container sidecar blocks app startup depending on setup.

**Fix:** check **container names** in `containerStatuses` and `initContainerStatuses`, live images after admission injection, SA/registry credentials for that exact host, and sidecar policies. Never swap the main app image when Events specifically blame the sidecar.

### 13.11. Scenario K — Stale Registry Mirror Returns 404 While Origin Has Image

**Context:** CI verifies the digest exists on the origin registry, yet Kubernetes reports `manifest unknown` because the container runtime is configured to pull through an unsynced mirror.

**Fix:** platform owners inspect mirror mappings, caching/retention, fallback/replication behavior, namespace credentials, and the exact responding registry. Never hand-hack `containerd` on production nodes or point to untrusted mirrors that could alter image contents.

### 13.12. Scenario L — Pull Errors and Admission Denials Occurring Together

**Context:** A namespace just enabled PSA `Restricted`, while a new release image is also missing. Some Pods fail creation with `violates PodSecurity`; earlier Pods wait in `ImagePullBackOff`.

**Reasoning:** these are **two separate errors at two layers**. Pods blocked at admission have no `containerStatus` for `ErrImagePull`; only created/scheduled Pods reach image pulling.

**Runbook:** separate API/owner creation Events from Pod waiting statuses. Fix `securityContext`/PodSpec for admission and fix image/registry for pulls; never weaken namespace PSA just because an image hasn't been pushed yet.

## 14. Investigation and Safe Operations Checklist

### 14.1. Before Making Changes

- [ ] Verified `kubectl config current-context` and exact namespace/workload.
- [ ] Recorded Pod name, Node, container name, live image reference, and controller owner.
- [ ] Read `kubectl describe pod`, `Failed` Events before `BackOff`, and `waiting.reason/message`.
- [ ] Separated `Pending/FailedScheduling` from post-scheduling image pull failures.
- [ ] Separated `ErrImagePull` from `ImagePullBackOff` and `CrashLoopBackOff`.
- [ ] Assessed impact on Deployment replicas, Service endpoints, HPA, Job schedules, and SLOs.
- [ ] Avoided deleting/restarting healthy Pods before understanding the registry issue.

### 14.2. Checking the Image Reference

- [ ] Registry hostname/port and repository path match published artifacts.
- [ ] Tag/digest exists and was not purged by retention/GC.
- [ ] CI completed **push before deploy**.
- [ ] Image index supports node `kubernetes.io/os` and `kubernetes.io/arch`.
- [ ] Init/sidecar/ephemeral container images also checked.
- [ ] `imagePullPolicy` and cache effects understood; never using `Never` to hide auth bugs.
- [ ] Release uses digest/immutable reference with reachable rollback artifacts.

### 14.3. Checking Registry Authentication

- [ ] Pod `imagePullSecrets` points to the right Secret name in the **same namespace**.
- [ ] Secret metadata type is valid and provisioning/sync is healthy.
- [ ] Pod's ServiceAccount carries appropriate pull secrets if managed via SA.
- [ ] Kubernetes API tokens are not confused with registry pull tokens.
- [ ] Node credential provider/IAM holds pull rights for the target repo and node pool.
- [ ] Credentials are unexpired, rotated, and scoped pull-only with least privilege.
- [ ] Never printed `.dockerconfigjson`, Base64 auth, passwords, tokens, or tokenized URLs into logs.
- [ ] Never attached registry admin tokens or `cluster-admin` ClusterRoleBindings as a workaround.

### 14.4. Checking Network / TLS / Registry

- [ ] DNS/timeout/x509/429 error classified from actual messages.
- [ ] Verified node → registry path rather than guessing from laptop or Pod egress.
- [ ] Node DNS, proxy, NAT, private endpoints, and firewall/CA trust verified by platform.
- [ ] If mirrors are used, runtime's live endpoint and sync health confirmed.
- [ ] Rate limits mitigated via rollout pacing/caches rather than repeated Pod deletions.
- [ ] TLS verification never disabled and broad Internet egress never opened without security approval.

### 14.5. During Recovery

- [ ] Updated image/credentials in the proper source of truth (GitOps/Helm/Deployment/SA).
- [ ] Rollback uses only revisions verified to still have pullable images in the registry.
- [ ] New Pods on target nodes started and became Ready (not relying solely on old Running Pods).
- [ ] Deployment/StatefulSet/Job healthy and owner Events free of new errors.
- [ ] Service endpoints and SLO/latency/5xx back to normal.
- [ ] No reconciliation drift from GitOps or secret rotation controllers.
- [ ] Postmortem recorded: root cause, error details, blast radius, and recurrence prevention.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "ErrImagePull only happens when an imagePullSecret is missing." | Can come from bad tag/digest, registry/network/TLS, 429, architecture, or auth. |
| "ImagePullBackOff means the app is crashing repeatedly." | Image could not be pulled, so kubelet backs off retries; distinct from CrashLoopBackOff. |
| "ImagePullBackOff is a `Pod.status.phase` value." | Usually a container `state.waiting.reason`; Pod phase may still be Pending. |
| "RESTARTS=0 means no errors happened." | Container never launched, so restart count stays 0 despite pull failures. |
| "Just run `kubectl logs`." | Unstarted containers have no app logs; inspect Events and `waiting.message`. |
| "`kubectl exec` into the failing container to check DNS." | Cannot exec into a container never created/started. |
| "`kubectl apply deployment` succeeded so the image is valid." | API accepts the Deployment while kubelet pulls later; ReplicaSet Pods can still fail. |
| "Helm values show the right image so live Pods match." | Mutating admission/templates/revisions can alter images; read live PodSpec. |
| "Tag `latest` always resolves identically on every node." | Mutable tags shift and mirrors/caches diverge; pin immutable releases/digests. |
| "Pinning a digest removes the need for registry auth." | Registries still enforce credentials/permissions on digest pulls. |
| "If the tag exists, it runs on every node." | Multi-arch manifest/platform support must match node OS and architecture. |
| "Pull works on my laptop so the cluster can pull too." | Laptop and kubelet differ in DNS, network, credentials, and trust stores. |
| "Pod default ServiceAccount token works with private registries." | Kubernetes API identity differs from private registry pull credentials. |
| "An imagePullSecret in another namespace still works." | Referenced Secrets must reside in the **same namespace as the Pod**. |
| "If the Secret name exists, credentials are valid." | Secret could have wrong type/host, expired token, missing scope, or revocation. |
| "Base64 in dockerconfigjson means securely encrypted." | Base64 is encoding only; Secrets still need RBAC, encryption at rest, and auditing. |
| "Reading Secret YAML is a harmless debug step." | Can expose usernames/passwords/tokens; inspect metadata and registry audits first. |
| "`automountServiceAccountToken: false` blocks kubelet from using imagePullSecrets." | It governs mounting the API token inside containers, not kubelet pull Secrets. |
| "403 always means wrong password." | Can be repo/project IAM, token scope, registry policy, or proxy/firewall. |
| "404 always means the artifact doesn't exist." | Registries may mask missing permissions as 404; check both permissions and artifact. |
| "Admission `failurePolicy` fixes registry 401s." | Admission and registry authorization are completely separate layers. |
| "Granting `get secrets` RBAC to the app lets kubelet pull." | Kubelet pulls via Secret/node credential mechanisms separately; do not bloat app RBAC. |
| "Adding ClusterRoleBinding `cluster-admin` fixes registry 401." | False and dangerous; does not grant external registry pull permissions properly. |
| "Pod default-deny egress NetworkPolicy always breaks image pulls." | Pulls occur at node/runtime level; inspect node egress/networking. |
| "Disable TLS verify on x509 errors." | Fix the certificate chain, CA trust, and hostname on the node runtime instead. |
| "On 429, delete Pods so kubelet retries faster." | Amplifies request load and prolongs rate limiting. |
| "`imagePullPolicy: Always` re-downloads every layer every time." | Runtime can reuse cached layers by digest while still resolving/verifying the reference. |
| "`IfNotPresent` proves the registry is healthy because Pods run." | Pods can boot from cache while fresh nodes fail pulls. |
| "`Never` permanently cures ImagePullBackOff." | Fresh nodes lacking the image fail with `ErrImageNeverPull`, breaking recovery. |
| "Deployment `rollout undo` always succeeds." | Old revisions may lack retained images/permissions, or GitOps may overwrite the undo. |
| "If init container pulled fine, all Pod images are valid." | App, init, and sidecar containers each have independent images; any failure blocks Ready. |
| "Registry outages are purely dev issues and don't hurt availability." | Scale-outs, rescheduling, and DR rely on pulling images onto fresh nodes. |
| "Only one node failing proves the registry isn't involved." | Node pools, IAM, CAs, proxies, caches, and routes can differ per node. |
| "No old Events means no pull failure happened." | Events expire and aggregate; check logs, metrics, and timelines. |
| "Pod Ready on node A guarantees node B can pull." | Node B may lack cache, credentials, CA trust, or platform match. |

## 16. Self-Check Questions

1. Why can `kubectl apply deployment.yaml` succeed while its Pods end up in `ImagePullBackOff`?
2. What roles do kubelet, the scheduler, and the container runtime each play during image pulling?
3. How does `ErrImagePull` differ from `ImagePullBackOff`? Why is backoff not a process restart?
4. Why can a Pod have phase `Pending` while `STATUS` shows `ImagePullBackOff`?
5. Which Pod API fields reveal the waiting reason/message and live image reference?
6. Why are `kubectl logs` and `kubectl exec` not the first tools to use when an image fails to pull?
7. What causes does a `manifest unknown` Event suggest? When should you still check registry permissions despite a 404?
8. How do `unauthorized` and `insufficient_scope` differ in your initial hypothesis?
9. If a Pod in namespace A references imagePullSecret `registry-pull`, can a Secret in namespace B satisfy it?
10. When inspecting a Secret, how do you verify name and type without printing credentials?
11. What kind of data does `kubernetes.io/dockerconfigjson` store, and why is Base64 not encryption?
12. Does a Kubernetes API ServiceAccount token automatically work with every private registry? Why or why not?
13. How do `ServiceAccount.imagePullSecrets` and `Pod.imagePullSecrets` differ?
14. If you update `ServiceAccount` pull secrets, do existing Pods automatically update their PodSpecs?
15. Does `automountServiceAccountToken: false` affect kubelet's use of `imagePullSecrets`?
16. With cloud-managed registries, why inspect node identity/credential providers rather than only app workload identity?
17. Why can image pulls succeed on older nodes yet fail after HPA scale-out or node drain?
18. How do registry x509 errors differ from Kubernetes API TLS errors on a laptop?
19. Should a kubelet DNS `no such host` failure be debugged at Pod network level or node/runtime level?
20. HTTP 429 appears during mass deploys behind a NAT IP. What constitutes a safe rate-limit mitigation plan?
21. How do `imagePullPolicy: Always`, `IfNotPresent`, and `Never` differ?
22. Why is setting `imagePullPolicy: Never` the wrong way to fix private registry credential issues?
23. Which risks does switching from tags to digests solve, and which does it **not** solve?
24. If an image only supports `linux/amd64`, when will a Pod scheduled to `linux/arm64` fail?
25. How do you determine whether the failing image belongs to an init container, app container, or sidecar?
26. How do Job/CronJob image pull failures differ from Deployments regarding template updates and idempotency?
27. When rolling back a Deployment under GitOps, what must be ensured so the broken revision is not reconciled back?
28. When one namespace fails pulls while another succeeds, which Secret/SA/IAM/selector factors should be checked?
29. In the lab with `pull-ok` and `pull-bad-tag`, why is no Secret or dummy token needed?
30. Design a 6-step runbook for a production incident where a new release image returns 401 on a fresh node while 3 existing Pods remain Ready.

## 17. References and Version Limitations

Official references to verify against your exact Kubernetes/CRI version and registry:

1. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image names, tags/digests, `imagePullPolicy`, credentials, and runtime behavior.
2. [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): Docker config Secrets, Pod `imagePullSecrets`, and verification.
3. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName`, ServiceAccount `imagePullSecrets`, and token automount.
4. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity and API token lifecycle.
5. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): `kubectl describe`, Events, and classifying container errors.
6. [Kubernetes — Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/): debugging unrunning Pods and resource status.
7. [Kubernetes — Container Images (Kubelet Credential Provider)](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/): node-level credential providers for image registries.
8. [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/): kubelet/CRI and container runtime relationship.
9. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout status, history, undo, controller reconciliation.
10. [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): update strategy, ordinals, and stateful workload recovery.
11. [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): retries, deadlines, and cleanup for batch tasks.
12. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): scope of network policies vs. node egress.
13. [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): scheduling, requests/limits, and runtime resource constraints vs. pulls.
14. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): phases, container states, Waiting/Running/Terminated.
15. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API, manifests, blobs, and error classes.
16. [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md): multi-architecture manifests/indexes.

**Limitations:** `ErrImagePull`/`ImagePullBackOff` and container waiting reasons are universal Kubernetes signals, yet **exact error wording, backoff timings, registry auth challenges, token scopes, CRI implementations, kubelet credential providers, caching, node CA/proxies, and registry rate limits** depend on Kubernetes minor version, runtime, cloud provider, and registry. This guide presents a **classification workflow and lab template**, not a replacement for registry IAM audits or platform-managed node runbooks. Pending STEP 6 technical Content QA review.

**Key takeaway:** `ErrImagePull` means a pull attempt failed; `ImagePullBackOff` means kubelet is **backing off before retrying**. Neither reveals the root cause alone. Start from **live PodSpec + `waiting.message` + `Failed` Events**, then classify into **reference/tag/digest**, **registry 401/403 and same-namespace/scoped credentials**, **node DNS/proxy/TLS/429**, or **architecture/platform**. Fix at the right **source of truth** and verify using **fresh Pods on target nodes**, without printing credentials, deleting/restarting Pods en masse, granting `cluster-admin`, or disabling TLS to hide a registry error.
