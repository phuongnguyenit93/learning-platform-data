# Alibaba Cloud Container Registry and Private Image Repositories for ACK

## 1. Context and Objectives

An e-commerce application written in Spring Boot is packaged into a container and deployed onto **Alibaba Cloud Container Service for Kubernetes (ACK)**. Whenever a new version arrives, the build pipeline creates a container image and pushes it to a registry so ACK worker nodes can pull it and run Pods. If the image sits in an uncontrolled public repository, the organization risks exposing source code, leaking configuration details, having images tampered with, or failing pulls during deployment. The solution is using **Alibaba Cloud Container Registry (ACR)** with authentication, network controls, and image lifecycle governance.

The lesson **"Alibaba Cloud Container Registry and Private Image Repositories"** belongs to the **ACK Container Platform** chapter in the **CLOUD_PROVIDERS_ALIBABA** module. Knowledge here connects with ECS/VPC, RAM/STS, OSS, containers, CI/CD, secret management, application observability, and cost optimization across the entire Alibaba Cloud stack.

After this lesson, learners can:

1. Explain registry, image, repository, namespace, tag, digest, and how they relate to ACK.
2. Distinguish **ACR Personal Edition** and **Enterprise Edition**, selecting by SLA, security, distribution, and budget needs.
3. Create **private** namespaces/repositories, identify exact registry endpoints, and perform Docker build/tag/login/push/pull.
4. Configure ACK Pods/Deployments to pull private images using **imagePullSecrets** or **aliyun-acr-credential-helper** when eligible.
5. Design **VPC/private endpoint** networking for production, separating CI push paths from ACK pull paths.
6. Use image **digests** and CI/CD workflows to ensure deployed versions are traceable, rollback-capable, and auditable.
7. Design RAM permissions, credentials, vulnerability scanning, retention, replication, auditing, and fallback strategies.
8. Diagnose **ImagePullBackOff**, **ErrImagePull**, 401/403, DNS, VPC access, image names, and quotas.
9. Plan a safe lab exercise with cost control and resource cleanup.

## 2. Where Does ACR Fit in the ACK Architecture?

A **Container Registry** stores, manages, and distributes artifacts following container ecosystem standards, especially **OCI/Docker images**. ACR is not a runtime for running containers: **ACK/Kubernetes** manages Pods and Nodes; the registry serves image contents for the runtime to download when creating Pods.

~~~mermaid
flowchart LR
    DEV["Developer\nGit commit"] --> CI["CI/CD\nbuild, test, scan"]
    CI -->|"docker push"| ACR["Alibaba Cloud Container Registry\nprivate namespace/repository"]
    ACR -->|"image pull"| NODE["ACK worker node\ncontainer runtime"]
    NODE --> POD["Pod: shop-api"]
    POD --> DB["RDS / Redis"]
    POD --> OSS["OSS"]
    OBS["Logs / CloudMonitor\nsecurity, audit"] -.-> CI
    OBS -.-> ACR
    OBS -.-> POD
~~~

In a pipeline there are typically **two client groups**:

- **Build/push client:** developer workstation or CI runner with push permissions, usually limited to writing to specific repositories.
- **Run/pull client:** ACK worker nodes/pods with pull permissions to run; no push or delete privileges needed.

When a Deployment requests a new image, the Kubernetes scheduler picks an eligible node; kubelet/container runtime on that node fetches the image if not cached or per **imagePullPolicy**. Once the Pod is running, the registry does not serve individual application HTTP requests; RDS, OSS, Services/Ingress, and dependencies operate independently.

### 2.1. ACR Differs from OSS and Code Repositories

| Service/concept | Holds what? | Purpose |
|---|---|---|
| Git repository | Source code, Dockerfile, IaC manifests | Change management and review |
| Container Registry ACR | Container images, OCI artifacts, supported Helm charts | Distribute built binary artifacts |
| OSS bucket | Arbitrary data objects, uploaded images, logs, backups | Store application data and files |
| ACK cluster | Pods, Deployments, Services, Jobs | Execute workloads |
| CI/CD | Build/test/scan/tag/push/deploy | Release automation |
| RAM/STS | Identities and permissions on Alibaba Cloud | Govern who can manage/pull/push |

ACR Enterprise Edition uses storage infrastructure backed by OSS per product setup instructions, yet **you should never manually manipulate/delete image data by managing a separate OSS bucket** unless a specific feature doc specifies it. Deleting images, versions, and repositories must go through ACR's lifecycle controls.

### 2.2. Why Call It a "Private Image Repository"?

A **private repository** lets only authorized principals pull/push. It does not guarantee safety if the organization leaks registry passwords, grants overly broad RAM policies, or bakes API keys, private keys, or production config files into the image.

A **public repository** can allow others to pull depending on edition capabilities and anonymous access settings; it is unsuitable for internal business applications. In ACR Enterprise, a public repository does not automatically enable anonymous pulls at the instance level. Always check repository visibility, access permissions, and instance settings together.

## 3. Image Naming Structure: Registry → Namespace → Repository → Tag/Digest

With ACR, image references typically follow:

~~~text
<registry-endpoint>/<namespace>/<repository>:<tag>

Enterprise Edition illustrative example:
team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api:1.4.2

Same image identified by digest:
team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api@sha256:<DIGEST>
~~~

**This is a sample endpoint, not a provisioned hostname.** During practice, copy the real domain from **ACR Console → Instance → Access Control/Repository** to avoid using the wrong endpoint.

| Component | Role | Suggested naming convention |
|---|---|---|
| ACR instance | Registry service unit, edition/region/network | shop-registry-prod |
| Namespace | Group of repositories by org/team | shop, data-team |
| Repository | Collection of images for one application | shop-api, image-worker |
| Tag | Label pointing to an image version | v1.4.2, commit-9fa121 |
| Digest | Content-addressable SHA-256 manifest/image identifier | sha256:... |
| Artifact | Image, Helm chart/OCI artifact if supported by edition | shop-api image or shop-chart |

Traditional ACR **Personal Edition** typically used hostnames like **registry.<region-id>.aliyuncs.com**; **Enterprise Edition** uses hostnames containing the instance name and **.cr.aliyuncs.com**. For Personal Edition instances created from 09/2024 onward, the system may assign a **region-specific dedicated endpoint**, so do not construct hostnames from old templates. **Always copy the address from the actual instance Console.**

### 3.1. How Does a Tag Differ from a Digest?

A **tag** is a logical pointer that can be reassigned to a different image manifest on a later push (if overwriting is permitted). For instance, **shop-api:prod** might point to digest A today and digest B tomorrow. The same manifest can also bear multiple tags.

A **digest** represents content hashed by SHA-256. Deploying via **image@sha256:...** locks down the exact built version; the image only changes when the referenced manifest digest changes. However, a digest alone does not prove an image is secure or from a trusted build unless pipeline provenance and artifact signatures are verified.

**Do not use `latest` for production** as the sole release mechanism. Use semantic versions or traceable commit SHAs and record the digest; after testing, deploy by digest or enable product-supported tag immutability.

### 3.2. Tag Immutability and Release Protection

ACR Enterprise Edition offers **Immutable Image Tags** per repository. One documented option blocks overwriting tags other than **latest**. Therefore:

- Enable immutability when guaranteeing release tags cannot be overwritten.
- Do not assume the **latest** tag is immutable under that exclusion option.
- Forbid pipelines from re-pushing the same release version without clear justification and process.
- Check how tag cleanup affects manifests/references and rollbacks; never delete versions currently running in Pods or needed for recovery.

## 4. Personal or Enterprise Edition?

2026 product docs describe ACR with **Personal Edition** and **Enterprise Edition** across performance/availability tiers. Choose edition based on service criticality, not a gut feeling that "free is better."

