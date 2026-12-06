# Configuring Images, Tags, Digests, and Image Pull Policies

In Kubernetes, a **container image** is the input used by kubelet and the container runtime to create containers inside a Pod. A Deployment may be accepted by the API server and still fail to run because the image name is wrong, the tag does not exist, registry access permissions are missing, the image does not support the node's CPU architecture, or the image pull policy is misconfigured. Conversely, updating a tag in the registry does not automatically replace running Pods with the new version.

This lesson belongs to the **Pods and Containers** chapter and helps you operate workloads on Kubernetes following the desired-state principle: declare images clearly, deploy and update in a controlled manner, observe actual running images, and troubleshoot image pull issues safely. These skills connect directly to Deployments, scheduling, RBAC, networking, registries, CI/CD, and software supply chain security.

After this lesson, you will be able to:

- Distinguish **image repository**, **tag**, and **digest**, and read image reference formats accurately.
- Explain the three `imagePullPolicy` values—`Always`, `IfNotPresent`, and `Never`—including default rules and caching behavior.
- Use digests to pin exact image contents, and understand manifest lists/image indexes on multi-architecture clusters.
- Declare images in Pods/Deployments, update images, monitor rollouts, and trace running images.
- Configure private registry access with `imagePullSecrets` or credential mechanisms appropriate to your distribution.
- Distinguish `ErrImagePull`, `ImagePullBackOff`, and `InvalidImageName` from application startup errors after the image has been pulled.

## 1. How Does a Container Image Participate in the Pod Lifecycle?

Operators declare the image in `spec.containers[].image` (or `initContainers[].image`). The API server records the PodSpec; the scheduler selects a node; kubelet on that node asks the **container runtime** via CRI to ensure the image is available before creating the container. The runtime may need to communicate with a registry, resolve the tag/digest, and use layers cached on the node.

~~~mermaid
flowchart TD
    USER["Manifest / GitOps / kubectl"] --> API["kube-apiserver stores PodSpec"]
    API --> SCHED["kube-scheduler assigns Pod to node"]
    SCHED --> K["kubelet on node"]
    K --> POLICY{"imagePullPolicy"}
    POLICY -->|"Always"| RESOLVE["Check/resolve image via registry"]
    POLICY -->|"IfNotPresent"| CACHE{"Matching image in node cache?"}
    POLICY -->|"Never"| LOCAL{"Image already on node?"}
    CACHE -->|"No"| RESOLVE
    CACHE -->|"Yes"| CRI["Container runtime creates container"]
    LOCAL -->|"Yes"| CRI
    LOCAL -->|"No"| FAIL["Cannot start container"]
    RESOLVE -->|"Authorized, valid image and platform"| CRI
    RESOLVE -->|"No"| FAIL
    CRI --> RUN["Container runs; probes and Pod status updated"]
~~~

This diagram summarizes the logic rather than describing every internal runtime operation. Kubelet does not directly run `docker pull`; it calls the configured CRI runtime, commonly containerd or CRI-O. One node may pull an image successfully while another fails due to differences in registry configuration, credentials, networking, architecture, or cache.

**Distinguish three states:** (1) the Pod has been created in the API; (2) the image is available on the node; (3) the container is running and ready to receive traffic. Completing an earlier step does not guarantee the next one succeeds. Even a `Running` Pod is not necessarily `Ready` if its readiness probe fails.

## 2. Image Naming Structure: Registry, Repository, Tag, and Digest

Image references can appear in the following forms:

~~~text
nginx
nginx:stable-alpine
docker.io/library/nginx:stable-alpine
registry.example.com/team/checkout-api:2.4.1
registry.example.com/team/checkout-api@sha256:<MANIFEST_DIGEST>
registry.example.com/team/checkout-api:2.4.1@sha256:<MANIFEST_DIGEST>
~~~

In these examples, `<MANIFEST_DIGEST>` is a **placeholder** to be replaced with an actual digest provided by the registry; it cannot be copied verbatim into a runnable manifest.

| Component | Example | Role |
| --- | --- | --- |
| **Registry** | `registry.example.com` | Registry host/endpoint storing the image, which may require authentication |
| **Repository** | `team/checkout-api` | Logical path identifying the image within the registry |
| **Tag** | `2.4.1` or `stable-alpine` | Human-readable reference name, usually representing a release or channel |
| **Digest** | `sha256:<MANIFEST_DIGEST>` | Content hash of a manifest/image index; identifies content according to registry data |
| **Full image reference** | `registry.example.com/team/checkout-api:2.4.1` | Value used in `containers[].image` |

For short names like `nginx`, common runtimes may apply default registries and namespaces per their resolution rules, typically leading to Docker Hub's `docker.io/library/nginx`. For CI/CD and production, specify the **full registry** to reduce ambiguity about image origin.

### 2.1. Tags Can Change Content

A **tag** is a named pointer to a manifest in a registry. Depending on registry policy, a tag can be reassigned to point to new content.

~~~text
Day 1:
  checkout-api:2.4.1 --> sha256:AAA...

