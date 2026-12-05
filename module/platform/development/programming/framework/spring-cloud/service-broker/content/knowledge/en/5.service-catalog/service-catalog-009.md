# Declaring requires and special service capabilities

## Objectives and context

In the Open Service Broker API (OSB API), the catalog describes the services a broker provides to a platform. Beyond name, description, service plans, and binding capability, a service definition can declare the `requires` field to inform the platform which special integration capabilities the service needs.

This field matters when a service requires the platform to support functionality beyond ordinary resource provisioning. For example, a log collection service may need to receive syslog streams from applications; a routing service may need to receive forwarded HTTP traffic; a storage service may need volumes mounted into application runtime environments.

This lesson focuses on understanding and declaring `requires` in the catalog of the Spring Cloud Service Broker module. You will distinguish this field from other service definition capabilities, learn the three common OSB values, model them in Spring Cloud Open Service Broker, and validate the catalog before integrating with Cloud Foundry or another OSB-supporting platform.

After this lesson, you will be able to:

- Explain the purpose of `requires` and how platforms use that information.
- Distinguish `syslog_drain`, `route_forwarding`, and `volume_mount`.
- Declare appropriate requirements on ServiceDefinition.
- Distinguish special integration requirements from `bindable`, `plan_updateable`, and other capability flags.
- Verify consistency among the catalog, binding flows, and actual platform capabilities.

## 1. The requires field in the OSB API

A service definition describes a service offering provided by the broker. In the response from the `GET /v2/catalog` endpoint, each service can include a `requires` field as an array of strings. Each element indicates a special capability that the service requires the platform to support.

Condensed example:

~~~json
{
  "services": [
    {
      "id": "service-log-001",
      "name": "application-log-sink",
      "description": "Service receiving logs from applications",
      "bindable": true,
      "requires": [
        "syslog_drain"
      ],
      "plans": [
        {
          "id": "plan-standard-001",
          "name": "standard",
          "description": "Standard log collection plan"
        }
      ]
    }
  ]
}
~~~

In the example, the broker publishes a log ingestion service and declares that the service requires the platform's syslog drain capability. The platform reads this information when processing the catalog and can decide whether the service can be offered in the current environment or whether appropriate support workflows, permissions, or warnings apply.

`requires` is descriptive integration requirement metadata at the service definition level. It does not implement the feature for the platform, does not grant permissions on the user's behalf, and does not replace binding logic in the broker. The broker must implement the corresponding behavior in the relevant endpoints and responses.

### 1.1. Three common OSB values

Standard values commonly used for `requires` include:

| Value | Meaning | Service examples |
|---|---|---|
| `syslog_drain` | The platform supports forwarding application logs to the service | Log sink, log analytics |
| `route_forwarding` | The platform supports forwarding route traffic through the service | API gateway, reverse proxy, web application firewall |
| `volume_mount` | The platform supports mounting volumes provided by the service into the application runtime | Shared file storage, persistent volume service |

These values carry protocol-level semantics. Never invent arbitrary strings like `custom_network` or `special_storage`, place them in `requires`, and expect every platform to understand them. If you need to publish vendor-specific information, use the appropriate metadata mechanism and document a separate extension contract; do not turn metadata into an assumed standard `requires` value.

### 1.2. requires is not a library dependency list

The field name can cause newcomers to confuse `requires` with Spring application dependencies or Maven/Gradle dependencies. These two concepts are distinct:

- Application dependencies describe libraries or modules needed to build and run the broker.
- `requires` describes platform capabilities that a published service needs to use.

For instance, adding Spring Security to the build does not make a service require `syslog_drain`. Conversely, declaring `syslog_drain` in the catalog does not automatically install a logging agent or configure forwarding for the platform.

## 2. Understanding each special capability

### 2.1. syslog_drain

A service declaring `syslog_drain` requires the platform to be capable of forwarding application logs to a destination supplied by the service. This pattern is common when a broker provides log aggregation, log analytics, security monitoring, or centralized log storage.

High-level flow:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Platform as Platform
    participant Broker as Service Broker
    participant Log as Log Service

    Platform->>Broker: GET /v2/catalog
    Broker-->>Platform: Service requires syslog_drain
    Platform->>Broker: PUT service binding
    Broker-->>Platform: syslog_drain_url
    Platform->>App: Configure log drain from binding
    App->>Platform: Write logs
    Platform->>Log: Forward syslog
~~~

During binding, the broker must return the log destination details per the response contract supported by the OSB API and platform, typically the `syslog_drain_url` field. The platform uses that value to establish the log forwarding stream. The broker or backend service must be able to receive, authenticate, and process log data.

