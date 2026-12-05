# Declaring id, name, description, and identifier stability

In the Open Service Broker API (OSB API), the catalog is the contract through which a platform discovers the services provided by a broker. Every service and plan in the catalog has three fundamental fields that must be carefully designed: `id` identifies the object in lifecycle requests, `name` is a human-readable name for recognition, and `description` explains what that service or plan provides.

With the `SPRING_CLOUD_SERVICE_BROKER` module, the catalog can publish services such as PostgreSQL, Redis, or message queues along with plans like `small`, `standard`, and `high-availability`. The platform reads the catalog via `GET /v2/catalog`, then sends `service_id` and `plan_id` in provision, update, and deprovision operations. Therefore, an identifier published today will continue to be used throughout the instance's lifecycle, even if the display name or description is improved in a later release.

## 1. The catalog describes services and plans

A service represents a type of service that the broker can manage. For example, `managed-postgresql` is a PostgreSQL database service. A plan is a configuration option or provisioning tier belonging to that service, such as small capacity, standard configuration, or high-availability configuration.

Part of a catalog response might look like this:

```json
{
  "services": [
    {
      "id": "8f3d2d6a-2f15-4f57-9d71-6d12e90c1001",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL database for applications",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "c7c4b4c1-0f1a-4c5d-8e6b-4a91c5f20001",
          "name": "small",
          "description": "Single database with basic CPU, RAM, and storage limits",
          "free": false
        },
        {
          "id": "c7c4b4c1-0f1a-4c5d-8e6b-4a91c5f20002",
          "name": "high-availability",
          "description": "Database with replicas and failover mechanism",
          "free": false
        }
      ]
    }
  ]
}
```

The UUIDs in the example are illustrative identifiers. In a real system, the broker must assign stable identifiers to each service and plan, store them in source code or version-controlled configuration repositories, and keep them unchanged across deployments. Do not generate new UUIDs every time the application starts.

The catalog may also contain fields such as `tags`, `metadata`, `requires`, `schemas`, `dashboard_client`, or maintenance information depending on the OSB API version and broker capabilities. These extension fields add descriptions or features; they do not replace the role of `id`, `name`, and `description`.

## 2. The id field: machine-readable identifier and lifecycle reference

`id` is the identifier key the platform uses to reference a service or plan. This is the most critical field regarding stability because the platform sends those values back to the broker when performing lifecycle operations.

- `service.id` identifies a service within the broker's catalog. Its value must be unique across the catalog and must not change when display names or descriptions are updated.
- `plan.id` identifies a plan belonging to a service. Its value must be unique among the plans of that service and must not change when wording, displayed pricing, or metadata are adjusted.
- An ID must be treated as an opaque identifier: the platform stores and sends back the exact value and should not parse the internal structure of the ID to infer resource types or plan names.
- Use a UUID or another stable identifier managed centrally. Avoid using list index positions, timestamps, random values generated at startup, or strings that might change automatically during refactoring.

For example, when the platform provisions a PostgreSQL instance, the request may contain:

```http
PUT /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.14
Content-Type: application/json

{
  "service_id": "8f3d2d6a-2f15-4f57-9d71-6d12e90c1001",
  "plan_id": "c7c4b4c1-0f1a-4c5d-8e6b-4a91c5f20001",
  "organization_guid": "org-001",
  "space_guid": "space-001"
}
```

The broker looks up both IDs to locate the right service and plan definitions, then selects the corresponding provisioner configuration. The broker also needs to persist these IDs alongside the service instance. When the platform calls update or deprovision days or months later, the broker must still recognize the IDs used when the instance was created.

### Why not use name as id?

Names primarily serve the user interface and may need editing for clarity. If `id` is derived directly from `name`, renaming `managed-postgres` to `managed-postgresql` can cause the platform to send a new ID while old instances still store the old ID. Consequently, the broker cannot find the definition needed to update or delete existing resources.

Separate the two purposes: `id` is a stable machine identifier and `name` is a human-readable name. The two values may follow related conventions, but they must not depend on each other in their lifecycles.

## 3. The name field: display name with uniqueness rules

`name` is a short, readable name for the platform to display in the marketplace, CLI, or management UI. It helps users select the right service and plan, so it must be clear, consistent, and unambiguous.

For a service, choose a name describing the type of service, for example:

- `managed-postgresql`
- `managed-redis`
- `object-storage`