Day 2, if the registry allows overwriting tags:
  checkout-api:2.4.1 --> sha256:BBB...
~~~

This leads to several risks:

- Two nodes pulling `:2.4.1` at different times may receive **two different contents**.
- Existing Pods continue running the container image created from the earlier pull; changing the tag in the registry does not update running containers automatically.
- A node with that tag cached and `IfNotPresent` may keep using the cached copy while a new node pulls a different copy.
- Investigating an incident using only `Pod.spec.containers[].image` may fail to distinguish the two builds because the PodSpec still shows the same tag.

Tags such as `latest`, `stable`, `prod`, or `1.0` **do not automatically guarantee** immutability. Version-numbered tags can also be overwritten if the registry does not enforce immutable tag rules.

### 2.2. Digests Identify Content, but Know What Is Being Hashed

A digest in the form `sha256:...` typically references an **OCI image manifest**, **Docker image manifest**, or **image index/manifest list** as returned by the registry. The manifest content determines the config and image layers (directly, or via child manifests for an image index). Therefore, using a digest locks down a specific artifact.

Example with a **verified** digest:

~~~yaml
containers:
  - name: api
    image: registry.example.com/team/checkout-api@sha256:<MANIFEST_DIGEST>
    imagePullPolicy: IfNotPresent
~~~

The digest must have the exact real hex value, matching manifest, and matching registry/repository. Writing `sha256:<MANIFEST_DIGEST>` only illustrates the syntax.

**Digests provide reproducibility, not automatic image security.** A malicious image can also be referenced by digest. Production requires combining trusted registry sources, publish permissions, vulnerability scanning, SBOMs, signatures/provenance, and appropriate verification policies.

### 2.3. Both Tag and Digest Can Be Specified Together

Reference syntax can include both at once:

~~~yaml
image: registry.example.com/team/checkout-api:2.4.1@sha256:<MANIFEST_DIGEST>
~~~

When both tag and digest are present, **the digest determines the content to pull**; the tag helps humans recognize the intended version but does not decide what gets downloaded. The displayed tag is no substitute for verifying the exact digest.

If the registry moves the tag to different content, a reference with a digest still points to the old digest. However, it remains pullable only if the registry still stores that artifact and the user/node has access; **pinning a digest does not stop a registry from deleting an artifact** under retention policies.

### 2.4. Multi-Architecture Images

A cluster may include both `amd64` and `arm64` nodes. Registries commonly publish an **image index / manifest list** pointing to the manifest for each OS and architecture.

~~~mermaid
flowchart TD
    IDX["Image index digest: sha256:INDEX..."] --> A["linux/amd64 manifest"]
    IDX --> B["linux/arm64 manifest"]
    A --> L1["amd64 config + layers"]
    B --> L2["arm64 config + layers"]
~~~

Pinning an **image index** digest still allows the runtime to pick the manifest matching the node's platform. Pinning a **single-architecture manifest** digest on a node that does not support that platform can fail during pull or execution (e.g., `exec format error`). When promoting an image to production:

1. Verify the platforms published in the registry.
2. Check `kubernetes.io/arch` and `kubernetes.io/os` on your nodes.
3. Test Pods on the target node group.
4. Use `nodeSelector`/affinity if the workload supports only one architecture.

Example:

~~~bash
kubectl get nodes -L kubernetes.io/arch -L kubernetes.io/os
~~~

## 3. imagePullPolicy: Always, IfNotPresent, and Never

The `imagePullPolicy` field sits inside **each container's** configuration, not under Pod or Deployment metadata:

~~~yaml
spec:
  containers:
    - name: api
      image: registry.example.com/team/checkout-api:2.4.1
      imagePullPolicy: IfNotPresent
~~~

| Value | How Kubelet/Runtime Handles Container Startup | When to Consider? | Risks to Remember |
| --- | --- | --- | --- |
| **Always** | Every time the container starts, kubelet asks to resolve the image via the registry; existing image data matching the digest can be reused from cache | When you always want to resolve tags at the registry; environments requiring pull-access checks | Depends on registry/network/auth to resolve; **does not mean re-downloading every byte** |
| **IfNotPresent** | Pulls only if a matching image is not already present in the node cache | Workloads with stable version tags or digests; reduces registry round-trips | With mutable tags, caches across nodes may hold different contents |
| **Never** | Never pulls from a registry; uses only images already on the node | Air-gapped labs or testing preloaded images when node images are tightly managed | Pod fails if the chosen node lacks the image; hard to scale to new nodes |

### 3.1. `Always` Does Not Mean "Always Re-Download Everything"

In `Always` mode, kubelet checks the registry to resolve the referenced image content. If the runtime already has the layers corresponding to the digest returned by the registry, cached data is typically reused. Therefore:

- Do not conclude the registry "wasn't contacted" just because many megabytes weren't downloaded.
- Registry or credential failures can break new container startups even when a node already has cached layers.
- `Always` **does not update a running container** immediately when a tag changes; a container/Pod must be recreated via an appropriate operational change.

### 3.2. `IfNotPresent` and Consistency Across Nodes

