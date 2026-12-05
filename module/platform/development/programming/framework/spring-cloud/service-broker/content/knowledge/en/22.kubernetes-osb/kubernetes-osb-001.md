# OSB API Integration Prerequisites and Built-in Kubernetes Support Limits

Kubernetes provides APIs to manage workloads, Services, Secrets, ConfigMaps, namespaces, and extension resources. However, Kubernetes core does not implement the Open Service Broker API (OSB API) and does not automatically turn a service broker into a provisionable/bindable service just by creating a `Service` or `Deployment`. To use an OSB API-compliant broker in Kubernetes, you need an integration component such as a controller/operator, an adapter, or a service management system capable of calling the OSB API and mapping the broker lifecycle to Kubernetes resources.

With `SPRING_CLOUD_SERVICE_BROKER`, Spring Cloud Open Service Broker can implement the server side: publishing a catalog and handling provision, update, deprovision, bind, and unbind operations. On the Kubernetes side, a client/controller is needed to register the broker, read the catalog, create resources representing service instances/bindings, invoke OSB endpoints, and synchronize state. It is important to clearly distinguish between the Kubernetes API, the OSB API, and other binding standards so as not to expect Kubernetes core to provide capabilities it does not have.

## 1. What Does Kubernetes Core Support and Not Support?

Kubernetes core manages the desired state of objects in a cluster through the API server and controller reconciliation. It provides primitives to run applications and store configuration, but it does not predefine a service broker catalog following the OSB API.

| Capability | Kubernetes core | OSB integration component needed |
|---|---|---|
| Managing Pod, Deployment, StatefulSet, Service | Yes | No broker is needed to create basic workloads. |
| Storing configuration and sensitive data via ConfigMap/Secret | Provides primitives | The adapter/controller decides how to transfer OSB credentials into a Secret and protect the Secret. |
| Namespace and RBAC | Yes | Must map tenant, namespace, and permissions to call the broker. |
| Custom Resource Definition (CRD) | Provides API extension mechanism | The project must define the schema, controller, and lifecycle for OSB resources. |
| Reading the OSB catalog | No native OSB endpoint | Controller or adapter calls `GET /v2/catalog`. |
| Provisioning service instances via OSB | Not built-in | Controller calls `PUT /v2/service_instances/{instance_id}`. |
| Binding/unbinding via OSB | Not built-in | Controller calls PUT/DELETE binding and distributes credentials to workloads. |
| Polling `last_operation` | No native OSB semantics | Controller persists the operation and reconciles/polls according to the OSB API. |
| Idempotency between Kubernetes and provider | Not resolved automatically | Controller, broker, and provider must coordinate identifiers/idempotency. |

Therefore, merely deploying a Spring Boot broker into a cluster does not make Kubernetes automatically discover the catalog or invoke OSB endpoints. You must explicitly configure which controller acts as the OSB client, which resources it watches, and who is responsible for retries, polling, credential distribution, and cleanup.

## 2. General Integration Architecture

A common architecture consists of four parts:

1. **Spring Cloud Service Broker:** implements the OSB API server, managing the catalog, service instances, bindings, and provider resources.
2. **Kubernetes API:** stores custom resources or resources representing service instance/binding requests.
3. **OSB controller/adapter:** watches custom resources, calls the broker, updates status, and handles async operations and retries.
4. **Workload:** receives credentials/configuration via a Secret or an appropriate binding mechanism and then connects to the service.

```mermaid
flowchart TB
    User[Developer / GitOps] --> CR[Kubernetes Custom Resource]
    CR --> API[Kubernetes API Server]
    API --> CTRL[OSB Controller / Adapter]
    CTRL -->|GET catalog, PUT/DELETE| BROKER[Spring Cloud Service Broker]
    BROKER --> PROVIDER[Cloud / Database / Queue Provider]
    PROVIDER --> BROKER
    BROKER --> CTRL
    CTRL -->|Create or update Secret| SEC[Kubernetes Secret]
    SEC --> POD[Application Pod]
    POD -->|Connect using binding data| PROVIDER
```