| Criterion | Personal Edition | Enterprise Basic | Enterprise Advanced |
|---|---|---|---|
| Target users | Individuals, learning, experimentation | Production teams | Large production, higher demands |
| Infrastructure | Shared resources | Dedicated instance | Dedicated instance |
| SLA | **None** | **99.95%** per SLA terms | **99.95%** per SLA terms |
| Reference namespace quota | **3** | **15** | **50** |
| Reference repository quota | Personal limit, typically **300** | Reference **1,000** | Reference **5,000** |
| Image pull performance | Not guaranteed | Pull QPS capped by tier | Higher cap than Basic |
| Network, security, distribution | Basic features, limited | Private VPC, controls, enterprise distribution | Higher quotas/capacity and enterprise features |
| Cost | Free within Personal limits | Instance subscription by tier | Higher cost per config |

Quotas, SLAs, pricing, supported regions, and tier names above are **directional from docs at the time of writing**. Before purchasing, check the **current Specifications/Billing table and Console**. Do not assume every Enterprise tier includes all security, signing, replication, and scanning features at one flat price.

### 4.1. Special Conditions for Personal Edition

- Intended for **individual users**, unsuitable for production workloads needing an SLA.
- New Personal instances carry **region restrictions** and dedicated endpoints per updates effective 09/2024.
- Limited in instance count, namespaces, repositories, concurrent builds, and lacks guaranteed pull QPS.
- **Does not support ACR management APIs equivalent to Enterprise** per feature descriptions; do not design production automation depending on Personal APIs.
- **Classic network** mode for ACR Personal was discontinued on **10/02/2025**; use VPC or Internet endpoints still supported for that instance.
- Upgrading from Personal to Enterprise requires **migrating images** and updating image registry domains in manifests/pipelines or using conditionally supported compatibility mechanisms.

### 4.2. Practical Decision

A developer testing a personal image build and running a sandbox Pod may pick **Personal Edition if eligible to create an instance**. By contrast, an e-commerce service running on production ACK needing continuous pulls during rolling deployments, image scanning, VPC control, and SLA backing should evaluate **Enterprise Edition**.

**Do not treat ACR Enterprise as a 100% guarantee that deployments will succeed**: IAM, networking, node disk space, image size, image references, and Kubernetes rollouts must still be configured properly.

## 5. Preparing Permissions, Networking, and Data Before Creating a Private Repo

An ACR private repository works only when **all** conditions hold simultaneously: registry exists and is reachable, client authenticates properly, principal has pull/push rights, image reference is exact, and ACK nodes can run the image.

### 5.1. Dependency Checklist

| Component | What to prepare | If missing |
|---|---|---|
| Alibaba Cloud account | Owner, payment method, RAM users/roles | Cannot create or manage ACR |
| ACR instance | Right edition, region, tier, quota | No endpoint or out of pull capacity |
| Namespace/repository | Name and **Private** visibility | Push/pull fails path or permission check |
| Access credentials | Registry username/password or supported token/helper | 401 Unauthorized |
| RAM permissions | Scoped admin, push/pull permissions | AccessDenied/403 |
| Network | Internet whitelist or VPC binding/DNS | DNS timeout, connection refused, EOF |
| Build environment | Docker/BuildKit/OCI client, build permissions | Cannot build/tag/push images |
| ACK | Cluster, node pool, namespace, workload identity/Secret | ImagePullBackOff on deploy |
| Observability | Audit, logs, dashboards, and alerts | Hard to distinguish auth vs. network errors |
| Budget | Enterprise subscription, PrivateZone, network/egress, and cluster | Unexpected operating costs |

### 5.2. Three Distinct Permission Layers

1. **Alibaba Cloud RAM:** who can create/view/modify ACR instances, namespaces, repositories, and roles permitted to pull/push via supported mechanisms.
2. **Registry authentication/authorization:** Docker/OCI clients use username/password, temporary tokens, or supported credential helpers against the registry endpoint. The image repository password is **not** the Alibaba Cloud console password.
3. **Kubernetes RBAC:** who can create Deployments, Secrets, and ServiceAccounts in ACK namespaces. Kubernetes RBAC does not automatically grant access to ACR.

**Example separation of duties:**

| Identity | Needed permissions | Should not have |
|---|---|---|
| Platform admin | Manage ACR instance, VPC, retention | Arbitrarily granting full access to every app |
| CI build role | Push to designated `shop-api` repository | Delete repo, manage entire instance if unnecessary |
| ACK image pull identity | Pull images from the exact target repo | Push/delete or access app secrets |
| Developer | Test builds, push to dev repo per policy | Overwrite production images |
| Security/auditor | Read required metadata/scans/audits | Alter images or retrieve CI credentials |

Never store **AccessKeys** or registry passwords in Dockerfiles, image layers, Kubernetes ConfigMaps, code repositories, or pipeline logs. For CI/CD, prefer secret managers, ephemeral credentials, least privilege, and rotation plans.

## 6. Networking Between CI, ACR, and ACK: Private and Public Endpoints

### 6.1. Two Paths to Design Independently

~~~mermaid
flowchart TB
    EXT["CI runner outside Alibaba Cloud"] -->|"HTTPS:443\nallowlisted public access"| PUBLIC["ACR Internet endpoint"]
    CI["CI runner inside VPC"] -->|"HTTPS:443\nVPC endpoint"| PRIV["ACR VPC endpoint"]
    NODE["ACK nodes inside VPC"] -->|"HTTPS:443\nVPC endpoint"| PRIV
    PUBLIC --> REG["ACR Enterprise instance\nPrivate repositories"]
    PRIV --> REG
    REG --> STORE["Managed artifact storage"]
~~~

- **CI runners outside the VPC** typically use the public endpoint with an Internet ACL or a pre-designed private network channel.
- **ACK nodes inside the VPC** should use the VPC endpoint when region, edition, and VPC binding conditions are met.
- Push and pull can use different endpoints, provided they target **the exact same image repository/digest**, avoiding accidental pushes to another instance/region.

### 6.2. ACR Enterprise Blocks Network Access by Default

According to 2026 networking docs, new Enterprise Edition instances **have no inbound access open by default**. You must configure one or both:

- **VPC access control:** bind ACR to a same-region VPC/vSwitch. ACR uses **Alibaba Cloud DNS PrivateZone** to resolve the VPC domain to internal IPs. Each VPC binding consumes an IP from the vSwitch, requiring free addresses and VPC access quota. **PrivateZone may incur fees**, and adding VPC bindings may require purchasing extra quota.
- **Internet access control:** enable public access and add allowed IPs/CIDRs to the whitelist. Never blindly add **0.0.0.0/0** or open the entire Internet to troubleshoot CI pull failures.

Production systems typically prefer **VPC-only pulls for ACK**; pipelines run inside the VPC or on runners with controlled connectivity. Before disabling public access after a cutover, verify every CI runner and partner has switched to the new path.

### 6.3. VPC Domains and DNS

Enterprise Edition may expose domains like:

~~~text
Public endpoint (illustrative):
team-registry.ap-southeast-1.cr.aliyuncs.com

VPC endpoint (illustrative):
team-registry-vpc.ap-southeast-1.cr.aliyuncs.com
~~~

**Never concatenate strings in production**: copy provisioned endpoints from the Console. When binding a VPC, ACR manages the associated PrivateZone zone; **do not modify/delete DNS zones created by ACR**, or nodes may lose pull capability.

Common errors:

- Node sits in an unbound VPC or wrong region → fails to resolve registry VPC endpoint.
- Pod/node DNS resolver misconfigured → pull cannot find domain.
- CI runner outside VPC uses VPC endpoint → unroutable.
- Public endpoint whitelist lacks CI's actual egress IP → timeout/403 depending on path.
- VPC quota is 0 or vSwitch out of IPs → binding fails.

**Note:** image pull DNS must work on the **node/container runtime**. Testing DNS from an arbitrary Pod helps, yet does not replace verifying the node's real DNS path when kubelet pulls images.

### 6.4. Cross-Region or Cross-Account

When the ACK cluster and ACR sit in different accounts/VPCs, **both connectivity and authorization** are required. Connectivity may traverse Internet allowlists, VPC peering, CEN/Transit Router, or product-supported networking. Address DNS, bidirectional routing, firewalls, quotas, and transfer costs.