With `IfNotPresent` and a mutable tag:

~~~text
Node A cached team/api:prod      -> digest D1
Registry updates tag :prod       -> digest D2
Node B has no cache and needs Pod -> pulls digest D2
Node A starts a new Pod          -> may reuse cached digest D1
~~~

As a result, Pods with identical `spec.containers[].image` end up running two different builds. **The most reliable solution for reproducible deployments is using a verified digest**, rather than merely switching to `Always`.

### 3.3. `Never` Fits Only Actively Managed Node Images

`Never` requires the image to exist in the image store of the exact container runtime on the **scheduled node**. An image sitting on an admin laptop, in another Docker Engine, or on another node is not visible to kubelet.

If the node lacks the image, the status can report an error such as `ErrImageNeverPull`. Using `Never` on a multi-node cluster requires ensuring every eligible node has been preloaded with the exact image reference/content, or pinning scheduling to prepared nodes.

Do not use `Never` merely to work around network or registry permission issues in production: that makes rollouts and recovery on new nodes unreliable.

## 4. Default imagePullPolicy Rules and Traps When Editing Images

When a user **omits** `imagePullPolicy`, Kubernetes sets a default at object creation time:

| Image Declared at Creation | Default `imagePullPolicy` |
| --- | --- |
| No tag (e.g., `nginx`) | `Always` |
| Tag `:latest` (e.g., `nginx:latest`) | `Always` |
| Tag other than `latest` (e.g., `nginx:1.27` or `nginx:stable-alpine`) | `IfNotPresent` |
| Digest reference `@sha256:...` | `IfNotPresent` |

These are Kubernetes's standard defaults; admission policies or cluster-level settings can alter actual behavior. Some clusters enable the **AlwaysPullImages** admission controller to enforce `Always` for stricter image access control when nodes share caches across users.

### 4.1. Defaults Are Set at Creation and Do Not Auto-Update With New Tags

This easily causes bugs during updates:

1. You create a Deployment with `image: nginx:1.27` without specifying `imagePullPolicy`. The container in the Pod template receives the default `IfNotPresent`.
2. You change the image to `nginx:latest`. Kubernetes **does not automatically switch** the already-defaulted policy to `Always` just because the image changed to `:latest`.
3. Result: new Pods may continue using `IfNotPresent` unless the policy is explicitly updated.

The reverse can also happen: creating with `:latest` and then switching to a specific version tag leaves the policy as `Always`.

**Best practice:** write `imagePullPolicy` explicitly in manifests with clear operational requirements, especially when switching between tags and digests or using templates/Helm charts with varying values. Never guess the policy from the current image alone; inspect the actual field:

~~~bash
kubectl -n <NAMESPACE> get deployment <NAME> \
  -o jsonpath='{.spec.template.spec.containers[*].imagePullPolicy}{"\n"}'
~~~

### 4.2. Updating a Tag in the Registry Does Not Trigger a New Rollout

The Deployment controller watches changes to the **Pod template** and Deployment configuration fields; it does not directly monitor whether a registry tag now points to a new manifest.

For example, two builds/pushes both use `checkout-api:prod`:

~~~text
CI push 1: checkout-api:prod -> digest A
Deployment Pod template: image=checkout-api:prod

CI push 2: checkout-api:prod -> digest B
Deployment Pod template remains unchanged
=> Deployment does not auto-rollout just because the registry updated the tag
~~~

Some Pods restarted later might run A or B depending on policy/cache. For traceable deployments, CI/CD should make an **explicit manifest change**, such as updating the digest from A to B in the Pod template and letting the Deployment roll out.

~~~yaml
# Before
image: registry.example.com/team/checkout-api@sha256:<DIGEST_A>
# After
image: registry.example.com/team/checkout-api@sha256:<DIGEST_B>
~~~

The two lines above illustrate before/after states, **not** two simultaneous `image` keys in a single container.

## 5. Obtaining and Verifying Digests Properly

The digest referenced in `image: ...@sha256:...` should be obtained from a **verified registry** at artifact release time. It can be retrieved via CI/CD, registry tools, or appropriate CLIs.

Example on a machine with `crane` (a registry CLI tool; not a built-in Kubernetes command):

~~~bash
crane digest docker.io/library/nginx:stable-alpine
~~~

The output may be a `sha256:...` string. If using Docker Buildx on a machine with Docker/Buildx installed:

~~~bash
docker buildx imagetools inspect docker.io/library/nginx:stable-alpine
~~~

Check the digest of the index or manifest along with the list of supported platforms. **Digests can change per publish and per chosen manifest type**; never copy a random digest from the Internet into production.

### 5.1. Is a Pod's Image ID the Manifest Digest to Pin?

Inspect images from Kubernetes:

~~~bash
kubectl -n <NAMESPACE> get pods -o custom-columns='NAME:.metadata.name,REQUESTED_IMAGE:.spec.containers[*].image,RUNTIME_IMAGE_ID:.status.containerStatuses[*].imageID'
~~~

