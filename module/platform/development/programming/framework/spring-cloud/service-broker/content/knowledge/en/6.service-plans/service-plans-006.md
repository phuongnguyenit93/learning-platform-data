# Storage, Quantity, and Resource Limits per Plan

A service plan describes a service tier that users can select when requesting resource provisioning. In a Spring Cloud service broker compliant with the Open Service Broker API (OSB API), each plan must be bound to a specific resource configuration and an enforceable quota policy. For example, a `small` plan may limit a database to 500 millicores of CPU, 512 MiB of memory, 10 GiB of storage, and 30 concurrent connections; a `production` plan can offer higher limits.

Managing limits per plan helps the broker control costs, prevent one tenant from exhausting provider capacity, and ensure users receive the exact service tier they selected. However, writing numbers into the catalog is not enough to enforce actual resource limits. The broker must validate requests, reserve quota, pass configurations to the backing service or underlying infrastructure, track provisioning status, and release quota when resources are reclaimed.

This lesson explains how to classify quotas, design per-plan limits, declare configurations in Spring Boot, check and enforce quotas in the provisioning flow, and handle concurrency, asynchronous processing, plan updates, and deprovisioning.

## 1. Why Does Each Service Plan Need Resource Limits?

A service can offer multiple plans to meet different needs. If every plan granted unlimited resources, the broker could neither predict costs nor guarantee service capacity across tenants.

For example, a broker provides PostgreSQL for multiple development teams:

| Plan | Max CPU per Instance | Max RAM per Instance | Max Storage | Max Connections |
|---|---:|---:|---:|---:|
| small | 500m | 512 MiB | 10 GiB | 30 |
| standard | 1,000m | 2,048 MiB | 50 GiB | 100 |
| production | 2,000m | 8,192 MiB | 200 GiB | 300 |

These levels are design examples. The broker must translate them into configurations matching the actual provider, because a CPU limit in Kubernetes, a vCPU on a virtual machine, and a CPU unit in a managed database service do not necessarily share the exact same semantics.

Per-plan resource limits serve several goals:

- Ensure each instance consumes at most the resources allowed by its plan.
- Cap the number of instances a tenant or the entire broker can create.
- Control total resources already used or reserved by a tenant.
- Differentiate trial tiers, standard tiers, and production tiers.
- Forecast infrastructure capacity, costs, and fulfillment capability before accepting new requests.
- Prevent passing overly large provision parameters to bypass plan limits.

A plan is a product option. A quota is the policy the broker uses to enforce that option. The two concepts are closely related but not identical: the catalog describes plans; the quota management system controls resource allocation and usage.

## 2. Distinguishing Types of Limits

When designing quotas, clearly define the scope at which each limit applies. A figure like 10 GiB could be the maximum storage of one database, the total storage a tenant is allowed to use, or the remaining capacity of the entire cluster. Without explicit scoping, quota checks easily go wrong.

### 2.1. Per-Service-Instance Limits

This is the maximum amount a single instance is allowed to consume. For example:

- CPU: up to 500 millicores.
- Memory: up to 512 MiB.
- Storage: up to 10 GiB.
- Concurrent connections: up to 30.
- Replica count: up to 1.
- Number of databases or schemas: capped per dedicated policy.

This limit is usually mapped to the backing service's configuration. On Kubernetes, CPU and memory can be translated into Pod or workload resource requests/limits. With managed PostgreSQL, the broker can select the instance class, storage size, and connection limits via the provider's API.

### 2.2. Per-Tenant Instance Count Limits

This quota determines the maximum number of service instances of a plan or service that a tenant may create.

Examples:

- Each tenant may create at most 5 PostgreSQL small instances.
- Each tenant may create at most 2 PostgreSQL production instances.
- One tenant may create at most 10 instances across all plans of the PostgreSQL service.

Choose an explicit scope: by tenant + service + plan, by tenant + service, or by tenant across the entire broker. If each plan has a separate quota, users could create a large total count by spreading instances across multiple plans. To bound the aggregate, add a service-level or tenant-level quota.

### 2.3. Per-Tenant Total Resource Limits

