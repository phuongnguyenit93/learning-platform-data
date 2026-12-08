# Integrating RAM, RBAC, and Pod Identities on Alibaba Cloud ACK

> **Chapter:** ACK Container Platform
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Learn to build and operate applications on Alibaba Cloud from accounts, permissions, VPC, ECS, OSS, and databases through containers, serverless, and event integration; practice designing secure, scalable, observable, and cost-controlled infrastructure.

An online learning platform runs multiple Spring Boot applications inside **Alibaba Cloud Container Service for Kubernetes (ACK)**: `course-api` reads metadata from RDS, `media-worker` downloads objects from OSS, `billing-api` writes invoices, and engineers operate Deployments within their team's namespace. If every Pod on a node shares the ECS worker role's permissions, one compromised Pod could invoke Alibaba Cloud APIs far beyond its intended scope. Conversely, granting Kubernetes `cluster-admin` to every engineer means one operational mistake can impact the entire cluster.

Separate **three identity/authorization layers**: (1) **Resource Access Management (RAM)** for humans or pipelines managing Alibaba Cloud resources; (2) **Kubernetes Role-Based Access Control (RBAC)** for actions on resources inside the cluster; (3) **RAM Roles for Service Accounts (RRSA)** using OpenID Connect (OIDC) and Security Token Service (STS) so Pods obtain temporary credentials with scoped Alibaba Cloud permissions. These three layers complement each other—**none replaces the others**.

This lesson focuses on ACK managed/ACK Pro and variants supported by RRSA documentation. Resource names, bucket names, account IDs, cluster IDs, images, and Regions in examples are **placeholders/lab values**; never modify production permissions without authorization. Guidance reflects Alibaba Cloud documentation updated in 2026; UIs, quotas, and SDKs may vary by Region/cluster.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain the differences among **RAM identity**, **Kubernetes user**, **Kubernetes ServiceAccount**, **RAM role**, **OIDC provider**, **STS token**, and **ECS worker role**.
2. Classify permission requests accurately: **RAM/ACK API**, **Kubernetes API/RBAC**, or **cloud service API from a Pod**.
3. Grant RAM users/roles access to an ACK cluster and namespace-scoped resources **without handing out cluster-admin broadly**.
4. Create `Role`, `RoleBinding`, `ClusterRole`, and `ClusterRoleBinding`; understand risks around `secrets`, `pods/exec`, `serviceaccounts`, and Pod creation rights.
5. Enable RRSA on ACK, retrieve the **OIDC issuer URL** and **OIDC provider ARN**, and create a RAM role with a trust policy bound strictly to `oidc:sub`.
6. Use `ack-pod-identity-webhook`, ServiceAccount annotations, and temporary STS credentials so Pods call OSS/APIs without static AccessKeys.
7. Test **allow/deny** behavior across namespaces, ServiceAccounts, and cloud roles, and interpret 401/403 responses from Kubernetes/STS/OSS.
8. Mitigate credential leakage via node metadata, privileged/`hostNetwork` containers, kubeconfigs, logs, or ServiceAccount hijacking.
9. Design auditing, rotation/revocation, recovery, cost control, and production handover procedures.

## 2. Scenario: Three Applications, Three Permission Sets

Assume ACK cluster `ack-learning-lab` in a VPC with three namespaces:

| Namespace | Workload | Kubernetes need | Alibaba Cloud need |
|---|---|---|---|
| `courses` | Spring Boot `course-api` | Read ConfigMaps in own namespace, no cluster admin | Read only `courses/private/*` objects in one OSS bucket |
| `media` | `media-worker` | View Jobs/Pods in own namespace as assigned | Write objects only to `media/processed/*` |
| `billing` | `billing-api` | Does not need to call Kubernetes API from app process | Read secrets from approved secret service or cloud APIs |
| `platform` | Operators | Read across namespaces, manage node pools per role | Scoped RAM permissions on ACK/ECS/VPC |

Granting one RAM role with full OSS rights to **all three Pods** erases the boundary between `courses`, `media`, and `billing`. Giving `course-api` a `RoleBinding` to view Pods **does not grant** OSS read access. Giving a Pod RAM `oss:GetObject` **does not grant** `kubectl get secrets`. This separation is the foundation of least privilege.

### 2.1. "Who Does What, Needs Which Permission?" Table

| Subject | Action | Primary control layer |
|---|---|---|
| Engineer logs into ACK console and lists clusters | Calls ACK OpenAPI, views cloud resources | RAM policy for human/role |
| Engineer runs `kubectl get deployments -n courses` | Calls Kubernetes API in one namespace | Kubernetes RBAC plus ACK auth path |
| CI/CD creates Deployment in `courses` | Calls Kubernetes API to create resources | RAM/SSO identity + RBAC, or dedicated K8s credential |
| `course-api` calls `OSS GetObject` | Calls OSS cloud API from container | Pod RAM role via RRSA/STS and OSS bucket policy |
| `course-api` lists Pods in namespace | Calls Kubernetes API inside cluster | Kubernetes ServiceAccount and RBAC |
| kubelet/CSI/CCM manage ECS, SLB, cloud disks | Infrastructure controlling cloud resources | ACK service roles or appropriate worker RAM role |
| Internet user calls `/api/courses` | HTTP into application | App authN/authZ + Ingress/ALB/WAF; not ACK RBAC |
| Spring Boot calls RDS MySQL | TCP/JDBC and data permissions | Network/SG/whitelist, DB user/TLS/secret; RAM only for cloud APIs |

**Do not confuse RBAC with HTTP authorization:** Kubernetes RBAC governs requests to the **Kubernetes API server**. It has no knowledge of which user can buy a course or view an invoice in Spring Boot.

## 3. Multi-Layer Identity Architecture

```mermaid
flowchart TB
    Human["Engineer / CI with IAM/SSO + MFA"] --> RAM["Alibaba Cloud RAM policies\nACK OpenAPI rights"]
    RAM --> ACKAUTH["ACK cluster authentication"]
    ACKAUTH --> K8S["Kubernetes RBAC\nRole / ClusterRole + Bindings"]
    K8S --> KAPI["Kubernetes API\nPods / Deployments / Secrets"]

    subgraph Cluster["ACK cluster in VPC"]
      Pod["Pod course-api\nserviceAccountName: course-oss-reader"]
      SA["Kubernetes ServiceAccount\ncourses/course-oss-reader"]
      Token["Projected OIDC token\nshort-lived, bound to SA"]
      Pod --> SA
      SA --> Token
    end
    Token --> STS["Alibaba Cloud STS\nAssumeRoleWithOIDC"]
    STS --> Trust["RAM role trust policy\nOIDC issuer / aud / sub"]
    Trust --> Role["RAM role permission policy\nOSS GetObject for exact prefix"]
    Role --> OSS["OSS private bucket / object"]
    K8S -.->|"Grants no OSS access"| OSS
    Role -.->|"Grants no Kubernetes API verbs"| KAPI
```

### 3.1. Both RBAC and RAM Have "Roles," Yet They Differ

| Term | System | Description |
|---|---|---|
| RAM user | Alibaba Cloud RAM | Long-lived identity for a human or legacy app; prefer roles/SSO |
| RAM role | Alibaba Cloud RAM/STS | Policy permitting cloud API calls; assumed via trust to issue temporary credentials |
| Kubernetes ServiceAccount | Kubernetes | **Workload** identity tied to a namespace |
| Kubernetes Role | Kubernetes RBAC | Set of permissions on **namespace-scoped** resources |
| Kubernetes ClusterRole | Kubernetes RBAC | Permission set usable cluster-wide or bound inside a namespace |
| RoleBinding | Kubernetes RBAC | Binds a Role or ClusterRole to subjects in **one namespace** |
| ClusterRoleBinding | Kubernetes RBAC | Binds a ClusterRole to subjects **across the entire cluster** |
| ECS instance RAM role | Alibaba Cloud/ECS | Node-level cloud API rights, typically for infra and node tasks |
| OIDC provider | RAM federation | Trusted source verifying Kubernetes ServiceAccount tokens |
| STS AssumeRoleWithOIDC | Alibaba Cloud STS | Exchanges a valid OIDC token for temporary RAM role credentials |

