# Managing Image Pull Permissions and Private Network Registry Connectivity in Alibaba Cloud ACK

## 1. Objectives and Context

**Container Service for Kubernetes (ACK)** is Alibaba Cloud's managed Kubernetes service. In the **CLOUD_PROVIDERS_ALIBABA** module, applications may run on ECS worker nodes connecting to VPC, OSS, databases, and other services. When deploying images onto ACK, applications will not start if nodes cannot retrieve container images from **Alibaba Cloud Container Registry (ACR)** or a private registry.

Pulling an image successfully requires two conditions simultaneously:

1. **Authorization:** the identity used for pulling is accepted by the registry and permitted to read the repository.
2. **Network connectivity:** the node can resolve DNS, establish connections and TLS, and download manifests and layers from the registry endpoint over a valid network path, preferring **private network/VPC** where supported.

These two conditions are independent. Having RAM permissions with the wrong network path still times out; reaching HTTPS on the registry without valid credentials returns 401/403.

After this lesson, learners can:

- Describe the image pull path from PodSpec through kubelet/container runtime to the registry.
- Distinguish Kubernetes RBAC, ServiceAccount, imagePullSecrets, RAM/ACR roles, and ACK credential mechanisms.
- Create and reference Secrets of type **kubernetes.io/dockerconfigjson** in the right namespace.
- Design private pulls from ACK ECS worker nodes to ACR using appropriate endpoints/VPC connections.
- Test DNS, TCP/443, TLS, repository authentication, manifests/layers, and CPU architectures.
- Diagnose ImagePullBackOff/ErrImagePull layer by layer.
- Propose separating pull/push permissions, rotating tokens, limiting public egress, auditing, and cost control.

**Limitations:** Editions, regions, endpoints, ACR VPC access settings, and ACK–ACR integration features are subject to change. This lesson uses conceptual examples and placeholders; before deploying, consult official guides for the **exact region, ACK cluster mode, ACR edition, and instance**.

## 2. The Path of an Image Pull

Kubernetes does not require application containers to fetch their own images. That job is performed by **kubelet** and the **container runtime** on the worker node before the container starts.

~~~mermaid
sequenceDiagram
    participant CI as CI/CD
    participant API as Kubernetes API
    participant SCH as Scheduler
    participant N as Kubelet on ECS worker
    participant CR as Container runtime
    participant ACR as ACR Registry

    CI->>API: Create Deployment/PodSpec with image reference
    API->>SCH: Pod awaits placement
    SCH-->>API: Bind Pod to node
    N->>API: Read PodSpec and applicable pull credentials
    N->>CR: PullImage(image, authentication)
    CR->>ACR: DNS + TCP/TLS + Registry API
    ACR-->>CR: Authorized manifest and layers
    CR-->>N: Image ready
    N->>CR: Create and start container
    N-->>API: Update Pod status and Events
~~~

Key points:

- **Image reference** specifies registry domain, namespace, repository, and tag/digest.
- **Kubelet/runtime** needs pull credentials and node-level network connectivity.
- **A Pod with open egress NetworkPolicy** does not guarantee the node can download images; image pulls generally happen from the host runtime, not inside an already-running Pod.
- **RRSA/Pod workload identity** used by a workload after startup does not automatically grant kubelet credentials for the initial image pull.
- An image already in **node cache** can let Pods run on old nodes while new nodes fail to pull.

ACK variants using ECI/serverless do not necessarily share the same node and network setup as **ACK managed clusters with ECS node pools**. Labs focus on ECS node pools; for other cluster modes, verify supported mechanisms.

## 3. Identifying ACR, Registry Domains, and Image References

**Alibaba Cloud Container Registry (ACR)** stores, manages, and distributes container images. ACR offers editions such as **Personal Edition** and **Enterprise Edition**, differing in resources, access management, VPC connectivity, and service capabilities. Do not assume all editions share the same endpoints or limits.

Image reference pattern:

~~~text
<registry-domain>/<acr-namespace>/<repository>:<tag>

Syntax example with placeholders:
registry-vpc.<region>.aliyuncs.com/shop/api:v1.4.2
~~~

**The domain above is a placeholder, not a provisioned endpoint.** In certain ACR Personal Edition scenarios, Alibaba Cloud uses naming with VPC/intranet suffixes; in Enterprise Edition, domains may be tied specifically to the ACR instance. Copy the exact **image pull address** from the ACR Console/API and verify supported private endpoints.

| Component | Meaning | Risk if wrong |
| --- | --- | --- |
| Registry domain | Hostname connected to by kubelet/runtime | Wrong DNS/route/TLS or unintended public endpoint |
| ACR instance/edition | Service owning the registry/repository | Mismatched VPC access/permission capabilities |
| ACR namespace | Repository grouping scope | Confusing with Kubernetes namespace |
| Repository | Name where images are stored | 404/manifest unknown or denied |
| Tag | Version label that may be updated | Inconsistent rollout if tags are mutable |
| Digest | Content identifier of manifest | Enables pinning exact builds |
| Manifest/platform | Layer list, architecture | Image incompatible with linux/arm64/amd64 |
| Credential | Permission to pull a set of repositories | 401/403 or expired token |

**Kubernetes namespace** and **ACR namespace** are two distinct concepts. Sharing the same name does not automatically grant permissions or share Secrets.

### 3.1. Non-ACR Registries

ACK can pull images from external or self-managed registries like Harbor if:

- Nodes have network connectivity to the registry and blob/layer endpoints.
- The registry supports standard container registry protocols used by ACK runtimes.
- Valid DNS and trusted TLS certificates exist.
- Valid credentials and policies are configured.
- The registry handles pull concurrency during node autoscaling.

Kubernetes `imagePullSecrets` rules apply, but RAM/ACR permissions and ACR private endpoints have no effect on external registries outside Alibaba Cloud.

## 4. Distinguishing Permission Layers

| Mechanism | Purpose | Automatically allows pulling private images? |
| --- | --- | --- |
| Kubernetes RBAC | Who can get/create/update Pods, Secrets, ServiceAccounts, Deployments | **No** |
| Kubernetes ServiceAccount | Workload identity for Kubernetes API; can list pull Secrets | **Not by default** |
| imagePullSecrets | Registry credentials used by kubelet | **Yes**, if host and scope match |
| Alibaba Cloud RAM role/policy | Who can invoke ACR and cloud service APIs | **Only when the pull mechanism uses that identity** |
| ACR repository authorization | Whether a principal may read a specific repository | **Required** for private images |
| ACK–ACR integration | Integrated credential retrieval on pull if supported | **Can** reduce manual Secrets |
| RRSA/Pod workload identity | Cloud permissions for programs running inside Pods | **Not by default** for kubelet pulls |
| VPC/SG/routes | Connectivity from nodes to registry endpoint | **Does not** replace authorization |

Three completely distinct errors:

1. Deployer can create a Kubernetes Deployment yet lacks pull credentials: Pod reports Unauthorized.
2. Node has valid credentials yet ACR VPC connection is broken: Pod reports timeout.
3. Registry is reachable and credentials are valid yet tag does not exist: manifest unknown or not found.

**Never escalate RAM permissions to fix a DNS error. Never open public Internet access to fix a wrong Secret.**

### 4.1. Pull and Push Permissions Must Be Separated

~~~text
CI/CD builder:
  Push permission to approved repositories only
  Should not automatically have permission to delete/create any repository

ACK worker pull identity:
  Read/pull permission for images to deploy
  Does not need push/delete image permissions

Application Pod identity:
  Permissions required for the app to use OSS/DB/APIs after startup
  Should not have registry push rights unless business-required
~~~

If administrative credentials are reused across namespaces, leaking one Kubernetes Secret lets an attacker replace images. Grant **pull-only** access, scoped by repository/namespace, short-lived where possible, with a revocation procedure.

## 5. Strategies for Granting Pull Permissions to ACK

Common options:

| Option | Mechanism | Strengths | Constraints |
| --- | --- | --- | --- |
| ACK–ACR integration | Credential helper or ACK/ACR-managed mechanism per cluster/edition | Reduces manual Secrets | Depends on region, edition, IAM setup, and cluster mode |
| Secret dockerconfigjson | Pod points to registry username/token | Easy to understand, works across private registries | Rotation, scoping, and Secret protection |
| ServiceAccount + imagePullSecrets | Multiple Pods share pull credentials in a namespace | Standardizes workloads | Avoid attaching overly broad credentials |
| Node/kubelet credential provider | Runtime obtains credentials via compatible plugin/identity | Reduces static PodSecret tokens | Requires supported ACK features and node management |

**Choose based on actual capability**, rather than assuming integration works automatically just because ACK and ACR are both Alibaba Cloud. Check official docs on pull permissions in ACR Personal/Enterprise, same/cross-account, private endpoint limits, and rotation.

### 5.1. Check ACK–ACR Integration First

1. What type of ACK cluster and node pool is it?
2. Does the ACR instance/edition support pull integration for that cluster?
3. Is the registry in the same region or another region?
4. Are the cluster and ACR in the same account or cross-account?
5. Which role/token does the integration fetch credentials from?
6. Does it require enabling an add-on or binding the ACR instance/VPC?
7. Is credential refresh automatic?
8. Can a fresh node without cached images pull a brand-new digest?

If any condition is unclear, never assume cloud-native mechanisms already granted permissions. Verify with a test Pod on an eligible node and inspect logs/events.

### 5.2. When to Use imagePullSecrets?

- Self-managed or non-ACR registries.
- ACK/ACR edition lacks suitable integrated credential helper support.
- Clear per-Kubernetes-namespace credential separation is needed.
- Learning Kubernetes or transitioning from systems without credential helpers.

Plan token rotation and **pull-only** scopes; a Secret holding an expired token breaks future pulls even while already-running Pods stay unaffected.

## 6. Creating a Kubernetes imagePullSecret in the Right Namespace

Kubernetes uses Secrets of type **kubernetes.io/dockerconfigjson**. The payload holds Docker registry auth config under the **.dockerconfigjson** key.

Structural example (credentials redacted):

~~~json
{
  "auths": {
    "registry.example.internal": {
      "username": "pull-only-user",
      "password": "<secret-from-approved-provider>",
      "auth": "<base64-of-username-colon-password>"
    }
  }
}
~~~

This JSON example has no real credentials; generate valid values per your registry's method. For ACR, **the host in auth config must match the actual registry domain referenced** in the image field. If a Pod references a private domain while the Secret only authorizes a different public domain, the runtime may fail to send credentials.

### 6.1. Illustrative Command to Create the Secret

~~~bash
# Use only on sandbox with test credentials; never paste production tokens
kubectl create namespace ack-pull-lab

kubectl -n ack-pull-lab create secret docker-registry acr-pull \
  --docker-server="registry-vpc.<region>.aliyuncs.com" \
  --docker-username="PULL_ONLY_USER" \
  --docker-password="REPLACE_WITH_TEST_SECRET"
~~~

**Warning:** passing passwords in CLI arguments can expose them via shell history, process listings, logs, and CI output. This is a **syntax example**, not a production secret-handling guide. In real environments, use a secret vault, approved Secret delivery, or ACK–ACR credential integration; never commit tokens to Git.

### 6.2. Attaching the Secret to a Pod

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pull-check
  namespace: ack-pull-lab
spec:
  imagePullSecrets:
    - name: acr-pull
  containers:
    - name: api
      image: registry-vpc.<region>.aliyuncs.com/learning/api:v1.0.0
      imagePullPolicy: Always
~~~

Domain, namespace, repository, and tag are **placeholders**. Substitute an existing authorized test image matching the node platform. If targeting ACR EE, use the exact private pull domain of that instance, not the sample domain.

### 6.3. Secrets Are Scoped to One Namespace

A Secret `acr-pull` created in **ack-pull-lab** is not automatically available in other namespaces. When a Pod reports **FailedToRetrieveImagePullSecret**, check:
- Which namespace is the Pod actually in?
- Does the Secret exist in that same namespace with the exact name?
- Is the Secret type `dockerconfigjson`?
- Does the ServiceAccount/PodSpec actually reference it?

Inspection commands without printing plaintext:

~~~bash
kubectl -n ack-pull-lab get secret acr-pull
kubectl -n ack-pull-lab describe secret acr-pull
kubectl -n ack-pull-lab get pod pull-check
kubectl -n ack-pull-lab describe pod pull-check
~~~

Never paste Secret data into tickets or chat. **Base64 is not encryption**: anyone allowed to read full Secrets can decode them.

## 7. ServiceAccounts Help Standardize imagePullSecrets

A Kubernetes ServiceAccount can declare `imagePullSecrets` so Pods referencing it inherit the pull credentials.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: application-puller
  namespace: ack-pull-lab
imagePullSecrets:
  - name: acr-pull
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: ack-pull-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      serviceAccountName: application-puller
      containers:
        - name: api
          image: registry-vpc.<region>.aliyuncs.com/learning/api:v1.0.0
          imagePullPolicy: Always
~~~

Key notes:

- A ServiceAccount **does not store credentials directly**; it references a Secret in the same namespace.
- Kubernetes admission may copy `imagePullSecrets` from the ServiceAccount into Pods that do not specify their own; inspect the resulting PodSpec.
- Avoid editing the namespace's **default** ServiceAccount when a dedicated account works: avoid granting pull credentials to unrelated Pods.
- Kubernetes RBAC for a ServiceAccount does not grant ACR read permissions.
- RRSA lets Pods obtain cloud credentials after startup in supported scenarios; it does not automatically replace `imagePullSecrets` for kubelet.

Verification commands:

~~~bash
kubectl -n ack-pull-lab describe serviceaccount application-puller
kubectl -n ack-pull-lab get deployments
kubectl -n ack-pull-lab get pods -o wide
POD_NAME="REPLACE_WITH_ACTUAL_POD_NAME"
kubectl -n ack-pull-lab describe pod "$POD_NAME"
~~~

## 8. RAM and Cross-Account ACR Access

When **ACK is in account A and ACR is in account B**, there are at least two challenges:

1. **Principal or credential** of ACK has read/pull rights on account B's repository via supported sharing/delegation mechanisms.
2. **Worker node network** reaches the private registry endpoint across a cross-account/cross-VPC architecture.

Things to verify:

- Whether the ACR edition supports cross-account RAM roles/trust and repository access.
- Policies limit pulls strictly to required namespaces/repositories.
- Which account owns credential refresh/revocation and auditing.
- ACR instance VPC connections and private routes/access are configured properly.
- Cross-region/cross-VPC limits: do not assume CEN/VPC peering automatically makes an ACR private endpoint usable over every route.

**RAM registry read permissions do not create network routes. VPC peering does not grant pull permissions.** Never put account B's admin password into a Kubernetes Secret in account A.

## 9. Connecting to the Registry over a Private Network

Seeing "VPC" in an image domain does not prove every image byte travels privately. Verify endpoints, DNS names, returned IPs, and actual flows.

### 9.1. Distinguishing ACR Personal and Enterprise

- With **ACR Personal Edition**, certain regions and setups provide public and VPC/intranet domains; use the official pull address of the repository.
- With **ACR Enterprise Edition**, **instance-specific domains** and VPC connection features must be explicitly configured in ACR administration.
- Whether ACK can access private ACR from another VPC/region/account depends on edition, quotas, and service terms.

**Do not convert a public host into a private host by manually editing characters in the domain string.** Use only endpoints confirmed compatible by the ACR Console/API.

### 9.2. Connection Control Diagram

~~~mermaid
flowchart TD
    subgraph VPC["ACK VPC in eligible region"]
      N["ECS node: kubelet/containerd"]
      D["DNS resolver"]
      S["Security Group / NACL / route"]
      N --> D
      N --> S
    end
    S --> E["Provisioned ACR private endpoint or VPC connection"]
    E --> R["ACR private repository"]
    CI["CI/CD push identity"] --> R
~~~

Each component to verify:

| Component | What must be proven | Symptom |
| --- | --- | --- |
| Node VPC/vSwitch | Worker sits in a network authorized for ACR | Cannot reach endpoint |
| ACR VPC connection | Connection enabled/supported for target VPC | Timeout or missing endpoint |
| DNS resolution | Private name returns expected IP range | NXDOMAIN, wrong IP |
| Routing | Node has a route to the endpoint | Network unreachable, timeout |
| Security Group | Egress TCP/443 and required flows allowed | Handshake timeout |
| Network ACL | Return flows allowed on right direction/ports | TCP timeout/intermittent failure |
| Proxy/firewall | Container runtime not forced out unintended public path | TLS errors or misrouted connections |
| TLS certificate | Valid hostname/SNI and CA | x509 unknown authority |
| Authorization | Credentials/token have read rights | 401/403 |
| Manifest/layers | Both manifest and all blobs download | Pull stalls mid-layer |

### 9.3. Node Egress Differs from Pod Egress

Image pulls on ECS worker nodes originate from the host runtime. Investigate on:
- ECS worker node Security Groups.
- Route tables and vSwitch NACLs.
- Host DNS resolver and containerd/proxy config.
- ACR private domain/VPC access.
- Blob/layer download paths.

Do not inspect only Pod NetworkPolicy. A running Pod reaching the registry with curl **does not prove kubelet has permissions**; and a Pod stuck in `ImagePullBackOff` cannot run network commands inside the app container anyway.

### 9.4. Is a NAT Gateway Needed?

If a private endpoint supports the **entire** image pull flow and nodes have private routes, image pulling itself may not need public Internet/NAT. However, nodes may still need NAT for bootstrapping, OS updates, other dependencies, or external registries depending on design.

Before removing NAT from an environment, audit **all dependencies** and test on a fresh node restricted strictly to private paths. Do not conclude safety from already-running older Pods.

## 10. Checking DNS, TCP/TLS, Registry API, and Layers

~~~mermaid
flowchart TD
    A["Node needs to pull image"] --> B{"Can resolve registry domain?"}
    B -->|No| D["Check domain, DNS resolver, region"]
    B -->|Yes| C{"TCP/443 and TLS valid?"}
    C -->|No| E["SG/NACL/route, proxy, CA/SNI"]
    C -->|Yes| F{"Auth/permissions valid?"}
    F -->|No| G["Secret, RAM/ACR rights, token expiry"]
    F -->|Yes| H{"Manifest and blobs downloadable?"}
    H -->|No| I["Tag/digest, platform, layer endpoints"]
    H -->|Yes| J["Image ready, kubelet starts container"]
~~~

### 10.1. A 401 Response Is Not Necessarily a Network Error

