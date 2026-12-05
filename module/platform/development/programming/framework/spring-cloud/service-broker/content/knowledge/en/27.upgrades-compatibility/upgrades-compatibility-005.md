# Evolving Catalogs, Parameter Schemas, and Metadata Without Breaking Existing Instances

In the **SPRING_CLOUD_SERVICE_BROKER** module, the catalog is the contract platforms use to discover service offerings, plans, capabilities, and parameter structures. Over time, a broker may need to add configuration fields, change plan descriptions, add marketplace metadata, or introduce new plans. These changes affect platforms caching the catalog, integrated automation, and service instances provisioned months earlier.

A seemingly minor catalog change can still break the lifecycle. For example, adding a required parameter causes older platforms not to send that field; changing the meaning of a plan ID causes existing instances to be interpreted under the new configuration; removing a metadata key breaks integrated dashboards; or changing an update schema renders requests for existing instances invalid.

The goal of catalog evolution is to extend broker capabilities while preserving the contract current clients rely on. You must preserve service IDs and plan IDs, maintain semantics of already-provisioned configurations, handle missing/null/default parameters intentionally, manage metadata by convention, and roll out changes in phases. This lesson focuses on backward compatibility of catalogs, parameter schemas, and metadata in the Open Service Broker API (OSB API), and how to organize them in Spring Cloud Service Broker.

## 1. The Catalog Is a Public Contract Between Broker and Platform

The OSB catalog describes the service offerings and plans provided by the broker. Platforms read the catalog to display services, inspect capabilities, and construct provision, update, or binding requests.

A service definition typically includes attributes such as:

- Service ID and name.
- Description.
- Bindable and related capabilities.
- List of plans.
- Tags, requires, and metadata.
- Parameter schemas per operation if published.
- Extension attributes supported by the OSB API version and platform.

A plan has an ID, name, description, metadata, and optionally its own schemas. These values are not just display data: service IDs and plan IDs are sent back by the platform in lifecycle requests. Therefore, the catalog must be managed like an API contract with consumers, a compatibility policy, and a rollout plan.

A simple catalog:

~~~json
{
  "services": [
    {
      "id": "service-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "Plan for production applications"
        }
      ]
    }
  ]
}
~~~

Platforms may cache the catalog. Consequently, changes in the broker do not necessarily appear immediately across every foundation or controller. For a time, platforms using the old catalog and platforms that have refreshed the new catalog may coexist. The broker must accept valid requests from both states during the transition period.

## 2. Distinguishing Protocol Version, Catalog Contract, and Resource Configuration

Three version types are often mixed up:

| Type | Description | Example |
|---|---|---|
| OSB API version | Protocol version between platform and broker | X-Broker-API-Version |
| Catalog/schema revision | Internal version of service, plan, and parameter schema definitions | catalog revision 12 |
| Resource configuration version | Configuration version applied to a specific instance | config version 4 |

The X-Broker-API-Version header specifies the OSB protocol version used by the request. It does not automatically version catalog parameter schemas or metadata.

An instance created under an old schema may still exist after the catalog evolves. The broker needs to know which plan, parameters, and interpretation rules that instance was created with. You cannot simply read the new catalog and assume every existing instance has transitioned to the new semantics.

Store an internal resource configuration version or schema revision alongside the instance record. This version helps the broker select the right migration/defaulting/validation policy for existing data.

## 3. Keeping Service IDs and Plan IDs Stable

Service IDs and plan IDs are identifiers stored by the platform and sent back in requests. When changing descriptions, pricing display, or schemas, keep the IDs unchanged if offering/plan semantics remain compatible.

Never reuse a plan ID for a resource type with a different meaning. For example, plan-standard previously provisioned PostgreSQL with 4 vCPU and 16 GB RAM; if the same ID later represents a different engine or different data limits, existing instances may be misinterpreted during update or deprovision.

Recommended rules:

- **Keep the service ID** when the offering remains the same product and lifecycle contracts are compatible.
- **Keep the plan ID** when semantics, entitlements, and resource management remain compatible.
- **Create a new plan ID** when changes alter the essence of the service tier, resource model, or contract parameters.
- **Do not change IDs just to fix display names** unless necessary.
- **Do not delete old ID mappings** while instances/bindings still reference them.

