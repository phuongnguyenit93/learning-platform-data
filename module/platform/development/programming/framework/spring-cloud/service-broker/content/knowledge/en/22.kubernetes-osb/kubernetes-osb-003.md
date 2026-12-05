# `ClusterServiceBroker`, `ServiceInstance`, and `ServiceBinding` in Service Catalog

## How Does Service Catalog Connect Kubernetes with a Service Broker?

Kubernetes Service Catalog was a Kubernetes extension project that provided Custom Resource Definitions (CRDs) enabling users to consume external services via the Open Service Broker API (OSB API). Instead of writing custom manifests for every database, queue, or SaaS service, operators registered a service broker; users selected a service and plan, created a `ServiceInstance`, and then created a `ServiceBinding` to receive connection details as a Kubernetes Secret.

In the `SPRING_CLOUD_SERVICE_BROKER` module, the service broker is built with Spring Cloud Open Service Broker. The broker publishes a catalog and handles provision, bind, unbind, update, or deprovision operations according to the OSB API. Service Catalog acts as the OSB client on the Kubernetes side: it translates operations on CRDs into HTTP requests to the broker and reflects results back into resource status.

Important context to note: Kubernetes Service Catalog is a historical add-on/CRD project, not an API resource built into modern Kubernetes clusters. The official repository was moved to the `kubernetes-retired` organization and archived in read-only mode on May 6, 2022; SIG Service Catalog was also retired. This lesson explains the model and how the resources interact with the OSB API, which is useful when reading legacy systems or compatible integrations. Before any new deployment, verify whether a maintained distribution/fork exists and evaluate current platform solutions.

## Map of Resources in the Service Catalog Model

Service Catalog represents brokers, offerings, plans, instances, and bindings as distinct Kubernetes resources:

| Resource | Scope | Role |
|---|---|---|
| `ClusterServiceBroker` | Cluster-scoped | Registers a shared broker across the cluster. |
| `ClusterServiceClass` | Cluster-scoped | Represents a service offering published by the broker. |
| `ClusterServicePlan` | Cluster-scoped | Represents a plan of a service class. |
| `ServiceInstance` | Namespace-scoped | Requests the broker to provision an instance of the selected service/plan. |
| `ServiceBinding` | Namespace-scoped | Requests the broker to bind an instance for a consumer and stores credentials in a Secret. |
| `Secret` | Namespace-scoped | Stores connection data/credentials returned by the broker for the binding. |

Service Catalog also has `ServiceBroker`, `ServiceClass`, and `ServicePlan` resources at namespace scope for brokers serving only a single namespace. This lesson focuses on `ClusterServiceBroker` along with `ServiceInstance` and `ServiceBinding`, while referencing classes/plans since those two resources are the result of catalog sync and the reference target for provisioning.

```mermaid
flowchart TD
    B["ClusterServiceBroker"] --> C["Service Catalog controller reads catalog"]
    C --> SC["ClusterServiceClass"]
    SC --> SP["ClusterServicePlan"]
    SP --> I["ServiceInstance in namespace"]
    I --> BR["OSB provision request"]
    BR --> R["Service instance at provider"]
    R --> SB["ServiceBinding in namespace"]
    SB --> BIND["OSB bind request"]
    BIND --> SEC["Kubernetes Secret"]
    SEC --> APP["Pod / service-consuming application"]
```

`ClusterServiceBroker`, `ClusterServiceClass`, and `ClusterServicePlan` are cluster-scoped because they describe globally offered services. `ServiceInstance` and `ServiceBinding` are namespaced because they belong to specific workloads/user groups. The Secret created by a binding also resides in the `ServiceBinding`'s namespace, allowing applications in the same namespace to reference it per Kubernetes rules.

## `ClusterServiceBroker`: Registering a Broker Cluster-Wide

`ClusterServiceBroker` is a resource created by a cluster operator so Service Catalog knows the address of a service broker and how to connect to it. The broker can run inside the cluster, in another cluster, or on external cloud infrastructure, as long as the Service Catalog controller can reach the endpoint.

Minimal illustrative manifest:

```yaml
apiVersion: servicecatalog.k8s.io/v1beta1
kind: ClusterServiceBroker
metadata:
  name: platform-database-broker
spec:
  url: https://broker.example.internal
```

`apiVersion: servicecatalog.k8s.io/v1beta1` is the API group/version of the historical Service Catalog project. A cluster accepts this resource only when the corresponding CRDs and controller are installed. This is not a default upstream Kubernetes API resource.

