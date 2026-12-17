# Workload Identity for Accessing Cloud Services

> **Context:** This lesson belongs to the **Workload Identities** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking from image design, CVE/SBOM checks, and registry hardening to Linux privilege reduction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on **granting containerized/Pod applications access to cloud resources without baking long-lived access keys into images or manifests**.

**Core Principle:** Workload identity answers three independent questions: **(1) who is making the request? (2) does the cloud system trust that identity proof? (3) which exact actions on which exact resources is this principal permitted?** Federation can replace static credentials with short-lived tokens, yet **does not prove code is safe, does not stop a compromised process from exercising granted permissions, and does not replace IAM least privilege**.

> **Testing Scope:** Hostnames `*.example.invalid`, project/account IDs, role names, cluster names, token paths, and digests in this lesson are **placeholders or hypothetical examples**. Never paste real access tokens, JWTs, private keys, kubeconfigs, or live cloud metadata into terminal logs, tickets, or lab reports. Apply manifests/IAM bindings strictly in authorized sandboxes; never alter production cloud roles, OIDC issuers, node metadata access, or live ServiceAccounts while studying.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **human identity, machine/workload identity, cloud IAM principal, Kubernetes ServiceAccount (KSA)**, and service-to-service identity.
2. Explain why **static API/access keys**, Kubernetes Secrets holding cloud credentials, and shared node instance roles carry different risks from **federated short-lived credentials**.
3. Describe **OIDC issuers, JWT `iss`/`sub`/`aud`/`exp`, token signatures, trust policies, and Security Token Services (STS)** in a federation chain.
4. Understand how a Pod binds a KSA, kubelet uses **TokenRequest/projected ServiceAccount tokens**, and cloud verifiers/exchangers validate tokens before issuing cloud credentials or impersonation rights.
5. Separate **authentication (verifying identity)** from **authorization (IAM permissions)** and prove it via negative tests across SAs, namespaces, audiences, roles, and resource scopes.
6. Design **AWS EKS IRSA** and explain how it differs from **Amazon EKS Pod Identity**.
7. Design **Workload Identity Federation for GKE** using direct IAM principals or Google IAM service account impersonation.
8. Design **Microsoft Entra Workload ID on AKS** with OIDC federated identity credentials, user-assigned managed identities, and the Azure SDK.
9. Audit **default credential chains, metadata server/IMDS, token injection, audience mismatches, SDK support, clock skew, rotation, and audits**.
10. Constrain token theft and lateral movement via **per-workload service accounts, host/container hardening, network egress, scoped IAM, runtime monitoring, and incident response**.
11. Distinguish cloud workload identity from **SPIFFE/SPIRE, mTLS service identity, and image signatures/provenance**, choosing the right mechanism for each control point.
12. Build verification checklists, evidence records, and incident runbooks for container/Kubernetes identity federation.

## 2. Opening Scenario: From Cloud Access Keys in Images to Pod Identity

An `orders-exporter` app runs in Kubernetes, needing to read aggregated files from **one object storage bucket** and write outputs to **one permitted destination**.

### 2.1. Dangerous Design

~~~dockerfile
# ILLUSTRATIVE ANTI-PATTERN ONLY; DO NOT BUILD OR PUSH THIS IMAGE.
FROM python:3.12-slim
ENV CLOUD_ACCESS_KEY=LONG_LIVED_SECRET
ENV CLOUD_SECRET_KEY=LONG_LIVED_SECRET
COPY . /app
CMD ["python", "/app/exporter.py"]
~~~

The problem extends beyond the running environment reading variables: secrets persist in image configs, CI logs, caches, and registry artifacts. Rotating keys requires updating multiple places, keys can be copied onto developer laptops, and attackers can replay them **outside the cluster** until expiration or revocation.

Another anti-pattern is creating Kubernetes Secrets holding **long-lived cloud access keys**, mounted or env-injected into every Pod. Secret API/etcd controls add a layer, yet theft/token replay risks remain, and key rotation alone does not stop a compromised Pod from abusing those rights.

### 2.2. Workload Identity Design

~~~text
               Kubernetes cluster                     Cloud control plane
       +---------------------------------+          +---------------------------+
       | Pod orders-exporter             |          | Trusted OIDC issuer or    |
       |  - runs as KSA orders-exporter   |          | provider identity broker  |
       |  - receives scoped token/agent  |          |           |               |
       |  - cloud SDK defaults           |--------->| Verify identity binding   |
       |                                 |          |           |               |
       +---------------------------------+          | Exchange for temporary   |
                   |                                | credentials/access token  |
                   |                                +-------------+-------------+
                   |                                              |
                   +---- authenticated cloud API request ---------+
                                        |
                              Bucket/object IAM policy
                              (only approved actions/resources)
~~~

In this model, the Pod stores no static cloud keys. It receives workload-scoped identity proof or queries a node-local identity agent; the cloud SDK uses a token-exchange/credential provider to obtain **short-lived credentials**. Cloud IAM policies still govern which buckets it can read, where it can write, and whether it can impersonate other identities.

### 2.3. Three Takeaways to Remember

| Goal | What workload identity provides | What it does NOT automatically guarantee |
|---|---|---|
| Fewer static secrets | Eliminates embedding long-lived cloud access keys in images | That tokens/temporary credentials in the Pod cannot be stolen |
| Identity tied to workload | Uses KSA/issuer/subject/association in trust policies | That the running image is approved or uncompromised |
| Scoped cloud access | IAM scopes actions/resources per principal | That the SDK surely picks the intended identity without node fallback |
| Rotation | Access tokens are short-lived and SDK-refreshed | Instant revocation of issued sessions or erasing attacker impact |
| Audit | Cloud logs attribute actions to role/principal/session | Automatic tracing to image digest/Pod UID without telemetry correlation |

## 3. Concepts: Identity, Proof, and Permissions

### 3.1. Four Frequently Confused Entities

| Entity | Example | Role |
|---|---|---|
| Kubernetes ServiceAccount (KSA) | `system:serviceaccount:payments:orders-exporter` | Pod's identity in Kubernetes and anchor for federation |
| OIDC issuer | OIDC URL published by cluster/provider | JWT issuer trusted by verifiers via trust configuration |
| Cloud IAM principal/role/identity | AWS IAM role, Google IAM principal/service account, Azure managed identity | Identity evaluated by cloud policy for permissions |
| Cloud resource | S3 bucket/object, Cloud Storage bucket, Azure Blob container | Target object of access control |

A KSA **is not automatically an AWS IAM role or Google/Azure IAM identity**. Platform **binding/trust** and IAM permission policies must be configured explicitly.

### 3.2. Separating Authentication, Federation, and Authorization

1. **Authentication:** Validate JWT signature/issuer/audience/expiry or authenticate node agent, establishing what proof the workload presents.
2. **Federation/token exchange:** Map trusted workload proof to a cloud principal or temporary credentials.
3. **Authorization:** Enforce IAM policies, resource policies, conditional access, permission boundaries, and explicit denies on the specific request.

A request can pass steps 1–2 and still receive **403 AccessDenied** for lacking `s3:GetObject` or Cloud Storage Blob Reader. That signals **authorization denied**, not necessarily broken federation.

### 3.3. Workload Identity Is a Security Relationship, Not a Variable Name

Never assume safety simply because a Pod defines `AWS_ROLE_ARN` or `AZURE_CLIENT_ID`. Those variables are **hints to the SDK/credential provider**, not proof the caller truly owns that principal. Proof lies in cloud STS/identity providers verifying trust and server-side IAM authorizing actions per policy.

## 4. Threat Model: What Do Attackers Want?

### 4.1. Attack Paths

~~~mermaid
flowchart TD
    P["Vulnerable app Pod"] --> T["Read projected token or cached cloud credentials"]
    T --> STS["Call STS or cloud API until token/session expiry"]
    P --> ID["Use permitted IAM identity directly"]
    P --> META["Attempt node metadata/IMDS credentials"]
    S["Permission to create Pods in sensitive namespace"] --> K["Run arbitrary Pod with trusted KSA"]
    K --> STS
    H["Host/kubelet compromise"] --> M["Access workload tokens and node identity paths"]
    M --> STS
    W["Overbroad cloud IAM policy"] --> R["Data exfiltration or resource mutation"]
    ID --> R
    STS --> R
~~~

### 4.2. Assets to Protect

- **KSA projected token:** JWT bearer credential; if copied, usable against its intended audience until expiry or revocation within trust bounds.
- **Temporary cloud credentials/access tokens:** Time-limited cloud API bearer tokens or access key pairs, still valuable to attackers during their active window.
- **Trust bindings:** OIDC issuer/audience/subject, AWS IAM role trust policies, Google IAM bindings, Azure federated identity credentials.
- **Cloud permissions:** Buckets, object prefixes, KMS keys, secrets, databases, queues, storage accounts, subscriptions/projects/accounts.
- **Node identity:** Instance profiles/managed node identities and metadata server endpoints.
- **Audit:** Cloud STS/identity events, Kubernetes Pod/ServiceAccount/RBAC updates, CI release provenance, and runtime logs.

### 4.3. Realistic Attacker Capabilities to Assume

| What can the attacker access? | What can they do? | Required controls |
|---|---|---|
| Read image in registry | Extract secrets baked into layers/config if present | Never bake keys; image scanning/secret detection |
| Execute code inside a Pod | Read Pod token, call cloud SDK with IAM grants | Least privilege, short TTL, egress monitoring, app hardening |
| Create Pods with usable KSA | Impersonate **that same KSA** within trust context | Restrict Pod/controller creation, admission, namespace isolation |
| Modify IAM trust policy | Widen issuer/subject/audience or impersonation | IAM least privilege, change approvals, drift detection |
| Control node/metadata route | Harvest node credentials or Pod tokens per access | Node hardening, metadata restrictions, minimal node IAM |
| Write to workload manifests/Helm | Swap ServiceAccount, image, or SDK env | GitOps approvals, admission, signed releases |

**Critical point:** KSA identity typically binds to **namespace + ServiceAccount name** (and cluster issuer/trust context), not automatically to **application digest** or exact code. If an attacker can deploy another Pod referencing the same KSA, they can abuse its cloud binding unless blocked by admission/RBAC.

## 5. Kubernetes Projected ServiceAccount Tokens

### 5.1. ServiceAccount Bound to a Pod

~~~yaml
# SAMPLE for lab namespace. Grants zero cloud permissions just by creating a KSA.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-exporter
  namespace: demo
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-exporter-example
  namespace: demo
spec:
  serviceAccountName: orders-exporter
  containers:
    - name: app
      image: registry.example.invalid/team/orders-exporter@sha256:REPLACE_DIGEST
      command: ["sh", "-c", "sleep 3600"]
~~~

Image digests and hostnames are placeholders. Creating a KSA or setting `serviceAccountName` **does not automatically** grant AWS/GCP/Azure permissions; cloud bindings/trusts and platform webhooks/agents must be configured separately.

### 5.2. TokenRequest and Bound Tokens

In modern Kubernetes, kubelet can invoke the **TokenRequest API** to mint a time-bound, audience-scoped ServiceAccount JWT mounted via a projected volume and refreshed before expiry per runtime/kubelet mechanics. Tokens typically carry `iss`, `sub`, `aud`, `exp`, and version-dependent Kubernetes claims.

Logic diagram:

~~~text
Pod scheduled and KSA selected
         |
    Kubelet -> TokenRequest API
         |
    Short-lived signed KSA JWT for audience X
         |
    Projected volume / provider injection
         |
    Cloud SDK or identity agent -> token exchange
~~~

Never rely on legacy static Secret-type ServiceAccount tokens as a default. Some clusters retain legacy tokens or custom setups; inventory and migrate per platform capabilities.

### 5.3. Educational Example of an Explicit Projected Token Volume

~~~yaml
# Pod spec fragment, NOT a complete Pod.
# aud must match your provider's verifier;
# "https://identity.example.invalid" is purely hypothetical.
spec:
  serviceAccountName: orders-exporter
  automountServiceAccountToken: false
  containers:
    - name: app
      volumeMounts:
        - name: cloud-identity-token
          mountPath: /var/run/secrets/example-cloud
          readOnly: true
  volumes:
    - name: cloud-identity-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: https://identity.example.invalid
              expirationSeconds: 3600
~~~

Disabling **default API token auto-mount** removes unneeded credentials while **explicitly projecting** a dedicated-audience volume. However, provider mechanisms (AWS IRSA, Azure webhook, GKE metadata server, EKS Pod Identity agent) often inject their own tokens/volumes with specific requirements. **Do not apply this fragment to those providers without checking provider-specific docs**; SDKs may require specific paths/labels/env vars and exact audiences.

### 5.4. Different-Audience Tokens Are Not Interchangeable

A KSA JWT minted for the Kubernetes API audience is not valid for a cloud STS audience. For example, EKS IRSA normally uses `sts.amazonaws.com`, while Azure token exchange normally uses `api://AzureADTokenExchange`. Cloud verifiers must strictly verify expected `aud`; tokens with valid issuer/sub yet wrong audience must fail.

### 5.5. Short-Lived Tokens Are Still Bearer Credentials

Short lifetimes limit exposure duration, **not permissions while valid**. Runtime compromises can still steal the token file or cached credentials. Therefore:

1. Mount tokens strictly into containers needing them.
2. Never print tokens in logs, debug dumps, or wide-visibility environment snapshots.
3. Restrict file/UID permissions, `exec`/ephemeral container attach, and secret exposure.
4. Constrain IAM permissions and resource scopes.
5. Monitor anomalies in cloud STS/audits and Pod identity changes.

## 6. How OIDC JWTs and Federation Work

