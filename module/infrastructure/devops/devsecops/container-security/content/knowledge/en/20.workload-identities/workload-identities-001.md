# Distinguishing User, Node, and Workload Identities

> **Chapter:** Workload Identities  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security must tie every action to the right principal: who builds, signs, and releases the image; which node pulls and runs the image; what permissions the application inside a Pod uses when calling the Kubernetes API, secrets stores, or cloud services. If user, node, and workload identities are confused, a token can be issued with the wrong scope, audit logs cannot identify the source of an action, and an attacker gains additional paths for lateral movement.

## Learning Objectives

After this lesson, the learner can:

1. Accurately distinguish **human/user identity**, **node/kubelet identity**, **workload/ServiceAccount identity**, and **Linux process UID/GID** by issuer, consumer principal, permission scope, and audit trail.
2. Describe the **authentication → authorization → admission** flow when a principal calls the Kubernetes API, without treating having a token or running on a trusted node as sufficient authorization.
3. Explain the identity names `system:serviceaccount:<namespace>:<name>` and `system:node:<nodeName>`, as well as the meaning of namespaces, groups, the Node authorizer, and NodeRestriction.
4. Manage ServiceAccounts following the principle of least privilege, distinguishing **ServiceAccount objects**, **projected ServiceAccount tokens**, `automountServiceAccountToken`, TokenRequest, audience, expiration, and rotation.
5. Distinguish Kubernetes RBAC from cloud IAM/workload identity federation; understand the risks of **node instance credentials, metadata services, long-lived tokens**, and overly broad OIDC trust configurations.
6. Practice auditing identities with **read-only** commands, set up an isolated `kind` cluster to test ServiceAccount RBAC with positive/negative tests, and observe token projection **without printing or copying the token**.
7. Build checklists, detection procedures, and response playbooks when a token or identity is abused, combining image signing, secrets, NetworkPolicy, and runtime monitoring.

**Safety Rules:** Examples apply only to self-created Kubernetes sandboxes/`kind` clusters or authorized read-only activities. **Do not post JWT tokens, kubeconfigs, certificate private keys, cloud credentials, Secrets, or Authorization request headers to terminal logs, CI artifacts, chat, or Git.** Exercise Pods must contain no enterprise data and must not use production permissions.

## 1. A Kubernetes System Has Many Different Identities

A request to "allow the app to read Pods" can be misunderstood if it is not clear **which app is calling the API and using whose credentials**.

| Type | Represents whom/what? | Common authentication sources | Typical Kubernetes identity |
| --- | --- | --- | --- |
| **Human user** | Developer, SRE, security engineer, operator | OIDC/SSO, client certificate, or other external authentication mechanism | User name mapped by the authenticator, e.g., `alice@example.invalid` |
| **Node (kubelet)** | Kubelet running on a Kubernetes Node | Managed kubelet client certificate / bootstrap credential | `system:node:worker-1`, typically in `system:nodes` |
| **Workload** | Pod/Job/Deployment calling the Kubernetes API or external services | Namespace-scoped ServiceAccount with on-demand issued tokens, or cloud workload identity | `system:serviceaccount:payments:api-reader` |
| **Process identity** | Linux process inside a container | UID/GID, supplementary groups, capabilities | `uid=10001 gid=10001`; **not** an API username |
| **Workload outside Kubernetes** | CI job, VM app, or standalone Docker container | OIDC token, SPIFFE/SVID, mTLS workload cert, or cloud service principal | Does not necessarily have a Kubernetes ServiceAccount |

**Key point:** The Linux username inside an image, the Pod name, Node name, namespace, and Kubernetes API username are **different** attributes. They can be correlated in audits, but they do not replace one another.

~~~mermaid
flowchart TD
    H["User<br/>SSO/OIDC/kubeconfig"] --> A["Kubernetes API server"]
    N["Node kubelet<br/>node client credential"] --> A
    W["Pod app<br/>ServiceAccount token"] --> A
    A --> AUTHN["Authentication<br/>identify principal"]
    AUTHN --> AUTHZ["Authorization<br/>RBAC / Node authorizer..."]
    AUTHZ --> ADMIT["Admission when applicable<br/>validate/mutate"]
    ADMIT --> OBJ["API object / action"]
    W --> CLOUD["Cloud service<br/>separate workload identity"]
    N -.-> META["Node IAM / metadata<br/>not the default Pod identity"]
~~~

The **human–node–workload** axis primarily distinguishes **principals and trust boundaries**, not three types of JWTs that always exist. For example, a human user may use a client certificate, a kubelet uses a client certificate, while a ServiceAccount token is a JWT. Cloud providers have additional mechanisms depending on the environment.

## 2. Permission Layers: Authentication, Authorization, Admission, and Execution Environment

### 2.1. Authentication — "Who are you?"

When a request reaches the Kubernetes API server, the authentication mechanism verifies the credential and constructs **UserInfo** consisting of username, groups, UID (if present), and extra fields (if provided). For example:

~~~text
Human request:
  username = alice@example.invalid
  groups   = [team-platform, system:authenticated]

Kubelet request:
  username = system:node:worker-1
  groups   = [system:nodes, system:authenticated]

Workload request:
  username = system:serviceaccount:payments:report-reader
  groups   = [system:serviceaccounts,
              system:serviceaccounts:payments,
              system:authenticated]
~~~

These lines are **illustrative values**. Human users/groups depend on the IdP and API server configuration; kubelet identity depends on bootstrap/certs; ServiceAccount groups follow Kubernetes-defined rules. Do not write rules based on an example string without checking the actual cluster state.

### 2.2. Authorization — "What is that identity allowed to do?"

After authentication, Kubernetes applies enabled authorization mechanisms, such as **RBAC** and the **Node authorizer** (depending on configuration), to decide whether the `verb/resource/namespace/name` request is allowed.

For example:

- Human `alice@example.invalid` can `list deployments` in namespace `team-a` via a group RoleBinding.
- ServiceAccount `system:serviceaccount:payments:report-reader` can `get,list pods` in `payments`, but **cannot** `get secrets`.
- Kubelet `system:node:worker-1` can perform operations related to its assigned Node/Pods under the Node authorizer, and should not have `cluster-admin` permissions.

**A ServiceAccount having a credential does not mean having arbitrary permissions.** A normal default ServiceAccount is not automatically granted broad permissions to read all Secrets; special permissions typically come from Role/RoleBinding/ClusterRoleBinding objects or external configurations created by the organization.

### 2.3. Admission — "Does this object/action comply with policy?"

Admission controllers run at appropriate stages of the API flow to inspect or mutate resource requests; for example, Pod Security Admission, a validating admission policy, or an organization's webhook can reject a privileged Pod, an image with an unapproved digest, or a ServiceAccount that violates policy.

**Do not confuse:** Admission is **not** a replacement layer for RBAC, does not run for all types of API reads, and does not automatically authenticate cloud credentials. Depending on the command and API operation, requests are processed differently.

### 2.4. Runtime — "What can the process do on the node?"

Once a Pod is created, the process is also governed by Linux permissions, seccomp, capabilities, AppArmor/SELinux, CNI, CSI, and kubelet/container runtime limits. Kubernetes RBAC may deny `get secrets` via the API, but if a Secret is mounted as a file that the process can read, RBAC will not automatically block the process from reading that file.

**Complete protection model:** Identity + authorization + admission + runtime + audit. Each layer requires its own evidence and accountability.

## 3. User Identity: SSO and the Kubernetes API

### 3.1. Kubernetes Does Not Manage All Humans as User Objects

Kubernetes typically relies on **external authentication sources** to identify users: OIDC SSO, client certificates, protected proxy authentication, or managed cluster services. The Kubernetes API **does not have a standard User object created via `kubectl create user`** equivalent to a ServiceAccount.

In an organization:

1. An employee authenticates at the IdP using SSO/MFA.
2. The `kubectl` tool uses a token or credential plugin mechanism in kubeconfig to send requests to the API server.
3. The API server maps identity/group information from the trusted credential.
4. RBAC decides which resources that person can view or modify.
5. Audit logs record username, groups, source, and action according to the audit policy configuration.

**Separate from applications:** Do not put an SRE's kubeconfig token into an app container or CI environment variable so "the app can conveniently call the API." Doing so gives the app **human** permissions, makes auditing difficult, and may exceed the workload's intended scope.

### 3.2. User RBAC via Groups

Instead of binding permissions permanently to individuals, many organizations map IdP groups such as `team-dev-readonly` or `team-platform-ops` into RoleBindings/ClusterRoleBindings. When personnel change teams or leave the company, IdP access and Kubernetes permissions must be revoked in sync.