Illustrative bind response example:

~~~json
{
  "syslog_drain_url": "syslog-tls://logs.example.internal:6514"
}
~~~

This is a condensed response to illustrate the field; real responses may also include `credentials` or other fields per the contract. The log ingestion endpoint must be protected, have credential rotation policies if tokens are used, enforce rate limits, and avoid writing sensitive data into the broker's own logs.

Several architectural questions must be answered:

- Which platform will forward logs and does it support syslog drains?
- Which log protocol and format are accepted?
- Does the endpoint require TLS or dedicated authentication?
- On unbind, does the platform stop forwarding logs?
- How does the broker behave when the log endpoint is temporarily unavailable?
- Are there storage capacity, throughput, and log retention limits per plan?

Do not declare `syslog_drain` merely because a service records internal logs. This requirement concerns integrating the platform's application log stream with the bound service.

### 2.2. route_forwarding

A service declaring `route_forwarding` requires the platform to support forwarding a route's traffic through the service. This pattern is commonly used for route services, API gateways, reverse proxies, or web application firewalls.

For example, an organization wants every request to `api.example.com` to pass through a policy inspection service before reaching the application. The platform must be able to bind a route to the service and forward traffic using the route service mechanism supported by the platform.

High-level flow:

~~~mermaid
flowchart LR
    Client[HTTP Client] --> Route[Platform Route]
    Route --> Service[Route Service]
    Service --> Policy[Policy check]
    Policy --> App[Target Application]
    Service -. Configuration from binding .-> Broker[Service Broker]
~~~

When binding, the broker can return the route service URL in the `route_service_url` field, if supported by the protocol and integrated platform. The platform uses this URL to configure the traffic path.

Illustrative bind response example:

~~~json
{
  "route_service_url": "https://route-proxy.example.internal"
}
~~~

The URL in the response must point to the endpoint actually handling traffic and must be secured with appropriate authentication mechanisms. The broker must determine how the service handles expected traffic volume, timeouts, health checks, TLS, header forwarding, and upstream failures.

Before advertising `route_forwarding`, confirm that the platform supports route services or an equivalent mechanism. Merely having a reverse proxy in the backend does not mean the platform knows how to route traffic through that proxy.

### 2.3. volume_mount

A service declaring `volume_mount` requires the platform to support mounting volumes supplied by the service into the application runtime environment. A typical use case is a file storage or persistent storage service managed by the broker.

General flow:

1. The platform reads the catalog and recognizes that the service requires volume mounts.
2. A user creates a service instance under a plan.
3. An application requests binding to the instance.
4. The broker prepares the volume or volume reference details and returns mount descriptors per the contract.
5. The platform verifies driver support and mount configuration, then attaches the volume to the workload.
6. On unbind, the platform unmounts according to the lifecycle and the broker revokes binding permissions or references.

The binding response may contain a `volume_mounts` array. Each element describes the driver, target directory, mode, device type, and device configuration. Conceptual example:

~~~json
{
  "volume_mounts": [
    {
      "driver_type": "example.csi.driver",
      "container_dir": "/var/lib/app-data",
      "mode": "rw",
      "device_type": "shared",
      "device": {
        "volume_id": "volume-123"
      }
    }
  ]
}
~~~

This example illustrates data structure and does not replace the schema of the OSB API version in use. The `driver_type` value and `device` contents must match the specific driver, platform, and backend.

Design issues to address:

- Is the volume dedicated to a single instance or shared across multiple consumers?
- Can multiple workloads mount simultaneously?
- How are read-only versus read-write modes enforced?
- Who creates, deletes, and rotates access credentials?
- When the instance is deprovisioned, is data deleted immediately or subject to retention?
- Does the platform support the driver and volume mounts for the running workload type?

Do not declare `volume_mount` if the broker only returns a hostname and credentials for a file API. Use volume mounts when the platform must perform the mount operation into the application runtime environment.

## 3. Declaring requires in Spring Cloud Service Broker

Spring Cloud Open Service Broker represents the catalog with models such as `Catalog`, `ServiceDefinition`, and `Plan`. The broker implements `CatalogService` to provide the catalog. The `requires` field belongs on the service definition, so it must be declared at this exact level.

Example of a service requiring syslog drain and route forwarding:

~~~java
package com.example.broker.catalog;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;
import org.springframework.cloud.servicebroker.service.CatalogService;

import reactor.core.publisher.Mono;

@Service
public class ExtendedCatalogService implements CatalogService {

    private final Catalog catalog;