### 6.1. Core Claims

The following illustrative token is a **fake payload, not a real JWT or authentication proof**:

~~~json
{
  "iss": "https://oidc.example.invalid/cluster/alpha",
  "sub": "system:serviceaccount:demo:orders-exporter",
  "aud": ["https://identity.example.invalid"],
  "iat": 1760000000,
  "exp": 1760003600
}
~~~

`iss` (issuer) identifies the token's source; `sub` (subject) identifies the workload principal; `aud` (audience) identifies the intended verifier; `iat`/`exp` bound validity. Additional claims for Pod/Node/ServiceAccount UIDs may appear per Kubernetes version. **A decoded payload is not a verified token.**

### 6.2. What Must the Verifier Check?

- Valid signature/JWKS and trusted issuer configured by the cloud provider.
- `iss` matches the **exact trusted issuer**, rejecting lookalike arbitrary HTTPS URLs.
- `aud` contains the exact audience required by the provider.
- Unexpired token, valid `nbf`/time claims, and bounded clock skew.
- `sub` (and provider-supported claims) matches the approved workload allowlist.
- Mapped strictly to the intended cloud principal without wildcards across untrusted namespaces/clusters.
- Resource access still passes **IAM authorization** at final request time.

### 6.3. Exchange Is Not "Decode JWT and Log In"

The proper flow is:

~~~text
Pod KSA token
   -> trusted OIDC/identity broker verification
   -> cloud token exchange / STS
   -> temporary cloud principal credential
   -> SDK signs/authenticates actual cloud API call
   -> IAM checks action/resource/condition
~~~

Reading claims via decoding or seeing `sub=orders-exporter` **proves neither signature validity nor IAM trust**. In labs, use only synthetic JWTs/payloads; never paste real JWTs into external decoder websites.

### 6.4. Federation Is a Mutable Trust Relationship

Even with a valid Kubernetes issuer, a cloud trust policy can be overly broad. For example, `subject=system:serviceaccount:*:*` or trusting any service account in an ungoverned project/namespace gives attackers broad impersonation vectors. Trust policy edits are security events requiring review and auditing just like credential rotations.

## 7. Trust Policy: Issuer, Subject, Audience, and Cluster Boundaries

### 7.1. Trust Decisions Require at Least Three Elements

~~~text
TRUSTED ISSUER + EXPECTED AUDIENCE + APPROVED SUBJECT
                          |
                  mapped cloud identity
                          |
              IAM permissions and conditions
~~~

**Issuer** defines the trust domain/cluster; **subject** identifies namespace and KSA; **audience** limits which verifiers may accept the token. Omitting any essential condition can grant unintended access.

### 7.2. Verification Matrix

| Issuer | Audience | Subject | Expected outcome |
|---|---|---|---|
| Trusted cluster A | Matching Cloud STS | `demo/orders-exporter` | Can exchange; still checked by IAM |
| Trusted cluster A | Matching Cloud STS | `demo/unrelated-app` | **DENY** unless subject explicitly allowed |
| Untrusted cluster B | Matching Cloud STS | `demo/orders-exporter` | **DENY** on issuer |
| Trusted cluster A | Other API audience | `demo/orders-exporter` | **DENY** on audience |
| Trusted cluster A | Matching Cloud STS | Matching subject, expired token | **DENY** on time validity |
| Trusted cluster A | Matching Cloud STS | Matching subject, resource omitted from IAM | Exchange may PASS; resource request **DENY** |

### 7.3. Never Let Namespace/SA Names Alone Grant Cloud Rights

Namespace name `payments` or KSA `production-reader` are merely identity metadata. Any actor able to create Pods in that namespace using that KSA can run arbitrary code under the same principal. Restrict:

- Who can create/update Deployments/Jobs/Pods in the namespace.
- Who can alter `serviceAccountName` via admission.
- Who can edit KSA annotations and identity bindings.
- Who can modify cloud IAM policies/role trusts.
- Who can change images, tags/digests, and CI release workflows.

For stronger separation, use namespace/cluster trust boundaries, dedicated per-workload ServiceAccounts, trusted-image admission, and provider-supported additional identity conditions.

### 7.4. Source-of-Truth Lifecycle Rule

A cloud trust binding can outlive a deleted Kubernetes Pod in IAM/Entra. Manage lifecycles across **both sides** and audit orphaned bindings. When identities are deleted and recreated with the same name, check whether *name*-based trust subjects grant new objects old cloud permissions; where stronger binding is needed, use provider-supported mechanisms, approvals, and creation/deletion inventories.

## 8. IAM Least Privilege: Authenticated Does Not Mean Unrestricted

### 8.1. Define Permissions by Action, Resource, and Condition

A Pod needing only to download `reports/summary.json` from a specific bucket must never receive `*:*` at the project/account/subscription level. Express policy intent first:

~~~yaml
# Illustrative pseudocode, NOT a cloud IAM policy API.
identity: k8s://cluster-a/demo/orders-exporter
allowed:
  - action: object.read
    resource: cloud://reports-prod/exports/approved/*
  - action: monitoring.emit
    resource: cloud://telemetry/team-orders
deniedByDefault: true
constraints:
  approvedEnvironment: production
  noSharedAdminRole: true
  approvedResourceOwner: data-platform
~~~

Translate this into **AWS IAM actions/resource ARNs, Google IAM roles/resource IAM policies, or Azure RBAC DataActions/scopes** per provider. A YAML intent doc creates no enforcement on its own.

### 8.2. Resource-Level Permissions Differ from Account-Wide Grants

| Goal | Overly broad | Tighter scope |
|---|---|---|
| Read S3 object | `s3:*` on `*` | `s3:GetObject` on approved objects/prefixes |
| Read Google Cloud Storage object | Project-wide `roles/editor` | `roles/storage.objectViewer` on exact bucket, with conditions if suited |
| Read Azure Blob | Subscription-wide `Contributor` | `Storage Blob Data Reader` at storage account/container scope |
| Read cloud secret | `secretsmanager:*` / project admin | Exact secret ARN/name read only; audit every retrieval |
| Emit metrics | Full monitoring admin | Only required metric/namespace write API actions |

IAM roles can bundle auxiliary rights and service-specific behaviors; inspect **effective permissions**, policy inheritance, resource conditions, and service-managed operations before claiming least privilege.

### 8.3. Read-Only Can Still Be Dangerous

An identity holding only `GetObject` on a customer-data bucket can still **read and exfiltrate the entire dataset** within scope. "Read-only IAM" protects integrity, **not** automatically confidentiality. Segment datasets/tenants, scope bucket/object permissions, and enforce egress and auditing.

### 8.4. Cross-Account / Cross-Project / Cross-Subscription Access

Federating to resources in another account/project typically requires **both trust and authorization on both sides**:

- Origin identity broker/trust.
- Resource cloud IAM/resource policy where the target resides.
- Cross-account conditions or impersonation bindings where permitted.

Never use a shared admin role just to handle cross-account calls. Record exact account/project/tenant IDs, data classifications, owners, and expiries for temporary access.

## 9. AWS EKS: IAM Roles for Service Accounts (IRSA)

### 9.1. IRSA Flow

AWS EKS supports **IAM roles for service accounts (IRSA)**: the cluster publishes an OIDC issuer; the AWS account registers the matching OIDC identity provider; IAM role trust policies constrain `iss`/`aud`/`sub`; and the EKS Pod Identity webhook/platform injection populates the projected token file and role ARN in Pod environment variables so the AWS SDK invokes **STS `AssumeRoleWithWebIdentity`**.

~~~text
Pod on EKS
   KSA: demo/orders-exporter
       |
       v
Projected OIDC token (aud = sts.amazonaws.com)
       |
AWS SDK credential provider
       |
AWS STS AssumeRoleWithWebIdentity
       |
IAM role trust validates OIDC provider + sub + aud
       |
Temporary IAM role credentials
       |
S3 GetObject under IAM/resource policy
~~~

### 9.2. Illustrative ServiceAccount Annotation

~~~yaml
# Sample KSA; role ARN is fictional, DO NOT use verbatim.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-exporter
  namespace: demo
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::000000000000:role/demo-orders-reader
~~~

The annotation tells IRSA which role to pick in that design; it does not create the IAM role or OIDC provider. The Pod must still set `serviceAccountName: orders-exporter` and run on an IRSA-configured cluster. The role needs both a matching **trust policy** and a minimal **permissions policy** granting only required cloud actions/resources.

### 9.3. Sample Trust Policy with Exact Subject

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::000000000000:oidc-provider/oidc.eks.example-region.amazonaws.com/id/EXAMPLE"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "oidc.eks.example-region.amazonaws.com/id/EXAMPLE:aud": "sts.amazonaws.com",
          "oidc.eks.example-region.amazonaws.com/id/EXAMPLE:sub": "system:serviceaccount:demo:orders-exporter"
        }
      }
    }
  ]
}
~~~

**Do not deploy as-is:** `000000000000` and the OIDC provider/region/ID are fake values. Real trust policies must use the EKS cluster's actual OIDC issuer, registered IAM OIDC provider, audience, and approved subject. Enforce exact `StringEquals` rather than uncontrolled wildcards like `StringLike "*:*"`.