**There is no automatic mechanism** turning a Kubernetes `RoleBinding` into cloud OSS permissions via a RAM role. Whenever "role" is mentioned, always ask **whether it is managed by RAM or Kubernetes**.

### 3.2. Human Login Flow vs. Workload Identity Flow

**Operator:** SSO/RAM → allowed to call APIs/retrieve kubeconfig per RAM → ACK authenticates principal → Kubernetes RBAC evaluates `get/list/create/update/delete` per resource.

**Pod:** Scheduler creates Pod with `serviceAccountName` → ACK mounts projected OIDC token → Pod/SDK calls STS → STS evaluates RAM role **trust policy** → temporary credentials → OSS/RAM policies and bucket policy decide cloud API allow/deny.

A Pod can have **minimal Kubernetes RBAC verbs** and still read approved OSS objects when RRSA is granted. Conversely, a service account with `list pods` does not automatically possess credentials to read OSS.

## 4. RAM Layer: Who Can Administer ACK and Cloud Resources?

### 4.1. What Does RAM Control?

RAM uses system or custom policies for actions such as creating/listing/upgrading/deleting ACK clusters and node pools, viewing/editing network settings, logging/monitoring, and dependent cloud APIs.

An **unprivileged** RAM user or RAM role must never be assumed to have ACK OpenAPI rights. The Alibaba Cloud root account holds broad default permissions, yet should never be used for daily operations. ACK uses service-linked roles to manipulate cloud resources for cluster features; those roles are **not permissions for your Spring Boot app**.

Example role design:

- RAM role `ack-platform-viewer`: read-only access to assigned clusters, cannot delete clusters.
- RAM role `ack-developer-deploy`: calls APIs needed to retrieve kubeconfig and deploy, cannot self-grant account-wide permissions.
- RAM role `ack-operator`: manages approved node pools/cluster resources.
- RAM role `ack-identity-admin`: manages RAM permissions and trust policies under change review.
- RAM role `course-oss-reader`: dedicated exclusively to the **workload ServiceAccount**, not for engineers logging into ACK.

### 4.2. Avoid Granting `AliyunCSFullAccess` by Habit

The system policy `AliyunCSFullAccess` grants broad ACK API rights, yet **does not automatically grant all Kubernetes RBAC permissions**. Reserve it for labs or true cluster admins—not as a default policy for all developers.

For narrower scopes, write custom RAM policies referencing ACK docs **Grant cluster and cloud resource access with RAM**. Actions like viewing kubeconfig or using the console terminal require specific API permissions (e.g., `cs:DescribeClusterUserKubeconfig`). Check **actions, resource ARNs, and dependent permissions** against the official API table before authoring policies rather than guessing ARNs or falling back to `AdministratorAccess`.

### 4.3. Grant RAM Then RBAC in Order

To let a developer read/deploy resources:

1. Use a **RAM role/SSO** human identity instead of handing out long-lived AccessKeys.
2. Grant **minimal** RAM permissions to access the target cluster/APIs.
3. Open **ACK console → Authorizations (Authorization Management)**.
4. Choose **RAM Users** or **RAM Roles** and pick the exact principal.
5. Add permissions for the **exact cluster/namespace**, selecting predefined `Developer`, `Restricted User`, or `Custom`.
6. Sign in as that actual principal and run `kubectl auth can-i` to verify ALLOW/DENY.
7. Test specifically if the principal needs console exec/logs or other APIs—do not escalate everything just because one action is missing.

Per ACK mechanics, the console **binds custom ClusterRoles**, but cannot bind a custom **Role** directly to a RAM user/role via that page. For internal Kubernetes ServiceAccounts, you can still use standard `Role` and `RoleBinding`.

## 5. Kubernetes RBAC Layer: In-Cluster Permissions

### 5.1. Authentication Differs from Authorization

The Kubernetes API server first identifies who the principal is (authentication), then RBAC checks whether the action is allowed (authorization). Example error:

```text
Error from server (Forbidden):
pods is forbidden: User "system:serviceaccount:courses:course-api"
cannot list resource "pods" in API group "" in the namespace "billing"
```

When seeing `Forbidden`, do not blame cluster DNS or OSS networking. The principal reached the Kubernetes API, yet current policy denies the action.

RBAC components:

| Resource | Scope | Purpose |
|---|---|---|
| `Role` | Single namespace | Defines verbs/resources inside that namespace |
| `RoleBinding` | Single namespace | Binds a Role or ClusterRole to users/groups/ServiceAccounts in that namespace |
| `ClusterRole` | Cluster-wide (definition) | Rights on cluster-scoped resources or reusable template across namespaces |
| `ClusterRoleBinding` | Cluster-wide | Binds a ClusterRole across all namespaces and cluster-scoped resources |

**Note:** A `ClusterRole` **grants no permissions on its own**. Bound via a `RoleBinding` in namespace `courses`, its namespaced permissions apply **only in courses**; only a `ClusterRoleBinding` extends cluster-wide.

### 5.2. Kubernetes RBAC Has Only Allow Rules

In Kubernetes RBAC, `rules` list **allowed** permissions; there is no explicit `Deny` rule. When a principal holds multiple bindings, permissions are **additive**. A narrow RoleBinding **cannot override** an existing `cluster-admin` ClusterRoleBinding.

When revoking access, locate **all bindings** for that principal. For RAM users/roles authorized via the ACK console, check both preset and custom ACK-created bindings; never assume "deleting one RoleBinding makes it safe."

### 5.3. Verbs, Resources, and Subresources

Examples:

- Core `pods` belongs to `apiGroups: [""]`.
- `deployments` belongs to `apiGroups: ["apps"]`.
- `pods/log` and `pods/exec` are **subresources distinct from `pods`**.
- `get`, `list`, `watch`, `create`, `update`, `patch`, `delete` are independent verbs.
- Permission to `create pods/exec` allows executing commands inside containers, opening access to environment variables, configs, files, or data tampering.

**Never grant `secrets/get/list` to an app that only needs to read ConfigMaps.** Kubernetes Secrets can hold database credentials, image pull tokens, and sensitive data. A principal allowed to create Pods in a namespace can also escalate impact by launching Pods attached to stronger ServiceAccounts or mounting secrets in that namespace; enforce admission policies and workload-creation controls alongside RBAC YAML reviews.

### 5.4. Minimal Role and RoleBinding

Example **status-inspection ServiceAccount** in namespace `courses` restricted to viewing Pods, Pod logs, and Deployments:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: course-observer
  namespace: courses
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: observe-courses
  namespace: courses
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: course-observer-readonly
  namespace: courses
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: observe-courses
subjects:
  - kind: ServiceAccount
    name: course-observer
    namespace: courses
```

Apply this YAML only after namespace `courses` exists. `automountServiceAccountToken: true` demonstrates a client using the Kubernetes API; **do not enable it for every app**. If Spring Boot never calls the Kubernetes API, prefer disabling Kubernetes API token automount; RRSA uses a separate projected OIDC token for cloud credentials per add-on config.

Verification commands as cluster admin **in lab only**:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i list deployments.apps \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i get secrets \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i delete pods \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i list pods \
  --as=system:serviceaccount:courses:course-observer -n billing
```

`kubectl auth can-i --as=...` requires Kubernetes `impersonate` permissions for the caller; **regular operators may be denied impersonation** even when RBAC is valid. Run with a lab admin account or test from a real Pod using that ServiceAccount; never grant broad impersonate rights just for testing.

Expected output: `yes` for the first two; `no` for the last three assuming no extra bindings exist.

## 6. A ServiceAccount Is a Kubernetes Identity, Not a RAM Role

Each Pod typically specifies `spec.serviceAccountName`. If omitted, the Pod uses the namespace's `default` ServiceAccount. ServiceAccounts are namespaced, so two identically named ServiceAccounts in two namespaces are **two distinct identities**:

```text
system:serviceaccount:courses:course-api
system:serviceaccount:billing:course-api
```

RRSA must bind **both namespace and name** in the `oidc:sub` claim. Matching only "ServiceAccount named course-api" without namespace creates cross-namespace escalation risk if the trust policy is too loose.

### 6.1. Distinct Tokens for Distinct Purposes

| Token | Purpose | Must not be mistaken for |
|---|---|---|
| Kubernetes API ServiceAccount token | Authenticates Pod to Kubernetes API server, checked against RBAC | RAM credentials to call OSS |
| RRSA projected OIDC token | Proves ServiceAccount identity to Alibaba Cloud STS per trust policy | Static Alibaba Cloud AccessKey |
| STS temporary credentials | Calls OSS/ACK/SLS or cloud APIs per RAM role policy | Permission to run `kubectl create deployment` |
| Engineer's kubeconfig | Supplies cluster endpoint and Kubernetes API auth info | Secret to bake into an app image |

An OIDC token is a **bearer credential**, not public metadata. Anyone able to read an unexpired token file can try assuming the role per trust policy. Never print token contents to logs, ConfigMaps, shared Kubernetes Secrets, or tickets. Role ARNs/OIDC provider ARNs are not secrets, yet do not replace access controls.

## 7. Why Not Share the ECS Worker RAM Role Across All Pods?

In ACK on ECS, nodes may carry a **worker RAM role** so kubelet and infra components can call cloud APIs. If applications fetch credentials via the node's **ECS instance metadata**, all Pods on that node risk sharing the node's permissions.

Especially in multi-team environments:

- Media worker Pods only need `oss:PutObject` in `media/processed/*`.
- Course API Pods only need `oss:GetObject` in `courses/private/*`.
- Pods needing no cloud APIs should have no path to obtain node RAM privileges.
- Node roles usually carry broader infrastructure permissions than any single app Pod needs.

**RRSA** scopes roles per ServiceAccount, reducing reliance on node roles. However, do not claim RRSA "automatically blocks all metadata access": privileged Pods, `hostNetwork`, or unisolated metadata networking can still expose paths. Apply least privilege to worker roles, restrict pod privileges/`hostPath`, enforce network/admission controls, and configure metadata protection compatible with ACK/node images.

### 7.1. Choosing Pod Credentials

| Approach | Recommendation | Issues |
|---|---|---|
| Hardcoded AccessKey ID/Secret in `application.yml` | **Avoid** | Leaks via Git/images/logs, hard to rotate |
| Long-lived AccessKey in Kubernetes Secret | Only when forced and tightly controlled | Secrets need encryption/RBAC; rotation is complex |
| Credentials from ECS node RAM role | Only for truly node-level tasks | Risks over-sharing permissions across workloads |
| **RRSA (ServiceAccount → OIDC → STS role)** | **Preferred** for Pods needing Alibaba Cloud APIs | Requires accurate trust, webhook/SDK support, STS reachability |
| Human operator's kubeconfig | Never use for long-running Pods | Leaks personal identity, bad lifecycle, poor auditing |

## 8. How Does RRSA Work?

**RAM Roles for Service Accounts (RRSA)** binds a Kubernetes ServiceAccount identity to a **RAM role** via OIDC.

```mermaid
sequenceDiagram
    participant Pod as Pod course-api
    participant SA as ServiceAccount + projected token
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role trust policy
    participant OSS as OSS private bucket
    SA-->>Pod: OIDC token file (rotated)
    Pod->>STS: AssumeRoleWithOIDC(token, role ARN, provider ARN)
    STS->>RAM: Verify issuer, audience, subject, signature
    RAM-->>STS: Allow if trust conditions match
    STS-->>Pod: Temporary AccessKeyId/Secret/SessionToken
    Pod->>OSS: GetObject with STS signed request
    OSS->>RAM: Evaluate RAM policy + OSS bucket policy
    RAM-->>OSS: Allow or deny
    OSS-->>Pod: File bytes or 403
```

Steps:

1. ACK cluster enables **RRSA OIDC**, creating a dedicated OIDC issuer and RAM OIDC provider (IdP) for the cluster.
2. Pod runs under a specific ServiceAccount.
3. With projection/token injection, the Pod receives an OIDC token carrying issuer, audience, and subject.
4. Application/SDK uses the token to call STS `AssumeRoleWithOIDC` for a RAM role.
5. STS checks the role's **trust policy**, verifies the token, and returns **short-lived** STS credentials.
6. SDK uses those credentials to call OSS/SLS/ACK APIs; the role's **permission policy** plus resource policies determine ALLOW/DENY.

Never confuse the **two authorization checks**:

- **Trust policy** answers: *Who may assume this RAM role?*
- **Permission policy** answers: *Once assumed, which APIs and resources may be called?*

If trust is too broad (`oidc:sub` matches an entire namespace), unauthorized Pods can obtain credentials. If trust is tight yet the role has `AliyunOSSFullAccess`, the valid Pod still gets excessive OSS rights.

## 9. Prerequisites and One-Time RRSA Setup for an ACK Cluster

ACK docs updated 13/10/2026 require Kubernetes **1.22 or later** for RRSA on supported ACK variants (Basic/Pro/Serverless/Edge per conditions). Valid ACK and RAM admin rights are required. Do not assume all legacy clusters/Regions share identical workflows.

### 9.1. Enabling RRSA OIDC

For a new cluster:

1. In ACK cluster creation, expand **Cluster Configurations → Advanced Options**.
2. Enable **RRSA OIDC** if supported by the cluster type at creation.
3. Wait until the cluster is ready and verify the feature shows Enabled.

For an existing cluster:

1. Go to **ACK console → Clusters → select cluster**.
2. Open **Cluster Information → Basic Information → Security and Auditing**.
3. Click **Enable** next to `RRSA OIDC` and confirm.
4. Wait for cluster status to transition from `Updating` back to `Running`.
5. Record the **OIDC issuer URL** and **OIDC provider ARN** from the enabled RRSA OIDC section.

Never guess the OIDC provider ARN from the cluster name: read it directly from console/API. Alibaba Cloud typically names the IdP `ack-rrsa-<cluster_id>`. Copying a URL from another cluster into your trust policy causes STS issuer/provider mismatch errors.

### 9.2. Installing ack-pod-identity-webhook

In the ACK console, select cluster → **Add-ons → Security → ack-pod-identity-webhook → Install**. The add-on uses a Kubernetes **MutatingAdmissionWebhook** to inject the projected OIDC token volume and environment variables automatically:

```text
ALIBABA_CLOUD_ROLE_ARN
ALIBABA_CLOUD_OIDC_PROVIDER_ARN
ALIBABA_CLOUD_OIDC_TOKEN_FILE
```

Some versions also support `ALIBABA_CLOUD_STS_ENDPOINT` and `ALIBABA_CLOUD_STS_REGION` to select internal STS endpoints; injection behavior may depend on annotations/webhook version.

**Do not misunderstand:** enabling RRSA OIDC **does not automatically give every Pod a cloud role**. You still need **RAM role trust + permission policy + ServiceAccount annotation + working injection/SDK**. Manual projected volumes and env vars can substitute if avoiding the webhook, provided the config matches exact specs.

### 9.3. Token Issuance and Lifecycle

Projected OIDC tokens are short-lived. Per ACK docs, after enabling RRSA, new ServiceAccount tokens have a maximum lifetime of **12 hours**. The add-on supports token-expiration annotations roughly **600–43200 seconds**, defaulting to **3600 seconds** in matching versions.

- Kubelet rotates the projected token file before expiration.
- When the SDK needs to assume the role again, it must **read the current token from disk**, not cache an old token string in memory forever.
- STS credentials have **their own expiration** independent of the OIDC token and must be refreshed by the SDK.
- Never log tokens or credential values when debugging; log status, RequestId, or redacted role ARN only.
- When editing role trust/policies, apps may continue using already-issued STS credentials until expiry; factor propagation and TTL into emergency revocation.