    public ExtendedCatalogService() {
        Plan standardPlan = Plan.builder()
                .id("plan-edge-standard")
                .name("standard")
                .description("Standard plan for routing and logging")
                .build();

        ServiceDefinition edgeService = ServiceDefinition.builder()
                .id("service-edge-observability")
                .name("edge-observability")
                .description("Service for receiving logs and handling traffic")
                .bindable(true)
                .requires(List.of("syslog_drain", "route_forwarding"))
                .plans(List.of(standardPlan))
                .build();

        this.catalog = Catalog.builder()
                .serviceDefinitions(List.of(edgeService))
                .build();
    }

    @Override
    public Mono<Catalog> getCatalog() {
        return Mono.just(catalog);
    }
}
~~~

Package names, method signatures, and collection types must match the Spring Cloud Open Service Broker version used by your application. The snippet illustrates setting `requires` on ServiceDefinition; if your library version has API changes, use the exact models and builders locked in your dependency management.

You can declare another service requiring volume mounts:

~~~java
ServiceDefinition storageService = ServiceDefinition.builder()
        .id("service-shared-storage")
        .name("shared-storage")
        .description("File storage service mounted into workloads")
        .bindable(true)
        .requires(List.of("volume_mount"))
        .plans(List.of(storagePlan))
        .build();
~~~

Avoid putting all three values into every service just for illustration. Declare only the capabilities genuinely required by that product. An ordinary database service may only need provisioning and credential binding, without requiring syslog drain, route forwarding, or volume mounts.

### 3.1. Choosing requires per service

A catalog with multiple service definitions can declare different requirements:

~~~java
ServiceDefinition logService = ServiceDefinition.builder()
        .id("service-log-sink")
        .name("log-sink")
        .description("Service receiving logs from applications")
        .bindable(true)
        .requires(List.of("syslog_drain"))
        .plans(List.of(logPlan))
        .build();

ServiceDefinition routeService = ServiceDefinition.builder()
        .id("service-route-proxy")
        .name("route-proxy")
        .description("Service handling traffic on routes")
        .bindable(true)
        .requires(List.of("route_forwarding"))
        .plans(List.of(routePlan))
        .build();

ServiceDefinition fileService = ServiceDefinition.builder()
        .id("service-volume-storage")
        .name("volume-storage")
        .description("Service providing volumes for workloads")
        .bindable(true)
        .requires(List.of("volume_mount"))
        .plans(List.of(storagePlan))
        .build();
~~~

The variables `logPlan`, `routePlan`, and `storagePlan` are previously created Plan objects. In real applications, service definitions may be initialized from configuration or a controlled catalog source. Either way, IDs and `requires` lists must remain stable across broker restarts.

### 3.2. Do not mix capabilities across services

Suppose a broker provides three services:

| Service | requires | Reason |
|---|---|---|
| Log Sink | `syslog_drain` | The platform forwards application logs to the service |
| Route Proxy | `route_forwarding` | The platform forwards route traffic through the service |
| Shared Storage | `volume_mount` | The platform mounts volumes into workloads |

If Log Sink's service definition also declares `volume_mount` even though the product does not provide volumes, the platform may misinterpret the integration requirements. The catalog must therefore reflect each product's specific characteristics, rather than aggregating every feature the broker happens to support somewhere.

## 4. Distinguishing requires from other capability fields

A service definition has several fields describing behavior. They are related but do not replace one another.

| Field | Question answered | Example |
|---|---|---|
| `requires` | Which special integrations must the platform support? | `syslog_drain` |
| `bindable` | Does the service support creating bindings? | `true` |
| `plan_updateable` | Does the broker support changing plans for an instance? | `true` or `false` |
| `instances_retrievable` | Does the broker support retrieving instance info per the OSB capability? | `true` or `false` |
| `bindings_retrievable` | Does the broker support retrieving binding info per the OSB capability? | `true` or `false` |
| `allow_context_updates` | Does the broker accept updating instance context per the OSB capability? | `true` or `false` |
| `metadata` | Is there additional info for UI display or integration? | Icon, display name, or custom info |

For example, `bindable=true` states that the service supports binding. If the service also needs the platform to forward logs, `requires` can include `syslog_drain`. The two fields express two different aspects: binding support and special integration requirements.

Similarly, `plan_updateable=true` does not mean the service requires route forwarding. A service can allow plan upgrades without using any special feature in `requires`.

`metadata` is also not a substitute for `requires`. Metadata usually serves display details or custom extensions. If a capability has a standard name in the OSB API, use the proper standard field so the platform can recognize it.

## 5. Relationship between requires and binding responses

