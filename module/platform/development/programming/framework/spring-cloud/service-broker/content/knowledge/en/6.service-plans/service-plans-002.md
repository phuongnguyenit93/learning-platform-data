# Plan Identifiers, Descriptions, `free` Attribute, and Metadata

In the Open Service Broker API (OSB API), a **service plan** describes a specific option that a broker offers for a service. For example, a `managed-postgresql` service might offer `small`, `standard`, and `high-availability` plans. Each plan needs a stable identifier, a recognizable name, an accurate description, and supplementary information so the platform can present the choice to users.

With the `SPRING_CLOUD_SERVICE_BROKER` module, a plan is also an input for the broker to determine the resource configuration during provisioning or updating. Because the platform sends `plan_id` back to the broker in lifecycle operations, the identifier and meaning of a plan must be managed consistently from the catalog to the provisioner. The `free` attribute and `metadata` help describe pricing policy and display details; they do not replace provisioning logic, authorization checks, or state management in the broker.

## 1. Where Do Plans Live in the Catalog?

A broker's catalog contains a list of services. Each service can contain multiple plans. The service describes the product type, while a plan describes a configuration or service tier belonging to that product.

For example, a PostgreSQL service might have three plans:

| Plan | Resource Characteristics | Use Case |
|---|---|---|
| `small` | Single node, basic storage and connection limits | Development, testing, or light workloads |
| `standard` | More CPU/RAM, scheduled backups | Regularly running applications |
| `high-availability` | Replicas and failover mechanism | Applications requiring high availability |

When the platform calls `GET /v2/catalog`, the broker returns the services and plans that the platform can discover. A user chooses a plan, and the platform then sends `plan_id` in the provision request. The broker uses that ID to locate the right definition and provisioner configuration.

Illustrative catalog excerpt:

```json
{
  "services": [
    {
      "id": "postgres-service-id",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL service",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "postgres-small-v1",
          "name": "small",
          "description": "PostgreSQL for light workloads, 20 GB storage",
          "free": false,
          "metadata": {
            "displayName": "PostgreSQL Small",
            "longDescription": "A database for applications with light workloads.",
            "documentationUrl": "https://docs.example.com/postgresql/small",
            "supportUrl": "https://support.example.com"
          }
        }
      ]
    }
  ]
}
```

The IDs and URLs above are examples only. In a real catalog, IDs must be stably managed and metadata URLs must point to the provider's actual documentation or support pages.

## 2. Identifying a Plan with `id`

The `id` field is the machine-readable identifier of the plan. The platform stores this value and sends it back to the broker when performing provision, update, or deprovision operations. Therefore, `id` is part of the long-term contract between the broker and the platform.

A good plan ID must satisfy these principles:

- **Stable:** does not change when the broker restarts, deploys a new version, or reorders the plan list.
- **Unique within the service:** two different plans of the same service must not share an ID.
- **Not reused:** when retiring a plan, do not assign its old ID to a different configuration.
- **Opaque:** the platform should store and send back the ID as an identifier value without depending on the internal structure of the string.
- **Centrally managed:** declared via constants, versioned configuration, or a controlled data store; do not generate random IDs each time the catalog is built.

For example, if the `small` plan has ID `postgres-small-v1`, an instance created with that ID may still need to be updated or deprovisioned months later. If the broker changes the ID to `postgres-starter-v2` and deletes the old definition, the broker may no longer recognize the existing instance's plan.

Do not use array element positions as IDs. If the first plan today has index `0` and tomorrow the development team inserts a new plan at the beginning of the list, the indices of the old plans will shift. Likewise, do not use `name` as an identifier key because display names may need adjustment.

## 3. The `name` Field: A Recognizable Name

`name` is a short name that the platform can display in a marketplace or CLI. The name should be readable, follow a consistent convention, and distinguish options within the same service.

Examples:

- `small`: basic plan with low resource limits.
- `standard`: plan for typical production workloads.
- `high-availability`: plan with replicas or failover mechanisms.

Avoid vague names like `plan1`, `new`, `best`, or release-order names like `version-3` if they do not convey the meaning users need when selecting a plan. Do not include tenant IDs, specific database names, internal hostnames, or credentials in the plan name.

Names can be adjusted according to compatibility procedures and platform capabilities, but renaming should not alter the ID or silently change the resource configuration. If a new plan has significantly different semantics, create a new plan with a new ID rather than editing an old name to represent a different product.

## 4. The `description` Field: Explaining Features and Limits

`description` is a concise description of the plan. Users rely on it to understand the differences between options. A good description must be specific and accurately reflect what the broker actually provisions.

