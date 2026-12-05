# Bindings for log drain and volume mount by platform capability

In the Open Service Broker API (OSB API), binding is not limited to issuing a username, password, or connection URI to an application. Some platforms also support specialized binding types, such as forwarding an application's logs to an external logging service (log drain) or attaching a volume to an application's filesystem (volume mount).

The service broker can advertise these capabilities in the catalog and return the corresponding details when the platform calls the binding creation endpoint. For log drain, the response can contain a log destination URL. For volume mount, the response can contain the driver, mount directory, access mode, and device details. The platform uses that data to configure log forwarding or mount volumes through mechanisms it supports.

These capabilities are platform-dependent. Cloud Foundry has built-in integration mechanisms for log drains and volume services. Kubernetes does not automatically understand this extended binding contract merely because a broker conforms to the OSB API; a controller, operator, or integration layer is required to translate binding information into logging or volume configurations appropriate for the cluster.

This lesson explains how to advertise capabilities in the catalog, how to create bindings for log drain and volume mount, response structures, the bind/unbind lifecycle, security, and verification points when integrating a Spring Cloud service broker with Cloud Foundry or Kubernetes.

## 1. Bindings can grant multiple types of capabilities

A binding is an association between a service instance and a consumer, typically an application. For standard binding types, the broker returns credentials or connection details for the application to access the backing service.

For example, a database binding might return:

~~~json
{
  "credentials": {
    "hostname": "postgres.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_app",
    "password": "secret-value"
  }
}
~~~

The platform can supply credentials to the application as environment variables or an equivalent configuration mechanism.

With log drain and volume mount, the application does not necessarily read a credential and invoke the service directly. The platform handles infrastructure integration based on the metadata returned by the broker:

- **Log drain:** the platform takes the URL from the binding response and configures the application's log stream to forward to that endpoint.
- **Volume mount:** the platform takes the volume mount information and configures the runtime to attach storage at a path inside the container or workload.
- **Credentials:** the broker can still return credentials alongside specialized metadata if the backing service requires the application to use additional authentication information.

These response types extend how the platform consumes services. The broker must advertise accurate capabilities and return only metadata that the platform can understand and execute.

## 2. Declaring capabilities in the catalog

A service definition in the catalog can use the `requires` field to indicate that the service needs specific platform capabilities. Common values include:

| Capability | Meaning |
|---|---|
| syslog_drain | The service can receive logs forwarded by the platform |
| volume_mount | The service can provide a volume for the platform to mount into an app |
| route_forwarding | The service can participate in route forwarding flows per platform capability |

Example log drain service:

~~~json
{
  "id": "central-log-service-id",
  "name": "central-log-drain",
  "description": "Forward application logs to a centralized logging system",
  "bindable": true,
  "requires": [
    "syslog_drain"
  ],
  "plans": [
    {
      "id": "log-standard-plan-id",
      "name": "standard",
      "description": "Log retention under standard policy"
    }
  ]
}
~~~

Example volume service:

~~~json
{
  "id": "shared-volume-service-id",
  "name": "shared-volume",
  "description": "Provide a shared volume for applications",
  "bindable": true,
  "requires": [
    "volume_mount"
  ],
  "plans": [
    {
      "id": "volume-10g-plan-id",
      "name": "10g",
      "description": "10 GiB capacity volume"
    }
  ]
}
~~~

The `bindable` field indicates that the service supports creating bindings. The `requires` field describes capabilities the service needs the platform to support in order to be used properly. Declaring `requires` does not automatically create a log drain or volume; the broker must still implement provision, bind, unbind, and provider integration logic.

Only advertise a capability when the target platform actually supports it. If a service requires both log drain and volume mount, both can be declared if the specification and platform support that combination. Inspect the actual catalog and each platform's behavior rather than assuming support merely because the framework can serialize the `requires` field.

## 3. Binding flow with the platform

A general binding flow:

1. The user or platform selects a provisioned service instance.
2. The platform sends a bind request with the service instance ID and binding ID.
3. The request may carry `context` or `bind_resource` describing the consumer, depending on the platform.
4. The broker authenticates the request and checks instance, plan, tenant, and capability.
5. The broker creates the configuration or binding resource in the backing system.
6. The broker returns a binding response containing `credentials`, `syslog_drain_url`, `volume_mounts`, or appropriate fields.
7. The platform uses the response to configure the application or runtime.
8. When no longer needed, the platform calls unbind and the broker revokes the corresponding link.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant S as Backing Service
    participant A as Application
    P->>B: PUT service_bindings
    B->>B: Validate instance, tenant, capability
    B->>S: Create log endpoint or volume attachment
    S-->>B: Binding metadata
    B-->>P: Binding response
    P->>A: Configure log drain or volume mount
    A-->>P: Log stream or filesystem access
    P->>B: DELETE service_bindings
    B->>S: Revoke binding
    S-->>B: Confirmation
    B-->>P: Unbind complete
~~~

The platform is the component that executes runtime integration. The broker supplies metadata and manages backing resources. Therefore, the binding response must be properly structured and contain enough information for the platform to perform configuration.

## 4. Bind request and bind_resource

The OSB API binding endpoint has the form:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
Content-Type: application/json
X-Broker-API-Version: <supported-OSB-API-version>
~~~

The request can contain service ID, plan ID, `context`, `bind_resource`, and `parameters`. Condensed example:

~~~json
{
  "service_id": "central-log-service-id",
  "plan_id": "log-standard-plan-id",
  "context": {
    "platform": "cloud-foundry",
    "organization_guid": "org-123",
    "space_guid": "space-456"
  },
  "bind_resource": {
    "app_guid": "app-789"
  },
  "parameters": {
    "source": "orders-api"
  }
}
~~~

In Cloud Foundry, `bind_resource` can provide `app_guid` to identify the bound application. Specific fields depend on the binding type and platform. The broker should read the exact fields defined in the contract, validate them, and never assume every request includes `app_guid`.

`context` and `bind_resource` help the broker identify the consumer and deployment environment. They do not replace authentication. The broker must verify the platform client, tenant ownership, and operation permissions before creating a log endpoint or volume attachment.

Binding ID is the identifier of the link. If an instance is bound to multiple applications, each binding must be managed separately so unbinding one consumer does not affect the remaining consumers.

## 5. What is a log drain?

A log drain is a mechanism for forwarding logs emitted by an application to an external log ingestion system. For example, the application writes logs to stdout/stderr; the platform collects logs from the runtime and forwards them to the logging service's endpoint.

A service broker providing log drain typically creates or identifies a log destination, then returns the URL so the platform can configure forwarding.

Components:

- The application generates logs.
- The platform collects logs from the container or runtime.
- The platform sends logs to the designated endpoint.
- The logging service ingests, classifies, stores, and indexes them.
- Operators query logs through an observability system.

The broker does not necessarily sit in the path of every individual log record. The broker typically creates and manages the endpoint, credentials, or destination configuration. The actual log stream is forwarded directly by the platform to the endpoint.

~~~mermaid
flowchart LR
    A[Application] -->|stdout / stderr| P[Platform log agent]
    P -->|Syslog stream| D[syslog_drain_url]
    D --> L[Log ingestion service]
    L --> I[(Log storage and index)]
    B[Service Broker] -->|Create and manage log destination| L
    B -->|Return URL in binding| P
~~~

This separation of control plane and data plane lets the broker manage the log destination lifecycle without proxying every log event.

## 6. Binding response for log drain

When creating a binding for a service with the `syslog_drain` capability, the broker can return the `syslog_drain_url` field.

Example:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
~~~

~~~json
{
  "syslog_drain_url": "syslog-tls://logs.example.net:6514"
}
~~~

The platform uses this URL to forward logs via the mechanism it supports. Scheme, hostname, port, and TLS requirements must match both the log receiver and the platform. The example above illustrates only a Syslog TLS endpoint; not every platform supports the exact same schemes or configurations.

The broker can return additional credentials if the contract and platform support that usage. However, avoid placing secrets directly inside URLs if URLs may appear in logs or diagnostic output. If a token is needed, use a secure authentication mechanism compatible with both the platform and the receiver.

A log drain URL must:

- Be reachable from the platform's network.
- Use a protocol supported by the platform.
- Use TLS when logs contain sensitive data or policy requires it.
- Map back to the correct tenant, instance, or binding.
- Be revocable or disableable on unbind.
- Have traffic limits and anti-abuse controls.

Do not return a URL that exists only on the broker's internal network if the platform's log agent cannot reach it.

## 7. Designing per-binding log destinations

A single log service instance can serve multiple applications. The broker must decide whether log destinations are created at the instance level or the binding level.

Example:

- Provision creates a log tenant or storage namespace.
- Bind creates a dedicated endpoint or token for each application.
- Each binding can attach source/app labels to distinguish logs.
- Unbind revokes the token or removes that application's route.
- Deprovision removes the log instance configuration and handles data per retention policy.

Creating a dedicated endpoint or credential per binding isolates access permissions and allows independent revocation. If a shared URL is used for all bindings, the broker needs a way to identify the log source and prevent one application from spoofing another application's identity.

Attach metadata such as tenant ID, service instance ID, and binding ID to the log receiver's configuration. Do not trust self-reported labels sent by applications if those labels are used for authorization or billing; the broker and receiver must verify the source.

### 7.1. Distinguishing log drain from credentials binding

Credentials are typically used by an application to actively connect to a service. A log drain, by contrast, is a stream forwarded by the platform. If the broker merely returns a URL inside `credentials`, the platform may not recognize it as a log destination.

With OSB, the `syslog_drain_url` field explicitly conveys log drain semantics. Use the proper response field when the platform supports this capability.

## 8. What is a volume mount?

A volume mount allows the platform to attach a storage volume to a path inside a container or application runtime environment. The application interacts with files through a filesystem path, while the platform and volume driver handle connecting the underlying storage.

For example, an application needs to store uploaded files at `/var/app/uploads`. The broker provisions a 10 GiB volume. During binding, the broker returns mount information; the platform configures the runtime so the volume appears at the path requested by the application.

~~~mermaid
flowchart LR
    A[Application container] -->|Read / write files| M[Container mount path]
    M --> D[Volume driver]
    D --> V[(Persistent storage)]
    B[Service Broker] -->|Provision / binding metadata| D
    B -->|volume_mounts response| P[Platform]
    P -->|Configure mount| M
~~~

Unlike credentials binding, the application does not necessarily have to call the storage provider's API. The application can read and write files like normal filesystem operations.

Volume mount is especially dependent on the platform and runtime. The platform must have a mechanism to invoke the driver, attach the device or mount the filesystem, enforce permissions, and handle storage lifecycle.

## 9. Binding response for volume mount

The OSB API includes the `volume_mounts` field in the binding response. A volume mount entry typically describes the driver, container directory, mode, device type, and device-specific data.

Illustrative example:

~~~json
{
  "volume_mounts": [
    {
      "driver": "nfs",
      "container_dir": "/var/app/uploads",
      "mode": "rw",
      "device_type": "shared",
      "device": {
        "volume_id": "volume-789",
        "mount_config": {
          "server": "storage.internal.example",
          "export": "/exports/orders"
        }
      }
    }
  ]
}
~~~

Field meanings:

| Field | Meaning |
|---|---|
| driver | Name of the volume driver that the platform can use |
| container_dir | Mount path inside the container |
| mode | Access mode, such as read-only or read-write per platform contract |
| device_type | Device type per semantics supported by platform/driver |
| device | Device-specific or driver-specific information |

The `device` structure can contain driver-specific metadata, such as volume ID or mount configuration. Specific contents must match the driver and platform. Do not place plaintext passwords, private keys, or credentials inside the `device` object if the response may be stored or broadly visible.

The example above is illustrative only. Valid values for `driver`, `device_type`, `mode`, and `device` fields depend on the OSB contract, platform, and volume driver in use. Consult specific integration documentation before advertising plans.

## 10. Designing volumes across instances and bindings

Clearly define at which step storage resources are created and what binding creates.

A common design approach:

- Provision creates the volume or storage allocation according to the plan.
- The broker stores the provider volume ID along with capacity, region, and driver attributes.
- Bind creates an attachment or mount metadata for the consumer.
- The binding response describes how the platform mounts the volume into the container.
- Unbind detaches the attachment or revokes the consumer's access.
- Deprovision deletes the volume according to the data retention policy.

