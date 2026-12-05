# Distributing Credentials via Secrets and Mapping to Workloads

When integrating the Open Service Broker API (OSB API) with Kubernetes, a broker can issue credentials for a service binding, such as a PostgreSQL username/password, a Redis access token, or connection details to an internal service. Applications running inside Pods need to receive these credentials to connect to the backing service. Kubernetes Secrets are a common mechanism for storing and distributing sensitive data to workloads.

The integration flow typically has three parts: a platform or controller sends a bind request to the broker; the broker creates credentials and returns a binding response per the OSB API; the Kubernetes integration layer converts those credentials into a Secret in the right namespace and maps the Secret into the Pod or workload. When a binding is revoked or credentials are rotated, the controller must resynchronize the Secret and workload configuration according to the corresponding lifecycle.

Secrets separate sensitive data from application images and manifests, but a Secret by itself does not guarantee that all data is encrypted, properly authorized, or automatically rotated. A secure deployment must combine namespace isolation, RBAC, etcd encryption, strict Secret read permissions, rotation/revocation procedures, and an appropriate integration mechanism.

This lesson covers how to convert OSB binding credentials into Kubernetes Secrets, how to name and manage Secrets, how to map Secrets into Deployments/StatefulSets, how to rotate and revoke credentials, and options such as External Secrets Operator and Secrets Store CSI Driver.

## 1. Role of Secrets in the OSB Model on Kubernetes

The OSB API defines service binding so the broker returns connection details to the consumer. For a typical database binding, the response may contain credentials:

~~~json
{
  "credentials": {
    "hostname": "postgres.database.svc",
    "port": 5432,
    "database": "orders",
    "username": "orders_app",
    "password": "example-secret"
  }
}
~~~

In the Cloud Foundry model, the platform can provide binding credentials to applications as environment variables or files. On Kubernetes, an integration controller can receive the binding response and create a Kubernetes Secret in the namespace containing the workload.

A Kubernetes Secret is a namespaced object storing sensitive key/value pairs. A Pod can consume a Secret through:

- Environment variables.
- Volume mounts.
- Projected volumes.
- A controller or sidecar reading the Secret from the Kubernetes API.
- An external secret provider or CSI driver, depending on architecture.

High-level flow:

~~~mermaid
sequenceDiagram
    participant W as Workload owner
    participant C as Kubernetes integration controller
    participant B as OSB Service Broker
    participant K as Kubernetes API
    participant P as Pod
    W->>C: Request ServiceBinding creation
    C->>B: OSB PUT service_bindings
    B-->>C: Binding response + credentials
    C->>K: Create Secret in namespace
    K-->>C: Secret reference
    C->>K: Update Deployment/StatefulSet
    K-->>P: Deliver Secret via env or volume
    P->>B: Connect to backing service using credentials
~~~

The controller can be deployed as an operator, a standalone controller, or a platform component. The OSB API does not define a Kubernetes Secret object itself; translating the binding response into a Secret is the integration layer's responsibility.

## 2. Responsibility Boundaries Between Broker, Controller, and Workload

Clearly separate who owns each part of the flow:

| Component | Responsibility |
|---|---|
| OSB service broker | Creates, manages, and revokes binding credentials; returns the binding response |
| Kubernetes integration controller | Calls the broker, manages binding state, creates/updates/deletes Secrets and workload references |
| Kubernetes API server | Authenticates requests, enforces RBAC/admission, and persists objects |
| etcd | Stores cluster state, including Secrets per cluster configuration |
| Kubelet | Delivers Secrets to Pods via volume or environment mechanisms |
| Workload | Reads credentials and uses them to connect to the backing service |
| External secret manager | Stores or issues secrets outside Kubernetes if used by the architecture |

The broker does not necessarily need direct access to the Kubernetes API. In many architectures, the controller acts as both the OSB client and the Kubernetes API client. This keeps broker/provider credentials from doubling as cluster-wide administrative credentials.

If the broker creates Secrets directly, restrict its permissions strictly to the required namespaces and object types. Never grant `cluster-admin` merely to create a Secret.

## 3. How Does a Kubernetes Secret Store Data?

A basic Secret can use the `data` or `stringData` field.