A weak description like `Fast and reliable database` does not specify resource types, limits, or usage conditions. It can be written more clearly:

> A PostgreSQL instance for light workloads, 20 GB default storage, single node, and no failover replica.

For a `high-availability` plan, the description should clarify the failover mechanism implemented—for example, synchronous or asynchronous replicas, provider-managed failover, or deployment region constraints. Only state real features. Do not promise SLAs, RPO, RTO, backups, or scaling capabilities if the backend and operational processes do not yet support them.

The description should distinguish this plan from other plans. If `small` and `standard` differ only in CPU/RAM limits, state those limits or a conversion ratio users can understand. If specifications vary by region or provider, describe them at an appropriate level of accuracy and link to detailed documentation via metadata.

## 5. The `free` Attribute: Whether a Plan Is Free

The `free` field is a boolean value in the plan definition. It indicates whether the plan is free according to the pricing policy published by the broker to the platform.

```json
{
  "id": "redis-dev-plan",
  "name": "development",
  "description": "Redis for development environments",
  "free": true
}
```

```json
{
  "id": "redis-standard-plan",
  "name": "standard",
  "description": "Managed Redis for production applications",
  "free": false
}
```

Its meaning must be understood accurately:

- `true` indicates the plan is free according to the published pricing policy.
- `false` indicates the plan is not advertised as free.
- This is catalog information so the platform can present choices; the field itself does not collect payment, generate invoices, or replace a billing system.
- `free` is not an authorization flag. Do not use it to decide whether a caller may provision or bind.
- Do not assume a free plan consumes no resources or has no limits. The broker still needs quotas, usage limits, and anti-abuse policies.

If the broker integrates with billing, ensure `free`, pricing, and billing rules remain consistent with the commercial contract. The OSB API can represent cost information via a separate `costs` field; `costs` and `free` must not contradict each other. Platforms may process or display them in their own ways, so the broker should verify the target platform's support.

Do not use `free: true` to represent a time-limited trial if users will be charged after the trial without a clearly published transition mechanism. A time-limited trial requires transparent policies, duration, termination rules, and plan transition procedures. If the platform lacks a corresponding trial model, document the terms in documentation and appropriate metadata rather than distorting the meaning of `free`.

If `free` is omitted, check the schema and behavior for the OSB API version supported by the broker as well as how the platform consumes the field. To avoid ambiguity in commercial policy, the broker should publish an explicit value for plans where the platform needs to display free status.

## 6. Metadata: Supplementary Information for Platform and Marketplace

The `metadata` field is an object containing supplementary information about the plan. Standard attributes such as `id`, `name`, `description`, and `free` carry meaning in the OSB API contract; metadata extends display or integration information according to the platform's needs.

Example:

```json
{
  "id": "postgres-standard-v1",
  "name": "standard",
  "description": "PostgreSQL for medium-load applications",
  "free": false,
  "metadata": {
    "displayName": "PostgreSQL Standard",
    "longDescription": "Plan with scheduled backups and higher resource limits than the small plan.",
    "providerDisplayName": "Example Data Services",
    "documentationUrl": "https://docs.example.com/postgresql/standard",
    "supportUrl": "https://support.example.com",
    "features": "Daily backup; managed updates; monitoring"
  }
}
```

Metadata can be used for purposes such as:

- A longer display name or a more detailed description than `description`.
- Provider name, icon, or links to documentation and support.
- Highlighted feature summaries for the marketplace to present to users.
- Classification labels or additional information understood by a specific platform.

Keys such as `displayName`, `longDescription`, `providerDisplayName`, `documentationUrl`, and `supportUrl` are common in marketplace integrations, though interpretation and display support depend on the platform. The OSB API does not guarantee that every platform renders all custom metadata keys. The broker should clearly define the set of supported keys and verify them against the target platform.

### Metadata Is Not Provisioning Parameters

These two concepts serve different purposes:

| Plan Metadata | Parameters in Provision Request |
|---|---|
| Describes or supplements catalog information | Supplies user-chosen values when creating an instance |
| Published in the catalog | Sent in the `PUT /v2/service_instances/{instance_id}` request |
| Typically used for display, links, and platform integration | Schema-validated by the broker and used in provisioning logic |
| Should not contain secrets or instance-specific data | May contain instance configuration, but must be validated and governed by security policy |

For example, `metadata.features` can describe that the plan supports daily backups. The `backup_retention_days` parameter in the provision request is the specific value requested by the user for the instance, if allowed by the broker's schema. Do not use metadata to pass passwords, tokens, connection strings, or values that must remain secret.

