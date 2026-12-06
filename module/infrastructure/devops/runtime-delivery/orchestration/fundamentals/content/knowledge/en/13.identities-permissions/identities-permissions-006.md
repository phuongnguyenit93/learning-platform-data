# Managing Application Identities When Calling Platform and External Services

An application running in Kubernetes may need to call the Kubernetes API to read workload status, access Secrets, or create resources; at the same time, it may also call databases, object storage, message brokers, or external provider APIs. Every call requires an identity that the target service can verify and a permission set matching the allowed actions.

Kubernetes provides ServiceAccounts to represent workloads when calling the Kubernetes API. RBAC decides what a ServiceAccount is allowed to do with cluster resources. When calling external services, the application needs an identity mechanism trusted by the target system, such as workload identity federation to exchange a short-lived OIDC token for a cloud principal's credentials, or credentials issued from a secret manager. A ServiceAccount does not automatically gain access to external services merely because the Pod runs in the cluster.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, managing identities per workload helps limit access scope, avoid sharing credentials across multiple applications, control token lifecycles, and accurately diagnose authentication or authorization failures.

## 1. Identity and Permissions Are Two Separate Steps

When an application calls a service, the target system normally needs to answer two questions:

1. **Authentication:** Who is sending the request? Are the credentials valid and issued by a trusted issuer?
2. **Authorization:** Which actions on which resources is that identity allowed to perform?

A request can authenticate successfully yet still be denied due to missing permissions. For example, the API server recognizes that a request comes from a Pod's ServiceAccount in the `production` namespace, yet RBAC does not grant permission to read Pods in that namespace. Similarly, a cloud provider may authenticate a workload identity successfully, yet an IAM policy denies reading an object in a bucket.

~~~mermaid
flowchart TD
    A["Workload creates request"] --> B["Send token or credentials"]
    B --> C["Authentication: verify identity"]
    C --> D{"Valid identity?"}
    D -->|"No"| E["401 / authentication error"]
    D -->|"Yes"| F["Authorization: check permissions"]
    F --> G{"Allowed?"}
    G -->|"No"| H["403 / denied"]
    G -->|"Yes"| I["Service performs action"]
~~~

These concepts should not be conflated with network connectivity. A Pod may resolve DNS and open a TCP connection to the API, yet the request can still be rejected due to an invalid token or insufficient permissions. Conversely, valid credentials will not make a request succeed if NetworkPolicy or a firewall blocks the path.

## 2. ServiceAccount Represents a Workload in Kubernetes

### 2.1. Which ServiceAccount Does a Pod Use?

Every namespace has a ServiceAccount named `default`. If a Pod does not specify another identity, Kubernetes assigns that namespace's `default` ServiceAccount. This is convenient initially, but a single default identity should not be shared by all applications when workloads have different permission needs.

Declaring a dedicated ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
automountServiceAccountToken: false
~~~

A Pod selects a ServiceAccount via the `serviceAccountName` field:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: production
spec:
  serviceAccountName: orders-api
  containers:
    - name: api
      image: example/orders-api:2.4.0
~~~

For a Deployment, StatefulSet, Job, or CronJob, this field sits inside the corresponding Pod template. When the workload is created, Pods receive the declared ServiceAccount identity.

A ServiceAccount is identified within the cluster by its namespace and name. The subject typically appears in RBAC or audit logs in the form:

~~~text
system:serviceaccount:production:orders-api
~~~

Separating ServiceAccounts by application, namespace, and environment keeps access scope clear. Never share one broad-permission ServiceAccount across all workloads just to reduce the number of resources to manage.

### 2.2. Not Every Pod Needs an API Access Token

By default configuration, Kubernetes may mount a ServiceAccount token into a Pod so the application can authenticate with the API server. If a workload only serves traffic and calls business services without calling the Kubernetes API, automatic token mounting can be disabled:

- Set `automountServiceAccountToken: false` on the ServiceAccount.
- Or set the same field on the Pod spec to override it for that Pod.

The example above disabled automatic mounting. If the application needs to call the Kubernetes API, enable it or supply a projected token with an appropriate audience. Do not issue tokens out of habit to every container when there is no need.

Containers in the same Pod share the Pod's ServiceAccount identity. If only one container needs a token, use a projected volume and mount that volume only into the container needing access to the API or external service. This reduces how many containers can read credentials, though containers in the same Pod must still be considered within the same trust boundary.