When `ClusterServiceBroker` is created, the controller reads `spec.url`, authenticates with the broker according to the declared configuration, and calls the OSB API catalog endpoint. The catalog response contains the service offerings and plans supported by the broker. Service Catalog creates or updates the corresponding catalog resources in Kubernetes.

### Broker authentication and TLS

The broker may require service-to-service authentication. Depending on the Service Catalog version and CRD, broker configuration can include authentication details referencing a Secret (for example Basic Auth or a bearer token). Use the exact schema of the Service Catalog version you operate; do not put usernames/passwords or tokens directly in manifests committed to Git.

Key principles:

- Broker endpoints should use HTTPS with certificates trusted by the controller.
- Secrets containing broker authentication credentials should be granted only to the required controller/service account.
- Restrict Secret read access using RBAC and namespace policies.
- Rotate credentials through a controlled procedure and update the broker registration accordingly.
- Do not expose the broker API on public networks unnecessarily; if exposed, enforce authentication, TLS, and proper network policies.

`ClusterServiceBroker` only registers the broker's endpoint and catalog. It does not represent a created database and does not issue credentials to applications.

## From Catalog to `ClusterServiceClass` and `ClusterServicePlan`

Service Catalog reads the catalog from the broker and creates resources describing services and plans. For a `ClusterServiceBroker`, the corresponding resources are cluster-scoped:

- `ClusterServiceClass` represents a service offering, typically identified by the broker's external ID and external name.
- `ClusterServicePlan` represents a plan option of a service class, such as `small`, `standard`, or `enterprise`.

A class can have multiple plans. Example:

| Service class | Plan | Illustrative meaning |
|---|---|---|
| `postgresql` | `small` | Small database for dev environments. |
| `postgresql` | `standard` | Database for medium-scale production applications. |
| `postgresql` | `ha` | High-availability configuration. |

Kubernetes resource names are normally generated by Service Catalog from catalog metadata; users should reference them by external name or external ID supported by the CRD, rather than manually creating or editing `ClusterServiceClass`/`ClusterServicePlan` objects managed by the controller.

If the broker changes its catalog, the controller can re-sync classes/plans. Changes to service or plan IDs must be managed carefully because existing `ServiceInstance` objects reference catalog identifiers. Do not reuse an external ID for a service with different semantics.

## `ServiceInstance`: Declaring Provisioning Intent

`ServiceInstance` is a namespaced resource representing a specific instance of a service. Users create this resource to ask Service Catalog to invoke broker provisioning. The controller watches the resource, sends the corresponding OSB request, and updates status/conditions based on the outcome.

Example referencing cluster-scoped class and plan:

```yaml
apiVersion: servicecatalog.k8s.io/v1beta1
kind: ServiceInstance
metadata:
  name: orders-database
  namespace: payments
spec:
  clusterServiceClassExternalName: postgresql
  clusterServicePlanExternalName: standard
```

Because `ClusterServiceClass` and `ClusterServicePlan` are used, `clusterServiceClassExternalName` and `clusterServicePlanExternalName` identify the service/plan. When using namespaced `ServiceClass` and `ServicePlan`, the `ServiceInstance` resource must reside in the same namespace and use the corresponding reference fields such as `serviceClassExternalName` and `servicePlanExternalName`.

When the controller processes the resource, the general flow is:

1. Read the referenced service class and plan.
2. Determine the broker owning the class/plan.
3. Normalize `instance_id` and request parameters.
4. Call OSB API `PUT /v2/service_instances/{instance_id}`.
5. If the broker processes synchronously, update the result in resource status.
6. If the broker returns `202 Accepted`, the controller polls `last_operation` per the OSB API.
7. When provisioning succeeds, mark the instance ready via Service Catalog status/conditions.

The `instance_id` sent to the broker is managed by Service Catalog/the controller and is not necessarily equal to Kubernetes `metadata.name`. Operators should use the status/external ID fields recorded by the controller when investigating, rather than assuming the two IDs are identical.

## Parameters for ServiceInstance

`ServiceInstance` can pass parameters to the broker to customize resources, such as database name, storage size, backup mode, or deployment region. Service Catalog supports passing parameters inline or referencing a Kubernetes Secret depending on the CRD version schema.

Inline example:

```yaml
apiVersion: servicecatalog.k8s.io/v1beta1
kind: ServiceInstance
metadata:
  name: orders-database
  namespace: payments
spec:
  clusterServiceClassExternalName: postgresql
  clusterServicePlanExternalName: standard
  parameters:
    storage_gb: 50
    backup_enabled: true
```