A tenant can create multiple instances. Therefore, limiting only the instance count is insufficient. For example, a tenant might create 5 small databases, yet their combined storage could still exceed budget if each instance is configured near its maximum.

Aggregate limits can be set such as:

| Scope | Example Quota |
|---|---|
| Total CPU allocated to tenant | 4,000 millicores |
| Total RAM allocated to tenant | 8,192 MiB |
| Total storage allocated to tenant | 100 GiB |
| Total PostgreSQL instances | 10 |
| Total projected connections | 500 |

Aggregate quotas must account for allocated or reserved resources, not just instantaneous utilization. If you only measure CPU currently in use at a given moment, multiple tenants could concurrently create resources that exceed planned capacity even when current usage is low.

### 2.4. Global Broker or Provider Limits

The broker also needs to limit the total resources that can be created system-wide. For example, a provider may allow the broker to create at most 100 small databases in a cloud account, or a cluster may have only 500 GiB of allocatable storage left.

This limit is usually managed at the broker, cloud account, cluster, region, or resource pool level. It differs from tenant quotas: even if a tenant has remaining personal quota, the broker must reject or queue requests when global capacity is exhausted.

### 2.5. Soft Limits and Hard Limits

| Type | Behavior | Example |
|---|---|---|
| Hard limit | Disallows exceeding the threshold | Refuse database creation if tenant reached 5 instances |
| Soft limit | Alerts when approaching or temporarily exceeding threshold | Send alert when storage reaches 80% |
| Burst limit | Permits short-term spikes within defined bounds | Allow CPU burst within infrastructure headroom |
| Rate limit | Bounds request submission rate | Maximum 10 provisions per minute |

Resource quotas and rate limits solve different problems. A tenant might still have quota available while sending hundreds of requests in a few seconds; rate limiting protects the broker and provider from traffic spikes.

## 3. Choosing Consistent Measurement Units

One of the most common sources of bugs is inconsistent units. Configuration specifies 10 GB while the provider API interprets it as 10 GiB; the quota system sums bytes while reports display decimal gigabytes.

Standard units should be established for each resource type:

| Resource | Recommended Unit in Configuration | Example |
|---|---|---|
| CPU | millicore or vCPU | 500m or 2 vCPU |
| Memory | MiB or bytes | 512 MiB |
| Storage | GiB or bytes | 10 GiB |
| Connections | integer | 30 connections |
| Replicas | integer | 2 replicas |
| Requests per second | request/second | 100 RPS |
| Bandwidth | MiB/s or Mbps | 50 Mbps |

CPU millicores are convenient when mapping to Kubernetes: 1,000 millicores equals 1 CPU core in Kubernetes notation. For storage and memory, distinguish GB/GiB and MB/MiB. One GiB equals 1,024 MiB; one decimal GB equals 1,000 MB.

Avoid unitless floating-point numbers for critical resources. For instance, storing storage as integer GiB or bytes makes comparing and summing quotas more accurate. When translating to a provider API, the adapter is responsible for converting units according to that API's contract.

Also distinguish between resource request, resource limit, and consumed quota:

- Request is the resource amount requested or used by the scheduler for placement.
- Limit is the maximum threshold a workload is allowed to consume under the platform's enforcement mechanism.
- Quota is the aggregate or allocation cap applied to a tenant, plan, or broker.

These three concepts are not interchangeable. For example, Kubernetes `ResourceQuota` bounds total resources in a namespace, whereas a container resource limit applies to an individual container.

## 4. Designing a Quota Matrix for Plans

Before writing configuration, build a table showing how many resources each plan grants and at what scope quotas apply.

Example for a PostgreSQL service:

| Attribute | small | standard | production |
|---|---:|---:|---:|
| CPU per instance | 500m | 1,000m | 2,000m |
| Memory per instance | 512 MiB | 2,048 MiB | 8,192 MiB |
| Storage per instance | 10 GiB | 50 GiB | 200 GiB |
| Max connections | 30 | 100 | 300 |
| Max replicas | 1 | 1 | 2 |
| Max instances per tenant | 5 | 3 | 2 |
| Max instances broker-wide | 100 | 60 | 20 |
| Max total storage per tenant | 50 GiB | 150 GiB | 400 GiB |