Never work around this by making internal business images public for all accounts to pull. For cross-account Enterprise Edition, consider **RRSA and credential-helper** for workload-scoped auth; if ineligible, use secure Secrets with clear credential lifecycles.

## 7. Creating a Private Image Repository in the ACR Console

Illustrative workflow in the current ACR Console:

1. Select the target **region**. For production ACK, prefer same-region ACR with stable VPC connectivity.
2. Go to **Container Registry → Instances**.
3. For production, create an **ACR Enterprise Edition instance** with approved tier, namespace/repo limits, and features; activate OSS per service prompts.
4. Open the instance and configure **Access Control**: bind VPC/vSwitch and wait for Running status; if public access is needed, add an Internet whitelist for CI.
5. Inside the instance, go to **Repository → Namespace → Create Namespace**, e.g., **shop**. Decide whether repositories auto-create on push.
6. Go to **Repository → Repositories → Create Repository**, name it **shop-api**, set visibility **Private**; configure auto-build, immutable tags, and other rules if required.
7. Set up **access credentials** or supported auth for build/push clients. Repository login passwords are separate from console passwords.
8. Copy the **exact registry address**, username, and namespace/repository path from the Console; never guess the hostname.
9. Grant least-privilege permissions for CI and ACK pull identities.
10. Push/pull a non-sensitive test image to verify networking, credentials, and repository setup.

### 7.1. Plan Namespaces and Repositories Upfront

A practical convention:

~~~text
ACR instance: shop-registry-prod
Namespace: commerce
Repositories:
  - shop-api
  - admin-api
  - image-worker
  - order-worker

Tags in shop-api:
  - 1.4.2
  - commit-9fa121
  - release-20261129
~~~

**Do not treat ACK namespaces and ACR namespaces as the same object.** Kubernetes namespace **commerce-prod** scopes cluster resources; ACR namespace **commerce** groups image repositories. Sharing the same name does not automatically link permissions.

ACR documentation recommends grouping repositories belonging to one organization/team into one namespace. Large enterprises can separate namespaces by team or permission boundary and separate registry instances by environment (dev/prod) to lower the risk of experimental CI overwriting production images.

### 7.2. Choosing Repository Auto-Creation Mode

Enabling **Automatically Create Repository** lets developers push to an uncreated repository without pre-provisioning. However, in production:

- Over-privileged CI could create unapproved repositories.
- Auto-created namespaces/repositories might inherit unexpected visibility or immutability defaults.
- Artifacts lack assigned owners, retention, or scanning policies.

For tightly governed systems, prefer **controlled repository creation**, defaulting to **Private**, and managing changes via platform workflows.

## 8. Packaging the Application and Pushing Images to ACR

Suppose Spring Boot builds to **target/shop-api.jar**. The Dockerfile below is a minimal example focusing on registry flow, not a complete production Dockerfile for every app.

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /opt/shop

# Jar already built and tested in CI.
COPY target/shop-api.jar app.jar

# Run as non-root if filesystem/app permits.
USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/opt/shop/app.jar"]
~~~

In real environments, verify JDK version, base image digest, licenses, CVEs, filesystem permissions, runtime flags, memory limits, and app health. Never copy **application-prod.yml** containing passwords or **.env** files into an image. Runtime secrets must be injected through secure secret mechanisms.

### 8.1. Build, Tag, and Push

Example commands on a machine **with Docker** and push permissions:

~~~bash
# Variables are examples; fill values from your ACR instance Console.
REGISTRY="team-registry.ap-southeast-1.cr.aliyuncs.com"
NAMESPACE="shop"
REPOSITORY="shop-api"
TAG="1.4.2"

# Do not fabricate registry endpoints from these variables.
IMAGE="$REGISTRY/$NAMESPACE/$REPOSITORY:$TAG"

# Build image from Dockerfile.
docker build -t shop-api:1.4.2 .

# Tag for target ACR; image is not transferred until push.
docker tag shop-api:1.4.2 "$IMAGE"

# Username/password must come securely from a secret manager in the build env.
printf '%s' "$ACR_PASSWORD" |
  docker login "$REGISTRY" --username "$ACR_USER" --password-stdin

docker push "$IMAGE"
docker pull "$IMAGE"

# Inspect image and digest recorded by Docker.
docker image inspect "$IMAGE" --format '{{json .RepoDigests}}'
~~~

**Note:** **ACR_PASSWORD** and **ACR_USER** in the example must come from a controlled environment/secret manager. **--password-stdin** avoids exposing the password in Docker login CLI arguments, yet does not protect **~/.docker/config.json**, environment variables, or CI logs on its own. CI jobs should run isolated and clean up credentials afterward.

### 8.2. Choosing Tag or Digest When Deploying

~~~text
Image by tag:
team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api:1.4.2

Image by digest (hypothetical):
team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api@sha256:abcdef...
~~~

**Do not put shortened fake digests like the above into real manifests.** Real SHA-256 digests come from the actual pushed image with all 64 hex characters after `sha256:`. When the same tag is overwritten, rollouts on different nodes can pull different images depending on pull policies and caches. Pinning digests or immutable tags ensures consistent deployments.

### 8.3. Verifying Success

A completed **docker push** should be verified across layers:

1. Docker CLI reports no error and the tag appears in the repository in ACR Console.
2. Registry metadata shows expected digest/size/architecture.
3. From an environment equivalent to ACK nodes, **docker pull** or the container runtime can pull via the chosen endpoint.
4. Image boots cleanly with proper entrypoint, port, permissions, and health endpoint.
5. Security scanning and artifact provenance checks pass before promotion.

Do not assume a successful image push guarantees ACK deployment success, since ACK involves distinct networking, credential, architecture, and Pod scheduling requirements.

## 9. Allowing ACK to Pull Private Images: Two Main Methods

A **private image** in ACR cannot be pulled by an ACK node simply because the image name is right. Kubelet/container runtime must have valid credentials or a configured helper.

Two main approaches exist:

1. **Kubernetes imagePullSecrets**: standard mechanism supporting many OCI registries; ops team must create/rotate Secrets.
2. **aliyun-acr-credential-helper**: Alibaba Cloud ACK add-on that fetches and refreshes credentials for image pulls without manually declaring passwords on every Pod; **subject to edition, cluster version, and instance creation date conditions**.

**Do not configure both arbitrarily on the same flow**: ACK's credential-helper docs note it does not support Pods manually specifying `imagePullSecrets` when the helper applies. Choose one clear path and inspect existing add-ons.

### 9.1. Method A — Kubernetes imagePullSecrets

If not using credential-helper, create a **Docker registry Secret** in the **same Kubernetes namespace as the Deployment**:

~~~bash
# ACK namespace for the application; not the ACR namespace.
kubectl create namespace shop-prod

# Syntax illustration. NEVER put real passwords in shell history.
# In production use a secret manager, protected automation, or
# Secret sync tooling; avoid passing real passwords on the command line.
kubectl -n shop-prod create secret docker-registry acr-pull \
  --docker-server="<ACR_REGISTRY_ENDPOINT>" \
  --docker-username="<ACR_USERNAME>" \
  --docker-password="<ACR_REGISTRY_PASSWORD>"

# Check Secret exists and has right type; never print Secret contents.
kubectl -n shop-prod get secret acr-pull -o jsonpath='{.type}'
~~~

The Secret must be of type **kubernetes.io/dockerconfigjson**, and the registry hostname must **match the endpoint** in the workload's image field. If the image uses the VPC endpoint while the Secret was created for a different public hostname, the runtime may fail to apply authentication.

**Security warning:** commands using **--docker-password** as shown can leak passwords into shell history or process listings. The example uses placeholders to explain structure; in real environments use secret managers/external secret integrations or non-leaking bootstrap tooling, and enable **encryption at rest for Kubernetes Secrets** where supported. Base64 in a Kubernetes Secret is **not encryption**.