~~~yaml
# Illustrative; group names are determined by the IdP/API server configuration.
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-readers
  namespace: example-team
subjects:
  - kind: Group
    name: team-dev-readonly
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

The `pod-reader` Role must exist in the corresponding namespace. This is not a complete manifest or a permission set immediately applicable to every cluster. Whether a group is trusted depends on the IdP and mapping: **never** allow an arbitrary HTTP header to self-declare groups.

### 3.3. Kubeconfig Contains Configuration and May Contain Sensitive Credentials

A kubeconfig may use an OIDC exec plugin, cert/key files, tokens, or credential references. Do not print `kubectl config view --raw` into exercise logs; `--raw` can expose credentials. The `current-context` name or displayed username is not enough to prove current permissions; you must ask the API server.

~~~bash
# Only view the context name, do not print credentials:
kubectl config current-context

# Depending on the kubectl/API server version, you can use:
kubectl auth whoami

# Verify specific permissions of the CURRENT identity itself:
kubectl auth can-i list pods -n example-team
kubectl auth can-i get secrets -n example-team
~~~

The commands above do not read Secret values. If the cluster does not support `kubectl auth whoami`, consult the provider's identity tooling or audit/API server according to granted permissions; do not use `config view --raw` as a workaround.

### 3.4. Minimizing and Tracing Human Identity

- Humans use SSO + MFA + short-lived sessions, not shared accounts.
- RBAC by group, namespace, and required verbs/resources; prefer `get/list` over `*`.
- Permissions such as `impersonate`, `bind`, `escalate`, `create rolebindings`, `exec`, `pods/attach`, and `get secrets` must be risk-assessed.
- Anyone authorized to create Pods with permissions to mount Secrets or run privileged can access data through multiple paths; RBAC must be reviewed alongside admission and workload security, not just the `get secrets` verb.
- Separate break-glass admin identities, enable auditing, and grant them for approved time windows.

## 4. Node Identity: Kubelet Acts on Behalf of a Machine, Not an Application

### 4.1. Kubelet Needs Permissions for the Node to Operate

Each worker Node typically runs kubelet to:

- Register and update Node status;
- Watch Pods scheduled onto that Node;
- Communicate with the API server regarding Pod status, leases, associated volumes/Secrets, and permitted operations;
- Coordinate the container runtime, CNI, and CSI on the host.

In the bootstrap client certificate model, kubelet may use a certificate subject such as:

~~~text
CN = system:node:worker-1
O  = system:nodes
~~~

This does **not** prove there is a Kubernetes User object named `system:node:worker-1`. It is the username mapped by the authenticator from the kubelet client credential.

### 4.2. Node Authorizer and NodeRestriction

The **Node authorizer** aims to restrict which API operations and resources a Node/kubelet is allowed to access, including data related to Pods assigned to that node. **NodeRestriction** admission restricts the operations kubelet can perform on Nodes/Pods and protected node labels. They are **two different, complementary components** that must be enabled/configured according to the cluster architecture.

Risk examples:

- A compromised kubelet attempts to read Secrets of a Pod **not** scheduled on its node; the Node authorizer and other authorization modules must be checked.
- A weak node labels itself `trusted` to attract Pods with sensitive Secrets; NodeRestriction with **protected labels** can restrict self-labeling actions.
- A node credential is used off-node to impersonate `system:node:<name>`; certificate rotation, short lifetimes, and source/behavior checks are needed.

**Do not treat NodeRestriction as hardware attestation.** It helps restrict certain kubelet API writes by identity; if a control plane admin is compromised or the node OS/runtime is malicious, a broader threat model is still required.

### 4.3. Kubelet Credentials and the Kubernetes API Are Not Cloud IAM

In a cloud cluster, a VM Node also has an **instance profile/managed identity** to call cloud APIs: pulling images from a registry, attaching disks, logging, or other infrastructure tasks per provider architecture. That is the **node's cloud principal**, distinct from Kubernetes API `system:node:<name>`.

If a process inside a Pod can reach the metadata endpoint and obtain node-level cloud credentials, the app risks inheriting the node's permissions without needing Kubernetes RBAC permissions. Therefore:

- Restrict the node cloud role;
- Use workload identity for apps;
- Protect the metadata endpoint per provider guidance, host policies, IMDS configuration, and Pod-specific mechanisms;
- Do not assume `automountServiceAccountToken: false` blocks cloud metadata credentials.

### 4.4. The Node Is a High-Privilege Boundary

Kubelet/container runtime on the host can manage assigned Pods, container lifecycles, and many secrets/volumes needed for operation. When a node is compromised, co-resident Pods, mounted resources, and the node identity must be assumed affected, even if the Pod's ServiceAccount RBAC is very restrictive.

Therefore:

- Do not co-locate untrusted apps on the same node as signing/critical workloads if the threat model requires separation;
- Restrict `privileged`, `hostPath`, `hostPID`, `hostNetwork`, and Docker/containerd socket access;
- Segment node pools by trust tier, while remembering that pools in the same cluster still share a control plane;
- Inspect Node labels, taints, node lifecycle, kubelet credential rotation, and audit logs.

## 5. Workload Identity: ServiceAccount Attached to a Pod

### 5.1. What Is a ServiceAccount?

A Kubernetes **ServiceAccount** is a **namespaced** API object representing the identity of a workload. A Pod can declare `spec.serviceAccountName` to tell the API server which ServiceAccount that workload uses.

Full naming example:

~~~text
namespace: payments
serviceAccount.metadata.name: api-reader
Pod.spec.serviceAccountName: api-reader

Kubernetes API username:
  system:serviceaccount:payments:api-reader
~~~

A ServiceAccount can be used by multiple Pods in the same namespace. If two Pods share the same ServiceAccount, under Kubernetes RBAC they have the **same ServiceAccount identity**; the API server does not automatically grant different RBAC permissions per Pod even though projected tokens may be bound to individual Pods.

**Different from Human:** A ServiceAccount is not a human login and should not be used to grant `cluster-admin` to an application that only needs to read a ConfigMap. **Different from Node:** A ServiceAccount is not itself a kubelet certificate and does not need Node management permissions.

### 5.2. The Default ServiceAccount Is Not Ideal for Every App

Every namespace typically has a ServiceAccount named `default`; a Pod that does not specify `serviceAccountName` uses `default`. Best practices:

1. Create a **dedicated ServiceAccount per workload/trust domain** that needs to call the API;
2. Attach minimal Role/RoleBinding permissions by resource/verb/namespace;
3. If the app does not need the Kubernetes API, set `automountServiceAccountToken: false`;
4. Do not share a highly privileged ServiceAccount across multiple different Deployments/Jobs;
5. Inspect both Kubernetes permissions and cloud IAM bindings attached to the ServiceAccount.

### 5.3. Permissions Come from RoleBindings, Not the ServiceAccount Name

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: example-team
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: example-team
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-pods
  namespace: example-team
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: example-team
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

**Important nuance:** `automountServiceAccountToken: false` does not delete the ServiceAccount or remove the RoleBinding. It controls **automatically mounting the API token into the Pod** (and the Pod can override the ServiceAccount setting). If a Pod is given a valid token by other means, RBAC still applies to that identity.

## 6. ServiceAccount Tokens: Bearer Credentials Must Be Protected Like Secrets

### 6.1. Which Identity Does a Token Represent?

Kubernetes can issue a **ServiceAccount JWT** for a Pod to authenticate when calling the Kubernetes API server or another relying party designed to verify the token. A token is neither a human password nor a Node client certificate.

In modern Kubernetes versions, tokens are typically issued via the **TokenRequest API** and **projected** into the Pod with a limited lifetime. Kubelet can manage fetching/rotating the mounted token as configured; applications should read the token from the file when needed rather than caching the value forever in memory.

~~~mermaid
sequenceDiagram
    participant P as Pod/application
    participant K as Kubelet
    participant API as API server
    participant RB as Authorizer/RBAC
    K->>API: TokenRequest for ServiceAccount/Pod
    API-->>K: JWT with audience/expiry/binding
    K-->>P: Mount token as file
    P->>API: HTTPS + Bearer token
    API->>API: Check issuer, signature, audience, expiry, binding
    API->>RB: UserInfo=system:serviceaccount:ns:name
    RB-->>P: Allow/Deny by verb/resource/scope
~~~

**Bearer** means **anyone possessing a valid token can use it** within its audience/lifetime/authorization scope, unless additional constraints are enforced by the verifier. A token copied outside the Pod does not automatically know that "the token holder is no longer the original Pod."

### 6.2. Audience, Issuer, Subject, Expiration, Bound Object