## 10. Creating a RAM Role with a Trust Policy Bound to One ServiceAccount

### 10.1. Target Definition

In the lab:

```text
ACK cluster      : ack-learning-lab
Namespace        : courses
ServiceAccount   : course-oss-reader
RAM role name    : ack-course-oss-reader-lab
OIDC provider    : copy real ARN from ACK console
OIDC issuer URL  : copy real URL from ACK console
OSS bucket       : oss-identity-lab-REPLACE_ME
Object prefix    : courses/private/
```

The trust policy must allow **only that exact ServiceAccount in that exact namespace** to assume the role. Sample **RAM role trust policy** per RRSA docs (fill real placeholders, never apply verbatim):

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "Federated": [
          "acs:ram::1234567890123456:oidc-provider/ack-rrsa-REPLACE_CLUSTER_ID"
        ]
      },
      "Condition": {
        "StringEquals": {
          "oidc:iss": "<OIDC_ISSUER_URL_FROM_CLUSTER>",
          "oidc:aud": "sts.aliyuncs.com",
          "oidc:sub": "system:serviceaccount:courses:course-oss-reader"
        }
      }
    }
  ]
}
```

**Why is `Action` in the trust policy `sts:AssumeRole`?** That is the trust policy format documented by Alibaba Cloud RRSA for federated OIDC. The API called by the application remains **`AssumeRoleWithOIDC`**. Do not alter the action blindly without consulting current RAM docs.

If creating the role via RAM console:

1. **RAM console → Roles → Create Role**.
2. Choose principal type **Identity Provider / OIDC**.
3. Select the IdP `ack-rrsa-<cluster_id>` created by ACK.
4. Verify `oidc:iss` and `oidc:aud`; **add a `StringEquals` condition for `oidc:sub`** equal to `system:serviceaccount:courses:course-oss-reader`.
5. Name it `ack-course-oss-reader-lab` and save.
6. Inspect the saved trust policy to ensure no unintended broad statements exist.

If the role already exists, **do not overwrite valid statements belonging to other services**. Consider creating a dedicated role per identity to preserve isolation rather than sharing one role across multiple ServiceAccounts.

### 10.2. Using ack-ram-tool to Associate Roles (Optional)

Alibaba Cloud provides `ack-ram-tool` to automate association in labs:

```bash
# Pseudocommand per ACK docs; run only against lab clusters/roles
ack-ram-tool rrsa associate-role \
  --cluster-id <ACK_CLUSTER_ID> \
  --namespace courses \
  --service-account course-oss-reader \
  --role-name ack-course-oss-reader-lab \
  --create-role-if-not-exist
```

Install the right `ack-ram-tool` version, ensure RAM permissions to create/edit roles, and understand its effect on trust policies. Never run against production roles where existing trust policies may be more complex than a lab scenario.

## 11. Attaching a Minimal OSS Permission Policy to the RAM Role

Create a dedicated **permission policy** and attach it to `ack-course-oss-reader-lab`. Allow reading only known objects under `courses/private/` in the lab bucket:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:oss-identity-lab-REPLACE_ME/courses/private/*"
      ]
    }
  ]
}
```

Key details:

- `oss:GetObject` on a path prefix **does not grant `oss:PutObject` or `oss:DeleteObject`**.
- Omit `oss:ListObjects` if the app already knows object keys and only calls GetObject. If listing is needed, typically grant on the **bucket ARN** constrained by a prefix condition per OSS RAM policy rules.
- If the bucket has an **explicit deny bucket policy**, RAM role allows are overridden; inspect both.
- If the bucket uses KMS encryption, verify KMS permissions and key policies match the active SSE/KMS mode.
- To verify **no access outside prefix**, test both `courses/private/file-a` and `courses/other/file-b`.
- Separate roles by `dev/staging/prod`, never attaching account-wide OSS full access.

**Permission policy does not decide who can assume the role.** Trust policy must still check the exact OIDC subject. A tight GetObject role assumable by any ServiceAccount still fails isolation.

## 12. Configuring Kubernetes ServiceAccount and Webhook Injection

### 12.1. Exact Annotation and Label Names

The `ack-pod-identity-webhook` add-on recognizes:

- **Namespace label:** `pod-identity.alibabacloud.com/injection: "on"` to enable injection per namespace.
- **ServiceAccount annotation:** `pod-identity.alibabacloud.com/role-name: <RAM_ROLE_NAME>`.
- **Token expiration annotation (optional):** `pod-identity.alibabacloud.com/service-account-token-expiration: "3600"`.

Some versions support Pod-level opt-in/opt-out labels with specific precedence rules; read release notes. Enable injection only in namespaces needing RRSA, never cluster-wide with an overly broad default role.

### 12.2. Sample ServiceAccount and Test Pod Manifest

Run **after creating RAM trust/permission policies and installing the webhook**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: courses
  labels:
    pod-identity.alibabacloud.com/injection: "on"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: course-oss-reader
  namespace: courses
  annotations:
    pod-identity.alibabacloud.com/role-name: ack-course-oss-reader-lab
    pod-identity.alibabacloud.com/service-account-token-expiration: "3600"
---
apiVersion: v1
kind: Pod
metadata:
  name: rrsa-inspection
  namespace: courses
  labels:
    app: rrsa-inspection
spec:
  serviceAccountName: course-oss-reader
  restartPolicy: Never
  containers:
    - name: inspector
      image: registry.cn-hangzhou.aliyuncs.com/acs/ack-ram-tool:1.3.0
      imagePullPolicy: IfNotPresent
      args: ["rrsa", "demo"]
```

**Limitation of this test Pod:** `ack-ram-tool rrsa demo` from the official guide **calls ACK `DescribeClustersForRegion`**, so it **will hit RAM 403** if the role only grants `oss:GetObject` per Section 11. That is **not an RRSA/OIDC failure**. To test end-to-end cleanly, pick one of two options:

1. **Option A (recommended for OSS exercise):** use an app/OSS SDK container to test `GetObject` on the exact object key without needing ACK API rights.
2. **Option B (Alibaba demo lab):** create a **separate demo RAM role** for `ack-ram-tool rrsa demo` with temporary `AliyunCSReadOnlyAccess` in the lab cluster, bound to a separate `rrsa-demo-sa` ServiceAccount, then remove the policy afterward. Never attach `AliyunCSReadOnlyAccess` to your production OSS role just so the demo tool prints cluster lists.

This distinction matters because **obtaining STS credentials** and **having permission on the target API** are two separate checks.

### 12.3. Verifying the Pod Received Injection

After creating a **new Pod**:

```bash
kubectl -n courses get sa course-oss-reader -o yaml
kubectl -n courses get pod rrsa-inspection -o yaml

# Do not print tokens. Print ONLY the NAMES of injected env vars.
kubectl -n courses get pod rrsa-inspection \
  -o jsonpath='{.spec.containers[0].env[*].name}{"\n"}'

# Print volume names only, not token contents
kubectl -n courses get pod rrsa-inspection \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'
```

Verify `ALIBABA_CLOUD_ROLE_ARN`, `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE`, and the projected token volume are present. If missing, check namespace label/SA annotation, admission webhook, whether the Pod was created **before or after** enabling injection, image/operator, and add-on version.

**Editing annotations on an active ServiceAccount does not retroactively mutate running Pods.** After changing config, create a new Pod or perform an approved rolling restart of the Deployment, then re-inspect the spec.

## 13. RRSA in Spring Boot/Java SDK: No Hardcoded Credentials

### 13.1. Use an SDK Supporting OIDC Role ARN

Per Alibaba Cloud ACK RRSA docs, Alibaba Cloud Credentials for Java **0.2.10 or later** supports OIDC role ARNs. Use the SDK/generic credential provider reading the **webhook-injected env vars and projected token file**; consult exact SDK version docs before copying code.

Structural integration example (pseudocode, **not drop-in runnable Java SDK code**):

```java
// PSEUDOCODE: application structure, not locked to a specific SDK version.
public final class CourseObjectReader {
    private final OssClient oss;
    private final String bucket;