### 9.2. Declaring imagePullSecrets on Pods

Illustrative Deployment after creating the Secret:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-prod
  labels:
    app: shop-api
spec:
  replicas: 2
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      imagePullSecrets:
        - name: acr-pull
      containers:
        - name: shop-api
          # Replace with full digest from real ACR.
          image: team-registry.ap-southeast-1.cr.aliyuncs.com/shop/shop-api:1.4.2
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 10
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Prerequisite: the app must expose the declared Spring Boot Actuator readiness/liveness endpoints; otherwise probes fail. Resource, replica, and timing values are illustrative and must be tuned per workload. In production, deploy by **immutable digest** rather than tag once a full release pipeline is in place.

Execution:

~~~bash
kubectl apply -f shop-api-deployment.yaml
kubectl -n shop-prod rollout status deployment/shop-api --timeout=300s
kubectl -n shop-prod get pods -l app=shop-api -o wide
kubectl -n shop-prod describe pod <POD_NAME>
~~~

If attaching via **ServiceAccount** instead of directly in PodSpec, bind the pull secret to that ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: shop-api-sa
  namespace: shop-prod
imagePullSecrets:
  - name: acr-pull
~~~

Pods must then set **serviceAccountName: shop-api-sa**; it does not apply automatically to workloads unless the ServiceAccount is attached. Do not confuse this ServiceAccount with a **RAM role**; a bare Kubernetes ServiceAccount grants no ACR privileges without helper/identity setup.

### 9.3. Why Does imagePullSecrets Carry Operational Overhead?

- Docker registry passwords can expire or rotate, causing new Pods to fail with **ImagePullBackOff** while existing Pods keep running.
- Secrets are namespace-scoped and cannot be referenced directly from another namespace.
- Control **get/list/watch Secret** access via Kubernetes RBAC so not every developer can read private registry credentials.
- CI/CD or admins need a process to rotate upstream credentials and Secrets across namespaces in sync.
- Container runtimes cache images; healthy running Pods do not prove pull credentials still work for the next scale-out/rollout.

**Recommendation:** use Secrets with clear lifecycle/rotation or a suitable passwordless add-on. Test with a **fresh Pod** whenever verifying real pull capability.

## 10. Method B — aliyun-acr-credential-helper

### 10.1. Mechanism

ACK provides the **aliyun-acr-credential-helper** add-on in **managed** or **self-managed** modes (depending on cluster type/version). The add-on retrieves temporary registry credentials per granted permissions and automatically manages image pull Secrets, reducing manual fixed-password maintenance.

~~~mermaid
sequenceDiagram
    participant ADMIN as Platform admin
    participant IAM as RAM / STS
    participant HELPER as aliyun-acr-credential-helper
    participant K8S as ACK Pod / kubelet
    participant ACR as ACR private registry

    ADMIN->>IAM: Grant RAM role / policy for helper
    ADMIN->>HELPER: Install and configure add-on
    HELPER->>IAM: Request temporary credentials
    IAM-->>HELPER: Credentials with pull permissions
    HELPER->>K8S: Create/update associated Secret
    K8S->>ACR: Pull image via proper endpoint
    ACR-->>K8S: OCI layers and manifest
    K8S-->>ADMIN: Pod Running (once app is healthy)
~~~

The add-on manages credentials, **not networking**. If ACK cannot reach the registry VPC endpoint or the RAM role lacks permissions, image pulls still fail.

### 10.2. Key 2026 Support Conditions

According to updated ACK/ACR documentation:

| Condition | What to verify |
|---|---|
| **ACR Enterprise Edition** | Supported per feature conditions |
| **ACR Personal Edition** | Passwordless helper only supports Personal instances created **on or before 08/09/2024** |
| Personal created **from 09/09/2024** | **Cannot use this helper**; use `imagePullSecrets` or supported alternatives |
| Managed helper | Eligible ACK managed, serverless, or Edge cluster version (docs cite v1.22+) |
| Self-managed helper | Eligible ACK managed/dedicated version (docs cite v1.20+) |
| Cross-account | Requires matching network + role/trust/policies |
| Network | VPC/public endpoint plus matching DNS and ACLs |
| Kubernetes scope | Configured `watchNamespace` and applied ServiceAccounts |

Versions in the table are **reference milestones from docs**, not a guarantee every cluster on that version can enable the helper. Check available add-ons, plugin versions, and eligibility in the live cluster's ACK Console.

### 10.3. High-Level Managed Helper Setup

1. Go to **ACK Console → Cluster → Add-ons** (location may vary) and locate **aliyun-acr-credential-helper**.
2. Check cluster type/version and pick a supported managed/self-managed version; never install both simultaneously.
3. Verify ACR Enterprise Edition has VPC binding, hostname, and required RAM permissions.
4. Set **watchNamespace** to application namespaces only, such as **shop-prod**, rather than letting the add-on affect the whole cluster.
5. Select the exact **ServiceAccount** used by the workload; verify the helper applies per rules.
6. For cross-account setups, configure **RRSA trust, role ARN, and OIDC provider/role policy** per current guides.
7. Create the Deployment specifying **serviceAccountName** if required by the add-on; **do not add manual imagePullSecrets per helper docs**.
8. Create a fresh Pod, inspect events and add-on logs, and confirm the image pulls.
9. Monitor credential rotation and update the helper version when needed.

### 10.4. RRSA, Worker RAM Role, and Static AccessKey

| Identity method for helper | Advantage | Risk |
|---|---|---|
| **RRSA (RAM Roles for Service Accounts)** | Fine-grained permissions per workload/ServiceAccount, temporary STS | More complex OIDC/trust/permission setup |
| **Worker RAM role** | Simpler admin when many workloads share rights | Node/cluster-wide permissions easily become overly broad |
| **RAM user AccessKey** | Easy for initial experiments | Long-lived keys risk exposure; require rotation and protection |

For cross-account or multi-team production, **RRSA** is generally preferred within helper support bounds. **Do not conflate an application's RRSA (for OSS/RDS) with the helper's pull identity**: check precisely which component uses which role to call ACR.

### 10.5. Guarding Against Hostname/Endpoint Mismatches

If CI pushes via a public hostname while ACK pulls via a VPC hostname, the Deployment's image reference must use the hostname **ACK can actually resolve and reach**. The add-on must also recognize that ACR address. Confirm the same image digest was pushed to ACR, avoiding identically named tags holding different contents across registry instances.

## 11. Digest-Based Deployment and Rollout Control

### 11.1. Recommended Workflow

~~~mermaid
flowchart LR
    COMMIT["Git commit + reviewed PR"] --> BUILD["CI build\nunit/integration tests"]
    BUILD --> SCAN["Image scan / SBOM / policy gate"]
    SCAN --> PUSH["Push private ACR"]
    PUSH --> DIGEST["Read digest\nstore build provenance"]
    DIGEST --> DEPLOY["Deploy ACK by digest"]
    DEPLOY --> VERIFY["Rollout status\nreadiness + smoke test"]
    VERIFY -->|PASS| PROMOTE["Mark release approved"]
    VERIFY -->|FAIL| ROLLBACK["Rollback to known-good digest"]
~~~

This avoids relying on **latest** for deployment. A release record should capture:

| Field | Sample value |
|---|---|
| Source commit | 9fa121... |
| Build pipeline run | ci-20261129-1402 |
| Image repository | shop/shop-api |
| Traceability tag | 1.4.2 |
| **Image digest** | sha256:... (full 64 hex in practice) |
| Base image digest | sha256:... |
| SBOM / scan result | Internal report link |
| Release approval | Change ticket or approver |
| Kubernetes namespace | shop-prod |
| Deployment revision | Rollout revision in ACK |
| Rollback reference | Previous digest verified healthy |

### 11.2. Pull Policy

| imagePullPolicy | Meaning | Notes |
|---|---|---|
| **Always** | Kubelet checks the registry on container start | Does not necessarily re-download cached layers |
| **IfNotPresent** | Pulls only if image is absent on node | Risk of running stale cached tags if tags were overwritten |
| **Never** | Uses local images only | Usually unsuitable for new ACK deployments |

