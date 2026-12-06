# Workload Identity and Linking Identity to Cloud Services

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practice deploying, updating, monitoring, and troubleshooting workloads according to **desired state** and **safe operations**.

Within the **Identity and Authentication** chapter, this lesson answers: **How does an application running in Kubernetes call cloud services without embedding long-lived access keys into images, ConfigMaps, or Secrets?** The modern approach links a **Pod's workload identity** to an **identity trusted by the cloud provider**, fetching short-lived credentials under the **least privilege** principle and using cloud SDKs to manage credential lifecycles automatically.

After this lesson, you will be able to:

1. Distinguish **Pod/workload identification**, **Kubernetes ServiceAccount**, **in-cluster RBAC**, and **cloud IAM principal/role**.
2. Explain **federated identity** mechanisms based on OIDC/token exchange: `issuer`, `subject`, `audience`, signature, expiration, and trust policies.
3. Understand why a ServiceAccount token issued for the Kubernetes API **does not automatically become** cloud access permission, and why long-lived access keys must not sit inside Pods.
4. Compare common integration architectures at a high level: **GKE Workload Identity Federation for GKE**, **Amazon EKS IAM Roles for Service Accounts (IRSA)**, **Amazon EKS Pod Identity**, and **Azure AKS Microsoft Entra Workload ID**.
5. Design clean boundaries: **one workload → one ServiceAccount → one minimal set of cloud permissions**, scoped by namespace, issuer, subject, and audience.
6. Troubleshoot missing tokens, mismatched federation trust, IAM denies, identity fallback, clock skew, unsupported SDKs, or NetworkPolicy/DNS blocking cloud endpoints.
7. Practice in a lab cluster: create a dedicated ServiceAccount, a Pod requesting a token projection with a test audience, **verify the token is mounted without printing/copying it**, and check RBAC/metadata within permitted scope.
8. Build a GitOps deployment checklist and safe rotation/revocation/migration workflows for production application identities.

> **Warning:** Workload identity does not share one universal set of annotations/flags across every cluster. OIDC issuer names, trust conditions, IAM roles, principals, namespaces, token audiences, and credential injection mechanisms **depend on platform and version**. Cloud examples here use placeholders for analysis and **are not apply-ready manifests**. Never create broad trusts, grant cloud admin, print JWTs/tokens to terminals, commit credentials to Git, or enable node metadata access casually in production.

## 1. The Legacy Problem: Pods Holding Long-Lived Cloud Access Keys

Suppose a Kubernetes worker uploads images to object storage and writes logs to a cloud monitoring service. An unsafe design looks like:

```yaml
# ANTI-PATTERN EXAMPLE: DO NOT USE.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: upload-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: upload-worker
  template:
    metadata:
      labels:
        app: upload-worker
    spec:
      containers:
        - name: worker
          image: example.invalid/worker:demo
          env:
            - name: CLOUD_ACCESS_KEY
              value: "PLACEHOLDER-NEVER-EMBED-REAL-KEY"
```

This merely illustrates an **anti-pattern**; it contains no real key and is insufficient to run an app. When developers embed long-lived keys in images/YAML:

- Leaked source code, image layers, manifests, CI logs, or debug dumps expose the key.
- If a Pod is compromised, the key can still be used **even after the Pod is deleted**.
- Sharing one key across multiple workloads obscures the real principal and hinders targeted revocation.
- Key rotation may force redeploying many applications.
- Kubernetes RBAC cannot limit what a cloud key is allowed to do.
- Broad key permissions expand the blast radius from a single Pod to vast cloud data or services.

A Kubernetes `Secret` is **better than plaintext hardcoding**, yet does not eliminate the **long-lived credential** problem: base64 is not encryption, Secrets can be read by anyone with matching API rights, and a compromised app can still read mounted runtime credentials.

### 1.1. What Does Workload Identity Change?

General concept:

```text
Pod belonging to a defined workload
    ↓ carries a dedicated Kubernetes ServiceAccount
    ↓ receives a short-lived token with bound claims
Identity system / cloud token exchange
    ↓ verifies issuer, signature, audience, subject, trust
    ↓ issues short-lived cloud credentials with scoped permissions
Cloud SDK
    ↓ calls strictly the APIs/resources permitted by IAM
```

Applications no longer store **static cloud access keys** inside images or manifests. Tokens and cloud credentials remain **stealable runtime secrets**; the advantage lies in short lifetimes, identity binding, and centralized cloud policy control/revocation.

### 1.2. Never Confuse "Identity" with "Permissions"

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Authentication** | Who is sending the request? | Token signed by trusted issuer for a specific ServiceAccount |
| **Identity/principal** | Which principal is resolved? | `system:serviceaccount:orders:exporter` |
| **Authorization** | What can this principal do? | Only `PutObject` into an approved backup prefix |
| **Trust policy/federation** | Which issuer/subject/audience does cloud trust? | Only tokens for KSA `orders/exporter` from the right issuer |
| **Cloud IAM policy** | Which cloud resources can issued credentials access? | Read one Secret version; write to one bucket/prefix |
| **Kubernetes RBAC** | Which Kubernetes APIs can the ServiceAccount call? | `get` one ConfigMap in its namespace |

An authenticated Pod **is not automatically allowed** to delete an entire bucket. A ServiceAccount with RBAC to read a ConfigMap **does not automatically have** Cloud Storage/S3 permissions. Conversely, a workload with strong cloud permissions **does not necessarily** have `list pods` on the Kubernetes API.

## 2. Four Layers to Keep Distinct

### 2.1. Kubernetes ServiceAccount (KSA)

`ServiceAccount` is the **namespaced** identity a Pod uses with the Kubernetes control plane and can also serve as the identity source for federation.

Example:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: export-worker
  namespace: orders
```

A Pod references it:

```yaml
spec:
  serviceAccountName: export-worker
```

A KSA has a stable namespace/name identity within the cluster:

```text
system:serviceaccount:orders:export-worker
```

This is the **standard subject** inside Kubernetes ServiceAccount tokens. Namespace and name must stay exact when writing federated trusts. Never treat identically named ServiceAccounts across two namespaces as one identity:

```text
system:serviceaccount:orders:export-worker
system:serviceaccount:payments:export-worker
```

These two subjects are **completely different**.

### 2.2. Kubernetes RBAC

`Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding` govern permissions on the **Kubernetes API**, e.g.:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-status-config
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["export-status"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: export-worker-status
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: export-worker
    namespace: orders
roleRef:
  kind: Role
  name: read-status-config
  apiGroup: rbac.authorization.k8s.io
```

**Illustration only**: the related ServiceAccount/namespace/ConfigMap may not exist. This Role permits one very specific Kubernetes API action; it grants zero cloud permissions. An app calling only cloud services might need **zero** Kubernetes API RoleBindings.

### 2.3. Cloud Identity / IAM

A cloud principal can be an IAM role, cloud service account, managed identity, or similar linked principal. Cloud IAM policies determine which real cloud APIs/resources are allowed.

Example business requirement:

```text
Workload: orders/export-worker
Cloud task: write reports strictly to an approved object storage area
Allowed: write objects with prefix orders-export/
Denied: read/write other buckets, delete bucket, IAM admin, key creation
```

Exact permission names depend on the provider. Never grant `*` or owner/admin roles just to "test if it works." If an application gets 403, inspect existing policies before elevating privileges.

### 2.4. Federation Trust

The cloud must have a mechanism to **trust proof** of which workload a Pod belongs to. With OIDC federation, the token recipient verifies:

- Which **issuer** minted the token.
- Whether the signature checks out against the issuer's valid keyset.
- Whether the token is unexpired.
- Whether `aud` matches the expected audience/token-exchange endpoint.
- Whether `sub` matches an allowed ServiceAccount namespace/name.
- Additional conditions such as cluster, account, tenant, project, service account annotations/labels, or associations.

**Federation trust and cloud IAM policy are two separate layers**: trust determines **who can assume the cloud identity**; IAM determines **what that identity can do once assumed**. Both must be tightly scoped.

## 3. OIDC and ServiceAccount Tokens: Issuer, Subject, Audience, Expiration

In OIDC/JWT token form, key claims typically include:

| Claim | Meaning | What to Verify |
| --- | --- | --- |
| `iss` | Issuer — token minting authority | Matches registered/trusted issuer in cloud |
| `sub` | Subject — identity represented by token | Exact `system:serviceaccount:<namespace>:<name>` |
| `aud` | Audience — intended token recipient | Matches token-exchange audience; prevents token misuse |
| `exp` | Expiration — expiry timestamp | Token valid; SDK refreshes before/at expiration |
| `iat` | Issued at | Clocks show no abnormal skew |
| `nbf` | Not before, if present | Token not used prior to valid window |
| Kubernetes-specific claims | Binding to namespace, Pod/Node/ServiceAccount per token type | Token contract and verifier must be validated |

Illustrative JSON **showing claim structure only**, not a signed token:

```json
{
  "iss": "https://issuer.example.invalid/cluster-id",
  "sub": "system:serviceaccount:orders:export-worker",
  "aud": ["cloud-sts-audience.example"],
  "exp": 1893456000,
  "iat": 1893452400
}
```

**Never treat this JSON as a credential.** Real JWTs have signatures, headers/`kid`, varying claims, and sensitive raw token strings. Never put real JWTs in Markdown, tickets, shell history, logs, or online decoding tools.

### 3.1. Issuer Defines the Trust Scope

Kubernetes API servers can sign ServiceAccount tokens; OIDC discovery/JWKS can let external verifiers validate tokens when properly configured.

```text
Cluster A issuer: https://issuer.example.invalid/cluster-A
Cluster B issuer: https://issuer.example.invalid/cluster-B

Same namespace/name on both clusters:
  sub = system:serviceaccount:orders:export-worker

Yet different iss → the two workloads must NOT be treated as identical.
```

Cloud federation must bind a **specific issuer**, not just the subject. If multiple clusters share overly broad trust/identities, a compromised KSA on a non-production cluster could abuse production cloud permissions.

Note: not every Kubernetes cluster hosts a public OIDC discovery endpoint or one accepted by cloud providers. Self-managed clusters require configuring ServiceAccount issuers, signing keys, discovery/key availability, and platform trust; **never expose an internet-public OIDC issuer just to run a demo**.

### 3.2. Subject Must Be Narrow Enough

A safe trust policy typically constrains:

```text
iss = issuer of the specific cluster
aud = required token-exchange audience
sub = system:serviceaccount:orders:export-worker
```

Risky patterns:

```text
sub = system:serviceaccount:*:*      # overly broad conceptually
sub = system:serviceaccount:orders:* # allows every SA in namespace
```

Not all providers share the same wildcard syntax or trust representation; the lines above **illustrate scope only**, not valid IAM syntax. Use exact matches unless a cross-workload security model has been explicitly approved.

### 3.3. Audience Prevents Tokens from Reaching the Wrong Recipient

One Pod may require:

1. A token to call the **Kubernetes API server**.
2. A token to exchange credentials via a **cloud STS/token endpoint**.
3. A token to call an internal **identity-aware service**.

These tokens can carry **different audiences**. A token meant for one audience is not automatically accepted by a verifier expecting another.

```yaml
# SNIPPET of a projected volume for a lab-specific audience.
volumes:
  - name: workload-identity
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "lab.example.internal"
            expirationSeconds: 3600
```

`lab.example.internal` is **not** an AWS/Azure/GCP audience; it serves only to observe token projection in the lab and cannot exchange cloud credentials. For real cloud providers, audiences must match the provider/SDK contract.

### 3.4. TokenRequest and Projected ServiceAccount Tokens

Kubernetes supports the **TokenRequest API**, issuing tokens with custom lifetime/audience that can be bound to a Pod via token projection. When kubelet mounts a `projected.serviceAccountToken` into a Pod, the token is issued and refreshed throughout the Pod's lifecycle.

Differences from the legacy model:

- No need to create a **non-expiring** Secret containing a ServiceAccount token for apps to use.
- Tokens are intended to be **short-lived** and rotated dynamically while running.
- When the Pod/ServiceAccount is deleted or the bound object becomes invalid, the token can be invalidated by matching verification logic.
- Apps/SDKs must **re-read the token file** or use refresh-capable credential providers rather than caching the initial token forever.
- Cloud credentials obtained from exchanging the token have their own lifetime, separate from the KSA token's lifetime.

**Never claim a token is revoked instantaneously across all recipients** when a Pod is deleted: live TokenReview checks differ from offline signature/OIDC verifiers, caches, and already-minted cloud STS credentials. Revocation windows must be evaluated per trust/exchange implementation and TTL.

### 3.5. Projected Tokens Are Not "Safe to Read"

Any process in the Pod with file read access can use the token. If the Pod is compromised, an attacker can grab the token and exchange credentials while valid, or reuse issued cloud credentials.

Thus workload identity **shortens lifetimes and shrinks blast radius** when properly configured; it **does not eliminate** the need for Pod hardening, image provenance, runtime security, filesystem permissions, egress controls, admission policies, and auditing.

## 4. Common Federation Flow: Pod → OIDC Token → Cloud Credentials

```mermaid
sequenceDiagram
    participant App as App / Cloud SDK
    participant Pod as Pod KSA orders/export-worker
    participant Kube as Kubernetes API server / kubelet
    participant STS as Cloud token exchange / STS
    participant IAM as Cloud IAM / trust policy
    participant API as Cloud storage / API
    Kube->>Pod: Projected token with iss/sub/aud/exp
    App->>Pod: Read token per provider credential chain
    App->>STS: Request workload identity exchange/assume
    STS->>IAM: Verify issuer, signature, audience, subject, trust
    IAM-->>STS: Valid trust + role/principal scope
    STS-->>App: Short-lived cloud credentials
    App->>API: Request with cloud credentials
    API->>IAM: Check permissions on resource/action
    IAM-->>API: Allow or Deny
    API-->>App: Response
```

**This diagram is a conceptual model for OIDC federation, not an exact trace of every cloud provider's internal steps.** Notably, **EKS Pod Identity** uses associations and Pod Identity Agent/EKS Auth instead of the direct IRSA sequence above. GKE uses metadata server/WIF mechanisms, Azure uses Entra federation/SDKs—each system has its own credential delivery path.

### 4.1. Understanding the Steps

1. **Kubernetes workload identity:** the Pod runs under a purposefully chosen ServiceAccount.
2. **Identity proof:** a projected token or platform credential provider supplies proof of workload identity.
3. **Trust linkage:** the cloud is configured to trust the corresponding issuer/subject/audience or association.
4. **Short-lived privilege issuance:** the workload exchanges into a cloud identity or receives scoped credentials.
5. **Calling cloud APIs:** the SDK signs/authenticates requests.
6. **Authorization:** the cloud service checks IAM for the exact resource/action and conditions.
7. **Refresh:** as tokens/credentials near expiry, the app relies on the SDK/agent to refresh; bugs here often surface hours later rather than at deploy time.

### 4.2. Two Failure Branches to Distinguish

**Federation/authentication failures:**

```text
No projected token
Invalid token audience
Issuer not trusted
Subject mismatch
Expired token / invalid signature
STS endpoint unreachable
```

The app never receives valid cloud credentials or fails authentication.

**Cloud API authorization failures:**

```text
Workload successfully exchanges credentials
SDK calls object storage
Object storage returns AccessDenied / Forbidden
```

Trust/token exchange worked, yet **IAM policy** forbids that specific action/resource. **Never widen trust to additional ServiceAccounts** to fix an IAM deny; inspect IAM policies, conditions, and cloud resources.

### 4.3. Why Not Use KSA Tokens Directly as Cloud API Tokens?

Not all cloud APIs can or are designed to verify Kubernetes tokens directly. Most services require credentials issued by the **cloud provider** or requests signed under its own IAM system.

For example:

```text
KSA token (OIDC assertion) --verified by STS-->
Cloud temporary credentials --accepted by cloud API-->
S3 / Cloud Storage / Key Vault / cloud service API
```

Depending on provider, service-account impersonation or managed identities may be involved, yet never confuse Kubernetes API credentials with cloud resource credentials.

## 5. Four Widely Used Integration Approaches

The names below refer to **provider-ecosystem mechanisms**, not a universal Kubernetes ServiceAccount annotation standard. Feature enablement, configuration permissions, SDK/controller versions, and exact semantics must follow the provider docs for **your exact target environment**.

| Platform / Mechanism | Source Workload Identity | Cloud Identity / Credentials | Characteristic Integration Points |
| --- | --- | --- | --- |
| **GKE Workload Identity Federation for GKE** | KSA/namespace and workload principal on GKE cluster/pool | Direct IAM grants to principal or impersonation of a Google service account | GKE metadata server/WIF, IAM bindings, and annotation when using impersonation |
| **Amazon EKS IRSA** | KSA token carrying EKS cluster OIDC issuer | IAM role credentials via `AssumeRoleWithWebIdentity` | OIDC provider/IAM trust, KSA role ARN annotation, cloud SDK |
| **Amazon EKS Pod Identity** | KSA namespace/name via association to an IAM role | Temporary IAM credentials via agent/EKS Auth | Pod Identity association, Pod Identity Agent, and credential provider chain |
| **AKS Microsoft Entra Workload ID** | KSA projected token, OIDC issuer, and subject | Token via Microsoft Entra federated identity credential for app/managed identity | KSA client ID annotation, Pod label/injection webhook, SDK |

### 5.1. GKE Workload Identity Federation for GKE

Conceptually, a GKE KSA maps to a principal within a platform-managed **workload identity pool**. Apps use **Application Default Credentials (ADC)** and Google client libraries with the corresponding credential flow; never place service-account JSON keys in Pods.

Two common permission models:

1. **Direct IAM grants** to the principal representing the KSA/workload per Google IAM/WIF for GKE syntax and target API support.
2. **Linking the KSA to a Google IAM service account** with appropriate impersonation rights when required by APIs/policies or architecture.