The controller acts as the OSB API client. It does not necessarily have to run in the same process as the broker; the broker can be outside the cluster or inside the cluster exposed via a secured endpoint. What matters is that the controller can reach the endpoint, authenticate properly, and persist state to recover after a restart.

## 3. Role of the OSB Controller or Adapter

The controller watches objects declared by users and translates that desired state into OSB API operations. For example, a custom resource requesting a PostgreSQL `small` plan causes the controller to:

1. Validate the custom resource and namespace/tenant.
2. Determine the corresponding broker registration and service/plan ID.
3. Send a provision request with a stable instance ID.
4. If the broker returns `202 Accepted`, store the operation and poll `last_operation`.
5. When provisioning succeeds, update the status of the custom resource.
6. When a user requests a binding, call the bind endpoint with a stable binding ID.
7. Put credentials into a Secret in the right namespace and update the reference in status.
8. When the resource is deleted, perform unbind/deprovision according to finalizers and policy.

The controller should use a reconciliation loop instead of acting only once upon receiving an event. Events can be lost or delivered repeatedly; reconciliation re-reads the desired state, Kubernetes state, and broker state to continue converging toward the desired state.

## 4. Common Integration Patterns

There are multiple ways to connect Kubernetes to services using the OSB API. They vary in standardization and maintenance status.

### Service Catalog (historical pattern)

Kubernetes Service Catalog was an extension project for Kubernetes aimed at integrating service brokers via the OSB API. The project used resources such as broker registration, service class/plan, service instance, and service binding; resource names and scopes varied by version/implementation.

Service Catalog is not part of Kubernetes core. It is an extension requiring installation of CRDs, controllers, and related components. This historical project should not be assumed to be a supported or maintained choice in every modern cluster. Before using it, you must verify repository status, compatible Kubernetes versions, distributions, security fixes, and your organization's operational capability.

### Custom controller/operator

An organization can build its own CRDs and controller to call the OSB API. This approach allows designing schemas tailored to the platform, but the operations team is responsible for catalog sync, state mapping, retries, async polling, Secret lifecycle, finalizers, and CRD upgrades.

### Intermediary adapter or platform service

Another service management system can sit between Kubernetes and the broker. The adapter can expose a Kubernetes-friendly API and translate it to the OSB API. You must determine which system is the source of truth for instances/bindings, who stores broker credentials, and who performs cleanup when the adapter or cluster fails.

## 5. Distinguishing OSB API from Kubernetes Service Binding

The Kubernetes Service Binding Specification and the OSB API address related parts but are not the same protocol.

- **OSB API** is the HTTP contract between a platform/client and a service broker for discovering a catalog, provisioning, updating, deprovisioning, binding, and unbinding.
- **Service Binding Specification for Kubernetes** describes how binding data is delivered to workloads in a Kubernetes environment, including conventions and mechanisms for distributing binding information.
- **Kubernetes Secret** is a primitive for storing sensitive data in a cluster; it does not call a broker or create a service binding on its own.

A controller can use the OSB API to create a binding, then convert the result into a Secret or binding object according to a supported specification. Having a Secret does not prove the broker created a binding; conversely, the broker having created a binding does not guarantee the workload automatically receives credentials if the controller has not distributed them yet.

Not every Secret containing a connection string should be called an "OSB binding". You should store the mapping between the OSB `binding_id`, Kubernetes namespace/workload, Secret name, and distribution status.

## 6. Designing Custom Resources

If building a custom controller, the CRD should clearly describe desired state and status. Illustrative example:

```yaml
apiVersion: services.example.io/v1alpha1
kind: ServiceInstance
metadata:
  name: orders-db
  namespace: checkout
spec:
  brokerRef:
    name: platform-broker
  serviceId: postgres-service-id
  planId: postgres-small-plan
  parameters:
    storage_gb: 20
    region: ap-southeast-1
status:
  phase: Provisioning
  instanceId: 9d8f... # Stable ID generated/stored by the controller
  operation: op-123
  conditions:
    - type: Ready
      status: "False"
      reason: Provisioning
```