When the image tag is **latest**, Kubernetes typically defaults `imagePullPolicy` to **Always** if omitted, though changing tags/policies on existing objects may not retroactively change defaults as expected. **Declare pull policy explicitly**; in production, pin digests and verify live rollouts rather than relying on `latest`.

### 11.3. Update and Rollback

Once CI obtains the real digest, update the manifest or run a controlled rollout command:

~~~bash
# Illustrative example: IMAGE_BY_DIGEST must be a real
# registry/namespace/repo@sha256:<64_hex_digest>.
kubectl -n shop-prod set image deployment/shop-api \
  shop-api="$IMAGE_BY_DIGEST"

kubectl -n shop-prod rollout status deployment/shop-api --timeout=300s
kubectl -n shop-prod get deploy shop-api -o wide

# On failure, roll back to a previous revision if the image remains accessible.
kubectl -n shop-prod rollout history deployment/shop-api
kubectl -n shop-prod rollout undo deployment/shop-api
~~~

**Rollout undo** depends on revision history and the old image still existing. If retention deletes old digests, rollback Pods fail to pull. If database migrations are not backward-compatible, rolling back the image alone will not restore the app: design schema migration/rollback separately.

## 12. Secure CI/CD Image Push Workflow

A standard pipeline should never rely on developers manually editing image tags in ACK. On each merge to a release branch:

1. Check source code, dependencies, and secrets.
2. Build application artifacts and run unit/integration tests.
3. Build container image using a reviewed Dockerfile; pin base image if reproducibility is required.
4. Scan for secrets in image/filesystem, generate SBOM, and scan CVEs against policy.
5. Log in to ACR using a CI identity scoped to push only to the target repository, preferring temporary credentials where supported.
6. Push a **commit SHA** or unique version tag, avoiding `latest` abuse.
7. Verify the digest on ACR, storing provenance and test results.
8. Promote the approved digest to staging then production (optionally across separate repositories/instances or manifest updates).
9. Verify ACK rollout/readiness, health logs, and business smoke tests.
10. On failure, roll back to the recorded known-good digest; rotate/revoke CI credentials upon suspected exposure.

### 12.1. Protecting CI Credentials

- Never place fixed registry passwords in Dockerfiles, source code, or Jenkinsfile/GitHub workflow text.
- On self-hosted CI runners, lock down host access and **~/.docker/config.json**.
- Use **--password-stdin** and mask secrets in logs; avoid debug steps dumping full environments.
- Scope credentials per environment and repository; never grant `delete all` just to push.
- Do not let CI runs from forks/untrusted PRs access production secrets.
- Implement credential auto-rotation, secret stores, and post-incident audit log reviews.
- Never pass AccessKeys as image build arguments (`ARG`), as they can persist in build history/layers.

### 12.2. Build Once, Deploy to Multiple Environments

For high-compliance products, **build one tested image and promote the exact same digest** across staging and production. Do not rebuild the same commit separately for prod if the goal is running the **exact tested artifact**: upstream dependencies/base images can change between builds and produce a different digest.

If environments use separate registry instances, promotion can use product-supported **artifact copy/replication/import** with digest verification and scanning. Avoid merely tagging the same name in two registries and assuming contents match.

## 13. Image Registry and Software Supply Chain Security

A private image pulled with valid credentials **is not automatically safe**. It may contain CVEs, malicious binaries, leaked secrets, tampered base images, or unvetted dependencies. Protect the entire chain from **artifact source → registry → deployment**.

### 13.1. Control Layers

| Layer | Suggested control | Evidence to prove |
|---|---|---|
| Source code | Branch protection, code review, SAST, secret scanning | No unreviewed code enters the pipeline |
| Base image | Trusted source, digest pinning, regular patching | Provenance exists for base image |
| Build | Isolated CI runners, scoped secrets, no arbitrary privileged builds | Image contains no credentials or extra tools |
| Artifact | Digest, SBOM, signatures if supported | Traceable to exact source commit |
| Registry | Private repositories, least-privilege RAM, VPC ACLs | Only authorized groups can push/pull |
| Scan | Policy-driven CVE/malware/license scanning | No image exceeding risk threshold promoted |
| Deploy | Allowed registries, digest allowlist, admission policy | ACK runs only approved artifacts |
| Runtime | Non-root, resource limits, network policies, secrets | Limits blast radius if container compromised |
| Audit | ACR/RAM/ActionTrail/SLS per support | Tracks pushes, pulls, and policy changes |

**Alibaba Cloud Security Center** can integrate with ACR image sources and run security checks within supported products/versions. 2026 docs state **image scanning via Security Center only supports ACR Enterprise Edition**, even though metadata from both Personal and Enterprise may be registered. Do not assume an ACR Enterprise plan includes all scanning/malware analysis for free; check Security Center features and pricing.

### 13.2. Why Avoid `latest` in Production?

Suppose a Deployment references **shop-api:latest**. On Monday the tag holds tested code; on Tuesday CI pushes a different image to the same tag. Two new Pods started at different times may resolve `latest` to two different digests depending on pull policy and cache. During an incident, "both say latest" cannot prove they run the same version.

Remediation:

- Build once, tag with **commit SHA or immutable version**.
- Record and verify the pushed **manifest digest**.
- Reference images by digest in release manifests where strict reproducibility is required.
- Enable **Immutable Image Tags** if supported by tier/repository, understanding how the `latest` exception works.
- Retain old images long enough for rollbacks; never auto-delete releases still in use.

### 13.3. Vulnerability Scanning Needs an Actionable Policy

Do not enable scanning only to ignore results. Define a **policy gate**, for example:

1. Block release if a fixable critical CVE affects a package actually in use.
2. Record exceptions with owner, expiry deadline, and risk acceptance when no patch exists.
3. Re-scan existing images when CVE databases update; an image "clean yesterday" can trigger alerts today.
4. Distinguish OS package CVEs from application CVEs; verify false positives/exploitability.
5. Regularly **rebuild with updated base images** and deploy verified new digests.
6. Track artifacts/SBOMs for both active production and rollback versions.

Exact scanning or SBOM commands depend on tools such as Trivy, Syft, Security Center, and your CI platform; respect versions and license terms. **ACR storing artifacts** does not automatically enable signing and signature verification inside ACK.

### 13.4. Signatures and Admission Policies

A digest proves artifact bytes **haven't changed**; artifact signatures and provenance prove **who/which CI built and approved** the image. In tightly controlled environments, consider OCI signatures/SBOM attestations via ACR/ACK-supported tooling paired with Kubernetes admission policies.

Success is not merely having a signature file in the registry; Pod deployments must actually be denied when images **lack valid signatures**, **come from unapproved registries**, or violate policy. Test in staging before enabling enforcement in production to avoid accidentally blocking all scale-outs.

## 14. Image Lifecycle: Retention, Cleanup, and Recovery

ACR repositories grow rapidly as every commit/release pushes tags and layers. Conversely, uncontrolled deletion breaks rolling updates or rollbacks when old images vanish.

### 14.1. What Should Be Retained?

| Artifact group | Suggested policy | Rationale |
|---|---|---|
| Active production images | **Keep** | New nodes still need to pull during scale-out |
| Recent releases | Keep through rollback window | Recovery if a rollout fails |
| Staging images under test | Keep until test/promotion completes | Traceability and result comparison |
| PR/feature branch images | Shorter TTL once inactive | Curb repository bloat |
| Vulnerable/compromised images | Quarantine/block deploy, keep evidence if needed | Investigation before deletion |
| SBOM, signatures, provenance | Per audit and retention requirements | Artifact origin evidence |
| OCI Helm charts | Retain chart versions matching releases | Reconstruct manifests during rollback |

When a tag is deleted, the registry may retain manifests/layers if other references remain; actual freed storage depends on the edition's GC/retention policy. Never estimate storage savings purely from deleted tag counts.