Common KSA annotation example for the impersonation model:

```yaml
# CONDITIONAL ILLUSTRATION; do not apply without IAM/workload pool setup.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-writer
  namespace: reporting
  annotations:
    iam.gke.io/gcp-service-account: "REPORTING_GSA@PROJECT_ID.iam.gserviceaccount.com"
```

This alone **is not enough** for the app to read/write Cloud Storage. The GKE workload identity feature must be enabled on the cluster/node pool, IAM bindings/principals must be exact, metadata server must be active, service account permissions must exist, and the SDK must support ADC. An annotation never auto-grants `roles/storage.admin`, creates a Google service account, or replaces IAM policy.

**Note:** GKE WIF for GKE also supports **direct principal access** without necessarily requiring the impersonation annotation above. Never describe all of GKE as "KSAs must always map to a GSA."

### 5.2. EKS IAM Roles for Service Accounts (IRSA)

IRSA associates a KSA with an IAM role via an annotation. In this model, Pods receive matching tokens and the AWS SDK/STS calls **AssumeRoleWithWebIdentity** when IAM trust conditions match.

```yaml
# CONDITIONAL ILLUSTRATION; ARN must point to a real platform-approved role.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: export-worker
  namespace: orders
  annotations:
    eks.amazonaws.com/role-arn: "arn:aws:iam::ACCOUNT_ID:role/ORDERS_EXPORT_ROLE"
```

The IAM role **trust policy** must constrain the exact EKS cluster's OIDC provider/issuer and `sub`/`aud` conditions per IRSA rules. A common audience is `sts.amazonaws.com`; verify your actual cluster and IAM role config. With IRSA, the AWS IAM OIDC provider and SDK must also be aligned; having only the annotation without trust/policy/SDK will fail.

**Do not conflate IRSA with EKS Pod Identity:** both supply temporary AWS credentials to Pods, yet they **differ in identity linkage and credential delivery paths**. Do not force both mechanisms onto the same workload without a platform-verified design.

### 5.3. Amazon EKS Pod Identity

EKS Pod Identity links a **ServiceAccount in an EKS cluster** to an IAM role via a platform-managed **Pod Identity association**. A node-level Pod Identity Agent and the EKS Auth service coordinate issuing credentials, typically consumed by the AWS SDK via its credential provider chain.

Conceptual diagram:

```text
KSA namespace/name in EKS cluster
      |
      +-- Pod Identity association --> permitted IAM role
      |
      +-- Pod Identity Agent/EKS Auth --> temporary AWS credentials
                                           |
                                           +--> AWS SDK --> AWS API
```

Key characteristics:

- Do not assume an IRSA-style `eks.amazonaws.com/role-arn` annotation configures a Pod Identity association.
- Requires compatible agent/nodes, exact namespace/name/cluster association, and IAM trust for the appropriate Pod Identity service principal/mechanism.
- The SDK must support the platform-supplied credential provider; exact env/container credential endpoint configuration depends on platform injection.
- Never hardcode agent endpoints/URLs from public docs across arbitrary clusters.
- Verify which identity the SDK **actually selects** to avoid falling back silently to node instance profiles or static env credentials.

EKS Pod Identity can be an excellent fit in supported EKS environments; choosing between IRSA and Pod Identity should reflect **feature support, IAM governance, SDK compatibility, node/network setup, and platform standards**.

### 5.4. AKS Microsoft Entra Workload ID

On AKS, the common model uses an OIDC issuer linked to a **federated identity credential** on a Microsoft Entra application or user-assigned managed identity.

The KSA typically carries a client ID annotation, and Pods may require a label for the workload identity webhook:

```yaml
# ILLUSTRATION; use only when AKS Workload Identity is configured.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: reporting
  annotations:
    azure.workload.identity/client-id: "00000000-0000-0000-0000-000000000000"
---
apiVersion: v1
kind: Pod
metadata:
  name: report-reader-demo
  namespace: reporting
  labels:
    azure.workload.identity/use: "true"
spec:
  serviceAccountName: report-reader
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

The **all-zero GUID** is strictly a placeholder, not a usable client ID. Real environments require:

- Properly configured AKS OIDC issuer/workload identity integration.
- A federated identity credential with matching **issuer, subject, and audience**.
- A matching client/application/managed identity.
- Minimal Azure RBAC/access policies on target resources (e.g., Key Vault/Storage).
- Webhook/pod label/SDK environment injection operating per the running version's documentation.

A KSA annotation **does not automatically grant Key Vault permissions**. If the SDK obtains an Entra token yet Key Vault returns 403, inspect resource-level authorization rather than altering audience/issuer randomly.

### 5.5. On-Prem/Self-Managed Clusters and Other Clouds

Workload identity is not limited to managed Kubernetes, yet self-managed clusters require engineering:

- An OIDC issuer and JWKS/public keys verifiable by the cloud verifier as required.
- Signing key rotation and availability.
- Trust relationships across cluster identity, namespace/service account, and cloud account/project.
- Audiences, token TTLs, Pod-bound tokens, and SDK refresh.
- Private networking/DNS/TLS to STS/token endpoints.
- Tenant isolation and trust-management governance.

Never assume a `kubeadm` cluster can immediately "federate to any cloud." Issuer/identity provider endpoints, OIDC discovery, and trust policies must be **deployed and verified independently**.

## 6. Comparing Tokens, Credentials, and Configuration Objects

| Component | Issued / Managed By | Purpose | Store Long-Term in Git/Secret? |
| --- | --- | --- | --- |
| Kubernetes ServiceAccount object | Kubernetes/user per RBAC | Identifies workload in a namespace | YAML metadata can live in GitOps; **contains no real token** |
| Projected ServiceAccount token | Kubernetes TokenRequest/kubelet | Identity proof via `iss/sub/aud/exp` | **No**; runtime only, short TTL |
| Cloud federated trust/association | Cloud IAM + platform | Binds issuer/subject/audience or KSA association | Configuration-as-code with review; **contains no secrets** |
| Cloud role/principal IAM policy | Cloud IAM | Constrains actions/resources/conditions | Managed as controlled policy |
| Temporary cloud credentials | Cloud STS/identity service | Used by SDK to call cloud APIs | **No**; must refresh and avoid logs |
| Long-lived cloud access key | Cloud IAM (if used) | Static credential without token exchange | **Avoid inside Pods** when workload identity exists |
| Application-specific Secret | Secret manager/Kubernetes | App data not replaceable by federation | Mount only when needed; govern rotation/encryption/RBAC |

### 6.1. KSA Tokens Can Target Distinct Audiences

Never reuse a token meant for the Kubernetes API to exchange cloud credentials when trust expects another audience. Properly configured SDKs/cloud webhooks can inject separate projected tokens:

```text
Pod
├── projected KSA token for Kubernetes API audience, if genuinely needed
└── projected OIDC assertion for cloud STS audience, if integration requires
```

Exact mount paths, environment variable names, and audiences **are not standardized identically** across AWS, GCP, and Azure. Some providers use metadata servers/agents rather than having SDKs read projected token files directly in the same pattern.

### 6.2. TTL Does Not Equal Permission Scope

A 10-minute token linked to an IAM administrator role remains very dangerous. A 1-hour token limited to reading a single restricted object-storage prefix has a much smaller blast radius in many scenarios.

Secure design requires all of:

- **Identity narrowing**: exact namespace/KSA/cluster/workload.
- **Credential lifetime**: short and rotatable.
- **Permission narrowing**: strictly needed resources/actions/conditions.
- **Trust isolation**: tight issuer/audience/trust rules.
- **Runtime hardening**: Pods, nodes, metadata, logs, network.
- **Observability**: cloud audit logs, Kubernetes audit logs, access alerts.

Never treat TTL alone as the measure of security.

## 7. Designing Identity Linkage with Least Privilege

### 7.1. Each Workload Needs a Dedicated ServiceAccount

Target architecture:

```text
Namespace reporting:
  report-reader Pod  --> KSA report-reader  --> Cloud read-only role
  report-writer Pod  --> KSA report-writer  --> Cloud limited-write role

Namespace payments:
  payment-worker Pod --> KSA payment-worker --> Cloud payments-specific role
```

**Never reuse KSA `default` across all Deployments** and bind it to a broad cloud role. In shared namespaces, a KSA carrying cloud IAM privileges creates an escalation path if any team can launch Pods under that KSA.

### 7.2. Pod Creation Permission Is a Sensitive Control Point

In standard Kubernetes RBAC, a ServiceAccount lacks a built-in default rule saying "user X may only launch Pods with KSA Y" across all clusters. Anyone permitted to create Pods in a namespace can set:

```yaml
spec:
  serviceAccountName: privileged-workload-account