When reading the table, clarify whether quotas share a scope or are independent. For example, the per-plan total storage quota in the table may be tracked separately per plan group. If a tenant uses both `small` and `production` simultaneously, add a service-level or tenant-level aggregate quota to control total storage.

Not every plan needs every resource dimension. For a cache service, memory and connection limits may matter more than storage. For object storage, capacity and object counts matter more than CPU. Select dimensions meaningful to the backing service that can actually be enforced.

## 5. Declaring Limits in YAML

Quotas can be managed under a dedicated application configuration namespace, such as `broker.plan-limits`. This is an internal structure chosen by the project to manage policies; the OSB API does not mandate these exact key names.

Example `application.yml`:

~~~yaml
broker:
  plan-limits:
    - service-id: postgres-service-id
      plan-id: postgres-small-plan-id
      max-instances-per-tenant: 5
      max-instances-global: 100
      max-total-storage-gib-per-tenant: 50
      resources:
        cpu-millis: 500
        memory-mib: 512
        storage-gib: 10
        max-connections: 30
        max-replicas: 1

    - service-id: postgres-service-id
      plan-id: postgres-standard-plan-id
      max-instances-per-tenant: 3
      max-instances-global: 60
      max-total-storage-gib-per-tenant: 150
      resources:
        cpu-millis: 1000
        memory-mib: 2048
        storage-gib: 50
        max-connections: 100
        max-replicas: 1

    - service-id: postgres-service-id
      plan-id: postgres-production-plan-id
      max-instances-per-tenant: 2
      max-instances-global: 20
      max-total-storage-gib-per-tenant: 400
      resources:
        cpu-millis: 2000
        memory-mib: 8192
        storage-gib: 200
        max-connections: 300
        max-replicas: 2
~~~

Each item maps a `service-id` and `plan-id` pair. This pair is the key the broker uses to look up the quota policy when receiving a provision or update request. The IDs in the example are illustrative; in a real system, use the exact IDs published by the catalog.

The structure above has two data groups:

- Count and aggregate capacity quotas: limits on instance counts and cumulative storage per tenant or across the broker.
- Resource profile: per-instance resource limits such as CPU, memory, storage, connections, and replicas.

The resource profile can be extended by backing service type. For example, Redis can add `max-memory-policy`; RabbitMQ can add `max-queues` or `max-connections`; object storage can add `max-objects` and `max-object-size`. Avoid adding a generic field to all plans if it is meaningless or unenforceable for some services.

## 6. Declaring the Same Configuration in `application.properties`

Spring Boot supports binding nested lists from `application.properties` using element indices.

Example configuration for the `small` plan:

~~~properties
broker.plan-limits[0].service-id=postgres-service-id
broker.plan-limits[0].plan-id=postgres-small-plan-id
broker.plan-limits[0].max-instances-per-tenant=5
broker.plan-limits[0].max-instances-global=100
broker.plan-limits[0].max-total-storage-gib-per-tenant=50
broker.plan-limits[0].resources.cpu-millis=500
broker.plan-limits[0].resources.memory-mib=512
broker.plan-limits[0].resources.storage-gib=10
broker.plan-limits[0].resources.max-connections=30
broker.plan-limits[0].resources.max-replicas=1
~~~

The `standard` plan can be declared at index 1:

~~~properties
broker.plan-limits[1].service-id=postgres-service-id
broker.plan-limits[1].plan-id=postgres-standard-plan-id
broker.plan-limits[1].max-instances-per-tenant=3
broker.plan-limits[1].max-instances-global=60
broker.plan-limits[1].max-total-storage-gib-per-tenant=150
broker.plan-limits[1].resources.cpu-millis=1000
broker.plan-limits[1].resources.memory-mib=2048
broker.plan-limits[1].resources.storage-gib=50
broker.plan-limits[1].resources.max-connections=100
broker.plan-limits[1].resources.max-replicas=1
~~~