The catalog advertises capabilities the service needs; the binding response supplies the data for the platform to carry out the concrete integration. The two sides must be consistent.

| requires | Related binding field | Platform responsibility |
|---|---|---|
| `syslog_drain` | `syslog_drain_url` | Configure log forwarding to the endpoint |
| `route_forwarding` | `route_service_url` | Bind the route to the route service |
| `volume_mount` | `volume_mounts` | Prepare and mount the volume via supported drivers |

The response fields listed above are specialized top-level elements of the OSB binding response. They are not arbitrary strings tucked inside `credentials`. The platform must receive the exact field placement and structure expected by the API version.

For example, with a log sink service, the broker cannot declare `requires=["syslog_drain"]`, return a `logUrl` property inside credentials, and expect the platform to understand it automatically. The broker must return the specialized field according to the protocol supported by the platform.

Conversely, returning `syslog_drain_url` alone is insufficient if the platform does not know the service requires syslog draining. The catalog and binding response must together describe one consistent integration flow.

## 6. Checking platform compatibility

The OSB API establishes a shared contract between broker and platform, but that does not mean every platform implements every special capability. Before adding a value to `requires`, verify that the target platform supports that value for the version and workload type in use.

A verification workflow can include:

1. Identify the platform and version the broker will integrate with.
2. Check platform documentation regarding syslog drain, route services, or volume mounts.
3. Determine what additional permissions the platform requires from users or administrators.
4. Verify the bind flow and response fields accepted by the platform.
5. Test behavior when the platform does not support the requested feature.
6. Test the bind/unbind or mount/unmount lifecycle in an integration environment.
7. Publish the service only in environments capable of satisfying its requirements.

If the broker is used with multiple platforms, the catalog may need to be configured per environment. Avoid publishing a service with `requires` that a specific platform cannot fulfill. Per-platform catalog management must keep service IDs and plan IDs stable within the scope where platforms have already stored instances.

### 6.1. Cloud Foundry compatibility

Cloud Foundry provides service broker and service binding integration models for capabilities such as syslog drain, route services, and volume services. However, availability depends on the Cloud Foundry version, operator configuration, and concrete service implementation.

For example:

- With `syslog_drain`, verify the platform can configure log drains from applications to the endpoint returned by the broker.
- With `route_forwarding`, confirm route services and route binding mechanisms are enabled and permitted by administrators.
- With `volume_mount`, verify the platform supports volume services, the driver, and the required mount type.

The broker should not assume a capability is available just because the platform registered the broker successfully. Registering the broker and reading the catalog are separate steps from the platform executing a specialized feature.

### 6.2. Kubernetes compatibility

Kubernetes provides primitives such as Secrets, PersistentVolumes, PersistentVolumeClaims, CSI drivers, Ingress, and Gateway API. However, those primitives do not automatically turn a Kubernetes cluster into an OSB platform supporting all three `requires` values.

If integrating the broker with Kubernetes through a custom controller or adapter, the development team must define explicit mappings:

- `syslog_drain`: which controller or logging agent receives the endpoint configuration and forwards logs?
- `route_forwarding`: which Ingress/Gateway/controller can forward traffic through the service?
- `volume_mount`: which CSI driver or volume mechanism satisfies the mount structure returned by the broker?

This mapping is a custom integration between the controller and broker. Never claim Kubernetes supports an OSB requirement solely because the cluster happens to have a similarly named resource.

## 7. Handling platforms that do not support requires

If a service requires a capability the platform lacks, the platform may disallow users from selecting or binding that service. Exact behavior depends on the platform; the broker should rely on the integration contract rather than assuming every platform will ignore unrecognized fields.

Several approaches to handle this:

- Omit the service from the catalog served to incompatible platforms.
- Use per-environment catalog configuration if the same broker serves multiple platforms.
- Offer a service variant without the special capability if the backend can reasonably support it.
- Document the requirement in the service description and platform onboarding guides.
- Check capabilities before registering or deploying the broker into a shared environment.

Do not omit the `requires` field just to get a platform to accept the catalog if the backend genuinely requires that capability. Doing so lets users create instances but prevents them from completing bindings or workload integrations.

## 8. Testing the catalog and capabilities

Tests must verify that the catalog returns the exact configured values, not merely that the endpoint returns HTTP 200.

### 8.1. JSON verification

After calling `GET /v2/catalog`, verify:

- Service IDs and plan IDs are stable.
- `requires` contains the exact necessary values.
- There are no invented or misspelled `requires` values.
- `bindable` reflects true binding capability.
- Service definitions are not mistakenly assigned requirements belonging to another service.
- The catalog does not return credentials or secret data.