- `data` contains Base64-encoded values in the YAML/JSON representation.
- `stringData` allows declaring plaintext strings in requests; the API server converts them to `data` upon storage.
- `type` describes the Secret type, such as `Opaque` or a specialized type.

Example `Opaque` Secret:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-binding
  namespace: orders
type: Opaque
stringData:
  hostname: postgres.database.svc
  port: "5432"
  database: orders
  username: orders_app
  password: example-secret
~~~

The example above only illustrates structure. Never commit real passwords to Git or manifests stored in a repository. When creating a Secret via `kubectl` or a controller, data should come from the binding response over a protected channel and remain in memory only as long as needed.

Base64 is not encryption. Anyone authorized to read the Secret can decode `data` values. Therefore, do not treat Base64 encoding of passwords as a security protection.

An `Opaque` Secret is suited for application-defined key/value sets. Do not choose types like `kubernetes.io/tls` or `kubernetes.io/dockerconfigjson` unless the binding data conforms to their respective schemas.

## 4. Converting Binding Credentials into a Secret

The controller must map the binding response to stable key names suitable for applications. Example mapping:

| Binding response key | Secret key | Purpose |
|---|---|---|
| hostname | host | Database host |
| port | port | Connection port |
| database | database | Database name |
| username | username | Account username |
| password | password | Password |
| uri | connection-uri | Connection URI if provided by the broker |

Do not blindly copy every field from the binding response. The controller needs a schema mapping per service or plan, stripping unnecessary metadata and keeping sensitive data out of annotations or labels.

A Secret can store individual fields so the workload assembles the connection string itself. Another approach is storing a single `connection-uri` key. Which approach to choose depends on the application framework and secret-handling capabilities. If the URI contains a password, it is still sensitive data and requires the same level of protection.

Standardize key names and encoding across chart/operator versions so applications do not break when the controller is upgraded.

## 5. Naming and Identifying Secrets by Binding

A single service instance can have multiple bindings for multiple workloads. Therefore, do not use only the service instance ID as the Secret name if each binding has distinct credentials.

A naming convention can be based on the binding ID:

~~~text
<service-name>-<binding-id-suffix>
~~~

Example:

~~~text
orders-db-bind-7f2a
orders-db-bind-a91c
~~~

Object names must comply with Kubernetes DNS label rules. If a binding ID contains invalid characters or is too long, the controller should generate a deterministic suffix by normalizing or hashing part of the ID. Never use secret values to construct names.

Metadata may include non-sensitive references:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/managed-by: service-binding-controller
    broker.example.com/service-instance: instance-123
    broker.example.com/binding-ref: binding-456
  annotations:
    broker.example.com/credential-version: "3"
~~~

Do not place usernames/passwords/tokens in labels or annotations. Metadata is commonly returned in list/watch calls and may be readable by more components than Secret `data`. If internal IDs are considered sensitive, use truncated or encrypted references per policy.

## 6. Namespace Isolation and Secret Scope

Secrets are namespaced resources. A Pod can only reference Secrets in the same namespace. A Secret in namespace `orders` cannot be directly referenced by a Pod in namespace `payments`.

This is a useful boundary for separating workloads by tenant or environment:

~~~text
Namespace orders
  - Deployment orders-api
  - Secret orders-db-binding

Namespace payments
  - Deployment payments-api
  - Secret payments-db-binding
~~~

The controller must determine the target namespace from the workload or an authenticated Kubernetes object. Do not trust an arbitrary namespace in a request if the caller lacks permissions in that namespace.

Questions to answer:

- Who creates and manages namespaces?
- Can one tenant have multiple namespaces?
- Can one binding be shared by multiple workloads in the same namespace?
- Is sharing Secrets across applications allowed?
- Who is allowed to read the Secret: the Pod service account, the controller, or operators?
- When a namespace is deleted, how does the controller handle OSB bindings?

Do not pool multiple tenants' credentials into a shared namespace without clear RBAC boundaries. Namespace isolation is one layer of separation, but does not by itself replace authorization, network policies, or cluster governance policies.

## 7. Mapping Secrets into Deployments via Environment Variables

A common approach is referencing Secret keys in `env` or `envFrom`.

Example using `env`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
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
      containers:
        - name: app
          image: example/orders-api:1.0
          env:
            - name: DB_HOST
              valueFrom:
                secretKeyRef:
                  name: orders-db-binding
                  key: host
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-db-binding
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-binding
                  key: password