## 3. ServiceAccount Tokens: Audience, Lifetime, and Rotation

### 3.1. How Are Tokens Issued?

Modern Kubernetes uses the TokenRequest mechanism and projected ServiceAccount tokens to issue tokens with a lifetime and audience. Kubelet can request a token for the Pod and mount it as a projected volume. The token has an expiration timestamp; kubelet automatically refreshes it before expiration according to platform behavior.

Default tokens used to authenticate with the Kubernetes API carry an audience accepted by the API server. A token is not a permanent cluster-wide shared password. Applications should read the token from the mounted file and use a client library capable of picking up the refreshed token when the file is updated.

Tokens issued under the modern mechanism typically have shorter lifetimes and are bound to the Pod/ServiceAccount context. Legacy long-lived Secret tokens may still exist in some clusters or compatibility configurations, but new ones should not be created just for long-term convenience.

### 3.2. Audience Restricts Where a Token Is Accepted

The audience is the intended recipient or service for which the token is issued. The authenticating service must verify the `aud` claim alongside issuer and subject. A token intended for the Kubernetes API should not be accepted by default by an external service.

When a workload needs a token for a specific service, a projected token with the corresponding audience can be requested:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-uploader
  namespace: production
spec:
  serviceAccountName: report-uploader
  automountServiceAccountToken: false
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: sts.example.com
              expirationSeconds: 3600
  containers:
    - name: uploader
      image: example/report-uploader:1.0
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/workload-identity
          readOnly: true
~~~

This example requests a token with audience `sts.example.com` and mounts it only into the `uploader` container. This alone does not grant object storage read access. The external identity system must trust the cluster's issuer, verify subject/audience, and map the workload to an appropriate principal or role. Trust and exchange configuration depends on the provider.

Never send tokens to arbitrary endpoints. If the audience or issuer does not match, the target service must reject the token. This provides a layer of protection so stolen tokens cannot easily be replayed against another service.

### 3.3. Rotation and How Applications Read Tokens

Projected tokens are refreshed according to their lifetime. Applications must re-read the token file contents rather than reading it once at startup and caching the old token in memory indefinitely. Official Kubernetes client libraries generally support reloading token files; with custom clients, verify how the library handles updated files.

Never log tokens, bake tokens into images, commit them to Git, or paste tokens into tickets or chats. When debugging, inspect mount paths, file permissions, and token expiration without printing raw credentials to the screen.

## 4. RBAC Limits Kubernetes API Call Permissions

The ServiceAccount answers who the workload is. RBAC decides which Kubernetes resources that workload can operate on.

Key components:

- **Role:** Permission set within a single namespace.
- **RoleBinding:** Attaches a Role or ClusterRole to a user, group, or ServiceAccount in one namespace.
- **ClusterRole:** Cluster-scoped permission set, or one that can be referenced from a RoleBinding.
- **ClusterRoleBinding:** Attaches a ClusterRole cluster-wide.

Example of an application that only needs to read Pods in the `production` namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-pod-reader
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-reader
~~~

The RoleBinding above grants Pod read permissions in the `production` namespace to the `orders-api` ServiceAccount. It does not grant permission to read Pods in other namespaces, nor to modify Deployments, create Secrets, or read all cluster resources.

If an application does not need to call the Kubernetes API, do not create a Role/RoleBinding for it. An identity with no extra permissions limits blast radius if a token leaks.

### 4.1. Grant Only the Exact Resources and Verbs

An RBAC rule includes API group, resource, verb, and optionally `resourceNames`. Common verbs:

| Verb | Meaning |
|---|---|
| `get` | Read a specific object. |
| `list` | List objects. |
| `watch` | Watch for changes. |
| `create` | Create objects. |
| `update` | Update objects. |
| `patch` | Partially modify objects. |
| `delete` | Delete objects. |

Avoid wildcard resources or verbs when a workload only needs specific operations. In particular, Secret read permissions can expose credentials for many workloads in a namespace. Do not grant `create pods`, `exec`, `attach`, or `impersonate` unless the application has an explicit, controlled requirement.

A RoleBinding can reference a ClusterRole while still limiting the grant to the RoleBinding's namespace. Only a ClusterRoleBinding grants permissions cluster-wide. Do not use a ClusterRoleBinding for an application that only needs to read resources in one namespace.