For sensitive parameters, reference a Secret instead of placing them directly in YAML stored in Git. When combining inline parameters and parameters from a Secret, Service Catalog merges the two objects according to the deployed version's rules; if both sources define the same top-level property name, an error may be reported. Check the installed CRD schema and documentation before using.

An important operational note: updating the contents of a referenced Secret does not automatically mean Service Catalog resends an update request to the broker. Historical Service Catalog documentation describes incrementing `UpdateRequests` on `ServiceInstance` to explicitly trigger an update after Secret parameters change. Verify this feature in your deployed version/fork.

The broker must validate parameters against the service/plan schema. The Kubernetes API server validates the CRD structure, but does not understand all business rules of a database or SaaS provider. The broker still needs to check quotas, data types, permissions, and updatability.

## `ServiceBinding`: Declaring a Consumer's Intent to Use an Instance

After `ServiceInstance` is provisioned successfully, an application can request a binding. `ServiceBinding` is a namespaced resource expressing intent to connect to an instance. The controller calls the broker's OSB bind endpoint and stores the returned connection details in a Kubernetes Secret.

Example:

```yaml
apiVersion: servicecatalog.k8s.io/v1beta1
kind: ServiceBinding
metadata:
  name: orders-api-database
  namespace: payments
spec:
  instanceRef:
    name: orders-database
  secretName: orders-database-credentials
```

In this example:

- `instanceRef.name` references the `ServiceInstance` in the same namespace.
- `secretName` is the name of the Secret that Service Catalog creates or manages to store credentials.
- If `secretName` is omitted, historical Service Catalog defaults to using the `ServiceBinding` name as the Secret name.

When processing a binding, the controller sends the corresponding OSB request, such as `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}`. When the broker returns success, Service Catalog writes the response credentials into the specified Secret in the same namespace as the binding.

## How Are Secrets Consumed by Applications?

The broker determines the credential structure according to its service contract. The OSB API does not impose a single universal schema for every field in the `credentials` object; the broker must document the keys that applications will receive.

For example, a Secret might contain:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-database-credentials
  namespace: payments
type: Opaque
stringData:
  host: postgres.example.internal
  port: "5432"
  database: orders
  username: orders_api
  password: REPLACE_WITH_SECRET_VALUE
```

This is an illustrative Secret structure; in practice the Secret is created by Service Catalog from the binding response and should not be created manually in parallel with the controller for the same binding. Do not commit real passwords into manifests or source control.

A Pod can reference the Secret as environment variables:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: payments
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
          image: example.internal/orders-api:1.0
          envFrom:
            - secretRef:
                name: orders-database-credentials
```

The application reads variables such as `HOST`, `PORT`, `DATABASE`, `USERNAME`, and `PASSWORD` according to how Kubernetes maps Secret keys to environment variables. For keys containing characters unsuitable for environment variable names or when strict per-field control is needed, use `env.valueFrom.secretKeyRef` or mount the Secret as a volume and adjust key names per the broker contract.

### Protecting credentials

A Secret stores sensitive data, yet does not automatically satisfy all security requirements. You should:

- Use RBAC so only required Pods/service accounts and operators can read the Secret.
- Enable encryption at rest for Secret data in etcd according to cluster configuration.
- Restrict `list`/`watch` permissions on Secrets within the namespace.
- Do not print Secret contents in logs, events, or CI pipelines.
- Rotate credentials and update bindings according to broker capabilities.
- Use network policies to restrict which workloads can reach the service endpoint.

Secrets created by bindings reside in the binding's namespace. This supports namespace isolation, but does not replace authorization at the provider: the broker must still issue least-privilege credentials and not grant broader permissions than the consumer needs.

## Binding and Instance Lifecycle

The lifecycle has an ordered dependency:

1. Cluster operator registers `ClusterServiceBroker`.
2. Service Catalog syncs the catalog into `ClusterServiceClass` and `ClusterServicePlan`.
3. User creates `ServiceInstance` to provision.
4. Once the instance is ready, user creates `ServiceBinding`.
5. Controller calls bind and writes credentials to a Secret.
6. Application uses the Secret to connect to the service.
7. When the application no longer needs the service, delete `ServiceBinding`; the controller calls unbind and handles the Secret per the binding lifecycle.
8. When no consumers remain, delete `ServiceInstance`; the controller calls deprovision.