~~~

Kubernetes injects Secret values into the container environment when the container is created. Updating a Secret does not automatically update the environment of a running container. Workloads generally must be restarted or rolled out to pick up new values.

The `env` approach works well for applications that read configuration at startup. If an application requires zero-restart rotation, environment variables are usually not the best option.

Avoid broad use of `envFrom` if a Secret contains unrelated keys. Declaring individual keys gives exact control over which variables enter the container.

## 8. Mapping Secrets into Pods via Volume Mounts

Secrets can be mounted as files inside a container:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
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
      containers:
        - name: app
          image: example/orders-api:1.0
          volumeMounts:
            - name: database-credentials
              mountPath: /var/run/secrets/database
              readOnly: true
      volumes:
        - name: database-credentials
          secret:
            secretName: orders-db-binding
            defaultMode: 0400
            items:
              - key: username
                path: username
              - key: password
                path: password
              - key: host
                path: host
~~~

Applications can read files from the mount directory instead of receiving secrets via environment variables. Volume mounts suit applications that support file reloading or reading credentials from the filesystem.

Kubernetes updates Secret volume contents with eventual consistency. However:

- The application must re-read the files to pick up new values.
- Mounting with `subPath` does not receive automatic Secret updates.
- The application may need to reload its connection pool or reinitialize its client.
- If using immutable Secrets, a new Secret must be created and the Pod template updated.

Do not assume a volume update means the application is already using the new credentials. Readiness/health checks and a rotation procedure that verifies connectivity after changes are required.

## 9. Mapping Secrets for StatefulSets and Other Workloads

Deployments are not the only workloads that consume Secrets. StatefulSets, DaemonSets, Jobs, and CronJobs can also reference Secrets in their Pod templates.

Example StatefulSet for a database client:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: report-worker
  namespace: analytics
spec:
  serviceName: report-worker
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: worker
          image: example/report-worker:1.0
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: analytics-db-binding
                  key: password
~~~

For Jobs or CronJobs, ensure the Secret exists before Pods are created. If a binding is unbound while a Job is still running, the controller must decide whether to revoke credentials immediately or wait for the workload to finish per policy.

When multiple workloads share the same binding, the controller must track references so it does not delete the Secret while another workload still uses it. Conversely, if each workload has its own binding, each Secret must be revoked along with its corresponding binding.

## 10. Integrating a ServiceBinding Controller or Operator

Kubernetes does not automatically convert an OSB binding response into a Secret simply because a broker complies with the OSB API. An orchestration component is required. One option is a controller/operator managing a custom resource that expresses binding intent.

Illustrative custom resource example:

~~~yaml
apiVersion: servicebinding.example.com/v1alpha1
kind: ServiceBinding
metadata:
  name: orders-database
  namespace: orders
spec:
  serviceInstanceRef:
    name: orders-postgres
  workload:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  secretName: orders-db-binding
~~~

This is an illustrative CRD of an integration layer, not a built-in Kubernetes or OSB API resource. The controller reconciles this resource through these steps:

1. Read the `ServiceBinding` and verify namespace/workload.
2. Look up the service instance reference.
3. Call OSB bind if no valid binding exists yet.
4. Persist the binding ID and operation state.
5. Create or update the Secret.
6. Update the Pod template or workload reference.
7. Monitor status and the `Ready` condition.
8. When the resource is deleted, call unbind and clean up the Secret via finalizer.

The controller should be idempotent. Reconcile may run many times due to watch events, restarts, or resyncs. Each execution must check broker and Kubernetes state before creating new resources, avoiding duplicate bindings or Secrets.

## 11. Binding and Secret Lifecycle

A Secret is the Kubernetes-side copy of credentials. It has a lifecycle coupled to the binding, though not necessarily identical in every state.

| Event | Broker | Kubernetes controller |
|---|---|---|
| New bind | Creates credentials and binding record | Creates Secret and workload reference |
| Re-reconcile | Returns existing binding or current state | Checks Secret and workload, fixes drift |
| Rotation | Issues new credential or updates credential | Updates Secret, rolls out/reloads workload |
| Unbind | Revokes binding/credentials | Deletes or invalidates Secret and removes references |
| Deprovision | Deletes service instance per policy | Handles remaining bindings and associated Secrets |
| Namespace deletion | Not automatically aware without integration | Controller detects deletion and executes cleanup/finalizer |