### 4.2. RBAC Does Not Replace Application-Layer Authorization

RBAC controls operations on the Kubernetes API. It does not decide whether an end user may view an invoice, edit an order, or access a database record.

For example, `orders-api` having permission to read Pods does not mean every user calling `orders-api` is permitted to read Pods. The application still must authenticate clients and enforce business-logic authorization. Similarly, databases have their own users/roles and policies; RBAC permissions do not automatically translate into SQL privileges.

## 5. Calling External Services with Workload Identity

A workload may need to access object storage, cloud APIs, secret managers, message brokers, or SaaS services. A Kubernetes ServiceAccount token is meaningful to an external service only if that service is configured to trust the corresponding issuer and claims, or if a credential exchange mechanism exists.

### 5.1. Workload Identity Federation

Typical pattern:

1. Pod runs with a dedicated ServiceAccount.
2. Kubelet mounts an OIDC ServiceAccount token with an appropriate audience.
3. Workload sends the token to the provider's Security Token Service (STS) or federation endpoint.
4. Provider verifies signature, issuer, audience, and subject.
5. Policy maps the ServiceAccount subject to a cloud principal or role.
6. Workload receives short-lived credentials to call the external API.

~~~mermaid
sequenceDiagram
    participant W as Workload Pod
    participant K as Kubernetes issuer
    participant S as Cloud STS / Federation
    participant A as External API
    W->>K: Request projected ServiceAccount token
    K-->>W: OIDC token with audience
    W->>S: Exchange token for credentials
    S->>S: Verify issuer, subject, audience, and policy
    S-->>W: Short-lived credentials
    W->>A: Call API with credentials
    A-->>W: Check permissions and return result
~~~

The key benefit is that the workload does not need to store a long-lived access key in its image or manifest. Credentials are issued for the Pod/ServiceAccount identity with a short lifetime. When the Pod or binding is revoked, the system stops issuing new credentials according to policy and token lifetime.

Cloud platforms vary in implementation, such as mapping a Kubernetes ServiceAccount to an IAM role/service account or using workload identity federation. You must properly configure the OIDC issuer, audience, subject conditions, role binding, and target resource policy. Creating a ServiceAccount inside the cluster alone is not enough to be trusted by a cloud provider.

### 5.2. Tightly Constrain the Subject

A ServiceAccount subject typically has the form:

~~~text
system:serviceaccount:<namespace>:<service-account-name>
~~~

Trust policies must constrain the exact issuer, audience, and subject. If a policy allows every ServiceAccount in the cluster or every subject from an issuer, unrelated workloads could exchange tokens for external credentials.

Separate identities by application and environment, for example:

- `production/orders-api` can only read the `orders-prod` bucket.
- `production/report-uploader` can only write to the `reports/` prefix.
- `staging/orders-api` only accesses staging resources.
- A migration Job has its own identity that only exists for the duration of the task.

Never share one broad cloud role across every Pod in a cluster. If multiple workloads share an identity, audit logs cannot pinpoint which workload performed an action, and revoking permissions for one application impacts others.

### 5.3. Integration Pattern Examples

| Pattern | How It Works | What to Verify |
|---|---|---|
| OIDC federation with cloud STS | Exchanges ServiceAccount token for short-lived credentials. | Issuer, audience, subject, trust policy, and IAM permissions. |
| Cloud-managed workload identity | Platform maps ServiceAccount to a cloud principal. | Provider-specific annotations/bindings, node pool, and policies. |
| Secret manager credential issuance | Agent or CSI provider fetches secrets per workload identity. | Secret path permissions, rotation, and caching. |
| Static credentials in Secret | Pod reads administrator-provisioned credentials. | Encryption at rest, RBAC, rotation, permission scope, and preventing log leaks. |
| mTLS between workloads | Workloads use certificates to prove identity to a service mesh or server. | Trust bundle, certificate rotation, SAN identity, and authorization policy. |

mTLS authenticates both ends of a connection at the TLS layer. It can provide service identity and transport encryption, yet policies are still required to define which workload may call which API. Successful TLS does not imply the business request is authorized.

## 6. Without Federation: Secure Credential Management

Not every external system supports OIDC federation or workload identity. When static or managed credentials must be used, retrieve them from a secret management source and minimize their lifetime and scope.