```mermaid
sequenceDiagram
    participant U as Kubernetes user
    participant K as Service Catalog controller
    participant B as Spring OSB broker
    participant P as Service provider
    participant S as Kubernetes Secret
    U->>K: Create ClusterServiceBroker
    K->>B: GET /v2/catalog
    B-->>K: Services and plans
    K-->>U: ClusterServiceClass/Plan synced
    U->>K: Create ServiceInstance
    K->>B: PUT /v2/service_instances/{id}
    B->>P: Create resources
    P-->>B: Resource ready
    B-->>K: Provision success
    U->>K: Create ServiceBinding
    K->>B: PUT .../service_bindings/{binding_id}
    B->>P: Create credential / grant
    P-->>B: Credentials
    B-->>K: Bind response
    K->>S: Write Secret
    U->>S: Pod references Secret
```

Unbind should happen before deprovision because bindings typically create credentials, roles, or grants dependent on the instance. Deleting an instance while bindings still exist can abruptly disconnect applications and leave the broker without enough information to revoke per-consumer permissions.

## Status and Reconciliation

Kubernetes resources have a `spec` describing desired state and a `status` reflecting observations by the controller. With Service Catalog, users create or update resources; the controller watches events, calls the broker, and updates status/conditions.

Examples:

- `ClusterServiceBroker` is created but catalog fetch fails: the broker registration is not ready.
- `ServiceInstance` exists but provisioning is in progress: the instance cannot yet be treated as usable.
- `ServiceBinding` exists but bind fails: the Secret may not exist yet or may lack valid credentials.

The controller may retry or reconcile upon new events, so do not assume every provider call happens exactly once. The broker needs idempotency for provision/bind/unbind/deprovision and must persist operations so repeated requests do not create duplicate resources or credentials.

When investigating, check both resources and status:

```bash
kubectl get clusterservicebrokers
kubectl describe clusterservicebroker platform-database-broker

kubectl get clusterserviceclasses
kubectl get clusterserviceplans

kubectl -n payments get serviceinstances
kubectl -n payments describe serviceinstance orders-database

kubectl -n payments get servicebindings
kubectl -n payments describe servicebinding orders-api-database
kubectl -n payments get secret orders-database-credentials
```

These commands only work if the Service Catalog CRDs/controller are installed. `kubectl describe` lets you inspect conditions and events; do not conclude provision/bind succeeded just because an object exists.

## Relationship to Spring Cloud Open Service Broker

Service Catalog is the OSB client. Spring Cloud Open Service Broker is the framework for building the server implementing the OSB contract. Both sides communicate over HTTP and do not share Kubernetes objects directly.

| Kubernetes Resource | Typical OSB Effect | Spring Broker Handling |
|---|---|---|
| `ClusterServiceBroker` | `GET /v2/catalog` | Publishes service offerings and plans. |
| `ServiceInstance` create | `PUT /v2/service_instances/{instance_id}` | Provisions resources and persists instance state. |
| `ServiceInstance` update | `PATCH /v2/service_instances/{instance_id}` | Checks updatability and applies changes. |
| `ServiceInstance` delete | `DELETE /v2/service_instances/{instance_id}` | Deprovisions resources after handling dependent bindings. |
| `ServiceBinding` create | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Creates credentials, roles, or policies and returns credentials. |
| `ServiceBinding` delete | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Revokes the binding's credentials/permissions. |
| Async operation | `GET .../last_operation` | Returns progress of provision/update/deprovision/bind/unbind. |

In Spring Cloud Open Service Broker, the application typically provides a catalog service and implements service instance/binding services corresponding to the library version. Interface names, request models, and response models must be checked against the dependency in use. Service Catalog does not require the broker to be written in Java or Spring; it only requires the broker to comply with the OSB API and satisfy the network/authentication configured by the controller.

### Example bind response

The broker can return credentials in the bind response:

```json
{
  "credentials": {
    "host": "postgres.example.internal",
    "port": 5432,
    "database": "orders",
    "username": "orders_api",
    "password": "generated-secret"
  }
}
```

Service Catalog takes the keys inside `credentials` and writes them to the Secret. Because the credentials schema is defined by the broker, the broker team and application team must agree on key names, data types, credential rotation, and how schema changes are handled.

## Permissions and Usage Scope

Because `ClusterServiceBroker` is cluster-scoped, creating/modifying it usually belongs to cluster operators. `ServiceInstance` and `ServiceBinding` are namespaced, so permission to create them can be granted to user groups in specific namespaces.