### 9.4. Permissions Policy Is a Separate Layer

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::example-orders-reports/approved/*"]
    }
  ]
}
~~~

This policy **does not grant `s3:ListBucket`**. If the app must list objects, verify need and add scoped bucket/prefix conditions. For SSE-KMS buckets, `kms:Decrypt` and KMS key policies may be needed **only where required**—never grant wildcard KMS permissions just to silence an `AccessDenied`.

### 9.5. Conditions for IRSA to Actually Use the Intended Role

1. Valid/trusted cluster OIDC issuer and IAM OIDC provider.
2. Exact `aud`/`sub` in IAM role trust.
3. Exact role ARN in KSA annotation, and Pod uses that KSA.
4. Mutating identity injection working for your version, and SDK supporting web identity token credentials.
5. STS endpoint reachable via network egress/DNS/proxy/VPC endpoint per platform setup.
6. IAM policies and resource policies permitting the exact action.
7. Node instance profile/IMDS credentials do not form a **broad fallback** when IRSA fails.

### 9.6. Common IRSA Errors

| Symptom | What to check |
|---|---|
| `InvalidIdentityToken` or untrusted issuer | IAM OIDC provider, issuer URL/JWKS, certificate trust |
| `AccessDenied` on `AssumeRoleWithWebIdentity` | Role trust `sub`/`aud` and role ARN |
| Token file missing | KSA annotation, webhook/injection, service account selection |
| STS credentials obtained yet S3 denied | Role IAM permissions, bucket policy, encryption/KMS |
| SDK falls back to node role | Credential chain, SDK version, IMDS reachability and fallback |
| Another Pod using same KSA gains S3 access | Kubernetes RBAC/admission restricting `create Pod` and SA usage |

**Security note:** IRSA is not an absolute barrier against node compromise. Pods must not share broad node IAM permissions, and Pod reachability to IMDS must be evaluated independently.

## 10. AWS EKS Pod Identity: How Does It Differ from IRSA?

### 10.1. Distinguish the Two Mechanisms; Never Lump Both as IRSA

**Amazon EKS Pod Identity** follows a distinct flow from IRSA. Administrators create a **Pod Identity association** linking an EKS cluster, namespace/KSA, and IAM role. The **EKS Pod Identity Agent** runs on supported nodes; the AWS SDK inside the Pod fetches credentials from the agent's container credential endpoint via platform injection. The agent integrates with the EKS identity service without requiring Pods to exchange OIDC tokens directly with STS under an IRSA trust policy.

~~~text
Pod and KSA in EKS cluster
       |
EKS Pod Identity association (cluster / namespace / SA -> role)
       |
SDK container credential provider / node-local Pod Identity Agent
       |
EKS identity service + IAM role assumption
       |
Temporary credentials -> S3/DynamoDB/other AWS API
~~~

### 10.2. Trust Policy for EKS Pod Identity

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "pods.eks.amazonaws.com" },
      "Action": [
        "sts:AssumeRole",
        "sts:TagSession"
      ]
    }
  ]
}
~~~

This is a **structurally minimal trust example**, not a production-ready policy. Restrict who can create associations, constrain cluster/SA/session tags via role trust conditions where appropriate, and narrow IAM permissions. It is **not** an IRSA policy using `sts:AssumeRoleWithWebIdentity` and an IAM OIDC `Federated` principal. Never swap the two trust policies.

### 10.3. Associations and Administrative Permissions

An association can be created via AWS Console/API/CLI or IaC by an **authorized administrative principal**:

~~~text
cluster:        approved-eks-cluster
namespace:      demo
serviceAccount: orders-exporter
role:           arn:aws:iam::000000000000:role/demo-orders-reader
~~~

Anyone permitted to manage associations can bind a powerful role to a KSA unless IAM/policies block it. Controlling **`eks:CreatePodIdentityAssociation`/Update/Delete** and **`iam:PassRole`** (per API requirements) is therefore critical to the security boundary alongside Kubernetes RBAC.

### 10.4. Verification Steps

- Cluster/compute type and node agents support EKS Pod Identity per version/platform.
- Agent/Pod credential environment/projection is valid and SDK supports container credentials.
- Pod runs strictly under the associated KSA.
- IAM role trust/service principal and permissions policy are accurate.
- Node identity/IMDS is not used unexpectedly.
- Cloud audit records show the expected role session.

Never conclude "IRSA is broken" when a Pod actually uses EKS Pod Identity; verify the **active mechanism** before troubleshooting.

### 10.5. AWS Comparison

| Criterion | IRSA | EKS Pod Identity |
|---|---|---|
| Primary trust | Cluster OIDC provider + IAM role `sts:AssumeRoleWithWebIdentity` | `pods.eks.amazonaws.com` service principal + EKS association |
| KSA→role link | KSA annotation and IAM trust | EKS Pod Identity association |
| Credential delivery | Projected web identity token → STS via SDK | Agent/SDK container credential provider → EKS identity service |
| Node agent | Does not require EKS Pod Identity Agent | Requires supported node agent/platform support |
| Common risks | Token/role misuse, broad IAM, node fallback | Same + association/agent API/control-plane scope |

Never pick "safest by default" from technology names alone. Choose based on EKS environment, SDK support, operational overhead, auditing, trust policy, and least privilege.

## 11. GKE: Workload Identity Federation for GKE

### 11.1. Primary Mechanism

**Workload Identity Federation for GKE (WIF for GKE)** lets Kubernetes workloads call Google Cloud APIs without placing Google service account JSON private keys inside containers. A **GKE metadata server** bridges KSA/workload identity to Google IAM; applications use **Application Default Credentials (ADC)** and cloud client libraries to obtain credentials/tokens.

Two common authorization models:

1. **Direct resource access:** Grant IAM roles directly to the federated Kubernetes principal on the target resource.
2. **IAM service account impersonation:** Allow the KSA to impersonate a Google IAM service account (GSA) via an IAM binding, granting resource IAM roles to the GSA.

### 11.2. Workload Identity Pool and Principal Identity

Example **federated principal identifier** format with placeholders:

~~~text
principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/PROJECT_ID.svc.id.goog/subject/ns/demo/sa/orders-exporter
~~~

`PROJECT_NUMBER` and `PROJECT_ID` are distinct values; pool and subject must match the actual GKE project, namespace, and KSA. IAM bindings must sit at the **right scope** (e.g., bucket), not project root by default.

Expressing grant intent:

~~~text
Resource: gs://example-orders-reports
Principal: (the exact GKE federated principal above)
Role: roles/storage.objectViewer
~~~

This is illustrative, not a valid `gcloud` command. Never grant project-wide `roles/editor`/`roles/owner` to fix SDK errors.

### 11.3. IAM Service Account Impersonation

In the impersonation model, the KSA carries an annotation like:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-exporter
  namespace: demo
  annotations:
    iam.gke.io/gcp-service-account: orders-reader@example-project.iam.gserviceaccount.com
~~~

A matching IAM binding must permit the KSA principal to impersonate the GSA, typically granting `roles/iam.workloadIdentityUser` with the Google-supported member format, e.g.:

~~~text
serviceAccount:PROJECT_ID.svc.id.goog[demo/orders-exporter]
~~~

And the GSA receives only the required storage role on the target bucket. The annotation **alone** neither creates the binding nor grants bucket access.

### 11.4. Node Metadata Server and Cluster Modes

On **GKE Standard**, enable WIF for GKE on the cluster/node pools and ensure Pods schedule onto nodes running the GKE metadata server; on **Autopilot**, WIF for GKE is configured by the platform. Exact configuration fields, versions, and features change across releases; verify GKE documentation and live cluster settings before making changes.

**Never use a broad node service account as a fallback** for workloads; a Pod lacking proper WIF should be blocked rather than silently falling back to node credentials.

### 11.5. SDK Testing and Cloud Audits

Cloud client libraries invoke ADC via the metadata server and token exchange; test an authorized **GetObject** and an unauthorized bucket in a sandbox while inspecting cloud audits and the KSA. On 403, check principal mapping, IAM binding scope, GSA impersonation permissions, and enabled APIs before ever touching `roles/owner`.

### 11.6. Key Points to Remember

- **Never embed Google JSON service account private keys** in Pods when WIF is supported.
- Govern KSA names/namespaces and pool/source cluster trusts.
- Direct federated principals and GSA impersonation are **two distinct authorization paths**, not trivially interchangeable.
- The metadata server is an **identity delivery path** requiring both availability and access-control protection.

## 12. AKS: Microsoft Entra Workload ID and Federated Identity Credentials

### 12.1. AKS Flow

**Microsoft Entra Workload ID** on AKS pairs Kubernetes ServiceAccount tokens from the cluster's OIDC issuer, a **federated identity credential (FIC)** on a managed identity or app registration in Entra, and the Azure SDK to exchange tokens for Azure resource access tokens.

~~~text
AKS Pod using ServiceAccount demo/orders-exporter
           |
AKS OIDC issuer + projected token
           |  aud = api://AzureADTokenExchange
           |
Azure workload identity webhook injects token path + environment
           |
Azure SDK WorkloadIdentityCredential / DefaultAzureCredential
           |
Microsoft Entra token exchange
           |
User-assigned managed identity or app registration
           |
Azure resource RBAC/DataActions on scoped Blob/Key Vault/other resource
~~~

The cluster must have OIDC issuer and workload identity enabled per platform guidance, Entra must hold the federated credential, and workloads need the matching labels/annotations. Never assume creating a KSA alone suffices to call Azure APIs.

### 12.2. Federated Credentials Must Match Exactly

An identity association requires fields such as:

~~~json
{
  "issuer": "https://oidc.example.invalid/aks/cluster-a/",
  "subject": "system:serviceaccount:demo:orders-exporter",
  "audiences": ["api://AzureADTokenExchange"]
}
~~~

`issuer` in this JSON is fictional. In real setups, use the **exact AKS cluster OIDC issuer URL** published by the platform—preserving any trailing slash—exact namespace/KSA subject, and Entra token-exchange audience. The FIC lives on the managed identity/application bound to the real client/tenant.

### 12.3. ServiceAccount Annotation and Pod Label

~~~yaml
# Educational sample; client ID is a fake string with no real binding.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-exporter
  namespace: demo
  annotations:
    azure.workload.identity/client-id: "00000000-0000-0000-0000-000000000000"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-exporter
  namespace: demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-exporter
  template:
    metadata:
      labels:
        app: orders-exporter
        azure.workload.identity/use: "true"
    spec:
      serviceAccountName: orders-exporter
      containers:
        - name: app
          image: registry.example.invalid/team/orders-exporter@sha256:REPLACE_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            capabilities:
              drop: ["ALL"]
~~~

This manifest cannot deploy verbatim: client ID and image digest are placeholders and container commands are omitted. Label `azure.workload.identity/use: "true"` on the **Pod template** is used by the AKS workload identity webhook in the standard model; the ServiceAccount annotation selects the Azure client ID. **When deploying, inspect the webhook, Entra federated credential, tenant, token file injection, and SDK.**

### 12.4. Environment Variables the SDK May Receive

On supported AKS/SDK versions, the webhook typically injects variables like:

~~~text
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_FEDERATED_TOKEN_FILE
AZURE_AUTHORITY_HOST     # when required by platform
~~~

These are **metadata selecting credentials and token paths**, not long-lived cloud secrets. Never log **the token file's contents**. The Azure SDK supports `WorkloadIdentityCredential` and `DefaultAzureCredential`; with automatic credential chains, verify which principal is selected, because environment credentials or managed identities elsewhere can take precedence depending on library/version.

### 12.5. Scoping Blob Permissions

The federated identity reading blobs needs matching Azure RBAC, such as **Storage Blob Data Reader** at an acceptable storage account or container scope. Subscription-wide `Contributor` does not substitute for exact blob DataActions.

**Distinction:** Creating a federated identity credential defines **who can exchange tokens**, while role assignments on storage resources define **which resources can be read or written**.

### 12.6. Common AKS/Entra Errors

| Symptom | Check |
|---|---|
| Token file/env missing | Pod label, SA annotation, webhook/admission, Pod recreation after update |
| Entra token exchange reports mismatch | Exact issuer/subject/audience/tenant/client ID |
| Cloud API 403 | Data-plane Azure RBAC scope, role propagation, resource type |
| SDK selects node identity | Credential chain, `AZURE_*` env, metadata path |
| Token expired | Kubelet projection/refresh, SDK cache/refresh, clock |
| Wrong namespace receives identity | Pod create RBAC, KSA reference, FIC subject allowlist |

Never fix errors by creating a long-lived Service Principal client secret and abandoning federation when the goal is eliminating static cloud credentials; diagnose the root cause first.

## 13. Comparing AWS, Google Cloud, and Azure

| Attribute | AWS EKS IRSA | EKS Pod Identity | GKE WIF | AKS Entra Workload ID |
|---|---|---|---|---|
| Workload anchor | KSA | KSA + EKS association | KSA + GKE workload pool | KSA + AKS OIDC issuer |
| Identity exchange | OIDC web token→STS | Pod Identity Agent/association→temporary creds | GKE metadata server→Google IAM/STS | OIDC web token→Entra token exchange |
| Cloud trust/binding | IAM OIDC provider + role trust | `pods.eks.amazonaws.com` role trust + association | IAM principal or impersonation binding | Entra FIC + managed identity/app |
| Inside the Pod | Projected token + role env | Agent credential endpoint/env | ADC via GKE metadata server | Token file and `AZURE_*` env |
| Final resource authZ | AWS IAM role/resource policy | AWS IAM role/resource policy | Google IAM resource policy | Azure RBAC/resource DataActions |
| Key controls | Exact `iss/sub/aud` | Association admin+SDK+agent | Pool, KSA, IAM scope, metadata server | Exact `iss/sub/aud`, client ID, Pod label |
| Risk on Pod compromise | Role usable during session TTL | Role credentials/session | Federated principal/GSA access token | Managed identity access token |

**Do not homogenize implementations:** Each provider has distinct SDK contracts, injection mechanisms, identity metadata, audit fields, policy syntaxes, and support conditions. Compare only **security objectives** (short-lived / least privilege / issuer trust), never copying JWT audiences or role trusts from one cloud to another.

### 13.1. Cloud API Network Paths Differ

Some SDKs call public STS endpoints while others call node-local metadata servers or agents before reaching the cloud service. Default-deny NetworkPolicies can block DNS, metadata/agents, or token exchanges. When debugging, identify the real path via provider docs, approved flow logs, and **redacted** SDK logs—never open unrestricted outbound Internet.

### 13.2. Pod-Level Identity Scope Varies by Provider

IRSA/AKS place token files inside the Pod; EKS Pod Identity/GKE mediate through an agent/metadata server. In both models, a compromised Pod can **exercise cloud capabilities** even without obtaining a long-lived private key. Never promise that a metadata agent alone prevents token/credential abuse from an authorized compromised workload.

## 14. Container Workloads Outside Kubernetes

Workload identity does not strictly require KSA/OIDC. Containers running on managed compute can receive platform-issued identities per task, revision, or job without a Kubernetes ServiceAccount.

### 14.1. AWS ECS Task Roles

On Amazon ECS, a **task IAM role** lets application containers access AWS APIs with temporary credentials supplied by the ECS task credential endpoint. Distinguish:

- **Task role:** Application permissions when calling S3/SQS/DynamoDB.
- **Task execution role:** Permissions for the ECS agent/runtime to pull images from ECR or ship logs—not application rights.
- **EC2 instance profile/node role:** Host/instance permissions; never share across all tasks in place of task roles.

In ECS task definitions, attach a least-privilege task role; SDKs pull credentials via the ECS container credential provider. Never embed static `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` in images. Audit which role the SDK uses, networking, and cloud logs.

### 14.2. Google Cloud Run Service Identity

Cloud Run services/jobs use **service identities** (Google service accounts assigned to services/revisions/jobs); client libraries use ADC via the managed metadata server without embedding JSON keys. Anyone permitted to deploy or change service account identities can elevate runtime privileges, so control service deployments, IAM `actAs` permissions, and resource role scopes.

### 14.3. Azure Container Apps Managed Identity

Azure Container Apps supports managed identities (system-assigned or user-assigned depending on environment/feature tier). Applications use the Azure Identity SDK to fetch tokens via the platform identity endpoint. Do not apply AKS Pod labels/OIDC KSA semantics to Container Apps. Review managed identity assignments, revisions, SDK support, RBAC scopes, and container environment protections properly.

### 14.4. Jobs/CI Containers Outside Cloud Runtimes

CI/CD jobs, on-premises Kubernetes, HashiCorp Nomad, self-hosted runners, or VM containers can use OIDC federation supported by CI/identity brokers. Trust policies must constrain **repo/workflow/ref/environment/runner approvals** rather than accepting every workflow in an organization. Without a federation provider, use an authorized/audited short-TTL credential broker rather than copying long-lived service account keys.

### 14.5. Node Identity Differs from Container Identity

A container on a VM does not automatically get an isolated workload identity merely because the host VM has an instance role. If all containers share one instance metadata role, blast radius grows and attribution blurs. Use task/service/Pod identities where supported, while tightening node permissions and metadata reachability.

## 15. Credential Lifecycle and Refresh

### 15.1. Distinct Lifetimes

~~~text
Time t0: kubelet requests projected KSA token
Time t1: SDK exchanges token for cloud credentials
Time t2: app invokes cloud resource
Time t3: SDK refreshes expiring credentials
Time t4: Pod is deleted or cloud trust is revoked
Time t5: previously issued cloud session may expire/revoke under provider rules
~~~

**Never assume the KSA token's `exp` matches cloud STS credential expiry.** These are two distinct credentials with independent lifetimes and refresh paths; cloud sessions can outlive the source token or Pod deletion depending on provider/session revocation mechanics.

### 15.2. Automatic Rotation Does Not Remove App Responsibility

- SDKs must support credential providers and refresh properly.
- Apps must never read a token once and cache it indefinitely.
- With projected token files, libraries must re-read upon refresh instead of pinning stale contents.
- For long-lived streams/connections, verify how clients refresh and re-authenticate.
- Maintain clock synchronization and availability of provider token endpoints.
- Monitor token renewal failures rather than silently falling back to another credential.

### 15.3. KSA Tokens Are Not Assets to Commit

Never copy real KSA tokens into static `Secret` objects, Git repositories, CI artifacts, local laptops, or remote troubleshooting tools for off-Pod use. Doing so defeats short-lived ephemeral binding and widens exposure.

### 15.4. Evidence Without Exposing Tokens

Record issuer URL, **subject string from trusted policy sources**, expected audience, token expiry range (if needed), cloud principal ID, SDK provider type, and request correlation IDs; never print full JWTs, Authorization headers, or temporary secret keys.

### 15.5. Revocation Must Address Three Layers

1. **Prevent new exchanges:** Revoke cloud role trust, federation binding, or KSA association.
2. **Prevent new deployments:** Admission/RBAC blocks creating Pods under the compromised KSA/identity.
3. **Handle issued sessions:** Per provider support, evaluate session revocation, credential expiration, resource-level explicit denies, or network containment; never promise instant invalidation unless the backend supports it.

## 16. SDK Credential Chains and Metadata/IMDS

### 16.1. "No Secret in Manifest" Is Insufficient

AWS/Google/Azure SDKs traverse **credential discovery chains** covering environment credentials, shared configs, workload identity providers, and metadata/agents. If an app image carries leftover secret env vars or mounts host credentials, the SDK may **pick an unintended credential**.

| Credential source | Control |
|---|---|
| Static env access keys | Remove long-lived keys, run secret scanning and admission |
| Mounted cloud config files | Never mount `~/.aws`/`~/.config/gcloud`/`~/.azure` from hosts |
| KSA projected token | Exact KSA/audience/scope/TTL |
| EKS Pod Identity Agent / GKE metadata server | Proper node agent reachability and credential association |
| Node IMDS / instance profile | Narrow node role and restrict Pod access where needed |
| Developer local ADC | Never copy into production images/volumes |

### 16.2. Instance Metadata Service (IMDS) Is a Separate Path

On EC2, instance metadata can serve **instance profile credentials** whenever workloads can reach it via networking/policy. EKS IRSA **does not automatically block every Pod from reaching IMDS**; settings like `hostNetwork` alter access compared to normal Pods. Design minimal node IAM roles, EC2 IMDSv2, hop limits, and network policies matching your compute model; never alter production metadata settings without evaluating CNI, node agents, and workloads.

Azure and Google also run metadata endpoints/managed identity delivery with distinct protections and audiences. Never blindly copy `169.254.169.254` block rules from AWS onto GKE/AKS: some providers **rely on that metadata service to deliver legitimate workload identities**.

### 16.3. Verify Which Principal Was Actually Selected

In an authorized lab, use a **secret-free identity API** like AWS STS `GetCallerIdentity`, or check principal/role fields in cloud audits/provider tooling—never print tokens. On Google/Azure, verify via redacted SDK traces or cloud audit IDs; an identical `GetCallerIdentity` endpoint does not exist uniformly across every cloud.

**PASS** only when observed principal/role/session matches the approved mapping and a scoped test resource succeeds while an out-of-scope resource fails.

### 16.4. Dangerous Fallbacks

If federation fails yet requests succeed using node credentials or leftover env keys, that is a **security failure** despite zero app errors. Audits must detect unexpected principals and credential-chain fallbacks. Never grant broad static node roles to prevent production errors without documented exceptions and bounded IAM scopes.

## 17. Kubernetes RBAC, ServiceAccount Reuse, and Permission to "Use an Identity"

### 17.1. A KSA Is a Resource; Pods Select the KSA

A Deployment/Pod declares `spec.serviceAccountName`. Protecting `update serviceaccounts` is insufficient if an actor can still **create Pods using an existing KSA** in the namespace without platform/admission restrictions. Standard Kubernetes lacks a universal built-in `use serviceaccounts` RBAC verb matching cloud IAM `PassRole`; Pod/controller creation permissions in a namespace therefore demand close review.

### 17.2. Operational Permissions Matrix

| Kubernetes capability | Potential consequence |
|---|---|
| `create pods` in namespace | Can run workloads using namespace KSAs unless constrained by admission |
| `update deployments` | Can change image, command, `serviceAccountName`/volumes |
| `create jobs/cronjobs` | Can run short-lived Pods bound to cloud-role KSAs |
| `pods/exec` | Can execute code inside running Pods and exercise cloud credentials |
| `pods/ephemeralcontainers` | Debug containers can observe Pods depending on policies |
| `get secrets` | Can read Kubernetes Secrets; distinct from KSA token files yet an independent risk |
| `update serviceaccounts` | Can modify provider annotations/binding hints |
| `cluster-admin` | Can alter admission/RBAC and open broad identity paths |

**Platform dependence:** Exact impact of each capability varies with Pod Security/validating admission, node isolation, sidecar security contexts, and workload controller policies.

### 17.3. Recommended Per-Application Scoping

~~~text
Namespace: team-orders-prod
  KSA: orders-exporter-prod
  Cloud identity: orders-reports-readonly
  Allowed: approved reports objects
  Denied: secrets, DB admin, other teams, write/delete

Namespace: team-orders-staging
  KSA: orders-exporter-staging
  Cloud identity: sandbox-reports-readonly
  Allowed: non-sensitive test dataset
  Denied: production resources
~~~

Never share the same KSA/cloud role across dev/staging/prod for convenience. Separate issuers/trust pools where feasible and validate **namespace + cluster + environment** across both Kubernetes admission and cloud IAM policies.

### 17.4. Admission Guarding Identity Assignment

Using Kyverno/Gatekeeper/ValidatingAdmissionPolicy or a suitable policy engine, define intent such as:

~~~yaml
# Intent pseudocode, NOT policy-engine API syntax.
workloadIdentityPolicy:
  allowedServiceAccounts:
    - namespace: team-orders-prod
      workload: orders-exporter
      serviceAccount: orders-exporter-prod
      approvedImages:
        - registry.example.invalid/team/orders-exporter@sha256:APPROVED
  denyCrossNamespaceReferences: true
  preventUntrustedPodCreationUsingPrivilegedKSA: true
  protectIdentityAnnotations: true
  requireSignedImages: true
  prohibitUnapprovedHostMetadataAccess: true
~~~

**Note:** Core Kubernetes does not enforce a rule like this out of the box. Translate it to a supported engine, test with real allowed/denied cases, and verify the exact service-account identity bindings consumed by your cloud provider.

### 17.5. Image Pinning Alone Does Not Stop Impersonation

Even when admission enforces image digest A, an attacker can exploit a vulnerability inside that image or enter the Pod via `exec` if permissions allow. Combine runtime hardening, `allowPrivilegeEscalation: false`, dropped capabilities, read-only rootfs, egress controls, secret minimization, and minimal IAM permissions.

## 18. Multi-Tenancy, Namespaces, and Identity Confusion

### 18.1. A Single Namespace Does Not Automatically Form a Strong Trust Boundary

Workloads allowed inside one namespace can affect each other via networking, volumes, policies, and KSA reuse depending on setup. Mutually untrusted tenants must not share cloud-connected KSAs. Where strong isolation is required, separate namespaces with RBAC/admission, node pools, or dedicated clusters/identity pools per threat model.

### 18.2. Confused Deputy in Credential Brokers

An intermediary service exchanging credentials or calling cloud APIs on behalf of Pods must verify **caller identity** alongside **requested resource**, never trusting unauthenticated headers like `X-Service-Name: orders-exporter`. An endpoint handing out cloud tokens based on a self-asserted string becomes a confused deputy.

For identity brokers:

1. Verify caller tokens/connection identities against configured trust roots.
2. Enforce namespace, SA, cluster, tenant, and audience policies.
3. Never allow callers to arbitrarily pick admin roles.
4. Issue tokens with strictly approved expiries, audiences, and permissions.
5. Audit without logging sensitive token contents.

### 18.3. Colliding OIDC Subjects Across Two Clusters

Clusters A and B can both contain `system:serviceaccount:demo:orders-exporter`. If cloud trust skips checking the **issuer/pool source**, an attacker in cluster B could impersonate production workload A under overly broad trusts. Never treat `namespace + SA name` as a globally unique identity.

### 18.4. Namespace Deletion and Recreation

When trusts match `namespace/name`, a Kubernetes namespace/SA could be deleted and recreated with the same name. Deprovision cloud bindings **before or concurrently with** namespace teardown, requiring re-approval before reusing names. Some providers/modes support additional identity attributes, yet never assume Pod UID/SA UID validation across every trust policy.

### 18.5. Cross-Tenant Workload Scheduling

When multi-tenant Pods share nodes, a node compromise, host-network flaw, or runtime vulnerability can expose multiple identities. Isolate high-trust workloads onto dedicated node pools, patch kernels/runtimes, forbid `hostPath`/privileged daemonsets, and evaluate sandboxed runtimes where warranted. Workload identity never replaces host isolation.

## 19. Image Provenance, Runtime Attestation, and Cloud Identity

### 19.1. Three Uses of "Identity" Are Not Synonymous

| System | "Identity" verified |
|---|---|
| OCI signature | Who signed the image manifest digest |
| Build provenance | Which workflow/builder/source built the artifact per evidence |
| Kubernetes KSA | Which ServiceAccount the Pod is configured to use |
| Cloud federation | Which issuer/subject/audience or identity agent association the verifier trusts |
| Service mesh SPIFFE/mTLS | Service/workload peer identity in service-to-service connections |

A cloud SDK receiving KSA credentials **does not** prove the running image bytes were approved. A valid image signature **does not** prove the KSA cloud role is right or IAM is least-privilege.

### 19.2. Controlled Release Chain

~~~text
Reviewed source + lockfiles
  -> trusted build, SBOM, vulnerability scan
  -> signed image index/manifest digest
  -> admission verifies image + workload security context
  -> Pod deployed with approved KSA
  -> cloud trust maps KSA/issuer to scoped principal
  -> SDK uses intended credential provider
  -> cloud IAM authorizes exact resource action
  -> audit verifies actual identity and runtime Pod/imageID
~~~

This is defense in depth: if one layer fails, remaining layers limit blast radius. Never promise any single layer defeats full node compromise or compromised cloud IAM admin accounts.

### 19.3. Risk When Build Pipelines Hold Cloud Credentials

CI must never bake runtime credentials into image layers, Docker build `ARG`/`ENV`, or artifact attestations. Build/push pipelines can use a **dedicated CI identity** (workflow/ref-scoped OIDC federation); production Pod identities must remain **distinct** from CI identities rather than sharing one admin principal across build and runtime.

### 19.4. Mutable Tags and Identity Binding

If a Deployment allows `:latest` while its KSA holds production bucket permissions, a supply-chain compromise can swap binaries under the same cloud identity. Pin image digests, verify signatures/provenance, restrict who edits Deployments/KSAs, and audit resolved runtime `imageID`s post-rollout.

## 20. SPIFFE/SPIRE, mTLS, and Cloud Federation: Where Do They Intersect?

### 20.1. SPIFFE ID Is a Trust-Domain Workload Identity

SPIFFE defines identity URIs such as:

~~~text
spiffe://prod.example.invalid/ns/orders/sa/orders-exporter
~~~

SPIRE attests nodes/workloads and issues SVIDs (X.509 or JWT per workload API/profile). These primarily provide **service-to-service authentication**, such as mTLS between API and DB or identity-based service mesh authorization.

### 20.2. Never Assume Cloud IAM Trusts SPIFFE IDs Automatically

Cloud providers issue credentials only for configured and supported identity sources/trust providers. An identity broker or federation setup can be built to trust SPIFFE JWT-SVIDs, yet **AWS/GCP/Azure SDKs do not automatically exchange a SPIFFE ID for cloud tokens out of the box**. Verify adapter/trust support and audience/subject mappings explicitly.

### 20.3. Distinguishing Two Objectives

~~~text
orders-api --(SPIFFE mTLS)--> orders-db
     |
     +--(KSA/Cloud WIF)--> cloud object storage
~~~

mTLS identity authenticates **peers in application connections**, whereas cloud identity authorizes cloud service calls. A system can use both while governing their trust roots, key lifetimes, identities, and policies independently.

### 20.4. Node Attestation Does Not Guarantee an Uncompromised Binary

A valid SVID or keyless token issued to a workload on an attested node can still be **abused by an exploited process**. App security, runtime constraints, scoped identity permissions, and incident controls remain essential.

## 21. Networking: Egress, STS, and Metadata Endpoints

### 21.1. Default-Deny Networking Can Break Credential Paths

In Kubernetes, default-deny egress can block an application from reaching:

- DNS required to resolve identity/cloud API endpoints.
- AWS STS endpoints/VPC endpoints under IRSA.
- The GKE metadata server or node-local identity agents.
- Azure Entra token endpoints under AKS WIF.
- Target cloud resources themselves (S3/GCS/Blob).

**Never open `0.0.0.0/0:443` indiscriminately** just to clear authentication failures. Identify the **exact credential path for your provider/mode**, allowlist destinations/ports per CNI/proxy capabilities, and verify out-of-scope destinations remain blocked.

### 21.2. Internal Networking of Identity Agents

EKS Pod Identity Agent and the GKE metadata server can use special node-local endpoints/IPs. Standard Pod-selector NetworkPolicies do not always treat traffic to host/agent endpoints identically across CNIs. Check Kubernetes `hostNetwork`/host-endpoint policies, eBPF/iptables NAT, and cloud firewalls; never blindly copy node IMDS deny rules onto every WIF mode.

### 21.3. DNS and Proxies

Credential brokers may require egress through corporate proxies. SDKs must handle proxy settings, trusted CA certs, `no-proxy` for node-local metadata endpoints (if provider-required), timeouts/retries, and secret redaction. Never fix proxy TLS errors by disabling TLS verification or trusting arbitrary JWT issuers.

### 21.4. Metadata Theft and SSRF

Server-Side Request Forgery (SSRF) or app RCE can let attackers hit metadata endpoints from inside reachable Pods. Even with dynamic workload identity, endpoints still serve tokens **for the authorized Pod itself**, meaning a compromised Pod retains its cloud reachability. Limit cloud IAM, harden apps against SSRF, enforce tailored network policies, apply metadata controls, and maintain cloud audits.

### 21.5. Measure Egress Before Blocking

Before enforcing policy changes, collect approved token-free flow metadata: provider DNS names/cloud IP ranges, TCP destinations, certificate hostnames, error types, and principals from cloud audits. Afterward, verify:

1. Valid workload → identity exchange **PASSES**.
2. Valid workload → approved resource action **PASSES**.
3. Unrelated workload → same cloud role **DENIED**.
4. Valid workload → out-of-scope resource action **DENIED**.
5. Unauthorized metadata/node identity paths **DENIED** or controlled per architecture.

## 22. Systematic Troubleshooting

### 22.1. Eight-Step Diagnostic Sequence

1. **Which Pod?** Namespace/Pod UID, ServiceAccount name, node, image digest.
2. **Which identity mode?** AWS IRSA/EKS Pod Identity, GKE WIF direct/GSA impersonation, AKS Entra WIF, ECS task role, Cloud Run service identity, etc.
3. **Is token/agent available?** Is the provider's projected token/metadata agent path present? Never print contents.
4. **Claims/trust?** Exact issuer, subject, audience, expiry, and cloud association/FIC/trust role.
5. **SDK provider?** AWS web identity vs. container provider; Google ADC; Azure `WorkloadIdentityCredential`/`DefaultAzureCredential`.
6. **Network reachability?** DNS/STS/metadata endpoints/proxy/TLS/clocks.
7. **IAM permissions?** Did STS exchange succeed while the resource action was denied separately?
8. **Audit?** Does the cloud principal observed match the KSA/role/binding with zero fallback, and do negative tests pass?

### 22.2. Similar Symptoms with Different Root Causes

| Symptom | Possible cause | Safe verification |
|---|---|---|
| "No credentials found" | Missing token injection, unsupported SDK, wrong env | Pod annotations/labels, SDK version, path exists (never `cat` token) |
| "InvalidIdentityToken" | Wrong issuer/aud/signature/trust | Compare cloud provider/trust fields against approved config |
| "Token expired/not yet valid" | Clock skew, kubelet refresh, SDK cache | Time sync, token projection/refresh telemetry |
| "AccessDenied assuming role" | Wrong AWS trust `sub/aud` or EKS association | IAM trust/association audit, Pod KSA |
| "403 on bucket/blob" | Federation PASSED yet IAM resource DENIED | Observed principal, role/resource policy and scope |
| "Works on one node only" | Node agent/node pool/metadata policy divergence | Node-level agent health, placement, policy |
| "Works locally, not in Pod" | Local developer creds vs. Pod ADC | Inspect selected credential provider; remove static fallbacks |
| "Same role used by unrelated Pod" | Shared KSA/over-broad trust/Pod create RBAC | Audit Pod SA usage and namespace access |
| "SDK assumes node role" | IMDS fallback/shared files/env chain | Redacted SDK credential diagnostics, node IAM reachability |
| "Still fails after rotation" | Old sessions/cache, webhook injection only at Pod creation | Confirm Pod recreated/reconciled, token refresh, role binding |
| "Unexpected 401 after deploy" | Wrong audience or token issuer version | Exact platform token target, SDK-supported audience |
| "Cloud audit lacks KSA name" | Incomplete provider audit fields/tracing correlation | Correlate role session/timestamps/Pod UID via separate telemetry |

### 22.3. Never "Fix" Errors with Static Keys

If an SDK loses credentials after an update, dropping a long-lived access key into a Kubernetes Secret may "make the app work" while breaking identity boundaries, masking IAM policy errors, and introducing persistent exposure. Reserve break-glass credentials solely for approved workflows with tiny scopes/TTLs, auditing, and revocation plans; fix the actual federation/SDK/agent issue instead.

### 22.4. STS Succeeds Yet Resource Access Fails

This is often **the intended security behavior** for out-of-scope requests. Always run deliberate out-of-scope negative tests proving IAM denies them. Never elevate roles to owner/contributor/admin just because a negative test returns 403.

## 23. Designing Kubernetes and IaC Under the Principle of Least Authority

### 23.1. Separating Three Configuration Layers

| Layer | Managed resources | Who should review? |
|---|---|---|
| Kubernetes | Namespace, KSA, Deployment/Pod, admission/RBAC | Platform + application owner |
| Identity federation | OIDC issuer, AWS IAM trust/association, Google IAM binding, Entra FIC | Cloud security/IAM + platform |
| Resource authorization | S3 policy, Google Cloud IAM bucket, Azure Blob RBAC | Cloud resource/data owner |

A code review inspecting only a Kubernetes Deployment cannot verify final permissions are minimal; a cloud IAM review missing image digests, Pod create RBAC, or host privileges misses Kubernetes escalations. **Reviews must link all three layers** with clear owners and immutable release/change records.

### 23.2. IaC May Define Identity Trusts, Never Tokens

Use Terraform/Pulumi/CloudFormation/Bicep/Helm/GitOps per organizational tooling to manage roles/trusts/bindings, namespaces/ServiceAccounts, and resource policies. Never check in service account JSON private keys, access keys, or KSA JWTs. Protect IaC state (which can contain sensitive values), reviewer permissions, and CI identities.

### 23.3. Illustrative Policy Intent

~~~yaml
# PSEUDOCODE for security review, NOT a Terraform/Kubernetes schema.
application: orders-exporter
environment: production
image:
  digestPinned: true
  signer: approved-release-workflow
workload:
  cluster: cluster-prod-a
  namespace: orders-prod
  serviceAccount: orders-exporter
  forbidden:
    - privileged
    - hostNetwork
    - hostPathRuntimeSockets
    - broadApiRbac
cloudFederation:
  issuer: exact-approved-issuer
  audience: provider-specific-audience
  subject: exact-ksa-principal
  cloudPrincipal: orders-reports-readonly
cloudPermissions:
  actions: [object.read]
  resources: [approved-report-prefix]
  denyOtherResources: true
controls:
  automaticCredentialRefresh: true
  doNotLogTokens: true
  restrictMetadataFallback: true
  requireAllowedAndDeniedTests: true
~~~

**Note:** Fields like `denyOtherResources` express intent; actual cloud IAM uses provider-specific allow/deny inheritance and conditions. This template cannot be applied directly; translate it into provider-specific IaC and test effective access.

### 23.4. Security Change Governance

Flag these edits as **security-sensitive**:

- Adding/modifying trust issuers, audiences, or subject wildcards.
- Changing KSA annotations, Pod `serviceAccountName`, or workload identity labels.
- Creating EKS Pod Identity associations, GSA impersonation, or Entra federated credentials.
- Widening cloud IAM from bucket-level to project/account/subscription-level.
- Granting admin/role impersonation/STS credential broker rights.
- Altering node roles/metadata access, Pod security profiles, or `hostNetwork`.
- Modifying admission policies to allow untrusted workloads to pick cloud-privileged KSAs.
- Switching from digest-pinned images to mutable tags, or disabling signed-image verification.

Require appropriate reviewers, document before/after trust graphs and owners, require allowed/denied tests, maintain rollback plans, and alert on policy drift.

### 23.5. Never Share One Principal Across CI and Runtime

~~~text
CI release identity:
  can build, attest, sign, push approved image (scoped)
  cannot read production customer dataset

Runtime orders-exporter identity:
  can read specific reports objects
  cannot push images, edit IAM roles, sign releases

Platform deployment identity:
  can update approved workload manifests
  cannot exfiltrate broad cloud secrets
~~~

Separation of duties prevents a single credential leak from becoming a full supply-chain compromise.

## 24. Runtime Protection: Token Files, Filesystems, Nodes, and Debugging

### 24.1. Inside the Container

Run non-root, drop Linux capabilities, set `allowPrivilegeEscalation: false`, use read-only rootfs with `tmpfs`/`emptyDir` strictly where needed, enable seccomp/LSM, and avoid unauthenticated debug listeners. Never mount workload projected tokens into sidecars or ephemeral containers unnecessarily.

Remember that an app process calling a cloud SDK **normally must be able to read its own credentials**. No mount flag hides a readable token from a compromised application process; IAM permissions, short TTLs, and auditing form the next defense layers.

### 24.2. Node-Level Attack Surface

Privileged DaemonSets, RW `hostPath`, runtime sockets, `hostNetwork`, and cloud metadata endpoints expose paths to kubelet/token files or node roles. Restrict node admin/root, keep OS/kernel/CRI patched, isolate node pools by trust domain, and enforce network/metadata protections.

### 24.3. Log Hygiene

Never log:

- Full `Authorization: Bearer ...` headers.
- KSA JWTs or reconstructible truncated tokens.
- AWS temporary `SecretAccessKey`/`SessionToken`.
- Google/Azure OAuth access tokens or federation token files.
- Unredacted Cloud SDK credential debug dumps.

Permitted to retain: **non-reconstructible hashes/correlation IDs**, provider type, cloud principal/role ARN, action/resource, policy version, error category, and timestamp.

### 24.4. Debugging Requires Least Privilege

`kubectl exec` into production Pods or spawning ephemeral debug containers can expose the workload's identity to the operator. Limit to authorized staff via break-glass auditing, scope to exact namespace/Pod, and avoid `cat /var/run/secrets/.../token`. Check **file existence/type/permissions** without printing contents.

### 24.5. Do Not Confuse Metadata Controls with Disabling Identity

Some cloud WIF deployments rely on node-local metadata/agents; blocking all metadata IPs can break credential refresh. Design **accurate network boundaries** separating node identity from workload identity, test pre-rollout, and monitor both negative and positive cases.

## 25. Audits, Metrics, and Evidence of Actual Identity Usage

### 25.1. Audit Sources

| System | Evidence to correlate |
|---|---|
| Kubernetes API | Pod/Deployment/Job `serviceAccountName`, KSA edits, RBAC, admission decisions |
| CI/CD/GitOps | Commit/approver, image digest, IaC trust binding changes |
| AWS | CloudTrail STS/role assumption/service events, IAM role trust changes, EKS association logs |
| Google Cloud | Cloud Audit Logs for IAM/tokens/service account impersonation and resource access per logging config |
| Azure | Entra sign-in/token exchange telemetry and Azure Activity/Resource Logs by resource type |
| Host/CNI/runtime | Node/Pod placement, `imageID`, metadata egress, runtime secret access anomalies |
| Cloud resource | S3/Cloud Storage/Blob access logs and authorization decisions per enabled logging state |

**Never promise every provider captures all data-plane reads at default logging levels.** Bucket/object data events often require explicit opt-in with distinct cost, retention, and latency trade-offs; configure per threat model.

### 25.2. Correlation Keys

~~~text
timestamp:           <UTC-RFC3339>
cluster+namespace:   <cluster-ID / namespace>
pod+node:            <Pod UID / Node UID>
serviceAccount:      <KSA name>
image identity:      <index / manifest digest, observed imageID>
identity provider:   AWS IRSA | EKS Pod Identity | GKE WIF | AKS Entra WIF
issuer+subject:      <trusted policy references, no token>
cloud principal:     <role/identity ID>
cloud action:        <API action>
cloud resource:      <resource ID, classified>
decision:            ALLOW | DENY | UNKNOWN
request correlation: <request ID/session ID>
policy version:      <trust/IAM/admission revisions>
~~~

Cloud role session records might omit Pod UID or image digest directly. Correlate across Kubernetes, deployment, node logs, and cloud request timestamps/session tags **where provider-supported**; mark `UNKNOWN` when evidence is lacking rather than guessing from role names.

### 25.3. Actionable Alerts

- Cloud role/session invoked from an unexpected environment, region, or IP outside workload paths.
- Production role invoked from an unapproved namespace or cluster.
- KSA annotation, federation binding, or cloud IAM trust altered outside change windows.
- Node metadata role used by an application workload configured for IRSA/WIF.
- Sudden spike in STS token exchanges, failure/deny spikes, or expired-token loops.
- Cloud IAM policy widened beyond baseline or unapproved role impersonation chains.
- New Pod running an unapproved image under a cloud-connected KSA.
- Cloud resource API denials/allows on buckets/objects outside intended datasets.
- Federated credentials used unusually long after Pod deletion relative to session TTL.

### 25.4. Threat-Model SLIs/SLOs

| Metric | How to measure |
|---|---|
| Workload identity coverage | Percentage of cloud-connected Pods using short-lived provider identities over static keys |
| Correct principal rate | Percentage of audited accesses matching expected bound cloud principals |
| Static key exposure count | Count of runtime images/manifests holding policy-violating static cloud credentials |
| Trust binding drift | Unapproved changes to `issuer`/`sub`/`aud`/associations |
| Privileged KSA reuse | Count of namespaces/controller identities able to launch Pods under cloud-connected KSAs |
| Stale credential rate | SDKs presenting expired, mismatched, or unknown provider credentials |
| Time to revoke trust | Incident decision → unable to exchange new tokens across providers |
| Residual issued session exposure | Duration/risk of already-issued active cloud sessions |
| Denied-outside-scope tests | Pass rate of negative IAM denial tests |
| Identity delivery availability | Token exchange/metadata agent success rate, latency, refresh failures |

Avoid imposing universal SLO numbers across all organizations; weigh provider quotas/availability, uptime targets, data sensitivity, and incident severity.

## 26. Runbook: Exposed Token, Over-Broad Trust Policy, or Compromised Pod

### 26.1. Incident Classification

| Incident type | First priority |
|---|---|
| Projected JWT copied | Token audience/expiry, cloud exchange logs, affected KSA/Pod |
| Temporary cloud credentials leaked | IAM session impact, action/resource access, possible revocation |
| IAM trust `sub/aud` too broad | Tighten trust, audit assumed roles, block actor from creating new workloads |
| KSA annotation/Pod identity association altered | Kubernetes/IAM audit, revert change, admission policy |
| Node IMDS role abused | Node access/metadata network, node IAM grants, host compromise |
| ServiceAccount reused by rogue Pod | RBAC/admission, Pod/inventory isolation, cloud role mapping |
| Cloud resource permissions too broad | Least-privilege resource policy, data exposure review |
| SDK falls back to static/node key | Credential provider chain, secret rotation and token delivery |

### 26.2. Response Sequence

1. **Confirm principal:** KSA, cluster/issuer, cloud identity, action/resource, and token/session correlation from logs.
2. **Preserve evidence:** GitOps/IaC diffs, admission/RBAC events, cloud STS/audits, Pod `imageID`s, node metadata accesses, request IDs.
3. **Reduce exposure:** Temporarily block sensitive IAM actions/resources, stop compromised Pods/rollouts, or isolate egress per incident commander.
4. **Prevent new identity issuance:** Revoke/tighten role trusts/FICs/associations, revoke attacker Pod-creation rights for the KSA, lock exposed cloud IAM admin paths.
5. **Handle active sessions:** Per provider capabilities, apply session revocation, credential expiry waits, explicit resource denies, and residual access tracking; never assume Pod deletion immediately revokes STS credentials.
6. **Assess cloud activity:** Bucket reads/writes, downloaded objects, key/secret accesses, cross-account role assumptions, data-event audit coverage.
7. **Verify supply chain:** Image digest, CI provenance, source, release signature, and running deployment.
8. **Clean recovery:** Rebuild images as needed, patch vulnerabilities, deploy minimal KSA/role bindings, update IAM/resource policies.
9. **Canary deploy:** Verify allowed action + denied cross-resource/subject + SDK credential source, then roll out.
10. **Finalize:** Confirm zero unauthorized identity use, remaining issued sessions handled, old credentials/bindings revoked, and logs/alerts active.
11. **Postmortem:** Root cause, IAM/admission gaps, MTTR, owner, action items, expiries/reviews.

### 26.3. Never Destroy Evidence

Never delete Pod logs, cloud audits, or cloud resource snapshots before preserving evidence. Never paste JWTs/keys into tickets so someone else can "re-test." Use restricted forensic stores with masking/redaction.

### 26.4. Incident Decision Record Template

~~~text
incident_id:         <ticket>
incident_owner:      <role/team>
time_utc:            <RFC3339>
cluster+namespace:   <context>
workload:            <Pod UID / image digest>
KSA:                 <name>
cloud_binding:       <issuer, subject, role/managed identity ID>
cloud_access:        <actions + resource scope>
compromise_window:   <bounds/uncertainty>
known_sessions:      <audit references only>
containment:         <approve/deny/rollback actions>
pending_revalidation:<which resources/sessions?>
evidence:            <restricted links>
verification:        <allowed/denied tests and timestamps>
expiry/review:       <date/owner>
~~~

### 26.5. When Is Rotating the OIDC Issuer Signing Key Unnecessary?

If only **one Pod** was compromised and its token stolen with zero evidence the cluster issuer's private key leaked, rotating the cluster-wide Kubernetes ServiceAccount signing key causes massive disruption without fixing an over-broad cloud IAM role. Prioritize revoking trust/access for the affected workload, handling sessions, and patching the root cause; rotate issuer keys only when evidence/risk assessments demand it under a platform plan.

## 27. Three Scenarios Requiring Distinct Decisions

### 27.1. Scenario A — Pod Compromised While Federation Worked as Designed

KSA `orders-exporter` maps properly to an IAM role allowing only `GetObject` on the reports bucket. An attacker exploits app RCE to read the projected token or invoke the SDK.

**Conclusion:** Federation **worked as designed**, yet the attacker abused the Pod's granted permissions. Patch/redeploy the app, tighten bucket/object scope and data exposure, temporarily block the role/tokens per incident plan, and audit cloud object reads. Never claim "because WIF is enabled, tokens cannot be abused."

### 27.2. Scenario B — Trust Policy Opens a Namespace-Wide Wildcard

An IAM role trust accepts `system:serviceaccount:demo:*` across any KSA in `demo`. A developer permitted to create Jobs in that namespace runs another Pod to read report data.

**Conclusion:** This is an **identity-source authorization failure**, not a JWT signing bug. Narrow cloud trust to the exact subject, restrict Pod/Job creation and KSA annotation edits, isolate production KSAs, and audit assumed-role sessions and accessed data.

### 27.3. Scenario C — Workload Identity Unconfigured Yet SDK Uses Node Role

A production Pod misses its webhook label or its node agent is down. The AWS SDK pulls credentials from node instance metadata carrying `s3:*`, so the app continues functioning.

**Conclusion:** "App works fine" **does not mean security PASS**. Node identity fallback widens the blast radius. Minimize node instance roles/metadata access, fix injection/SDK configs, audit observed principals, and add canary tests requiring the exact intended role. Never mask errors with static keys.

## 28. Practical Labs and Verification (Labs A–O)

> **General Rules:** Labs use **fictional principals/resources, fake token payloads, or authorized cloud/Kubernetes sandboxes**. Never create production IAM roles, federated credentials, EKS associations, or service account bindings. Never print or paste real JWTs, AWS session tokens, Google/Azure access tokens, kubeconfigs, or secret keys. Placeholder YAML/JSON fragments cannot be applied verbatim. **Negative tests** attempt access against an out-of-allowlist test resource—not scanning unrelated accounts/resources or attempting unauthorized privilege escalation.

### Lab A — Classifying Authentication, Federation, and Authorization

Given 5 hypothetical requests:

| Case | JWT signature/issuer | Audience/subject | Cloud resource permission |
|---|---|---|---|
| A | Valid | Exact match | Has `object.read` |
| B | Valid | Wrong audience | Has `object.read` |
| C | Untrusted issuer | Matching KSA name from different cluster | Has `object.read` |
| D | Valid | Exact match | Only `object.read`; requests `object.delete` |
| E | Valid | Exact match | Out-of-scope bucket |

**Task:** For each case, mark token exchange PASS/DENY and cloud API action PASS/DENY. Separate issuer/trust failures, subject/audience failures, and resource IAM failures.

**Answers:** A passes both; B/C must DENY at trust/exchange; D/E exchange may PASS while cloud authorization DENIES. Signature PASS never implies permission for arbitrary actions/resources.

### Lab B — Reading Claims of a *Fake* JWT Without Calling It Verification

Illustrative payload:

~~~json
{
  "iss": "https://issuer.example.invalid/cluster-prod-a",
  "sub": "system:serviceaccount:orders-prod:orders-exporter",
  "aud": ["sts.amazonaws.com"],
  "exp": 1893456000
}
~~~

Cloud trust allows only that exact issuer, audience, and subject. A second JWT carries `sub=system:serviceaccount:orders-dev:orders-exporter`; a third carries `aud=["https://kubernetes.default.svc"]`.

**Questions:**

1. Which JWT holds matching claims eligible for *consideration*?
2. Why does a JSON payload alone not prove the signature?
3. Should a real JWT ever be pasted into a public online JWT decoder?
4. If `exp` is in the future yet the signing key was revoked, what should the verifier do?

**Answers:** Only the first payload matches expected claims, yet all three are unverified JSON. Never send real tokens to external decoders, and verifiers require valid signatures/trust roots plus current trust policy; future `exp` alone never guarantees validity.

### Lab C — Pod KSA and Pod Creation Permissions

Educational manifest:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: reports-reader
  namespace: demo
---
apiVersion: v1
kind: Pod
metadata:
  name: reports-reader-lab
  namespace: demo
spec:
  serviceAccountName: reports-reader
  containers:
    - name: app
      image: registry.example.invalid/team/report-reader@sha256:REPLACE_DIGEST
~~~

**Tasks:**

1. Which KSA is selected? Is the ServiceAccount resource a user, IAM role, cloud credential, or simply a workload identity anchor?
2. Why does IAM federation still not work after applying only these two resources?
3. If an actor holds `create pods` in `demo`, can they create another Pod using KSA `reports-reader` without admission constraints?
4. List three controls mitigating KSA reuse.

**Answers:** The Pod selects KSA `demo/reports-reader`; cloud bindings + provider injection/agent + IAM policies are still needed. `create pods` generally risks KSA impersonation without policy guardrails; restrict RBAC, enforce SA/image admission, and isolate namespaces.

### Lab D — Reviewing AWS IRSA Trust Policy and IAM Permissions

Given trust condition:

~~~json
{
  "Condition": {
    "StringEquals": {
      "oidc.eks.example-region.amazonaws.com/id/EXAMPLE:aud": "sts.amazonaws.com"
    },
    "StringLike": {
      "oidc.eks.example-region.amazonaws.com/id/EXAMPLE:sub": "system:serviceaccount:demo:*"
    }
  }
}
~~~

This is strictly a **hypothetical fragment**, not a complete IAM role trust policy.

**Tasks:**

1. State exactly which subjects this wildcard trusts.
2. Rewrite it for exact subject `demo/reports-reader` (no AWS API calls needed).
3. Distinguish `sts:AssumeRoleWithWebIdentity` in IRSA from `s3:GetObject` in resource/permission policy.
4. If SDK `GetCallerIdentity` returns the node IAM role, when must you mark the test FAIL?
5. Why should an S3-reading IAM role restrict object ARNs rather than `*`?

**Answers:** Wildcard trusts any KSA in namespace `demo` (assuming matching issuer/aud and role assumptions), risking KSA impersonation. Use `StringEquals` on the exact subject and minimal permissions on `arn:aws:s3:::example-reports/approved/*`. Node fallback fails whenever architecture mandates the IRSA principal.

### Lab E — Distinguishing EKS Pod Identity from IRSA via Control-Plane Evidence

Two configurations:

~~~text
Mode X:
  KSA annotation eks.amazonaws.com/role-arn
  IAM role trust Principal Federated = cluster OIDC provider
  STS AssumeRoleWithWebIdentity

Mode Y:
  EKS Pod Identity association: cluster/namespace/SA -> role
  IAM role trust Service = pods.eks.amazonaws.com
  Node Pod Identity Agent and SDK container credentials
~~~

**Questions:**

1. Which technologies are Mode X and Mode Y?
2. For Y, does adding an annotation like X create an association?
3. Who is allowed to create associations; why do `iam:PassRole`/EKS IAM permissions matter?
4. If Y's agent is not running on a node, does the app automatically fall back to IRSA?
5. Why must you check the SDK credential source before altering IAM?

**Answers:** X=IRSA, Y=EKS Pod Identity. The two models do not interchange automatically; Pod Identity associations must be created/governed and both agent and SDK paths must work. Any fallback must be checked against policy before being allowed.

### Lab F — GKE Workload Identity Federation: Direct or Impersonation?

An app in namespace `demo`, KSA `reports-reader`, GKE project `project-sandbox-a`. Two proposals:

~~~text
A. Grant roles/storage.objectViewer on sandbox bucket to federated principal
   principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/
   workloadIdentityPools/PROJECT_ID.svc.id.goog/subject/ns/demo/sa/reports-reader

B. Annotate KSA with GSA email; grant KSA impersonation on GSA;
   grant GSA roles/storage.objectViewer on bucket.
~~~

**Tasks:**

1. Identify direct WIF vs. GSA impersonation.
2. In B, why is the annotation alone insufficient?
3. If `PROJECT_NUMBER` is mistakenly replaced with `PROJECT_ID`, what error/risk arises?
4. When is creating a dedicated GSA unnecessary if the resource IAM already supports the direct principal?
5. How do you negative-test an out-of-scope bucket without accessing sensitive data?

**Answers:** A=direct federated principal, B=GSA impersonation using `roles/iam.workloadIdentityUser` and resource grants. Exact project pool/namespace/KSA and IAM scopes are required; test reading a synthetic object in an authorized test bucket and an unauthorized sandbox bucket, confirming 403.

### Lab G — Azure AKS Workload Identity: Issuer/Subject/Audience

An AKS service uses:

~~~text
Federated identity credential:
 issuer   = exact AKS OIDC issuer
 subject  = system:serviceaccount:demo:reports-reader
 audience = api://AzureADTokenExchange

KSA annotation:
 azure.workload.identity/client-id = <managed-identity-client-id>

Pod template label:
 azure.workload.identity/use = "true"
~~~

**Tasks:**

1. If the Pod lacks the label, how can token injection break?
2. If the FIC subject is `system:serviceaccount:staging:reports-reader`, what is the expected exchange result?
3. Why does an FIC PASS still not grant Blob access?
4. Compare `Storage Blob Data Reader` against subscription-wide `Contributor`.
5. `DefaultAzureCredential` encounters an env client secret from a legacy deployment; what must be checked?

**Answers:** Label/webhook injection must match mode; subject mismatch triggers DENY; FIC establishes identity trust while Azure RBAC data roles govern authorization. Remove static client secrets via change control and verify the SDK picks `WorkloadIdentityCredential` rather than an unintended identity.

### Lab H — SDK Credential Chain: Why Does the App Succeed When Federation Is Broken?

An EKS Pod runs KSA `orders-exporter`, yet cloud audits show requests signed by the **node instance profile**:

~~~text
Expected:
  IAM role: orders-reports-readonly
Observed:
  IAM role: eks-worker-node-role
Result:
  S3 GetObject succeeded
~~~

**Tasks:**

1. Is functional success a security PASS?
2. List credential sources that can cause fallbacks: env/static files/IMDS/SDK providers.
3. Describe how to verify the principal via API/cloud audit without printing secrets.
4. Propose minimal node IAM and metadata restrictions.
5. Write a CI/observability test detecting principal mismatches.

**Answers:** Security FAIL because the observed principal violates trust design. Constrain node roles and fallbacks, fix IRSA injection/SDK, verify exact KSA→IAM role, and ensure cloud resource access returns DENY for unapproved principals. Never grant broad node admin roles to mask outages.

### Lab I — Separating Staging and Production Identities

Given:

~~~text
Cluster dev:  namespace orders, KSA reports-reader
Cluster prod: namespace orders, KSA reports-reader
Cloud trust:  "all serviceaccount orders/reports-reader"
Bucket prod:  customer-data
~~~

**Questions:**

1. Can subject strings collide between two clusters?
2. Which fields must distinguish cluster trusts?
3. If the dev cluster allows free Pod creation, what is the impact of a wildcard issuer?
4. Propose separate bindings and IAM resources for dev vs. prod.
5. When the prod namespace is deleted and recreated with the same name, what must be reviewed?

**Answers:** Subjects can collide; distinguish issuer/pool/account/tenant alongside exact KSA and environment IAM. Dev must only reach sandbox roles/datasets; prod roles must never trust dev issuers. Recreating namespaces/KSAs requires deprovisioning/re-approving cloud bindings.

### Lab J — IAM Resource-Level Negative Tests

A workload permission intent:

~~~text
Allowed: Object read on approved bucket /reports/public-approved/*
Denied: Object delete on same bucket
Denied: Any read on another team's restricted bucket
Denied: Cloud IAM role modification
~~~

**Tasks:**

1. Design synthetic objects across two test resources without touching production datasets.
2. Build a table with one allowed test and three denied tests specifying exact actions.
3. If a read fails due to bucket policy, why not escalate to project/account owner?
4. With cloud KMS encryption, when does the app also need key permissions?
5. Specify exact evidence to record (principal ID, resource, action, status, request ID).

**Guidance:** Only `GetObject` on the approved prefix PASSES; delete, cross-bucket reads, and IAM mutations DENY. Adjust exact resource/identity policies per need; grant KMS permissions only when the encryption model requires it—never wildcards for generic errors.

### Lab K — Metadata Endpoints and NetworkPolicy

A cluster enforces default-deny egress; an operator proposes:

~~~text
Block all traffic to node metadata endpoints everywhere.
Allow 0.0.0.0/0:443 when SDK cannot obtain token.
~~~

**Tasks:**

1. Why can both absolute rules be wrong on GKE WIF or EKS Pod Identity?
2. Identify identity mode paths: public/VPC cloud STS endpoints vs. node-local agents.
3. Design a sufficient allowlist for DNS, identity exchange, and resource APIs.
4. Add negative tests blocking arbitrary external egress and node instance profile fallbacks.
5. If CNI NetworkPolicy does not govern host-endpoint traffic, what additional layer is needed?

**Answers:** Identity metadata/agent endpoints may be legitimate and required. Allow exact endpoints/protocols per CNI/provider docs, restrict cloud IAM, secure host/node metadata paths separately, and verify real flow logs. Never open broad Internet egress or blindly block metadata without verifying provider mode.

### Lab L — Token Refresh and Pod Deletion

Hypothetical timeline:

~~~text
10:00 KSA JWT issued, expires at 11:00.
10:05 Cloud STS temporary session issued, expires at 11:05.
10:30 Pod is deleted due to incident.
10:35 Attacker attempts to use copied temporary cloud credentials.
11:10 Another request with same credentials is attempted.
~~~

**Tasks:**

1. Why does Pod deletion at 10:30 not automatically prove the session is revoked?
2. What risk can persist at 10:35 depending on the provider?
3. At 11:10 under assumed expiry, what is the expected outcome?
4. Which revocation or IAM resource controls shrink this window?
5. If the Pod remains running and SDK refresh fails, which metrics detect it?

**Answers:** Cloud STS session lifecycles are independent of KSA tokens/Pods; existing credentials can remain usable within their validity window unless provider revocation/explicit denies apply. Post-expiry requests must be denied; audits/alerts must watch refresh errors and unauthorized requests. Never assume all providers revoke sessions identically.

### Lab M — Investigating Cloud Audits Without a Pod UID

Cloud audit log shows:

~~~text
Cloud principal: orders-reports-readonly
Event:           object.get
Resource:        reports/approved/summary.json
Timestamp:       2026-10-02T09:20:00Z
Kubernetes API:  three Pods used KSA orders-exporter in that period
Image digests:   A (two Pods), B (one Pod)
~~~

**Tasks:**

1. Can we conclude the Pod running image digest B called the API?
2. Which correlation sources are needed (role session tags, Pod/Node network flows, request IDs, redacted SDK traces)?
3. Given only the IAM role ARN and timestamp, what confidence level should be recorded?
4. How can attribution be improved going forward without logging tokens?
5. Build a `CONFIRMED / LIKELY / UNKNOWN` table for hypotheses.

**Answers:** You cannot pinpoint the exact Pod solely from the role when multiple Pods share that principal. Improve attribution via release inventories, session tags where supported, and audit correlation. Mark `UNKNOWN` when evidence is absent rather than guessing identity.

### Lab N — Tabletop: Federation Binding Unintentionally Widened

Hypothetical timeline:

~~~text
08:00 IAM role trust still trusts only KSA prod/reports-reader.
08:20 CI IaC change updates subject condition to prod:*.
08:30 API audit logs a new Pod running under a different KSA in the same namespace.
08:40 Cloud audit detects unusual object reads.
09:00 SRE wants to delete all ServiceAccounts and IAM roles.
~~~

**Roles:** Incident commander, AppSec, Kubernetes platform, cloud IAM owner, resource data owner, and CI/GitOps owner.

**Tasks:**

1. Confirm trust policy version and who approved the change.
2. Separate token abuse vs. image compromise vs. IAM binding error.
3. Scope affected KSAs/Pods/roles/resources and time window.
4. Contain exact trust subjects, resource IAM, and Pod creation paths; preserve cloud logs.
5. Assess already-issued temporary sessions and residual window.
6. Deploy a fixed trust version pinning the exact principal; negative-test other KSAs.
7. Verify zero out-of-scope Pod cloud access remains; write postmortem.

**Outputs:** Timeline, IAM before/after diff, Kubernetes inventory, cloud action evidence, containment/rollback plan, and test matrix. Never alter real IAM during tabletops.

### Lab O — End-to-End Design for a Multi-Cloud Application

Application `inventory-reader` requires:

~~~text
Environment 1: EKS  -> read one approved S3 reports prefix.
Environment 2: GKE  -> read one approved Cloud Storage bucket.
Environment 3: AKS  -> read one Azure Blob container.
All three: do NOT mutate IAM, list unrelated secrets or use node identity.
~~~

**Design requirements:**

1. Separate KSA/namespace, issuer/pool, and cloud principal per cluster.
2. Specify the exact federation flow per cloud, distinguishing AWS IRSA vs. EKS Pod Identity if chosen.
3. State exact trust conditions and resource-level IAM permissions.
4. Add image digest signing/provenance and Kubernetes KSA-use admission policies.
5. Restrict token/agent paths, node IMDS fallback, and network egress.
6. Propose canary tests (1 allowed + 3 denied) using no real data.
7. Design cloud audit correlation with Pod UID/`imageID`.
8. Define SLIs for credential refresh and trust drift.
9. Write a runbook for compromised KSA tokens or cloud roles.
10. Explain why one shared cloud admin identity must never span all three environments.

**Guidance:** Each cloud gets a provider-accurate trust binding, a least-privilege per-workload principal, a verified credential provider, and IAM denials for out-of-scope resources. Review cloud policies and Kubernetes RBAC/admission separately; keep static keys out of images and YAML. Include auditing and revocation plans for issued tokens/sessions.

## 29. Common Misconceptions About Workload Identity

| Misconception | Reality |
|---|---|
| "No long-lived access key means cloud access cannot be abused." | Compromised processes still use projected tokens/temporary credentials within TTL. |
| "A KSA is an AWS IAM role." | A KSA is a Kubernetes identity anchor; cloud roles require federation trusts/associations. |
| "Creating a KSA grants S3 access automatically." | Requires IAM trust/permissions + provider injection/agent + SDK. |
| "A KSA annotation is an IAM permissions policy." | Annotations are mapping hints/identity selection, not cloud IAM authorization. |
| "A JWT with matching `sub` is valid." | Signature, issuer, audience, timestamps, and trust binding must all be checked. |
| "Decoding a JWT proves kubelet signed it." | Decoding reads payload text; it is not cryptographic verification. |
| "Any HTTPS issuer in a JWT is trustworthy." | Issuers must match exact configured values, JWKS/signature trust, and policy. |
| "Any audience can exchange tokens with the cloud." | Cloud STS/token exchanges require exact provider audiences. |
| "Unexpired `exp` proves the token is uncompromised." | Tokens can be copied and replayed while valid. |
| "Deleting a Pod revokes all cloud STS sessions instantly." | Issued sessions follow their own lifecycles requiring provider revocation/denies/TTL expiry. |
| "A KSA name is a globally unique workload identity." | Identical namespaces/names can exist across clusters; bind issuer/pool/trust domain. |
| "Only owners able to edit a KSA can abuse its cloud role." | Actors able to create Pods using that KSA can impersonate it unless blocked by admission. |
| "Node metadata roles and Pod workload roles are always identical." | They must stay separated; node credentials present a fallback risk. |
| "If the SDK works, it must be using the intended workload identity." | The SDK may have fallen back to env keys, shared configs, or IMDS. |
| "STS `AssumeRoleWithWebIdentity` and `AssumeRole` are the same EKS flow." | IRSA and EKS Pod Identity follow distinct trust/exchange paths. |
| "An IRSA annotation on a KSA creates an EKS Pod Identity association." | Associations are managed by the EKS control plane, not auto-created from IRSA annotations. |
| "EKS Pod Identity role trusts must use an OIDC `Federated` principal like IRSA." | It typically trusts the `pods.eks.amazonaws.com` service principal paired with an association. |
| "EKS Pod Identity has no node agent." | Supported modes normally require the node Pod Identity Agent/credential path. |
| "A broad AWS node role stabilizes Pods safely." | Broad node roles get abused or silently used as fallbacks when Pod credentials break. |
| "`s3:GetObject` alone always covers every S3 read need." | `ListBucket`, KMS, and resource policies impose separate requirements per operation. |
| "`ReadOnly` cloud IAM carries no data risk." | Reading an entire sensitive bucket still causes data exfiltration. |
| "WIF for GKE forces every KSA to impersonate a GSA." | Direct federated principal access exists for supported resources. |
| "A GSA annotation on a KSA grants `roles/iam.workloadIdentityUser`." | IAM impersonation bindings must be configured separately. |
| "GKE project ID and project number are interchangeable in principal URIs." | URI/pool formats require the exact field specified in documentation. |
| "Google JSON service account keys must live in Pods to call GCS." | GKE WIF/ADC eliminates long-lived private keys. |
| "GKE metadata endpoints have the same security semantics as EC2 IMDS." | GKE WIF relies on its metadata server for delivery; do not copy AWS IMDS block rules blindly. |
| "AKS Workload Identity needs only a Pod label." | Requires OIDC issuer, Entra FIC, KSA annotation/client ID, and RBAC/data access. |
| "AKS FIC audience can be `sts.amazonaws.com`." | Azure token exchange requires its own audience, typically `api://AzureADTokenExchange`. |
| "Azure federated credentials grant storage permissions." | Federated credentials establish trust; Azure RBAC/DataActions grant resource access. |
| "Azure subscription `Contributor` is least privilege to read Blobs." | Use scoped data roles (`Blob Data Reader`); `Contributor` is broad and distinct from data-plane access. |
| "`DefaultAzureCredential` always picks AKS `WorkloadIdentityCredential`." | Credential chains have version-dependent precedence; verify source and unexpected env vars. |
| "Environment variable `AZURE_CLIENT_ID` is proof of identity." | Merely a client hint; Entra token exchange, trust, and RBAC authenticate and authorize. |
| "ECS execution role equals the app's task role." | Execution role serves agent/task infra; task role serves application API access. |
| "Cloud Run service identities use KSA Pod labels." | Cloud Run service identity is a separate managed-service model from Kubernetes KSAs. |
| "All containers on a VM automatically have distinct task identities." | They may share the instance profile unless platform task identity mapping exists. |
| "A SPIFFE ID automatically becomes an AWS/GCP/Azure IAM principal." | Requires provider-supported federation/credential brokers or explicit integrations. |
| "mTLS service identity replaces cloud IAM permissions." | mTLS authenticates peers; cloud resource IAM governs actions/resources. |
| "A signed image cannot possibly use the wrong role." | Image trust and runtime KSA/cloud bindings are two independent layers. |
| "Dedicated namespaces alone stop others from using a KSA." | Requires Kubernetes RBAC, admission, workload-creation limits, and trust mapping. |
| "Sharing one IAM role across dev/staging/prod simplifies management." | Expands cross-environment blast radius and breaks attribution. |
| "Cloud IAM logging captures all object reads by default." | Data-plane logs often require explicit opt-in per provider/resource. |
| "One role ARN in cloud audits uniquely identifies the Pod UID." | Multiple Pods can share a role, requiring additional correlation evidence. |
| "Any network default-deny can safely block all metadata IPs." | Some platforms deliver valid workload credentials via metadata/agents. |
| "If token exchange fails, open `0.0.0.0/0:443` to fix it." | Identify exact DNS/STS/agent paths and allowlist strictly. |
| "Debugging means `cat`ting the KSA token and pasting it into a JWT site." | Tokens are bearer secrets; use redacted metadata and trusted tools. |
| "Automatic credential refresh means expiry needs no testing." | SDKs, caches, clocks, and agents can fail; test and monitor. |
| "Wildcard IAM trust for `demo:*` just boosts app stability." | It widens which KSAs can assume the role, creating cross-workload impersonation risks. |
| "Revoking an FIC/role trust fixes app RCE root cause." | Still patch/redeploy images, harden runtime, and assess data exposure. |
| "A Pod with no auto-mounted SA token definitely has no cloud identity." | Provider webhooks/agents can still inject projected tokens or credential paths. |
| "Setting `automountServiceAccountToken: false` always works with every provider." | Verify provider-specific token projection/injection and actual SDK behavior. |
| "A credential broker only needs to inspect an `X-Workload-Name` header." | Client-asserted headers are untrusted; authenticate tokens/peer identities. |
| "Cloud IAM review alone suffices." | Also review KSA/Pod-create RBAC, admission, node/metadata, and signed-image release gates. |

## 30. Workload Identity Implementation and Acceptance Checklist

### 30.1. Kubernetes Identity and Trust Policy

- [ ] Each workload/cloud environment has a clear owner, namespace, and KSA—never an over-privileged `default` KSA.
- [ ] Cluster issuers and workload identity pools are inventoried with assigned owners.
- [ ] Role trusts/FICs/associations bind exact clusters, namespaces, and KSAs; no unnecessary wildcards.
- [ ] Exact issuer, audience, and subject verified per provider mode.
- [ ] Cloud trust roots/JWKS/signatures/time validation are provider-supported and managed.
- [ ] Pod/Deployment/Job creation in namespaces holding privileged KSAs is restricted.
- [ ] Permissions to edit KSA annotations/identity mappings and cloud trust bindings are tightly controlled.
- [ ] Namespace/ServiceAccount deletion/recreation includes procedures to revoke/re-approve cloud bindings.
- [ ] Production and non-production use separate cloud principals and resource scopes.
- [ ] Bare KSA names are never treated as cluster-unique identities.
- [ ] KSA token lifetime/rotation/audience verified against provider/kubelet versions.
- [ ] Long-lived Kubernetes ServiceAccount token Secrets are never substituted for short-lived federation without approved justification.

### 30.2. Cloud IAM and Resource Permissions

- [ ] Cloud principals/roles/service identities hold only actions/resources justified by business need.
- [ ] AWS IAM role trusts and permission policies reviewed **separately**, alongside bucket/KMS resource policies.
- [ ] For IRSA: IAM OIDC provider, exact `sub/aud`, KSA role annotation, and AWS SDK verified.
- [ ] For EKS Pod Identity: association, agent, `pods.eks.amazonaws.com` trust, and SDK verified.
- [ ] For GKE WIF: exact principal URI and direct IAM or GSA impersonation binding verified.
- [ ] For AKS: OIDC issuer, Entra FIC, KSA annotation, Pod label/webhook, and data-plane RBAC verified.
- [ ] For ECS/Cloud Run/Container Apps: task/service/revision identities used instead of node/shared keys where supported.
- [ ] Object storage grants scoped by bucket/container/prefix and data classification.
- [ ] Cross-account/project/tenant role assumptions governed on both sides.
- [ ] Owner/editor/contributor/`cluster-admin` never granted merely to troubleshoot failed auth.
- [ ] Effective permissions evaluated, including inherited allows/denies/conditions.
- [ ] Orphaned cloud identities/bindings deprovisioned and periodically reviewed.

### 30.3. Secrets, Tokens, and SDKs

- [ ] No static cloud keys or JSON private keys baked into Dockerfiles/`ARG`/`ENV`/image layers.
- [ ] Host `~/.aws`/`~/.config/gcloud`/`~/.azure` directories never mounted into production Pods.
- [ ] Cloud SDKs/libraries support the active credential provider/federation mode and auto-refresh.
- [ ] Pods receive only required projected token files/agent paths; contents never logged.
- [ ] Verified the observed principal is not an unexpected node/instance credential.
- [ ] No fallback to static env vars, shared files, or broad node roles.
- [ ] Node IMDS/metadata access segmented per platform and CNI design.
- [ ] Clock sync, token expiry/refresh, and identity endpoint error handling tested.
- [ ] Apps never cache JWTs/access tokens indefinitely or leak credentials in error dumps.
- [ ] `pods/exec` and ephemeral debug access to cloud-connected workloads strictly restricted.
- [ ] `hostPath`/`privileged`/`hostNetwork`/daemon sockets reviewed to protect node identity boundaries.

### 30.4. IaC, Supply Chain, and Networking

- [ ] IaC manages IAM trusts/bindings/resource policies with code reviews and security approvals.
- [ ] IaC state and cloud IAM CI credentials are protected.
- [ ] Runtime identity differs from CI build/push/signing identity.
- [ ] Images pinned by digest with verified signatures/provenance/SBOMs/vulnerability triage.
- [ ] Admission guards image/KSA assignments, RBAC, and risky runtime flags.
- [ ] NetworkPolicy/egress allows only exact provider STS/agent/metadata/target API endpoints.
- [ ] Node-local metadata flows work for approved workloads while node IAM fallback stays forbidden.
- [ ] TLS verification, proxies, and CA trusts are never disabled to fix token-exchange errors.
- [ ] Out-of-scope resource IAM still returns DENY even when cloud network reachability works.
- [ ] Cloud audits and Kubernetes events carry sufficient correlation keys for incident response.

### 30.5. Allowed/Denied Evidence

- [ ] **Positive test:** Pod with proper KSA obtains the approved cloud identity.
- [ ] **Positive test:** Specific test resource and approved action return ALLOW.
- [ ] **Negative test:** Another KSA in the same namespace is denied the role/federation unless explicitly allowed.
- [ ] **Negative test:** Untrusted namespace/cluster issuers are denied.
- [ ] **Negative test:** Wrong audience or expired tokens fail exchange.
- [ ] **Negative test:** Out-of-scope cloud resources/actions return DENY.
- [ ] **Negative test:** Pods without trusted images/approvals cannot use privileged KSAs.
- [ ] **Negative test:** SDK does not fall back to node/admin identities when federation fails.
- [ ] **Audit test:** Observed cloud principal, role, and request ID match inventory.
- [ ] **Refresh test:** Short-lived credentials refresh properly without printing tokens to logs.
- [ ] **Policy drift test:** All IAM trust/association/FIC changes require approval, detection, and an owner.
- [ ] Sandbox tests use synthetic resources without touching customer data.

### 30.6. Response and Sustainment

- [ ] Runbooks exist for Pod RCE or leaked JWT/cloud sessions.
- [ ] Team knows how to block **new identity exchanges** without assuming all issued sessions revoke instantaneously.
- [ ] Plans exist to revoke KSA/association/cloud bindings and handle already-issued credentials.
- [ ] Ability to identify affected Pod UIDs, image digests, nodes, and cloud actions within a time window.
- [ ] Data-plane audit logs enabled on critical resources with appropriate permissions, retention, and cost controls.
- [ ] Alerts active for principal mismatches, IAM trust wildcards, orphaned associations, and node fallbacks.
- [ ] Designated owners exist to assess read/written data during token abuse.
- [ ] Post-remediation includes positive/negative tests and verified digest-pinned rollouts.
- [ ] Threat-model SLAs/SLIs established for credential refresh, trust policy rollouts, and revocation.
- [ ] Every break-glass exception records scope, owner, expiry, and postmortem.

## 31. Summary

**Workload identity lets containers access cloud APIs via dynamically provisioned identities instead of static cloud keys, yet requires governing the Kubernetes source, trust exchange, IAM permissions, and live runtime together.**

1. **A KSA is a source identity, not cloud permission:** Pods select KSAs; cloud providers require explicit trust bindings/associations and IAM policies.
2. **OIDC federation must verify properly:** Validate signatures, issuers, audiences, subjects, lifetimes, and non-wildcard trust policies.
3. **AWS EKS has two distinct mechanisms:** IRSA uses OIDC JWTs/`AssumeRoleWithWebIdentity`; EKS Pod Identity uses associations/agents and dedicated EKS Pod Identity role trusts.
4. **GKE WIF offers direct IAM and impersonation options:** The GKE metadata server/ADC brokers identity, eliminating JSON private keys inside images.
5. **AKS uses Microsoft Entra federation:** OIDC issuer/FIC, KSA annotations, Pod labels/webhooks, the Azure SDK, and data-plane RBAC roles are distinct links in the chain.
6. **Short-lived credentials are not harmless:** Compromised Pods still call cloud APIs within active permissions; deleting Pods does not automatically vanish already-issued cloud sessions.
7. **IAM least privilege and namespace protection are central:** Who can launch Pods under cloud-connected KSAs matters nearly as much as who can edit cloud trust policies.
8. **Verify the actual principal:** SDKs can silently fall back to node IMDS/env keys; check cloud audits and negative access tests rather than just functional success.
9. **Supply chain and service identity are separate layers:** Signed/provenanced images, SPIFFE/mTLS, and workload federation complement rather than replace one another.
10. **Operations require evidence:** Govern tokens, network/metadata paths, trust edits, audit correlation, and effective revocation/containment runbooks.

In **DEVSECOPS_CONTAINER_SECURITY**, the question does not end at *"Does the Pod use Workload Identity?"*—it must ask: **"Under which issuer and subject does the cloud recognize the Pod, where does the SDK obtain credentials, which exact actions on which exact resources are allowed, and can another Pod or namespace impersonate those permissions?"**

## Official References

1. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity in Kubernetes and API token concepts.
2. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName` and projected ServiceAccount tokens.
3. [Kubernetes — Service Account Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection): audience, token expiry, and token file projection.
4. [Kubernetes — Service Account Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): TokenRequest, token audiences, and authentication.
5. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): verbs, namespace/workload grants.
6. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): host/privilege restrictions.
7. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress security model.
8. [AWS EKS — IAM Roles for Service Accounts (IRSA)](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html): OIDC trust, IAM roles, and annotated KSAs.
9. [AWS EKS — Assign IAM roles to Kubernetes service accounts](https://docs.aws.amazon.com/eks/latest/userguide/associate-service-account-role.html): IRSA setup/validation.
10. [AWS EKS — EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html): Pod Identity associations, agents, and temporary credentials.
11. [AWS EKS — Create a Pod Identity association](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-association.html): association management and permissions.
12. [AWS IAM — Roles for federated identities](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp.html): trust relationships and federation principles.
13. [AWS ECS — Task IAM roles](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-iam-roles.html): task roles vs. instance/execution roles.
14. [Google Cloud — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity): pools, metadata server, direct principal, and impersonation models.
15. [Google Cloud — Configure Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/how-to/workload-identity): KSA bindings, IAM policies, and verification.
16. [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation): cloud trust/external identity federation.
17. [Google Cloud — Application Default Credentials](https://cloud.google.com/docs/authentication/application-default-credentials): SDK discovery/credential sources.
18. [Google Cloud Run — Service Identity](https://cloud.google.com/run/docs/securing/service-identity): runtime service accounts and IAM grants.
19. [Microsoft Learn — AKS Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview): AKS OIDC issuer, federated identity, and webhook behavior.
20. [Microsoft Learn — Deploy AKS with Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-deploy-cluster): cluster prerequisites.
21. [Microsoft Learn — Use Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-use): KSA annotations, Pod labels, token exchange.
22. [Microsoft Learn — Workload Identity Federation](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation): Entra federated identity credentials and exact issuer/audience/subject.
23. [Microsoft Learn — Azure Identity credential chains](https://learn.microsoft.com/en-us/dotnet/azure/sdk/authentication/credential-chains): `DefaultAzureCredential` behavior and credential selection.
24. [Microsoft Learn — Azure Container Apps managed identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity): managed identity for non-Kubernetes service workloads.
25. [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identity, trust domains, and SVIDs.
26. [SPIRE Documentation](https://spiffe.io/docs/latest/spire-about/): node/workload attestation and SVID delivery.
27. [Sigstore Documentation](https://docs.sigstore.dev/): signed images, keyless signing, and artifact provenance.
28. [SLSA](https://slsa.dev/): build integrity and provenance of workload images.
29. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container runtime, secret management, and cloud access risks.

> **Application Note:** IAM API names, OIDC audiences, token injection paths, managed identity modes, SDK credential chains, metadata endpoints, and provider support can change across AWS EKS/GKE/AKS/SDK/CI versions. Account/project/tenant IDs, ARNs/URIs, JWT claims, role/policy fragments, and image digests in this lesson are illustrative only; **never deploy verbatim**. When practicing, use authorized test resources, map trusts and role scopes, run positive/negative tests without touching real data, verify cloud principals via audits, and protect all credentials. **Never print JWTs/access tokens, grant admin roles, disable metadata protections, or add static cloud secrets just to bypass federation errors.**
