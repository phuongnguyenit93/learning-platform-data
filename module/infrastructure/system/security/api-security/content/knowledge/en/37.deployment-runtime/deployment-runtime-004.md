# Containers, Pods, and Workload Identity

APIs commonly run in containers orchestrated by Kubernetes or a similar platform. Each workload needs an identity to call other services, read secrets, access databases, write to object storage, or interact with the control plane. If all pods share a single static credential or the node's permissions, compromising one container can escalate into access across multiple systems.

**Workload identity** is the mechanism for issuing and verifying identities for non-human workloads such as services, pods, jobs, or processes. This identity enables systems to identify which workload is connecting and issue appropriately scoped, short-lived credentials. In Kubernetes, identity typically starts with a `ServiceAccount` attached to a Pod; the platform can link that identity to cloud IAM, OIDC federation, or mTLS certificates.

Containers and pods establish deployment boundaries, yet by themselves they do not guarantee access control. Containers usually share the node's kernel; containers in the same Pod share a network namespace and may share volumes. Workload identity identifies the caller, while API authorization must still enforce audience, scope, tenant, object, and business operation rules. Requests originating from the same cluster or namespace must never be treated as sufficient proof of trust.

## 1. Distinguishing Containers, Pods, and Workload Identity

These three concepts are related but solve different problems:

| Component | Role | Security boundaries and limitations |
| --- | --- | --- |
| Container | Packages process, runtime, libraries, and needed filesystem | Shares the host kernel; isolation depends on runtime, namespaces, cgroups, seccomp, capabilities, and host configuration. |
| Pod | Smallest scheduling unit in Kubernetes, containing one or more containers | Containers in a Pod share network namespace/IP/localhost and may share volumes; `ServiceAccount` is attached at the Pod level. |
| Workload identity | Verifiable identity of a service/job/pod when accessing resources | Identifies which workload is calling; does not by itself decide which objects or actions the workload is allowed to read or execute. |

For example, an `orders-api` Pod has an application container and a sidecar proxy. The two containers can communicate over `localhost`; if both mount the token volume, both can use the same credential. Therefore, decide which container actually needs the token and restrict volume mounts accordingly.

### 1.1. A container is not a virtual machine

Containers are typically processes isolated via Linux namespaces and resource controls like cgroups. Multiple containers on the same node share one kernel. If a container runs privileged, mounts sensitive host paths, or holds overly broad Linux capabilities, an attacker can attempt to affect the node or other workloads.

Do not treat an image/container as an absolute security boundary. You should:

- Run processes as a non-root user.
- Use a read-only filesystem when the application permits.
- Drop unnecessary Linux capabilities.
- Disable privilege escalation and privileged mode.
- Apply seccomp profiles and AppArmor/SELinux per platform.
- Restrict `hostPath`, `hostPID`, `hostNetwork`, and `hostIPC`.
- Limit CPU, memory, ephemeral storage, and process counts.
- Use minimal, patched images pulled from trusted registries.

### 1.2. Pods are the unit of shared networking and ServiceAccounts

Containers within the same Pod share IP and port namespaces; an application can call a sidecar via `localhost`. Containers can also share volumes if the Pod spec mounts them for multiple containers. `ServiceAccount` is declared at the Pod spec level, so the default identity is scoped to the Pod rather than automatically separated per container.

If a sidecar does not need to call the Kubernetes API or cloud services, do not mount credentials into the sidecar. With explicit token projection, add `volumeMounts` only to the container that needs it. However, all containers in the same Pod still share the network namespace; assess the risk if one container is compromised.

### 1.3. Workload identity differs from user identity

User identity answers "which user is performing this action?". Workload identity answers "which service/process is sending this request?". A single request may carry both:

- Workload identity: `orders-api` verified via mTLS or token federation.
- User identity: the end user verified via an access token or session.
- Authorization context: the service checks whether the user is permitted to act on the specific order.