Example response with two services having different requirements:

~~~json
{
  "services": [
    {
      "id": "service-log-sink",
      "name": "log-sink",
      "bindable": true,
      "requires": ["syslog_drain"],
      "plans": [
        {
          "id": "plan-log-standard",
          "name": "standard",
          "description": "Log standard"
        }
      ]
    },
    {
      "id": "service-volume-storage",
      "name": "volume-storage",
      "bindable": true,
      "requires": ["volume_mount"],
      "plans": [
        {
          "id": "plan-volume-shared",
          "name": "shared",
          "description": "Shared volume"
        }
      ]
    }
  ]
}
~~~

### 8.2. Unit tests for CatalogService

You can write unit tests to verify the service definition contains the expected requirements:

~~~java
@Test
void catalogContainsExpectedServiceRequirements() {
    ExtendedCatalogService catalogService = new ExtendedCatalogService();

    Catalog catalog = catalogService.getCatalog().block();

    assertThat(catalog).isNotNull();

    ServiceDefinition service = catalog.getServiceDefinitions().stream()
            .filter(item -> item.getId().equals("service-edge-observability"))
            .findFirst()
            .orElseThrow();

    assertThat(service.getRequires())
            .containsExactly("syslog_drain", "route_forwarding");
}
~~~

This test snippet illustrates verifying catalog contents. Getter names and return types must match the Spring Cloud Open Service Broker version used in your project. If `requires` is represented by an unordered collection, verify membership or set equality rather than relying on element ordering.

### 8.3. Integration testing with the platform

Unit tests only verify that the broker constructs the catalog correctly. They do not prove that the platform can execute syslog draining, route forwarding, or volume mounting.

Integration tests must verify the actual flow in the target platform:

- Register the broker and read the catalog.
- Select a service and plan.
- Create an instance if the service supports provisioning.
- Bind to receive the specialized response field.
- Confirm the platform has configured the feature.
- Send real data or traffic through the integration.
- Unbind and confirm permissions, routes, or volumes are revoked per policy.

For volume mounts, also verify file permissions, read/write mode, and behavior when workloads are recreated. For route forwarding, verify actual requests traverse the service. For syslog drains, confirm logs arrive at the backend and can be traced to the sender.

## 9. Common declaration mistakes

- **Using non-standard values:** platforms cannot understand invented strings in `requires`.
- **Placing requires at the plan level:** requirements are declared on the service definition; do not confuse them with plan-specific parameters or metadata.
- **Declaring without implementing:** the catalog states syslog drain is required, yet binding fails to return the corresponding endpoint.
- **Confusing requires with bindable:** one field describes a platform requirement, while the other describes binding support.
- **Publishing a service on an unsupported platform:** users see the service but cannot complete integration.
- **Using credentials instead of specialized response fields:** the platform cannot interpret binding data per the OSB API.
- **Returning unusable URLs or volumes:** the platform configures the integration, yet workloads cannot connect or mount.
- **Failing to revoke on unbind:** permissions, routes, or volume references may linger after consumers stop using them.
- **Changing requires arbitrarily:** service integration behavior changes without managing compatibility for the platform and existing instances.

## 10. Decision workflow before publishing requires

Before placing a service definition into the catalog, answer these questions:

| Question | What to confirm |
|---|---|
| Which special capability does the service genuinely need? | Concrete use case exists for syslog drain, route forwarding, or volume mount |
| Does the target platform support it? | Required version, configuration, and permissions have been verified |
| Is the binding response structured properly? | Returns the exact specialized field and valid data |
| Can the backend execute it? | Endpoint, route, or volume actually works |
| Is the lifecycle complete? | Bind, unbind, and deprovision are handled consistently |
| Have integration tests been run? | Tested against the real platform or a compatible environment |

If you cannot answer the questions above yet, do not advertise the requirement as ready for use. You can keep the service unpublished in internal catalog configuration until it is complete.

## Conclusion

The `requires` field in the OSB API allows a service definition to declare special capabilities the platform must support to integrate with the service. The three common values are `syslog_drain`, `route_forwarding`, and `volume_mount`, corresponding to log forwarding, route traffic forwarding, and mounting volumes into workloads.

In Spring Cloud Service Broker, declare these requirements on ServiceDefinition so they appear in `GET /v2/catalog`. The catalog is only meaningful when it aligns with binding responses, the backend, and actual platform capabilities. Therefore, choose requirements based on use cases, verify Cloud Foundry or Kubernetes adapter compatibility, test the integration flow, and keep service IDs, plan IDs, and capabilities stable across the service lifecycle.
