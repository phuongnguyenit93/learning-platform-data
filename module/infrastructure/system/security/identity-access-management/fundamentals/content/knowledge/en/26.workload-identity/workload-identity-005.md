# Pod identity

Pod identity is how an identity is established for a workload running in a Pod so the workload can prove who it is when calling the Kubernetes API, internal APIs, or external services. In Kubernetes, ServiceAccount is a foundational component of this mechanism. Workload identity replaces shared-key distribution with authentication information tied to deployment context and managed policies.

For example, the `lesson-reader` application only needs to read lesson content. It should not use an administrator's key or all of a node's cloud permissions. The design goal is to give the application just the read permissions it needs, with a clear credential lifecycle and sufficient trail for auditing.

## 1. Distinguishing the components

| Component | Role in identity design |
|---|---|
| Workload | Application or task needing resource access |
| Pod | Deployment unit containing one or more containers |
| ServiceAccount | Kubernetes identity the Pod is configured to use |
| Credential | Token or authentication document issued to prove identity |
| Trust policy | Defines which issuers and subjects the receiver trusts |
| Authorization policy | Defines what a subject may do on which resources |

A ServiceAccount belongs to a namespace; a Pod selects a ServiceAccount via `spec.serviceAccountName`. If unspecified, Kubernetes uses the `default` ServiceAccount in the namespace. The documentation [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) describes using short-lived tokens via TokenRequest and projected volumes in modern versions.

A Pod having a ServiceAccount does not mean that ServiceAccount is granted every permission. Identity authentication and authorization remain two separate decisions.

## 2. Logical identity differs from a single Pod run

Suppose a Deployment of `lesson-reader` has three replicas all using:

```text
Namespace: training
ServiceAccount: lesson-reader
Typical subject: system:serviceaccount:training:lesson-reader
```

Replicas can share the same ServiceAccount identity even though Pod names and Pod UIDs differ. Thus, “each Pod has its own token” does not mean “each replica has an entirely separate logical principal.”

In application design, separate:

- Logical identity for assigning service permissions, such as `lesson-reader` in the production environment.
- Instance information such as Pod UID to correlate a specific run during investigation.
- Node identity for performing infrastructure functions.

A Pod name, IP address, or self-declared workload label is not sufficient authentication evidence. They can be useful for operational observability, but must be tied to trustworthy sources and contexts.

If two tasks need different permissions, consider separate ServiceAccounts and deployment units. Do not combine lesson reading and user administration into the same identity hoping each container will always use only its appropriate share of permissions.

## 3. A flow using a token directly with an internal API

This example assumes the content API is configured to trust tokens from the appropriate Kubernetes issuer. This is one integration option, not inherent behavior of every API:

```mermaid
sequenceDiagram
    participant P as Pod lesson-reader
    participant K as Kubelet and Kubernetes API
    participant A as Content API
    K->>K: Issue token bound to Pod context
    K-->>P: Project token into file inside container
    P->>A: Call API over TLS with token
    A->>A: Verify issuer, signature, audience, expiration
    A->>A: Map principal and check read permission
    A-->>P: Return allowed content
    K-->>P: Update token on rotation cycle
```

The API must know in advance which issuer is trusted, which audience is intended for it, and which subject is authorized. Being a ServiceAccount token does not grant access to every service in the cluster.

When verifying identities across multiple clusters, do not compare only the string `system:serviceaccount:training:lesson-reader`. Bind it to a verified issuer or cluster connection, because the same namespace and ServiceAccount name can exist in multiple places.

## 4. Projected token configuration example

The manifest below illustrates only the identity portion. It assumes namespace `training` exists; image is a placeholder name, and the target API must be configured separately. This is not a complete production manifest and does not need to be deployed to understand the lesson:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lesson-reader
  namespace: training
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: lesson-reader-demo
  namespace: training
spec:
  serviceAccountName: lesson-reader
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.org/training/lesson-reader:demo
      env:
        - name: WORKLOAD_TOKEN_FILE
          value: /var/run/workload-identity/token
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: https://api.training.example.org
              expirationSeconds: 900