| Attribute | Meaning | Common mistake |
| --- | --- | --- |
| **Issuer (`iss`)** | Token issuer; configured API server/service account issuer | Accepting any issuer with a cluster-like URL |
| **Subject (`sub`)** | Identity, typically `system:serviceaccount:<ns>:<name>` | Using the ServiceAccount name without namespace in trust policy |
| **Audience (`aud`)** | Intended recipient/verifier of the token | Using a Kubernetes API token for a cloud service with the wrong audience or skipping audience checks |
| **Expiration (`exp`)** | Expiration timestamp of the token | Assuming a token remains valid indefinitely |
| **Issued at (`iat`)** | Issuance timestamp for time checks | Verifier clock skew or skipping time checks |
| **Binding / Kubernetes claims** | May reference Pod/ServiceAccount/Node objects depending on token type | Only decoding payload without verifying object/binding with issuer |

**Crucial distinction:** Base64-decoding a JWT only reveals claims **self-asserted by the token**; it does not prove the signature, audience, issuer, expiry, or bound object are valid. The verifier must use the appropriate API, JWKS/trust root, and validation checks.

### 6.3. Time-Bound Tokens vs. Long-Lived Tokens

Previously, Kubernetes commonly created long-lived ServiceAccount token Secrets. Modern mechanisms favor **bound projected tokens** with short lifetimes and rotation. However, some clusters still have **manually created legacy token Secrets**, older integrations, or long-lived tokens. These require inventorying, restricting, rotating, and retiring on a schedule; **do not** manually create long-lived token Secrets for CI convenience.

Do not claim that "Kubernetes no longer has long-lived tokens" across all versions/configurations. Inspect the actual release, service account issuer, cluster features, and issued lifetimes.

### 6.4. `automountServiceAccountToken` and Manual Projection

Suppose a Pod specifies:

~~~yaml
spec:
  serviceAccountName: report-reader
  automountServiceAccountToken: false
~~~

The Pod is not automatically mounted with the default API token simply because it has a ServiceAccount name. If the application **does not call the Kubernetes API**, this reduces the credential surface. However:

- The Pod can explicitly declare a **projected ServiceAccount token** for an approved purpose.
- Another container in the same Pod can have different mounts/tokens per the manifest.
- Tokens/secrets can arrive via env vars, CSI, cloud metadata, or other volumes.
- A Pod with UID 0, dangerous capabilities, or `hostPath` still has multiple host access paths independent of this token.

**ServiceAccount identity is distinct from the token file:** RBAC is bound to the ServiceAccount principal, whereas the token is a **credential with a specific lifecycle** used to prove that principal to an authenticating system.

### 6.5. How to Avoid Exposing Tokens During Debugging

- Do not run `cat /var/run/secrets/kubernetes.io/serviceaccount/token` in demo or production logs.
- Do not print `Authorization: Bearer ...`, full JWTs, or kubeconfig `--raw`.
- Do not send tokens to CI stdout when using `kubectl create token`; if integration is genuinely required, output tokens to a secret store/memory or official API with restricted log access.
- Do not grant untrusted debug containers read access to sensitive Pod token/projected secret volumes.
- Restrict `kubectl exec`, `pods/ephemeralcontainers`, and Pod modification permissions on workloads with powerful tokens.
- When exposure is suspected, treat it as a credential compromise rather than merely "deleting a log line."

## 7. Kubernetes RBAC and Cloud IAM: Two Independent Permission Systems

A workload may call the **Kubernetes API** to read Pods, then call **cloud object storage** or KMS. Those are **two separate authentication/authorization systems**.

| Aspect | Kubernetes RBAC | Cloud IAM / external services |
| --- | --- | --- |
| Target API | Kubernetes API server | Cloud storage, message queue, secrets manager, KMS, database... |
| Example principal | `system:serviceaccount:ns:name` | Cloud role/service account/service principal |
| Scope | Namespace or cluster, verb/resource/name | Account/project/resource/action/condition |
| Credential | ServiceAccount JWT or Kubernetes-accepted credential | Cloud STS/session, federated credentials, mTLS/app token |
| Policy | Role/ClusterRole and bindings, other authorizers if enabled | IAM role/policy/trust relationship and resource policies |
| Audit | Kubernetes API audit | Cloud provider audit/STS/IAM service logs |

### 7.1. A KSA Having RBAC Permissions Does Not Imply Cloud Permissions

Creating:

~~~text
Kubernetes ServiceAccount:
  namespace = payments
  name      = report-reader

Kubernetes Role:
  get, list pods in payments
~~~

does **not** by default allow calling `cloud-storage:GetObject`. Cloud IAM requires its own principal/policy/trust setup.

### 7.2. A Cloud Role Does Not Automatically Grant Kubernetes RBAC

A Pod receiving a cloud identity to read an object store does not gain Kubernetes `list secrets` permission unless Kubernetes API authentication and authorization also accept that principal under a configured mechanism. Never use "the workload already has an IAM role" as RBAC evidence.

### 7.3. Namespaces Are Not an Absolute Cloud Security Boundary

A ServiceAccount is namespaced, but cloud roles/federation must bind the **exact namespace, ServiceAccount, audience, issuer, and appropriate additional conditions**. Trusting all of `system:serviceaccount:*:*` lets any Pod with a valid credential from the same issuer qualify to assume the cloud role, breaking isolation.

Namespace separation only provides security value when RBAC/admission prevent tenants from creating Pods with sensitive ServiceAccounts, modifying annotations/labels to attach identities, creating workloads in trusted namespaces, or adding projected credentials.

## 8. Workload Identity Federation: Granting External Permissions Without Long-Lived Cloud Keys

### 8.1. General Flow

On supported clouds, a workload can use a short-lived credential tied to the Pod/ServiceAccount/cluster identity to **exchange for an allowed cloud role**, avoiding static access keys in images or Kubernetes Secrets.

~~~mermaid
sequenceDiagram
    participant P as Application Pod
    participant O as Kubernetes issuer / identity provider
    participant F as Cloud STS/Federation
    participant C as Cloud service
    P->>O: Obtain token/identity assertion per platform mechanism
    O-->>P: Short-lived assertion with issuer/subject/audience
    P->>F: Exchange assertion for cloud credential
    F->>F: Verify trusted issuer/audience/subject and role policy
    F-->>P: Temporary, narrowly scoped credential
    P->>C: Call API with cloud credential
    C-->>P: Allow / deny per cloud IAM
~~~

**Core point:** The federation service must verify **who issued the assertion**, **who the assertion is intended for**, **what the subject is**, **whether it has expired**, and **whether that principal is mapped to this role**. A self-declared annotation like `role=admin` on an app does not make it a trusted cloud principal.

### 8.2. Provider Models Differ

Providers do not implement this identically:

- **Amazon EKS IRSA (IAM Roles for Service Accounts):** Trust policies can evaluate the OIDC provider, namespace/ServiceAccount `sub`, and `aud=sts.amazonaws.com`; applications use the AWS SDK to fetch credentials via webhook/projected token mechanisms. **EKS Pod Identity** is a different model with a Pod Identity Agent and role association; the two mechanisms must not be treated as identical.
- **Google Kubernetes Engine Workload Identity Federation for GKE:** Maps Kubernetes workload identities to Google Cloud access per IAM and cluster configuration; principal/member details and identity pools differ from IRSA.
- **Azure Kubernetes Service Workload ID:** Links a Kubernetes ServiceAccount, Azure federated identity credentials, and the appropriate app/service principal/managed identity; typically involves version-specific labels, annotations, and projected tokens.
- **Non-cloud clusters:** May use SPIFFE/SPIRE, custom OIDC federation, workload mTLS certificates, or a secret broker; an arbitrary ServiceAccount JWT is not automatically accepted by every cloud.

**Do not copy configurations verbatim across providers.** Token acquisition, audience, trust subject, certificates/JWKS, rotation, node metadata isolation, and cloud permissions vary greatly; verify version-accurate guidance.

### 8.3. Trust Relation Design Example

This is a **condition model**, not ready-to-apply IAM JSON:

~~~text
Trusted issuer:
  https://oidc.eks.REGION.amazonaws.com/id/CLUSTER_ID

Expected audience:
  sts.amazonaws.com

Expected subject:
  system:serviceaccount:payments:report-exporter

Allowed cloud permissions:
  object-storage:GetObject on prefix report-input/
  object-storage:PutObject on prefix report-output/