### 14.2. Designing Controlled Retention

1. List all digests currently running across **all relevant ACK namespaces/clusters**.
2. List digests needed for rollback and disaster recovery.
3. Configure rules keeping critical versions/releases and pruning only unreferenced artifacts.
4. Test retention rules on a staging repository; check interaction with tag immutability and policies.
5. Monitor image storage quotas, repository counts, and duplicate layers.
6. Require owner approval before deleting production images or entire namespaces/repositories.
7. Store **manifest backups/release records** outside the registry to maintain recovery processes.

**Deleting a namespace or repository can be irreversible** under product rules. Never run bulk-delete scripts to "clean up," as multiple services may share a registry.

### 14.3. Cross-Region Replication and Distribution

An ACK cluster in Singapore should not routinely pull across the Internet from a registry in a distant region if fast rollouts, high bandwidth, and resilience matter. ACR Enterprise supports replication/synchronization features per plan to distribute images across instances/regions.

~~~mermaid
flowchart LR
    CI["Trusted CI build"] --> SRC["ACR primary\nRegion A"]
    SRC -->|"configured replication/sync"| DST["ACR secondary\nRegion B"]
    SRC --> ACKA["ACK cluster\nRegion A"]
    DST --> ACKB["ACK cluster\nRegion B"]
    SRC -. "digest, release metadata" .-> AUD["Release inventory"]
    DST -. "verify digest" .-> AUD
~~~

**Replication does not automatically deliver active-active deployment or database DR.** Verify image digests, registry endpoints, pull permissions, DNS/VPC bindings, quotas, and replication lag. If the app connects to RDS/OSS, DR capability also depends on data and networking for those services.

### 14.4. Migrating Personal → Enterprise

When a test environment matures into production:

1. Create an Enterprise instance in the right region, edition, VPC, and quota.
2. Configure namespaces/repositories/visibility and permissions at the destination.
3. Use ACR's **import/migration** feature or re-push verified images from the source registry.
4. Verify **digests/architectures** for each release and pull reachability from ACK's network.
5. Update image registry endpoints in Helm values/Deployments/IaC—not just tags.
6. Roll out to staging, smoke test, then production with a rollback plan.
7. Once no clusters use Personal, revoke credentials and clean up safely.

Alibaba Cloud offers a mechanism to **access Enterprise via a Personal Edition domain** for whitelisted cases, yet this should not be treated as a default assumption. Standard plans should expect **changing hostnames**.

## 15. ACR Also Stores Helm Charts and OCI Artifacts

Beyond Docker images, ACR Enterprise can store **Helm charts and custom OCI artifacts** per current features. This lets platform teams manage both container binaries and deployment packages in one artifact ecosystem.

### 15.1. Packaging a Helm Chart into ACR

With **Helm 3.8+**, OCI support is stable. Conceptual example:

~~~bash
# Helm chart located in ./chart/shop-api
helm package ./chart/shop-api

# Exact registry host from ACR Console; omit https:// for helm registry login.
helm registry login "$REGISTRY" --username "$ACR_USER"

# Assuming chart version = 1.4.2 produces shop-api-1.4.2.tgz.
helm push shop-api-1.4.2.tgz "oci://$REGISTRY/shop"

# ACK deploys the chart; container images still require separate pull permissions.
helm upgrade --install shop-api \
  "oci://$REGISTRY/shop/shop-api" \
  --version 1.4.2 \
  --namespace shop-prod \
  --create-namespace
~~~

**Note:** permission to pull a chart via Helm CLI on CI/operator **differs from kubelet's permission to pull images after the Deployment is created**. A successful Helm pull/install does not prove `imagePullSecrets` or `credential-helper` works inside ACK.

Operations on other OCI artifacts can use the **ORAS** client per documentation. Never push secrets or customer data into charts/artifacts; artifact registries carry their own permissions and audits.

### 15.2. Things to Check with Helm

- Chart **repository paths** and image paths may differ; do not assume identical repo/tag names.
- Chart version and app image version should be managed explicitly in values.
- Charts may launch sidecar/init container images: **every** private image reference needs pull permissions.
- If using chart digests/verification, record evidence and confirm client syntax support.
- Never treat a Helm chart as a "secret box" holding registry passwords; use dedicated secret management.

## 16. Catalog of Common Errors When ACK Pulls Images

| Symptom | Cause category | Inspection direction |
|---|---|---|
| **ErrImagePull / ImagePullBackOff** | Generic Kubernetes state | Read detailed Events, don't stop at Pod phase |
| **401 Unauthorized** | Missing/wrong registry credential | ImagePullSecret, helper, password/token expiry |
| **403 Forbidden** | Insufficient permissions or network ACL block | IAM/repository ACL, Internet whitelist/VPC binding |
| **manifest unknown / not found** | Repository/tag/digest does not exist | Copy exact image ref from ACR Console |
| **no such host / lookup timeout** | DNS, PrivateZone, or wrong hostname | Test from node, VPC binding, public/VPC domain |
| **i/o timeout / connection refused** | Network, SG, route, Internet ACL | Check HTTPS:443 and outbound networking |
| **EOF during push/pull** | VPC endpoint used from wrong network or dropped connection | Verify endpoint VPC match, DNS, and VPC binding quota |
| **Secret not found** | Secret in wrong namespace or misspelled | Secret must reside in workload namespace |
| **helper fails to create credential** | Unsupported instance/cluster or wrong role | Check Personal creation date, add-on logs, RAM |
| **x509 certificate error** | TLS chain/hostname/trust store | Verify hostname, CA, and clock; never disable TLS verification |
| **no matching manifest for architecture** | Image built for amd64 only on arm64 node or vice versa | Build multi-arch or match node architecture |
| **failed to unpack layer / disk full** | Node ephemeral storage/image cache exhausted | Check disk usage, image GC, and node capacity |
| **Pod Running yet app 503** | App/health/dependency error | Read logs/probes/RDS; stop troubleshooting registry |
| **fails only after scale-out** | New nodes lack network/secrets or hit rate/pull limits | Compare node pools/zones, helper, ACR pull QPS |
| **rollback image cannot be pulled** | Retention deleted digest/tag | Preserve known-good release images, fix retention |
| **public repo still prompts for login** | Enterprise instance hasn't enabled anonymous pull or differing policy | Check instance + repository access policy |

### 16.1. Diagnosing ImagePullBackOff

~~~bash
kubectl -n shop-prod get pods -l app=shop-api -o wide
kubectl -n shop-prod describe pod <POD_NAME>

# Check latest Events for Pod/namespace.
kubectl -n shop-prod get events --sort-by=.lastTimestamp

# Confirm workload declares correct image and pull secret.
kubectl -n shop-prod get deployment shop-api -o yaml

# Inspect Secret metadata only; DO NOT dump .dockerconfigjson.
kubectl -n shop-prod get secret acr-pull \
  -o jsonpath='{.type}'
~~~

Then classify:

1. **Event reports authentication failed / unauthorized:** check credentials, expiration, Secret namespace, or helper role.
2. **Event reports cannot resolve / timeout:** check registry hostname, VPC access, DNS PrivateZone, and node networking.
3. **Event reports image manifest unknown:** verify exact repository path, tag/digest, and architecture.
4. **Event reports disk/oom/unpack:** check worker node storage/runtime.
5. **Pod pulled successfully yet hits CrashLoopBackOff:** pivot to app, readiness, secrets/config/RDS; **it is no longer an image pull issue**.

### 16.2. Testing Networking Without Exposing Secrets

Example DNS/TLS test from a machine in the **same VPC** as ACK nodes:

~~~bash
# On an authorized test host with matching network access.
nslookup team-registry-vpc.ap-southeast-1.cr.aliyuncs.com

# The /v2/ OCI registry endpoint may return 401 when unauthenticated;
# 401 here often proves network/TLS reached the registry.
curl -Iv --connect-timeout 5 --max-time 15 \
  "https://team-registry-vpc.ap-southeast-1.cr.aliyuncs.com/v2/"