This is an organization-defined CRD, not a built-in Kubernetes resource or standard OSB schema. Do not put broker passwords, provider tokens, or binding credentials into `spec`. `spec` represents desired state that may be stored in GitOps, logs, or audits; it should only contain references to Secrets and non-sensitive parameters.

### Schema principles

- Use a versioned `apiVersion` and have a schema upgrade plan.
- `brokerRef` references a configured registration, not arbitrary URLs/credentials controlled by unauthorized users.
- `serviceId` and `planId` must be validated against the synced broker catalog.
- Parameters need schema validation, type/value constraints, and namespace-level policies.
- OSB IDs must remain stable across reconciliations and controller restarts.
- `status` contains phase, operation ID, safe external references, conditions, and observed generation.
- Do not store secrets in status; status is typically readable by many roles and can appear in observability tools.

## 7. Catalog Discovery and Service/Plan Mapping

The OSB controller needs to read `GET /v2/catalog` from the broker and map services/plans to Kubernetes declarations. Catalog syncing can run on a schedule, on administrative events, or when users reference a broker.

The controller needs to store or cache:

- Broker registration identity and supported API version.
- Service ID, display name, and capabilities such as `bindable`, `instances_retrievable`, and `plan_updateable`.
- Plan ID, parameter schemas, and required metadata.
- Timestamp of the last catalog read and version/fingerprint if available.
- Catalog sync status and authentication/connection errors.

Do not use service name or plan name as a unique key if the OSB API provides stable IDs. Users can change display names; `service_id` and `plan_id` are the identifiers used throughout the request lifecycle.

### Capability checks

The controller must check capabilities before allowing operations:

| Capability/condition | Meaning for the controller |
|---|---|
| `bindable` | Only create a binding if the service supports bind. |
| `plan_updateable` | Only send a plan update when the service advertises support. |
| `instances_retrievable` | Only call GET instance when the capability is advertised. |
| Async support | Respect `accepts_incomplete` and handle `202`/`last_operation`. |
| Parameter schema | Validate spec before sending requests to reduce broker errors. |

The catalog cache can become stale when a broker changes plans or capabilities. The controller needs a refresh policy and error handling when a plan is hidden or retired while existing instances still remain.

## 8. Provisioning and Instance ID Mapping

A Kubernetes controller must use a stable `instance_id` for each custom resource. Do not generate a new UUID on every reconcile, because the same object may be processed dozens of times.

Some ways to generate IDs:

- Generate a UUID once and store it in status/annotation after claiming the resource.
- Use a deterministic ID derived from the Kubernetes object UID combined with the broker registration ID.
- Persist the mapping in a database/controller store if status can be reset or objects can be migrated.

Example OSB request:

```http
PUT /v2/service_instances/9d8f...?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.14
Content-Type: application/json

{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-small-plan",
  "context": {
    "platform": "kubernetes",
    "namespace": "checkout",
    "cluster_id": "cluster-prod-a"
  },
  "parameters": {
    "storage_gb": 20,
    "region": "ap-southeast-1"
  }
}
```

`context.platform`, `namespace`, and `cluster_id` in the example are integration-agreed context fields; not all fields are required or interpreted identically by every broker. The controller and broker must agree on the context schema. Do not send sensitive identifying data or unnecessary cluster details.

If the broker returns `202`, the controller stores the operation ID in status and polls the `last_operation` endpoint. Do not mark the CR `Ready=True` until the broker reports `succeeded` and any required readiness conditions are confirmed.

## 9. Async Operations and the Reconciliation Loop

Kubernetes controllers inherently operate in a reconciliation loop. This aligns well with OSB async operations, but state must be persisted so provision is not sent repeatedly on every reconcile.

Example status:

```yaml
status:
  phase: Provisioning
  instanceId: 9d8f...
  operation: op-123
  nextPollTime: "2026-11-27T10:30:00Z"
  conditions:
    - type: Ready
      status: "False"
      reason: OperationInProgress
```

What the controller does:

1. If there is no instance ID/operation yet, initialize a stable ID and send provision.
2. If `202` is received, save the operation ID before ending the reconcile.
3. If the operation is in progress, schedule a reconcile after an appropriate interval; `Retry-After` can be used if the broker returns the header and the controller supports it.
4. If `last_operation` is `succeeded`, update phase and conditions.
5. If `failed`, record a safe reason/message and apply a retry policy or require operator intervention.
6. If the controller restarts, read the current status and resume polling the existing operation.

Do not create a new operation just because reconcile is invoked again. The controller must distinguish between "request not sent yet", "accepted and being tracked", "succeeded", and "unknown outcome".

## 10. Binding and Credential Distribution

When a workload needs to use a service, the controller creates a binding with a stable `binding_id`. After the broker returns credentials, the controller stores the data in a Kubernetes Secret within an authorized namespace and updates the reference in the custom resource status.

Example binding CR:

```yaml
apiVersion: services.example.io/v1alpha1
kind: ServiceBinding
metadata:
  name: orders-db-binding
  namespace: checkout
spec:
  instanceRef:
    name: orders-db
  workloadRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
status:
  phase: Ready
  bindingId: 4ac1...
  secretRef:
    name: orders-db-credentials
```

Example Secret created by the controller:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credentials
  namespace: checkout
type: Opaque
stringData:
  uri: postgresql://db.example.internal:5432/orders
  username: orders_app
  password: <secret-value>