Do not delete the Secret before confirming the broker has revoked or replaced credentials in the proper order. Deleting a Secret too early can prevent workloads from restarting while the binding is still active.

Conversely, keeping a Secret after unbind leaves unneeded credentials in the cluster. The controller needs a cleanup policy and retries if the Kubernetes API or broker is temporarily unavailable.

## 12. Credential Rotation

Credentials may need rotation due to security policy, suspected secret exposure, or credential expiration. Rotation typically involves both sides:

1. The broker or provider issues new credentials.
2. The Kubernetes Secret is updated.
3. The workload receives the new credentials.
4. The broker/provider verifies the new credentials work.
5. The old credentials are revoked.

If the provider supports two concurrent credentials, an overlap procedure can be used:

~~~mermaid
sequenceDiagram
    participant B as Broker/Provider
    participant C as Binding Controller
    participant S as Kubernetes Secret
    participant W as Workload
    B->>B: Create new credential
    C->>B: Fetch new binding credentials
    B-->>C: Credential version N+1
    C->>S: Update Secret
    C->>W: Rollout or trigger reload
    W->>B: Connect with new credential
    B-->>W: Authentication succeeded
    C->>B: Revoke old credential
~~~

If the provider allows only one password at a time, rotation can cause disruption if the password changes before the workload updates. Design an appropriate sequencing or maintenance window.

Do not simply update the Secret and assume rotation is complete. Verify the workload has received and is using the new credentials; monitor rollout status, readiness, and connection outcomes.

## 13. Immutable Secrets and Versioned Secret Strategies

Kubernetes allows Secrets to set the `immutable` field. When `immutable: true`, `data` cannot be modified after creation. This reduces accidental mutations but requires a different rotation strategy.

New Secret versions can be created:

~~~text
orders-db-binding-v1
orders-db-binding-v2
orders-db-binding-v3
~~~

The controller updates the Pod template to reference the new Secret, waits for a successful rollout, and then deletes the old Secret per retention policy.

A version annotation or a protected data hash can be used to trigger rollouts. Do not place raw secret values into annotations to compute checksums; if a checksum is needed, use an approach that does not leak secrets and evaluate guessing risks. One option is incrementing a controller-managed version number.

Versioned Secrets allow quick workload rollbacks over a short window while old credentials remain valid. However, do not keep old credentials valid longer than policy permits. Once the new workload is verified working, the broker/provider should revoke old credentials and the controller should clean up old Secret versions.

## 14. RBAC: Who Can Read Secrets?

Kubernetes RBAC controls who can `get`, `list`, `watch`, `create`, `update`, `patch`, or `delete` Secrets. `list`/`watch` permissions can allow reading many Secrets in a namespace, so they must be tightly restricted.

Example Role allowing the controller to manage specific Secrets in a namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: service-binding-secret-manager
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-db-binding"]
    verbs: ["get", "update", "patch"]
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["create"]
~~~

Note: Kubernetes RBAC has limitations when applying `resourceNames` to `create` operations because a creation request for a not-yet-existing resource is not authorized the same way as `get`/`update`. Design `create` permissions per namespace alongside admission policies or controller policies to restrict names/labels if needed. Never grant `list`/`watch` on all Secrets just so a controller can inspect a single binding.

Principles:

- Use a dedicated ServiceAccount for the controller.
- Grant permissions only on managed namespaces.
- Separate Secret creation permissions from permissions to read all Secrets.
- Do not grant Secret read access to every workload service account.
- Disable automounting service account tokens on Pods that do not need Kubernetes API access, where appropriate.
- Audit RoleBindings/ClusterRoleBindings and inherited permissions.
- Audit `get`/`list`/`watch` operations on Secrets.

RBAC protects API access, while a Pod with a mounted Secret can still read the data inside its containers. Consequently, filesystem permissions and workload control permissions are also part of the security model.

## 15. Encrypting Secrets at Rest in etcd

By default, Secret contents are Base64-encoded in the API representation. If a cluster does not configure encryption at rest, Secret data may be stored in etcd unencrypted at the storage layer.