Kubernetes Secrets can deliver sensitive data to Pods via volumes or environment variables. However, a Secret does not automatically guarantee data is encrypted in every cluster. Verify API datastore encryption at rest, RBAC, node access permissions, auditing, and backup procedures.

Example mounting a Secret as a file:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: partner-client
  namespace: production
spec:
  serviceAccountName: partner-client
  containers:
    - name: client
      image: example/partner-client:1.0
      volumeMounts:
        - name: partner-credential
          mountPath: /var/run/partner
          readOnly: true
  volumes:
    - name: partner-credential
      secret:
        secretName: partner-api-credential
        defaultMode: 0400
~~~

The application reads the credential from the file under `/var/run/partner`. Never put plaintext credential values directly in YAML committed to Git, Dockerfiles, command lines, or logs. If using environment variables, note that values can leak via crash dumps, debug outputs, or observability tools able to inspect process environments.

Secrets should only be readable by the right ServiceAccount and namespace. For rotation requirements, verify whether the application reloads the file when the Secret volume updates or requires restarting/reloading the Pod. When secrets are injected via environment variables, Pods normally must be recreated to pick up new values.

An external secret manager or CSI Secrets Store provider can avoid storing long-lived credentials directly in Kubernetes Secrets, depending on architecture. Whichever option is chosen, check caching behavior, rotation, revocation, and failure behavior when the secret manager is unreachable.

## 7. Access Permissions Must Follow Least Privilege

Least privilege means an identity holds only the permissions needed to accomplish its current task. Practical principles:

1. Create a dedicated ServiceAccount for each application or group of workloads sharing the same trust boundary.
2. Disable token automounting when the workload does not need to call the Kubernetes API or does not need a projected token.
3. Grant Roles within a namespace rather than ClusterRoleBindings when permissions are needed only inside that namespace.
4. Grant only the required resources and verbs; avoid wildcards.
5. Do not grant broad Secret read access to applications that only need to read Pods.
6. Separate read and write permissions when workloads serve different roles.
7. Use dedicated cloud roles per workload and environment.
8. Prefer short-lived credentials with automatic rotation.
9. Review audit logs to verify which identity performed actions.
10. Maintain a revocation procedure when workloads, namespaces, or applications are decommissioned.

Namespaces help group and isolate some resources, but should not be treated as the sole security boundary. Combine RBAC, NetworkPolicy, admission policies, node isolation when required, secret management, and target service policies.

## 8. Identity Lifecycle During Rollouts, Scaling, and Pod Replacement

Workload identities must remain consistent when controllers create new Pods:

- Deployments create Pods from the same Pod template; new Pods use the same declared ServiceAccount.
- StatefulSets create Pods by ordinal; each Pod may share the StatefulSet's ServiceAccount or use separated identities if architecture demands.
- Jobs/CronJobs create Pods from a template; assign dedicated identities to batch tasks and limit their lifetimes.
- HPA scales replicas up; every new Pod uses the same ServiceAccount, increasing the number of clients holding credentials.
- Rollouts may run old and new Pods concurrently; both versions can use the identity during the transition.

If a ServiceAccount holds broad permissions, scaling from 2 to 20 replicas multiplies the number of processes capable of exercising those permissions. If an external credential has connection limits or per-principal rate limits, account for the impact of replica scaling.

When permissions change, updated RoleBindings take effect for all Pods using that ServiceAccount. Recreating Pods is not required solely for RBAC changes, though applications may need restarting if tokens or credentials were provisioned in a specific way. When changing the ServiceAccount in a Pod template, the Deployment triggers a Pod rollout.

When revoking an identity, handle every layer:

- Delete or narrow RoleBindings/ClusterRoleBindings.
- Revoke or update trust bindings on the cloud/provider side.
- Invalidate issued static credentials or secrets.
- Delete old workloads and verify remaining Pods.
- Wait for short-lived credentials to expire or use the provider's revocation mechanism.
- Check audit logs after changes.

Deleting a ServiceAccount does not always immediately invalidate all already-issued credentials or active sessions. Tokens may remain valid until expiration or until rejected by the issuer/resource server per its specific mechanism. Therefore, revocation must include policies at the target service and credential expiration.

## 9. End-to-End Example: API Reading Kubernetes Status and Writing Reports to Object Storage

Suppose a `report-uploader` workload needs two distinct capabilities:

- Read the list of Pods in the `reports` namespace to gather status information.
- Write report files to an external bucket.