`status.containerStatuses[].imageID` shows the image identifier reported by the runtime. Depending on the runtime, it may look like `docker-pullable://...@sha256:...`, `containerd://sha256:...`, or another format, and is **not guaranteed to always be a pullable manifest digest suitable after `@sha256:`**. Some runtimes report the image config digest or an internal value.

Therefore:

- Use `imageID` to **investigate and compare** actual images across Pods.
- Take the **pullable manifest/index digest** from the registry or artifact metadata published by CI/CD to **pin** manifests.
- If using a registry mirror/proxy or multi-platform architectures, check the actual image reference used by the nodes.

### 5.2. Recording Artifacts in the Pipeline

A release handoff record might look like:

~~~yaml
release:
  application: checkout-api
  sourceCommit: "<commit-id>"
  imageRepository: "registry.example.com/team/checkout-api"
  imageTag: "2.4.1"
  imageDigest: "sha256:<VERIFIED_MANIFEST_OR_INDEX_DIGEST>"
  platforms:
    - linux/amd64
    - linux/arm64
  verification:
    registryAccess: passed
    signaturePolicy: passed
    vulnerabilityScan: passed
~~~

This is an **example release record**, not a Kubernetes manifest and not real test results. It helps CI/CD, security, and DevOps trace from a commit to the image digest and the running Deployment.

## 6. Declaring Images in Pods, Deployments, and Init Containers

### 6.1. Simple Pod

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-single
  namespace: image-lab
  labels:
    app: image-demo
spec:
  containers:
    - name: web
      image: docker.io/library/nginx:stable-alpine
      imagePullPolicy: IfNotPresent
      ports:
        - containerPort: 80
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
~~~

PodSpec holds **each container** and its own image. When a Pod has multiple containers or init containers, each container's pull policy is also set individually, for example:

~~~yaml
spec:
  initContainers:
    - name: prepare-data
      image: registry.example.com/team/prepare-data:1.3.0
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c", "echo ready"]
  containers:
    - name: app
      image: registry.example.com/team/app@sha256:<MANIFEST_DIGEST>
      imagePullPolicy: IfNotPresent
~~~

The snippet above only illustrates `spec`; it is not a complete Pod manifest. If an init container's image fails to pull, the Pod may not reach the step of running application containers.

### 6.2. Deployment and the Right Update Path

A Deployment is more suitable than a standalone Pod when managing replica counts and rolling updates:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: image-lab
  labels:
    app: image-demo
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: image-demo
  template:
    metadata:
      labels:
        app: image-demo
    spec:
      containers:
        - name: web
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
~~~

`Deployment.spec.template.spec.containers` is where the image for Pods created by the Deployment is declared. When you change the image digest in the Pod template, the Deployment controller creates/adjusts a ReplicaSet, the ReplicaSet controller creates new Pods, the scheduler chooses nodes, kubelet/runtime pulls the image, and readiness determines when Pods are ready.

**Do not directly edit the image on a Pod managed by a Deployment** to deploy a new version. When the Pod is replaced, the controller creates Pods from the Deployment/ReplicaSet template; editing the Pod directly does not persist changes in desired state.

## 7. Private Registries and imagePullSecrets

For images in a private registry, nodes need valid authentication to pull them. Kubernetes provides **`imagePullSecrets`**, referencing a Secret containing Docker registry credentials in the Pod's namespace.

### 7.1. Three Things That Must Be Right

1. **Endpoint and DNS/network:** the node/container runtime must reach the registry, traversing any proxy/firewall/CA as configured.
2. **Valid credentials:** account/token has read permission on the target repository, is not expired, and matches the registry host.
3. **Secret in the right namespace:** a Pod's `imagePullSecrets` only references Secrets in the **same namespace**. Secrets in other namespaces cannot be used directly.

Example Pod using an existing Secret:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-api
  namespace: team-a
spec:
  imagePullSecrets:
    - name: registry-pull-credentials
  containers:
    - name: app
      image: registry.example.com/team/private-api@sha256:<MANIFEST_DIGEST>
      imagePullPolicy: IfNotPresent
~~~

In systems where many workloads share a registry, you can also attach `imagePullSecrets` to a **ServiceAccount** so Pods using that ServiceAccount receive the configuration when created. Verify actual Pods, because updating a ServiceAccount does not necessarily update already-running Pods.

### 7.2. Creating a Secret From a Credential File

If you already have a Docker config JSON file containing read credentials for images, you can create a Secret in the target namespace:

~~~bash
kubectl -n team-a create secret generic registry-pull-credentials \
  --from-file=.dockerconfigjson=/secure/path/config.json \
  --type=kubernetes.io/dockerconfigjson
~~~

**Never put real tokens into lessons, Git repositories, or CI logs.** The `config.json` file must have a valid Docker credential structure and be generated/distributed via a secret manager or an organization-approved mechanism. Standard Kubernetes Secrets store `data` in base64; base64 **is not security encryption**. Restrict RBAC Secret read permissions, enable encryption at rest appropriately, and rotate tokens per policy.

If using `kubectl create secret docker-registry ... --docker-password=...`, passwords passed on the command line can leak into shell history or process listings. Prefer secret-management workflows that minimize credential exposure.