| YAML | application.properties |
|---|---|
| First element in plan-limits | plan-limits[0] |
| service-id | service-id |
| resources.cpu-millis | resources.cpu-millis |
| resources.memory-mib | resources.memory-mib |
| max-instances-per-tenant | max-instances-per-tenant |

YAML is easier to read when there are many plans and deeply nested fields. Properties fit deployment systems that manage configuration as flat key-value pairs. Whichever format you choose, ensure required fields have values and do not declare the same policy across multiple configuration sources with conflicting values.

## 7. Binding Quotas into Java with `@ConfigurationProperties`

Spring Boot can bind `broker.plan-limits` configuration into Java objects via `@ConfigurationProperties`. The following example uses records and validation annotations in Spring Boot 3, Java 17 style:

~~~java
package com.example.broker.quota;

import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "broker")
@Validated
public record BrokerQuotaProperties(
        @NotEmpty List<@Valid PlanLimit> planLimits) {

    public record PlanLimit(
            @NotBlank String serviceId,
            @NotBlank String planId,
            @Positive int maxInstancesPerTenant,
            @Positive int maxInstancesGlobal,
            @Positive long maxTotalStorageGibPerTenant,
            @NotNull @Valid ResourceLimits resources) {
    }

    public record ResourceLimits(
            @Positive long cpuMillis,
            @Positive long memoryMib,
            @Positive long storageGib,
            @Positive int maxConnections,
            @Positive int maxReplicas) {
    }
}
~~~

Register the configuration class using `@ConfigurationPropertiesScan`:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class BrokerApplication {

    public static void main(String[] args) {
        SpringApplication.run(BrokerApplication.class, args);
    }
}
~~~

Or register it explicitly with `@EnableConfigurationProperties(BrokerQuotaProperties.class)` on a configuration class. Choose one mechanism suited to your application.

Validation annotations catch empty lists, missing IDs, or zero/negative limits at application startup. For Spring Boot 3, the example uses `jakarta.validation`; Spring Boot 2 projects may require the `javax.validation` namespace and corresponding dependency version. A validation implementation must be on the classpath, typically via `spring-boot-starter-validation`.

Basic validation does not automatically check for duplicate IDs across elements. Add a startup check to guarantee each `serviceId` and `planId` pair has only a single quota configuration.

## 8. Looking Up Policy by Service ID and Plan ID

When the platform sends a provision request, the broker receives `service_id` and `plan_id` in the request. The broker must look up the exact corresponding quota configuration. Never select a plan based solely on display name, as names can change or fail to be unique.

Example lookup component:

~~~java
package com.example.broker.quota;

import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.stereotype.Component;

@Component
public class PlanLimitRegistry {

    private final Map<PlanKey, BrokerQuotaProperties.PlanLimit> limits;

    public PlanLimitRegistry(BrokerQuotaProperties properties) {
        this.limits = properties.planLimits().stream()
                .collect(Collectors.toUnmodifiableMap(
                        limit -> new PlanKey(
                                limit.serviceId(), limit.planId()),
                        Function.identity()));
    }

    public BrokerQuotaProperties.PlanLimit require(
            String serviceId, String planId) {

        var key = new PlanKey(serviceId, planId);
        var limit = limits.get(key);

        if (limit == null) {
            throw new IllegalArgumentException(
                    "No quota policy configured for service and plan");
        }

        return limit;
    }

    private record PlanKey(String serviceId, String planId) {
    }
}
~~~

`Collectors.toUnmodifiableMap` detects duplicate keys while building the registry. In production applications, such a configuration error should prevent the application from starting or becoming ready to serve requests, rather than arbitrarily picking one policy.

When a service ID or plan ID is unrecognized, the broker must return an error conforming to the OSB contract. Never fall back to the `small` plan or a broader quota by default, as doing so could provision resources outside policy.

## 9. Validating User Parameters Against Plan Limits

Beyond a plan's fixed quota, the platform may send `parameters` in the provision request. For example, a user may want to specify `database_name`, `storage_size`, or replica count. The broker must distinguish:

- Plan default value: the configuration the broker uses when the user does not request customization.
- User-requested value: the parameter sent in the provision request.
- Plan maximum limit: the threshold that cannot be exceeded.
- Remaining quota limit: the amount of resources the tenant or broker can still allocate.