Do not share one credential for both purposes. Separate them:

- A dedicated ServiceAccount for `report-uploader`.
- A Role/RoleBinding permitting only `get`/`list`/`watch` on Pods in the `reports` namespace.
- Workload identity federation mapping the ServiceAccount to a cloud role permitted only to write under the `reports/` bucket/prefix.
- Separate tokens for the Kubernetes API and STS with distinct audiences.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-uploader
  namespace: reports
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-pod-reader
  namespace: reports
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-uploader-pod-reader
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: report-uploader
    namespace: reports
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: report-pod-reader
---
apiVersion: v1
kind: Pod
metadata:
  name: report-uploader
  namespace: reports
spec:
  serviceAccountName: report-uploader
  automountServiceAccountToken: false
  containers:
    - name: uploader
      image: example/report-uploader:1.0
      volumeMounts:
        - name: k8s-api-token
          mountPath: /var/run/k8s-api-identity
          readOnly: true
        - name: external-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: k8s-api-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: https://kubernetes.default.svc
              expirationSeconds: 3600
    - name: external-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: sts.example.com
              expirationSeconds: 3600
~~~

This is an illustrative configuration. The Kubernetes API audience must match the audience accepted by the cluster's API server; the STS endpoint and trust policy must be configured separately. Because the API token volume is mounted at a custom path, the application must configure its Kubernetes client to read the token from **/var/run/k8s-api-identity/token** and provide the API server endpoint and trusted CA bundle per cluster configuration. When the token refreshes, the client must re-read the file. For external identity, exchange the token with STS via the provider protocol, then use the short-lived credentials to write objects.

If the workload does not need to call the Kubernetes API, omit the Role/RoleBinding and the API token volume; retain only the identity needed for object storage. Never grant broader permissions just because the application might need them in the future.

## 10. Diagnosing Authentication and Authorization Failures

When a request is denied, classify the error before modifying permissions.

| Symptom | Likely Layer | How to Check |
|---|---|---|
| HTTP 401 from Kubernetes API | Missing or expired token, wrong audience, untrusted issuer, or invalid token. | Check ServiceAccount, projected token volume, lifetime, audience, and API server authentication config. |
| HTTP 403 from Kubernetes API | Authentication succeeded, but RBAC lacks permission or admission policy denied it. | Check Role/RoleBinding, verb, resource, namespace, and policies. |
| Cloud STS rejects token | Issuer, audience, subject, or trust condition mismatch. | Compare OIDC issuer, `aud`/`sub` claims, and provider-side bindings. |
| External API returns 403 | Valid credentials, but IAM/resource policy denies the operation. | Check principal, role, resource scope, and target service policy. |
| Token file does not exist | Token automount disabled or wrong projected volume/mount path. | Inspect Pod spec, `volumes`, and `volumeMounts`. |
| Token expires in long-running app | Application reads token only once or does not handle rotation. | Check client library and token file reload mechanism. |
| Some Pods succeed while others fail | Replicas use different ServiceAccount, namespace, image, or configuration. | Compare Pod template, owner, token audience, and metadata. |
| Network timeout before receiving 401/403 | Network, DNS, routing, policy, or endpoint issue. | Check DNS, Service, NetworkPolicy, TLS, and connectivity before investigating RBAC. |

### 10.1. Checking Kubernetes Permissions with `kubectl auth can-i`

Example checking whether the ServiceAccount can list Pods in the `reports` namespace:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:reports:report-uploader \
  -n reports
~~~

Checking another action:

~~~bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:reports:report-uploader \
  -n reports
~~~

A `no` result indicates RBAC does not grant permission for the tested action. A `yes` result indicates the authorizer permits it under current configuration; it does not prove the token inside the Pod is valid or that the network path works. The user running impersonation commands needs permission to impersonate the corresponding subject.

### 10.2. Viewing ServiceAccounts and RoleBindings

~~~bash
kubectl get serviceaccount report-uploader -n reports -o yaml
kubectl get role,rolebinding -n reports
kubectl describe rolebinding report-uploader-pod-reader -n reports
kubectl get pod report-uploader -n reports -o yaml
~~~

Inspect `serviceAccountName`, `automountServiceAccountToken`, projected volumes, mount paths, and audiences. Do not run `cat` on tokens or print JWTs into logs while troubleshooting. If inspecting claims is necessary, use a secure internal tool that displays only issuer, subject, audience, and expiration without exposing raw token values.