For a plan, choose a name expressing the service tier or configuration, for example:

- `small`
- `standard`
- `high-availability`

Service names must be unique within the catalog; plan names must be distinguishable within their parent service. Do not give two services the same name just because they are deployed on two different infrastructure providers. If you need to distinguish providers or product variants, include that information in the name using a consistent convention.

Names should not contain secrets, internal hostnames, credentials, tenant IDs, or per-instance dynamic data. The `name` of a service or plan describes the catalog offering, not the database name created for a specific customer.

When renaming is necessary, treat it as a catalog interface change that requires coordination with the platform, documentation, and users. If the contract or platform requires unique and stable names in the catalog, verify that constraint before release. Even if the display name changes under a compatibility plan, `id` must remain unchanged so existing instances continue to be recognized.

## 4. The description field: accurately describing capabilities and limits

`description` is the text explaining the meaning of a service or plan. It is usually displayed in the marketplace so users understand what they are choosing. A good description should answer:

- What type of resource does the service provide?
- Which needs or workloads is this plan suitable for?
- Are there any important limits or characteristics users need to know before creating an instance?
- Which capabilities are supported, such as backups, replicas, storage capacity, or availability level?

Example of a poor description: `Good, fast, and stable database.` This sentence does not specify the database type, plan scope, or limits.

Clearer example: `A PostgreSQL instance for development environments and low-traffic applications; 20 GB default storage, no standby replicas.` This description helps users understand the intended audience and key characteristics of the plan.

Descriptions must reflect the capabilities the broker actually implements. If the `high-availability` plan does not yet have replicas or a failover mechanism, do not describe it as guaranteeing high availability. Avoid promising SLAs, recovery times, or security features if the backend and operational processes do not support them yet.

`description` can be improved over time without changing the service or plan identifier. However, when editing the content, keep the description aligned with the provisioner configuration and the actual behavior of newly created instances.

## 5. Distinguishing id, name, and description

| Field | Purpose | Properties to preserve | Example |
|---|---|---|---|
| `id` | Machine-readable reference in OSB API requests and lifecycle data | Unique within its defined scope, stable, never reused for another object | `8f3d2d6a-...1001` |
| `name` | Recognizable name in UI and documentation | Readable, follows uniqueness rules, changes require coordination | `managed-postgresql` |
| `description` | Explains capabilities and limits | Accurate, helpful, updated when the product changes | `Managed PostgreSQL for applications...` |

A useful rule of thumb: the platform relies on `id` to locate the exact object, users rely on `name` to recognize the object, and `description` helps users understand what that object delivers.

## 6. Plan identifiers must also be stable

A plan is more than just a label like `small` or `large`. It typically maps to a set of concrete configurations such as CPU, RAM, storage, replica count, backup policy, connection limits, deployment region, or billing tier. Therefore, `plan.id` is the key for the broker to identify the right provisioning policy and interpret previously created instances.

Example of two plans with distinct names and IDs:

```json
{
  "id": "c7c4b4c1-0f1a-4c5d-8e6b-4a91c5f20001",
  "name": "small",
  "description": "20 GB storage, basic resource configuration",
  "free": false
}
```

```json
{
  "id": "c7c4b4c1-0f1a-4c5d-8e6b-4a91c5f20002",
  "name": "high-availability",
  "description": "Database with replicas and failover",
  "free": false
}
```

The broker should maintain an explicit mapping table from `plan.id` to provisioner configuration. Do not infer configuration merely by comparing substrings of the name, such as `if (planName.contains("ha"))`. Explicit mapping lets you change display names without accidentally altering the resources created.

If plans can be updated, the `plan_updateable` field on the service informs the platform of the ability to change plans. Even when updates are supported, the broker must still validate whether a specific transition is valid: switching from `small` to `high-availability` may require creating replicas and synchronizing data; switching in reverse may be unsafe or unsupported. Both old and new `plan.id` values must be stored so the update operation can process them properly.

## 7. Managing stable IDs in Spring Cloud source code

In a Spring Cloud Service Broker application, the catalog is typically supplied through the catalog component of Spring Cloud Open Service Broker. Regardless of whether you use bean declarations, configuration properties, or a custom adapter for your library version, the principle remains the same: the set of IDs is contract data, must be managed centrally, and must not be generated randomly per request.

You can group IDs into an application constants class:

```java
package com.example.broker.catalog;

public final class CatalogIds {
    private CatalogIds() {}

    public static final String POSTGRES_SERVICE =
            "8f3d2d6a-2f15-4f57-9d71-6d12e90c1001";

    public static final String POSTGRES_SMALL_PLAN =
            "c7c4b4c1-0f1a-4c5d-8e6b-4a91c5f20001";

    public static final String POSTGRES_HA_PLAN =
            "c7c4b4c1-0f1a-4c5d-8e6b-4a91c5f20002";
}
```

These constants are used when building the catalog and when mapping requests to business logic:

```java
switch (request.getPlanId()) {
    case CatalogIds.POSTGRES_SMALL_PLAN -> provisionSmallDatabase(request);
    case CatalogIds.POSTGRES_HA_PLAN -> provisionHighlyAvailableDatabase(request);
    default -> throw new UnsupportedPlanException(request.getPlanId());
}
```

This switch snippet illustrates mapping IDs to business logic; exact request types, reactive handling, and exception classes must follow the Spring Cloud Open Service Broker version used in your project. The crucial point is matching by the published ID, not by `name` or list element position.

If the catalog is loaded from external configuration, validate ID and name uniqueness at startup. For static catalogs, you can validate them in unit tests or `CatalogService` tests. Never let a configuration change accidentally assign the same ID to two different plans.

## 8. IDs must persist across the entire instance lifecycle

The platform does not read IDs only at the catalog step. It sends those IDs back to the broker at multiple points:

```text
GET /v2/catalog
    -> platform receives service.id and plan.id

PUT /v2/service_instances/{instance_id}
    -> request.service_id, request.plan_id

PATCH /v2/service_instances/{instance_id}
    -> request.service_id, request.plan_id and new plan (if any)

GET /v2/service_instances/{instance_id}/last_operation
    -> broker checks status by stored instance and operation

DELETE /v2/service_instances/{instance_id}
    -> query contains service_id and plan_id of the instance to deprovision
```

For example, suppose an instance is provisioned when the plan has ID `...0001`. Months later, the broker releases a new version and renames the `small` plan to `starter`. The platform can still send ID `...0001` when deprovisioning the old instance. If the broker changed the ID to `...0003` and deleted the old mapping, it might fail to determine how to tear down the previously created database.

Therefore, a service instance record should store at least:

- `service_instance_id` assigned by the platform;
- `service_id` and `plan_id` at the time of provisioning;
- lifecycle state and the latest operation identifier;
- external resource ID returned by the provider;
- the configuration or configuration version used when creating the resource;
- creation and update timestamps.

When a plan update succeeds, the broker saves the target plan according to business rules and retains sufficient information for rollback, reconciliation, or deprovisioning. When handling deprovisioning, rely on the persisted instance record and external resource identifier, not solely on the current catalog.

## 9. Strategies for evolving the catalog without breaking old instances

The catalog is a contract read and potentially cached by the platform. Any ID change must be treated as a breaking compatibility change.

| Change | Impact | Handling approach |
|---|---|---|
| Editing `description` | Primarily affects displayed content | Can be updated as long as the description remains accurate to actual behavior. |
| Editing `name` | Affects UI, scripts, or documentation referencing by name | Coordinate migration and keep the ID unchanged. |
| Changing `service.id` | The platform no longer recognizes the old service by stored ID | Do not change the ID of a published service; if it is a different product, create a new service with a new ID. |
| Changing `plan.id` | Existing instances still reference the old plan | Keep the old ID for instance management; add a new plan with a new ID when product changes are needed. |
| Removing a plan from the catalog | Users can no longer create new instances with that plan | Have a deprecation plan; maintain the ability to manage existing instances. |
| Removing a service from the catalog | The platform no longer sees the service for new selections | Perform only after handling existing instances and ensuring the broker can still process necessary lifecycle operations. |

A plan deprecation workflow should include these steps: mark the plan as discouraged in documentation or metadata, stop new instance creation according to platform policy, announce a transition deadline, assist with migrating active instances, and only then consider removing it from the catalog. Never reuse an old ID for a plan with a different meaning.

If a new offering has significantly different semantics, create a new service or plan with a new ID. For example, `postgres-small` using a single node and `postgres-small-ha` with replicas are two configurations with different operational behaviors; silently altering the old plan's contents to add replicas can change expectations, costs, and resource characteristics for existing customers.

## 10. Verifying the catalog before publishing

