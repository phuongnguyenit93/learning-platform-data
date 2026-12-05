# Namespaces, ServiceAccounts, RBAC, and Tenant Isolation

When a service broker deploys resources on Kubernetes, the broker often interacts with multiple namespaces, service accounts, Secrets, workloads, or custom resources. If the broker uses an identity with cluster-wide administrative privileges for every request, a bug in tenant validation or a vulnerability in a handler can expose data and affect another customer's workloads.

Kubernetes provides namespaces to group resources, ServiceAccounts to identify workloads, and Role-Based Access Control (RBAC) to restrict the actions of each identity. These mechanisms form the foundation for tenant isolation, yet must be designed alongside network policies, quotas, admission policies, Secret management, and authorization checks at the service broker layer.

In the `SPRING_CLOUD_SERVICE_BROKER` module, the broker implements the Open Service Broker API (OSB API), receives provision, update, bind, and deprovision requests, and orchestrates resources on Kubernetes. This lesson focuses on mapping tenants and service instances to namespaces, separating broker identity from application identity, granting least-privilege RBAC, and preventing one tenant from accessing another tenant's resources.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role and limitations of namespaces in tenant isolation.
- Distinguish between the platform identity calling the broker, the broker calling the Kubernetes API, and the application running in a Pod.
- Choose a per-tenant, per-service-instance, or hybrid namespace model.
- Create dedicated ServiceAccounts for the broker and application workloads.
- Use Role, RoleBinding, ClusterRole, and ClusterRoleBinding with the right scope.
- Design least-privilege RBAC and understand the limitations of `resourceNames`.
- Map OSB context to verified tenants/namespaces.
- Combine RBAC with NetworkPolicy, ResourceQuota, Pod Security, and Secret management.
- Test permissions with `kubectl auth can-i` and audit cross-tenant behavior.

## 1. Namespaces Are Resource Organization Boundaries

Namespaces partition a Kubernetes cluster into separate naming scopes for many namespaced resource types such as Pod, Deployment, Service, ConfigMap, Secret, ServiceAccount, Role, and RoleBinding. Two namespaces can contain identically named resources without conflict:

```text
cluster
├── broker-system
│   ├── Deployment/broker-api
│   ├── ServiceAccount/broker-controller
│   └── Service/broker
├── tenant-acme-prod
│   ├── Deployment/orders-api
│   ├── ServiceAccount/orders-api
│   ├── Secret/orders-db-binding
│   └── ResourceQuota/tenant-quota
└── tenant-zenith-prod
    ├── Deployment/billing-api
    ├── ServiceAccount/billing-api
    └── Secret/billing-db-binding
```

In this example, the broker runs in `broker-system`; workloads for customers Acme and Zenith run in separate namespaces. Namespaces help group resources and apply RBAC and quotas by scope. However, a namespace does not automatically create a complete security boundary. Cluster-scoped permissions, privileged workloads, shared nodes, misconfigured network policies, or overly broad controller permissions can still weaken isolation.

### 1.1. A namespace is not an independent cluster

A namespace does not provide a separate kernel, control plane, node, or network. Workloads in the same cluster may still share nodes and infrastructure. A Pod granted overly broad Kubernetes API permissions can cross namespace boundaries through its identity.

Therefore:

- Use namespaces to organize resources and scope namespaced permissions.
- Use RBAC to control which identities can act on which resources.
- Use NetworkPolicy to control traffic between Pods/namespaces when supported by the CNI.
- Use ResourceQuota and LimitRange to bound resources.
- Use Pod Security Standards/admission policies to restrict privileged Pods.
- Consider dedicated clusters or node pools when isolation requirements demand stronger guarantees.

### 1.2. Namespaced and cluster-scoped resources

Not every Kubernetes resource belongs to a namespace.

| Kind | Examples | Scope |
|---|---|---|
| Namespaced | Pod, Deployment, Service, ConfigMap, Secret, ServiceAccount, Role, RoleBinding | Exists within a specific namespace. |
| Cluster-scoped | Namespace, Node, PersistentVolume, ClusterRole, ClusterRoleBinding, CustomResourceDefinition | Cluster-wide scope. |

A Role only grants permissions on namespaced resources within the namespace where the Role is created. If the broker needs to create a Namespace or manipulate cluster-scoped resources, a separate cluster-scoped permission is needed. Do not broaden all of the broker's permissions merely because one bootstrap step requires cluster-level privileges.