### 7.3. Registry Credentials Are Not ServiceAccount Tokens

A ServiceAccount is typically used to authenticate to the **Kubernetes API**, whereas `imagePullSecrets` holds credentials for the **container image registry**. These two permissions are separate:

- A Pod having permission to call the Kubernetes API does not mean the runtime automatically has permission to pull private images.
- A node already having a cached image does not prove the Pod's image pull credentials are valid.
- Some managed environments use **node identity**, **credential provider plugins**, or dedicated registry integrations instead of or alongside `imagePullSecrets`; follow your distribution and provider documentation.
- Kubernetes RBAC controls who can create/edit/read Secrets and Pods; repository read access is governed by the registry/cloud IAM.

### 7.4. CA, Proxy, and Image Registry Mirror Issues

In enterprise clusters, nodes may need to trust an internal registry's CA or route through a mirror/proxy. Registry/trust configuration is applied at the **node and container runtime**, not merely inside the application container. Installing a CA inside the app image usually **will not fix** TLS errors when the runtime has not yet pulled the image.

Do not disable TLS verification to "get Pods running temporarily" in production. Add the trusted CA, fix the endpoint/credentials, and verify the image digest once connectivity succeeds.

## 8. Hands-On Lab: Observing Images and Pull Policies

### 8.1. Preparation

Prerequisites: a test cluster accessible via `kubectl`, permission to create namespaces/Deployments, and nodes able to reach Docker Hub or an appropriate registry mirror. **No private-registry credentials are needed** for the basic lab.

The commands below assume a Bash/Unix shell. If using PowerShell, combine multi-line commands onto one line or convert to appropriate line continuation syntax.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace image-lab
~~~

Create `image-demo.yaml` on your admin machine with **Deployment `web` from Section 6.2**. Then:

~~~bash
kubectl -n image-lab apply -f image-demo.yaml
kubectl -n image-lab rollout status deployment/web --timeout=180s
kubectl -n image-lab get deployment,replicaset,pod -l app=image-demo -o wide
~~~

If the cluster blocks pulling `docker.io/library/nginx:stable-alpine`, substitute an equivalent Nginx image from an internal registry approved by your operations team and record the exact reference so the lab remains reproducible.

### 8.2. Viewing Images in the Template and Actual Pods

~~~bash
# Image the Deployment desires for future Pods
kubectl -n image-lab get deployment web \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{"\t"}{.image}{"\t"}{.imagePullPolicy}{"\n"}{end}'

# Requested image and runtime-reported imageID for each Pod
kubectl -n image-lab get pods -l app=image-demo \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image,POLICY:.spec.containers[*].imagePullPolicy,IMAGE_ID:.status.containerStatuses[*].imageID,NODE:.spec.nodeName'
~~~

Expectation: the Pod template uses `IfNotPresent`, and Pods share the same image reference. `imageID` is meaningful only once the runtime has created/reported the container; before pulling/running, it may be empty. If `imageID` differs across Pods sharing the same tag, inspect the registry, cache, platform, and pull timing.

### 8.3. Viewing Image Pull Events

~~~bash
kubectl -n image-lab get pods -l app=image-demo
kubectl -n image-lab get events --sort-by=.lastTimestamp
kubectl -n image-lab describe deployment web
~~~

Pick an actual Pod name from `get pods`:

~~~bash
kubectl -n image-lab describe pod <POD_NAME>
~~~

In Events, you may see messages such as `Pulling`, `Pulled`, `Created`, `Started`, or errors if the registry/runtime ran into issues. When an image is already cached, the message may say the image is already present. **Events have limited retention**, not permanent logs of all operations.

### 8.4. Verifying That "Restart Does Not Mean a New Version"

~~~bash
kubectl -n image-lab rollout restart deployment/web
kubectl -n image-lab rollout status deployment/web --timeout=180s
kubectl -n image-lab get replicasets,pods -l app=image-demo
~~~

`rollout restart` changes an annotation in the Pod template, causing the Deployment to create new Pods. **This is an intentional template change**, but when the image references a mutable tag with `IfNotPresent`, you cannot conclude new Pods received a new artifact. Some Pods may use cache. Exact traceability requires the digest from the registry and runtime `imageID`.

### 8.5. Testing Controlled Image Changes

To demonstrate a rollout when the declared image changes, in the lab you can switch from `stable-alpine` to another available Nginx tag, such as `stable`, if your registry provides it:

~~~bash
kubectl -n image-lab set image deployment/web web=docker.io/library/nginx:stable
kubectl -n image-lab rollout status deployment/web --timeout=180s
kubectl -n image-lab rollout history deployment/web
kubectl -n image-lab get pods -l app=image-demo \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image,NODE:.spec.nodeName'
~~~

Unlike merely re-pushing a tag to the registry, `set image` actually updates `Deployment.spec.template` and triggers a rollout. Even so, the `stable` tag is still **mutable**; in production operations, move to a verified digest.