Example when adding a plan:

~~~json
{
  "plans": [
    {
      "id": "plan-standard",
      "name": "standard",
      "description": "Existing plan, continuing support for old instances"
    },
    {
      "id": "plan-premium",
      "name": "premium",
      "description": "New plan with higher resources and SLA"
    }
  ]
}
~~~

Adding a new plan is usually less risky than changing the meaning of a plan already in use. Still, verify provider capacity, quotas, billing, and platform access before publishing the new plan.

## 4. Adding New Parameters in a Backward-Compatible Way

A common change is adding new configuration options. For example, a PostgreSQL service initially accepts only storage_gb, and later the broker wants to support backup_retention_days.

Initial schema:

~~~json
{
  "type": "object",
  "properties": {
    "storage_gb": {
      "type": "integer",
      "minimum": 10,
      "maximum": 500
    }
  },
  "required": [
    "storage_gb"
  ]
}
~~~

Extended schema:

~~~json
{
  "type": "object",
  "properties": {
    "storage_gb": {
      "type": "integer",
      "minimum": 10,
      "maximum": 500
    },
    "backup_retention_days": {
      "type": "integer",
      "minimum": 1,
      "maximum": 35
    }
  },
  "required": [
    "storage_gb"
  ]
}
~~~

The new field is optional, so older clients continue sending valid requests. The broker can apply an internal default, such as 7 days, when the field is absent. Do not add a new field to required immediately upon publication because platforms caching the old schema or older automation may not send it.

### 4.1. Defaults Must Be Enforced by the Broker

JSON Schema can describe a default as an annotation, but do not assume every validator or platform automatically injects that value into requests. The broker must determine defaults in the application layer.

Example:

~~~java
public NormalizedParameters normalize(CreateParameters input) {
    int retentionDays = input.backupRetentionDays() == null
        ? 7
        : input.backupRetentionDays();

    return new NormalizedParameters(
        input.storageGb(),
        retentionDays
    );
}
~~~

This is illustrative pseudocode. Actual request models depend on the library version and how the broker parses parameters. What matters is that defaulting follows stable rules, is tested, and is persisted as the applied configuration.

Do not use dynamic defaults that change over time if old instances need to be recreated with the same configuration. If the default shifts from 7 to 14 days, an old update request omitting the field might be interpreted differently than before. You may need to store the resolved value on the instance record so configuration semantics do not depend on today's default.

## 5. Distinguishing Absent, Null, Empty, and Default Values

This is a frequent source of breaking changes in parameter schemas.

| Input form | Possible meaning | Rule to define |
|---|---|---|
| Field omitted | Client is unaware of the field or wants to keep current value | Default on create; keep unchanged on update if contract specifies |
| Field set to null | Client explicitly sends an empty/null value | Reject or handle per schema |
| Empty string/empty object | Value is present but contains no data | Do not automatically treat as absent |
| Concrete value | Client explicitly configures it | Validate and apply |
| Broker-chosen default | Value resolved from policy | Persist to preserve semantics |

Create and update may require different semantics. On create, an omitted field can usually take a default. On update, an omitted field typically means no change is requested for that field, whereas null may mean clearing the value or be invalid. The broker must follow the update contract and each parameter's definition.

Do not deserialize every request into a single DTO where Java null represents both absent and explicit null if the two cases carry different meanings. When distinction is needed, use a representation with presence flags, a JSON tree, or an appropriate patch model.

## 6. Validation Constraint Changes That Can Break Older Clients

Not every schema change is safe.

| Change | Compatibility risk | Assessment |
|---|---|---|
| Adding an optional property | Usually low | Old clients can ignore it |
| Adding a property to required | High | Old requests missing the field will be rejected |
| Narrowing minimum/maximum | High | Previously valid values may become invalid |
| Expanding an enum | Usually low for old requests | Old clients may not understand new values in responses |
| Removing an enum value | High | Automation sending old values will fail |
| Changing type integer to string | Very high | Client payloads and code may become invalid |
| Changing a property's meaning | Very high | Same payload creates a different resource |
| Changing a default | Potentially high | Requests omitting the field may yield a different config |
| Removing a property | High | Old clients still send that field |
| Renaming a property | High | Old clients do not send the new name |