For example, the `small` plan has a maximum storage of 10 GiB. If a user requests 8 GiB, it can be accepted provided the tenant has enough remaining quota. If the user requests 20 GiB, the broker must reject it or require selecting a more suitable plan.

A simple validation rule:

~~~java
public long resolveStorageGiB(
        Long requestedGiB,
        long planMaxStorageGiB) {

    long effectiveGiB = requestedGiB == null
            ? planMaxStorageGiB
            : requestedGiB;

    if (effectiveGiB <= 0 || effectiveGiB > planMaxStorageGiB) {
        throw new IllegalArgumentException(
                "Requested storage exceeds the selected plan");
    }

    return effectiveGiB;
}
~~~

The snippet above illustrates a policy where the default uses the plan's full storage limit. Another broker might choose a smaller default value. What matters is clearly defining parameter semantics and checking both the per-instance limit and remaining aggregate quota.

If the OSB catalog publishes a parameter schema, the schema helps the platform validate data types and render input forms. However, the schema does not replace validation on the broker. Clients can send requests directly or bypass the UI; the broker must still validate every parameter server-side.

## 10. Enforcing Quotas in the Provision Flow

A safe provision flow should proceed in order:

1. Authenticate the request and identify the tenant from platform-verified context.
2. Look up the service ID and plan ID in the catalog and quota registry.
3. Validate user parameters against plan limits.
4. Calculate the resource quantities to reserve.
5. Check tenant quota and overall broker capacity.
6. Atomically reserve quota and record instance state.
7. Call the provider API to create resources.
8. Once resources are ready, convert the reservation into allocated usage.
9. If the operation fails, execute compensation and release the reservation properly.

~~~mermaid
flowchart TD
    A[Receive provision request] --> B[Authenticate tenant and request]
    B --> C[Look up service / plan]
    C --> D[Validate parameters]
    D --> E{Quota available?}
    E -->|No| F[Reject with OSB error]
    E -->|Yes| G[Atomically reserve quota]
    G --> H[Call provider]
    H --> I{Provision succeeded?}
    I -->|Yes| J[Record instance and usage]
    I -->|No| K[Compensate and release reservation]
    J --> L[Return result or async operation]
~~~

Do not call the provider API first and check quota afterward. If the provider already created resources before quota rejection, the broker must either delete the resources or accept an over-quota state. Reserving before calling the provider prevents multiple requests from seeing the same remaining quota and consuming it concurrently.

### 10.1. Quota Reservation

Suppose a tenant has a total storage quota of 50 GiB and has already allocated or reserved 45 GiB. A new request asks for 10 GiB. The broker must reject it because the projected total is 55 GiB.

The check must include in-flight reservations:

~~~text
available = quota_limit - allocated - reserved

accept when:
requested <= available
~~~

Where:

- `quota_limit` is the aggregate limit.
- `allocated` is resources belonging to already-provisioned instances.
- `reserved` is resources held for incomplete provision operations.
- `requested` is the resource amount of the new request.

Omitting `reserved` lets multiple concurrent requests pass validation based on a stale balance.

### 10.2. Reservations Must Have Identifiers

Each reservation should be tied to a service instance ID and operation ID. When the platform retries the same request, the broker can recognize the existing reservation and continue processing instead of reserving a second time.

A reservation should store at least:

- The tenant or scope owning the quota.
- Service ID and plan ID.
- Service instance ID.
- Reserved CPU, memory, storage, and other resource units.
- Reservation state: `pending`, `committed`, `released`, or equivalent.
- Creation timestamp and processing expiration.
- Operation ID linking to the asynchronous task.

When provisioning succeeds, the reservation converts to allocated usage. On definitive failure, the reservation is released. If the broker loses connection and does not yet know whether the provider created the resource, do not release immediately; reconcile or continue polling status before deciding.

## 11. Preventing Quota Overruns Under Concurrent Requests

A common mistake is checking quota by reading and writing in two separate operations:

~~~text
Read used = 40 GiB
Check 40 + 10 <= 50
Write used = 50 GiB
~~~