If the update fails, `rollout status` may time out; inspect `describe deployment`, the new Pods, and events. Do not assume bumping to a new tag always succeeds.

### 8.6. Trying Digest Pinning (Extension)

Obtain the real **manifest or image index digest** of the image from the registry using an appropriate tool (Section 5). After confirming the digest can be pulled on the target node platform:

~~~bash
# Replace <VERIFIED_DIGEST> with the exact sha256:... string obtained from the registry.
# The command below is a template only; do not run the placeholder verbatim.
kubectl -n image-lab set image deployment/web \
  'web=docker.io/library/nginx@<VERIFIED_DIGEST>'
kubectl -n image-lab rollout status deployment/web --timeout=180s
~~~

For example, the value passed to `web=...@sha256:...` must contain a valid digest. After updating, the Pod template records the new image reference; CI/CD can store that digest as proof of the deployed artifact.

### 8.7. Cleaning Up the Lab

~~~bash
kubectl delete namespace image-lab
~~~

Run this only after confirming this namespace was created solely for practice and contains no data to keep. Deleting a namespace affects **all** namespaced resources inside it.

## 9. Safe Image Update Workflow With Deployments and GitOps

A repeatable release workflow should follow this chain:

~~~mermaid
flowchart LR
    SRC["Source commit"] --> BUILD["Build image"]
    BUILD --> TEST["Test + scan + verify provenance"]
    TEST --> PUSH["Push registry"]
    PUSH --> DIGEST["Record image digest"]
    DIGEST --> GIT["Update manifest/Helm/GitOps"]
    GIT --> ROLL["Deployment rollout"]
    ROLL --> VERIFY["Readiness + image + logs + SLO"]
~~~

**Key CI/CD steps:**

1. Build a deterministic artifact and push it to an access-controlled registry.
2. Retrieve the real digest **after pushing**; for multi-arch, record the image index digest and tested platforms.
3. Run scans/signing/provenance checks and enforce appropriate image admission policies.
4. Update `Deployment.spec.template.spec.containers[].image` to the approved digest in the declarative source (GitOps/Helm/Kustomize).
5. Roll out with `readinessProbe`, `resources.requests`, and `maxSurge`/`maxUnavailable` tuned to capacity, quota, and availability requirements.
6. Monitor `rollout status`, `status.conditions`, `imageID`, error rates, latency, and app metrics; retain artifact source metadata for investigation.
7. Maintain a strategy to roll back to a known-good digest if testing/monitoring fails.

### 9.1. Changing Images via kubectl

For Deployments not managed by GitOps or in a lab:

~~~bash
kubectl -n <NAMESPACE> set image deployment/<DEPLOYMENT_NAME> \
  '<CONTAINER_NAME>=registry.example.com/team/api@sha256:<VERIFIED_DIGEST>'

kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout history deployment/<DEPLOYMENT_NAME>
~~~

This is a command template with placeholders. In GitOps production, direct `kubectl set image` edits may be overwritten by the GitOps controller; updating the source manifest in Git is usually the right choice.

### 9.2. Rollback and Rollback Limits

~~~bash
kubectl -n <NAMESPACE> rollout undo deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

`rollout undo` reverts a Deployment to a previous revision's Pod template **if ReplicaSet history is still retained**; it does not guarantee the registry still holds the old image artifact, that application data remains compatible, or that database schemas were rolled back. If mutable tags were overwritten, an older revision referencing the same tag does not guarantee reproducing the old artifact either. Pinning digests lowers this risk, though artifact retention and a data rollback plan are still required.

### 9.3. Rollout Strategy and Resource Considerations

Large images or registry rate limits can slow down rollouts and put network/disk pressure on nodes. With `maxSurge`, `maxUnavailable`, and `readinessProbe`:

- **MaxSurge** controls how many extra Pods can be created during a rolling update; it does not add node capacity.
- **MaxUnavailable** limits how many Pods can be unavailable during an update per Deployment semantics.
- **Readiness** prevents sending traffic to Pods that are not ready yet.
- **PodDisruptionBudget** and autoscaling can interact with operations, though PDB is not a mechanism that guarantees every rolling update succeeds.
- **Kubelet/runtime image garbage collection** can evict cached images when disk space runs low; caches must not be treated as permanent artifact storage.

## 10. Troubleshooting Image Pull Errors by Symptom

When a Pod fails to start, inspect statuses and Events before editing manifests:

~~~bash
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