Never use workload identity as a substitute for user authorization. Just because `orders-api` is permitted to call `payments-api` does not mean every user acting through `orders-api` is permitted to issue refunds.

## 2. Why Do APIs Need Workload Identity?

Service-to-service authentication is often implemented with static API keys or credentials placed in environment variables, Kubernetes Secrets, or configuration files. While easy to start with, this creates several risks:

- Credentials can be copied into images, logs, manifests, backups, or developer machines.
- Multiple workloads sharing one key makes accountability and individual revocation difficult.
- Long-lived keys are rarely rotated and can remain valid after a pod is deleted.
- Node or cloud instance credentials may be accessible to every pod on the node if metadata services are unrestricted.
- When a container is compromised, an attacker can exfiltrate the credential and use it from another environment.

Workload identity enables the platform to verify a workload from its deployment context and issue short-lived tokens/certificates. When a Pod is replaced or a workload is revoked, the system can stop issuing new credentials or reject that identity per policy.

### 2.1. Authentication model without static credentials

```mermaid
sequenceDiagram
    participant P as Pod / orders-api
    participant K as Kubernetes API / Identity provider
    participant S as Security Token Service
    participant A as payments-api
    P->>K: Request projected ServiceAccount token
    K-->>P: Short-lived token, restricted audience
    P->>S: Exchange token for workload credential
    S->>S: Verify issuer, subject, audience, and trust policy
    S-->>P: Short-lived access token or credential
    P->>A: Request + credential
    A->>A: Verify identity and authorization
    A-->>P: Policy-compliant response
```

Specific flows depend on the platform. Some cloud SDKs automatically exchange projected tokens for credentials; some systems use mTLS certificates issued by a workload identity provider. The common principle is that the workload proves its identity via verifiable evidence rather than carrying a long-lived static secret.

## 3. Kubernetes ServiceAccount

A `ServiceAccount` is the identity for processes running inside a Pod when interacting with the Kubernetes API or when used as a subject for federation to external systems. Each namespace can have multiple ServiceAccounts. Pods declare `serviceAccountName` in `spec`.

Example creating a dedicated ServiceAccount for a service:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
automountServiceAccountToken: false
```

Then attach it to a Pod:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/orders-api:1.8.2
```

`automountServiceAccountToken: false` disables automatically mounting the default token into the Pod. This is appropriate when the application does not need to call the Kubernetes API and does not use a federation mechanism requiring that token. If a workload needs a token for cloud federation or another service, explicitly declare a projected token with the appropriate audience and mount it intentionally.

Avoid letting all Deployments use the `default` ServiceAccount. Create distinct identities per workload or per group of workloads sharing the same permissions and owner to limit blast radius if one service is compromised.

### 3.1. Modern ServiceAccount tokens

Modern Kubernetes uses bound ServiceAccount tokens issued via the `TokenRequest` API and typically mounted as projected volumes. Tokens have an expiration, an audience, and can be bound to a Pod. Kubelet manages refreshing projected tokens over the Pod's lifecycle.

Key points to remember:

- Tokens issued for the Kubernetes API typically carry an audience intended for the API server.
- Tokens intended for cloud STS or internal services must match the audience of that relying party.
- Expired tokens must be refreshed; applications/SDKs must re-read the token file or use libraries that support rotation.
- Do not copy tokens to persistent files or bake them into images.
- Do not log tokens into logs, traces, crash dumps, or support bundles.
- A token is not proof that a workload is allowed every action; Kubernetes API permissions are controlled separately via RBAC.

Do not assume every cluster has disabled legacy long-lived Secret tokens or shares the same configuration. Check the Kubernetes version, admission policies, and how the cluster issues tokens. Avoid manually creating non-expiring token Secrets unless there is an evaluated and managed compatibility reason.

### 3.2. Projected tokens with specific audiences

If a service needs a token for a specific trusted API, create a projected ServiceAccount token:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: production
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.com/orders-api:1.8.2
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/secrets/workload
          readOnly: true
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: identity-token
              expirationSeconds: 3600
              audience: "https://payments.internal"