Enable encryption at rest for Kubernetes Secrets using an `EncryptionConfiguration` appropriate for your cluster version. Encryption providers such as `aescbc` or KMS integrations can be used depending on cluster configuration and Kubernetes version. Encryption key management requires backup, rotation, and access-control procedures.

Items to verify:

- The encryption provider is applied to the `secrets` resource.
- Encryption keys are stored and protected outside etcd.
- Key rotation and re-encryption procedures exist for existing data.
- etcd backups are encrypted and access is restricted.
- KMS availability does not break Secret reads during operations.
- Test restores in a controlled environment.

Encryption at rest does not protect Secrets from principals authorized to read via the Kubernetes API or Pods granted mounts. Combine it with RBAC, namespace isolation, node security, and runtime controls.

## 16. External Secrets Operator

Instead of having the OSB controller write credentials directly to a Kubernetes Secret, credentials can be stored in an external secret manager and synced into Kubernetes using External Secrets Operator (ESO).

Flow:

1. The broker or integration controller creates/receives credentials.
2. Credentials are stored in an external secret manager.
3. The controller stores an external secret reference.
4. ESO reads the secret store under granted permissions.
5. ESO creates or updates the Kubernetes Secret.
6. The workload references the Secret as usual.

Illustrative `ExternalSecret` example:

~~~yaml
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: orders-db-binding
  namespace: orders
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: production-secret-store
    kind: SecretStore
  target:
    name: orders-db-binding
    creationPolicy: Owner
  data:
    - secretKey: username
      remoteRef:
        key: broker/orders/database
        property: username
    - secretKey: password
      remoteRef:
        key: broker/orders/database
        property: password
~~~

This example depends on the ESO CRD version and the installed secret store type. Verify the actual API version and field schema of the release in use.

An advantage of this approach is that the external secret manager can provide centralized auditing, rotation, policies, and access control. However, the controller must still maintain the mapping between the binding ID and the external secret reference; ESO does not understand the OSB lifecycle natively without integration.

Do not put raw credentials directly into `ExternalSecret` manifests. Manifests should contain only references to the secret store.

## 17. Secrets Store CSI Driver

Another option is the Secrets Store CSI Driver. The driver mounts secrets from an external provider into Pods as files, with optional configuration to sync them into a Kubernetes Secret.

This model fits when workloads can read credentials from files and the organization wants to avoid keeping long-lived copies in Kubernetes Secret objects.

Illustrative `SecretProviderClass` structure:

~~~yaml
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: orders-db-secrets
  namespace: orders
spec:
  provider: vault
  parameters:
    objects: |
      - objectName: "orders-db-password"
        objectType: "secret"
~~~

Specific provider parameters and schemas depend on the provider plugin. Consult the documentation for your installed driver and provider.

Pod mounting the CSI volume:

~~~yaml
spec:
  containers:
    - name: app
      image: example/orders-api:1.0
      volumeMounts:
        - name: external-secrets
          mountPath: /mnt/secrets
          readOnly: true
  volumes:
    - name: external-secrets
      csi:
        driver: secrets-store.csi.k8s.io
        readOnly: true
        volumeAttributes:
          secretProviderClass: orders-db-secrets
~~~

The CSI driver may support rotation depending on configuration and provider. Applications still need to re-read files or reload connections. If synced into a Kubernetes Secret, the data has a copy in etcd again and requires matching encryption/RBAC policies.

## 18. Choosing Kubernetes Secret, ESO, or CSI

| Criterion | Direct Kubernetes Secret | External Secrets Operator | Secrets Store CSI Driver |
|---|---|---|---|
| Primary store | Kubernetes API/etcd | External secret manager | External secret manager |
| How workload receives | env or volume | Synced Kubernetes Secret | File via CSI volume |
| Copy in etcd | Yes | Yes if target is a Secret | Not required; yes if sync is enabled |
| Rotation | Controller updates Secret | ESO refreshes per policy | Driver/provider rotation if supported |
| Required components | Kubernetes API | ESO and secret store | CSI driver and provider plugin |
| Best fit | Small systems or simple integrations | Organizations with a centralized secret manager | Workloads reading file secrets, wanting fewer Secret copies |

No option solves the entire binding lifecycle automatically. You must define who creates secrets, who rotates them, who revokes them, and who handles drift when a component is deleted accidentally.