| Signal / Symptom | Possible Causes | What to Check |
| --- | --- | --- |
| `InvalidImageName` | Malformed image reference, missing/invalid digest | Read `spec.containers[].image`; verify registry/repo/tag/digest |
| `ErrImagePull` | Pull failed: missing tag/digest, registry error, 401/403, TLS, network, platform | Read verbatim message in `describe pod`, kubelet/runtime logs |
| `ImagePullBackOff` | Kubelet failed to pull and is waiting before retrying | Find underlying pull error in Events; fix cause, wait for retry or deploy valid image |
| `ErrImageNeverPull` | `imagePullPolicy: Never` but node lacks the image | Preload into the right runtime on target nodes or change policy/distribution method |
| `401 Unauthorized` / `403 Forbidden` | Secret in wrong namespace, expired/insufficient token, wrong registry identity | Check `imagePullSecrets`, ServiceAccount, node identity, and repo permissions |
| `manifest unknown` / `not found` | Tag/digest or repository path does not exist / unpublished | Verify artifact in registry, digest, and retention |
| `no matching manifest for ...` | Image does not provide the node's platform | Check node OS/architecture, image index, and child manifests |
| `x509: certificate signed by unknown authority` | Runtime/node does not trust registry CA | Check runtime CA/trust store, registry endpoint/proxy |
| `i/o timeout`, `connection refused`, DNS failure | Node cannot reach registry, or proxy/firewall/DNS issue | Check node networking, DNS, and registry mirror config |
| `toomanyrequests` / rate limit | Registry download rate limit, low token/anonymous quota | Check registry policy; use authentication and appropriate cache/mirror |
| Prolonged `ContainerCreating` | Could be image pull, CNI, or CSI/volume | Inspect Events; do not blame every case on the image |
| `CrashLoopBackOff` after `Pulled`/`Started` | Container ran then exited, or probe/config caused restart | `kubectl logs`, `--previous`, exit code, liveness/startup probes |

### 10.1. Image Errors, Scheduler Errors, and Application Errors Are Different

~~~text
Pod Pending, FailedScheduling:
    -> check CPU/memory, node selector, affinity, taints, PVC binding

Pod bound to node, ErrImagePull / ImagePullBackOff:
    -> check image reference, registry, auth, network, platform

Container created, CrashLoopBackOff:
    -> check entrypoint, app logs, config, probes, dependencies

Pod Running but not Ready:
    -> check readiness probe, app/port/dependencies, and Service endpoints
~~~

For example, a `Pending` Pod with `FailedScheduling` due to insufficient CPU on nodes is a scheduling issue; changing `imagePullPolicy` will not give the scheduler more capacity. Conversely, if the image pulled fine and the application crashed, check application logs instead of merely retrying the pull.

### 10.2. A Repeatable Investigation Sequence

**Step 1 — Confirm workload and namespace:**

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT_NAME> -o yaml
kubectl -n <NAMESPACE> get pods -o wide
~~~

**Step 2 — Check which node the Pod is on, and its image and policy:**

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.containers[*].image}{"\n"}{.spec.containers[*].imagePullPolicy}{"\n"}{.status.containerStatuses[*].imageID}{"\n"}'
~~~

**Step 3 — Read Events and verbatim messages:**

~~~bash
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Events have limited retention and may be aggregated; sometimes you need kubelet/runtime logs on the exact node. On managed Kubernetes, use the node/control-plane logging mechanisms supported by your provider.

**Step 4 — If the image ran but the container failed:**

~~~bash
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME>
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --previous
~~~

`--previous` only returns data if the runtime still retains logs from the previous container instance. If the Pod could not create the container due to an image pull failure, `kubectl logs` may have no output yet; Events are more informative.

**Step 5 — Fix at the configuration source:** correct the image reference/digest/credential/CA or registry mirror in GitOps/manifests/node runtime depending on root cause, then observe the new rollout. Avoid mass-deleting Pods to "retry": if the desired state is still broken, the controller will recreate Pods with the same error.

## 11. Safe Operations: Versions, Registry, RBAC, and Supply Chain

### 11.1. Choosing Policies by Scenario

| Scenario | Preferred Configuration | Reason |
| --- | --- | --- |
| Reproducible production Deployment | Pin verified manifest/index digest, `IfNotPresent` or org-mandated policy | Each revision points to a deterministic artifact |
| Cluster with `AlwaysPullImages` admission | Follow `Always` and credential policies | Ensures registry access policy is enforced per cluster rules |
| Lab with public images | Clear tag and explicit policy; `IfNotPresent` is fine | Easy to practice, though recording artifacts helps reproduce results |
| Frequently updated image reusing one tag | Switch to unique digests per release in manifests | Prevents nodes from running inconsistent cached tags |
| Offline/air-gapped cluster | Internal registry or preloaded verified images; `Never` only when all nodes are controlled | Avoids external registry dependency at startup |
| Multi-architecture cluster | Pin matching image index, test per platform | Prevents missing-manifest errors for node architecture |

No single policy choice replaces pre-release checks. For instance, `Always` resolves against the registry but does not prove an image is signed or vulnerability-scanned; `IfNotPresent` with a digest still needs pull permissions when a node does not yet have the artifact.

### 11.2. Registry and Artifact Controls

High-impact principles:

1. **Least-privilege publishing:** only CI/CD or release accounts should have push rights; runtime environments only need pull.
2. **Immutable tags / retention:** if using version tags, consider blocking overwrites; configure retention to preserve artifacts needed for rollback revisions.
3. **Digest pinning:** record digests in source manifests, keeping links to commits, build provenance, and test results.
4. **Image scanning and artifact signing:** apply vulnerability scanning, signatures/provenance, SBOMs, and admission policies suited to organizational requirements.
5. **Node/registry trust:** configure CAs, proxies, DNS, mirrors, and credential providers properly across node groups, especially when autoscalers provision new nodes.
6. **Least privilege on credentials:** `imagePullSecrets` and RBAC permissions must live in the proper namespace/ServiceAccount; Secrets must not appear in logs/chat or be committed to Git in plaintext/base64.
7. **Track actual state:** compare PodSpec, `imageID`, events, release digests, and app metrics rather than relying solely on displayed tags.

### 11.3. Image Pulls and Pod Networking Have Different Responsibility Layers

Image pulling happens before the application container runs. Pull errors usually involve **node/runtime connectivity to the registry**, not necessarily the Pod network created by CNI. A NetworkPolicy restricting Pod traffic is not the sole or direct mechanism controlling node registry access. On `ImagePullBackOff`, check the node-to-registry path first; once containers are running and the app cannot communicate, investigate DNS, Services, CNI/NetworkPolicy, and downstream dependencies.

## 12. Self-Check Questions

**1. Does the tag `:2.4.1` guarantee the image never changes?**  
No. A tag can point to a different manifest if the registry allows overwrites. To lock content, use the digest of a verified artifact.

**2. Does `imagePullPolicy: Always` force the runtime to re-download every layer for every Pod?**  
No. The runtime can reuse cached layers when the digest matches; `Always` mainly forces checking/resolving the image via the registry each time kubelet starts the container.

**3. Create a Deployment with `nginx:1.27`, then edit the image to `nginx:latest`. Does the policy automatically switch to `Always`?**  
You cannot assume that. Default policies are populated at object creation; to change behavior, update `imagePullPolicy` explicitly and verify the Pod template.

**4. Why can Pods on nodes A and B have different `imageID`s for the same tag `api:prod`?**  
The tag may have been overwritten in the registry, policies/caches/mirrors may differ, or the images may target different platforms. Compare digests, node architectures, registry resolution, and pull times.

**5. A Pod reports `ImagePullBackOff`—should you check `kubectl logs` first?**  
If the container could not be created, logs may not exist yet. Read `kubectl describe pod` and Events first to find the underlying registry, image, auth, or network error.

**6. Can an image pull Secret in namespace `a` be referenced directly by a Pod in namespace `b`?**  
No. `imagePullSecrets` requires the Secret to be in the same namespace as the Pod. Provision appropriate credentials in the target namespace or use a supported node/provider mechanism.

**7. Is pinning the digest of a `linux/amd64`-only image safe on `arm64` nodes?**  
Not guaranteed. Verify the image index/platforms or constrain node scheduling; digest pinning does not convert architectures.

**8. A tag in the registry was replaced with a new build, yet the Deployment did not replace Pods. Why?**  
Because changing a tag in the registry does not change `Deployment.spec.template`. A controlled rollout is needed, preferably by updating the manifest to the new digest.

**9. If a Pod already shows an `imageID`, can you copy that string directly into `image: ...@sha256:...`?**  
Not always. The runtime may report a config digest or internal ID. Obtain the manifest or image index digest from the registry/pipeline for pinning.

**10. Does `rollout undo` guarantee returning to the exact old binary when using mutable tags?**  
No. The older revision may reference a tag that was overwritten, and the registry may have deleted the artifact. Digest pinning and managed retention are essential for reproducibility.

## 13. Quick Reference Table and Further Reading

| Task | Example or Field to Inspect |
| --- | --- |
| Declare image | `spec.containers[].image` |
| Declare pull policy explicitly | `spec.containers[].imagePullPolicy` |
| Lock image content | `registry/repository@sha256:<MANIFEST_DIGEST>` |
| Read Deployment image | `kubectl get deployment <NAME> -o yaml` |
| Read actual Pod image | `kubectl get pod <NAME> -o yaml` and `status.containerStatuses[].imageID` |
| Change image to roll out | `kubectl set image deployment/<NAME> <CONTAINER>=<IMAGE>` |
| Monitor rollout | `kubectl rollout status deployment/<NAME>` |
| Investigate image pull failure | `kubectl describe pod <NAME>` and `kubectl get events` |
| Configure private registry | `spec.imagePullSecrets` or supported ServiceAccount/node credential provider |
| View node architecture | `kubectl get nodes -L kubernetes.io/arch -L kubernetes.io/os` |

Official documentation for your Kubernetes version and container runtime:

- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, tags/digests, and `imagePullPolicy`.
- [Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — Docker registry credentials and `imagePullSecrets`.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod templates, rolling updates, and rollouts.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod/container statuses and failure meanings.
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — ServiceAccounts and how Pods use credentials.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifests, configs, layers, and image indexes.

**Core mindset:** `image` in PodSpec expresses the artifact the workload intends to run; a **tag** is a mutable reference name, a **digest** locks content, and **`imagePullPolicy`** governs how kubelet/runtime resolves against the registry and uses cache when starting containers. A reliable deployment requires traceable image references, proper registry permissions, node platform support, observed rollouts, and a recovery plan grounded in known artifacts.