Multiple bindings can access the same volume if the driver and plan allow it. However, sharing must be designed explicitly: does the filesystem support multiple writers, is there a locking mechanism, can data be overwritten, and does the platform support concurrent mounts?

If each application needs its own volume, the broker can create a separate volume or attachment per binding. If multiple applications need the same data area, the broker must control access permissions and data consistency.

### 10.1. Read-only and read-write

`mode` specifies the access type requested by the platform or advertised by the broker in the response per the supported contract. For example:

- Read-only: the application can read files but cannot write.
- Read-write: the application can read and write files.

Do not rely solely on `mode` in the response to guarantee security. The provider and driver must enforce the corresponding permissions at the filesystem, volume attachment, or storage policy level. If only the platform hides write access while the backend still permits writes, data is not properly protected.

### 10.2. Persistent and shared semantics

A volume may persist across application restarts or reschedules, though that capability depends on the storage type and platform. Volumes shared among multiple consumers also have distinct semantics.

The broker must accurately describe:

- Whether data persists after application restarts.
- Whether the volume can be mounted across multiple instances simultaneously.
- Whether there are region/zone or node affinity constraints.
- Whether read-only, read-write, or multi-writer modes are supported.
- What happens to the volume on unbind or deprovision.
- Whether snapshots, backups, or retention policies exist.

Do not assume a volume is persistent merely because a service plan specifies storage capacity. Verify that the backing service and driver actually support persistence.

## 11. How does a Spring Cloud broker handle bindings?

Spring Cloud Open Service Broker provides abstractions for service bindings. Applications typically implement the corresponding handler or service to construct binding responses. Exact model and builder structures depend on the framework version.

Business logic can be separated into components:

- Binding handler receives the OSB request and converts it into a command.
- Binding service verifies service instance, tenant, and consumer.
- Log destination service creates the log-receiving endpoint or token.
- Volume service creates the attachment or retrieves mount details.
- Binding repository persists association state.
- Provider adapter calls the logging or storage system.
- Response mapper converts the result into the framework's binding model.

Conceptual processing flow:

~~~java
public Mono<BindingResult> createBinding(BindCommand command) {
    return instanceRegistry.requireActive(
                    command.serviceInstanceId(),
                    command.tenantId())
            .flatMap(instance ->
                    bindingService.create(instance, command))
            .flatMap(binding ->
                    providerAdapter.createBinding(binding))
            .map(bindingMapper::toResponse);
}
~~~

This is an architectural example at the business layer, not a verbatim handler signature usable across all releases. Check the interfaces, request models, and response models of the Spring Cloud Open Service Broker version in use.

When constructing the response:

- Log drain must be mapped to the corresponding syslog drain field.
- Volume mount must be mapped to the volume mounts list.
- Credentials should be returned only when necessary and according to the contract.
- Do not return specialized fields if the service or platform does not support that capability.

Do not bundle log endpoint creation, volume mounting, and binding persistence into a single long method. Separating provider adapters makes it easier to swap logging or storage systems without changing the OSB request handling layer.

## 12. Persisting binding state durably

A binding must be persisted so the broker can handle retries and unbinds after restarts. A binding record can include:

| Field | Purpose |
|---|---|
| binding_id | ID sent by the platform |
| service_instance_id | Bound instance |
| tenant_id | Association owner |
| consumer_id | Bound consumer or app, if applicable |
| binding_type | CREDENTIALS, LOG_DRAIN, or VOLUME_MOUNT |
| provider_binding_id | Provider-side link ID, if any |
| endpoint_reference | Reference to log endpoint or mount configuration |
| secret_reference | Reference to secret store, not plaintext secret |
| state | Binding state |
| created_at / updated_at | Creation and update timestamps |

SQL example:

~~~sql
CREATE TABLE service_binding (
    binding_id VARCHAR(255) PRIMARY KEY,
    service_instance_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(255) NOT NULL,
    consumer_id VARCHAR(255),
    binding_type VARCHAR(40) NOT NULL,
    provider_binding_id VARCHAR(512),
    endpoint_reference VARCHAR(512),
    secret_reference VARCHAR(512),
    state VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    FOREIGN KEY (service_instance_id)
        REFERENCES service_instance(service_instance_id)
);
~~~