```

In the example, `https://payments.internal` is an illustrative audience. The actual value must match the exact audience accepted by the API/STS; do not pick an arbitrary string and expect every provider to verify it. If multiple audiences are needed, configure separate token projections for each relying party rather than issuing a single token with an overly broad audience.

Only the container with the `volumeMount` sees this token through the filesystem mount. Do not mount it into sidecars or init containers if they do not need it. The token can still be read by other processes in the same container subject to filesystem/process permissions; running non-root and restricting processes remains necessary.

## 4. Kubernetes RBAC: Permissions of a ServiceAccount

A `ServiceAccount` defines identity; `Role` and `RoleBinding` define what that identity can do against the Kubernetes API. These two parts must be designed separately.

- `Role` defines permissions within a single namespace.
- `ClusterRole` defines cluster-scoped permissions or a set of resources that can be bound within a namespace.
- `RoleBinding` assigns a Role/ClusterRole to subjects within a namespace.
- `ClusterRoleBinding` grants cluster-wide permissions; requires strict review.

If `orders-api` does not need to read Kubernetes resources, do not create a `RoleBinding` for it. If it needs to read a specific ConfigMap, grant the narrowest possible permission. Illustrative example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-config-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-api-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-config-reader
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-api-config-reader
```

Never grant `*` for `apiGroups`/`resources`/`verbs`. Avoid granting permissions to create Pods, create RoleBindings, read namespace-wide Secrets, or `impersonate` unless the workload has a special use case. `list`/`watch` permissions can expose more objects than `get` by name; grant them only when the application genuinely requires them.

### 4.1. Namespace is not a sufficiently strong boundary

Namespaces help organize resources and apply policies, but they do not isolate kernels, networks, or node permissions by themselves. `ClusterRoleBinding`, missing network policies, privileged Pods, or broad Secret read permissions can break namespace isolation assumptions. For workloads with differing trust levels, consider separate node pools, clusters, or sandbox boundaries.

### 4.2. Testing RBAC

Verify permissions from the ServiceAccount's perspective:

```bash
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:production:orders-api \
  --namespace=production

kubectl auth can-i list secrets \
  --as=system:serviceaccount:production:orders-api \
  --namespace=production