## 19. Handling Unbind and Revoking Secrets

When a platform or controller requests unbind, the broker revokes access or credentials per contract. The Kubernetes controller must detach the secret from the workload and clean up corresponding objects.

A possible workflow:

1. Mark the binding as being revoked.
2. Call broker unbind and wait for the result per OSB mechanics.
3. Once the broker confirms or policy permits, update the workload to remove the Secret reference.
4. Delete the Kubernetes Secret or binding-specific `ExternalSecret`/`SecretProviderClass`.
5. Confirm Pods have rolled out or the workload no longer uses old credentials.
6. Record the binding status `UNBOUND` and an audit event.
7. Retry cleanup if the Kubernetes API temporarily errors.

The order may vary depending on safety requirements. If the Secret is deleted before the broker revokes access, an old Pod may still hold credentials in memory; deleting the object does not invalidate the old password at the provider. If revoked first, the workload may see connection errors even while the Secret still exists. The controller must coordinate both sides and not confuse object cleanup with actual credential revocation.

When a binding is shared by multiple workloads, delete the Secret only after all references are removed. Owner references, label selectors, or an explicit mapping registry can be used; do not infer relationships solely from object names.

## 20. Reconcile and Drift Handling

Kubernetes controllers operate by reconciliation: reading desired state and actual state, then converging the system toward desired state. A Secret might be deleted manually, a workload might change references, or a binding might be revoked out-of-band.

The controller should verify:

- Is the binding record still `ACTIVE`?
- Does the Secret exist in the expected namespace with the right binding reference?
- Does the Secret version match the expected credential version?
- Does the workload reference the right Secret?
- Have Pods rolled out to receive the new version?
- Is the external secret reference still valid?
- Has the binding been unbound while the Secret still remains?

Reconciliation must be idempotent. If the Secret is already correct, do not rewrite it continuously. Avoid triggering a new rollout on every reconcile, as that causes unnecessary restarts.

When drift is detected and safely fixable, the controller performs updates and records conditions. If broker/provider state is unknown, halt destructive actions and transition to a state requiring investigation.

## 21. Protecting Data Inside the Controller

Controllers processing binding responses typically see plaintext credentials. Minimize the duration and scope for which sensitive data exists in the process.

Principles:

- Do not log OSB bind request/response bodies.
- Do not log Kubernetes Secret objects or `data` fields.
- Do not place credentials into event messages or annotations.
- Minimize caching credentials in memory.
- Do not write credentials into custom resource `status` fields.
- Do not expose debug endpoints capable of dumping objects or heap.
- Use TLS when calling the broker, Kubernetes API, and external secret manager.
- Isolate the controller's service account and permissions.
- Redact exception messages if providers/clients might echo credentials.
- Clear buffers or unnecessary references appropriately for the language/runtime.

Java `String` is immutable and garbage collection does not guarantee immediate erasure. Therefore, the best design minimizes copying secrets across objects and never stores them in logs, caches, or persistent event payloads.

## 22. Multi-Tenancy and Secret Sharing

If a Kubernetes cluster serves multiple tenants, define clear tenant boundaries.

Common patterns:

- Dedicated namespace per tenant.
- Dedicated namespace per application or workload group.
- Separate Secret per binding within a namespace.
- Separate external secret paths per tenant and binding.
- Dedicated service accounts for controllers or workloads.

Do not put credentials for multiple tenants in one Secret. Do not grant workloads permission to `list` all Secrets in a namespace if they only need to read one specific Secret. If multiple applications share a single binding, evaluate whether sharing credentials undermines independent revocation.

Tenant context in OSB requests must be verified and mapped to Kubernetes namespaces per policy. Do not let clients arbitrarily choose another namespace to read or write Secrets. The controller must verify owner references and workload namespaces to prevent a confused deputy attack—where the controller is tricked into using its elevated privileges to manipulate another tenant's resources.