~~~

If `/v2/` returns 401 in an unauthenticated check, **do not conclude networking is broken**; compare against 401 occurring during **authenticated image pulls**. Never disable SSL verification to "quick-fix" x509 errors. Never run tests with broad root privileges in production outside approved maintenance procedures.

## 17. Operations, Monitoring, and Registry Cost Control

### 17.1. Metrics to Track

| Group | Metric/signal | Purpose |
|---|---|---|
| Image delivery | Pull/push success rate, HTTP 401/403/5xx | Detect broken pipelines and auth failures |
| Registry performance | Pull QPS, latency, bytes transferred | Evaluate scale-out capability |
| Network | DNS resolution, VPC endpoint health, Internet whitelist | Distinguish network errors from IAM errors |
| Repository | Namespace/repo/tag/digest counts, artifact storage | Quotas and retention |
| Build/release | CI build status, scan gates, provenance, release digests | Govern running artifacts |
| Security | Critical CVEs, image signature/approval failures | Prevent running non-compliant images |
| ACK deployment | ImagePullBackOff, ErrImagePull, rollout latency, unavailable replicas | Measure user impact |
| Audit | Credential rotation, RAM changes, repo visibility changes | Incident forensics |
| Cost | Instance subscription, network/egress, add-ons, DNS PrivateZone | Budget control |
| DR | Replication lag, pull readiness in backup region | Ensure recoverability |

Monitor **cold image pulls** when provisioning fresh nodes, not just Pods starting on nodes with cached images. Scaling from 2 to 200 replicas pulling a large image simultaneously stresses registry capacity, networking, startup latency, and node disk space.

### 17.2. ACR and Related Costs

Depending on edition, line items include:

- **Personal Edition:** free within service scope/quotas, yet **no SLA** and not a production choice.
- **Enterprise Edition:** typically billed by **instance/tier subscription**, plus extra features or expanded quotas per price list.
- **VPC access quota/PrivateZone:** may carry charges or require purchasing quota when using VPC bindings.
- **Internet/EIP/inter-region or cross-account bandwidth:** applies per architecture and data transfer rules.
- **OSS/Storage/Security Center/SLS:** supporting services or scanning/auditing features may be billed separately.
- **ACK/ECS/ECI:** nodes, disks, and networks used to pull and run Pods do not vanish simply because ACR is managed.

To compare, build an estimate:

\[
C_{\mathrm{release}} =
C_{\mathrm{ACR}}+
C_{\mathrm{VPC/DNS/network}}+
C_{\mathrm{scan/logging}}+
C_{\mathrm{ACK\ nodes}}+
C_{\mathrm{data\ transfer}}
\]

This is a qualitative model, **not an official pricing formula**. Verify region, edition/tier, plan, pull volume, layer caching, image size, and current price lists before purchasing. **Keeping bloated images and excessive tags** also hurts deployment speed and storage, not just bills.

### 17.3. Image Delivery Incident Runbook

1. Confirm blast radius: single Pod, one node pool, all clusters, or CI push only.
2. Pause automated rollouts if production is impacted.
3. Inspect Kubernetes Events, ACR health, audits, IAM, and DNS/network; classify 401/403/404/timeout/architecture.
4. Preserve **known-good digests** and cached images on healthy serving nodes; avoid bulk pruning.
5. If caused by credentials, fix permissions/rotate and test with a fresh Pod in a test namespace.
6. If caused by registry networking, restore VPC bindings/PrivateZone/ACLs carefully; never open to the entire Internet.
7. If a regional registry is down, switch to a verified replica registry and update image references per DR runbook.
8. Verify app readiness/rollouts, error rates, and capacity; close the incident with root cause and preventive actions.

## 18. Lab Exercise: Private Image Repo ACR → ACK

**Scenario:** deploy **shop-api** from a built image into ACK namespace **shop-lab**. Choose **ACR Enterprise** in a budgeted sandbox or **Personal Edition** when an individual account qualifies; never provision paid services without authorization.

### 18.1. Part A — Design

1. Choose an edition and explain why it suits sandbox or production.
2. Record ACK region/zones, VPC/vSwitches, public/VPC registry endpoints, and associated costs/quotas.
3. Define ACR namespace **shop**, repository **shop-api**, visibility **Private**.
4. Separate **push** permissions for CI and **pull** permissions for ACK; never use root account keys.
5. Choose **imagePullSecrets** or **aliyun-acr-credential-helper** and justify support eligibility.
6. Pick version tags and how to capture the actual digest prior to deployment.

**Deliverables:** CI → ACR → ACK diagram showing network/credential flows, permission table, and cost assessment.

### 18.2. Part B — Push a Test Image

1. Verify Docker on the build machine with a sample Dockerfile and JAR or non-sensitive demo image.
2. Create the private ACR namespace/repo in the assigned sandbox account.
3. Configure CI network access: public IP whitelist if CI is outside VPC, or VPC binding if inside VPC.
4. Build/tag the image and log in using a password/token provided through a secure channel.
5. Push **shop-api:lab-001**; verify in the Console that the image exists.
6. Record actual digest, size in bytes, architecture, and scan status if available.
7. Test pulling from an environment matching ACK's network to isolate registry errors from Kubernetes errors.

**Negative test case:** attempt accessing the private repo from an **unauthenticated** client and record denial; never switch the repo to public to bypass the test.

### 18.3. Part C — Deploy on ACK

1. Create Kubernetes namespace **shop-lab** and basic resource quotas per budget.
2. If using **imagePullSecrets**, create the Secret in **shop-lab** and reference `imagePullSecrets` on the Pod/ServiceAccount; never store real passwords in manifests.
3. If using **credential-helper**, verify ACR/cluster version support, add-on permissions, and configure matching `watchNamespace`/ServiceAccount.
4. Create a 1-replica Deployment using the exact ACR hostname, image tag/digest, readiness probe, and resource requests/limits.
5. Verify:

~~~bash
kubectl -n shop-lab get deploy,pods -o wide
kubectl -n shop-lab describe pod <POD_NAME>
kubectl -n shop-lab rollout status deployment/shop-api --timeout=300s
~~~

6. If the Pod enters **ImagePullBackOff**, record the exact Event and resolve per Section 16; do not bypass by making the repo public.
7. Once Running and ready, record the actual image digest, app health, and rollout duration.
8. Push a new tag/release with a different digest, perform a rolling update, then roll back to the known-good digest.

**Evidence:** redacted screenshots or logs showing the private ACR repo, namespace, digest, Pod Events, health/status, and scoped permissions used. Never include registry passwords, RAM AccessKeys, or tokens in reports.

### 18.4. Part D — Reproducibility Checks

1. Create a fresh Pod or use another sandbox node to verify uncached image pulls.
2. Rotate test credentials per procedure and confirm fresh Pods still pull after updating the Secret/helper.
3. Test an invalid image tag to observe **manifest unknown**; restore the valid image reference.
4. With Enterprise VPC, verify endpoint DNS from a host inside the VPC and document the private path.
5. Verify CI only has push to the assigned repo and ACK only has pull.

**Do not intentionally disrupt shared registries, delete production images, or disable PrivateZone on shared VPCs.** Fault tests must remain strictly inside your isolated lab.

### 18.5. Part E — Cleanup and Billing

- Remove Deployments/Secrets/ServiceAccounts **belonging only to the lab**; never delete another team's Secrets.
- Delete test tags/repositories if unused or audit-approved; check retention before deleting.
- If sharing an ACR Enterprise instance, **do not release the instance** just to clean up a lab repository.
- If a dedicated Enterprise instance was created for the lab, verify subscription/quota fees and cancellation terms before releasing.
- Check lab-specific EIPs/public whitelists, VPC binding quotas, DNS PrivateZones, and auxiliary resources.
- Reconcile actual billing and record any resources retained under retention policies.