```

The first should return `yes` only if the example RoleBinding is applied; the second must return `no`. `kubectl auth can-i` checks authorization against the current RBAC/authorizer; it does not test every cloud IAM path or application API permission.

## 5. Linking ServiceAccounts to Cloud Workload Identity

Applications frequently need to call cloud APIs such as object storage, KMS, message brokers, or databases. Avoid embedding long-lived access keys into Kubernetes Secrets when the cloud platform supports workload identity federation.

General model:

1. The cluster issues an OIDC token for the ServiceAccount with the configured issuer and audience.
2. The workload sends the token to the cloud provider's Security Token Service or identity provider.
3. The provider verifies the signature, issuer, audience, subject, and trust policy.
4. The provider maps the subject to a designated IAM principal/role.
5. The workload receives short-lived credentials with bounded permissions.
6. The SDK automatically refreshes credentials before expiry per provider mechanisms.

Trust policies must bind tightly, for example:

- Exact cluster/OIDC issuer, never accepting arbitrary issuers.
- Exact namespace.
- Exact ServiceAccount name.
- Permitted audience.
- Additional environment or workload claims if supported by the provider and adding security value.
- IAM role scoped only to required resources.

Never check only the ServiceAccount name while ignoring the issuer/cluster. Two different clusters can have ServiceAccounts with the same name; identities must be distinguished by full issuer and subject.

### 5.1. Platform mapping examples

| Platform | Commonly used mechanism | What must be locked down |
| --- | --- | --- |
| Amazon EKS | IAM Roles for Service Accounts (IRSA) or EKS Pod Identity | OIDC provider/cluster, namespace, ServiceAccount, trust relationship, and IAM policy. |
| Google Kubernetes Engine | Workload Identity Federation for GKE | Cluster/project, namespace, Kubernetes ServiceAccount, and mapped IAM permissions. |
| Azure Kubernetes Service | Microsoft Entra Workload ID | OIDC issuer, subject `system:serviceaccount:<namespace>:<serviceaccount>`, audience, and federated credential. |
| Self-managed Kubernetes | OIDC federation to STS or identity broker | OIDC issuer, JWKS, audience, subject, and signing key lifecycle. |

Annotation names, trust configurations, and SDKs depend on platform versions. Consult provider documentation for the deployed cluster; never copy trust policies from another environment without verifying the issuer and subject.

### 5.2. Do not use a node role as a shared identity for all Pods

If every Pod can retrieve credentials from the node's instance metadata service, a compromised container can use permissions belonging to the node or other workloads. You must:

- Use workload identity federation or pod identity bound to the ServiceAccount.
- Limit the node instance role to permissions needed by the node agent/kubelet.
- Block or restrict metadata endpoint access from Pods that do not need it.
- If the provider requires the metadata service, apply protection mechanisms and policies per provider guidance.
- Do not treat IMDSv2 or network isolation alone as a replacement for workload identity.
- Test from an unprivileged Pod to confirm it cannot obtain node credentials.

## 6. OIDC Tokens: Issuer, Subject, and Audience

Projected ServiceAccount tokens are typically JWTs signed by the Kubernetes issuer. Resource servers or STS must verify:

- `iss` (issuer): matches the cluster/trust configuration.
- `sub` (subject): the right ServiceAccount, typically formatted `system:serviceaccount:<namespace>:<name>`.
- `aud` (audience): token issued specifically for the API/STS verifying it.
- `exp` and `nbf`: token is within its validity window.
- Signature: verified using trusted public keys/JWKS and an allowed algorithm.
- Additional binding claims: such as Pod UID or bound object if the relying party requires checking them.

Never merely decode a JWT and trust its claims. Decoding does not verify the signature. Never accept `alg=none`, algorithms outside an allowlist, arbitrary issuers, or tokens with broader audiences than required. JWKS must be cached/refreshed per policy to support key rotation without accepting untrusted keys.

### 6.1. Audience prevents tokens from being used in the wrong place

A token intended for the Kubernetes API should not automatically be accepted by a payment service or cloud STS. Every relying party must validate its own audience. If a token carries multiple audiences, every acceptor must be reviewed due to the broader usage scope.

Do not use `sub` as complete authorization. Subject only identifies the workload identity; the API must still enforce policies such as `orders-api` may only call `payments-api` with scope `payments:charge` within approved business limits.

### 6.2. Token refresh and caching

Projected tokens are refreshed by kubelet prior to expiration according to configuration/version. Applications should not read the token once at startup and hold it in memory indefinitely. Use SDKs/providers that support refresh or re-read the token file as needed; handle atomic file replacements.

Never cache a token past `exp`, never log tokens on refresh failures, and never retry infinitely when STS is unavailable. Set timeouts/backoff and alert when credential refresh fails.

## 7. SPIFFE/SPIRE and mTLS for Service-to-Service

In multi-service or multi-cluster environments, SPIFFE provides a standardized identity format. A workload may receive a SPIFFE ID such as:

```text
spiffe://prod.example/ns/production/sa/orders-api
```

SPIRE is an implementation providing workload attestation and issuing SVIDs (SPIFFE Verifiable Identity Documents). X.509-SVIDs can be used in mTLS; JWT-SVIDs can be used for certain token protocols. Workloads prove their identity to servers via certificate chains or tokens accepted by the trust domain.

### 7.1. Verifying mTLS identity

With mTLS, both client and server validate each other's certificates. The server must check:

- The certificate chain leads to a trusted trust bundle.
- The certificate is unexpired and unrevoked per the system's mechanism.
- The SAN URI/SPIFFE ID matches the allowed trust domain and workload identity.
- Trust domains and selectors do not accept overly broad wildcards.
- Permissions associated with the identity map to specific service/action policies.

Enabling two-way TLS alone is insufficient if any certificate in the same trust domain is permitted to call any API. Authorization based on SPIFFE ID or specific identity attributes is required.

### 7.2. Proxy/service mesh

A service mesh can automatically issue certificates and perform mTLS between sidecars. This avoids having each application manage private keys itself, but you must verify:

- Sidecar proxies are properly configured and certificate rotation works.
- Ingress/egress gateways authenticate identities across mesh boundaries.
- `AuthorizationPolicy` restricts source principal, destination, and operation.
- Client-supplied identity headers are never trusted; gateways must strip spoofed headers and only generate headers after verifying the peer.
- Traffic bypassing sidecars or unmanaged ports remains blocked by network/pod policies.

Service mesh mTLS authenticates workloads at the transport layer. APIs must still validate user tokens, scopes, object-level, and property-level authorization when required by business logic.

## 8. Separating Identities for Build, Deploy, and Runtime

CI/CD pipelines and production-running applications are two distinct workloads with different duties and permissions.

| Identity | Duty | Permissions it should have |
| --- | --- | --- |
| Build job | Build, test, scan, and sign artifacts | Read dependencies, push artifacts to registry; no access to production data. |
| Deploy job | Update Deployments/Helm releases | Modify only assigned resources within a specific namespace/environment. |
| Runtime ServiceAccount | Run the API and call dependencies | Runtime-only permissions such as reading needed config, calling services, or accessing required object prefixes. |
| Human operator | Debug, approve, and handle incidents | Individual permissions, MFA, time limits, and auditing; never share service credentials. |

Do not use a single cloud service account with permissions to deploy clusters and read production data for both CI and runtime. If a build runner is compromised, broad deploy/runtime permissions expand the attack surface. Prefer OIDC federation from CI providers with trust policies constrained to exact repositories, branches/environments, and workflow identities.

## 9. Hardening Containers and Pods

Workload identity is only valuable when tokens/private keys are difficult to steal. Runtime hardening reduces the likelihood of an attacker reading credentials or escaping a container.

### 9.1. Docker images and processes

Minimal Dockerfile example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In production, pin base images by digest, use scanned images, apply patches, and maintain SBOM/provenance per supply chain processes. Never copy `.env`, private keys, kubeconfigs, or credentials into image layers. `USER` in a Dockerfile is one layer; Kubernetes `securityContext` can override or add settings, so verify the actual runtime identity.

### 9.2. Pod securityContext

Deployment example with common hardening controls:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/orders-api:1.8.2
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 1
              memory: 512Mi
```