When retiring an old value, roll out a transition phase: continue accepting the old value, emit warnings or metrics, update clients, and remove it only when evidence shows no consumers remain. If new semantics are needed, consider a new property or new plan ID instead of repurposing an existing property with a different meaning.

## 7. Separating Schemas for Create, Update, and Binding

Parameters in OSB can be used across multiple operations. Do not share a single schema for all purposes if fields and semantics differ.

Example:

~~~json
{
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "type": "object",
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 10
            },
            "backup_retention_days": {
              "type": "integer",
              "minimum": 1
            }
          },
          "required": [
            "storage_gb"
          ]
        }
      },
      "update": {
        "parameters": {
          "type": "object",
          "properties": {
            "backup_retention_days": {
              "type": "integer",
              "minimum": 1
            }
          }
        }
      }
    },
    "service_binding": {
      "create": {
        "parameters": {
          "type": "object",
          "properties": {
            "role": {
              "type": "string",
              "enum": [
                "read_only",
                "read_write"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

The create schema may require storage_gb. The update schema may allow changing only backup_retention_days. The binding schema describes the consumer's role. Whenever the broker changes a schema, identify which operations are affected.

Do not treat binding parameters as instance configuration by default. Bindings may create dedicated credentials or access permissions. Changing a binding schema should not inadvertently alter the permission profile of existing bindings.

## 8. Storing the Resolved Configuration with the Instance

The catalog schema describes requests accepted at the present time. The instance record must retain the actual configuration applied at provision time.

Example initial request:

~~~json
{
  "storage_gb": 100
}
~~~

The broker applies a default backup retention of 7 days. The instance record should store:

~~~json
{
  "instance_id": "instance-7f3a",
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "schema_revision": 3,
  "configuration_version": 1,
  "requested_parameters": {
    "storage_gb": 100
  },
  "resolved_configuration": {
    "storage_gb": 100,
    "backup_retention_days": 7
  }
}
~~~

Depending on security policy, you do not necessarily store the full raw request if it contains PII or secrets. However, the broker must store the resolved configuration and version sufficient to manage the resource later.

When a new catalog revision raises default retention to 14 days, old instances still keep 7 days unless an accepted update changes it. Never recompute defaults for old instances every time a worker restarts or reconciliation runs.

### 8.1. Schema Revision Is Internal Data

The OSB API does not require the broker to return a schema revision for each instance. The broker can store an internal revision to manage compatibility. Never add custom fields to OSB responses if the contract forbids them or the platform does not support them.

Schema revisions help application services select the right normalizer, validator, or migration function. They do not replace service ID, plan ID, or OSB API version.

## 9. Evolving Metadata Safely

Metadata is commonly used to display friendly names, long descriptions, icons, documentation, support URLs, bullet points, or cost info following supported conventions. Platforms may understand only certain keys and ignore unknown ones.

Metadata example:

~~~json
{
  "displayName": "PostgreSQL Standard",
  "longDescription": "Managed relational database for production workloads.",
  "documentationUrl": "https://docs.example.invalid/postgresql",
  "supportUrl": "https://support.example.invalid",
  "bullets": [
    "Automated backups",
    "Encrypted connections",
    "Performance monitoring"
  ]
}
~~~

When evolving metadata:

- Keep existing keys if platforms or marketplaces use them.
- Add new keys additively and namespace custom extensions.
- Do not change the type of a published key.
- Do not change the semantics of a key consumers rely on.
- Never put secrets, internal endpoints, or tenant-specific data into metadata.
- Never use display metadata as the source for authorization or provider behavior decisions.
- Validate URLs and display data before publishing.

If a key must be replaced, support both old and new keys during a transition period. Monitor whether consumers still use the old key if platform telemetry is available; only then remove the old key in an announced release.

## 10. Display Metadata Does Not Replace Capabilities and Schemas

A design mistake is encoding behavior inside custom metadata, such as metadata.requiresBackup=true, and letting the platform or broker infer semantics. If behavior is part of the standard OSB contract, use the corresponding standard field; if it is a user parameter, describe it in schemas; if it is a capability, advertise the capability per the spec.

| Need | Where it should be represented |
|---|---|
| Friendly name | Metadata displayName |
| Product documentation | Metadata documentation URL per supported convention |
| User-supplied parameters | Schemas |
| Whether broker supports binding | Standard capability field |
| Whether plan allows updates | `plan_updateable` per OSB |
| Required platform capabilities | `requires` |
| Granted user permissions | Domain policy and binding logic |
| Secrets or provider credentials | Secret store |
| Actual instance configuration | Instance registry |

Metadata can enrich presentation, but should never act as a hidden precondition for provision, bind, or deprovision. If the platform ignores metadata, the lifecycle must still work accurately per the standard contract.

## 11. Retiring a Plan While Still Supporting Old Instances

A plan may no longer be suitable for new provisions while still being used by many existing instances. This is a deprecation problem.

There is no universal deprecation flag across every OSB platform that a broker can assume. How a plan is hidden or blocked from new provisions depends on the platform and operational procedures. The broker should separate two policies:

- **Admission policy:** whether new provisions on this plan are accepted?
- **Lifecycle policy:** whether updates, retrieval, bind/unbind, or deprovision remain allowed for existing instances?

A safe workflow:

1. Identify the old plan ID and every instance referencing it.
2. Announce the change and offer a replacement plan if available.
3. Use the platform's appropriate service access/availability mechanism to restrict new provisions where supported.
4. Keep the old plan mapping inside the broker to manage existing resources.
5. Allow deprovision and necessary operations for old instances.
6. Track the count of instances still on the old plan.
7. Remove it completely only when no referencing resources remain and the platform contract allows it.

If the broker rejects new provisions for an old plan at the application layer, return an actionable error and ensure deprovision is never accidentally blocked. Do not delete the plan from the catalog before checking whether the platform still needs plan metadata to handle existing instances.

## 12. Changing Plans and Pricing Without Breaking Old Instances

Plan prices or quotas may change over time. The broker must distinguish:

- Current price displayed in the catalog.
- Price agreed with a tenant or subscription.
- Provisioned resource configuration.
- Price effective for a given billing period.
- Effective timestamp of a new policy.

Never use current catalog metadata to recalculate past invoices. Billing systems need dedicated price versions and effective times. Similarly, never automatically alter existing instance configurations when plan metadata or descriptions are updated.

If a plan changes significantly in CPU, storage, SLA, or provider placement, creating a new plan ID is usually easier to manage. If only display text or documentation URLs change, keeping the plan ID and updating metadata is usually appropriate.

## 13. Updating Instances Under a New Schema

When an existing instance sends an update request, the broker must validate the request according to update semantics and instance state rather than mechanically applying the entire current create schema.

For example, an instance was provisioned under schema revision 2, while the catalog is now at revision 4. The update request may contain only fields permitted to change. The broker should:

1. Load the instance record and its stored schema/configuration revision.
2. Resolve the plan and current operation policy.
3. Parse update parameters against a compatible update schema.
4. Distinguish absent, null, and explicit values.
5. Merge with the current resolved configuration per update semantics.
6. Validate the target configuration and quota/provider capabilities.
7. Create an operation if the update is asynchronous.
8. Record the new configuration version only after the provider confirms success.

Never replace the entire resolved configuration with the update payload if the payload contains only a delta. Doing so can wipe out previously applied fields that were not resent.

### 13.1. Do Not Automatically Migrate Every Instance When a Schema Changes

A new catalog/schema revision does not mean every instance must change configuration. Three types of changes exist:

- **Presentation-only:** display metadata changes; no instance changes needed.
- **Compatible default/optional extension:** affects only new instances or updated instances specifying the relevant field.
- **Resource migration:** requires changing provider resources, with dedicated operations, quotas, and rollbacks.

If a resource migration is needed, execute it through a versioned, stateful, audited workflow. Never silently alter configuration during a GET request or reconciliation pass.

## 14. Phased Rollout to Avoid Mixed-Version Behavior

In a multi-replica and multi-foundation system, catalogs may be cached at different times. New broker instances may also run alongside older versions during deployment.

A safe rollout:

~~~mermaid
flowchart TD
    A["Design additive schema"] --> B["Deploy broker accepting old and new"]
    B --> C["Update catalog"]
    C --> D["Platform refreshes catalog"]
    D --> E["Monitor requests and parameter usage"]
    E --> F["Update clients/automation"]
    F --> G["Evaluate removing old field or plan"]
    G --> H["Drop support once no consumers remain"]
~~~

Concrete workflow:

1. Deploy a broker capable of reading both old and new payloads.
2. Keep the current schema until all replicas support the new logic.
3. Publish the optional field or new plan.
4. Wait for the platform to refresh the catalog via its mechanism.
5. Monitor requests to see whether clients send the new field or still use the old field.
6. Update automation and consumer documentation.
7. If an old field must be removed, start warnings and a transition period.
8. Remove it only after proving no consumers remain and instance lifecycles remain supported.

Do not deploy breaking schema changes before the broker can accept both request forms. During rolling deployments, old and new replicas may serve requests concurrently for a short window; schema and persistence changes must remain compatible during that window.

## 15. Internal Versioning and Data Migration

The broker should version internal schemas/configurations independently of the OSB API version.

A version mapping table may include:

| Schema revision | Change | How to read old data |
|---|---|---|
| 1 | `storage_gb` | Read directly |
| 2 | Added optional `backup_retention_days` | Missing field uses stored value/revision 2 default |
| 3 | Standardized storage tier names | Migrate from legacy tier |
| 4 | Added `backup_window` | Optional, leaves old config unchanged |

At startup or when handling an instance, the broker must know which revision a record belongs to. Database migrations can normalize storage structures while application mappers interpret historical values.

Never overwrite original data before recoverability is ensured. For large migrations, retain a source snapshot or audit record and a rollback plan. If a schema revision is unknown or a record is invalid, move it to a review state instead of guessing configuration.

## 16. Spring Cloud: Organizing Catalog and Schemas in Code

In Spring Cloud Open Service Broker, the catalog can be built from service definition/plan models or configured according to the library version's mechanisms. Separate catalog definitions from lifecycle state and provider implementations.

Suggested components:

| Component | Responsibility |
|---|---|
| CatalogDefinitionProvider | Builds service/plan definitions |
| ParameterSchemaRegistry | Manages schemas by service, plan, and operation |
| SchemaNormalizer | Applies defaults and normalizes payloads |
| InstanceConfigurationRepository | Persists resolved configuration and revision |
| PlanCompatibilityPolicy | Determines which lifecycles old plans still support |
| MetadataMapper | Maps standard and extension metadata |
| LifecycleCoordinator | Runs provision/update/deprovision per instance state |
| CatalogContractTest | Verifies catalog JSON and compatibility |

Schema revision example:

~~~java
public record InstanceConfiguration(
    String serviceId,
    String planId,
    int schemaRevision,
    int configurationVersion,
    Map<String, Object> resolvedParameters
) {}
~~~

Normalizer pseudocode:

~~~java
public NormalizedConfiguration normalizeCreate(
        String planId,
        int schemaRevision,
        Map<String, Object> parameters) {

    ParameterSchema schema =
        schemaRegistry.requireCreateSchema(planId, schemaRevision);

    schema.validate(parameters);

    Map<String, Object> resolved =
        schema.applyBrokerDefaults(parameters);

    return new NormalizedConfiguration(
        planId,
        schemaRevision,
        resolved
    );
}
~~~

This is an illustrative model, not fixed API classes from Spring Cloud Open Service Broker. Map it onto the catalog/plan abstractions of your dependency version. What matters is that schema revisions and defaulting policies are managed explicitly, remain testable, and are not conflated with protocol versions.

## 17. Compatibility Testing for Catalog and Parameters

Tests should cover catalog JSON, old requests, new requests, and instances provisioned under prior schema revisions.

| Test group | Case | Expected outcome |
|---|---|---|
| Catalog contract | Existing service/plan IDs | IDs and semantics remain stable |
| Additive schema | Old client omits new optional field | Request stays valid |
| Required field | Adding a required field | Compatibility test catches the breaking change |
| Defaulting | Field omitted on create | Broker applies deterministic default and persists it |
| Update absent | Field omitted in update | Current value is kept per contract |
| Explicit null | Field sent as null | Handled per schema, not confused with absent |
| Enum evolution | Old values still supported | Old instances/automation continue working |
| Metadata | Adding a new key | Old consumers are unaffected |
| Metadata removal | Removing an old key | Only after consumers have migrated |
| Legacy instance | Instance on old schema revision | Read/update/deprovision still work accurately |
| Legacy plan | Plan closed to new provisions | Existing resource lifecycles still work |
| Mixed replica | Old/new broker during rollout | No schema read/write corruption |
| Migration rerun | Re-running data migration | No duplicates or semantic drift |
| Billing | Plan price changes | Past periods retain historical price versions |

Retain catalog and request fixtures from previous versions to run contract regressions. One high-value test is provisioning an instance under an old schema, deploying a new catalog revision, and updating/deprovisioning that instance. The outcome must preserve resolved configuration and accurate resource mappings.

## 18. Common Mistakes When Evolving Catalogs

| Mistake | Consequence | Prevention |
|---|---|---|
| Changing service/plan ID meaning | Old instances are misinterpreted | Keep IDs or create a new plan ID |
| Marking a new parameter required immediately | Old clients cannot provision | Add as optional first, migrate consumers later |
| Changing defaults without saving resolved values | Old instances silently change config | Persist resolved configuration |
| Treating absent and null identically | Update clears/overwrites config wrongly | Define explicit presence semantics |
| Removing old enum values immediately | Legacy automation breaks | Enforce deprecation period and telemetry |
| Changing a property's type | Old requests fail validation | Use an additive field or new plan |
| Using metadata to control lifecycle | Platform ignores keys, causing wrong behavior | Use standard capabilities/schemas/domain policies |
| Removing a plan from catalog too early | Hard to manage old instances | Keep legacy mappings and lifecycle support |
| Recomputing old instances using new catalog | Historical config/billing is wrong | Store schema/config/price revisions |
| Deploying schema-incompatible replicas | Intermittent failures during rolling updates | Use expand-and-contract migrations |
| Not testing against stale platform caches | Requests from older clients get rejected | Run mixed-version contract tests |

## 19. Checklist for Releasing a New Catalog Revision

Before changing the catalog, verify:

- [ ] Service IDs and plan IDs are not reused with different semantics.
- [ ] New plans use distinct IDs if the resource model or entitlement changed substantially.
- [ ] New parameters are added as optional before consumers send them.
- [ ] Defaults are enforced in the broker and resolved values are persisted.
- [ ] Absent, null, empty, and explicit values have clear semantics.
- [ ] Create, update, and binding have separate schemas where needed.
- [ ] Validation constraints do not accidentally reject valid legacy requests.
- [ ] Legacy enum values remain supported during the transition period.
- [ ] Metadata keys are added/removed per compatibility policy.
- [ ] Metadata contains no secrets and does not drive authorization/lifecycle.
- [ ] Instances store schema/configuration revisions and resolved configurations.
- [ ] Existing instances can still be updated, retrieved, bound/unbound, and deprovisioned per policy.
- [ ] Plans closed to new provisions still have a lifecycle policy for existing resources.
- [ ] OSB API versions are kept distinct from catalog/schema revisions.
- [ ] Rolling deployments support mixed-version requests and database schemas.
- [ ] Contract fixtures, regression tests, and migration rollback plans are in place.

Safe catalog evolution requires the broker to treat service IDs, plan IDs, parameter schemas, and metadata as long-term contracts with the platform. Additive changes, persisted defaults, internal schema revisions, controlled plan deprecation, and testing with historical requests keep already-provisioned instances operating with their original configuration. When Spring Cloud Service Broker separates catalog definitions from resource state and lifecycle policies, the broker can evolve new offerings without losing the ability to manage existing instances.