`endpoint_reference` can be a configuration ID on the log receiver or a volume attachment ID. `secret_reference` is a key referencing the secret manager. Do not store plaintext log tokens, passwords, or private keys in the binding table.

If a service supports multiple binding types, you can use `binding_type` or a dedicated metadata table. The design must ensure each binding can be looked up and revoked independently.

## 13. Unbinding a log drain

When the platform calls `DELETE` service binding, the broker must revoke the corresponding association.

For log drain, the unbind operation can include:

1. Look up the binding by binding ID and service instance ID.
2. Verify tenant and state.
3. Stop accepting additional logs via the binding's endpoint or token if required by policy.
4. Revoke the token, route, or subscription on the log receiver side.
5. Persist the `UNBOUND` or `REVOKED` state.
6. Return the result per the OSB contract.

If the log receiver uses a shared endpoint across multiple applications, unbind should delete only the route or credentials belonging to that binding. Do not delete the entire log destination if other bindings are still using it.

Define a post-unbind retention policy. Previously ingested logs may need to be retained for storage, audit, or compliance requirements. Unbind typically stops the new log stream; it does not necessarily delete already-stored log data.

## 14. Unbinding a volume mount

For volume mount, unbind typically revokes the attachment or consumer's access permissions. It does not necessarily delete the volume and the data inside it.

The workflow can include:

1. Look up the binding and volume attachment.
2. Verify the consumer is no longer using it or the platform has unmounted it per workflow.
3. Call the provider/driver to detach the volume or revoke access.
4. Confirm the attachment has been released.
5. Update the binding state.
6. Retain the volume if the service instance still exists and policy allows rebinding.

If a volume is shared across multiple applications, the broker must check other attachments before modifying or deleting the resource. Deprovisioning the service instance is the step that handles the underlying volume lifecycle according to the broker's policy.

Do not delete the volume immediately upon receiving `DELETE` binding if the volume may contain shared data or needs to remain available for another application to bind later.

## 15. Distinguishing unbind and deprovision

| Operation | Log drain | Volume mount |
|---|---|---|
| Bind | Create log-receiving endpoint/token or route | Create attachment or mount metadata |
| Unbind | Stop consumer's log stream and revoke permissions | Detach volume or revoke attachment |
| Deprovision | Remove log instance configuration, apply retention | Delete volume or release allocation per policy |
| Data after unbind | Stored logs may still be retained | Volume data typically remains if the volume is not deleted |

This boundary is critical. If the broker deletes the underlying resource during unbind, a service instance with multiple consumers can break when just one application stops using the service.

Deprovision must also handle remaining bindings according to platform and OSB API rules. The broker should have clear policies for active bindings, currently mounted volumes, or log receivers still ingesting data.

## 16. Cloud Foundry and the log drain capability

Cloud Foundry has a service binding mechanism for log drains. When a service is advertised with the `syslog_drain` capability and the binding response contains `syslog_drain_url`, Cloud Foundry can configure application log forwarding to that endpoint.

Items to verify during deployment:

- The service definition declares `requires` containing `syslog_drain`.
- The service has appropriate `bindable` settings.
- The broker returns a valid `syslog_drain_url` in the binding response.
- The URL is reachable from Cloud Foundry's log agent network.
- Protocol and TLS match the platform version and configuration.
- Unbind revokes the exact endpoint or token of the application.
- The log receiver can isolate tenants, apps, and bindings.

Not every service binding type in Cloud Foundry has identical semantics. Verify the actual Cloud Foundry version and operator configuration, especially when using log drains over private networks or TLS-required endpoints.

## 17. Cloud Foundry and volume services

Cloud Foundry supports volume service integration through a volume service broker and appropriate drivers. When a service advertises the `volume_mount` capability, the broker can return `volume_mounts` so the platform knows which driver and mount configuration to apply.

Conditions:

- The platform must enable and configure volume services support.
- The volume driver must be installed, registered, and reachable.
- The driver name in the response must match the driver recognized by the platform.
- The container directory must be a valid path within the application.
- Mode and device data must match the driver's contract.
- The storage provider must fulfill the attach/detach, persistence, and sharing capabilities described by the plan.

Merely having the broker return mount metadata does not mean the volume is successfully attached. Mounting is the responsibility of the platform and driver. If the driver is missing or malfunctioning, the application may fail to start or fail to access data.

## 18. Kubernetes: an integration layer is required for logs and volumes

Kubernetes provides primitives such as PersistentVolumeClaim, PersistentVolume, StorageClass, CSI drivers, Pod volumes, and logging systems. However, a standard Kubernetes cluster does not automatically consume OSB binding responses containing `syslog_drain_url` or `volume_mounts`.

To use an OSB broker with Kubernetes, an integration layer responsible for translation is required:

**For log drain:**

- A controller receives binding details from the broker.
- Creates or updates configuration for a logging agent, sidecar, or collector.
- Configures the corresponding syslog endpoint or sink.
- Protects tokens and TLS secrets.
- Revokes configuration on unbind.

**For volume mount:**

- A controller translates storage information into a PVC or appropriate resource.
- StorageClass/CSI driver provisions and attaches the volume.
- Pod spec references the volume and `mountPath`.
- The controller handles detach, retain, or delete according to the binding and instance lifecycle.

~~~mermaid
flowchart TD
    P[OSB client / Kubernetes controller] --> B[Service Broker]
    B --> R[Binding response]
    R --> C[Integration controller]
    C --> L[Logging agent configuration]
    C --> V[PVC / CSI / Pod volume]
    L --> A[Application logs]
    V --> A
~~~

Kubernetes has many logging and storage options. There is no single translation approach suitable for every cluster. The adapter must explicitly specify the driver, namespace, security context, access mode, storage class, logging backend, and data policies.

Do not place `volume_mounts` fields in the broker and assume Kubernetes will automatically create a PVC. A controller or operator is needed to read binding metadata and reconcile the corresponding Kubernetes resources.

## 19. Securing log drains and volume mounts

Logs can contain personal data, tokens, or business information. Volumes can hold long-lived application data. Specialized bindings therefore require explicit security policies.

For log drain:

- Use TLS when transmitting logs over untrusted networks.
- Issue per-binding endpoints or tokens when isolation is needed.
- Restrict log sender sources and ingestion rates.
- Avoid putting credentials into URLs or application logs.
- Enforce tenant-based access control and retention policies on log queries.
- Revoke the endpoint/token on unbind or when credentials are compromised.

For volume mount:

- Grant only the mount path and access permissions required.
- Use read-only when the application does not need to write.
- Verify filesystem permissions, UID/GID, and security context.
- Never let multiple tenants accidentally mount the same volume.
- Encrypt data at rest when required.
- Control snapshots, backups, retention, and data deletion.
- Revoke attachments on unbind and verify the volume is no longer in use before deletion.

Information returned in the binding response may be stored in the platform or forwarded to the runtime. Therefore, return only required fields and avoid exposing provider administrative details.

## 20. Idempotency and binding error handling

The platform may retry bind or unbind on timeout. The broker must handle retries safely.

For bind:

- Same binding ID and same instance should return the already-created binding or continue the current operation.
- Do not create duplicate log endpoints or volume attachments on retry.
- If the binding ID already exists but the request belongs to a different instance or tenant, reject the conflict.
- Persist the provider binding ID or resource reference before returning the response.

For unbind:

- If the binding has already been revoked, retries must not accidentally delete other resources.
- If provider detach or revoke times out, inspect status before retrying.
- If the endpoint or volume was already deleted externally, complete internal state per idempotency policy.
- Do not release the underlying volume when only one binding is unbound if other consumers are still using it.

Possible errors:

| Symptom | Possible cause | Resolution |
|---|---|---|
| Platform does not configure log drain | Missing `requires` `syslog_drain` or missing `syslog_drain_url` | Check catalog and binding response |
| Log agent cannot reach endpoint | Incorrect DNS, firewall, TLS, or route | Verify connectivity from platform to receiver |
| Logs from multiple apps are mixed | Shared endpoint without binding or tenant identifier | Separate endpoints/tokens or attach verified metadata |
| Volume fails to mount | Driver not installed or wrong driver name | Verify driver against platform |
| Container does not see mount path | Mismatch between `container_dir` and Pod `mountPath` | Check binding response and runtime config |
| Application cannot write files | Wrong mode, filesystem permissions, or UID/GID | Check actual permissions on volume |
| Unbind causes data loss | Deleting underlying volume simultaneously with detach | Separate attachment lifecycle from volume lifecycle |
| Bind retry creates multiple attachments | Binding state not saved or non-idempotent | Use binding ID as key and reconcile with provider |
| Kubernetes does not create PVC from `volume_mounts` | Missing OSB integration controller | Build a controller translating metadata to PVC/CSI |
| Unbind does not stop logs | Receiver token/route not revoked | Revoke binding-specific configuration |

## 21. Example designing two separate services

A single broker can provide two independent services: `central-log-drain` and `shared-volume`. Both support bindings, yet use different capabilities and responses.

### 21.1. Log drain service

Catalog:

~~~json
{
  "id": "central-log-service-id",
  "name": "central-log-drain",
  "description": "Log service",
  "bindable": true,
  "requires": ["syslog_drain"],
  "plans": [
    {
      "id": "log-standard-plan-id",
      "name": "standard",
      "description": "30-day retention"
    }
  ]
}
~~~

Binding response:

~~~json
{
  "syslog_drain_url": "syslog-tls://logs.example.net:6514"
}
~~~

The broker stores binding ID, tenant, app reference, and log endpoint/token reference. On unbind, the broker revokes the binding's route or token.

### 21.2. Volume mount service

Catalog:

~~~json
{
  "id": "shared-volume-service-id",
  "name": "shared-volume",
  "description": "Volume service",
  "bindable": true,
  "requires": ["volume_mount"],
  "plans": [
    {
      "id": "volume-10g-plan-id",
      "name": "10g",
      "description": "10 GiB volume"
    }
  ]
}
~~~

Binding response:

~~~json
{
  "volume_mounts": [
    {
      "driver": "nfs",
      "container_dir": "/var/app/uploads",
      "mode": "rw",
      "device_type": "shared",
      "device": {
        "volume_id": "volume-789"
      }
    }
  ]
}
~~~

The broker stores the binding and attachment reference. On unbind, the broker detaches the attachment per contract. Only on deprovision does the broker apply the policy to delete or retain the underlying volume.

The two services can share a database for storing mappings, but provider adapters and lifecycle policies should remain separate because log destinations and volumes have different semantics.

## 22. Pre-advertisement capability checklist

- [ ] Service definition has appropriate `bindable` setting.
- [ ] `requires` declares only capabilities actually supported by the target platform.
- [ ] Log drain returns `syslog_drain_url` conforming to the response contract.
- [ ] Volume service returns `volume_mounts` with appropriate `driver`, `container_dir`, `mode`, `device_type`, and `device`.
- [ ] Verified that the log receiver URL is reachable from the platform.
- [ ] Verified that the volume driver is present and operational on the platform.
- [ ] Binding ID is durably persisted and linked to the right service instance/tenant.
- [ ] Consumer/app context is verified before creating a binding.
- [ ] Log endpoints and volume attachments are isolated per binding when needed.
- [ ] Unbind revokes the exact link without accidentally deleting underlying resources.
- [ ] Deprovision has clear retention and data-handling policies.
- [ ] Retries of bind/unbind do not create duplicate endpoints or attachments.
- [ ] Secrets and credentials are not leaked in URLs, unnecessary responses, or logs.
- [ ] Tested on the exact Cloud Foundry version or Kubernetes integration layer.
- [ ] Tested how the broker responds when the platform does not support a capability.

Log drain and volume mount extend the OSB API binding model so platforms can integrate services into an application's log stream or filesystem. The broker advertises capabilities in the catalog, creates bindings, and returns the right metadata; the platform along with drivers or integration controllers performs the runtime configuration. Implementations must stay aligned with platform capabilities, separate binding lifecycles from underlying resources, and ensure security, idempotency, and proper unbind handling.