## 23. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Pod fails to start because Secret is missing | Controller created workload before Secret or reconcile not complete | Create Secret first and reflect binding status |
| Application keeps old password after rotation | Environment variables are loaded only at container start | Rollout/restart or use file mounts with reload |
| Secret exposed in Git | Manifest containing real `stringData` was committed | Use a secret manager and references |
| Assuming Base64 is encryption | Misunderstanding the Secret `data` field | Enable encryption at rest and RBAC |
| Controller can read all Secrets | ClusterRole grants broad `list`/`watch` permissions | Narrow Role by namespace and verb |
| Credentials still work after unbind | Only Kubernetes Secret was deleted without provider revocation | Call broker/provider revoke and verify |
| Rotation causes downtime | Old credential revoked before workload uses new credential | Use overlap or a maintenance window |
| Secret mount does not update | Using `subPath` or application does not reload files | Avoid `subPath`, implement reload/rollout |
| Duplicate Kubernetes Secrets created | Non-idempotent reconciliation | Use binding ID and deterministic names |
| Another tenant's Secret is referenced | Missing namespace and ownership verification | Enforce tenant scoping and namespace validation |
| ESO fails to update Secret | Wrong external reference, IAM, or refresh policy | Inspect controller conditions and secret store |
| CSI volume mount fails | Misconfigured provider plugin or `SecretProviderClass` | Check driver, node plugin, and provider logs |

## 24. End-to-End Integration Testing

A binding flow should be tested from OSB all the way to the Pod, not just checking that the broker returns JSON.

Cases to test:

1. Successful binding creation and verifying the Secret is created in the right namespace.
2. Verifying only allowed keys are written to the Secret.
3. Creating a Deployment referencing the Secret and confirming containers receive expected values.
4. Confirming credentials never appear in application logs, controller logs, audits, or events.
5. Rotating credentials and checking that Pods receive the new version.
6. Verifying workload connectivity after rotation.
7. Unbinding and confirming the broker revokes credentials while the controller cleans up the Secret.
8. Manually deleting the Secret to verify reconciliation.
9. Restarting the controller while a binding is in progress.
10. Verifying other namespaces cannot read the Secret.
11. Verifying service accounts lack permission to list out-of-scope Secrets.
12. Testing recovery from etcd backups or the secret manager following governed procedures.

Use fake credentials in tests and a unique marker to search log output. Never use production passwords in fixtures or CI.

## 25. Production Deployment Checklist

**Binding and Secret mapping**

- [ ] Binding responses are validated before creating Secrets.
- [ ] Secret key mappings are stable and include only required fields.
- [ ] Secret names are tied to binding IDs, never secret values.
- [ ] Secrets are created in verified namespaces.
- [ ] Workloads reference the exact Secret and keys.
- [ ] Controller reconciliation is idempotent and persists binding state durably.

**Secret protection**

- [ ] Base64 is not treated as encryption.
- [ ] Encryption at rest for Secrets in etcd is configured.
- [ ] RBAC restricts `get`/`list`/`watch`/`create`/`update`/`delete`.
- [ ] Controller uses a dedicated ServiceAccount with least privilege.
- [ ] Workloads lack permission to read unrelated Secrets unless required.
- [ ] Secrets do not appear in logs, events, annotations, or status.
- [ ] External secret manager/ESO/CSI is configured and tested if used.

**Rotation and lifecycle**

- [ ] Credential versioning and rotation procedures exist.
- [ ] Workloads reload or roll out to receive new credentials.
- [ ] Old credentials are revoked only after verifying successful switchover, if overlap is supported by the provider.
- [ ] Unbind calls broker/provider revocation, not just Secret deletion.
- [ ] Secrets and workload references are cleaned up per binding.
- [ ] Reconciliation handles drift and controller restarts.
- [ ] Auditing covers bind, rotation, unbind, and cleanup.

**Testing and operations**

- [ ] Namespace isolation and RBAC have been tested.
- [ ] Pod Secret mounting and value retrieval have been tested.
- [ ] Rotation, restarts, and unbind have been tested.
- [ ] Alerts exist for Secret sync failures and stuck binding cleanups.
- [ ] Backup/restore and encryption key management procedures exist.
- [ ] No real credentials are used in CI or documentation.

Kubernetes Secrets are a common bridge for delivering OSB binding credentials to workloads, yet security depends on the entire chain: the broker issues and revokes credentials, the controller converts and reconciles, the Kubernetes API enforces authorization and storage, and the Pod receives only what it needs. When namespaces, RBAC, encryption at rest, rotation, revocation, and external secret integrations are properly designed, a service broker can distribute credentials to Kubernetes workloads in a controlled and auditable manner.