**Completion criteria:** private repo created, Docker push/pull succeeded, ACK Pods pull the right image, ability to distinguish 401/403/DNS/manifest errors, digest-based deployment demonstrated, plus credential rotation, rollback, and cleanup plans.

## 19. Real-World Scenario: Multi-Environment Retail Application

An enterprise runs **dev, staging, and production** across three ACK clusters in two regions, with CI automatically building and deploying **shop-api**.

### 19.1. Proposed Architecture

~~~mermaid
flowchart TB
    GIT["Git + code review"] --> CI["Trusted CI runner"]
    CI -->|"Build once + scan + sign/provenance"| ACRP["ACR private origin registry"]
    ACRP -->|"Promote digest"| STAGE["ACK staging"]
    ACRP -->|"Promote approved digest"| PROD["ACK production Region A"]
    ACRP -->|"Replicate/copy artifact"| DR["ACR secondary Region B"]
    DR -->|"Verified digest"| ACKDR["ACK disaster recovery"]
    IAM["RAM / RRSA / helper"] -. "pull role" .-> PROD
    IAM -. "pull role" .-> ACKDR
    MON["CloudMonitor / SLS / audit"] -.-> ACRP
    MON -.-> PROD
    MON -.-> ACKDR
~~~

- CI pushes only after code/tests/scans pass; no registry admin passwords in scripts.
- Production images are private, release tags immutable, and digests pinned in deployment manifests.
- ACK nodes use VPC endpoints, `credential-helper` add-on if edition/version qualifies, with scoped namespaces/ServiceAccounts.
- Artifacts replicate/copy to the DR region and digests are verified before updating image references.
- Rollback images are retained per policy; DB/schema migrations also require backward compatibility.
- Alerts cover new Pod image pull failures, critical scans, registry credential expiry, and replication lag.

### 19.2. When Should ACR Instances Be Separated?

**One shared instance across environments** is simpler and reuses layers easily, yet enlarges the blast radius if admin/push permissions are misconfigured or registry quotas fill up. **Separating registries** by prod/non-prod or region improves isolation at the cost of higher fees, operations, image syncing, and credential management.

Choose based on IAM boundaries, compliance, quotas, latency, budget, and DR requirements; do not duplicate registries purely for environment naming if permissions and risk allow sharing.

## 20. Self-Assessment Questions

1. What role does ACR perform vs. ACK in the Pod lifecycle?
2. Why does a private repository not guarantee an image is secure?
3. How do Personal Edition and Enterprise Edition differ in target audience and SLA?
4. Do ACR namespaces link automatically to Kubernetes namespaces?
5. How does a tag differ from a digest? Why pin digests in production?
6. Does a successful `docker push` guarantee ACK Pods will run? Why?
7. Which permissions should differ between a CI build runner and an ACK node?
8. Why does ACR Enterprise require configuring VPC or Internet ACLs before pushing/pulling?
9. What role does DNS PrivateZone play in ACR VPC endpoints?
10. Why can't a CI runner outside the VPC access a VPC endpoint by default?
11. Where must `imagePullSecrets` be placed? Are Secrets encrypted just because they use Base64?
12. When should `aliyun-acr-credential-helper` be used? What is special about Personal Edition created after 08/09/2024?
13. How do RRSA and worker RAM roles differ in permission scope and risk?
14. Is `ImagePullBackOff` a symptom or a root cause? Where should details be read?
15. On `401 unauthorized`, what do you check? On `no such host`, what do you check?
16. Why retain some old release digests even with repository cleanup policies?
17. What two different questions do OCI artifact signatures and digests answer?
18. Does pulling a Helm chart successfully prove container images will pull?
19. Which cost items can exist beyond the ACR instance price?
20. During cross-region DR, what must be prepared besides image replication?

**Hints:** (1) ACR stores/distributes images, ACK runs workloads; (2) may still hold CVEs/secrets/permission gaps; (3) Personal is experimental without SLA, Enterprise offers SLA/tiered features; (4) no; (5) tags are mutable, digests uniquely identify content; (6) no, depends on IAM/networking/Pod readiness; (7) least-privilege CI push, least-privilege ACK pull; (8) Enterprise blocks network access by default; (9) resolves registry VPC domains; (10) lacks private route/DNS; (11) same namespace, Base64 is not encryption; (12) depends on edition/version, new Personal lacks helper support; (13) RRSA is per-workload, worker role shares broader permissions; (14) symptom, inspect Events and describe Pod; (15) auth/Secret/role vs. DNS/VPC; (16) rollbacks and scale-outs still need to pull; (17) digest verifies bytes, signature/provenance verifies trusted origin; (18) no; (19) VPC/PrivateZone, data transfer, scanning, logging, ACK; (20) IAM, VPC, DNS, registry hosts, RDS/OSS data, and rollouts.

## 21. Official Alibaba Cloud Documentation

Use the links below to verify features, limits, and procedures against the current service version. Consoles, quotas, regions, and pricing may change; verify your exact organizational instance in live operations.

- [What is Container Registry?](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry) — ACR role, editions, and artifact storage capabilities.
- [Differences between Personal and Enterprise editions](https://www.alibabacloud.com/help/en/acr/product-overview/differences-between-personal-edition-instances-and-enterprise-edition-instances) — SLA, quotas, features, and product conditions.
- [Container Registry concepts](https://www.alibabacloud.com/help/en/acr/product-overview/terms) — namespace/repository/tag and image addressing.
- [Push and pull images with ACR Enterprise](https://www.alibabacloud.com/help/en/acr/getting-started/use-a-container-registry-enterprise-edition-instance-to-push-and-pull-images) — Docker login/tag/push, private repos, immutable tags.
- [Create Personal Edition instance](https://www.alibabacloud.com/help/en/acr/user-guide/create-a-container-registry-personal-edition-instance) — account constraints, new instances, and regions.
- [Personal Edition instance endpoint limits](https://www.alibabacloud.com/help/en/acr/user-guide/individual-edition-instance-independent-domain-name-capacity-limit) — endpoints for Personal created after 09/2024.
- [ACR network access control overview](https://www.alibabacloud.com/help/en/acr/user-guide/network-access-control-overview) — private/public access and default network restrictions.
- [Configure VPC access](https://www.alibabacloud.com/help/en/acr/user-guide/configure-access-over-vpcs) — PrivateZone, IP addresses, VPC quotas, and DNS.
- [Configure Internet whitelist](https://www.alibabacloud.com/help/en/acr/user-guide/configure-access-over-the-internet) — public access control.
- [ImagePullSecrets in ACK](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-applications) — Secret in the same namespace as the workload.
- [aliyun-acr-credential-helper](https://www.alibabacloud.com/help/en/ack/product-overview/aliyun-acr-credential-helper) — support scope and pulling private images without manually managed passwords.
- [Pull ACR images across accounts with password-free component](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts) — RRSA, RAM roles, and networking.
- [Container Registry billing](https://www.alibabacloud.com/help/en/acr/product-overview/billing-description) — editions/instances and fees.
- [Security Center image repositories](https://www.alibabacloud.com/help/en/security-center/add-image-repositories-to-security-center) — security scanning limitations.
- [Import Personal images to Enterprise](https://www.alibabacloud.com/help/en/acr/user-guide/import-a-personal-edition-instance-image-to-an-enterprise-edition-instance) — migration.
- [Push and pull Helm charts as OCI artifacts](https://www.alibabacloud.com/help/en/acr/user-guide/push-and-pull-chart-using-oci-product-form/) — Helm 3.8+ and OCI registry.
- [Custom OCI artifacts](https://www.alibabacloud.com/help/en/acr/user-guide/push-and-pull-are-taken-from-the-definition-oci-artifacts) — using ORAS on ACR Enterprise.

**Conclusion:** ACR is the hub of container image delivery to ACK, yet success requires **private repositories, proper identities, reachable endpoints, trustworthy digests, CI/CD policies, pull mechanisms, scanning, retention, and monitoring**. For critical products, favor Enterprise Edition and private networking, while basing rollbacks/DR on **verified artifacts** rather than mutable tags.