```

This is a structural example; real Secrets must be created via the Kubernetes API with actual credentials from the broker. Do not commit Secrets containing real values into Git. Workloads can mount Secrets as environment variables or volumes, depending on the application and rotation policy.

The controller must clearly establish:

- Secret names are deterministic and do not collide within a namespace.
- Only authorized service accounts/workloads can read the Secret.
- The Secret is created only after the binding succeeds.
- When credentials rotate, the controller updates the Secret and has a mechanism to trigger safe workload reload/restart.
- When unbinding, the controller deletes or invalidates the Secret per policy after credentials have been revoked.
- A binding in one namespace cannot reference a Secret or instance in another namespace unless an authorized cross-namespace mechanism exists.

## 11. RBAC, Namespaces, and Tenant Isolation

A Kubernetes namespace is a useful organizational boundary, but it does not automatically isolate external services. The controller needs least-privilege RBAC:

- Read only required CRDs in managed namespaces.
- Create/update only Secrets belonging to bindings owned by the controller.
- Update only the status/subresource of corresponding custom resources.
- Read broker credential Secrets only in an administrative namespace or designated namespaces.
- Do not grant cluster-wide Secret read permissions unless required.
- Do not allow regular workloads to modify broker registrations or provider credentials.

If the controller runs cluster-scoped, it must validate the object's namespace and policy before calling the broker. If the controller runs namespace-scoped, RBAC and watch scope can better limit the blast radius, though more controllers/registrations must be managed as the number of namespaces grows.

The broker must also verify the tenant context sent by the controller. Do not treat `namespace` in the JSON context as proof of authorization. Authenticate the controller identity at the broker, bind registrations to cluster/tenant scopes, and store instance mappings against the authenticated namespace.

## 12. Protecting Broker Credentials and Kubernetes Secrets

A Kubernetes Secret is an API object containing sensitive data, though values in YAML are typically Base64-encoded. Base64 is not encryption. Configure encryption at rest for etcd per cluster policy, strict RBAC, auditing, and restricted Secret read access.

Broker credentials used by the controller to call the OSB API must be managed separately from service binding credentials received by workloads:

- Broker credentials are readable only by the controller/service account.
- Provider credentials are readable only by the broker; do not put them into workload cluster Secrets.
- Binding credentials are readable only by the corresponding workload.
- Do not store credentials in CR specs, annotations, event messages, or status.
- Do not log `Authorization` headers, request bodies containing secrets, or OSB response credentials.
- Use controlled rotation and revocation for broker/provider credentials.

If using an external secret manager, the controller can write references or sync secrets via an approved integration. Do not give multiple controllers permission to read all secrets merely for deployment convenience.

## 13. Finalizers and Cleanup When Deleting Custom Resources

When a user deletes a `ServiceInstance` custom resource, Kubernetes may delete the object immediately if the controller has not placed a finalizer on it. That can leave broker instances and provider resources alive while the controller loses the mapping needed to deprovision them.

Finalizers help the controller complete cleanup before Kubernetes removes the object:

1. Upon receiving a new object, the controller adds a finalizer managing the service instance.
2. When `deletionTimestamp` appears, the controller stops creating new bindings.
3. The controller unbinds active bindings according to policy.
4. The controller sends deprovision to the broker.
5. If the broker returns `202`, keep the finalizer and poll `last_operation`.
6. When deprovision succeeds or reaches the policy-defined terminal state, delete remaining Secrets and remove the finalizer.
7. If cleanup fails, keep the finalizer, update an error condition, and alert operators to intervene.

Do not remove the finalizer just to make the object disappear while the broker has not deprovisioned, unless there is a controlled force-deletion procedure that accepts handling orphaned resources separately. Likewise, do not hold a finalizer indefinitely without conditions, retry/backoff, and operational runbooks.

## 14. Idempotency and Concurrency Handling

Kubernetes reconciles can run multiple times, events can be redelivered, and a controller may have multiple replicas. Therefore, every OSB request must have stable identifiers:

- One service instance CR maps to one stable OSB `instance_id`.
- One binding CR maps to one stable OSB `binding_id`.
- Operation IDs are stored in status or a controller store.
- Provider idempotency keys are managed server-side by the broker.
- The controller uses optimistic concurrency/`resourceVersion` when updating status.

If two reconciles process the same object concurrently, leader election or work-queue deduplication helps reduce overlap, but does not replace idempotency in the broker/provider. The broker must still guard side effects using unique constraints, operation state, and provider idempotency.

If a request times out after the broker/provider may have already created the resource, the controller should not generate a new ID. It must re-read status, query the operation, or resend with the same request ID following OSB API semantics; the broker will recognize the duplicate request and return the stored state/result.

## 15. Network, TLS, and Authentication

The controller must be able to reach the broker endpoint via appropriate network policies, DNS, and routes. If the broker is outside the cluster, egress policies must allow the exact hostname/port. If the broker is inside the cluster, do not expose its Service to the Internet if only internal controllers need to call it.

Requirements:

- Use HTTPS and verify the certificate chain/hostname.
- Store broker credentials in a protected Secret or external secret manager.
- Use an authentication scheme supported by both broker and controller, such as Basic Auth over TLS or mTLS depending on the integration.
- Rotate credentials and certificates before expiration.
- Restrict egress to the required broker and provider endpoints.
- Do not disable TLS verification to work around certificate errors.
- Do not let CR users specify arbitrary broker URLs if there is a risk of SSRF or calling the wrong endpoint.

If the controller supports multiple broker registrations, each registration needs its own endpoint, credential reference, API version, and scope. Do not use a single cluster-wide default Secret for all brokers if tenants have different permissions.

## 16. Operational Limits and Compatibility

Kubernetes does not automatically resolve differences across broker implementations:

- Brokers may support different OSB capabilities.
- Catalog parameters and schemas may change across versions.
- Providers may support only synchronous or only asynchronous operations for certain actions.
- Credential responses may have service-specific structures.
- Some brokers require platform-specific context or metadata.
- The broker endpoint may reside outside the cluster and be subject to separate network policies.

The controller must check API version, capabilities, and schemas before sending requests. Do not assume every broker supports `instances_retrievable`, `bindings_retrievable`, plan updates, or all binding types. Likewise, do not assume every service binding response only contains `credentials`; route services, syslog drains, or volume bindings may require specific handling.

Kubernetes also does not synchronize changes in a Secret to applications uniformly across all workloads. Environment variables do not automatically update inside a running process; Secret volumes may be updated on the filesystem subject to kubelet conditions, but applications still need to reload or restart to pick up new values. Rotation must be designed end-to-end.

## 17. Observability, Status, and Troubleshooting

The controller should update meaningful Kubernetes Conditions instead of only writing an opaque phase string. For example:

| Condition | Meaning |
|---|---|
| `Accepted` | The spec passed validation and was accepted by the controller. |
| `Provisioning` | The broker accepted the request or an operation is in progress. |
| `Ready` | The instance was provisioned successfully and is ready per policy. |
| `BindingReady` | The binding was created and the Secret was distributed. |
| `Deprovisioning` | Unbinding/deprovisioning is in progress and the finalizer is still holding the object. |
| `Failed` | The operation failed or requires operator intervention. |

Status should include `observedGeneration` so operators know which spec version the controller has processed. Messages should be concise, safe, and include an operation reference. Do not put credentials, raw provider responses, or stack traces into status.

Metrics/logs to monitor:

- Number of in-progress provision/bind/unbind/deprovision operations.
- Polling duration and reconcile latency.
- Retry counts, authentication errors, provider errors, and timeouts.
- Number of finalizers held for an extended period.
- Number of missing Secrets or Secrets out of sync with binding status.
- Catalog sync age and broker reachability.

Do not use namespace, instance ID, or binding ID as unbounded metric labels if doing so can cause high cardinality. Use structured logs/traces with correlation IDs for detailed troubleshooting.

## 18. Integration Testing Kubernetes and the Broker

Testing should cover multiple layers:

1. **CRD schema tests:** specs missing service ID, plan ID, or with invalid parameter types must be rejected.
2. **Catalog mapping tests:** service/plan IDs map accurately; unsupported capabilities block the corresponding operations.
3. **Provision contract tests:** the controller sends valid OSB requests and uses a stable instance ID.
4. **Async tests:** the broker returns `202`; the controller stores the operation, polls, and updates Ready after `succeeded`.
5. **Retry tests:** controller restarts or duplicate events do not create duplicate instances/bindings.
6. **Binding tests:** credentials appear only in the Secret in the authorized namespace and the workload references the right Secret.
7. **RBAC tests:** service accounts cannot read Secrets outside their granted scope.
8. **Finalizer tests:** deleting the CR triggers unbind/deprovision; the object disappears only after cleanup succeeds per policy.
9. **Failure tests:** broker timeouts, provider errors, invalid TLS certificates, and expired credentials are reflected by appropriate conditions.
10. **Rotation tests:** the Secret updates and the workload reloads/restarts following the designed procedure.
11. **Tenant isolation tests:** unauthorized namespaces/clusters cannot reference other broker registrations or instances.
12. **Upgrade tests:** CRD schema/controller upgrades do not lose operation IDs, binding IDs, or external mappings.

You can use a fake OSB broker or test broker environment for contract tests, and Kubernetes `envtest`/`kind` or a test cluster for CRDs, RBAC, Secrets, and finalizers. Tests must verify side effects on the fake provider, not merely that the controller updated status.

## 19. Pre-Deployment Checklist

- Identify which controller/adapter acts as the OSB client.
- Do not assume Kubernetes core includes the OSB API or built-in service broker lifecycle.
- Check maintenance status and compatibility of Service Catalog if considering that historical project.
- Choose an appropriate CRD schema and versioning if building a custom controller.
- Sync the catalog using service ID/plan ID and verify capabilities.
- Keep instance IDs, binding IDs, and operation IDs stable across reconciles/restarts.
- Handle `202`/`last_operation`, retries, and unknown outcomes durably.
- Distribute credentials via Secrets or an external secret mechanism with least-privilege RBAC.
- Protect Secrets with encryption at rest, auditing, and rotation; remember Base64 is not encryption.
- Use finalizers to clean up unbind/deprovision before deleting CRs.
- Verify namespace/tenant scope on both the controller and the broker.
- Use TLS, authentication, and network policies for the broker endpoint.
- Have integration tests covering catalog, lifecycle, async, retries, Secrets, RBAC, and finalizers.

Kubernetes provides primitives to run workloads and extend its API, while the OSB API provides the service broker lifecycle contract. To connect the two, you need a controller or adapter acting as a bridge—mapping CRDs to OSB requests, tracking operations, distributing binding data, and performing controlled cleanup. When you clearly understand the boundaries of Kubernetes core, choose the right integration layer, and protect state, Secrets, and tenant boundaries, Spring Cloud Service Broker can serve Kubernetes workloads without confusing cluster capabilities with actual broker or provider capabilities.