If two requests run concurrently, both can read `used = 40 GiB`, both see enough quota remaining, and both allocate another 10 GiB. The actual result is 60 GiB, exceeding the 50 GiB limit.

To avoid race conditions, the check-and-reserve step must be atomic. Common implementation approaches:

- Use a database transaction with row-level locking on the quota row by tenant and scope.
- Use a conditional update statement that increments usage only if the new total does not exceed the quota.
- Use optimistic locking with a version column and retry on conflict.
- Use a reservation system supporting atomic compare-and-set.
- Partition quotas by tenant or resource pool to reduce contention.

Illustrative SQL logic:

~~~sql
UPDATE tenant_quota
SET reserved_storage_gib = reserved_storage_gib + :requested
WHERE tenant_id = :tenant
  AND allocated_storage_gib
      + reserved_storage_gib
      + :requested <= storage_limit_gib;
~~~

After the statement, the broker checks the updated row count. If 1, the reservation succeeded; if 0, quota is exhausted or the tenant lacks a matching quota record. In practice, wrap all related quota dimensions in a transaction with consistent locking so you never end up with storage reserved while CPU or instance count failed to reserve.

If quotas are tracked across multiple systems, such as the broker database and a cloud provider's quota API, you cannot assume a single ACID transaction covers both. In that case, design reservations, intermediate states, retries, and compensating actions.

## 12. Handling Quotas in Asynchronous Provisioning

Provisioning a database or cluster can take several minutes. The broker can return an asynchronous response when the platform allows it, then report progress via `last_operation`.

While the operation is running, the reservation must continue to be held. Releasing quota immediately after returning an in-progress response lets another request consume the very capacity promised to the first instance.

An illustrative lifecycle:

| Instance State | Quota State | Meaning |
|---|---|---|
| REQUESTED | Not yet held | Request just received |
| RESERVING | Reserving | Broker checks and reserves quota |
| PROVISIONING | RESERVED | Provider is creating resources |
| SUCCEEDED | ALLOCATED | Resources are ready |
| FAILED | RELEASED | Operation failed and reservation was released |
| DEPROVISIONING | ALLOCATED or RELEASING | Resources are being deleted |
| DEPROVISIONED | RELEASED | Reclamation confirmed and quota released |

These state names are examples for an internal state machine and may differ from framework state names. What matters is that reservations and allocated usage have a clear lifecycle and survive broker restarts.

If the provider times out, the broker must determine whether the operation failed or merely timed out awaiting response. Query the provider using the operation ID or external resource ID. If the outcome is still unknown, keep the reservation in pending state and run reconciliation. Enforce timeouts and stuck-reservation cleanup procedures so quota is not held indefinitely.

## 13. Releasing Quota on Deprovision and Unbind

Deprovisioning deletes a service instance, so the instance's quota should be released only when the broker confirms the resources have been deleted or moved to a state that no longer consumes capacity as defined by the provider.

Do not decrement usage immediately upon receiving a deprovision request. If the provider fails to delete, the resources still exist while quota has already been returned to the tenant; a new instance could be provisioned, pushing actual consumption over the limit.

Unbind has a different meaning. Unbind revokes a binding or credential; typically it does not delete the service instance and does not free instance CPU, memory, or storage. If a binding creates dedicated resources, such as a user or connection pool, the broker may maintain a separate quota for those binding resources. Distinguish instance quotas from binding quotas.

The deprovision workflow should include these steps:

1. Mark the instance as deprovisioning to block conflicting operations.
2. Call the provider API to delete or reclaim resources.
3. Verify the actual outcome and handle asynchronous operations if needed.
4. Only after confirming reclamation, transition usage to released.
5. Record the timestamp and outcome so deprovision retries do not release quota twice.

The release operation must also be idempotent. An instance must return quota only once, even if the platform retries `DELETE` or the broker receives duplicate callbacks.

## 14. Updating Plans and Changing Resource Levels

The OSB API can let the platform request service instance updates when the service advertises plan update support. In the catalog, this capability is declared at the service level via `plan_updateable`. Advertising the capability does not mean every plan transition is safe or always possible.