Permission principles:

- Only cluster operators may register cluster-scoped brokers.
- Only authorized namespaces/roles may create instances from appropriate classes/plans.
- Restrict permissions to create `ServiceBinding`, since this operation can issue credentials.
- Restrict read permissions on Secrets created by bindings.
- Control which namespaces may reference cluster-scoped classes/plans.
- Limit broker network egress and provider-access credentials.

Do not treat `ClusterServiceBroker` as the sole authorization mechanism. Kubernetes RBAC controls who can create CRDs; the broker must still check permissions and quotas at the business/provider layer. If multiple tenants share a broker, partition resources, credentials, and quotas by tenant.

## Limits to Know Before Adopting

Historical Kubernetes Service Catalog once offered a convenient CRD and controller model, but the upstream repository has been archived. This means:

- Do not assume `servicecatalog.k8s.io/v1beta1` CRDs exist on modern Kubernetes clusters.
- Do not add `ClusterServiceBroker`, `ServiceInstance`, or `ServiceBinding` manifests to production before verifying compatible CRDs/controllers are installed and maintained.
- YAML examples in this article reflect the historical Service Catalog API; adjustments may be needed depending on forks/distributions.
- Do not confuse Service Catalog's `ServiceBinding` with other APIs or operators sharing a similar name in the Kubernetes ecosystem.
- If building a new system, evaluate maintained operators, cloud provider integrations, External Secrets/CSI drivers, or modern platform service binding solutions based on actual requirements.

The OSB model still holds architectural value: a broker provides a catalog and service lifecycle; another control plane can translate user requests into OSB calls, manage state, and distribute credentials. However, the specific controller/CRD choice must be based on current maintenance status.

## Deployment and Operations Checklist

1. Verify that Service Catalog CRDs/controllers are actually present and supported in the cluster.
2. Decide whether the broker requires cluster scope or namespace scope.
3. Register `ClusterServiceBroker` with an HTTPS URL and secure authentication.
4. Confirm the catalog has synced into classes/plans with accurate external IDs and external names.
5. Create `ServiceInstance` referencing the right class/plan and namespace.
6. Validate parameters at the broker; use Secrets for sensitive data.
7. Wait for instance provisioning to succeed before creating bindings.
8. Create `ServiceBinding` with the right `instanceRef` and an intentional `secretName`.
9. Verify the Secret was created in the same namespace and contains the expected credential keys.
10. Grant least-privilege RBAC for creating bindings and reading Secrets.
11. Inspect status/conditions and controller logs when an operation has not completed.
12. Delete bindings before instances so unbind occurs before deprovision.
13. Ensure the broker handles repeated requests idempotently and supports reconciliation.
14. Do not mistake historical Service Catalog examples for default modern Kubernetes APIs.

## Conclusion

In Kubernetes Service Catalog, `ClusterServiceBroker` registers a broker at cluster scope; the controller reads the catalog and creates `ClusterServiceClass`/`ClusterServicePlan`. Users create `ServiceInstance` to request provisioning, then create `ServiceBinding` to request binding and receive credentials in a Kubernetes Secret in the same namespace. Pods reference the Secret to connect to the service. On the broker side, Spring Cloud Open Service Broker handles the corresponding OSB requests and must maintain idempotency, operation state, credential security, and the unbind/deprovision lifecycle. This is a historical integration pattern with educational value; upstream Service Catalog has been archived, so verify a maintained solution before applying it to new systems.

## References

- [Kubernetes Service Catalog – Resources](https://service-catalog.drycc.cc/docs/resources/): scope of broker/class/plan, `ServiceInstance` and `ServiceBinding` manifests, parameters, and Secrets.
- [Kubernetes Service Catalog – Concepts](https://service-catalog.drycc.cc/docs/concepts/): Service Catalog architecture, controller role, and relationship to the OSB API.
- [Kubernetes Service Catalog – Design](https://service-catalog.drycc.cc/docs/design/): how controllers translate Kubernetes resources into OSB API calls.
- [kubernetes-retired/service-catalog](https://github.com/kubernetes-retired/service-catalog): Service Catalog repository archived on May 6, 2022.
- [Kubernetes SIG Service Catalog retirement discussion](https://groups.google.com/a/kubernetes.io/g/dev/c/QRcg6XacYRw/m/4ghGcUk3EwAJ): announcement of SIG retirement and absence of a direct replacement within the Kubernetes project at the time of announcement.