    public CourseObjectReader(OssClientFactory factory, String bucket) {
        // Factory uses Alibaba Cloud default credential chain supporting OIDC role ARN:
        // ALIBABA_CLOUD_ROLE_ARN
        // ALIBABA_CLOUD_OIDC_PROVIDER_ARN
        // ALIBABA_CLOUD_OIDC_TOKEN_FILE
        // NEVER use hardcoded AccessKeys or default node credentials.
        this.oss = factory.fromOidcRoleArnEnvironment();
        this.bucket = bucket;
    }

    public byte[] readApprovedCourse(String key, UserContext user) {
        authorizeBusinessUser(user, key);       // Business authorization still required.
        requirePrefix(key, "courses/private/"); // Catch app-level mistakes before OSS.
        return oss.getObject(bucket, key);      // RAM role/bucket policy checks again.
    }
}
```

**Do not confuse app user authentication with the Pod's RAM role:** the RAM role lets the process call GetObject inside the prefix, yet the app must still check whether user A is entitled to read course B. If the RAM role can read everything under `courses/private/*`, an app authorization bug still leaks data.

### 13.2. Token and SDK Refresh

- Use an SDK supporting **AssumeRoleWithOIDC** and automatic STS credential refresh.
- Verify the token file path and re-read on refresh. Never cache raw OIDC tokens forever.
- Never fetch credentials once at container startup and keep them until Pod death; credentials have TTLs.
- Keep clock/NTP synced; tokens carry `iat/exp` and STS validates timestamps.
- Avoid logging IAM tokens, temporary AccessKeySecrets, SessionTokens, and HTTP Authorization headers.
- If STS is unreachable, the Pod's web server may start while OSS calls fail; separate auth vs. network metrics in app health checks.

### 13.3. Application Config Separating Endpoints from Secrets

```yaml
spring:
  application:
    name: course-api

app:
  oss:
    bucket: oss-identity-lab-REPLACE_ME
    prefix: courses/private/
    region: ap-southeast-1

# Never put accessKeyId, accessKeySecret, or STS tokens in YAML.
# Credentials come via SDK RRSA/OIDC provider and RAM workload role.
```

Bucket and Region are not secrets, yet remain environment-managed settings. In private VPC environments, verify internal OSS endpoints, DNS, routes/SGs, and STS endpoints.

## 14. Webhook-Free Option: Manual Projected Token

While the webhook reduces human error, ACK supports manual PodSpec configuration when platform teams want explicit control over every injected field.

**Abbreviated** Pod example (substitute real OIDC and RAM role ARNs):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: manual-rrsa-demo
  namespace: courses
spec:
  serviceAccountName: course-oss-reader
  restartPolicy: Never
  containers:
    - name: app
      image: registry.cn-hangzhou.aliyuncs.com/acs/ack-ram-tool:1.3.0
      args: ["rrsa", "demo"]
      env:
        - name: ALIBABA_CLOUD_ROLE_ARN
          value: "acs:ram::1234567890123456:role/ack-course-oss-reader-lab"
        - name: ALIBABA_CLOUD_OIDC_PROVIDER_ARN
          value: "acs:ram::1234567890123456:oidc-provider/ack-rrsa-REPLACE_CLUSTER_ID"
        - name: ALIBABA_CLOUD_OIDC_TOKEN_FILE
          value: /var/run/secrets/ack.alibabacloud.com/rrsa-tokens/token
      volumeMounts:
        - name: rrsa-oidc-token
          mountPath: /var/run/secrets/ack.alibabacloud.com/rrsa-tokens
          readOnly: true
  volumes:
    - name: rrsa-oidc-token
      projected:
        sources:
          - serviceAccountToken:
              audience: sts.aliyuncs.com
              expirationSeconds: 3600
              path: token
```

This template configures the **projected OIDC token** and three env vars. Adjust namespace, audience, issuer/role ARNs, and image per cluster. **Still requires** RRSA OIDC enabled, valid RAM role trust/permissions, and an STS-capable SDK. If the webhook is active, avoid **duplicate manual injection** of envs/volumes that break PodSpec; pick one method per workload.

Again, `ack-ram-tool rrsa demo` cannot list clusters when the role only grants OSS GetObject. Use an approved demo role with `cs:DescribeClustersForRegion` or swap the container for a real OSS client.

## 15. Kubernetes RBAC Alone Cannot Contain a Compromised Pod

RRSA narrows cloud API permissions, yet a compromised Pod still poses risks inside the namespace and on the node. Build defense in depth:

### 15.1. Closing Privilege Escalation Paths

1. **Never grant `cluster-admin` to application ServiceAccounts.** Pods that do not manage Kubernetes resources generally need zero RBAC verbs.
2. **Disable Kubernetes API token automount** when apps do not call the Kubernetes API. When using RRSA projected OIDC tokens, be careful not to strip the OIDC projection during hardening.
3. **Control Pod creation and ServiceAccount usage.** Anyone allowed to create Pods in a namespace can launch a Pod referencing a powerful ServiceAccount in that same namespace unless admission controls prevent it; Kubernetes RBAC lacks a universal built-in "can use this ServiceAccount" verb. Isolate namespaces/tenants or enforce admission policies.
4. **Restrict `pods/exec`, `pods/attach`, `pods/portforward`, and `secrets`.** These grant access to process environments, mounted credentials, or sensitive data.
5. **Forbid `privileged` Pods and arbitrary `hostPath` mounts**; restrict host namespaces, `hostNetwork`, Linux capabilities, root users, and instance metadata access.
6. **Enable Pod Security Admission/ACK security policies** per cluster version, scoping exceptions for system daemonsets.
7. **Use NetworkPolicy and SGs** to restrict egress to STS, OSS, metadata endpoints, DNS, Kubernetes API, and internal services. Network policies do not replace RAM/RBAC.
8. **Allow only trusted images** from approved registries, scanning/signing images and checking supply chain pre-deploy.
9. **Enable Kubernetes Secrets encryption at rest** where used, tightening RBAC and log retention. Having RRSA does not automatically protect other Secrets.
10. **Separate worker RAM roles per node pool** when needed, minimizing node-level permissions.

### 15.2. Network Access Differs from API Permissions

A Pod with RRSA `oss:GetObject` lacking DNS/routes/egress to OSS or STS fails at the **network layer**. A Pod able to reach STS still hits **STS 403** if trust rejects role assumption. A Pod that assumes the role still hits **OSS 403** if permission policy, bucket policy, or KMS denies access.

During debugging, document the exact failing boundary; never "fix" an STS error by opening `0.0.0.0/0` ingress on ECS/ALB or making a bucket public.

### 15.3. Token Theft, Role Naming, and Namespace Isolation

- **OIDC token files are credentials**—mount read-only and never print them.
- ServiceAccount names and role names can be altered by anyone authorized to modify namespaces/Deployments/SAs; enforce GitOps reviews, admission checks, and IAM separation.
- Trust condition `oidc:sub` must match **exact namespace/SA**, avoiding careless wildcards.
- For multi-tenancy, isolate each tenant or workload with dedicated SAs/roles and namespace/cluster boundaries.
- In production, prefer **one role per workload** over cluster-wide shared roles. Name roles clearly by prod/dev to prevent misbinding.

## 16. Lab A — Testing Kubernetes RBAC ALLOW/DENY

**Objective:** prove a ServiceAccount can inspect Pods/Deployments only inside its granted namespace, cannot read Secrets, and cannot access other namespaces.

**Environment:** ACK lab with two namespaces `courses` and `billing`; operator holds admin rights **within the lab** to create Role/RoleBinding and impersonate identities for `kubectl auth can-i`.

### 16.1. Preparation and Deployment

```bash
# Use ONLY the lab cluster kubeconfig and context.
kubectl config current-context

# Verify namespaces; create if absent per lab permissions
kubectl get ns courses billing
```

If absent, admin creates the namespaces first. Apply the Section 5.4 YAML and inspect:

```bash
kubectl -n courses get serviceaccount course-observer
kubectl -n courses get role observe-courses -o yaml
kubectl -n courses get rolebinding course-observer-readonly -o yaml
```

### 16.2. Evidence-Based Permission Verification

```bash
# Using lab admin kubeconfig with impersonation permission
kubectl auth can-i get pods \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i get pods/log \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i get secrets \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i delete deployments.apps \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i list pods \
  --as=system:serviceaccount:courses:course-observer -n billing
```

Expected: `yes` for the two granted reads, `no` for secrets/delete/other namespace. If unexpected `yes` appears, search for extra `ClusterRoleBinding`/RoleBindings **adding permissions**.

At lab end, delete only roles/bindings created for the lab; **never delete ACK system roles** or shared namespaces.

## 17. Lab B — RRSA Scoped Cloud API Access per ServiceAccount

**Objective:** a Pod using a dedicated ServiceAccount retrieves temporary STS credentials, calls **OSS GetObject within one prefix**, yet is denied `PutObject` and reads outside that prefix.

### 17.1. Resource Checklist

- **ACK lab cluster** on Kubernetes 1.22+ with RRSA enabled.
- ACK-created RAM OIDC provider with readable issuer URL/ARN.
- `ack-pod-identity-webhook` installed at a compatible version.
- Dedicated **private** lab OSS bucket containing dummy objects `courses/private/hello.txt` and `courses/public/other.txt`.
- RAM role `ack-course-oss-reader-lab` trusting strictly `courses/course-oss-reader` with GetObject scoped to `courses/private/*` and no OSS FullAccess.
- A **test container/OSS Java SDK** configured for the RRSA credential provider (or separate demo image with ACK read-only role if testing STS/OIDC alone).
- A RAM/admin operator authorized to create roles/attach policies and deploy Pods without hardcoded root AccessKeys.

### 17.2. Execution Sequence

1. Enable RRSA, install webhook, record OIDC issuer and provider ARN.
2. Create role/trust matching `system:serviceaccount:courses:course-oss-reader`.
3. Attach `oss:GetObject` policy scoped to `courses/private/*`.
4. Create namespace/SA with role-name annotation and Pod from Section 12 YAML; for OSS lab, replace the demo container with an actual GetObject test client.
5. Confirm the fresh Pod receives the three `ALIBABA_CLOUD_*` env vars and projected OIDC token volume, **without printing token values**.
6. From the app/SDK, call GetObject on `courses/private/hello.txt` → expect ALLOW.
7. Call GetObject on `courses/public/other.txt` → expect DENY (OSS 403) assuming no other policies allow it.
8. Attempt PutObject into the readable prefix → expect DENY.
9. Deploy another Pod under an **untrusted** ServiceAccount, e.g., `courses/no-cloud-role`; trying to assume the role directly with that SA's OIDC token must receive STS DENY.
10. Verify the role has no `kubectl list secrets` rights; OSS policy grants no Kubernetes RBAC.
11. Inspect STS/ActionTrail/OSS access logs, recording only request IDs, error types, and redacted role/SA names.
12. Remove lab resources in safe order; never delete the OIDC provider if other workloads/clusters depend on it.

### 17.3. Testing with Official `ack-ram-tool` Image (Optional)

To test solely the **OIDC → STS** flow, use Alibaba Cloud's `ack-ram-tool rrsa demo` image and command. **Note that the demo calls the ACK cluster-listing API.** Therefore create a **separate test role** `ack-rrsa-inspector-lab` with temporary ACK read-only access bound to a different `rrsa-inspector` ServiceAccount for lab use only, then delete/revoke afterward.

If running the demo under an OSS-only role yields `cs:DescribeClustersForRegion forbidden`, that **actually proves STS issued credentials successfully and RAM properly denied the ungranted action**. Never "fix" it by attaching `AliyunCSFullAccess`.

### 17.4. Verification Matrix

| ID | Subject / action | Expected outcome |
|---|---|---|
| R1 | `course-observer` get Pod in `courses` | ALLOW per RBAC |
| R2 | `course-observer` get Secret in `courses` | DENY per RBAC |
| R3 | `course-observer` list Pods in `billing` | DENY unless another binding exists |
| R4 | `course-oss-reader` assumes role with valid OIDC issuer/aud/sub | ALLOW from STS |
| R5 | `no-cloud-role` assumes same role with mismatched `oidc:sub` | DENY from STS |
| R6 | OSS-only role GetObject `courses/private/hello.txt` | ALLOW if bucket/network allow |
| R7 | OSS-only role GetObject `courses/public/other.txt` | DENY per RAM/bucket policy |
| R8 | OSS-only role PutObject inside `courses/private/` | DENY per RAM/bucket policy |
| R9 | Pod has OSS RAM role without K8s RBAC | Cannot list Secrets/Pods |
| R10 | Pod has Kubernetes `RoleBinding` without RAM role | Cannot call GetObject |
| R11 | Webhook disabled or SA annotation missing | OIDC/env not injected as expected |
| R12 | Pod created before webhook enabled | May lack injection; must recreate |
| R13 | STS endpoint unreachable | Network/timeout; do not assume IAM DENY |
| R14 | Trust valid yet permission policy lacks `oss:GetObject` | STS may succeed, OSS DENY |
| R15 | RAM policy allows yet bucket policy explicitly denies | OSS DENY |
| R16 | Token expired and SDK fails to refresh | Credential error; check token projection and SDK |
| R17 | Developer has RAM ACK permission without RBAC | Sees cloud resources, Kubernetes API calls DENY |
| R18 | Developer has RBAC binding without RAM/API right for kubeconfig | Cannot complete ACK console/API access flow |
| R19 | Role uses wildcard `oidc:sub` across namespaces | Rejected in security review |
| R20 | Pod allowed to create Pods or exec into high-privilege SA in namespace | Escalation risk; restrict workload creation/admission |

**Test strictly with lab buckets/clusters/roles.** Never simulate token theft, read other Pods' credentials, or test permissions against customer data.

## 18. Troubleshooting in Order: Identity → Network → Policy

| Symptom | Likely fault location | Diagnostic action |
|---|---|---|
| RAM user opens ACK console and sees no cluster | RAM/Resource Group/Account | Check account/Region, RAM permissions, and resource group filter |
| `kubectl get pods` returns Forbidden | Kubernetes RBAC | Check actual principal, namespace, Role/ClusterRoleBinding, and `can-i` |
| `kubectl auth can-i --as` hits Forbidden impersonate | RBAC of caller running command | Only lab admins use impersonation; do not grant broadly |
| Operator has RAM FullAccess yet lacks Kubernetes RBAC | Two independent layers | Grant needed namespace RBAC, avoid blanket cluster-admin |
| Pod lacks `ALIBABA_CLOUD_ROLE_ARN` | Injection/ServiceAccount | Check namespace label, role-name annotation, webhook, recreate Pod |
| Pod has env vars yet lacks token volume | Webhook/projected volume | Check admission logs, token projection, PodSpec |
| `AuthenticationFail.OIDCToken.IssuerConfigurationBroken` | OIDC provider/issuer | Enable RRSA, verify issuer URL/ARN, recreate Pod |
| `AuthenticationFail.NoPermission` at STS | Role trust `sub/aud/iss` wrong or role doesn't trust IdP | Check trust, exact namespace/SA, and OIDC provider |
| `EntityNotExist.Role` | Wrong Role ARN or deleted role | Check account ID, role name, and ARN |
| `InvalidIdentityToken` / token expired | Token file/clock/audience | Check expiration, OIDC projection, and SDK refresh; never log tokens |
| STS timeout / DNS failure | Network, egress, STS endpoint | Check endpoint/Region, DNS, NetworkPolicy/SG/NAT/VPC route |
| STS OK, OSS `AccessDenied` | Permission policy/bucket/KMS | Check RAM role ARN, OSS ARN prefix, explicit deny, SSE-KMS |
| OSS returns `NoSuchKey` | Object/key/Region | Check exact bucket/key; do not raise IAM rights |
| Spring Boot crashes on credential provider | SDK misses RRSA env/OIDC mode | Use OIDC-capable Alibaba Cloud Credentials SDK, verify auto-refresh |
| Permissions changed yet Pod still calls cloud API | STS credentials still valid | Account for token/STS TTL, propagation, and revocation |
| Cannot call Kubernetes API despite valid OSS RRSA role | RBAC/ServiceAccount token | Add valid RoleBinding or keep denied if app doesn't need it |
| Cannot prevent using another SA's role | RBAC/admission/isolation | Check namespace rules, Pod creation rights, and admission policies |
| Pod inherits worker node rights instead of RRSA | Credential chain fallback/metadata access | Check SDK provider precedence, RRSA env, and node metadata controls |
| `pods/exec` denied while `get pods` succeeds | Missing subresource permission | Grant very narrow `pods/exec create` or keep denied |
| ActionTrail lacks detailed `kubectl` commands | Confusing audit sources | Kubernetes API audit is separate; ActionTrail tracks cloud APIs |

### 18.1. 8-Step Investigation Workflow

1. **Verify real principal**: which RAM user/role, which Kubernetes ServiceAccount, which namespace.
2. **Verify target API**: ACK OpenAPI, Kubernetes API, or OSS/SLS/STS API.
3. **Verify authN layer**: kubeconfig, Kubernetes token, or OIDC token; check expiry/issuer/audience.
4. **Verify authZ layer**: RAM/bucket policies, RoleBindings, OIDC trust policy.
5. **Verify live Pod manifest**: SA name, namespace labels, webhook injection, envs/volumes.
6. **Verify network path**: DNS/VPC/NAT/NetworkPolicy/STS/OSS endpoints.
7. **Read error codes and RequestId**, correlating logs from the right source without printing credentials.
8. **Run targeted ALLOW/DENY tests**, fix the exact layer, and revoke any temporary debug permissions.

**Never "fix" errors in production by attaching `AliyunOSSFullAccess` or `cluster-admin` "just to make it work"**: doing so hides root causes and widens blast radius.

## 19. Identity Lifecycle: Revocation, Rotation, and Avoiding Downtime

### 19.1. When an App Needs Additional Permissions

1. Submit a request specifying **action + resource + business reason**, e.g., `oss:GetObject` on `courses/private/*`.
2. Inspect current policy; add only exact required permissions without wildcards.
3. Test in a lab Pod using the exact SA/role for both ALLOW and DENY.
4. Review app/prefix impact plus bucket policies/KMS.
5. Deploy via GitOps/change control, preserving policy history and audit trails.
6. Monitor runtime logs and AccessDenied rates post-deploy.

**Expanding permissions differs from expanding trust.** Adding an OSS action to a role never requires opening `oidc:sub` to another ServiceAccount. If a new workload needs similar APIs, create a **separate role** unless sharing has clear justification.

### 19.2. Revoking Permissions When a Role Is Abused

- Detach RAM permission policies or narrow explicit resource scopes.
- Remove the compromised ServiceAccount's trust statement, or delete the association safely.
- Consider pausing the Pod/Deployment and tightening NetworkPolicy/egress upon compromise indicators.
- Rotate/delete secrets that Pod could read and account for temporary credentials remaining valid until expiration.
- Inspect ActionTrail STS `AssumeRoleWithOIDC`, OSS access logs, and cluster logs.
- Investigate whether attackers read data, wrote objects, spawned other Pods, or hit node metadata.
- Recover from trusted images/versions and review admission/image provenance.

**Deleting a ServiceAccount or editing trust does not guarantee already-issued STS credentials expire immediately.** Manage token issuance timelines, TTLs, and revocation per STS/RAM docs, and audit activity across the remaining credential lifetime.

### 19.3. Renaming a ServiceAccount or Moving Namespaces

Because `oidc:sub` includes both namespace and SA:

```text
Before: system:serviceaccount:courses:course-oss-reader
After:  system:serviceaccount:course-prod:course-oss-reader
```

These are **two distinct subjects**. During migration:

1. Create the new namespace/SA with role annotation per approved trust.
2. Add trust for the new subject and verify the new environment.
3. Deploy new Pods with active injection, running ALLOW/DENY checks.
4. Shift traffic via Service/Ingress/ALB cleanly.
5. Revoke trust for the old subject, delete old Pods, and audit active credentials.
6. Never take shortcuts with wildcard `system:serviceaccount:*:course-oss-reader` without thorough security review.

## 20. Auditing, Monitoring, and Cost

### 20.1. Observing Three Permission Layers

| Source | What does it observe? | What does it miss? |
|---|---|---|
| **ActionTrail/RAM/STS** | RAM role/policy changes, assume-role API events per logging scope | Does not automatically log every `kubectl get pods` |
| **Kubernetes API audit** | Who created/deleted/modified Kubernetes resources, namespaces, ServiceAccounts, RoleBindings | Does not replace OSS auditing |
| **OSS access logs / SLS** | Get/Put/DeleteObject calls, errors, requester, request time | Does not identify end users inside Spring Boot without correlation logs |
| **ACK console/Events/Add-on logs** | Webhook mutations, cluster state, workload errors | Does not prove every cloud permission policy is right |
| **Application logs** | Business user, action, redacted object key, request ID, latency | Must never contain tokens/AccessKeys/Authorization headers |
| **CloudMonitor/Prometheus** | STS error rates, OSS 403s, retries, credential refresh, startup failures | Does not replace proactive permission testing |

When many Pods share one RAM role, ActionTrail may not easily pinpoint a single Pod unless session names distinguish them. Hence **role per workload** and application correlation IDs aid both forensics and cost tracking.

### 20.2. Essential Metrics

- `STS AssumeRoleWithOIDC` success/failure rates and latency.
- OSS `403 AccessDenied` by role/workload and object prefix (avoid logging sensitive object keys raw in public logs).
- Pods missing OIDC injection in RRSA-enabled namespaces.
- RoleBindings/ClusterRoleBindings granting `cluster-admin` or `secrets/list`.
- Count of namespaces/ServiceAccounts sharing one broad RAM role.
- Expired/invalid OIDC tokens and STS credential refresh failures.
- Changes to OIDC providers/trust policies, RAM role attachments, and ServiceAccount annotations.
- STS quotas/throttling, STS/OSS egress health, and backend readiness during cloud auth outages.

### 20.3. Cost and Operational Considerations

RBAC itself generally carries no standalone fee, yet **ACK cluster/node compute**, OSS requests/traffic, SLS log retention, KMS encryption, STS/API quotas, NAT/VPC egress, and operational effort affect costs.

- Never try to reduce STS calls by caching **raw OIDC tokens indefinitely** or switching to static AccessKeys.
- Optimize STS credential refresh using standard SDKs with proper caching within granted TTLs.
- When using private endpoints, account for network/route/NAT/endpoint charges if any.
- Do not enable full Kubernetes audit payload logging indefinitely without retention/privacy policies; logs contain sensitive data.
- Watch bucket request costs when misconfigured policies trigger heavy 403 retry loops.

**Actual pricing depends on Region, cluster type, and enabled services.** Do not infer RRSA makes "the entire system free" simply because the feature itself lacks a separate line item here.

## 21. Capstone Exercise: Identity Model for an Online Learning Platform

**Scenario:** a company manages an ACK cluster with three namespaces `courses`, `media`, and `billing`. Engineers on the courses team may view and deploy into `courses`; `course-api` Pods only read OSS objects in `courses/private/*`; `media-worker` Pods only write resized images to `media/processed/*`. Operators must monitor incidents across namespaces without permission to alter RAM trust policies. The system must prevent misconfigurations from letting Pods misuse node credentials.

### 21.1. Deliverables

1. Draw two flows: human `RAM → ACK → Kubernetes RBAC` and Pod `SA → OIDC → STS → OSS`.
2. Build a matrix of principals, namespaces, verbs, and cloud APIs, cleanly separating RAM from RBAC.
3. Author a custom RAM policy for operators and assign namespace-level ACK RBAC via console.
4. Create `Role` and `RoleBinding` allowing `course-observer` to read Pods/logs without reading Secrets or Pods in `billing`.
5. Enable RRSA OIDC and install `ack-pod-identity-webhook` per cluster/Region docs.
6. Create RAM role `ack-course-oss-reader-lab` with exact `oidc:sub` trust and `oss:GetObject` limited to one lab bucket prefix.
7. Create the annotated ServiceAccount and Pod, verifying env/volume injection **without printing OIDC tokens**.
8. Use an OSS client to verify allowed GetObject; prove PutObject and out-of-prefix GetObject are denied.
9. Test an untrusted ServiceAccount and record STS DENY.
10. Interpret `kubectl auth can-i` outputs on Kubernetes, emphasizing how they differ from cloud API checks.
11. Analyze the threat when a developer can create Pods referencing a privileged SA: design additional admission/namespace controls.
12. Write a layered 403 troubleshooting runbook covering kubeconfig/RAM, RBAC, OIDC trust, STS network, and OSS policy.
13. Design a rotation/migration plan for ServiceAccounts and incident revocation when a Pod token leaks.
14. Propose monitoring across ActionTrail, Kubernetes audit, OSS access logs, and retention windows.
15. Estimate ACK, OSS/API request, log, and STS/egress costs, and clean up lab resources safely.

### 21.2. Grading Rubric

| Criterion | Passing evidence |
|---|---|
| RAM vs. RBAC separation | Identifies which principals access ACK OpenAPI vs. Kubernetes verbs |
| ServiceAccount scope | Understands `namespace/name` and avoids shared `default` for cloud APIs |
| Exact OIDC trust | Specifies exact `oidc:iss`, `oidc:aud`, `oidc:sub` |
| Least privilege | OSS role reads one prefix only, cannot write/delete |
| Scoped RBAC | Namespaced RoleBinding, Secrets/other namespaces denied |
| Working injection | Fresh Pod receives RRSA env/volumes, tokens unprinted |
| Proper SDK refresh | Uses temporary credentials, zero static AccessKeys |
| Node metadata isolation | Plans reduced worker roles and pod privileges |
| Incident/change readiness | Policy/SA rollback, auditing, and TTL/revocation handling |
| Operational realism | Tests STS/OSS/RBAC failures and evaluates cost impact |

### 21.3. Self-Check Questions

1. **Are a RAM role and a Kubernetes Role the same?** No; a RAM role grants Alibaba Cloud API permissions, while a Kubernetes Role grants Kubernetes API permissions inside a namespace.
2. **Does granting `AliyunCSFullAccess` to a RAM user allow `kubectl delete pods`?** Not by itself; appropriate Kubernetes RBAC is also required.
3. **Does a RoleBinding referencing a ClusterRole apply cluster-wide?** No, a RoleBinding scopes namespaced permissions solely to the binding's namespace.
4. **Does Kubernetes RBAC have explicit deny rules?** No, it only sums allow rules.
5. **Why is `pods/exec` higher risk than `pods/get`?** It allows running commands inside containers, reading environment variables, files, and app data.
6. **Does a ServiceAccount automatically grant OSS read rights?** No; RRSA/STS with matching RAM policies is needed.
7. **What format should `oidc:sub` have?** `system:serviceaccount:<namespace>:<serviceaccount>`.
8. **Which STS API exchanges an OIDC token for temporary credentials?** `AssumeRoleWithOIDC`.
9. **Does a role trust policy allowing assume mean OSS GetObject succeeds?** No; permission policy and bucket/KMS policies are also required.
10. **Can a static AccessKey be placed in a ConfigMap for simplicity?** No; use temporary RRSA credentials, and ConfigMaps are never for secrets.
11. **Can a Pod with an OSS RAM role yet no RoleBinding read Kubernetes Pods?** No, cloud RAM roles grant zero Kubernetes verbs.
12. **Does a newly enabled webhook mutate already-running Pods?** No; create new Pods or perform a planned rolling restart.
13. **Why can `ack-ram-tool rrsa demo` return 403 on an OSS-only role?** Because the demo calls ACK `DescribeClustersForRegion`, not OSS GetObject.
14. **What risk arises if a developer can create Pods in a namespace containing a privileged SA?** They can launch a Pod using that SA; enforce admission, namespace boundaries, and workload permissions.
15. **If STS accepts the token yet OSS returns 403, where is the fault usually?** Permission policy, bucket policy, KMS, or object scope—not necessarily OIDC trust.
16. **Should OIDC tokens be logged to debug expiry?** No; log non-sensitive metadata/expiry and RequestId, never bearer tokens.
17. **Does deleting a ServiceAccount immediately revoke all issued STS credentials?** Not guaranteed; issued credentials remain valid until expiration.
18. **Can CloudTrail/ActionTrail replace Kubernetes auditing?** No; logs are needed at both the cloud API and Kubernetes API layers.
19. **Should a Pod that never calls the Kubernetes API automount the API token?** Usually no; still preserve the RRSA projected OIDC token if the Pod calls cloud APIs.
20. **Can one full-access RAM role be shared across all Pods for operational ease?** No; that destroys isolation, expands blast radius, and complicates auditing.

## 22. Official Alibaba Cloud Documentation

The links below reference official documentation verified against 2026 updates. For ACK Basic/Pro/Serverless/Edge, consult the page matching your exact product and Region; some features differ across variants.

1. [ACK — Authorization overview: RAM and RBAC](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/): two user permission layers, RAM system/custom policies, role mappings, and `cluster-admin` warnings.
2. [ACK — Use RBAC to authorize cluster resources](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles): granting permissions per RAM principal, Administrator/Developer/Restricted User presets, and scopes.
3. [ACK — Custom RBAC roles](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/customize-an-rbac-role): `Role`/`ClusterRole`/`RoleBinding`/`ClusterRoleBinding`, `pods/exec`, and kubectl.
4. [ACK — Best practices for authorization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/best-practices-of-authorization): least privilege and dividing operator/developer/security admin duties.
5. [ACK — Grant cluster and cloud resource access with RAM](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-custom-ram-policy): RAM system policies and custom action/resource scopes.
6. [ACK — Use RRSA for pod-level access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services): cluster RRSA OIDC, role trust, RAM/STS, CLI, token injection, and SDKs.
7. [ACK — ack-pod-identity-webhook](https://www.alibabacloud.com/help/en/ack/product-overview/ack-pod-identity-webhook): namespace labels, ServiceAccount annotations, token expiration, and add-on versions.
8. [ACK — FAQ about authorization management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-authorization-management): kubeconfig/RAM/RBAC errors, console terminal permissions, and CloudSSO roles.
9. [ACK — Configure RBAC for cloud services](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/permissions-for-other-cloud-products-to-access-ack-clusters): service-linked identities and custom Kubernetes permissions.
10. [ACK — Restrict worker RAM role permissions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/restrict-worker-ram-role-permissions): narrowing node permissions to reduce metadata abuse risk.
11. [Alibaba Cloud Credentials for Java](https://www.alibabacloud.com/help/en/sdk/developer-reference/manage-access-credentials): SDK credentials providers and OIDC Role ARN/STS temporary credentials.
12. [RAM — AssumeRoleWithOIDC](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-assumerolewithoidc): issuer/audience/subject conditions, role trust, and retrieving temporary credentials.
13. [OSS — Configure RAM policies for object access](https://www.alibabacloud.com/help/en/oss/user-guide/common-examples-of-ram-policies): GetObject by resource scope/prefix, bucket policies, and STS options.

**Key takeaway:** on ACK, solid permission design answers **who manages cloud resources (RAM), who operates Kubernetes objects (RBAC), and which Pod can assume a RAM role to call cloud services (RRSA/OIDC/STS)**. Separating these three layers, binding exact `namespace/ServiceAccount`, using temporary credentials, and verifying both **ALLOW** and **DENY** tests lets you deploy Spring Boot/OSS securely without scattering AccessKeys across containers.