```

Without an admission policy stopping it, the new Pod adopts that ServiceAccount's identity. Therefore:

1. Restrict **create/update rights on Pods and controller PodTemplates** in namespaces holding KSAs with cloud privileges.
2. Use admission policies/platform guardrails governing which workloads may use which ServiceAccounts when required by threat models.
3. Consider **separating namespaces** along trust boundaries rather than only separating ServiceAccount names.
4. Never treat namespaces alone as a complete security boundary; also evaluate RBAC, Secrets, Pod Security, NetworkPolicy, nodes, and IAM.

Even a razor-thin cloud IAM role can be abused if an unauthorized person can **deploy arbitrary code running under the federated KSA**.

### 7.3. Avoid Careless Subject Wildcards

Trust conditions like "any KSA in namespace `reporting`" widen blast radius: any test Deployment in that namespace inherits reporting permissions. Prefer **exact subject matches** and govern edits to ServiceAccount annotations/PodTemplates.

In multi-cluster setups, bind **issuer/cluster** explicitly too; two clusters sharing a namespace/SA name should not be treated as one workload by the cloud unless deliberately designed to share.

### 7.4. Cloud Role Policies Must Constrain Resources and Actions

Example IAM intent:

```text
Identity: orders/export-worker
Allow: write to bucket reports-prod under prefix orders/yyyy-mm-dd/
Deny: read customer-data buckets, delete bucket, IAM admin,
      access unrelated secrets
Conditions: right account/project, encryption required if policy mandates
```

No single JSON IAM policy runs unmodified across all clouds because syntax and action names differ. Instead, review both layers:

- **Federation trust:** which exact KSA can assume the role?
- **Resource policy/IAM:** which actions and resources can that role touch?

### 7.5. Separate Cloud Accounts/Projects per Environment

Strongly prefer separating:

```text
orders-dev/exporter     --> dev cloud role
orders-staging/exporter --> staging cloud role
orders-prod/exporter    --> prod cloud role
```

Never let test and production clusters share a single production IAM role just because namespace/service account names match.

### 7.6. Restrict Who Can Create Identity Linkages

Anyone able to modify cloud IAM trusts or create Pod Identity associations controls **which workloads receive cloud credentials**. That is a security privilege grant, not routine metadata editing.

Governance requires:

- Code review and approval from platform/security/cloud IAM owners.
- Documented purpose and expiration/review cycle for grants.
- Auditing changes to trusts, IAM bindings, and Kubernetes ServiceAccounts.
- Drift detection across both cloud and Kubernetes, not just YAML files.
- Revocation workflows when workloads retire, namespaces change owners, or clusters decommission.

## 8. Mixed Identity Risks Inside the Same Pod

### 8.1. Default ServiceAccount and Auto-Mounted Kubernetes API Tokens

Pods normally receive a Kubernetes API ServiceAccount token per cluster/Pod config. Yet an application using only a cloud SDK may have no need for a Kubernetes API token.

```yaml
spec:
  serviceAccountName: cloud-only-worker
  automountServiceAccountToken: false
```

`automountServiceAccountToken: false` **disables default automatic token mounting**, preventing unneeded Kubernetes API credentials inside the Pod. It does not forbid an **explicitly declared `projected.serviceAccountToken` volume**; the upcoming lab uses that exact pattern to inspect a custom audience.

With some cloud integrations, webhooks/agents expect specific token projection/injection behavior. Never blindly roll out `automountServiceAccountToken: false` to production if it breaks provider flows; test against platform documentation while minimizing Kubernetes API access wherever feasible.

### 8.2. Identity Fallback Can Hide Broken Configurations During Shallow Tests

Cloud SDKs typically follow a **credential provider chain**, checking environment variables, profile files, projected tokens, metadata endpoints, workload identity agents, and other sources in a specific order.

Hazard:

```text
Pod is configured for Workload Identity
    ↓ yet SDK finds CLOUD_ACCESS_KEY env var first
SDK uses the old static key, ignoring the new identity
    ↓ API call still succeeds
Operators mistakenly believe federation is working
```

To prove migration cleanly:

- Remove legacy static cloud credentials in controlled phases.
- Verify the **actual identity/principal** observed by the cloud via audit logs or read-only caller-identity endpoints—without printing tokens.
- Monitor credential assume/exchange events and cloud API calls.
- Run negative tests against disallowed resources.
- Check node instance-profile/metadata-server fallbacks and metadata isolation policies.

### 8.3. Node Identity Does Not Replace Workload Identity

VMs/nodes typically hold an instance profile/managed identity for infrastructure tasks (CNI, kubelet, CSI, image pulls). If every Pod on a node can tap into the node's identity, a compromised container gains a much larger blast radius than intended.

Separation:

```text
Node identity: manages node infrastructure resources.
Workload identity: accesses cloud APIs for one specific application.
```

Control metadata access, `hostNetwork`, egress policies, cloud identity agents, and SDK provider chains per platform guidance. **Workload identity does not automatically block Pods from reaching node metadata if network/runtime allows it.**

### 8.4. Token Files and Projected Volumes Are Sensitive Secrets

Operations never to run:

```bash
# THESE COMMANDS ARE ANTI-PATTERNS; DO NOT RUN:
cat /var/run/secrets/.../token
echo "$CLOUD_SESSION_TOKEN"
kubectl exec POD -- cat /var/run/secrets/.../token
```

Why:

- Tokens enter terminal scrollback, CI logs, support tickets, monitoring, shell history, and recordings.
- Anyone seeing an unexpired token can attempt credential exchanges.
- Even though JWT payloads are base64-readable, **that is no excuse to publish tokens**.
- Short-lived cloud credentials still carry full IAM permissions during their lifetime.

In labs, verify strictly that the token file **exists and is non-empty**; never print its contents.

## 9. Safe Lab: Dedicated ServiceAccount and Projected Token with a Test Audience

This lab demonstrates **Kubernetes Pod identity mechanics** **without needing** an AWS/GCP/Azure account, without creating IAM roles or trusts, without downloading tokens to your workstation, and without calling cloud services.

### 9.1. What Will Be Proven

After this lab, you will confirm:

1. A Pod has an **explicitly specified** ServiceAccount.
2. Kubernetes issues a token via `projected.serviceAccountToken` with the declared audience and lifetime.
3. `automountServiceAccountToken: false` prevents auto-mounting the default API token yet **does not block** explicit projection needed by the Pod.
4. Token projection can be verified **without printing secrets**.
5. A projected token with a test audience **does not** confer cloud permissions without federated trust.

This lab **does not** prove the token works with a provider STS, matches cloud claims, or grants IAM permissions. Those require a cloud environment, platform rights, and separate approvals.

### 9.2. Prerequisites Before Creating Resources

- Permission to create a namespace or an assigned dedicated namespace, ServiceAccount, and Pod.
- Kubernetes cluster supporting ServiceAccount TokenRequest/projected token volumes as configured.
- Linux nodes able to run `busybox:1.36` or a platform-approved substitute image.
- No Cloud IAM role, ClusterRole, Secret, or public LoadBalancer needed.
- No sensitive data, `hostPath`, privileged mode, `hostNetwork`, or Kubernetes API access inside the container.

Inspect cluster context:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespace workload-identity-lab
```

**Create the namespace only if it has no other owner and you are authorized**:

```bash
kubectl create namespace workload-identity-lab
```

If the namespace is already used by another team, choose a unique name and update **every** `metadata.namespace` field and command below consistently. Never reuse a namespace holding live cloud permissions for experiments.

### 9.3. Create a Lab-Only ServiceAccount

Create `wi-lab-serviceaccount.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: wi-demo
  namespace: workload-identity-lab
  labels:
    app.kubernetes.io/name: wi-demo
automountServiceAccountToken: false
```

**Do not attach cloud provider annotations** to the lab KSA: this example holds no cloud rights and needs none.

Apply manifest:

```bash
kubectl apply --dry-run=server -f wi-lab-serviceaccount.yaml
kubectl apply -f wi-lab-serviceaccount.yaml

kubectl get serviceaccount wi-demo \
  -n workload-identity-lab -o yaml
```

Observe the ServiceAccount's `metadata.namespace` and `automountServiceAccountToken: false`. Setting `false` on the ServiceAccount applies whenever Pods omit overrides. In the next step, the Pod also sets `false` explicitly to minimize reliance on defaults.

This KSA **has no RoleBindings**. Since we are only verifying projection, we do not need Kubernetes API permissions. **Never create a high-privilege ClusterRoleBinding "just to make tokens work."**

### 9.4. Create a Pod Requesting a Specialized Audience

Create `wi-lab-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: wi-demo-pod
  namespace: workload-identity-lab
  labels:
    app.kubernetes.io/name: wi-demo
spec:
  serviceAccountName: wi-demo
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          test -s /var/run/identity/token
          echo "Projected token present (value intentionally hidden)"
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: identity-assertion
          mountPath: /var/run/identity
          readOnly: true
  volumes:
    - name: identity-assertion
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: token
              audience: "wi-lab.example.invalid"
              expirationSeconds: 3600
```

Design decisions explained:

- `serviceAccountName: wi-demo` sets the Pod's KSA rather than `default`.
- `automountServiceAccountToken: false` disables auto-mounting the default Kubernetes API token.
- `projected.serviceAccountToken` **explicitly** requests a token for audience `wi-lab.example.invalid` with a requested 3600-second lifetime.
- `wi-lab.example.invalid` is an example audience—**not** an AWS/Azure/GCP endpoint or cloud role.
- `defaultMode: 0440` and `fsGroup: 10001` allow the non-root process to read the token file via group ownership in the lab setup; actual mount permission enforcement depends on kubelet/runtime and Pod Security policies.
- The container never prints the token file's contents; it verifies only that the file is **non-empty**.
- The Pod requires no network egress, Kubernetes RBAC, privileged mode, or root processes for this test.

**Pod Security note:** some clusters enforce admission/security policies requiring image digests, read-only filesystems, or disallowing public images. Use an approved image or stop per policy; **never disable admission policies just to test tokens**.

Apply:

```bash
kubectl apply --dry-run=server -f wi-lab-pod.yaml
kubectl apply -f wi-lab-pod.yaml

kubectl get pod wi-demo-pod -n workload-identity-lab -o wide
kubectl describe pod wi-demo-pod -n workload-identity-lab
kubectl wait --for=condition=Ready pod/wi-demo-pod \
  -n workload-identity-lab --timeout=180s
```

If the Pod does not run, read Events. Failures may involve image pull, Pod Security admission, namespace quotas, projected token support, missing ServiceAccount, `fsGroup` permissions, or kubelet TokenRequest; **never conclude cloud federation is broken**, as the lab has not touched any cloud.

### 9.5. Verify Projection Without Leaking JWTs

```bash
kubectl logs wi-demo-pod -n workload-identity-lab
```

Expected output:

```text
Projected token present (value intentionally hidden)
```

Verify from inside the Pod:

```bash
kubectl exec -n workload-identity-lab wi-demo-pod -- \
  sh -c 'test -s /var/run/identity/token && echo "token file is nonempty"'

kubectl exec -n workload-identity-lab wi-demo-pod -- \
  sh -c 'test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token && echo "default API token auto-mount absent"'
```

**Never run `cat /var/run/identity/token` or copy the token via `kubectl cp`**. These commands print status messages only. If output differs due to platform webhooks/admission injecting extra tokens, inspect actual policies/injections rather than assuming all platforms mount identically.

Inspect public Pod metadata:

```bash
kubectl get pod wi-demo-pod -n workload-identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

kubectl get pod wi-demo-pod -n workload-identity-lab \
  -o yaml
```

The Pod manifest documents the **mount path and audience** without exposing the JWT value. The `audience` field in YAML is an important federation attribute, not an automatic cloud permission.

### 9.6. Exercise: Changing Audience via a New Pod

**Analysis, applying not required:** if `audience` changes from:

```yaml
audience: "wi-lab.example.invalid"
```

to:

```yaml
audience: "another-service.example.invalid"
```

then a verifier accepting only the first audience must **reject tokens carrying the second audience**. `iss`/`sub` still represent the same cluster/KSA, yet `aud` has changed.

This illustrates **recipient binding**, not proof of a live verifying provider. To test real cloud audiences, use approved IAM/federation tooling and inspect **token-exchange results** rather than sending test tokens to external Internet services.

### 9.7. Paper Exercise: Designing a Trust Policy

Suppose the platform intends to link the lab KSA to a cloud identity allowed to read exactly **one** object:

| Condition | Sample Value | Meaning |
| --- | --- | --- |
| Cluster issuer | `https://issuer.example.invalid/lab-cluster` | Token must be issued by this exact cluster issuer |
| Subject | `system:serviceaccount:workload-identity-lab:wi-demo` | Strictly this ServiceAccount |
| Audience | `wi-lab.example.invalid` | Token valid only for the sample verifier |
| Cloud principal | `read-only-lab-principal` | Cloud identity (not created here) |
| IAM action | `read one test object` | Narrow scope instead of owner/admin |
| Cloud resource | `test-object` | No production data access |

No real cloud provider is configured in this lab. The goal is understanding **all prerequisites** before the platform creates trust and picks provider-specific audiences.

### 9.8. Safe Lab Cleanup

```bash
kubectl delete -f wi-lab-pod.yaml
kubectl delete -f wi-lab-serviceaccount.yaml

# Delete namespace ONLY if you created it yourself and it holds no other data.
kubectl delete namespace workload-identity-lab
```

Because the lab created no cloud IAM roles/trusts/Secrets, there are no cloud credentials to delete. **Never delete any production ServiceAccounts sharing the same name in other namespaces** or delete shared namespaces.

### 9.9. What the Lab Did Not Prove

| Observation | Valid Conclusion | Invalid Conclusion |
| --- | --- | --- |
| KSA `wi-demo` exists | Kubernetes holds a namespaced workload identity | A cloud role exists |
| Pod runs with `wi-demo` | Pod references the right KSA | Pod holds cloud permissions |
| Token file is mounted | TokenRequest/projection works in lab | Cloud STS accepts the token |
| Audience is declared | Pod requests token for specific recipient | Audience is the right cloud value |
| Auto-mounted API token absent | Pod lacks default API token path | No other runtime credentials were injected |
| No RoleBindings exist | No RBAC added by lab | No platform-level Kubernetes permissions exist |
| Pod is deleted | Token projection is gone from old Pod | All issued cloud credentials revoked instantly |

## 10. From Lab to Real Cloud: Preparing Without Leaking Credentials

This is a **high-level runbook** requiring coordination with platform/cloud IAM owners. Never apply one provider's commands/annotations to another provider.

### Step 1 — Define Use Case and Data Scope

Example:

```text
App: orders/export-worker
Namespace: orders-prod
Cloud API: object storage
Action: write strictly to one prefix in an approved bucket
Data: classified report files
SLO: run every 5 minutes, safe retries, no lost transactions
```

If an app calls only in-cluster Services, it likely **needs no cloud identity**. Never create IAM roles "just in case."

### Step 2 — Choose Dedicated ServiceAccount and Owning Namespace

Keep the KSA independent:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: export-worker
  namespace: orders-prod
```

In real clusters, follow corporate ownership and naming conventions. Audit which actors can create Pods under that ServiceAccount; in multi-tenant namespaces, enforce admission restrictions and permission isolation.

### Step 3 — Verify Supported Identity Provider Mechanism

The platform team must confirm:

- Does the cluster use EKS IRSA, EKS Pod Identity, GKE WIF, AKS Entra Workload ID, or another mechanism?
- Are OIDC issuers/trusts or identity associations properly provisioned?
- Are webhooks/agents/metadata servers and matching SDK versions in place?
- What are the provider-documented audience/subject/namespace bindings?
- How are token refresh and credential expiration supported?
- Are cloud network endpoints reachable from nodes/Pods?
- Are there quotas/throttling limits on token exchanges?

Never infer from a cloud provider name alone **that every cluster has workload identity enabled**.

### Step 4 — Configure Narrow Trust

**OIDC federation** normally constrains exact issuer/subject/audience. With **association/agent** models like EKS Pod Identity, bind exact namespace/ServiceAccount/cluster/IAM role via that mechanism.

Never open trust to `system:serviceaccount:*:*` or unintended clusters just to silence AssumeRole errors. Never grant cloud admin roles just to test SDKs.

### Step 5 — Attach Minimal IAM Permissions

Example bucket IAM intent:

```text
Allow: write objects to prefix orders-export/ of bucket reports-prod
Deny/omit: delete bucket, IAM edits, reading other buckets,
           listing secrets, accessing other tenants' resources