## 2. Choosing a Namespace Model for Tenants and Service Instances

A service broker needs a stable rule to determine which Kubernetes resources belong to which tenant. Three common models exist.

| Model | Organization | Advantages | Trade-offs |
|---|---|---|---|
| Namespace per tenant | Each tenant gets one or a few namespaces per environment | Convenient management of quotas, policies, and permissions per tenant; multiple service instances can coexist. | Requires tight control within the namespace because multiple instances share scope. |
| Namespace per service instance | Each service instance gets its own namespace | Clearer resource and permission isolation between instances. | Increases namespace count, operational overhead, and quota/policy management effort. |
| Hybrid model | Namespace per tenant/environment, with dedicated namespaces for sensitive services | Balances cost and isolation level. | Requires clear mapping and lifecycle rules. |

For example, tenant Acme might have `tenant-acme-dev` and `tenant-acme-prod`. Tenant-shared databases can be managed in the production namespace; a service holding sensitive data or requiring custom policies can be placed in its own namespace.

### 2.1. Namespaces are an architectural choice, not client-chosen IDs

Never take a `namespace` string from a request and pass it directly to the Kubernetes API. A caller could send another tenant's namespace, a system namespace, or a privileged namespace.

The broker should maintain a verified mapping:

```text
authenticated principal
        │
        ▼
authorized tenant ID
        │
        ▼
tenant/environment mapping
        │
        ▼
broker-managed Kubernetes namespace
```

The mapping can be based on the authenticated platform identity, tenant data stored in the broker, and validated OSB context. `organization_guid`, `space_guid`, namespace names, or project IDs in a request are only reference data; they do not by themselves prove the caller owns that tenant.

### 2.2. Mapping service instances and bindings

An internal service instance record can store:

| Field | Meaning |
|---|---|
| `instance_id` | ID sent by the platform in the OSB request. |
| `tenant_id` | Authenticated and authorized tenant. |
| `namespace` | Namespace chosen by the broker from a trusted mapping. |
| `resource_name` | Name of the CRD/Deployment/Service or provider-created resource. |
| `service_id`, `plan_id` | Provisioned offering and plan. |
| `state` | Internal lifecycle state. |

A binding record can link `binding_id`, `instance_id`, consumer identity, and Secret reference. Do not place raw passwords or tokens into metadata merely for convenient lookup.

## 3. Distinguishing Three Identity Layers

An OSB deployment on Kubernetes involves at least three distinct authentication boundaries:

<box>
  <list connector="solid" marker="number" gap={2}>
    <list-item>
      **Platform → broker**

      Cloud Foundry, the platform, or an OSB client authenticates to the broker using a configured mechanism such as Basic credentials, mTLS, or tokens. The broker uses this principal to identify the caller and tenant permissions.
    </list-item>
    <list-item>
      **Broker → Kubernetes API**

      The broker Pod uses a Kubernetes ServiceAccount or workload identity to call the Kubernetes API. This identity's RBAC determines which resources the broker may create/read/modify.
    </list-item>
    <list-item>
      **Application Pod → Kubernetes API/backing service**

      Tenant workloads have their own ServiceAccount if they need to call the Kubernetes API; service binding credentials are used to access databases, queues, or backing services. These two permission sets must not be merged into one.
    </list-item>
  </list>
</box>

Do not reuse platform credentials as Kubernetes API credentials. Likewise, never put the broker's ServiceAccount token into `VCAP_SERVICES`, an application's Kubernetes Secret, or binding responses. Applications should receive only credentials dedicated to the backing services they are authorized to use.

## 4. ServiceAccounts for the Broker and Workloads

A ServiceAccount is a Kubernetes identity for processes running inside a Pod. A Pod can specify `serviceAccountName`; Kubernetes supplies the token and required info as configured. A ServiceAccount does not automatically carry admin privileges: API permissions are determined by RBAC bindings attached to that identity.

### 4.1. Dedicated ServiceAccount for the broker

Create a ServiceAccount in the system namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: broker-controller
  namespace: broker-system