Examples must be adapted to the application and cluster policy. If the app needs to write files, mount an `emptyDir` to the exact writable directory rather than opening the entire root filesystem. Limit ephemeral storage if the cluster supports it. Never add `privileged: true`, `hostPath`, `hostNetwork`, or broad Linux capabilities to "quickly fix" a permission error.

### 9.3. Pod Security Standards and admission policies

Enforce Pod Security Admission at the `restricted` level where workloads are compatible; otherwise, create an exception with an owner, justification, and expiration. Policy engines like Kyverno or Gatekeeper can block:

- Containers running as root or privileged outside policy.
- `allowPrivilegeEscalation: true`.
- Missing capability drops.
- Missing required seccomp profiles.
- Unapproved host namespaces or `hostPath`.
- Images not from trusted registries or not pinned per policy.
- Default ServiceAccounts or unnecessary token mounts.

Admission policies check configurations at resource creation time; runtime monitoring is still needed to detect drift and anomalous post-deploy behavior.

## 10. Network Policy and Identity

`NetworkPolicy` restricts network flows between Pods and namespaces based on selectors/IPs/ports depending on the CNI. It reduces network exposure but does not by itself prove which service a caller is. A Pod matching the same selector could still be a different workload if labels/policies are overly broad.

Combine:

- Default-deny ingress/egress for sensitive namespaces or workloads.
- Allow egress only to DNS, identity providers, dependencies, and required endpoints.
- Allow ingress only from gateways/services with clear responsibilities.
- mTLS/workload identity to verify service callers.
- Application authorization to check actions, scopes, tenants, and objects.
- Egress controls to mitigate SSRF and access to metadata/internal admin endpoints.