### Metadata Must Be Structured and Controlled

- Only publish keys with a clear purpose and a concrete consumer.
- Use consistent data types according to conventions supported by the integrated platform.
- Do not use metadata to dump the entire provisioner configuration or internal objects that do not need to be published.
- Do not put credentials, private network details, tenant IDs, or sensitive operational data into the public catalog.
- Verify that URLs are valid documentation/support addresses and do not point to internal admin-only endpoints.
- Keep metadata concise, accurate, and synchronized with the plan's actual capabilities.

## 7. Relationship Between Plan Metadata and Resource Configuration

The broker must map each `plan.id` to a concrete business configuration. Metadata and description help humans understand the plan, whereas the provisioner needs a structured, controlled configuration within the application.

Internal model example:

```java
package com.example.broker.catalog;

import java.util.Map;

public record PlanDescriptor(
        String id,
        String name,
        String description,
        boolean free,
        Map<String, String> metadata,
        String provisionerProfile
) {}
```

A registry can map plan IDs to configurations:

```java
import java.util.Map;

public final class PlanRegistry {
    private static final Map<String, PlanDescriptor> PLANS = Map.of(
        "postgres-small-v1",
        new PlanDescriptor(
            "postgres-small-v1",
            "small",
            "PostgreSQL for light workloads, 20 GB storage",
            false,
            Map.of("displayName", "PostgreSQL Small"),
            "postgres-small"
        ),
        "postgres-standard-v1",
        new PlanDescriptor(
            "postgres-standard-v1",
            "standard",
            "PostgreSQL for medium workloads, with scheduled backups",
            false,
            Map.of("displayName", "PostgreSQL Standard"),
            "postgres-standard"
        )
    );

    public static PlanDescriptor require(String planId) {
        PlanDescriptor plan = PLANS.get(planId);
        if (plan == null) {
            throw new IllegalArgumentException("Unsupported plan id: " + planId);
        }
        return plan;
    }

    private PlanRegistry() {}
}
```

This is an illustrative domain model, not a specific Spring Cloud Open Service Broker builder API. In a real project, the catalog adapter converts `PlanDescriptor` to the plan type required by the library version in use; the provision-handling service uses the same registry or data source to map `plan_id` to the provisioner configuration. Avoid maintaining two independent lists for the catalog and provisioning because they can drift out of sync.

When the platform sends a provision request:

```json
{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-small-v1",
  "organization_guid": "org-001",
  "space_guid": "space-001",
  "parameters": {
    "storage_gb": 20
  }
}
```

The broker looks up the plan by `plan_id`, verifies the plan is still permitted for new instance creation, validates the `storage_gb` parameter against the schema and quota, and then calls the provisioner with the `postgres-small` profile. The `displayName` metadata must not be used as a key to select configurations.

## 8. Plan ID Tied to the Service Instance Lifecycle

When provisioning succeeds, the broker must store `service_id` and `plan_id` alongside the service instance record. Subsequent operations depend on this data:

1. **Provision:** the platform sends the plan ID selected by the user; the broker uses it to determine the resource configuration.
2. **Update:** if the service allows plan changes, the broker receives the target plan and must validate the transition from the current plan to the new plan.
3. **Last operation:** the broker tracks update or provision progress by stored instance and operation; metadata does not replace operation state.
4. **Deprovision:** the platform sends the service ID and plan ID associated with the instance; the broker must continue recognizing the old plan to reclaim the proper resources.

For example, `postgres-small-v1` is used to create a database. Later, the broker releases a new plan `postgres-starter-v2` and stops allowing new instances under the old ID. Existing instances created from `postgres-small-v1` still need to be unbound, updated according to policy, or deprovisioned. Therefore, retiring a plan from sale does not mean immediately deleting the definition and logic required to manage old instances.

When changing `free` or metadata, assess the impact on users and platforms caching the catalog. When changing resource semantics or pricing models, consider creating a new plan with a new ID and a clear migration procedure. Never silently change an old plan from free to paid or from one resource configuration to another without a compatibility policy.

## 9. Strategies for Updating and Retiring Plans

The plan catalog can evolve over time: adding plans, revising descriptions, adjusting metadata, changing pricing policies, or retiring an option. Distinguish between presentation changes and semantic changes:

| Change | Impact Level | Handling |
|---|---|---|
| Fixing typos in `description` | Low | Update the content, keep the ID unchanged. |
| Adding documentation URL in `metadata` | Low if URL is valid and behavior is unchanged | Update metadata and verify platform consumption. |
| Changing `name` | May affect UI, scripts, and documentation | Coordinate with the platform; keep the ID unchanged. |
| Changing `free` or pricing information | Affects commercial expectations | Announce and apply versioned pricing policy; do not change silently. |
| Changing a plan's resource configuration | May affect performance, cost, and compatibility | Evaluate semantics; typically create a new plan if changes are significant. |
| Retiring a plan | Affects new selections and existing instances | Stop new creation on a schedule while retaining management support for old instances. |

A retirement process may include: announcing the cutoff date for new instance creation, notifying users, offering replacement plans, supporting migration where possible, tracking remaining instances, and removing legacy logic only once lifecycle obligations end. This policy must align with the platform's catalog caching behavior.

## 10. Validating Plans Before Publishing to the Catalog

Before publishing, the broker should verify the following conditions:

- `id` is non-empty, stable, and does not collide with another plan in the same service.
- `name` is understandable and distinguishable from the remaining plans.
- `description` accurately states resource types, features, and important limits.
- `free` accurately reflects commercial policy; if `costs` is present, cost details must be consistent.
- `metadata` is a valid object containing only publishable information with a clear consumer.
- URLs in metadata are reachable by the intended audience and do not expose internal endpoints.
- `plan.id` maps to a real provisioner configuration rather than existing only in the catalog UI.
- Old instances remain recognizable when a plan is renamed, retired, or the catalog is updated.
- Catalog changes do not generate random IDs or differ across broker replicas.

Basic validation example in Java:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class PlanCatalogValidator {
    public static void validate(List<PlanDescriptor> plans) {
        Set<String> ids = new HashSet<>();
        Set<String> names = new HashSet<>();

        for (PlanDescriptor plan : plans) {
            if (plan.id() == null || plan.id().isBlank()) {
                throw new IllegalStateException("Plan id is required");
            }
            if (!ids.add(plan.id())) {
                throw new IllegalStateException("Duplicate plan id: " + plan.id());
            }
            if (plan.name() == null || plan.name().isBlank()) {
                throw new IllegalStateException("Plan name is required: " + plan.id());
            }
            if (!names.add(plan.name())) {
                throw new IllegalStateException("Duplicate plan name: " + plan.name());
            }
            if (plan.description() == null || plan.description().isBlank()) {
                throw new IllegalStateException("Plan description is required: " + plan.id());
            }
            if (plan.metadata() == null) {
                throw new IllegalStateException("Plan metadata must be initialized: " + plan.id());
            }
        }
    }

    private PlanCatalogValidator() {}
}
```

This is an internal model validation example. Exact required rules must follow the OSB API schema and the library version in use; if metadata is permitted to be absent, the adapter can model that field as optional instead of forcing every plan to include metadata. The key is checking uniqueness, required values, and the ability to map plans to business logic before returning the catalog.

## 11. Common Mistakes When Declaring Plans

| Mistake | Consequence | Fix |
|---|---|---|
| Generating random `id` on startup | Platform caches old IDs while broker only recognizes new IDs | Declare stable IDs and verify with tests. |
| Using `name` to select provisioner | Renaming breaks resource mapping | Map using `plan.id`. |
| Description does not match actual configuration | Users select plans based on wrong expectations | Cross-check description against configuration and SLA. |
| Setting `free: true` just to highlight a plan | Platform may misinterpret pricing policy | Only use `free` to reflect actual free status. |
| Treating metadata as parameters | Broker may ignore or misuse catalog details during provision | Use request parameters and schemas for instance configuration. |
| Putting secrets in metadata | Catalog may leak credentials to platforms or users | Only publish public info; deliver secrets via bindings or secure channels. |
| Deleting a plan immediately upon stopping sales | Unable to handle old instances | Retain definition and lifecycle logic during the transition period. |
| Catalog and provisioner use two separate data sources | Plan is published but cannot be provisioned | Share a single registry or controlled data source. |

## 12. Principles to Remember

A plan is a concrete commitment between the broker and users regarding resource types, limits, and provisioning characteristics. `id` must be unique and stable for the platform to reference throughout the lifecycle; `name` aids recognition; `description` accurately explains features and limits; `free` advertises free status; and `metadata` supplements information that the platform can use for presentation or integration.

In Spring Cloud Service Broker, manage plan definitions centrally, map `plan.id` directly to provisioner configurations, validate the catalog before publishing, and maintain support for legacy IDs. When changing pricing, configurations, or retiring offerings, establish a clear compatibility roadmap so the platform and existing instances continue operating properly.