automountServiceAccountToken: true
```

Broker Deployment using this identity:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: broker-api
  namespace: broker-system
spec:
  replicas: 2
  selector:
    matchLabels:
      app: broker-api
  template:
    metadata:
      labels:
        app: broker-api
    spec:
      serviceAccountName: broker-controller
      containers:
        - name: broker
          image: example.invalid/service-broker:1.0.0
          ports:
            - name: http
              containerPort: 8080
```

The image in the example is just a placeholder. The broker needs a token to call the Kubernetes API, so do not disable token mounting on this Pod if it uses in-cluster authentication. The token should be short-lived, issued via a projected volume, and refreshed by the client via Kubernetes-supported mechanisms.

### 4.2. Dedicated ServiceAccount for tenant applications

Applications normally do not need to call the Kubernetes API. If unnecessary, disable automatic ServiceAccount token mounting on the Pod or ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: tenant-acme-prod
automountServiceAccountToken: false
```

Application Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: tenant-acme-prod
spec:
  replicas: 2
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
          image: example.invalid/orders-api:1.0.0
```

If an application needs the Kubernetes API, grant a ServiceAccount and RBAC only for the exact actions needed. Do not use the `default` ServiceAccount as a shared identity for all workloads when dedicated identities can be created.

### 4.3. ServiceAccount tokens

Do not create or distribute long-lived tokens unnecessarily. Modern Kubernetes supports short-lived tokens via `TokenRequest`/projected service account tokens. Tokens are bound to an audience and expiration; clients must refresh them appropriately.

Never store broker tokens in source code, images, ConfigMaps, or event payloads. When access from outside the cluster is required, prefer workload identity or platform-supported short-lived credential mechanisms over copying static tokens externally.

## 5. RBAC: Role, RoleBinding, ClusterRole, and ClusterRoleBinding

RBAC defines which identity may perform which verbs on which resources in which scope.

| Object | Scope | Role |
|---|---|---|
| `Role` | Single namespace | Grants permissions on namespaced resources within that namespace. |
| `RoleBinding` | Single namespace | Binds a Role or ClusterRole to a User, Group, or ServiceAccount; permissions apply within the binding's namespace. |
| `ClusterRole` | Cluster-wide definition | Defines permissions usable for cluster-scoped resources or bound within one or more namespaces. |
| `ClusterRoleBinding` | Cluster-wide | Binds a ClusterRole to subjects across the entire cluster. |

### 5.1. Role and RoleBinding in a tenant namespace

Suppose the broker needs to manage the custom resource `serviceinstances` in a tenant's namespace. Create a Role scoped to that namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: broker-serviceinstance-manager
  namespace: tenant-acme-prod