Before releasing a catalog to a shared environment, the broker should verify:

1. Every service has valid `id`, `name`, `description` and no duplicate identifiers in the catalog.
2. Every plan has `id`, `name`, `description` and an ID that does not collide with other plans in the same service.
3. IDs are statically declared or managed by a durable data source, remaining unchanged across restarts.
4. Names are clear, follow conventions, and do not cause confusion between services/plans.
5. Descriptions accurately reflect the features, limits, and conditions of the provisioner.
6. Every `plan.id` maps to the proper business configuration; requests with unsupported IDs are handled as appropriate contract errors.
7. Old IDs remain recognized for update, last operation, and deprovision of previously created instances.
8. The returned catalog remains stable across calls if no configuration changes have been released.

A simple test can verify that the set of IDs and names has no duplicates:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

class CatalogIdentityTest {
    record Entry(String id, String name) {}

    @org.junit.jupiter.api.Test
    void serviceIdsAndNamesMustBeUnique() {
        List<Entry> services = List.of(
                new Entry(CatalogIds.POSTGRES_SERVICE, "managed-postgresql"),
                new Entry("3f6c0a5e-9c52-4c20-a01f-6d12e90c2001", "managed-redis")
        );

        Set<String> ids = new HashSet<>();
        Set<String> names = new HashSet<>();
        for (Entry service : services) {
            assertTrue(ids.add(service.id()), "Duplicate service id: " + service.id());
            assertTrue(names.add(service.name()), "Duplicate service name: " + service.name());
        }
        assertEquals(services.size(), ids.size());
    }
}
```

This is a simple model verification example; in a real project, retrieve the service and plan lists directly from the actual catalog object returned by the broker to test the real contract, while also verifying plan uniqueness within each service.

## 11. Common design mistakes

- **Generating random IDs at startup:** the catalog changes after every restart, and the platform may fail to recognize previously used services/plans. Use stable IDs.
- **Using name as the database key:** renaming the display name breaks instance queries or provisioner mappings. Store ID and name separately.
- **Using list position as an identifier:** reordering the catalog shifts IDs. Every object needs its own ID.
- **Reusing retired IDs:** the platform or old records may reference that ID, which now carries a different meaning. Never reuse IDs.
- **Overpromising in descriptions:** users select plans based on false commitments. Descriptions must be cross-checked against actual configurations and SLAs.
- **Deleting a plan as soon as you stop selling it:** old instances may still need updates or deprovisioning. A compatibility plan is needed for existing lifecycles.
- **Inspecting the catalog only by eye:** duplicate IDs or accidental changes can slip through. Automate uniqueness and stability checks in tests.

## 12. Example of a safe catalog change

Suppose the initial version of the broker publishes the `managed-postgresql` service with the `small` plan. After some time, the development team wants to rename the plan to `starter` and add a `standard` plan.

| Version | Service ID | Plan ID | Plan name | Meaning |
|---|---|---|---|---|
| v1 | `...1001` | `...0001` | `small` | 20 GB, basic configuration |
| v2 | `...1001` | `...0001` | `starter` | Still the old configuration; display name updated per compatibility plan |
| v2 | `...1001` | `...0003` | `standard` | New plan, higher resource configuration |

The service ID and plan ID of the old configuration remain unchanged. The new plan gets a new ID. If platform policies or operational processes do not allow renaming an already published plan, you can keep the name `small` and simply add the `standard` plan; what must be avoided in all cases is changing the old plan's ID or reusing the old ID for a different configuration.

When receiving a request for an instance created in v1, the broker still finds the service and plan by the old ID, and uses instance metadata to perform update or deprovision. New instance creation requests can select the `standard` plan from the v2 catalog. This is why IDs must be managed as part of a long-term contract.

## 13. Key principles to remember

A good catalog ensures the platform and broker share the same set of identifiers throughout the service lifecycle. Assign unique and stable IDs to services and plans, use readable names for display, and use accurate descriptions to explain capabilities and limits. Manage IDs as versioned contract data, automate uniqueness checks, retain mappings for existing instances, and deprecate plans only through a controlled process.

When applying these principles in Spring Cloud Service Broker, the platform can cache the catalog and send back IDs during provision, update, binding, or deprovision while the broker accurately resolves the business logic. Consequently, improving names and descriptions does not break links to provisioned resources, while new product offerings can be published with new IDs and clear compatibility boundaries.