Registry HTTP APIs normally require authentication. Calling HTTPS **/v2/** without credentials returning **401 Unauthorized** can be normal: DNS, TCP/TLS, and the registry service responded, simply noting the request lacks a token.

Conversely:
- **no such host** or **NXDOMAIN**: wrong DNS/domain.
- **i/o timeout**: route, SG/NACL, proxy, endpoint, or network issue.
- **x509: certificate signed by unknown authority**: CA trust chain.
- **certificate valid for X, not Y**: hostname/SNI mismatch.
- **unauthorized/denied** when runtime sent credentials: investigate principal, token, or repo scope.
- **manifest unknown**: wrong or missing repository/tag/digest/platform.

Never disable TLS validation or add `insecure-registry` in production just to bypass CA errors. For registries using internal CAs, install trusted CAs via ACK-supported **node/container runtime** procedures and ensure new nodes inherit the same trust store.

### 10.2. Registry APIs May Redirect to Blob Endpoints

Downloading an image is more than the initial registry request. The runtime fetches a manifest and multiple layers/blobs, which may hit different hosts/URLs or storage backends depending on ACR/registry architecture.

One successful HTTPS request to the registry domain **does not prove a full image can be pulled**. If the manifest downloads yet a layer times out, check:
- Actual target host redirected to for blob downloads.
- DNS, routes, TLS, and network policies to that host.
- Whether temporary signed tokens/URLs are still valid.
- Bandwidth, packet loss, and rate limits.
- Whether the private endpoint supports the layer download path properly.

Never guess layer service hostnames; obtain them from edition documentation and runtime/access logs in authorized environments.

## 11. Image Pull Policies in PodSpec

### 11.1. imagePullPolicy

| Value | Core behavior | Risk if misunderstood |
| --- | --- | --- |
| **Always** | Kubelet checks registry at startup; cached layers may be reused | Does not necessarily re-download every byte |
| **IfNotPresent** | Skips pull if image is cached locally | Masks registry errors on old nodes |
| **Never** | Uses local images only, never contacts registry | Pods fail immediately on nodes lacking the image |

Kubernetes has defaulting behavior based on tag and Pod creation time; specify explicitly when control is desired. A Pod on an old node succeeding with `IfNotPresent` **does not prove new nodes have credentials and network reachability**.

### 11.2. Pin Digests Instead of Mutable Tags

Images can be referenced by tag:

~~~text
registry.example.internal/shop/api:v1.4.2
~~~

or digest:

~~~text
registry.example.internal/shop/api@sha256:<manifest-digest>
~~~

Pinning digests reduces the risk of overwritten tags or nodes running different images under the same tag. The digest above is a placeholder; CI must publish and record the real digest.

### 11.3. x86 and Arm Architectures

ACK node pools may run **linux/amd64** or **linux/arm64** nodes per ECS options. Registry images must have manifests matching the node architecture, or a multi-platform manifest list for mixed clusters.

A **no matching manifest for linux/arm64** error is not a RAM/Secret issue. Check node label **kubernetes.io/arch**, CI build targets, and manifest lists.

### 11.4. Cached Images on Old Nodes Can Mask Failures

When testing pull policies:
- Use a fresh uncached test tag/digest where feasible.
- Test on an eligible, properly managed node.
- Inspect Events and logs for the actual pull attempt.
- Never randomly delete production image caches to force tests.
- Repeat smoke tests on fresh nodes when scaling node pools.

## 12. Protecting Registry Secrets and Supply Chain Controls

### 12.1. Base64 Secrets Are Not Encryption

Kubernetes `dockerconfigjson` Secrets store auth credentials in base64 representation in the API. Anyone authorized to read full Secrets can decode credentials.

You should:
- Verify **etcd/Secret encryption at rest** supported by your ACK cluster.
- Restrict Kubernetes RBAC **get/list/watch secrets**.
- Audit who modifies Secrets, ServiceAccounts, and workload images.
- Never store credentials in Git, logs, tickets, or public manifests.
- Separate credentials by environment/namespace/repository.
- Maintain emergency revocation procedures if tokens leak.

### 12.2. Rotating Pull Credentials

1. Issue a new pull-only token in ACR/identity provider.
2. Distribute securely into Secrets/credential integration.
3. Test pulling an **uncached** image in the target namespace and node.
4. Observe rollouts/Events across node pools/AZs.
5. Revoke the old token after verification.
6. Audit namespaces still referencing old credentials and record owners.

If using short-lived tokens, ensure supported refresh mechanisms exist. A Secret containing an expired token breaks the next pull even while running containers keep working.

### 12.3. Registry Access Does Not Guarantee Image Safety

Beyond authentication:
- Allow only approved source registries/repositories via deployment policies.
- Scan CVEs, dependencies, secrets, and SBOMs in CI.
- Use image signing and admission verification where compatible tools exist.
- Pin digests to prevent unintended tag mutations.
- Separate CI push rights from node pull rights; harden artifact publishing accounts.
- Never assume a private image is safe just because it isn't public.

## 13. Practical Architecture: ACK Pulling ACR Images Privately

Consider a team running containerized Java Spring Boot apps. CI/CD builds and pushes images to ACR; ACK node pools deploy multiple replicas across two Availability Zones. Requirements:

- Images live in an approved ACR private repository.
- Nodes can only **pull**, never push/delete.
- Node-to-ACR traffic uses **private/VPC connectivity** where supported.
- Application Pods need no public IPs to start.
- New images pull reliably during node pool scale-out or node replacement.
- Team can diagnose and resolve `ImagePullBackOff`, expired tokens, and private DNS errors.
- Network/registry costs and credential operations remain controlled.

### 13.1. Component Diagram

~~~mermaid
flowchart TD
    DEV["Developer / Git repo"] --> CI["CI/CD build, test, scan"]
    CI --> PUSH["Authorized push identity"]
    PUSH --> ACR["ACR private repository"]
    subgraph VPC["Alibaba Cloud VPC"]
      subgraph ACK["ACK cluster with ECS node pool"]
        NODE1["Node AZ-A: kubelet + containerd"]
        NODE2["Node AZ-B: kubelet + containerd"]
        PODS["Application Pods"]
        NODE1 --> PODS
        NODE2 --> PODS
      end
      DNS["DNS resolver + Route + Security controls"]
      NODE1 --> DNS
      NODE2 --> DNS
    end
    DNS --> LINK["Supported private endpoint / VPC connection"]
    LINK --> ACR
    RAM["RAM / ACR pull permissions"] -. "Grants read access" .-> LINK
    KS["Kubernetes imagePullSecrets or integration"] -. "Credentials for kubelet" .-> NODE1
    KS -. "Credentials for kubelet" .-> NODE2
~~~

The diagram highlights **two coexisting requirements**: networking and permissions. Having ACR and ACK in the same account does not prove VPC connectivity exists; Kubernetes RBAC letting someone create a Pod says nothing about repository permissions.

### 13.2. Registry Type Decision Matrix

| Requirement | Option to evaluate | Risks or conditions |
| --- | --- | --- |
| ACR Personal, same region and account | Internal/VPC endpoint if provided by service | Domains and scope vary by region |
| ACR Enterprise, same VPC | Instance VPC access/connection per ACR EE | Must enable and verify exact instance/VPC |
| ACK and ACR in different VPCs | Service-supported connectivity via valid peering/links | Do not assume ACR accepts every routed VPC |
| ACK and ACR in different accounts | Cross-account repository authorization + network | Trust policy, quotas, DNS, revocation ownership |
| ACK and ACR in different regions | Image replication/distribution or supported method | Latency, egress, and private access limits |
| Self-hosted registry in VPC | Private DNS/TLS/SG and compatible pull Secret | CA, reverse proxy, registry storage backend |
| Public Internet images | Public endpoint or suitable cache/mirror | NAT/egress and supply-chain risks |

**Practical rule:** never guess private addresses. Copy endpoints from ACR, test directly from ECS worker nodes, and record evidence in deployment docs.

## 14. Setting Up the Registry and Image Release Pipeline

### 14.1. Preparing the Repository

ACR admins configure via Console/API:

1. Identify ACR instance/edition, region, and repository owner.
2. Create **private** namespace/repository if not present.
3. Configure pull permissions for the principal used by ACK.
4. Separately grant push permissions to the CI/CD identity.
5. Configure/verify private/VPC access and the official image pull address.
6. Enable auditing, scanning, and lifecycle/retention per policy.
7. Check image size/layer quotas, pull rates, storage, and billing.

Example naming policy:

~~~text
Repository:        learning/api
Release tag:       v1.4.2
Source commit:     2bca... (abbreviated example)
Image manifest:    sha256:<real-digest>
Registry pull:     <private-pull-address-from-ACR>/learning/api:v1.4.2
~~~

Verify repository names and tags in the real registry. Digests come from the registry after build/push; never invent fake SHA-256 strings for deployment.

### 14.2. Managing Build, Push, and Pull Separately

Illustrative pipeline:

~~~mermaid
flowchart LR
    SRC["Source"] --> BUILD["Build image for target CPU arch"]
    BUILD --> TEST["Test + scan + SBOM"]
    TEST --> SIGN["Sign/publish metadata per policy"]
    SIGN --> PUSH["CI pushes to ACR"]
    PUSH --> DIGEST["Record digest"]
    DIGEST --> DEPLOY["Update Deployment to digest"]
    DEPLOY --> PULL["ACK nodes pull-only"]
~~~

CI may use public, private, or VPC endpoints depending on pipeline topology and rights. **Do not assume CI and ACK must use the same hostname**, yet ensure push and pull addresses point to the exact same repository/content per ACR configuration.

### 14.3. Immutable Deployment Checks

For security-sensitive production:
- Record published digests.
- Pin Deployments by digest rather than `latest`.
- Ensure image platforms match node labels.
- Enforce policies blocking unapproved registries.
- Verify image signatures via admission before Pods run if using signing.
- Retain ability to roll back to previously tested digests.

When a mutable tag is overwritten yet running Pods still execute the old digest, that is a release governance issue, not necessarily a kubelet bug.

## 15. Lab Exercise A: Configuring Pull Permissions for a Namespace

**Prerequisites:** ACK sandbox with ECS node pool, a private test registry/repository, and permissions to create Kubernetes resources in a practice namespace. Never alter production credentials or registries for learning.

### 15.1. Permission Plan

| Subject | Needed permissions | Evidence |
| --- | --- | --- |
| CI identity | Push test image | Build/push returns digest |
| ACK pull identity | Pull test image, no push | Fresh Pod runs, token lacks write rights |
| DevOps operator | Create Deployment/Secret/SA in namespace | Valid `kubectl apply` |
| Application runtime | No ACR permission needed | App runs with separate RAM role if needed |
| Registry owner | Manage instance/repo | Policy review and access logs |

If compatible ACK–ACR integration is enabled and authorized, you can practice **without manual Secrets**. Document the credential provider, RAM role, and supporting evidence. Never create redundant pull tokens just to have a Secret if standard short-lived mechanisms exist.

### 15.2. Using imagePullSecret

Typical sandbox session:

~~~bash
kubectl create namespace ack-pull-lab

# Provision Secret via your organization's approved credential flow.
# Never use admin passwords or commit tokens to source control.
kubectl -n ack-pull-lab get secret acr-pull

# Once Secret is provisioned, apply ServiceAccount/Deployment after
# replacing all placeholders with real image names.
kubectl -n ack-pull-lab get serviceaccount
kubectl -n ack-pull-lab get deployment
kubectl -n ack-pull-lab get pods -o wide
~~~

`get secret` may return NotFound before provisioning; that is normal. Never dump `dockerconfigjson` values to consoles or logs to "prove" credentials work.

### 15.3. More Complete Deployment Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-api
  namespace: ack-pull-lab
  labels:
    app: spring-api
spec:
  replicas: 2
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: spring-api
  template:
    metadata:
      labels:
        app: spring-api
    spec:
      serviceAccountName: application-puller
      containers:
        - name: spring-api
          image: registry-vpc.<region>.aliyuncs.com/learning/spring-api:v1.0.0
          imagePullPolicy: Always
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 768Mi
~~~

**This is a teaching sample.** Substitute a real repository image, verify the app serves the readiness path, and size CPU/RAM appropriately. Production may require node selectors/affinity, securityContext, and volume/network configs.

### 15.4. Observing Pull Outcomes

~~~bash
kubectl -n ack-pull-lab get pods -o wide
kubectl -n ack-pull-lab describe deployment spring-api
kubectl -n ack-pull-lab get events --sort-by=.metadata.creationTimestamp

# Once a real Pod name exists
POD_NAME="REPLACE_WITH_ACTUAL_POD_NAME"
kubectl -n ack-pull-lab describe pod "$POD_NAME"

# For real Deployments, watch rollout
kubectl -n ack-pull-lab rollout status deployment/spring-api --timeout=180s
~~~

**Metrics to capture:** node where Pod was placed, image reference, Pending/Pulling/Pulled/Created/Started states, wait duration, event messages, backend readiness, restart count.

If the Pod pulls cleanly yet readiness fails, that is an **application or probe error**, not an image pull error. Distinguish:
- **ImagePullBackOff:** image could not be fetched.
- **CreateContainerConfigError:** another Secret/ConfigMap missing, not registry auth.
- **CrashLoopBackOff:** image likely downloaded, container failed on startup.
- **Running but NotReady:** app readiness/port/dependency issue.

### 15.5. Testing on a Node Without Cached Images

In a sandbox with permissions:
1. Build/push a **new uncached test tag/digest**.
2. Deploy a Deployment or test Pod using it.
3. Across multi-AZ/multi-node pools, verify actual placement and pull attempts.
4. Capture Events proving an actual pull occurred rather than cache reuse.
5. Repeat after rotating pull tokens or modifying ACR VPC connections.

Never wipe image caches or terminate production nodes to force tests.

## 16. Lab Exercise B: Verifying Private Networking from a Worker Node

**Prerequisites:** authorized diagnostic access in a sandbox per operational procedures. Without node access, use official ACK telemetry/diagnostics and partner with the platform team. Never spin up privileged Pods just to bypass governance restrictions without approval.

### 16.1. Gather Required Information Before Running Commands

- Worker node ID, VPC ID, vSwitch ID, and region/AZ.
- Registry instance ID, edition, and Console-provided private endpoint.
- DNS resolver and related private domain.
- Node Security Groups/NACLs/routes.
- Any proxies, outbound firewalls, or NAT on worker nodes.
- Scope of endpoints required to fetch image layers.

### 16.2. Read-Only DNS/TCP/TLS Tests

On a **sandbox ECS worker node** or diagnostic environment sharing the same network path:

~~~bash
# Replace REGISTRY_HOST with the exact private pull hostname from ACR
REGISTRY_HOST="registry-vpc.<region>.aliyuncs.com"

# Test host DNS
getent hosts "$REGISTRY_HOST"
nslookup "$REGISTRY_HOST"

# Test TCP/443 and TLS without sending credentials
# A 401 from /v2/ can be a normal private registry response
curl -sS --connect-timeout 5 \
  -o /dev/null -w 'HTTP %{http_code}\n' \
  "https://$REGISTRY_HOST/v2/"
~~~

**Important:** these commands do not prove pull authorization works. A 401 indicates the registry demands auth, while other 200/3xx/4xx responses should be checked against registry headers/APIs. On timeout/x509/DNS errors, fix that layer before debugging tokens.

Never bypass certificate validation with insecure flags in production. For internal certs, use ACK/runtime-supported CA trust configuration.

### 16.3. Check Network Layers in Order

1. **DNS:** resolves hostname to the right address without mixing public and private domains.
2. **Route:** valid route exists to the returned IP/prefix without traversing blocked paths.
3. **SG egress:** TCP/443 permitted to matching endpoints.
4. **NACL/firewall:** both request and response allowed; stateless NACLs require ephemeral return ports.
5. **TLS:** valid SNI, CA, certificate chain, and proxy handling.
6. **Auth:** Secret/token/RAM/ACR identity.
7. **Manifest/layers:** full image pull succeeds, not just `/v2/`.
8. **App:** starts and passes readiness after image is Pulled.

In environments with network egress proxies or security appliances, verify which proxy config the node/containerd daemon actually uses. Interactive curl on the node may differ from containerd's environment; therefore, **Pod Events and runtime logs remain essential evidence**.

### 16.4. Split-Horizon DNS Scenarios

A domain can resolve differently depending on query origin. If a laptop terminal sees a public IP while an ACK node sees a private IP, that is not automatically an error; test **from the exact resolver used by the runtime**.

Conversely, if an ACK node inside a VPC linked to a private registry still resolves a public IP, check for wrong hostnames, resolver overrides, or unapplied endpoint config. Never hack `/etc/hosts` manually on one worker node as a permanent fix: new nodes in the pool will lack that edit.

## 17. Lab Exercise C: Intentional Fault Testing

**Strictly in sandbox namespaces/registries**—never edit shared production ACLs/SGs. Simulate permission errors using an invalid test Secret or nonexistent image reference; network fault tests must stay inside dedicated VPCs/node pools with rollback plans.

| Test | Safe way to induce | Expected / lesson |
| --- | --- | --- |
| Missing Secret | Test Pod references nonexistent Secret | `FailedToRetrieveImagePullSecret` event or auth failure |
| Wrong credentials | Sandbox Secret holds invalid test values | Pull unauthorized/denied |
| Nonexistent tag | Reference fake tag in test repo | Manifest unknown/not found |
| Wrong architecture | amd64-only image on arm64 test node | No matching manifest |
| Expired token | Use controlled revoked test credential | New pulls fail; running Pods stay running |
| Disconnected private endpoint | Simulate in unauthorized sandbox VPC | Timeout or DNS/route failure |
| Untrusted CA | Test registry uses CA missing from trust store | x509 unknown authority |
| Uncached new node | Use new digest on eligible sandbox node | Confirms live pull execution |
| Registry unavailable | Use mock/test service or simulated outage | Observe backoff and rollout SLO |

When testing network failures, **never alter shared cluster firewalls/routes** affecting other workloads. Document before/after states and approvers.

### 17.1. Result Recording Table

| Test ID | Pod/node | Image ref | DNS/TLS | Auth | Manifest/layers | Events and conclusion |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | ... | ... | ... | ... | ... | ... |
| T2 | ... | ... | ... | ... | ... | ... |
| T3 | ... | ... | ... | ... | ... | ... |
| T4 | ... | ... | ... | ... | ... | ... |

Never fabricate measurements. Conclusions must distinguish **Pulled** events from container **Ready** status.

## 18. Troubleshooting ImagePullBackOff by Error Message

When hitting **ErrImagePull** or **ImagePullBackOff**, read Events first:

~~~bash
kubectl -n ack-pull-lab get pods -o wide
POD_NAME="REPLACE_WITH_ACTUAL_POD_NAME"
kubectl -n ack-pull-lab describe pod "$POD_NAME"
kubectl -n ack-pull-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n ack-pull-lab get serviceaccount application-puller
kubectl -n ack-pull-lab get secret acr-pull
~~~

### 18.1. Error Isolation Table

| Message/symptom | Common cause | Action to take |
| --- | --- | --- |
| **ErrImagePull** | Generic pull failure | Read root cause line in Events/runtime |
| **ImagePullBackOff** | Kubelet retried and backed off | Inspect the underlying error prior to backoff |
| **FailedToRetrieveImagePullSecret** | Secret wrong name/namespace or unreadable | Check namespace, ServiceAccount, Secret |
| **unauthorized / 401** | Missing/wrong/expired credential | Verify registry host, token, pull scope |
| **denied / 403** | Policy or repo permission | Check RAM/ACR rights and namespace |
| **manifest unknown** | Tag/digest does not exist | Check CI push and image reference |
| **repository not found** | Wrong path or registry hides private repos | Verify repo path and permissions together |
| **no matching manifest** | Image lacks matching platform | Inspect node arch and manifest list |
| **no such host** | DNS fails to resolve endpoint | Check host, DNS, private registry domain |
| **i/o timeout** | Route/SG/NACL/proxy/endpoint | Test from node, inspect network policies and logs |
| **connection refused** | Host reachable but port closed | Check port/endpoint/proxy |
| **x509 unknown authority** | Unrecognized CA in trust store | Fix trust config per runtime/ACK |
| **certificate hostname mismatch** | Wrong DNS/URL/SNI | Use exact registry endpoint and cert |
| **TLS handshake timeout** | Slow/blocked connection or proxy/TLS error | Check routes, firewalls, proxies, latency |
| **TooManyRequests/throttling** | Exceeded registry rate limits | Backoff, caching/replication, quotas |
| **Layer download failed** | Blob endpoint, storage/network, or token | Check target host, policies, retries |
| **NotReady after Pulled** | Application/health probe failure | Do not blame image pull |
| **CrashLoopBackOff** | Container starts then crashes | Check app logs, config, and dependencies |

### 18.2. Triage Flowchart

~~~mermaid
flowchart TD
    A["Pod Pending, ErrImagePull/ImagePullBackOff"] --> B["Describe Pod, read Events"]
    B --> C{"Correct image path/tag/digest and platform?"}
    C -->|No| D["Fix CI publish/image reference"]
    C -->|Yes| E{"Pull Secret/provider valid?"}
    E -->|No| F["Secret namespace, ServiceAccount, token, ACR rights"]
    E -->|Yes| G{"Node resolves DNS and passes TCP/TLS?"}
    G -->|No| H["VPC endpoint, DNS, route, SG/NACL, CA"]
    G -->|Yes| I{"Manifest/layers download completely?"}
    I -->|No| J["Blob endpoints, token, quota, retries"]
    I -->|Yes| K["Read runtime errors / check other workloads"]
~~~

Start from the root message and change one variable at a time. Simultaneously changing IAM, DNS, Security Groups, and image tags makes root cause identification very difficult.

### 18.3. Pod Works on Node A Yet Fails on Node B

Possible reasons:

- Image was cached on node A while node B lacks it.
- Node B belongs to a different vSwitch/SG/route.
- Node B lacks the right runtime credential provider/trust store.
- Node B has different DNS resolver or proxy settings.
- Node B runs a different CPU architecture without a matching manifest.
- A newly added node pool was not included in ACR private access settings.

Check **node-specific differences** before concluding the entire regional registry is broken from one failing Pod.

## 19. Cross-VPC, Cross-Region, and Multiple ACR Instances

### 19.1. Cross-VPC

ACK nodes may sit in VPC-A while the ACR endpoint is exposed in VPC-B. A route from VPC-A to VPC-B **does not guarantee** ACR accepts VPC-A: private endpoints can enforce access scopes, DNS, or attachment rules.

Design:

1. Verify whether your ACR edition supports connecting from VPC-A directly.
2. If supported, configure the connection/private access per documentation.
3. Confirm DNS returns an IP reachable from VPC-A nodes.
4. Check Security Groups/NACLs/routes and pull on an uncached node.
5. Document HA, quota, and billing constraints.

### 19.2. Cross-Region

Pulling images from a distant region raises latency and network costs, especially during node pool autoscale bursts. Private/VPC endpoints may not operate cross-region as assumed.

Options to evaluate:
- **Replication/distribution** of images to an ACR in the target region when edition supports it.
- Repository mirrors/caches or per-region artifact publishing.
- CIDRs/DNS/routes designed with officially supported cross-region Alibaba Cloud connectivity.
- Tag/digest consistency across replicas with post-replication checks.
- Residency, encryption, and compliance policies.

When using replication, do not verify only tag names; verify **digests** and architectures of replicated images and test pulling in the destination region.

### 19.3. Cross-Account

ACK in account A and ACR in account B require a clear governance agreement:

| Question | Required decision |
| --- | --- |
| Who owns the repository? | Account/team responsible for scanning, retention, patching |
| Who grants pull permissions? | ACR/RAM owner with minimal scope |
| Who sets up private access? | Network/ACR owner managing VPC connections |
| Who rotates credentials? | Platform/Security owner |
| Who pays transfer/replication? | FinOps owner |
| Who investigates pull incidents? | Joint runbook across both teams |
| How does rollback work? | Old digests retained, credentials valid |

Never put an admin token from account B into every cluster in account A.

## 20. Optimizing Image Pull Performance and Cost

### 20.1. Causes of Slow Pulls

- Multi-GiB images, many layers, or layers invalidated too frequently.
- Registry in a distant region, traffic over Internet/NAT, or low node bandwidth.
- Many nodes scaling concurrently and pulling the same image simultaneously.
- Auth/TLS handshakes, DNS resolution, or registry request throttling.
- Tight node disk cache causing frequent runtime image garbage collection.
- Fast layer downloads followed by slow image unpacking due to disk I/O/CPU limits.
- Pod startup delayed by app init/readiness after the image is already Pulled.

### 20.2. Improvement Strategies

| Approach | Potential benefit | Risk/trade-off |
| --- | --- | --- |
| Multi-stage builds, smaller images | Fewer bytes transferred, faster scans | Avoid accidentally stripping runtime dependencies |
| Stable base layers | Effective layer caching across releases | Patch base images periodically |
| Same-region ACR/private pulls | Lower latency and less public egress dependency | Requires proper VPC connection |
| Regional image replication | Eliminates cross-region pulls | Storage, sync, and permission overhead |
| Limit rollout surge | Prevents hundreds of simultaneous pulls | Rollouts take longer |
| Node pool warm capacity | Images/ready nodes pre-warmed ahead of peaks | Pays for idle capacity |
| Controlled pre-pull | Avoids pull spikes during scale if governed | Must secure credentials and cache |
| Pull credential provider | Cuts static token management | Depends on product support |
| Monitor cache/disk pressure | Prevents unexpected garbage collection | Requires clear metrics and quotas |

Pre-pulling must use cluster-approved mechanisms; never run overly privileged daemons pulling arbitrarily from untrusted registries.

### 20.3. Costs to Estimate

Cost components include:

~~~text
Total cost may include:
  ACR instance/edition/storage/traffic or request fees per pricing model
  + ECS node-hours spent pulling, unpacking, and running containers
  + Internet egress/NAT/cross-region transfer if applicable
  + Image replication/cache/registry mirrors if used
  + Logs/monitoring/scanning/security tools
~~~

Unit prices vary by ACR edition/region and Alibaba Cloud pricing at purchase time. **Never claim private pulls are always free** or that VPC pulls never incur any network/storage fees. Verify live price sheets and bills.

### 20.4. Measuring Duration and Failure Rates

Build dashboards tracking:

- Pod `ImagePullBackOff`/`ErrImagePull` rate by namespace/node pool.
- Time from Scheduled to Pulled/Created/Ready.
- Image pull duration p50/p95/p99 and downloaded bytes where telemetry exists.
- Registry 4xx/5xx/rate limits and network/TLS errors.
- Concurrent new nodes pulling during autoscaling waves.
- Registry credential expiry/rotation failures.
- Node disk pressure and image garbage collection.
- Transfer, registry storage, Internet/NAT, and replication costs.

**Container Ready time** spans multiple phases and is not identical to image pull duration. Even a fast pull leaves slow rollouts if Spring Boot takes 120 seconds to boot.

## 21. Operating Through Node Pool Autoscale, Upgrades, and Node Replacement

An image pull setup can work today and break after node pool replacement because caches or manual node tweaks disappear.

### 21.1. What Every New Node Must Have

1. Node OS/image with proper container runtime and CA trust.
2. Correct worker SGs, vSwitches, routes, and DNS.
3. Valid credential integration or Secret references.
4. Image platforms matching CPU architecture.
5. Registry/ACR private access covering the new node pool.
6. Scheduled Pods and kubelet verified pulling uncached images.
7. Adequate node disk capacity for layers and workloads.
8. Alerts catching rising pull failures immediately after upgrades.

### 21.2. Never Manually Patch One Node and Call It Done

For instance, manually installing a CA on node A gives a temporary fix, yet node B/new workers lack that trust store. Manage configs via node images, cluster-supported runtime settings, automation, and tested runbooks—not unrepeatable manual host mutations.

### 21.3. High Availability Is More Than Replicas

A Deployment with **replicas=3** may run smoothly on nodes with cached images. If an AZ fails and replacement nodes cannot pull the image, desired replica count cannot be restored.

Run smoke tests with uncached images and observe rollouts during node replacements/scale-outs. Multi-AZ distribution still depends on resilient ACR connectivity and verified quotas, DNS, and registry auth across every participating node pool.

### 21.4. Runbook When ACR Is Unavailable

- Avoid changing image tags or triggering unnecessary rollouts while the registry is down.
- Existing Pods can continue running, though new nodes/restarts may require pulls.
- Retain approved release digests and valid mirrors/replicas if configured.
- Watch node replacements and autoscaling to avoid spawning storms of unstartable Pods.
- Once service recovers, verify pulls on fresh nodes and resume controlled rollouts.
- Never open broad public permissions just for a quick workaround.

## 22. Case Exercises and Guided Answers

### 22.1. Case A — Secret Exists Yet Pod Still Gets 401

An `acr-pull` Secret in namespace `team-a` holds auth for **registry-public.example**, while the Deployment references **registry-private.example**.

**Hint:** check the exact registry domain in PodSpec and the `auths` key in `dockerconfigjson`; match credentials to the exact endpoint per registry requirements. Never assume two hostnames automatically share auth.

### 22.2. Case B — Old Pods Run Fine, New Nodes Fail

Ops replaced an ECS node pool. Pods with cached images stay Running; new Pods hit `ImagePullBackOff`.

**Hint:** check cache masking, valid permissions/tokens, private endpoint/new node SG/DNS/routes, trust stores, and CPU architecture; test with an uncached image on a new node.

### 22.3. Case C — 403 After Opening VPC Access

Nodes can curl `/v2/` with valid TLS, yet pulling the private repository still returns denied.

**Hint:** networking looks functional at the registry layer; check credentials, RAM/ACR repository authorization, token expiry, and exact repo path. Adding more network routes will not fix a permission-based 403.

### 22.4. Case D — CI Push Succeeds, ACK Cannot Pull

CI pushed `v2.1.0` to one ACR endpoint. ACK uses a private domain not configured to access that repository.

**Hint:** verify the Console pull address, instance/repository, VPC connection, image reference, and published digest; never swap hostnames via string manipulation alone.

### 22.5. Case E — Private Registry Returns x509 Unknown Authority

A self-hosted registry uses TLS with an internal CA. Pod pulls fail with x509 even though a laptop terminal trusts the CA.

**Hint:** the trust store must be configured on the ACK **nodes/container runtime**, not just laptops or unstarted container images. Configure the CA via a supported node pool method; never disable TLS checks.

### 22.6. Case F — ACK Arm64 Pulls an x86 Image

An arm64 node requests a `linux/amd64`-only image; auth passes yet registry returns `no matching manifest`.

**Hint:** build a multi-arch image or schedule the workload onto matching node architectures; inspect manifests and `kubernetes.io/arch` labels. This is not an `imagePullSecret` error.

### 22.7. Case G — Someone Proposes Switching to a Public Registry to Fix It

Nodes fail to reach ACR EE over private networking. Someone proposes enabling public access for the whole registry and issuing an admin token.

**Hint:** reject as a default fix. Debug the VPC link/DNS/SG/routes, issue pull-only credentials, use supported connectivity, and apply changes via review/rollback. Public exposure widens attack surface and may incur egress charges.

## 23. Production Readiness Checklist for ACK Image Pulling

- [ ] Identified cluster mode, node pools, region/AZs, VPC/vSwitches.
- [ ] Identified ACR edition/instance and exact ACR-provided image pull domain.
- [ ] Private registry/repository separates read/pull permissions from push permissions.
- [ ] Selected appropriate credential integration or `imagePullSecrets`.
- [ ] If using Secrets, verified `dockerconfigjson` type, registry host, and namespace.
- [ ] Deployments/Pods use specific ServiceAccounts; no overly broad default credentials.
- [ ] Credentials distributed securely, never committed to Git or logged in CI.
- [ ] Established rotation/revocation procedures with post-rotation smoke tests.
- [ ] Did not conflate RRSA/cloud app identity with kubelet pull identity.
- [ ] Verified ACR private/VPC access is supported and bound to the right network.
- [ ] Verified node DNS, routes, SG/NACL, TCP/443, and TLS.
- [ ] Confirmed both manifest **and blobs/layers** download over the intended path.
- [ ] No disabled TLS validation or public bucket/registry workarounds required.
- [ ] Image platforms match node architecture, image refs carry valid tags/digests.
- [ ] Tested on new nodes or uncached images, not just existing Running Pods.
- [ ] Prepared triage for 401/403, DNS, timeouts, x509, manifest unknown, and no matching manifest.
- [ ] Established image release, scanning, digest pinning, rollback, and retention workflows.
- [ ] Node pool upgrades/scale-outs preserve CA/trust/credential/network configurations.
- [ ] Added metrics for pull failures, time-to-ready, registry errors, token expiry, and cost.
- [ ] Reviewed registry, image storage, replication, and transfer/NAT/cross-region costs.
- [ ] Assigned owners/runbooks and recovery plans for registry or private endpoint outages.

## 24. Documentation to Verify During Implementation

Because Alibaba Cloud features vary by edition/region/cluster type, consult **current official documentation** rather than copying configs across environments. Key doc areas:

1. **Alibaba Cloud ACK – Pull images from Container Registry:** ACR/ACK integrations, pull secrets, and permissions.
2. **Alibaba Cloud ACR – Personal Edition and Enterprise Edition:** image addresses, private repo permissions, and edition limits.
3. **ACR Enterprise Edition – Configure VPC access:** VPC connections, private domains, zone/instance access, and troubleshooting.
4. **ACK – Network configuration, ECS node pools, Security Groups:** kubelet/container runtime egress, DNS, private routes.
5. **Alibaba Cloud RAM – Authorization and STS:** repository read permissions, roles, trust policies, and credential lifecycles.
6. **ACK – RRSA / Workload Identity:** separating workload identity from initial image pull credentials.
7. **Kubernetes – Pull an Image from a Private Registry:** `dockerconfigjson`, `imagePullSecrets`, PodSpec, and namespaces.
8. **Kubernetes – Configure Service Accounts for Pods:** ServiceAccount `imagePullSecrets` and admission behavior.
9. **Kubernetes – Images:** `imagePullPolicy`, image naming, tags/digests, and multi-platform.
10. **Container runtime / TLS:** configuring registry CAs, proxies, credential providers, and runtime logs supported by ACK.
11. **ACR monitoring, network, and pricing:** registry quotas, image size/layers, concurrent pulls, storage, and billing.

Documentation portals:
- **ACK:** https://www.alibabacloud.com/help/en/ack/
- **ACR:** https://www.alibabacloud.com/help/en/acr/
- **Kubernetes:** https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/
- **Kubernetes images:** https://kubernetes.io/docs/concepts/containers/images/

Verify subpage titles, editions, APIs, and pricing at deployment time. Specifically, all private registry endpoints in examples are **placeholders**, not validated URLs for any specific ACR instance.

**Conclusion:** A Pod pulls a private image only when **kubelet/runtime holds registry-accepted credentials** and **worker nodes have a valid network path to the registry and all layer endpoints**. Kubernetes RBAC, RAM/ACR permissions, `imagePullSecrets`, ServiceAccounts, DNS/VPC/SG, and TLS address distinct layers and cannot substitute for one another. Combining pull-only credentials, private endpoints, controlled image digests, uncached-node tests, and clear error observability enables reliable, secure, and cost-effective deployments on Alibaba Cloud ACK.