```

In the example, `automountServiceAccountToken: false` disables default credential mounting; the explicitly declared projected volume still provides a token to the application. The audience targets the token to the content API. `expirationSeconds` is a requested lifetime, not a reason for the application to ignore the token's actual expiration.

`WORKLOAD_TOKEN_FILE` is a custom convention chosen by the illustrative application to point to the file path, not a standard variable automatically recognized by all SDKs. Reference the mechanism at [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

This manifest grants neither RBAC nor cloud permissions. It only shows which identity the Pod uses and how it receives credentials.

## 5. Verifying tokens and permissions at the target API

For the content API in the example, a verification contract may include:

| Verification item | Illustrative condition |
|---|---|
| Issuer and keys | Matches the trusted cluster connection's issuer/keys |
| Audience | Intended for `https://api.training.example.org` |
| Lifetime | Token is within the accepted window |
| Subject | Matches the authorized ServiceAccount |
| Binding context | Meets instance and state verification requirements |
| Data policy | Reads only the content types the service is permitted to read |

Pseudocode for the application decision:

```text
identity = verifyWorkloadCredential(request.token, trustedCluster)
require identity.isIntendedFor(CONTENT_API)
require policy.allows(identity.principal, "lesson:read", requestedLesson)
return requestedLesson
```

Do not grant permissions merely because a request sends headers with a namespace name, Pod name, or ServiceAccount. Self-declared values can be forged; the receiving layer must verify credentials and the semantics of the information used.

The `lesson-reader` identity also does not prove a specific user has permission to read a lesson. If business logic needs end-user permission checks, it must carry and verify appropriate authorization context. Do not use a service identity to inadvertently bypass user or tenant data boundaries.

## 6. Kubernetes RBAC, cloud permissions, and application permissions are separate layers

| Enforcement point | Governing policy |
|---|---|
| Kubernetes API | Cluster authorization mechanism, commonly RBAC |
| Cloud services | Provider IAM and trust/association configuration |
| Business API | Policy of the receiving application |
| Network path | Network policies and corresponding connection controls |

A Kubernetes RoleBinding does not automatically grant permission to read a cloud bucket. Conversely, object storage read permission does not allow a ServiceAccount to list Secrets in Kubernetes. NetworkPolicy also does not replace authentication or authorization decisions inside an API.

Products use different mechanisms to connect Pod identities to the cloud. For example, [Workload Identity Federation for GKE](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/workload-identity) distinguishes a Kubernetes ServiceAccount from an IAM service account and describes how workloads access Google Cloud. These two objects should not be treated as a single account.

[Amazon EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html) uses an association between an IAM role and a ServiceAccount in a namespace/cluster; it does not use the same OIDC identity provider mechanism as IRSA. Therefore, “Pod identity” is a broad concept, while specific feature names and credential issuance flows must be checked for each platform.

In all cases, explicitly specify the source principal, trust conditions, target principal or role, and allowed resource set. Simply enabling an identity feature does not prove the application has received least-privilege permissions.

## 7. Rotation must be used properly by the application

Kubelet can update projected tokens before they expire. The application must read the updated version; keeping a single token read at startup indefinitely in memory defeats the purpose of rotation.

A recommended application strategy:

1. Read credentials through a mechanism supported by the SDK or library for the platform.
2. If reading files directly, design reloading around volume update mechanics.
3. Do not copy tokens into images, ConfigMaps, or immutable application configurations.
4. Do not log token values when authentication errors occur.
5. Observe refresh and expiration errors without automatically falling back to broader-privileged credentials.

For Java applications, updating a token on disk does not automatically fix an HTTP client that hardcoded an Authorization header at initial startup. Check how the client or SDK fetches updated credentials. If using a cloud SDK, select the credential provider matching the platform rather than writing custom token exchange logic unnecessarily.

Having rotation does not guarantee every call succeeds: token issuance, trust systems, and target services can still fail. When unable to authenticate, the application should not fall back to an administrative key to keep performing the same operation.

## 8. Deployment permissions are also part of trust

Separating ServiceAccounts works only when permissions to use and modify workloads are controlled. If someone can create or modify a workload to run under a privileged ServiceAccount, they can gain the access of that identity.

[Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) notes escalation risks from workload-creation permissions and recommends restricting permissions, reviewing namespace boundaries, and considering which resources workloads can access.

In the proposed design for the training system:

- `lesson-reader` is not granted cluster admin permissions just to read content.
- Administrative tasks have separate ServiceAccounts and deployment workflows.
- Permissions to modify pod templates, select ServiceAccounts, exec, or add diagnostic containers are controlled according to risk.
- Admission policies can restrict allowed workload–ServiceAccount combinations.
- Broad permissions to create tokens for privileged ServiceAccounts are not granted.