rules:
  - apiGroups: ["broker.example.io"]
    resources: ["serviceinstances"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
```

Bind the Role to the broker ServiceAccount residing in `broker-system`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: broker-controller-serviceinstances
  namespace: tenant-acme-prod
subjects:
  - kind: ServiceAccount
    name: broker-controller
    namespace: broker-system
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: broker-serviceinstance-manager
```

The ServiceAccount lives in namespace `broker-system`, while the RoleBinding is created in `tenant-acme-prod`. The broker receives permissions only on `serviceinstances` resources inside this tenant namespace. This does not grant the broker permission to read Secrets, modify Deployments, or access other namespaces.

When onboarding a new tenant, the corresponding Role/RoleBinding can be created after verifying the tenant. If the broker operates across multiple namespaces, establish controlled binding provisioning and revocation when a tenant/service is deactivated.

### 5.2. Using a ClusterRole via RoleBinding

You can define a reusable ClusterRole across multiple namespaces and create separate RoleBindings in each namespace. When a ClusterRole is referenced through a RoleBinding, its namespaced permissions apply only within that RoleBinding's namespace.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: broker-serviceinstance-manager
rules:
  - apiGroups: ["broker.example.io"]
    resources: ["serviceinstances"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
```

Each tenant still has its own RoleBinding pointing to the ClusterRole above. Do not create a ClusterRoleBinding for the broker if the goal is only managing service instances inside individual namespaces, because a ClusterRoleBinding opens permissions cluster-wide.

### 5.3. Do not grant broad permissions out of habit

Avoid configurations such as:

```yaml
kind: ClusterRoleBinding
roleRef:
  kind: ClusterRole
  name: cluster-admin
```

for the broker ServiceAccount merely for convenience when calling the Kubernetes API. `cluster-admin` grants control over nearly the entire cluster; a single bug in handling a tenant request could turn into a cluster-wide incident.

## 6. Designing Least Privilege for the Broker

Least privilege means each component holds only the minimum permissions needed to perform its specific task. Never have a single ServiceAccount with CRUD permissions on every resource in every namespace if the broker only needs to create one custom resource type and Secrets with deterministic names.

### 6.1. Enumerate actions before writing Roles

Build a permission matrix by function:

| Broker function | Resource to act on | Verbs likely needed |
|---|---|---|
| Inspect service instance | Instance custom resource | `get` |
| Provision | Custom resource or operator-managed resource | `create`, sometimes `get` |
| Track operation | Custom resource/status or operation record | `get`, `watch` depending on architecture |
| Update | Corresponding resource | `get`, `patch`/`update` |
| Deprovision | Corresponding resource | `get`, `delete` |
| Create binding Secret | Secret in tenant namespace | `create`; may need `get`/`update`/`delete` per lifecycle |
| Read Pod status | Pod or custom resource status | `get`/`list` only if strictly needed |

Do not grant `list` or `watch` if a handler does not need to read the entire collection. Do not grant `deletecollection`, `impersonate`, `bind`, `escalate`, or RBAC management permissions to a regular broker. Those privileged permissions can allow bypassing intended permission boundaries.

### 6.2. Be careful with Secret permissions

`get`, `list`, or `watch` permissions on Secrets can expose many credentials in a namespace. If the broker only needs to create a binding Secret, separate create permissions from read permissions and restrict other operations by name where API/RBAC supports it.

Example rule to read and update a named Secret:

```yaml
- apiGroups: [""]
  resources: ["secrets"]
  resourceNames: ["orders-db-binding"]
  verbs: ["get", "update", "patch", "delete"]
```

Important note: `resourceNames` cannot restrict a `create` operation, because the resource name in a create request is not evaluated by RBAC in the same way. Granting `create` on `secrets` can permit creating Secrets with arbitrary names in the namespace. To narrow scope, you can:

- Use a dedicated namespace for bindings/service instances.
- Separate the Secret provisioner into a small controller with a narrow API that validates names and owners.
- Use admission policies to control Secret names/labels/owners.
- Restrict read/list/watch permissions and omit them if unnecessary.
- Use a custom resource as the request so a suitably scoped controller creates the Secret according to rules.

Do not let a tenant application read another binding's Secret simply because they share a namespace. RBAC is not always granular enough to express per-consumer permissions if all workloads share a single ServiceAccount; when tighter isolation is needed, use separate namespaces or separate identities per workload.

### 6.3. Namespace creation is a cluster-scoped permission

`Namespace` is a cluster-scoped resource. If the broker creates namespaces itself, it needs cluster-scoped permissions such as `create` on the `namespaces` resource. Namespace creation cannot be restricted via `resourceNames` in the usual way for `create`.

Therefore, a safer model is:

1. Namespaces are created by the platform/admin or a dedicated namespace provisioner after tenant verification.
2. Broker runtime receives only RoleBindings in pre-approved namespaces.
3. A separate controller/provisioner authorized to create namespaces performs bootstrapping with mandatory allowlists and policies.
4. The broker is not allowed to arbitrarily target system namespaces or other tenants' namespaces.

If architecture forces the broker to create namespaces directly, isolate the component holding cluster-scoped permissions, restrict the APIs that component accepts, audit every creation, and do not grant `cluster-admin` to the whole broker.

## 7. RBAC for Applications and Service Bindings

Applications normally do not need Kubernetes API permissions to connect to a database or queue. The broker creates credentials for backing services and distributes them via Secrets or platform binding mechanisms. An application's ServiceAccount needs Kubernetes permissions only if the application actually reads ConfigMaps/Secrets or calls the API.

### 7.1. Example RoleBinding to read a single ConfigMap

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-runtime-config-reader
  namespace: tenant-acme-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-runtime-config
  namespace: tenant-acme-prod
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: tenant-acme-prod
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-runtime-config-reader
```

This Role only allows the `orders-api` ServiceAccount to read the specific ConfigMap. If the application does not call the Kubernetes API and instead receives configuration via platform-provided volumes/environment variables, no API read permissions on ConfigMaps/Secrets are needed.

### 7.2. Do not share ServiceAccounts across tenants

If multiple tenants share a ServiceAccount, every permission attached to that identity is shared. A compromised Pod could use the ServiceAccount token to perform actions permitted for other workloads. Create separate ServiceAccounts per workload or per group of workloads sharing the same trust boundary.

## 8. Mapping Tenant from OSB Context to Kubernetes Namespace

OSB requests may include `context` sent by the platform. With Cloud Foundry, context can contain organization/space GUIDs and platform metadata. With Kubernetes integrations, context may carry cluster, namespace, or tenant details per the specific integration contract.

The broker must verify this data against the authenticated principal:

1. Authenticate the platform/client calling the OSB endpoint.
2. Determine which tenants the client is authorized to act for.
3. Look up the tenant/environment mapping in the broker's trusted datastore.
4. Compare the request context against the mapping and policy.
5. Obtain the approved namespace from the mapping; never use a raw string from the request as the API target.
6. Verify the operation/instance record belongs to that tenant before reading or modifying resources.

Example internal mapping:

```json
{
  "tenant_id": "tenant-acme",
  "environment": "production",
  "cluster_id": "cluster-prod-a",
  "namespace": "tenant-acme-prod",
  "status": "ACTIVE"
}
```

This is internal metadata, not an OSB request. `namespace` is chosen by the broker after verifying the tenant. Never trust a `namespace: tenant-zenith-prod` field submitted by an Acme caller.

### 8.1. Preventing namespace confusion and IDOR

A common bug is a handler taking `instance_id` and looking up the resource by name alone without scoping by tenant. If tenant Acme guesses Zenith's ID, the handler might return Zenith's details or delete Zenith's resources.

Every query should bind both identifier and tenant:

```text
find instance where
    instance_id = request.instance_id
    AND tenant_id = authenticated_tenant_id
```

Then retrieve the namespace from the verified record. Never accept a namespace directly from parameters, query strings, or unverified event payloads.

### 8.2. Labels and annotations for ownership management

The broker can attach labels/annotations to aid management:

```yaml
metadata:
  labels:
    app.kubernetes.io/managed-by: spring-cloud-service-broker
    broker.example.com/tenant: tenant-acme
    broker.example.com/instance-id-hash: 7f21a9
  annotations:
    broker.example.com/instance-id: "instance-123"
```

Never place passwords, tokens, or sensitive data in labels/annotations. Labels can be exposed via API/listings and used in selectors; annotations are not a secret store either. If `instance_id` is sensitive or could leak information, store a hash/opaque identifier in the label and keep the detailed mapping in the broker database.

## 9. Tenant Isolation Requires Multiple Layers

Namespaces and RBAC are two critical layers, but are not sufficient alone for complete workload isolation.

### 9.1. NetworkPolicy

NetworkPolicy can restrict which Pods can communicate with which Pods, namespaces, or endpoints, provided the cluster's network plugin supports enforcement.

Example default-deny policy blocking ingress and egress within a tenant namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: tenant-acme-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Then add policies for DNS, ingress from gateways, and traffic to required backing services. A default-deny policy without rules for DNS or dependencies can break applications. Test with the actual CNI; the mere presence of a NetworkPolicy resource does not mean every plugin enforces it identically.

### 9.2. ResourceQuota and LimitRange

ResourceQuota caps total resources or object counts in a namespace; LimitRange sets limits/defaults per container or resource.

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: tenant-quota
  namespace: tenant-acme-prod
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
    persistentvolumeclaims: "10"
```

Quotas should be calculated based on plans and tenant policies. The broker should check capacity or let admission/quota enforcement reject requests; do not assume a namespace has capacity simply because a provision request is syntactically valid.

### 9.3. Pod Security and admission policies

Apply Pod Security Standards at an appropriate level, typically preferring `restricted` for tenant workloads. Disallow privileged containers, `hostPath`, `hostNetwork`, `hostPID`, unnecessary capabilities, and running as root. Admission policies can validate image registries, security contexts, ownership labels, and Secret/ServiceAccount configurations.

Prevent tenants from creating Pods using privileged ServiceAccounts or modifying RoleBindings to escalate privileges. Policies must be applied consistently to newly created namespaces, not only existing ones.

### 9.4. Secret isolation

Kubernetes Secrets are stored per namespace, yet are not automatically encrypted across all storage layers unless the cluster configures encryption at rest. You must:

- Enable encryption at rest for Secrets in the datastore/control plane per cluster capabilities.
- Restrict `get`, `list`, and `watch` on Secrets with RBAC.
- Do not mount Secrets into containers that do not need them.
- Use an external secret manager or CSI integration where appropriate.
- Rotate credentials and revoke bindings when no longer in use.
- Do not share a single Secret containing multiple tenants' credentials.

## 10. Tenant-Aware Provisioning Workflow on Kubernetes

Suppose the platform sends a request to provision a PostgreSQL service instance for tenant Acme. The broker needs to create resources in the verified `tenant-acme-prod` namespace.

1. Authenticate the platform and verify authorization to call the broker.
2. Read `instance_id`, `service_id`, `plan_id`, parameters, and context.
3. Map the caller to `tenant-acme`; verify the instance ID does not already belong to another tenant.
4. Retrieve the namespace from the trusted mapping; confirm the namespace exists and is managed.
5. Verify the broker's RBAC has the required permissions in that namespace.
6. Write durable operation/instance records and an idempotency key.
7. Create the custom resource or provisioning request resource in the tenant namespace.
8. A dedicated operator/controller creates the database or backing resource.
9. Monitor custom resource/operation status; verify credentials and health.
10. Update the instance to `ACTIVE`, operation to `SUCCEEDED`, and return the appropriate OSB response.

```mermaid
sequenceDiagram
    autonumber
    participant P as Platform
    participant B as OSB broker
    participant DB as Broker database
    participant K as Kubernetes API
    participant O as Operator
    participant S as Backing service

    P->>B: PUT service_instances/{instance_id}
    B->>B: Authenticate + authorize tenant
    B->>DB: Resolve tenant/namespace + save operation
    B->>K: Create ServiceInstance CR in approved namespace
    K-->>B: Resource accepted
    B-->>P: 202 Accepted + operation ID
    O->>K: Watch ServiceInstance CR
    O->>S: Provision backing resource
    S-->>O: Resource ready
    O->>K: Update CR status Ready
    B->>K: Read status / reconcile
    B->>DB: Commit instance ACTIVE + operation SUCCEEDED
    P->>B: GET last_operation
    B-->>P: state=succeeded
```

In this model, the broker may need permission only to create/read custom resources; the operator holds provider-specific permissions to perform the work. Separating the broker from the operator reduces privileges held by the HTTP-facing component. Still, the CRD and controller must enforce clear validation, ownership, and authorization; never allow a tenant to create a custom resource on behalf of another tenant.

## 11. Update, Bind, and Deprovision Within Namespace Boundaries

### 11.1. Update

Updates must verify the instance belongs to the stored tenant and namespace. Never take a namespace from a new update request to move resources to another tenant. If migration across namespaces/clusters is needed, design it as a separate workflow with authentication, authorization checks, and reconciliation.

Workers should use resource versions/optimistic locking to prevent two updates from overwriting each other. Only update resources whose ownership labels/annotations match the verified broker record. Never use overly broad selectors that could match another tenant's resources.

### 11.2. Bind

Binding can create a Secret in the application's namespace or a platform-designated namespace per the integration contract. The broker must verify the consumer is authorized to bind the service instance and that the target namespace belongs to that tenant.

When credentials are stored in a Secret:

- Create the Secret with a stable name derived from the normalized/mapped `binding_id`.
- Attach appropriate owner references or ownership metadata if the resource lifecycle allows.
- Supply it only to the workloads that need it.
- Do not let a tenant read another binding's Secret.
- Delete/rotate the Secret on unbind, but only after verifying no valid consumer remains.

### 11.3. Deprovision

Deprovision must verify `instance_id`, tenant, and resource ownership before deletion. Never delete an entire tenant namespace just because a single service instance is reclaimed. Even if each instance has its own namespace, verify the namespace contains only resources belonging to that instance and no workloads/volumes that must be retained.

Keep tombstones/operation history in the broker to recognize retries. If the Kubernetes API returns `NotFound`, this can be treated as reaching the desired state for an idempotent delete step after verifying the exact resource identity.

## 12. Isolating Namespace Bootstrapping and Cluster-Scoped Permissions

Some operations cannot be performed with a namespaced Role, such as creating a Namespace or registering certain CRDs. Do not grant these permissions to the broker API simply to simplify deployment.

Privilege separation model:

| Component | Suggested permissions |
|---|---|
| Broker API | Read tenant mappings; create/read custom resources in namespaces granted a RoleBinding; write to operation store. |
| Namespace provisioner | Create namespaces from verified requests; apply standard labels, quotas, network policies, Pod Security, and RoleBindings. |
| Service operator | Watch custom resources and create backing service resources within its designed scope. |
| Application workload | No Kubernetes API permissions if unneeded; receives only its own binding credentials. |

The namespace provisioner can be a separate controller with a narrow input such as `TenantNamespaceRequest`. It must validate tenant IDs, derive namespace names via server-side rules, check cluster allowlists, and enforce idempotency. Do not let callers submit arbitrary cluster-scoped resource names for the provisioner to create.

## 13. Verifying RBAC Permissions

`kubectl auth can-i` helps verify whether an identity is permitted to perform an action.

Check whether the broker can create custom resources in Acme's namespace:

```bash
kubectl auth can-i create serviceinstances.broker.example.io \
  --as=system:serviceaccount:broker-system:broker-controller \
  --namespace=tenant-acme-prod
```

Check that the broker cannot read Secrets in that namespace if permission has not been granted:

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:broker-system:broker-controller \
  --namespace=tenant-acme-prod
```

Check that the broker cannot delete resources in another namespace:

```bash
kubectl auth can-i delete serviceinstances.broker.example.io \
  --as=system:serviceaccount:broker-system:broker-controller \
  --namespace=tenant-zenith-prod
```

An answer of `no` is expected if the broker has not been granted access to tenant Zenith. The user running the command needs permission to impersonate the specified identity; without impersonation rights, the command may fail even if the ServiceAccount's RBAC is configured properly.

### 13.1. Inspecting Roles and RoleBindings

```bash
kubectl get role,rolebinding -n tenant-acme-prod
kubectl describe role broker-serviceinstance-manager -n tenant-acme-prod
kubectl describe rolebinding broker-controller-serviceinstances -n tenant-acme-prod
```

Do not inspect only source manifests; inspect live objects in the cluster because RoleBindings can be modified or overwritten by another chart/operator.

### 13.2. Negative authorization testing

A good test suite must verify both allowed permissions and denied permissions:

- The broker can create resources in an authorized tenant namespace.
- The broker cannot read Secrets outside its responsibilities.
- The broker cannot access another tenant's namespace.
- Application ServiceAccounts cannot modify Roles/RoleBindings.
- A tenant cannot create a Pod using the broker's ServiceAccount.
- Deprovisioning one instance does not delete resources belonging to another instance.

## 14. Auditing, Monitoring, and Incident Response

Kubernetes audit logs can record who called the API, verb, resource, namespace, and outcome. Combine audit logs with `operation_id`, `instance_id`, `tenant_id`, and correlation IDs in broker logs to trace an operation from OSB request to Kubernetes API.

Metrics to monitor:

- RBAC denial counts by service account, namespace, and verb.
- Counts of broker requests attempting to access unmapped namespaces.
- Counts of Secrets created/read/deleted by tenant and binding.
- Counts of stuck or failed provision/update/deprovision operations.
- Counts of namespace provisioner creations or policy changes.
- Counts of workloads rejected by admission policies.
- ResourceQuota near-threshold alerts and scheduling failures due to insufficient capacity.

When a broker ServiceAccount is suspected of compromise:

1. Restrict or revoke the identity/credentials using cluster-supported mechanisms.
2. Inspect audit logs to identify affected namespaces, resources, and verbs.
3. Pause workers/operations at risk of causing further side effects.
4. Rotate affected provider credentials and binding credentials.
5. Inspect anomalous RoleBindings/ClusterRoleBindings and remove unauthorized permissions.
6. Reconcile actual cluster resources against instance records in the broker.
7. Restore policies and verify negative authorization before reopening traffic.

Never record ServiceAccount tokens, kubeconfigs, or Secret data in incident logs. Audit records must be protected with restricted access.

## 15. Common Design Mistakes

- **Granting `cluster-admin` to the broker:** a single bug in an API handler can impact the entire cluster.
- **Sharing one ServiceAccount between broker and applications:** tenant workloads could inherit the broker's permissions.
- **Trusting client-supplied namespaces:** leads to namespace confusion or cross-tenant IDOR.
- **Treating namespaces as an absolute security boundary:** overlooks nodes, networking, privileged Pods, and cluster-scoped resources.
- **Using ClusterRoleBinding instead of RoleBinding:** accidentally grants cluster-wide permissions.
- **Granting unnecessary `list`/`watch` on Secrets:** exposes credentials from multiple bindings.
- **Forgetting to constrain Namespace creation permissions:** the broker could create arbitrary namespaces on the cluster.
- **Using the `default` ServiceAccount for all workloads:** makes per-application permissions and auditing difficult.
- **Mounting tokens into every Pod:** increases abuse surface if a container is compromised.
- **Deleting the namespace when deprovisioning a single instance:** can wipe out resources belonging to the tenant or other instances.
- **Testing only positive permissions:** fails to catch that the broker can access other tenants.
- **Omitting NetworkPolicy/Quota/Pod Security:** namespaces may still communicate freely and exhaust cluster resources.

## 16. Tenant Isolation Implementation Checklist

- [ ] Documented namespace rules by tenant/environment/service instance.
- [ ] Tenants resolved from authenticated principals and trusted mappings.
- [ ] Raw namespaces from requests are never used directly as Kubernetes API targets.
- [ ] Broker, namespace provisioner, operator, and applications have dedicated ServiceAccounts.
- [ ] Workloads not needing Kubernetes API access disable ServiceAccount token automounting.
- [ ] Broker uses short-lived/projected tokens or appropriate workload identity.
- [ ] Role/RoleBinding is preferred for namespace scope.
- [ ] ClusterRoleBinding/`cluster-admin` is not used without an approved cluster-wide requirement.
- [ ] Secret permissions are restricted; `resourceNames` limitations with `create` are understood.
- [ ] Namespace creation permissions are separated from broker runtime or controlled independently.
- [ ] Resource ownership labels/annotations contain no secret data.
- [ ] NetworkPolicy, ResourceQuota, LimitRange, and Pod Security are applied to new namespaces.
- [ ] Secrets are encrypted/stored securely and mounted only to required workloads.
- [ ] Provision/update/bind/deprovision verify tenant and resource ownership.
- [ ] `kubectl auth can-i` tests cover both allowed and denied permissions.
- [ ] Auditing, metrics, and alerts cover RBAC denials and cross-tenant attempts.
- [ ] Procedures exist for credential revocation and reconciliation if the broker ServiceAccount is compromised.

## 17. Practice Exercises

### Exercise 1: Choose a namespace model

A tenant has 12 service instances across multiple production and development applications. Choose per-tenant, per-instance, or a hybrid namespace model. Explain how to apply quotas, RBAC, and network policies for that choice.

### Exercise 2: Design a RoleBinding

The broker runs in `broker-system`, needs to create custom resources `serviceinstances` in `tenant-acme-prod`, and must not read Secrets. Write the appropriate Role and RoleBinding, then list the `kubectl auth can-i` commands to verify permissions.

### Exercise 3: Detect namespace confusion

A request from tenant Acme contains `context.namespace=tenant-zenith-prod`. Describe the steps the broker must perform before using a namespace and how to record the unauthorized access attempt.

### Exercise 4: Separate the namespace provisioner

The broker needs to create new namespaces without holding cluster-scoped permissions in the HTTP-facing process. Propose a separate provisioner component, specifying its inputs, permissions, and required validations.

### Exercise 5: Isolate Secrets

Two applications in the same namespace need two different database bindings. Analyze why a shared ServiceAccount with `get secrets` weakens isolation, and propose an appropriate namespace or identity design.

## Conclusion

Namespaces provide organizational scope and namespaced permissions; ServiceAccounts identify workloads; RBAC decides which identity can perform which actions on which resources. In Kubernetes OSB integration, the broker must separate platform, broker controller, namespace provisioner, operator, and application identities. Tenants/namespaces must be mapped from authenticated data, RoleBindings should constrain permissions within approved namespaces, and cluster-scoped permissions must be separated and controlled independently. Combining these layers with NetworkPolicy, quotas, Pod Security, Secret management, auditing, and negative authorization tests minimizes cross-tenant access and limits blast radius if a component is compromised.