### 10.3. Distinguishing RBAC from NetworkPolicy

RBAC controls operations against the Kubernetes API after a request is authenticated. NetworkPolicy controls network traffic between Pods as enforced by the CNI. A policy allowing TCP to the API server does not grant permission to read Pods; likewise, a RoleBinding allowing Pod reads does not open a network path if egress is blocked.

When requests time out, investigate DNS, routing, CNI, firewalls, and NetworkPolicy. When the API returns `401`, investigate credentials. When it returns `403`, investigate authorization or target service policies. Never attempt to fix a `403` error by opening NetworkPolicies; these two mechanisms govern separate layers.

## 11. Auditing and Tracking Identity Usage

Audit logs answer which identity called an API, which action it took, on which resource, and with what outcome. For the Kubernetes API, audit events can record `user.username`, `user.groups`, `verb`, `objectRef`, `sourceIPs`, and `responseStatus` depending on the audit policy.

For cloud APIs or external services, enable auditing on the target system to correlate principals, roles/sessions, resources, and actions. If all workloads share a single cloud role, it is hard to determine which Pod or application initiated an action. Dedicated identities enable more accurate tracing and revocation.

Never put credentials into logs. You can log request IDs, workload names, namespaces, service account names, cloud principal/session IDs, and authorization outcomes without recording tokens or secrets. When correlation between Kubernetes and cloud audits is needed, log non-sensitive metadata linking the Pod/ServiceAccount to the issued principal.

## 12. Common Misconceptions

- **"A Pod running inside a cluster automatically has permission to access all APIs."** A Pod may have a ServiceAccount token, yet can only do what RBAC or policies grant.
- **"A ServiceAccount is an identity for all external services."** A ServiceAccount is a Kubernetes identity; external services must trust its issuer or receive credentials via a separate federation/secret mechanism.
- **"Any service will accept a token with a valid signature."** Services must verify issuer, audience, subject, and trust policies.
- **"RBAC grants permissions to application end users."** RBAC governs the Kubernetes API; business-level authorization remains the responsibility of applications and data services.
- **"Disabling token automount breaks Pods."** Workloads that do not call the Kubernetes API typically do not need auto-mounted tokens; retain tokens only when authentication is needed.
- **"Deleting a ServiceAccount immediately revokes all credentials."** Already-issued tokens or sessions may remain valid until expiration depending on target service checks.
- **"Kubernetes Secrets are always encrypted."** Verify encryption at rest, RBAC, auditing, and node access permissions.
- **"NetworkPolicy allowing connectivity means permissions are granted."** NetworkPolicy only controls network flow; authentication and authorization are checked separately.
- **"Scaling replicas has no impact on the identity system."** More Pods create more clients, token exchanges, and connections; account for provider quotas and rate limits.
- **"One broad RoleBinding is convenient for all applications."** Shared permissions increase blast radius and make audit attribution difficult.

## 13. Self-Check Questions

1. How do authentication and authorization differ in a request to the Kubernetes API?
2. Why should dedicated ServiceAccounts be created for workloads instead of using `default` for every application?
3. How does the audience of a ServiceAccount token restrict token usage?
4. Why do projected tokens need renewal, and why must applications re-read the token file?
5. How do Role/RoleBinding differ from ClusterRole/ClusterRoleBinding in permission scope?
6. Does RBAC control read permissions on objects in an external database or bucket?
7. Through which steps does workload identity federation exchange an OIDC token for short-lived credentials?
8. Why must a trust policy constrain issuer, audience, and subject?
9. When must Secrets or a secret manager be used instead of federation, and how must rotation be managed?
10. With what evidence do you distinguish a `401`, a `403`, and a network timeout?
11. Why does deleting a ServiceAccount not necessarily immediately revoke all issued sessions or credentials?
12. When HPA increases replicas, what limits on external identity systems should be evaluated?

Managing workload identities begins with identifying who the application is, which services it needs to call, and which actions are genuinely required. ServiceAccounts and tokens supply Kubernetes identity; RBAC constrains API server permissions; workload identity federation or secret managers supply credentials for external services; auditing and rotation govern the access lifecycle. By cleanly separating these layers, teams can enforce least privilege, reduce long-lived credentials, and diagnose authentication or authorization failures accurately.