Disabling default automounting only reduces unnecessary credential mounting. It does not prevent someone with Pod creation rights from declaring a token volume or choosing another identity if deployment policy still allows it.

## 9. Pod identity does not replace runtime isolation

A Pod with multiple containers can have shared surfaces and differing trust levels. Mounting credentials only into the container that needs them reduces exposure, but does not turn a Pod into an environment with absolute isolation between all components.

Combine privilege controls, host access limits, volume restrictions, and runtime controls. [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) define control levels that restrict dangerous Pod configurations; they complement identity management rather than granting business permissions themselves.

In cloud environments, also check whether a Pod can retrieve node credentials via the metadata service. EKS documentation warns that if IMDS is not restricted, workloads may still access the node role; enabling Pod Identity does not automatically make node credentials disappear.

Another system may use workload identity according to SPIFFE and SVID authentication documents. [SPIFFE Overview](https://spiffe.io/docs/latest/spiffe-about/overview/) describes identifying workloads without distributing static keys to each application. However, having a ServiceAccount does not mean the cluster has deployed SPIFFE or has full attestation for running binaries.

## 10. Pod lifecycle and permission revocation

Tokens bound to a Pod and tokens verified offline have different revocation characteristics. According to [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/), offline JWT verification does not automatically check whether the bound object still exists; the token may continue to be considered valid until expiration. When current binding status must be confirmed, use TokenReview with the Kubernetes API per supported mechanisms.

Do not conclude that deleting a Pod makes every external system immediately reject all credentials. If the source token was exchanged for cloud credentials, the target credentials have their own lifetime and revocation mechanism. Caching at the target API can also extend the time before changes are observed.

A workload retirement process needs to review:

| Component | Items to evaluate |
|---|---|
| Pod and controller | Are old instances still running or does a controller recreate Pods? |
| ServiceAccount and trust | Is it still allowed to issue or exchange credentials? |
| Resource policy | Does the principal still hold permissions at the target system? |
| Issued credentials | How and when do they expire or get invalidated? |
| Caches and sessions | When do enforcement points recognize the change? |

Deleting and recreating a ServiceAccount with the same name must also be treated as an identity lifecycle change. If an external system maps only by name/subject, evaluate whether it will keep granting permissions to the new object; do not treat every recreation as an already approved business principal.

## 11. Auditing and fault isolation

Logs should correlate a logical principal with a run without storing raw tokens. An illustrative set of information includes verified cluster/issuer connection, namespace, ServiceAccount, Pod UID if reliably provided, target resource, operation, and policy outcome.

When access fails, isolate layer by layer:

| Symptom | Investigation question |
|---|---|
| Application cannot find token file | Is the volume declared and mounted into the right container? |
| Works briefly then fails authentication | Does the application read the new token after rotation? |
| Token rejected immediately | Do issuer, audience, lifetime, and trust configuration match? |
| Authenticates but cannot read data | Are permissions at the target resource correct? |
| Workload has more permissions than expected | Is it using the wrong ServiceAccount, node role, or a static credential? |
| Workload stopped but access still seen | Are other replicas, old tokens, exchanged credentials, or caches still valid? |

Do not resolve permission errors by granting system-wide admin permissions before identifying the exact principal in use. Diagnosis must also check the credential retrieval path, because the application may be using a different source than the operator expects.

## 12. Scenario-based self-check

**Two replicas use the same ServiceAccount. Must they be two separate authorization identities?**

No. They can share the ServiceAccount principal; instance details are used to distinguish runs. Different permissions require an appropriate assignment model or identity.

**The Pod has a ServiceAccount but cannot read object storage. Should we add a very broad Kubernetes RoleBinding?**

No. Determine the credential mechanism and policy in object storage/cloud IAM. A RoleBinding does not automatically grant permissions in external systems.

**The token is rotated in the projected volume, yet the Java client still sends the old token. Where should the fix be?**

Check how the application or SDK reloads credentials. Infrastructure rotation only helps when the request-sending component uses the new version.

**Does deleting a Pod guarantee an offline API immediately detects the revoked token?**

No. APIs verifying offline typically must wait for expiration or use an additional status mechanism. Revocation timing must be designed and measured at actual enforcement points.

A good Pod identity design binds identity to the right workload, restricts who can use that identity, issues credentials with clear lifecycles, and enforces permissions at the right target systems. Identity, credentials, trust, and authorization must be managed together to achieve least privilege.