Do not rely on source IP or namespace as the sole identity. Pod IPs change; multiple Pods share nodes/NAT; network topology does not fully reflect workload identity.

## 11. Secrets and Credentials in Containers

Never bake secrets into images or commit manifests containing real values. Prefer workload identity to fetch short-lived credentials from cloud/secret managers. When static secrets are necessary:

- Store in a secret manager or Kubernetes Secret encrypted at rest with restricted RBAC.
- Mount only into containers that use them, as read-only files where appropriate.
- Avoid passing secrets via command-line arguments or environment variables if process inspection, debug dumps, or manifests could expose them.
- Never log secrets, tokens, private keys, or connection strings containing passwords.
- Rotate by version/lease and support reloading without baking credentials into images.
- Separate secrets by workload/environment and do not share them across namespaces with different trust levels.

Kubernetes Secrets are stored in etcd by default; encryption at rest, RBAC, backups, and etcd access controls must be configured. Base64 in YAML is encoding, not encryption. Workload identity reduces the need for long-lived cloud access keys, but it does not eliminate all application secrets.

## 12. API Authorization After Verifying Workload

After verifying workload identity, the API must map the identity to least-privilege permissions:

| Workload identity | Actions that may be granted | Actions that should not be granted by default |
| --- | --- | --- |
| `orders-api` | Call payment authorization with narrow scope and valid order reference | Refund arbitrary payments, read all customers, or access admin APIs. |
| `report-worker` | Read exported data within assigned tenants | Read the entire database or modify user roles. |
| `image-processor` | Read staging files and write thumbnails to a dedicated prefix | Read production secrets or access the metadata service. |
| `notification-worker` | Send notifications via provider under template/recipient policies | Access payment credentials or alter order states. |

Policies can use OAuth scopes, audiences, service identities, mTLS principals, and application-level permissions. On every request, verify:

1. The credential is signed by a valid issuer/trust domain.
2. The subject is an authorized workload.
3. The audience matches the receiving API.
4. The token/certificate is within its validity period.
5. The workload has permission to invoke the function/action.
6. The tenant and object lie within granted scope.
7. Business rules and state transitions are valid.

If a gateway passes identity via a header such as `X-Authenticated-Service`, ensure the gateway has verified mTLS/token, stripped any client-supplied headers of the same name, and protected the gateway-to-backend connection. The backend must never trust that header if any path bypasses the gateway.

## 13. Workload Identity Lifecycle

Identities must be managed from workload creation through deletion or revocation:

```mermaid
stateDiagram-v2
    [*] --> REGISTERED: create ServiceAccount/trust mapping
    REGISTERED --> ACTIVE: workload deployed
    ACTIVE --> CREDENTIAL_ISSUED: token/SVID issued
    CREDENTIAL_ISSUED --> ACTIVE: refresh/renew
    ACTIVE --> ROTATING: rotate signing key/trust config
    ROTATING --> ACTIVE: verifier accepts new key under overlap policy
    ACTIVE --> REVOKED: workload disabled or incident
    REVOKED --> DECOMMISSIONED: remove bindings and credentials
    DECOMMISSIONED --> [*]
```

Control points:

- Ownership of the ServiceAccount and workload must be explicit.
- Trust policies must not automatically widen when changing namespaces, clusters, or service names.
- Tokens/certificates must have short lifetimes and safe refresh mechanisms.
- Signing keys/JWKS and CAs/trust bundles must have rotation procedures.
- When a workload is deleted, revoke bindings/permissions and prevent issuing new credentials.
- During an incident, disable the identity or trust mapping, rotate affected credentials, and check for still-valid tokens/certificates.
- Delete role bindings, federated credentials, IAM policies, and unused secrets upon decommissioning.