```

If `ListBucket` or auxiliary permissions are needed, add them strictly based on **observed app/SDK behavior** and policy review. Never substitute Kubernetes RoleBindings for cloud API authorization.

### Step 6 — Use the Supported SDK Credential Chain

Applications should use the **platform-supported default credentials/provider chain**, never printing tokens to env logs or calling OIDC verifiers via unsupported APIs.

When both static credentials and workload identity exist during migration, retire old sources in phases and verify the **identity recorded in cloud audit logs**. Test refresh after initial credentials expire—not only one request right after deploy.

### Step 7 — Test Both Permitted and Denied Operations

In staging/sandbox:

1. Permitted requests to the **target resource** must succeed.
2. Same API calls to **disallowed resources** must be denied.
3. Other tokens/audiences or KSAs must not assume `export-worker`'s cloud role.
4. When the SDK refreshes credentials, the app continues running seamlessly.
5. Cloud audit logs record the exact expected principal/role.

**Negative tests** must use harmless requests (such as reading metadata of an unauthorized test resource)—never run destructive production actions just to verify denies.

### Step 8 — Roll Out and Operate

Monitor from launch:

- Credential exchange/STS error rates.
- 401/403 responses from cloud APIs.
- Request volume and throttling/retries toward identity endpoints.
- Token and cloud credential expiration/refresh windows.
- DNS/TLS/NetworkPolicy reachability to identity services.
- Audited identities/principals and accessed resource scopes.
- Whether HPA/rollouts/Pod recreations trigger a refresh "thundering herd."

Maintain a rollback path: an approved recovery plan **does not necessarily mean reverting to long-lived static keys**; prefer fixing trust/SDK/agent settings or scaling back the rollout.

## 11. Separating Authentication, Authorization, and Network Errors

### 11.1. Diagnostic Tree

```mermaid
flowchart TD
    A["App fails to call cloud API"]
    B{"Pod has right ServiceAccount\nand identity setup?"}
    C["Inspect Pod spec, KSA,\nannotations/labels/associations"]
    D{"Token/credential provider\nworking and refreshing?"}
    E["Inspect projected token,\nwebhook/agent/SDK, TTL"]
    F{"DNS/TLS to STS/identity\nendpoint succeeds?"}
    G["Inspect DNS, NetworkPolicy,\nproxy, clock, endpoint"]
    H{"Cloud accepts trust/token exchange?"}
    I["Verify issuer/sub/aud,\nIAM trust/association"]
    J{"Cloud API allows action/resource?"}
    K["Inspect IAM policy,\nresource policy, conditions"]
    L["Inspect app protocol,\nregion, data, and logs"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"No"| I
    H -->|"Yes"| J
    J -->|"No"| K
    J -->|"Yes"| L
```

Each layer has a different owner. **Never remove NetworkPolicies, grant IAM admin, print tokens, or enable metadata endpoints** as default workarounds.

### 11.2. Common Error Table

| Symptom | Likely Area to Inspect | Priority Action |
| --- | --- | --- |
| KSA exists yet Pod uses `default` | Missing/typo `serviceAccountName` | Check Pod spec and Deployment PodTemplate |
| Pod lacks projected token at expected path | Webhook didn't inject, audience not requested, TokenRequest/mount error | Pod Events, projected volumes, platform integration |
| Token exists yet cloud STS rejects | Wrong `iss/sub/aud`, expired token, untrusted issuer | Compare trust metadata **without exposing token** |
| SDK finds no credentials | Unsupported provider chain, env/webhook/agent misconfigured | Check SDK version/docs, Pod env names **without printing values** |
| Works at deploy, 401 an hour later | App cached token/credentials too long, broken refresh, clock skew | SDK refresh, token lifetime, Pod clock |
| STS timeout | DNS/NetworkPolicy, proxy, TLS, unreachable service endpoint | Controlled egress connectivity, network logs |
| STS succeeds yet cloud API returns 403 | Missing IAM action/resource/condition | Cloud IAM policy and resource policy |
| Cloud API uses node role instead of KSA role | Credential fallback/accessible metadata server | Credential chain and identity audit |
| GKE metadata server returns no token | Workload identity disabled on node pool/cluster, wrong IAM binding | Platform config, metadata server health, IAM |
| EKS IRSA `AccessDenied` on AssumeRole | OIDC provider/trust `aud/sub` mismatch | IAM role trust, OIDC issuer, KSA annotation |
| EKS Pod Identity receives no credentials | Missing association/agent/EKS Auth/SDK support | Association, agent health, node network, SDK |
| AKS rejects Entra token | Wrong federated credential issuer/subject/audience, webhook not injecting | KSA annotation/Pod label, Entra config |
| One replica works, another fails | Different Pod template/SA, node agent, rollout, cache | Compare Pod/node/identity annotations, SDK versions |
| Cloud permissions jumped unexpectedly after deploy | Overly broad trust, wrong role, credential fallback | Halt rollout and audit IAM/audit logs/Pod ownership |
| Token exposed in CI logs | Debug command printed JWT/credentials | Trigger incident process, revoke/rotate, scrub logs per policy |

### 11.3. What to Inspect in Kubernetes First?

**Metadata-only read commands:**

```bash
kubectl config current-context

kubectl get pods -n WORKLOAD_NAMESPACE -o wide
kubectl describe pod POD_NAME -n WORKLOAD_NAMESPACE

kubectl get pod POD_NAME -n WORKLOAD_NAMESPACE \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

kubectl get serviceaccount KSA_NAME -n WORKLOAD_NAMESPACE -o yaml
kubectl get events -n WORKLOAD_NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

**Substitute placeholders** with real names using least privilege. When dumping full ServiceAccount YAML, note that cloud role/client ID annotations can be sensitive internal metadata; never paste them into public tickets if policy forbids.

If permitted, inspect the Deployment PodTemplate:

```bash
kubectl get deployment DEPLOYMENT_NAME \
  -n WORKLOAD_NAMESPACE -o yaml
```

Compare the **live Pod** against the **template**: webhooks may inject projected volumes, env vars, or metadata at admission, so live Pods can differ from GitOps files. Never assume an updated ServiceAccount annotation applies automatically to older Pods created **before the change**.

### 11.4. Never Log Tokens to Verify Audience or Subject

Wrong approach:

```bash
# DO NOT RUN: leaks token.
kubectl exec POD_NAME -- cat /var/run/identity/token
```

Instead:

1. Check `Pod.spec.volumes[].projected.sources[].serviceAccountToken.audience` in metadata.
2. Check `Pod.spec.serviceAccountName` and actual namespace.
3. Review **trust policy** issuer/subject/audience in cloud IAM per permissions and review process.
4. Use identity provider/SDK diagnostics that **redact tokens**.
5. Check cloud audit records for principal/role and denial reason (free of credentials).
6. If inspecting token claims during an incident is necessary, use security-approved tools treating the token as a secret; **never paste into public web decoders**.

### 11.5. NetworkPolicy and DNS Can Masquerade as IAM Failures

Workload identity typically requires egress to:

- Cloud token service/STS.
- Node-level identity metadata server/agent or internal broker.
- Actual cloud API after fetching credentials.
- Matching DNS resolver (for hostname endpoints).

A default-deny egress policy can block any of these hops. When cloud HTTP requests fail:

```text
Pod → DNS UDP/TCP 53             allowed?
Pod → STS / identity endpoint    allowed on right network/port?
Pod → cloud resource API         allowed on right network/port?
```

**DNS resolution succeeding does not prove STS/TLS connects.** Check endpoints per provider/platform and NetworkPolicy/CNI rules rather than opening `0.0.0.0/0` or all metadata endpoints as a fix.

### 11.6. Clock Skew and Expiration

Tokens/credentials are sensitive to:

- `exp`: expired.
- `nbf`: not yet valid.
- Request-signing timestamps from SDK/STS.
- Rotated token files where the app cached the stale copy.

Pods inherit the node clock; node/host drift can trigger "expired/not yet valid" errors even on freshly issued tokens. Rely on platform NTP/time sync and verify timestamps/timezones; **never extend token TTLs indefinitely** to mask clock drift.

### 11.7. Cloud 403 Is Not Always a Missing Simple Permission

An API denial can result from:

- Role assumed, yet missing action/resource.
- Resource policy requiring specific source network, encryption, VPC endpoint, or condition.
- IAM organization policy, SCP/deny policy, tenant/project constraint.
- Secret version/object missing or in another region/project.
- Cloud SDK using the **wrong principal** via credential fallback.
- Valid token, yet missing service-level authorization.

Hence **identity verification** and **effective authorization** must be investigated separately.

## 12. Security Threat Model: Workload Identity Removes Static Keys, Not Attacks

### 12.1. A Compromised Pod Can Use Its Own Cloud Role

An attacker with shell/code execution inside a Pod can:

1. Read accessible token files/credentials per process permissions.
2. Call cloud APIs via SDK within whatever the role allows.
3. Exfiltrate data outbound if NetworkPolicy/egress permits.
4. Abuse over-privileged roles to pivot or expand scope.

Defenses more effective than shortening TTL alone:

- IAM permissions scoped down to exact resources/actions.
- Cloud IAM trust matching exact subject/issuer.
- Non-root Pods, seccomp/Pod Security, image supply-chain controls.
- Runtime/network restrictions, denying unauthorized metadata fallbacks.
- Audit logs and anomaly alerting.
- Least-privilege deploy/exec/log-read permissions on Pods.

### 12.2. Namespace Takeover and ServiceAccount Name Reuse

A basic trust policy matching OIDC `sub = system:serviceaccount:orders:export-worker` typically **ignores Pod/ServiceAccount UIDs**. If someone else takes over that namespace or can recreate a KSA with the same name after deletion, they can reclaim the valid subject.

Therefore:

- Govern **namespace ownership** and create/update rights on Pods/ServiceAccounts.
- Never hand a sensitive namespace to another team merely because old workloads were deleted.
- Revoke/update cloud trusts/associations when namespaces or owners change.
- Treat KSA/namespace names as part of the **security identity contract**, not merely readable labels.
- Where platforms support extra trust constraints, evaluate using them rather than relying on wildcard subjects.

### 12.3. Do Not Confuse `imagePullSecret` with Cloud Workload IAM

Image pulling is handled by kubelet/node identity or `imagePullSecrets`. Workload identity for **running apps** does not pull container images, and node identities used for pulling images should not read application cloud data.

```text
Kubelet/image registry auth     → pulls container image
Pod cloud SDK/Workload Identity → calls cloud services at runtime
```

These two flows have distinct principals, credential sources, and audit trails.

### 12.4. Workload Identity Does Not Replace Kubernetes Authorization

A Pod holding a cloud IAM role does not automatically gain Kubernetes API rights to `list secrets`, `delete pods`, or `create clusterroles`. Calling the Kubernetes API still requires credentials with an API-accepted audience and matching RBAC.

Likewise, granting `cluster-admin` to a KSA is a **Kubernetes risk** even if it holds zero cloud IAM permissions. Audit **both sides** and never grant broad Kubernetes RBAC just because cloud federation is configured.

### 12.5. Cloud Services Also Have Network Boundaries

Once token exchange/SDK auth succeeds, apps call cloud endpoints over public internet or private links. IAM permits the action, yet **network egress is not automatically safe**.

Combine:

- Egress NetworkPolicies scoped to real DNS/identity/cloud endpoints per CNI/platform.
- PrivateLink/private endpoints/VPC service controls where supported.
- TLS verification, proxy trust, and HTTPS certificate validation.
- Rate limits and quotas on cloud APIs.
- Cloud logs recording principal, account, resource, source network, and action.

**Never disable TLS certificate verification** to fix federation errors; doing so exposes tokens/credentials to theft or MITM attacks.

## 13. Identity Lifecycle Operations and Migration from Static Credentials

### 13.1. Start with an Inventory

Build a catalog:

| Field | Example Data to Track |
| --- | --- |
| Workload owner | Team orders/export-worker |
| Cluster/namespace/KSA | Cluster ID, `orders-prod/export-worker` |
| Cloud mechanism | EKS IRSA, EKS Pod Identity, GKE WIF, AKS Entra, or other |
| Cloud role/principal | Role ID/client ID per internal naming |
| Trust | Issuer/subject/audience or KSA association |
| Effective IAM rights | Approved actions/resources/conditions |
| SDK/version | Refresh-capable credential provider |
| External dependencies | STS, cloud APIs, DNS, private endpoints |
| Existing keys | Where legacy access keys are used and who owns them |
| Observability | Audit logs, deny metrics, credential refresh signals |
| Removal plan | What gets revoked when workload is deleted or changes owners |

Never store **secret values** in inventory tables. Even ARNs, role IDs, or client IDs are internal metadata that should be handled per corporate rules.

### 13.2. Phased Migration

```mermaid
flowchart TD
    A["Inventory keys / SDK / cloud actions"]
    B["Create dedicated KSA and narrow trust"]
    C["Create least-privilege IAM policy"]
    D["Staging test token exchange\nand positive/negative IAM"]
    E["Canary workload using default SDK chain"]
    F["Verify real cloud principal\nand token refresh"]
    G["Remove static credentials\nin app/secrets per process"]
    H["Roll out production + audit alerts"]
    I["Revoke and clean old keys\nafter confirming zero dependencies"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

A common migration pitfall occurs when **both federated tokens and static credentials remain injected**; the app keeps working via the old key and nobody notices workload identity isn't active. Verify the actual principal and run **negative tests** before revoking legacy keys.

### 13.3. Revoking Requires More Than Killing Pods

If a workload is compromised:

1. Quarantine the Pod/node/network and assess exposed tokens/temporary credentials.
2. Per platform, revoke the trust/association or IAM permissions and disable the abused identity.
3. Account for the lifetime of **already-issued** credentials, audit logs, and cloud session-revocation semantics.
4. Rotate related secrets/keys if applicable.
5. Investigate anomalous cloud API calls and accessed data scope.
6. Restore the workload with clean images/configs, secure namespace ownership, and tight RBAC.
7. Update detections to prevent recurrence.

Deleting a Pod blocks future token projections, yet **does not guarantee all existing cloud sessions vanish immediately**. Never declare an incident closed based solely on `kubectl delete pod`.

### 13.4. Re-Audit Trusts Periodically and During Cluster Restructuring

Changes that commonly break federation or accidentally widen it:

- Recreating a cluster, changing the OIDC issuer URL.
- Changing namespaces or ServiceAccount names.
- Moving cloud accounts/projects/tenants.
- Upgrading SDK versions/default credential chains.
- Changing quotas, node pool metadata servers, or Pod Identity Agents.
- Changing webhook annotations/labels.
- Enabling default-deny NetworkPolicies while forgetting STS egress.
- Rotating signing keys/JWKS/CAs without updating verifiers.
- Migrating from IRSA to EKS Pod Identity or vice versa.

Every such change requires re-testing **identity binding + IAM permissions + refresh + network path**, not just Pod Ready.

## 14. Verifying with Tests That Never Expose Token Values

### 14.1. Positive Test: Right Workload, Right Resource

In staging, with SDK and cloud identity prepared by the platform:

```text
Pod orders/export-worker
  → SDK obtains credentials via Workload Identity
  → calls a read-only API or writes a test object to the exact test prefix
  → succeeds
  → cloud audit confirms the expected role/principal
```

**Never rely solely on HTTP 200**: the call might have used an unintended credential fallback. Always check the real audited identity.

### 14.2. Negative Test: Different KSA, Different Resource

```text
Pod orders/another-worker
  → must NOT assume cloud role export-worker

Pod orders/export-worker
  → must NOT read secrets/payments or delete other buckets
```

These tests must be **harmless**: attempt to access a dedicated test resource without permissions rather than running destructive production writes/deletes to confirm denies.

### 14.3. Rotation/Expiry Test

A successful request right after Pod startup **does not** prove the SDK refreshes cleanly hours later. In sandbox:

- Keep the workload running across at least one full token/credential refresh cycle.
- Do not cache startup tokens in application memory.
- Confirm zero 401/expired-token errors after refresh.
- Watch for STS throttling if many Pods scale up simultaneously.
- Verify graceful handling/rollback if identity endpoints briefly fail.

Never extend TTLs to days just to "reduce STS calls" without evaluating risk and provider policy.

### 14.4. Safe Failure Injection

In a sandbox namespace, test **mock trust failure conditions** designed never to mint tokens for sensitive roles:

- Workload uses a different KSA excluded from trust.
- Test resource sits outside the IAM allowlist.
- App config points to a controlled wrong test region/endpoint.

Never alter production IAM trusts or shut down cluster-wide identity services to simulate failures.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "A ServiceAccount is a cloud IAM role." | KSA is a Kubernetes identity; cloud principals/roles exist and are governed separately. |
| "An RBAC RoleBinding grants S3/Cloud Storage permissions." | RBAC governs the Kubernetes API, not cloud IAM. |
| "Adding a KSA annotation makes the cloud trust it automatically." | Cloud trust/association and IAM bindings must also be configured properly. |
| "One KSA token works for every audience." | Audience must match the verifier/token exchange. |
| "Two ServiceAccounts with the same name in different namespaces are identical." | Subject includes both namespace and name. |
| "KSAs with the same namespace/name on two clusters share one identity." | Issuer/cluster trust also distinguishes them. |
| "JWT contains the workload name, so anyone can validate it without checking signatures." | Verifiers must validate signature/issuer/audience/expiry. |
| "Short-lived tokens are safe to print in logs." | Active tokens can still be abused while unexpired. |
| "Deleting a Pod invalidates all cloud credentials immediately." | Already-issued session credentials follow their own TTL/revocation semantics. |
| "`automountServiceAccountToken: false` blocks all token projection." | It disables auto-mounting; Pods can still request explicit projections. |
| "GKE WIF always requires a Google service account annotation." | Direct IAM principal access and impersonation models both exist. |
| "EKS IRSA and EKS Pod Identity are the same mechanism." | Trust setup, credential delivery, and configuration differ. |
| "AKS needs only a Pod label to read Key Vault." | Requires KSA, federation trust, managed/app identity, and resource authorization. |
| "A Pod with a cloud role automatically gets `list secrets` in the cluster." | Cloud IAM and Kubernetes RBAC are independent. |
| "SDK request succeeding proves workload identity works." | It could be falling back to static env vars or node metadata credentials. |
| "A role has broad cloud rights, yet the token lives only 10 minutes so it's safe." | Permissions and blast radius can still be far too wide. |
| "A namespace is an absolute security boundary." | Pod creation rights, KSA selection, runtime/node security, and IAM must all be governed. |
| "Egress NetworkPolicy blocked the cloud SDK, so open all traffic." | Open strictly DNS, STS/identity, and required cloud API endpoints per platform. |
| "Cloud API returning 403 always means the issuer is wrong." | Trust may be fine while IAM/resource policy denied the call. |
| "VPA/HPA or Pod Ready proves cloud identity is healthy." | Must test identity, token refresh, and live cloud API calls. |
| "Using the Cloud SDK means auditing is unnecessary." | Always monitor principals, permissions, requests, and credential anomalies. |

## 16. Secure Workload Identity Implementation Checklist

### 16.1. Identity and Permissions

- [ ] Workload has a **dedicated** KSA rather than sharing `default` across sensitive apps.
- [ ] Namespace and Pod/ServiceAccount create/update permissions are restricted by owner.
- [ ] Cloud trust binds issuer/cluster and exact subject/namespace/name where supported.
- [ ] Token audience matches the provider's token-exchange/SDK endpoint.
- [ ] Cloud role/principal holds strictly minimal actions/resources/conditions.
- [ ] KSA's Kubernetes RBAC does not exceed real Kubernetes API needs.
- [ ] Cloud IAM and Kubernetes RBAC are reviewed **independently**.
- [ ] No wildcard trusts, admin roles, or unapproved shared access keys exist.
- [ ] Process exists to revoke trusts/associations when KSA, namespace, cluster, or owner changes.
- [ ] ServiceAccount name reuse / namespace takeover risks are addressed.

### 16.2. Token / SDK / Credential Delivery

- [ ] Platform confirmed provider mechanism (IRSA/Pod Identity/GKE WIF/AKS Entra or other).
- [ ] Required components (issuer, webhook, agent, metadata server, cloud STS trust) are ready.
- [ ] Approved SDK version supports credential chains and automatic refresh.
- [ ] No static cloud access keys take precedence via env/profile/metadata fallback.
- [ ] No JWTs, session tokens, access keys, or secret values are printed to logs/terminals/chat.
- [ ] Token audience and TTL are intentional, never set indefinitely.
- [ ] Pods disable default Kubernetes API token automount when unneeded, compatible with cloud integration.
- [ ] Runtime token files/mounts/Pod security follow least privilege (non-root, restricted reads).
- [ ] Cloud credential refresh has been verified past initial token expiration.
- [ ] Incident response plan covers leaked projected tokens or temporary credentials.

### 16.3. Networking and Operations

- [ ] DNS from Pods to resolvers works.
- [ ] Egress to STS/identity endpoints and cloud APIs is allowed **strictly as needed**.
- [ ] TLS verification is active; certificate checks are never bypassed to fix errors.
- [ ] HPA/rollouts/Pod recreations do not misroute SDK credentials or overload STS.
- [ ] Cloud audit logs record the actual workload principal/role, not the node role.
- [ ] Positive and negative tests exist against non-sensitive sandbox resources.
- [ ] Alerts exist for token exchange failures, 401/403s, anomalous API access, and credential fallbacks.
- [ ] Runbooks cover issuer rotation, cluster recreation, and namespace renames.
- [ ] Cloud trust/IAM and KSA/PodTemplates are managed consistently in IaC/GitOps.
- [ ] Decommissioning workloads revokes IAM associations/trusts and stale credentials per runbook.

## 17. Self-Check Questions

1. What core problem of long-lived cloud access keys in Pods does workload identity solve?
2. How do a Kubernetes ServiceAccount and a cloud IAM role differ?
3. Can a Kubernetes `RoleBinding` directly grant permission to read S3/Cloud Storage?
4. In subject `system:serviceaccount:orders:export-worker`, which two parts define the namespaced identity?
5. Why is checking `sub` alone insufficient when multiple clusters share identical KSA names?
6. What roles do claims `iss`, `sub`, `aud`, and `exp` play?
7. Must a verifier validate the token signature beyond decoding the JWT payload?
8. Is a token issued for the Kubernetes API automatically accepted by cloud STS?
9. Why should you never print `serviceAccountToken` to logs even if it is short-lived?
10. How do TokenRequest/projected tokens differ from legacy long-lived Secret tokens?
11. Does `automountServiceAccountToken: false` block explicit projections inside a Pod?
12. How do federation trust and cloud IAM permissions divide responsibilities?
13. Cloud token exchange succeeds yet the cloud API returns 403—which layer should you check?
14. If the SDK reports "no credentials," which identity sources should you inspect?
15. Why avoid giving a cloud-privileged `default` KSA to every Pod in a namespace?
16. How could a user permitted to create Pods in a namespace abuse a privileged ServiceAccount?
17. Why must namespace ownership be reviewed alongside IAM trust?
18. What are the two common IAM permission models in GKE Workload Identity Federation?
19. Which AWS STS API does EKS IRSA call to exchange tokens for credentials?
20. How does EKS Pod Identity differ from IRSA in identity linkage and credential delivery?
21. In AKS Microsoft Entra Workload ID, what roles do federated identity credentials and Pod labels/annotations play?
22. Why is a KSA annotation alone insufficient to read Key Vault?
23. Why might a cloud SDK still use a node role or static key even after workload identity is configured?
24. When migrating off static keys, how do you prove the app actually uses the new role?
25. Why does deleting a Pod not guarantee immediate revocation of already-issued cloud credentials?
26. In the lab, the projected token file is checked only to be non-empty: what has been proven?
27. Why cannot the lab's `wi-lab.example.invalid` audience prove cloud federation works?
28. When a default-deny egress NetworkPolicy is active, which network hops must be checked for credential exchange to work?
29. Which token errors can clock skew cause?
30. A cloud IAM role permits reading only one bucket prefix, and the app gets 403 trying to delete another bucket: could that be the expected result?
31. Why must metadata servers/node identities be separated from cloud workload identities?
32. If a KSA is deleted and recreated with the same namespace/name, might an exact-subject trust still match?
33. Why do `imagePullSecret` and Workload Identity solve different tasks?
34. How must a JWT exposed in CI logs be handled?
35. How do you monitor credential refresh failures that surface hours after Pod startup?
36. Why does a non-root container still require other IAM/runtime controls?
37. When should workload identity be used directly without granting Kubernetes RBAC to the app?
38. What must be verified when changing a cluster's OIDC issuer?
39. Why is a positive HTTP 200 test insufficient to prove least privilege?
40. Can migrating from IRSA to EKS Pod Identity be completed merely by swapping a ServiceAccount annotation?

**Answer Key:** (1) Eliminates static long-lived shared credentials, replacing them with short-lived workload-bound credentials; (2) Namespaced Kubernetes identity vs. cloud IAM principal in separate systems; (3) No; (4) Namespace and ServiceAccount name; (5) Issuer/cluster trust differs; (6) Issuer, subject, intended recipient, expiration; (7) Yes; (8) No; (9) Unexpired tokens remain abusable; (10) Scoped audience/TTL, rotation, no long-lived Secret tokens needed; (11) No, disables auto-mount only; (12) Trust decides who assumes the role, IAM decides what the role can do; (13) Cloud IAM/resource policy; (14) KSA/Pod projection, webhook/agent, metadata, SDK chain, static env; (15) Expands blast radius; (16) Create Pods specifying that KSA if no guardrails block it; (17) Namespace owners can launch workloads matching trusted subjects; (18) Direct IAM principal and service account impersonation; (19) `AssumeRoleWithWebIdentity`; (20) Association + agent/EKS Auth instead of IRSA role annotation and OIDC STS flow; (21) Trust config and injection/SDK flow; (22) Cloud authorization is also needed; (23) Credential chain fallback; (24) Check cloud audit principal, remove static env, run negative tests; (25) Cloud sessions have independent TTL/revocation semantics; (26) KSA/token projection works; (27) No cloud trust exists and that audience is only a lab placeholder; (28) DNS, identity/STS endpoint, cloud APIs; (29) Expired/not-yet-valid or request-signing timestamps; (30) Yes, denial is the expected outcome; (31) Node infrastructure permissions differ from per-app workload permissions; (32) Possibly, if trust checks only `iss`/`sub`/`aud` and namespace ownership did not change; (33) Kubelet pulling images vs. app calling cloud APIs; (34) Treat as incident: redact/revoke/rotate per permissions and audit; (35) Observe workloads across multiple TTL cycles and monitor cloud STS/error metrics; (36) Processes can still read tokens granted to them; (37) When the app needs cloud APIs only, not Kubernetes APIs; (38) Issuer/JWKS/trust/audience, Pod refresh, IAM audit, regression tests; (39) May have used wrong fallback principal or overly broad permissions; (40) No; requires associations, agent, IAM trust/SDK alignment, and migration testing.

## Summary

**Workload identity links an application's Kubernetes identity to a cloud identity without embedding long-lived access keys inside Pods.** It typically relies on a ServiceAccount, short-lived identity proof, verification of `issuer/subject/audience/expiration` or matching associations/agents, and issuing cloud credentials with tightly scoped IAM permissions. **Kubernetes RBAC and cloud IAM are two independent authorization systems** that must be designed and audited separately.

In operations, what matters most is **narrowly binding the right workload to the right resources**: dedicated per-namespace ServiceAccounts, exact issuer/subject/audience trusts, minimal cloud roles, proper SDK refresh, zero static credential fallbacks, and strictly necessary egress to identity endpoints and cloud APIs. GKE WIF for GKE, EKS IRSA, EKS Pod Identity, and AKS Microsoft Entra Workload ID all serve this goal while **differing in configuration and credential delivery**.

A Ready Pod, a ServiceAccount annotation, or one successful API request **does not prove cloud identity is operating securely**. Verify the entire chain **Pod/KSA → token projection/agent → federation trust → actual cloud principal → IAM authorization → auditing/refresh**, test both allowed and denied actions, and never print real tokens while diagnosing. Only when that entire chain is verified does workload identity substantially reduce credential risk while preserving safe cluster deployment, autoscaling, and troubleshooting.