When upgrading from `small` to `production`, the broker must:

- Identify the current plan and target plan by ID.
- Verify the service allows plan updates.
- Compute the incremental resource delta and check remaining quota.
- Reserve the delta quota before upgrading resources.
- Call the provider to modify configuration or migrate resources.
- On success, update usage to match the new plan.
- On failure, keep or restore quota according to actual resource state.

For example, an instance uses 10 GiB storage and switches to a plan allowing up to 50 GiB. The broker does not necessarily allocate all 50 GiB immediately if the provider supports on-demand expansion; however, it must ensure the new limit does not exceed the tenant's aggregate quota.

When downgrading from `production` to `small`, the broker must inspect actual resource usage. If a database currently uses 30 GiB while the `small` plan allows only 10 GiB, changing plans may require shrinking data, migrating, or rejecting the request. Never simply change the plan ID in the broker database while the backing service continues running the old configuration.

## 15. Mapping Quotas to Kubernetes or Cloud Providers

Broker quotas take real effect only when mapped down to the resource-provisioning system.

### 15.1. Kubernetes

For backing services deployed on Kubernetes, the broker can translate the resource profile into workload configuration:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
~~~

The YAML snippet illustrates container resource requests and limits. The broker must create workloads with matching configuration while accounting for namespace or cluster `ResourceQuota`, `LimitRange`, and storage quotas.

Key distinctions:

- Container resource limits control an individual container's resources.
- Namespace `ResourceQuota` controls total resources requested or allocated within a namespace.
- `PersistentVolumeClaim` can request storage; `StorageClass` and cluster quota determine provisioning capacity.
- Replica counts multiply total workload resource consumption.
- Network policies and connection limits must be enforced at the appropriate layer.

Do not merely list CPU/memory in the catalog without configuring them on workloads. Likewise, do not assume setting resource limits automatically caps database storage or connection counts.

### 15.2. Cloud Providers

For managed databases or cloud services, the broker must map plan IDs to provider product configurations. For example:

| Broker Resource Profile | Possible Provider Configuration |
|---|---|
| CPU 2,000m, memory 8,192 MiB | Instance class or compute tier |
| Storage 200 GiB | Allocated storage |
| Max connections 300 | Database parameter or connection policy |
| Max replicas 2 | Allowed node or replica count |
| Backup retention 14 days | Backup retention policy |

These mappings depend on the provider's products and APIs. You cannot infer a single instance class purely from CPU and memory counts if the provider offers machine families with different resource ratios or characteristics.

Keep mappings in a dedicated adapter so switching providers does not alter business-layer plan policies. The broker can maintain a generic resource profile model, and the adapter translates that profile into provider-specific parameters.

## 16. Observing Quotas and Alerting

Quota management requires metrics so operators can see which resources are allocated, how much capacity remains, and which reservations are stuck.

Useful metrics:

- `quota_limit` by tenant, service, plan, and resource type.
- `allocated_usage` along the same dimensions.
- `reserved_usage` for in-flight operations.
- `available_quota`.
- Rejection count due to quota exhaustion.
- Average duration from reservation to commit or release.
- Number of expired reservations.
- Drift between broker state and actual provider resources.

Computable formulas:

~~~text
available = limit - allocated - reserved

usage_percent = (allocated + reserved) / limit * 100
~~~

Metrics need appropriate labels while avoiding excessive cardinality. Never put secrets, credentials, or sensitive data into metric labels. In multi-tenant systems, enforce dashboard access control so users cannot view another tenant's quotas.

Alerts can be configured when usage exceeds 80%, when reservations linger too long, or when the provider holds a resource lacking a corresponding broker record. Alerts catch discrepancies before tenants face provision rejections or unexpected cost spikes.

## 17. Scenario Example: Two Requests Competing for Quota

Suppose tenant A has a 50 GiB storage quota. The tenant has allocated 30 GiB and holds a 10 GiB reservation. Available balance is 10 GiB.

Two provision requests arrive concurrently, each requesting an additional 8 GiB:

- The first request checks and successfully reserves 8 GiB.
- The second request checks after the first reservation has been recorded. Only 2 GiB remain, so it is rejected.
- Total allocated + reserved is 48 GiB, still within the 50 GiB quota.

If both requests only read quota without atomic reservation, both could see 10 GiB remaining and both be accepted. Projected total consumption would then be 56 GiB. This is why validation and reservation must execute in a single atomic operation.

If the first request fails while the provider creates the resource, the broker confirms the failure and releases the 8 GiB reservation. The tenant can retry a new request afterward.

## 18. Common Mistakes When Designing Quotas

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Tenant creates more instances than limit | Checked quota before calling provider without atomic reservation | Use transactions or conditional updates |
| Total resources exceed quota despite valid instance count | Capped only instance count without summing CPU/RAM/storage | Track aggregate quotas per tenant and service |
| Provider creates resource yet broker reports quota exceeded | Checked quota after resource creation or reservation was non-durable | Reserve before calling provider and persist state |
| Quota stays locked forever after provision failure | Missing compensation or reconciliation | Manage reservation state and expiration workflows |
| Deprovision fails yet quota was already returned | Released quota immediately on receiving DELETE | Release only after confirming provider reclamation |
| Retries increment usage multiple times | Commit or release is not idempotent | Bind reservation to instance ID and operation ID |
| A plan can request resources exceeding its configuration | Missing server-side parameter validation | Validate requests against plan hard limits |
| Quotas differ across replicas | Inconsistent configuration or local caching | Use a consistent configuration source and quota store |
| Plan upgrade causes tenant to exceed quota | Checked quota only during provision | Check and reserve incremental delta during update |
| Dashboard metrics mismatch provider | Not reconciling external resources | Run periodic reconciliation and store external resource IDs |

## 19. Quota Design and Operations Process

When adding a new plan or changing limits, follow this process:

1. Identify resource dimensions meaningful to the backing service.
2. Choose standard units and clearly define quota scopes.
3. Build a resource profile matrix for each plan.
4. Define quotas per instance, per tenant, and broker-wide.
5. Declare configurations in YAML or properties.
6. Bind and validate configuration on application startup.
7. Map plan IDs to resource profiles and provider configurations.
8. Enforce checks, reservations, and commits during provision/update.
9. Release quotas at the proper time during deprovisioning.
10. Test retries, concurrent requests, provider timeouts, and mid-step failures.
11. Monitor metrics, alerts, and reconcile quotas against actual resources.
12. Review quota changes as part of plan and product policy changes.

When adjusting limits of a plan already in use, decide whether the change applies only to new instances or also to existing ones. If applied to existing instances, the broker may need a migration or reconciliation workflow. Never automatically downsize running instances without evaluating the impact on applications.

## 20. Pre-Publish Plan Checklist

- [ ] Each plan has a clearly defined resource profile.
- [ ] CPU, memory, storage, connections, and replicas use consistent units.
- [ ] Per-instance limits, tenant quotas, and broker-wide quotas are distinguished.
- [ ] Hard limits, soft limits, and rate limits are defined where needed.
- [ ] Service ID and plan ID map accurately to quota configurations.
- [ ] YAML or properties configurations are bound and validated.
- [ ] Provision parameters are validated on the broker side.
- [ ] Reservations are created atomically before calling the provider.
- [ ] Retries do not create duplicate reservations or usage.
- [ ] Reservations are retained while asynchronous operations are running.
- [ ] Deprovision releases quota only after confirming resource reclamation.
- [ ] Plan updates validate incremental resource increases or decreases.
- [ ] Resource profiles map accurately to Kubernetes or cloud providers.
- [ ] Metrics exist for allocated, reserved, and available quota.
- [ ] Reconciliation and stuck-reservation handling processes are in place.
- [ ] Concurrent requests and provider timeout scenarios have been tested.

Storage, quantity, and resource limits per plan form a core operational policy of a service broker. The catalog helps the platform understand service options; plan configurations determine resource tiers; the quota service validates and reserves capacity; and the provider adapter enforces configurations on infrastructure. When these steps are connected with durable state, atomic reservations, and safe retry handling, the broker can offer multiple service tiers while keeping capacity and costs under control.