Offline JWTs generally cannot be revoked instantaneously across all verifiers if verifiers only check signatures and `exp`. Therefore, short TTLs, narrow audiences, denylists/introspection, or bound-object state checks may be required depending on risk. Never claim a token is immediately invalidated upon Pod deletion if relying parties still accept the old token until expiration.

## 14. Threat Model and Attack Scenarios

| Scenario | Risk | Controls |
| --- | --- | --- |
| Container suffers RCE | Attacker reads process tokens/secrets | Non-root, read-only FS, minimal token mounts, sandboxing, short credential TTLs, and egress control. |
| Sidecar compromised | Sidecar uses Pod's shared credentials | Do not mount tokens unless needed; restrict sockets/ports and policies. |
| Over-privileged ServiceAccount | Attacker reads Secrets or creates Pods/RoleBindings | Least-privilege RBAC, RoleBinding reviews, admission policies, and `can-i` testing. |
| Pod accesses node metadata | Obtains shared node/cloud credentials | Workload identity federation, metadata egress restrictions, and minimal node roles. |
| Token used with wrong audience | Token replayed against another API | Strict audience binding at every relying party. |
| Wildcard trust policy | Workloads outside namespace/cluster obtain role | Bind issuer, subject, namespace, ServiceAccount, and audience. |
| Token logged | Credentials leaked via SIEM/APM | Redaction, allowlist logging, secret scanning, and incident rotation. |
| Spoofed Pod labels | Network/policy selects wrong workload | Never rely solely on workload-controlled labels as identity; combine admission and cryptographic identity. |
| Spoofed identity headers | Backend trusts caller-sent headers | Gateway strips inbound headers, verifies peer, and secures gateway-to-backend channel. |
| Node compromise | Multiple Pods on node may be affected | Node hardening, workload separation, patching, and appropriate cluster boundaries. |

## 15. Testing Containers, Pods, and Workload Identity

Testing must verify both the issued identity and effective permissions. Checking only that a Pod has `serviceAccountName` does not prove tokens carry the right audience or that IAM policies are restricted.

| Scenario | Expected outcome |
| --- | --- |
| Pod runs with right ServiceAccount | Token subject/identity matches registered workload. |
| Pod uses `default` ServiceAccount | Admission/policy rejects or alerts if disallowed. |
| Workload does not need Kubernetes API | ServiceAccount token is not automatically mounted. |
| Wrong token audience | API/STS rejects the token. |
| Wrong token issuer | Trust chain verification fails; request rejected. |
| Expired or not-yet-valid token | Rejected; SDK refreshes per policy. |
| Invalid signature/untrusted JWKS | Rejected. |
| ServiceAccount in different namespace | Federation trust policy rejects. |
| Different ServiceAccount name | Does not receive another workload's IAM role/credentials. |
| RBAC read Secret | `no` if workload is not granted permission. |
| RBAC create Pod/RoleBinding | `no` unless an approved use case exists. |
| Pod disallowed from calling cloud API | STS/IAM denies; no fallback to node credentials. |
| Pod deleted/revoked | No new credentials issued; old credentials expire per TTL/revocation design. |
| Sidecar does not need token | Token volume is not mounted into the sidecar. |
| Container runs as root/privileged | Admission policy rejects per baseline. |
| Read-only root filesystem | App writes only to explicitly allowed volumes. |
| Network egress to metadata/admin endpoints | Blocked unless the workload has a legitimate need. |
| mTLS certificate with wrong SPIFFE ID | Peer rejected or denied authorization. |
| Spoofed client identity header | Gateway/backend does not trust caller-supplied headers. |
| Runtime identity calls disallowed action | API denies per function/object/business authorization. |

### 15.1. Testing in the pipeline

CI/CD can validate manifests and policies before deployment:

- Dedicated ServiceAccount declared with an owner in the catalog/deployment metadata.
- Pod does not use `default` outside exceptions.
- `automountServiceAccountToken` set according to need.
- `securityContext` meets non-root, no privilege escalation, dropped capabilities, and seccomp requirements.
- No `privileged`/`hostPath`/host namespaces outside policy.
- Image digest, registry, and signature meet supply-chain policies.
- `Role`/`RoleBinding` contain no wildcards or dangerous permissions outside allowlists.
- Federation trust accepts only specified issuers/subjects/audiences.

Post-deploy, run integration tests from real Pods to verify token exchange, audience, IAM access, and denied actions. Policy unit tests do not prove cluster/cloud configurations were actually applied.

## 16. Logging, Auditing, and Monitoring

Workload identity generates events that must be monitored:

- Token requests, token exchanges, and credential refresh successes/failures.
- JWT issuer/audience/subject mismatches.
- RBAC `Forbidden` events and `Role`/`RoleBinding` changes.
- Federated credential or IAM policy modifications.
- mTLS handshake failures, expiring certificates, or invalid SPIFFE IDs.
- Pods running with unexpected ServiceAccounts.
- Metadata endpoint accesses, anomalous egress, and credential provider fallbacks.
- Container restarts, image digest changes, and admission policy violations.

Audit logs can record workload reference, namespace, ServiceAccount, issuer, audience, action, decision, reason code, and timestamp. Never log raw JWTs, access tokens, private keys, certificate private material, or full `Authorization` headers. Metric labels should have bounded values; avoid Pod UIDs, token IDs, or request IDs as labels if they cause high cardinality.

Kubernetes audit logs and cloud audit logs should be linked via correlation/operation references to investigate token issuance, RBAC changes, and resource accesses. Restrict read access to logs because workload and IAM metadata can expose system architecture.

## 17. Deployment Checklist

- [ ] Every workload has a dedicated ServiceAccount/identity with an owner and permission scope.
- [ ] Pods explicitly declare `serviceAccountName`; `default` is not used arbitrarily.
- [ ] Token automounting is disabled when unnecessary; when needed, projected tokens specify explicit audience and lifetime.
- [ ] Tokens are mounted read-only and only into containers that actually need them.
- [ ] No long-lived cloud access keys are stored in images, source, or manifests.
- [ ] Cloud federation trusts bind issuer, subject, namespace, ServiceAccount, and audience.
- [ ] RBAC grants only required verbs/resources; no wildcards or broad cluster permissions.
- [ ] Build, deploy, runtime, and human operators use separate identities.
- [ ] Tokens/certificates have TTLs, refresh, rotation, and revoke/decommission procedures.
- [ ] Resource servers verify issuer, signature, audience, expiry, and subject.
- [ ] mTLS/SPIFFE verifies trust domain and identity; authorization still restricts actions.
- [ ] Containers run non-root, drop capabilities, disable privilege escalation, and use seccomp.
- [ ] Pods are non-privileged with no `hostPath`/host namespaces outside approved exceptions.
- [ ] Root filesystems are read-only with writable volumes constrained.
- [ ] NetworkPolicy/egress controls restrict dependencies and metadata endpoints.
- [ ] Source IP, namespace, Pod labels, or identity headers are never trusted in isolation.
- [ ] APIs continue verifying scopes, tenants, objects, properties, and business rules.
- [ ] Token exchange/RBAC/identity failures are audited without logging credentials.
- [ ] CI and runtime tests verify both granted and denied permissions.

Containers and Pods provide packaging, scheduling, and workload isolation; workload identity provides verifiable identity for service-to-service connections. When dedicated ServiceAccounts, narrow-audience projected tokens, cloud federation or mTLS, least-privilege RBAC, and container hardening are deployed together, systems reduce reliance on static credentials and limit blast radius when a workload is compromised. Identity only identifies the caller; the API must still enforce function, object, property, and business authorization before accessing data.