Not allowed:
  cloud-secrets-manager:ListSecrets/*
  iam:PassRole / AssumeAnyRole
  object-storage:DeleteBucket
~~~

**Note:** Issuer strings and permission names in this example are pseudocode/illustrative. Provider trust policies must use actual condition keys, resource ARNs, and IAM actions; substituting wildcards can inadvertently grant permissions across many namespaces/ServiceAccounts.

### 8.4. Boundary Between Workload and Node IAM

Workload identity reduces the need for static keys and enables per-app cloud roles. However, **if the app can still obtain the node role via metadata**, it has a side path exceeding intended permissions. Therefore, combine all of the following:

1. Minimal node instance role;
2. Provider-specific metadata isolation;
3. Narrow IAM trust mapping per workload identity;
4. Kubernetes RBAC/admission restricting who can create Pods using the ServiceAccount;
5. Auditing of cloud STS, token sources, role assumptions, and backend access.

## 9. Do Not Confuse Node Identity, Workload Identity, and SPIFFE Identity

### 9.1. When Is There More Than One "Workload Identity"?

A Pod may simultaneously hold:

- A Kubernetes ServiceAccount identity to call the Kubernetes API;
- A short-lived cloud identity to call storage/KMS;
- A service mesh/mTLS identity (e.g., SPIFFE ID) for service-to-service authentication;
- A Linux UID/GID for accessing mounted data;
- An image signature/provenance stating **which artifact** was built/signed in CI.

These identifiers do not necessarily have a 1:1 relationship. A multi-container Pod may share a ServiceAccount identity at the Pod level while running under different UIDs/GIDs; in a service mesh, identity may be per workload/service account/namespace depending on the implementation.

| Question | Appropriate evidence | **Insufficient** evidence |
| --- | --- | --- |
| Who called the Kubernetes API? | API audit UserInfo + authorization decision | Pod name or Linux UID |
| Which node ran the container? | Pod `spec.nodeName` + Node inventory/attestation | ServiceAccount name |
| Can the container read a file on a PVC? | UID/GID, mounts, ACL/SELinux, CSI | RBAC `get pods` |
| Who called cloud KMS? | Cloud IAM principal, session, STS/Cloud audit | Kubernetes `RoleBinding` |
| Which client called the service mesh? | Cert/SVID identity, mTLS validation, mesh auth policy | IP address alone |
| Which image was deployed? | Image digest + signature/provenance and runtime inventory | `latest` tag or ServiceAccount |

### 9.2. Identity and Authorization Differ from "Network Location"

Allowing IP `10.0.0.0/8` to call an API does not prove the client is ServiceAccount `payments:api-reader`. NetworkPolicy is L3/L4 segmentation, whereas identity-aware policies rely on authenticated identity. In zero-trust environments, combine network allowlists with mTLS/application authorization and least-privilege credentials.

### 9.3. Docker Containers Outside Kubernetes

A Docker container running on a standard host only has a Linux process user (`--user`) and network/storage isolation; it **does not automatically receive a Kubernetes ServiceAccount** unless integrated into an appropriate credential-issuing system. Docker `USER 10001` does not prove a service has an OIDC identity, and mounting host cloud credentials into a container creates an escalation path similar to metadata exposure.

~~~bash
# Linux process identity in a demo container; no K8s RBAC involved.
docker run --rm --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --network none \
  busybox:1.36 id
~~~

The `--network none` example is solely for an offline identity lab; do not claim this suits every app. Identities for real services should be issued by a trusted workload identity provider, not hard-coded access keys in images or Compose env vars.

## 10. Threat Model: Common Identity Confusion Mistakes

| Scenario | Confusion | Potential impact | Control |
| --- | --- | --- | --- |
| Placing admin kubeconfig into an app | Human identity used as workload identity | App compromise → cluster-admin | Dedicated ServiceAccount, minimal RBAC, never mount kubeconfig |
| App uses `default` SA with broad permissions | All Pods in namespace share unintended permissions | Lateral movement, reading Secrets | Dedicated SA per app; restrict RoleBindings |
| Long-lived CI token in Docker image | Credential treated as normal configuration | Key leak from image/registry | Short-lived tokens/OIDC, secret scanning, image signing |
| Pod fetches node cloud role via metadata | Node IAM mistaken for Pod IAM | Cloud workload privilege escalation | Metadata isolation, minimal node role, federation |
| Cloud OIDC trust uses namespace wildcard | Trust does not bind subject | Foreign workload can assume role | Exact issuer+audience+subject, governance |
| Setting `automountServiceAccountToken: false` and assuming Pod has no credentials | Only disables one mount | Credentials from env/metadata/CSI still exist | Inventory all credential sources |
| Decoded ServiceAccount token shows matching `sub` | Confusing decoding with signature validation | Forged token may be trusted | Verify JWT/trust root/audience/expiry/binding |
| App and signer share a ServiceAccount | Failing to separate business/CI permissions | App can sign forged images | Separate signing role, protected workflow, KMS IAM |
| Node kubelet has `cluster-admin` | Over-privileged node identity | Node compromise → entire cluster | Node authorizer/NodeRestriction, rotate credentials |
| Identity audit only checks Pod name | Confusing object name with actor | Wrong attribution, missed impersonation | Kubernetes/cloud audit, SA principal, request source |
| Granting RBAC `get secrets` for config | Equating Secret with ConfigMap | Exposure of multiple credentials | Secret scoping, volumes, secret broker |
| ServiceAccount deleted while app still holds cloud credentials | Confusing object deletion with cloud session revocation | Old credentials may survive until expiry/provider revoke | Revoke cloud sessions and verify tokens separately |

**Observation:** Correctly distinguishing identities enables designing **least privilege for each request and each credential source**. "Renaming" a service account or Pod does not revoke a stolen bearer token if the verifier still accepts it.

## 11. Decision Diagram: Which Identity Does a Workload Need?

~~~mermaid
flowchart TB
    S["Application in container"] --> Q{"Needs to call Kubernetes API?"}
    Q -->|No| A["Pod: automountServiceAccountToken=false"]
    Q -->|Yes| B["Dedicated ServiceAccount + narrow RBAC<br/>Short-lived token, matching audience"]
    A --> C{"Needs cloud API?"}
    B --> C
    C -->|Yes| D["Federated workload identity<br/>narrow role/resource scope"]
    C -->|No| E["Grant no cloud credentials"]
    D --> F{"Service-to-service communication?"}
    E --> F
    F -->|Yes| G["TLS/mTLS + service authorization<br/>NetworkPolicy"]
    F -->|No| H["Keep network permissions minimal"]
    G --> I["Audit identity and runtime"]
    H --> I
~~~

Questions to record in the **identity inventory**:

1. Which workload/owner needs credentials, and what is the target API?
2. Is the issued principal human, node, or workload? Which issuer/trust root?
3. Where is the credential generated/rotated/expired? Is it auto-mounted, logged, placed in env vars, or written as a disk artifact?
4. Which Kubernetes RBAC and cloud IAM actions/resources/conditions are granted?
5. Who is allowed to create Pods using that ServiceAccount, edit RoleBindings, or modify cloud trust policies?
6. Can negative tests be run: another SA cannot perform the action, a wrong-audience token is rejected, expired credentials are denied?
7. Is there auditing across the API server, cloud STS/IAM, service mesh, and application sufficient to tie actions to a principal?

## 12. Lab A — Auditing Three Identities with Read-Only Commands

**Objective:** Distinguish human API identity, kubelet Node identity, and Pod ServiceAccount identity without harvesting credentials.

**Prerequisites:** `kubectl` and authorized read access to a sandbox namespace. This lab can be performed on a corporate cluster if policy allows **read-only** commands; do not use `--as` to impersonate identities and do not request `cluster-admin`.

### Step 1. Confirm Context and API User

~~~bash
NS="security-sandbox"

kubectl config current-context

# Depending on kubectl and API server version:
kubectl auth whoami

# Authorization checks for the currently logged-in user:
kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list pods -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n "$NS"
~~~

**Record:** API user and groups (if supported by the command), namespace, `yes/no` for each permission. `no` when reading Secrets may be the **expected security outcome**, not an error requiring privilege escalation.

If `kubectl auth whoami` is not supported, record "API identity not verified by this method"; do not print `kubectl config view --raw` or JWTs to guess.

### Step 2. Inspect ServiceAccounts and Pod Bindings

~~~bash
# Only names/namespaces; do not print Secret/token contents.
kubectl get serviceaccounts -n "$NS"

# If authorized to list pods and jq is available:
kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.spec.serviceAccountName // "default"),
      (if .spec.automountServiceAccountToken == false
       then "automount-false"
       elif .spec.automountServiceAccountToken == true
       then "automount-true"
       else "automount-inherited"
       end),
      (.spec.nodeName // "UNSCHEDULED")
    ] | @tsv
  '
~~~

**Distinctions to note:**

- `serviceAccountName` indicates the workload's Kubernetes principal if an appropriate token is used; it **does not prove a token is actually mounted or has called the API**.
- `automount-inherited` means the Pod did not set the field, so the ServiceAccount value and admission mechanisms must be checked. Do not conclude `true` merely from null.
- `spec.nodeName` is the **Pod's placement**; it is **not** the username when the application calls the Kubernetes API.
- A Pod having API permission does not mean every process or container inside has identical access to the token; mounts/projections and file permissions also matter.

### Step 3. Inspect an Authorized ServiceAccount

~~~bash
SA="example-reader"

# Read-only command when this service account exists:
kubectl get serviceaccount -n "$NS" "$SA" \
  -o jsonpath='{.metadata.namespace}{" / "}{.metadata.name}{" automount="}{.automountServiceAccountToken}{"\n"}'

# RoleBindings configured in the namespace:
kubectl get rolebindings -n "$NS"
kubectl get roles -n "$NS"
~~~

**Note:** Listing RoleBindings in the namespace does not show all of the SA's permissions: ClusterRoleBindings and other authorizers can also grant permissions. Do not infer from "no RoleBinding visible" that an SA has zero permissions.

**Do not** run `kubectl create token` for a production SA just to inspect a JWT. If a specific permission needs verification, ask the owner to run a formal authorization review or check audit/permissions using approved tools.

### Step 4. Distinguish Node Identity from the Node Object

~~~bash
# Cluster-scoped; run only if RBAC allows:
kubectl auth can-i list nodes
kubectl get nodes -o wide

# Which Node did the scheduler assign the Pod to?
kubectl get pods -n "$NS" -o wide
~~~

**Conclusion:** Node name and Pod→Node mapping are infrastructure inventory, **not** proof of kubelet certificate subjects or Node authorizer settings. To actually verify Node identity, the platform team must evaluate kubelet bootstrap/cert rotation, API authentication, and Node authorization using their control sources.

### Step 5. Self-Completion Results Table

| Check | Evidence | Bounded conclusion |
| --- | --- | --- |
| Human kubectl user | `auth whoami` or IdP audit | This is the human/credential calling the API from the admin workstation |
| Human RBAC | `auth can-i get pods` | Only checks the queried permission, not a full cluster permission table |
| Pod identity | `spec.serviceAccountName` | SA identity declared by the Pod; does not confirm token usage |
| Token mounting | Pod/SA automount and projected volumes | Intended configuration; requires runtime test if authorized |
| Node placement | `spec.nodeName`, `get nodes` | Pod location, not cloud instance role |
| Cloud identity | IAM/provider audit | Cannot be inferred from a Kubernetes RoleBinding alone |

**PASS Criteria:** The learner identifies at least **three distinct actors**, each with its own credential/permission/audit source; does not print tokens or infer unchecked permissions.

## 13. Lab B — ServiceAccount RBAC on a Dedicated `kind` Cluster

**Objective:** Create a `report-reader` ServiceAccount allowed to `get/list pods` in the lab namespace, but **not** allowed to `get secrets` or create Deployments. Use **kubectl admin impersonation inside kind** to test the authorizer per principal, without printing tokens.

**Prerequisites:** Docker Engine or a kind-supported container engine, `kind`, `kubectl`, Bash/WSL/Linux/macOS, ability to pull cluster images. Create the cluster under a dedicated name; never use `--as` on production. If a cluster with the same name already exists, stop and pick another name; do not delete or touch someone else's cluster.

### Step 1. Create a Single-Control-Plane-Node Sandbox Cluster

~~~bash
set -euo pipefail

LAB_CLUSTER="workload-id-lab"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: lab cluster already exists; not overwriting" >&2
  exit 1
fi

mkdir -p "$HOME/workload-identity-lab"
cd "$HOME/workload-identity-lab"

# A single control-plane node is sufficient for the RBAC lab.
kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

**Expected:** One Ready Node in the `kind-workload-id-lab` cluster. Cluster creation may change the current context, so **every subsequent Kubernetes command uses `--context "$CTX"`**. Do not expand admin permissions on other clusters.

### Step 2. Create Namespace, ServiceAccount, Role, RoleBinding

~~~bash
cat > rbac-lab.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: identity-lab
  labels:
    owner: workload-id-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: identity-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-to-pod-reader
  namespace: identity-lab
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: identity-lab
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
YAML

kubectl --context "$CTX" apply --dry-run=client -f rbac-lab.yaml
kubectl --context "$CTX" apply -f rbac-lab.yaml
kubectl --context "$CTX" -n identity-lab get sa,role,rolebinding
~~~

**Expected outcome:** SA `report-reader` exists. The Role only has `get/list pods`; the RoleBinding points strictly to SA `identity-lab/report-reader`, not the entire `system:serviceaccounts` group.

### Step 3. Test Allowed and Denied Permissions

~~~bash
CTX="kind-workload-id-lab"
SA_USER="system:serviceaccount:identity-lab:report-reader"

# ONLY run when you have cluster-admin permissions in the kind sandbox.
# Command returns yes/no; does not use the ServiceAccount's token.
kubectl --context "$CTX" auth can-i get pods \
  -n identity-lab --as="$SA_USER"
kubectl --context "$CTX" auth can-i list pods \
  -n identity-lab --as="$SA_USER"
kubectl --context "$CTX" auth can-i get secrets \
  -n identity-lab --as="$SA_USER"
kubectl --context "$CTX" auth can-i create deployments.apps \
  -n identity-lab --as="$SA_USER"
kubectl --context "$CTX" auth can-i list pods \
  -n default --as="$SA_USER"
~~~

**Expected sequence:** `yes`, `yes`, `no`, `no`, `no`.

To automate checks and distinguish **deny** from **API/impersonation error**, use a verification function checking strictly for `yes`/`no`:

~~~bash
check_sa_permission() {
  expected="$1"
  shift
  actual="$(kubectl --context "$CTX" auth can-i \
    "$@" --as="$SA_USER")" || {
    echo "ERROR: cannot query authorizer" >&2
    return 1
  }
  if [ "$actual" != "$expected" ]; then
    echo "FAIL: expected=$expected actual=$actual" >&2
    return 1
  fi
  echo "PASS: $expected for $*"
}

check_sa_permission yes get pods -n identity-lab
check_sa_permission yes list pods -n identity-lab
check_sa_permission no get secrets -n identity-lab
check_sa_permission no create deployments.apps -n identity-lab
check_sa_permission no list pods -n default
~~~

**Important limitation:** `--as=system:serviceaccount:...` requires the caller to have `impersonate` permission, typically held by the kind admin. This is an **authorization** query for the requested username. It does **not** verify the signature/issuer/audience/expiration/binding of an actual token, nor does it prove the Pod has mounted a token. That is the purpose of Lab C.

### Step 4. Compare Human/Admin and Workload Identity

~~~bash
CTX="kind-workload-id-lab"

# Kind admin kubeconfig typically has this permission:
kubectl --context "$CTX" auth can-i create deployments.apps \
  -n identity-lab

# Same action with the restricted ServiceAccount principal:
kubectl --context "$CTX" auth can-i create deployments.apps \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:report-reader
~~~

**Expected:** Kind admin is allowed; ServiceAccount is denied. **Same API operation, different principal → different authorization decision.** Never put an admin kubeconfig into a Pod to bypass RBAC.

### Step 5. Clean Up Resources Safely

**Do not delete the kind cluster yet if you will do Lab C.** After completing both labs:

~~~bash
# Only delete the kind cluster created in Step 1.
kind delete cluster --name workload-id-lab
~~~

Do not run `kubectl delete rolebindings --all -A`, do not delete production namespaces, and do not touch other clusters. The YAML files can be kept for study as they contain no tokens or Secrets.

## 14. Lab C — Non-Auto-Mounted Token vs. Explicitly Projected Token

**Objective:** On the `kind-workload-id-lab` cluster from Lab B, create two Pods sharing **the same ServiceAccount `report-reader`** but with different credential mount configurations:

- `no-api-token` sets `automountServiceAccountToken: false` and creates **no** projected token volume.
- `with-projected-token` also sets `automountServiceAccountToken: false` but explicitly declares a **projected ServiceAccount token volume** with a short requested lifetime.

**Safety:** The lab checks only **token file presence and metadata**; never print the JWT, copy the token out of the Pod, or send the token to external services. Because tokens are bearer credentials, `kubectl exec` into Pods carrying tokens must be strictly controlled in production; never do that on real Pods.

### Step 1. Verify the Correct Cluster and ServiceAccount

~~~bash
CTX="kind-workload-id-lab"
kubectl --context "$CTX" get nodes
kubectl --context "$CTX" -n identity-lab get sa report-reader
~~~

If Lab B's cluster was deleted or the context is not the kind sandbox you created, **stop**; do not run manifests on another cluster to "check tokens."

### Step 2. Create the Two Demo Pod Manifests

~~~bash
cat > tokens-lab.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: no-api-token
  namespace: identity-lab
  labels:
    app: no-api-token
spec:
  serviceAccountName: report-reader
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: with-projected-token
  namespace: identity-lab
  labels:
    app: with-projected-token
spec:
  serviceAccountName: report-reader
  # Blocks automatic mounting, while explicitly declaring projection below:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: projected-identity
          mountPath: /var/run/secrets/identity
          readOnly: true
  volumes:
    - name: projected-identity
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 600
              # No audience set: uses the kind cluster's default API
              # audience for simulation purposes.
YAML

kubectl --context "$CTX" apply --dry-run=client -f tokens-lab.yaml
kubectl --context "$CTX" apply -f tokens-lab.yaml

kubectl --context "$CTX" -n identity-lab wait \
  --for=condition=Ready pod/no-api-token --timeout=180s
kubectl --context "$CTX" -n identity-lab wait \
  --for=condition=Ready pod/with-projected-token --timeout=180s
~~~

**Explanation:**

- Both Pods share the **same SA identity** via `serviceAccountName: report-reader`, but their token mounts differ.
- The token is projected via TokenRequest by kubelet with a requested lifetime limit `expirationSeconds: 600`. **Actual lifetime and rotation are enforced by the server/kubelet per configuration**; do not assume exact second-level precision.
- `defaultMode: 0440` and `fsGroup: 10001` restrict read access by group inside the Pod on supported lab configurations. Actual file permissions depend on the runtime, volume plugin, and security settings; inspect metadata rather than guessing.
- In production, if a token is needed for cloud federation, choose an audience **matching the relying party**; do not default to using an API-audience token for cloud STS.
- The demo Pods only sleep and **do not use the token to call the API**. This intentionally avoids sending bearer credentials in the exercise.

### Step 3. Inspect Runtime Without Exposing the Token

~~~bash
CTX="kind-workload-id-lab"

kubectl --context "$CTX" -n identity-lab exec no-api-token \
  -- sh -ec '
    if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then
      echo "FAIL: default API token exists unexpectedly" >&2
      exit 1
    fi
    if test -e /var/run/secrets/identity/token; then
      echo "FAIL: manual projection exists unexpectedly" >&2
      exit 1
    fi
    echo "PASS: no mounted API token"
  '

kubectl --context "$CTX" -n identity-lab exec with-projected-token \
  -- sh -ec '
    test -f /var/run/secrets/identity/token
    test -s /var/run/secrets/identity/token
    test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token

    # Inspect metadata only; DO NOT run cat/head/base64/jq on the token.
    ls -ln /var/run/secrets/identity/token
    echo "PASS: explicit projected token file exists"
  '
~~~

**Expected:** Pod `no-api-token` has no token at either path; Pod `with-projected-token` has the file at `/var/run/secrets/identity/token` and no default automount path.

**Not yet proven:** File presence **does not prove** the JWT has a valid signature for a relying party, does not prove the audience matches a cloud service, does not prove the app called the API, and does not guarantee other containers in the same Pod cannot read the token. Testing TokenReview/API authentication requires a separate approved test with proper token handling, auditing, and no public token output.

### Step 4. Correlate PodSpec and RoleBinding

~~~bash
CTX="kind-workload-id-lab"

# View Pod metadata only; do not extract credentials.
kubectl --context "$CTX" -n identity-lab get pods \
  no-api-token with-projected-token -o custom-columns=\
NAME:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken

kubectl --context "$CTX" -n identity-lab get rolebinding \
  report-reader-to-pod-reader -o yaml
~~~

**Expected:** Both show `SA=report-reader`, `AUTOMOUNT=false`. The RoleBinding from Lab B remains attached to the SA regardless of whether the Pod mounts a token. **Using the right identity does not automatically mean a usable credential has been provided.**

### Step 5. Clean Up the kind Cluster

~~~bash
# Only delete the dedicated cluster created in Lab B.
kind delete cluster --name workload-id-lab
~~~

If learners keep the cluster for inspection, note that Pod `with-projected-token` holds a kubelet-managed runtime credential. Do not snapshot or export the Pod filesystem containing the token into report artifacts.

### Summary of the Three Labs

| Lab | Evidence obtained | What must **not** be concluded |
| --- | --- | --- |
| A — read-only | Human API identity, SA binding in Pod, node placement | Do not infer cloud IAM or real credentials from Pod name alone |
| B — kind RBAC | SA allowed `get/list pods` and denied Secrets/Deployment | Does not prove a TokenRequest JWT was verified |
| C — projected token | Presence/absence of token mount per Pod manifest | Does not prove cloud role, token signature, or external authorization |

## 15. Governance: Identities Must Have Owners and Lifecycles

### 15.1. Minimum Identity Inventory

For operational management, every production workload should have a record:

| Attribute | Example description | Purpose |
| --- | --- | --- |
| Workload owner | `team-payments`, on-call SRE | Accountable for changes/incidents |
| Kubernetes subject | `system:serviceaccount:payments:report-exporter` | Actual RBAC principal |
| API use case | `get/list pods` in `payments` | Justification for permissions |
| API token policy | No automount if unneeded, or projected token/TTL/audience | Limit credential exposure |
| Cloud principal | Approved IAM role/service principal, if any | Separate cloud permissions from RBAC |
| Cloud trust | Issuer, audience, subject, and conditions | Prevent other SAs from assuming the role |
| Network scope | Egress to specific Kubernetes API/cloud STS/backend | Reduce exfil/lateral movement |
| Runtime context | UID/GID, Secret mounts, node pool, securityContext | Compromise response |
| Artifact trust | Image digest, signature/provenance, scan result | Verify running code |
| Audit/lifecycle | Request IDs, owner, review date, token expiry policy | Investigation and revocation |

### 15.2. When the Application Changes, Permissions Must Be Re-Reviewed

If an app changes from "read-only Pod" to "creating Jobs," do not immediately add `verbs: ["*"]`. Instead:

1. Analyze why Kubernetes API access is needed and the impact if compromised;
2. Create a dedicated Role for `create jobs` in the specific namespace, restricting fields/labels via admission if needed;
3. Separate the identity of the main app and job controller where architecture permits;
4. Test allowed and denied permissions against **actual RBAC**, not just unit tests;
5. Review Cloud IAM, storage, registry, and network egress after the change;
6. Update runbooks/on-call documentation and alerts per principal.

**Note:** RBAC `create pods` or `create jobs` can allow a principal to indirectly run code with other ServiceAccounts/volumes/permissions in the namespace without additional admission/RBAC controls. Evaluate permissions by **effective capability**, not merely the verbs table.

### 15.3. Deleted ServiceAccounts and Namespaces

If a ServiceAccount is deleted:

- Pods already using that ServiceAccount may be affected according to runtime/token lifecycle; bound token validation depends on object state and verifier method;
- Previously issued cloud STS/sessions may have **independent lifetimes**, and do not necessarily disappear immediately when the Kubernetes object is deleted;
- Secrets/legacy tokens and RBAC/Cloud trust policies must be audited, cleaned up, and revoked via their respective mechanisms;
- Historical logs/audits should be retained sufficiently for investigation without retaining raw credentials.

**Do not** promise that `kubectl delete serviceaccount` automatically revokes every credential outside Kubernetes. Distinguish revocation for the Kubernetes API, token validation by third parties, and already-issued cloud sessions.

## 16. Security Checks Across CI/CD, Admission, and Runtime

### 16.1. Manifest Review Security Gates

Automated policy checks:

1. **Identity:** `serviceAccountName` explicitly set for workloads needing the Kubernetes API; do not share a privileged or `default` SA across all applications.
2. **No token needed:** `automountServiceAccountToken: false` on appropriate Pods/SAs; no unnecessary projected credentials.
3. **Token needed:** Business justification documented, projected token with appropriate audience/TTL and no logging; minimal Role/RoleBinding.
4. **RBAC:** Block unapproved wildcard verbs/resources, `impersonate`, `escalate`, `bind`, and `get secrets`; also inspect ClusterRoleBindings.
5. **Cloud trust:** Issuer/audience/subject match exact ServiceAccount and namespace; block wildcards and unexpected node IAM inheritance.
6. **Runtime:** Forbid unapproved `privileged`/`hostPath`/`hostNetwork`, do not mount kubeconfig/host credentials, restrict `kubectl exec` and debug containers.
7. **Data plane:** NetworkPolicy egress, mTLS/service authorization, and Secret scopes aligned with workload permissions.
8. **Supply chain:** Digest-pinned signed images, SBOM/scans, and runtime policy; do not use CI release identity as Pod identity.

### 16.2. Admission Policy Pseudocode (Do Not Apply Directly)

~~~text
FOR each Pod create/update:
  IDENTIFY namespace, owner, serviceAccountName, workload classification
  IF app does not require Kubernetes API:
    REQUIRE automountServiceAccountToken == false
    DENY unintended projected ServiceAccount tokens
  ELSE:
    REQUIRE approved workload ServiceAccount
    REQUIRE projected token configuration per audience/TTL policy

  DENY privileged and unapproved host credential mounts
  DENY use of privileged SA outside approved workloads
  REQUIRE image signature/digest and runtime hardening gates

FOR every Role/RoleBinding/ClusterRoleBinding change:
  CHECK owner, target subjects, verbs/resources, namespaces
  DENY unapproved wildcard or impersonate/escalate/bind capabilities
  AUDIT change with reviewed GitOps commit

FOR cloud workload identity association:
  REQUIRE exact issuer, allowed audience and narrow subject
  REQUIRE minimal role actions/resources and rotation/audit policy
~~~

This is **policy logic**, not CEL/YAML for a specific engine. Kubernetes admission cannot independently verify cloud provider IAM or metadata configurations without integrating additional evidence sources; CI/IaC policies and platform reviews are also required.

### 16.3. Auditing ServiceAccounts in Use (Read-Only)

~~~bash
NS="security-sandbox"

# Each line prints configuration info only; does not read tokens.
kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] |
    [
      .metadata.namespace,
      .metadata.name,
      (.spec.serviceAccountName // "default"),
      (.spec.automountServiceAccountToken // "inherit" | tostring),
      (.spec.nodeName // "UNSCHEDULED")
    ] | @tsv
  '

# List RoleBindings to review subjects, without extracting credentials:
kubectl get rolebindings -n "$NS" -o yaml
~~~

**Limitations:** `get rolebindings` excludes ClusterRoleBindings, authorization webhooks, and cloud permissions; an omitted `automountServiceAccountToken` field may inherit from the ServiceAccount. Proper auditing must combine effective RBAC permissions, admission, token projection, Cloud IAM, and actual events.

### 16.4. Evidence for a Safe Release

Report "workload identity ready" only when there is:

- **KSA principal** with exact namespace/name and least-privilege Role/RoleBinding;
- **Verified token exposure decision** (no token needed → not mounted; needed → appropriate audience/TTL/binding);
- **Cloud role** if needed, non-wildcard trust relation, and verified metadata access controls;
- **Runtime** granting no host/volume/API privileges beyond intent;
- **Negative tests** against other SAs, other namespaces, Secret permissions, and invalid cloud roles;
- **Audit** attributing requests to the exact principal and owner, with a revoke/rotate playbook for credential leaks.

## 17. Detection and Response for Exposed Credentials or Abused Identities

### 17.1. Common Signals

- API audit shows `system:serviceaccount:namespace:name` reading an unusual number of Pods/Secrets, or from an unexpected IP/time;
- A workload with no Kubernetes API use case repeatedly sends requests to the API server;
- Cloud STS records a workload assuming a role from a non-allowlisted namespace, cluster, or ServiceAccount;
- Debug commands or CI logs print JWTs, kubeconfigs, or `Authorization` headers;
- A node kubelet credential is used from a non-Node location, or a Node requests resources outside its assigned Pods;
- A Pod unexpectedly attaches a privileged ServiceAccount, a projected token with a new audience, or host credential mounts;
- Egress flows leaving the trust domain appear after an app RCE.

### 17.2. Response Playbook by Credential Source

1. **Triage:** Determine whether a **human token**, **kubelet/Node credential**, **ServiceAccount token**, or **cloud federated session** is suspected; multiple types may be affected.
2. **Preserve evidence:** Kubernetes API audit, admission decisions, node kubelet/CRI logs, Pod spec, image digest, cloud STS/IAM audit, identity mappings; mask/redact tokens and Secret values.
3. **Scope:** Actor/namespace/SA/node, affected Pods, called endpoints, Cloud IAM resources, network destinations, and issuance/expiry/token rotation times.
4. **Block further use:** Restrict RBAC/RoleBindings, cloud IAM/trust, workload egress, or isolate Pods/Nodes per incident policy. **Modifying/deleting SAs or cordoning/draining nodes can cause outages**; obtain designated approvals.
5. **Revoke/rotate in the right system:** Human SSO sessions/kubeconfigs, node certificates/instance IAM, workload projected tokens/ServiceAccount bindings, and cloud STS sessions may require **different** steps.
6. **Assess impact:** Pods sharing the ServiceAccount, co-resident containers, mounted Secrets, backend data, image registry/signing keys, user impersonation, and Cloud API activity.
7. **Recover:** Redeploy a trusted image digest, create narrowly scoped ServiceAccounts/roles, restore safe credential paths, reboot/reprovision Nodes if the host was compromised.
8. **Verify denial:** Old/wrong-namespace principals no longer hold prior permissions, non-API Pods have no token mounted, updated cloud trust rejects foreign audiences/subjects, and audits return to normal.
9. **Close incident:** Document root cause, owner, blast radius, still-valid sessions, monitoring improvements, lab/drill lessons, and plans to eliminate legacy credentials.

### 17.3. Reference Matrix When a Token Is Exposed

| Credential | What to consider when revoking | What not to assume |
| --- | --- | --- |
| Human SSO/OIDC | IdP session, group membership, kubeconfig credential plugin, API audit | Deleting local kubeconfig revokes all sessions |
| Node kubelet cert | Certificate lifecycle, node bootstrap, kubelet identity, Node authorizer, node/cloud IAM | Cordoning a Node automatically revokes cloud credentials |
| Kubernetes SA JWT | Expiration, bound object, RBAC and TokenReview checks, legacy secrets | Deleting a Pod automatically cancels all issued cloud sessions |
| Cloud temporary credential | STS/session TTL, trust role, resource policy, provider revoke mechanisms | Changing a Kubernetes RoleBinding immediately invalidates cloud sessions |
| Service mesh/mTLS cert | CA trust, cert lifetime/rotation, mesh authorization | Changing the KSA name automatically replaces issued certs |

**Key awareness:** "Renaming" or "deleting the token file" inside a container is not a reliable revocation method for a copied bearer credential. Permissions must be changed **at the verifier**, credentials rotated, and downstream sessions handled according to each provider's capabilities.

## 18. Pre-Production Deployment Checklist

| Item | PASS criteria | Evidence to retain |
| --- | --- | --- |
| Human identity | SSO/MFA, individual accounts, approved groups/roles | IdP/RBAC records, API audit |
| Node identity | Managed kubelet creds lifecycle, appropriate Node authorizer/NodeRestriction | Node bootstrap/cert/audit/config |
| Workload SA | Dedicated SA, right namespace, no privileged default | PodSpec + SA inventory |
| RBAC | Narrow verb/resource/namespace, no unapproved wildcards | Role/Binding review + tests |
| Impersonation | `impersonate/bind/escalate` strictly controlled | RBAC/approval/audit |
| Token mount | Unused → `automount=false`; used → justified projection | Pod runtime check |
| Token security | No logging/copying tokens, limited TTL/audience, rotation | Static scan/CI logs/review |
| Cloud IAM | Exact issuer+audience+subject, narrow role scope | STS/IAM trust/config tests |
| Node metadata | Minimal node role, appropriate metadata isolation | Provider config, negative test |
| Pod hardening | Non-root, cap drop, no privilege escalation, no host mounts | SecurityContext/admission |
| Network | Egress scoped to API/STS/services, service auth/mTLS if needed | NetworkPolicy + CNI logs |
| Secrets | No admin kubeconfig mounted, proper Secret scope and file permissions | Secrets policy/mount audit |
| Supply chain | Scanned/signed image digest, SBOM/provenance | Release gate/verification logs |
| Audit | Kubernetes/cloud/mesh logs trace principal and timestamp | Dashboard/retention/runbook |
| Negative tests | Other SAs/namespaces denied Secret/cloud role | Test results without token exposure |
| Lifecycle | Clear owner, offboarding/rotation/revoke/DR | Identity inventory, incident drill |

**Lesson Mastery Criteria:** The learner can explain the three principal types, does not conflate SA names with JWTs, knows how to test RBAC per principal and token mounting separately, understands how Node IAM differs from Kubernetes Node identity, and builds cloud federation trusts restricting issuer/audience/subject. All exercises require no output of tokens, keys, or Secret values.

## 19. Self-Assessment Questions and Scenario Exercises

### Knowledge Questions

**Question 1.** A developer logged in via SSO runs `kubectl get pods`. Is the Kubernetes API receiving a human identity, node identity, or workload identity?

**Question 2.** A Pod runs with `runAsUser: 10001` and `serviceAccountName: report-reader`. Do these two values govern the same permission system?

**Question 3.** A kubelet uses a certificate with `CN=system:node:worker-1`. Does it automatically receive `cluster-admin` permissions?

**Question 4.** Kubernetes Namespace `payments` has ServiceAccount `report-reader`. What is its standard API username?

**Question 5.** A Pod has `automountServiceAccountToken: false`. Can you conclude the Pod has no other cloud or API credentials?

**Question 6.** Two Pods use the same ServiceAccount, but projected tokens are bound per Pod. Does Kubernetes RBAC automatically give the two Pods different permissions?

**Question 7.** What must be checked before trusting a base64-encoded ServiceAccount JWT?

**Question 8.** Why does a RoleBinding allowing `get pods` not grant `GetObject` on cloud object storage?

**Question 9.** A cloud IAM role is bound to the wildcard subject `system:serviceaccount:*:*`. Why is this risky?

**Question 10.** A Pod does not mount a Kubernetes API token but can call the cloud metadata endpoint. What risk remains?

**Question 11.** Does a successful `kubectl auth can-i --as=system:serviceaccount:...` prove the Pod's actual JWT has a valid signature and audience?

**Question 12.** When Pod `no-api-token` lacks the default token file, why must RoleBindings and admission still be checked?

**Question 13.** If an attacker reads a ServiceAccount token from a Pod without Kubernetes `get secrets` permission, could other attack paths still exist?

**Question 14.** Why does deleting a ServiceAccount or RoleBinding not always revoke cloud sessions immediately?

**Question 15.** Should the same Kubernetes ServiceAccount be shared between a frontend and a signing/release job? Why or why not?

**Question 16.** A cloud provider uses STS to exchange OIDC assertions for IAM credentials. Which claims must the organization bind?

**Question 17.** Does renaming a Pod make it a new Kubernetes user?

**Question 18.** When investigating API audits, how do you distinguish requests from kubelet versus requests from a workload inside a Pod?

**Question 19.** If a human SSO user can create privileged Pods and mount host credentials, is denying `get secrets` alone enough to prevent reading sensitive data?

**Question 20.** A workload has an authenticated mTLS SPIFFE identity. Is it automatically allowed to call the Kubernetes API or cloud KMS?

### Suggested Answers

1. **Human identity.** Kubeconfig/IdP authenticates the developer; Pods and Nodes do not represent that person's `kubectl` command.
2. **No.** UID/GID controls Linux process/filesystem permissions; ServiceAccount authenticates to the Kubernetes API and has separate RBAC.
3. **No.** The Node authorizer/authorization configuration should restrict kubelet to its assigned Node/Pods; kubelet should not have `cluster-admin`.
4. `system:serviceaccount:payments:report-reader`.
5. **No.** There may be explicit projected tokens, env Secrets, CSI credentials, host mounts, or cloud metadata. It only disables *automatic* SA token mounting.
6. **Not by default.** Pod-bound tokens may differ in token contents/expiration/binding, yet share the same ServiceAccount username in RBAC. Separate scopes require dedicated identity/authorization designs.
7. Verify signature, trusted issuer/JWKS, audience, subject, expiry/not-before if present, bound object, and relying-party policy. **Decoding is not verification.**
8. Because Kubernetes RBAC and Cloud IAM are separate authorization systems; appropriate cloud principal/trust/role policies are required.
9. Because without namespace/ServiceAccount restrictions, non-allowlisted workloads can qualify to assume the role if issuer/audience match.
10. The Pod may obtain the **node cloud identity** or other credentials via metadata if the host/provider does not restrict it; RBAC and automount do not block this automatically.
11. **No.** `--as` (when permitted) only queries the authorizer for the impersonated principal; it does not use a real JWT.
12. RoleBindings define permissions **if** the SA obtains a valid credential; admission controls who may use the SA and mount tokens by other means.
13. **Yes.** The token can call other permitted APIs, API discovery endpoints, or be accepted by a misconfigured relying party; compromise also exposes mounted data, egress, and local privileges.
14. Cloud temporary credentials/sessions have their own TTLs and revocation mechanisms. Deleting a Kubernetes object does not always immediately affect already-exchanged downstream tokens.
15. **No.** A public-facing frontend and a signer have different trust/threat models; sharing an SA increases the blast radius of an RCE and compromises signing authority.
16. Exact trusted issuer, audience, subject matching namespace/SA, plus cluster/provider conditions where appropriate; narrow resource/action scope without reckless wildcards.
17. **No.** Pod name is object metadata; API caller identity depends on the ServiceAccount token/credential or impersonation, not the Pod name.
18. Audit UserInfo typically shows `system:node:<node>` for kubelet and `system:serviceaccount:<ns>:<sa>` for an SA; correlate groups, request source, and credential issuance history.
19. **Not enough.** Creating privileged Pods, mounting host paths, or execing into Pods with Secrets provides indirect access; RBAC + admission + runtime isolation are required.
20. **No.** A SPIFFE/mTLS identity only grants access at relying parties with matching trust/policies; RBAC/Cloud IAM require separate authentication and authorization.

### Group Exercise: Classifying Identities in an Incident

A `frontend` Deployment runs under Linux UID 10001, uses ServiceAccount `storefront:web`, and is granted a cloud object storage role via federation. Developer Alice has `kubectl logs` permission but not `kubectl exec`. Node `worker-7` has a kubelet cert and a cloud instance profile to attach logs/disks. An API audit entry reports:

~~~text
username = system:serviceaccount:storefront:web
verb = list
resource = secrets
namespace = storefront
decision = deny
~~~

Answer the following:

1. Who is the actor in the API request? Can we conclude Alice called the API?
2. Does the denied request prove the Pod's credentials were not exposed?
3. How do UID 10001, the Node kubelet certificate, and the cloud role differ?
4. Which logs must be inspected to detect abuse of cloud permissions?
5. What response reduces immediate risk without silently elevating privileges?

**Hints:** According to UserInfo, the actor is SA `storefront:web`; do not infer the human controller of the process from audit alone. A `deny` shows that specific RBAC/action was blocked, **not** that the token is uncompromised or other permissions were unused. UID governs Linux, kubelet cert governs node API, and cloud role governs cloud API. Inspect cloud STS/role assumptions, object storage audits, Kubernetes API audits, runtime processes/network, and Secret volume accesses. Preserve evidence, restrict egress and permissions, evaluate token/role sessions, patch the exploit vector, replace Pods from verified images, and rotate credentials per playbook.

## 20. References

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity, ServiceAccounts, and namespaced scope.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName`, automount, token projection, and TokenRequest.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): human/ServiceAccount authentication, tokens, issuer/audience, and TokenReview.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authorization models and allow/deny decisions.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole, RoleBinding, and user/group/ServiceAccount subjects.
- [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): Node authorizer, NodeRestriction, and Node protection conditions.
- [Kubernetes — ServiceAccount Token Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): TokenRequest, bound tokens, legacy token lifecycle, and verification.
- [Kubernetes — User Impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation): meaning/limits of `--as` and impersonation security.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit events and evidence retention policies.
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): protecting Secrets and access permissions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): workload hardening, restricting privileged mode and host mounts.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): creating and deleting sandbox clusters.
- [AWS EKS — IAM Roles for Service Accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html): OIDC federation with EKS, audience/subject, and trust.
- [AWS EKS — Pod Identities](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html): separate EKS Pod Identity mechanism compared to IRSA.
- [Google Cloud — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity): mapping workloads to Cloud IAM.
- [Microsoft Learn — AKS Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview): federated identity credentials and workload identity.
- [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): service identities, SVIDs, and mTLS trust domains.

**Core Takeaway:** **Users, nodes, and workloads are three distinct principals:** humans authenticate via SSO/kubeconfig with user/group permissions; kubelets authenticate with node credentials and should only manage assigned nodes/Pods; applications use ServiceAccounts or workload identities to call their intended APIs. **Linux UID, Pod name, Kubernetes RBAC, and Cloud IAM do not substitute for one another.** Grant least privilege per principal, restrict token audience/TTL and mount paths, protect Node/cloud metadata, verify both **ALLOW/DENY** cases, and retain audits sufficient to distinguish true identities during container incident investigations.
