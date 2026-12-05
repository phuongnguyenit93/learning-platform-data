# Synchronizing the catalog with the broker's actual provisioning capabilities

The catalog is the public contract stating which services a service broker can provide, under which plans, and which operations it supports. If the catalog advertises a capability that the broker or provider cannot yet execute, the platform may let users choose a service only to encounter errors during provision, bind, or update. Conversely, if the catalog omits a stably implemented capability, users and platforms cannot take advantage of that feature.

In the **SPRING_CLOUD_SERVICE_BROKER** module, the catalog must stay synchronized with the actual capabilities of the broker application, provider adapters, and target infrastructure. Spring Cloud Open Service Broker helps implement the OSB API contract on Spring; deciding how a service or plan can be delivered still needs to be designed and maintained in the application.

This lesson explains how to model the catalog, map provisioning and binding capabilities into proper metadata, validate requests at execution time, handle plan changes, and prevent the catalog from becoming a marketing list that fails to reflect real behavior.

## 1. The catalog is a contract between platform and broker

The platform calls the broker's catalog endpoint to retrieve the list of services and plans published by the broker. From this data, the platform can display choices to users, verify certain capabilities, and prepare requests per the OSB API contract.

A catalog entry typically describes:

- **Service**: the type of service provided, such as PostgreSQL, Redis, or object storage.
- **Plan**: a variant of the service, such as capacity, performance, availability level, or backup policy.
- **Capability**: the operations the broker supports for the service, such as binding or plan changes.
- **Schema**: the structure and constraints of parameters the platform can send during provision, update, or bind.
- **Metadata**: descriptive, categorization, or display details conforming to the contract.

The catalog is therefore part of the public API. When the broker declares a service as bindable, the platform has the right to expect bind operations to be supported per the contract. When the broker advertises that plans are updateable, the platform can expose a plan-change flow. Every declaration must have corresponding handling on the broker side.

The catalog is not an arbitrary copy of a product list from a marketing page. It must reflect what the broker can deliver over the API within the scope of providers, configurations, and policies managed by the broker.

## 2. Distinguishing services, plans, and operational capabilities

A service defines a product type. A plan defines a configuration or service tier of that product. Capabilities describe the operations supported for the service or its instances.

For example, a broker can offer a PostgreSQL service with three plans:

| Service | Plan | Illustrative characteristics |
|---|---|---|
| PostgreSQL | small | Basic capacity and resources |
| PostgreSQL | standard | Higher resources, scheduled backups |
| PostgreSQL | high-availability | Redundancy and higher recovery capability |

All three plans might support provision and bind while differing in storage, price, backup retention, or transition eligibility. Being able to create a plan does not imply that the plan can be upgraded or downgraded to another plan.

Capabilities must be evaluated operation by operation:

| Operation | What the broker must be able to do |
|---|---|
| Provision | Create an instance according to valid service, plan, and parameters |
| Bind | Generate connection details or access permissions for a consumer |
| Unbind | Revoke the corresponding binding and permissions |
| Update | Apply advertised changes, such as switching plans if supported |
| Deprovision | Reclaim the instance according to policy and actual state |
| Retrieve instance/binding | Return details if the broker advertises the corresponding retrieval capability |

Capabilities should be modeled explicitly. For instance, the `small` plan may allow provision and bind while disallowing transitions to other plans due to technical constraints. The `standard` plan might support updating to `high-availability` if the provider has a safe upgrade procedure. These differences must be reflected in both catalog logic and request handling.

## 3. Catalog fields must accurately reflect behavior

The OSB API defines service and plan structures along with fields expressing capabilities. Specific fields must be verified against the protocol version implemented by the broker.

A condensed catalog example:

~~~json
{
  "services": [
    {
      "id": "postgres-service",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plan_updateable": false,
      "tags": ["database", "relational"],
      "plans": [
        {
          "id": "postgres-small-v1",
          "name": "small",
          "description": "Basic plan for development environments",
          "free": false,
          "metadata": {
            "displayName": "PostgreSQL Small"
          },
          "schemas": {
            "service_instance": {
              "create": {
                "parameters": {
                  "type": "object",
                  "properties": {
                    "database_name": {
                      "type": "string",
                      "minLength": 1
                    },
                    "storage_gb": {
                      "type": "integer",
                      "minimum": 10,
                      "maximum": 100
                    }
                  },
                  "required": ["database_name"]
                }
              }
            }
          }
        }
      ]
    }
  ]
}
~~~

This example only illustrates structure and semantics. A real catalog must conform to the schema of the OSB API version in use and the contract's required fields.

### Key fields

**id** is the stable identifier of a service or plan. The platform uses IDs in lifecycle operations. Never reuse an old ID for a product with different semantics, because existing instances may still reference that ID.

**name** and **description** help humans understand the service. Display content can be updated in a controlled manner, while keeping meanings stable and never using display names in place of identifiers.

**bindable** indicates whether the service supports creating bindings. If the broker lacks a workflow to create and revoke access details, do not set this field to true.

**plan_updateable** indicates whether the service supports plan changes per the contract. Enable this only when the update handler and provider integration genuinely support the permitted transitions. Having an update endpoint in the protocol does not mean every service is updateable.

**plans** contains the choices offered for the service. Each plan must have an ID, name, description, and appropriate metadata or schemas. Do not put a plan into the catalog if the broker cannot provision that plan within the promised scope.

**schemas** describes the parameters the broker accepts. Schemas help the platform build forms or validate inputs, yet the broker must still validate on the server side. Requests can come from clients not using the platform's UI.

Depending on the OSB API version, the catalog can also contain capabilities such as retrieving service instances, retrieving bindings, or allowing context updates. Declare only capabilities that have been implemented and tested. Never add custom fields outside the schema of the supported version.

## 4. Synchronizing the catalog with the provider's real capabilities

Broker capabilities do not depend solely on the provider's API. A feature is considered available only when every required component can execute it:

1. The provider has a supporting API or operational mechanism.
2. The broker adapter can invoke and interpret that API.
3. The broker application has a handler implementing the proper OSB workflow.
4. The broker can persist and recover the required state.
5. The broker can handle errors, retries, security, and edge cases.
6. The target platform understands the capability and corresponding requests.

For example, a database provider might support creating databases and resizing storage. Yet if the broker lacks an update handler, does not persist operations, or cannot handle provider timeouts, the broker should not advertise plan update capability yet.

Capabilities can be modeled as a matrix:

| Capability | Provider | Broker adapter | Broker handler | Publishable? |
|---|---|---|---|---|
| Provision PostgreSQL | Yes | Yes | Yes | Yes, after testing |
| Bind credentials | Yes | Yes | Yes | Yes, after testing |
| Update plan | Conditional | Not yet | Not yet | No |
| Retrieve binding | Has API | Yes | Yes | Yes if contract-compliant |
| Custom-schedule backup | Yes | Yes | Parameter not handled yet | Not yet |

The catalog must rely on the broker's end-to-end capability, not merely an isolated API advertised by a provider.

### Do not equate technical capability with usage eligibility

A provider may support an instance type, yet the current cloud account lacks permission to create it. A region may lack sufficient quota. A plan may be restricted by contract or organizational policy.

Therefore, distinguish among:

- **Capability**: whether the broker implements that operation.
- **Eligibility**: whether a specific organization, region, or tenant qualifies to use it.
- **Capacity**: whether the provider still has resources at request time.

The catalog describes services the broker commits to providing within a defined scope. Provisioning must still verify permissions, quota, region, and current capacity. Never treat a catalog entry as a guarantee that resources are always available at any moment.

If a service is available only in certain regions or tenant groups, the broker must design a clear publication strategy matching platform capabilities. You can define scoped services/plans or use contract context/parameters to determine provisioning scope. Whichever approach is chosen, the broker must re-verify actual conditions when receiving requests.

## 5. Designing the catalog as a controlled data source

In a Spring application, centralize catalog definitions in one verifiable and reusable place. This configuration can come from application config, an administration database, or an internal registry. Avoid declaring one set of plans in the catalog, another in the provision handler, and a third in the provider adapter.

An internal model might include:

- **ServiceDefinition**: ID, name, description, metadata, and plan list.
- **PlanDefinition**: ID, resource limits, pricing or policy, parameter schemas.
- **CapabilitySet**: operations that have been implemented and tested.
- **ProviderProfile**: provider, region, resource type, and support conditions.
- **LifecyclePolicy**: rules for provision, update, bind, unbind, and deprovision.

From this model, the application builds the catalog response and uses the same definition to validate requests. The Spring Cloud Open Service Broker framework provides integration points to return the catalog and handle OSB operations; exact classes and configuration must follow the library version your project uses.

A catalog construction flow can be described as:

~~~mermaid
flowchart TD
    Config["Service/Plan definitions"] --> Capability["Cross-check broker capabilities"]
    Provider["Provider profiles"] --> Capability
    Capability --> Validate["Validate schema and consistency"]
    Validate --> Snapshot["Validated catalog snapshot"]
    Snapshot --> Endpoint["GET /v2/catalog"]
    Snapshot --> Provision["Provision handler"]
    Snapshot --> Update["Update handler"]
    Snapshot --> Binding["Binding handlers"]
~~~

The key point is that the catalog and handlers must share the exact same definitions of services, plans, and capabilities. If the catalog is built from one source while handlers read from another, the two sides can drift apart after a configuration change.

### Generating the catalog from configuration

Conceptual configuration example:

~~~yaml
broker:
  services:
    - id: postgres-service
      name: postgresql
      bindable: true
      plan-updateable: false
      plans:
        - id: postgres-small-v1
          name: small
          provider: managed-postgres
          min-storage-gb: 10
          max-storage-gb: 100
          supports-provision: true
          supports-bind: true
          supports-update: false
~~~

This is an illustrative configuration for an internal model, not a standard OSB API YAML schema or a configuration you can copy directly into every Spring Cloud Open Service Broker version.

At application startup or configuration reload, the broker can verify:

- Service and plan IDs do not collide within required scopes.
- Every plan references an existing provider profile.
- `bindable` aligns with bind and unbind handlers.
- `plan_updateable` is enabled only when a complete update workflow exists.
- Limits in schemas align with provider limits.
- All required OSB API fields are properly generated.
- No secret parameters exist in the catalog.

If validation fails, the application should reject loading the invalid configuration or refuse to publish the faulty snapshot. A broken catalog can affect every user on the platform.

## 6. Keeping the catalog consistent when capabilities change

Provider capabilities can change over time. An API might retire a resource type, a region might exhaust quota, a plan might be discontinued, or an adapter version might not handle a new API yet.

Not every change requires updating the catalog immediately. Classify them carefully:

| Change | Appropriate handling |
|---|---|
| Plan discontinued for new requests | Unpublish the plan per policy; continue handling existing instance lifecycles |
| Provider temporarily out of capacity | Keep catalog if the plan remains a valid offering; reject provisioning gracefully or report appropriate status |
| Broker loses bind capability after a deployment change | Disable the capability or put the service in a state rejecting new requests until restored |
| Capacity limits change | Update schemas and handler validation in lockstep with the provider |
| Provider API changes version | Verify adapter and contract before advertising new capabilities |
| Plan replaced by a new plan | Add a new ID; preserve compatibility handling for old instances |

A fundamental rule is that **discontinuing sales does not mean deleting lifecycle history**. Even when an old plan no longer appears for new requests, the broker may still need to handle bind, unbind, update, or deprovision for instances created under that plan. Retain the old definition or equivalent data sufficient to manage existing resources.

### Catalog snapshots and atomic updates

If the catalog is built from multiple configuration sources, avoid partial updates while requests are reading. A request might see a new service without plans, or see a new capability before the handler is loaded.

You can use immutable catalog snapshots:

1. Load service, plan, and provider configurations.
2. Construct a new snapshot.
3. Validate IDs, schemas, capabilities, and reference integrity.
4. Run necessary internal checks.
5. Atomically swap the active snapshot to the new snapshot.
6. Record the configuration version and effective timestamp.

In-flight requests can keep using the snapshot they started with; new requests read the active snapshot. With multiple broker instances, establish a mechanism to distribute the same configuration version so nodes do not return differing catalogs.

Do not alter the catalog based on a single transient timeout error from a provider. Temporary failure states must be distinguished from a plan genuinely being withdrawn. Have retry policies, confirmation windows, and observability before changing published content.

## 7. Provisioning must re-validate what the catalog describes

The catalog helps the platform understand valid options, but it does not replace validation at the provision endpoint. Clients can send requests directly, use a stale catalog, or pick a retired plan.

Upon receiving a provision request, the broker should validate in order:

1. **Identifiers**: are `service_id` and `plan_id` recognized by the broker?
2. **Offering status**: does the plan still allow creating new instances?
3. **Scope**: are the organization, space, region, or context permitted to use the plan?
4. **Parameters**: are data types, required fields, limits, and cross-field relationships valid?
5. **Provider**: do the account, quota, capacity, and provider API satisfy the request?
6. **Idempotency**: must a retried request with an existing `instance_id` return a consistent result?
7. **Operation**: if processed asynchronously, the broker must persist the operation and allow the platform to poll progress.

For example, the catalog permits `storage_gb` between 10 and 100. Provisioning must still reject a value of 500. Even if the catalog says a service is bindable, the broker must still verify the instance is successfully provisioned and the binding request is valid before issuing credentials.

When a plan no longer accepts new provisions while old instances still exist, the broker must distinguish those two states. Never use a single `disabled` flag to block every operation, because deprovisioning and unbinding may still need to run.

## 8. Synchronizing binding and related capabilities

Binding is a critical part of the service contract. A service should be published as bindable only when the broker can create access details or connection configurations on demand.

When creating a binding, the broker must verify:

- The instance exists and is in a state allowing binding.
- The service and plan support binding per the catalog.
- The binding ID is not already used for another binding with incompatible data.
- Consumer context and parameters are valid.
- The provider can create the corresponding user, role, credential, or access permission.
- Credentials are returned per the contract, protected in transit, and excluded from logs.

When unbinding, the broker must revoke or disable access according to service policy. If the provider cannot confirm immediate revocation, persist state and handle it using an appropriate model; do not report completion merely because a revocation command was sent.

Some instance or binding retrieval capabilities may be declared in the catalog depending on the OSB API version. When advertised, the corresponding endpoints must return data matching the state managed by the broker. Returned data must not expose unnecessary credentials or internal details.

## 9. Example: catalog changes when a plan is discontinued

Suppose a broker currently publishes two plans: `standard` and `premium`. The provider announces that the `standard` plan will stop provisioning new instances at month-end, while existing databases remain maintained and can be deprovisioned normally.

Appropriate handling:

- Mark the `standard` plan as closed for new provisions in the internal configuration source.
- From the effective date, remove the plan from the new-selection list in the catalog per publication policy.
- Keep the ID mapping and metadata needed to recognize old instances.
- Allow necessary lifecycle operations for existing instances, especially unbind and deprovision.
- If a migration policy to `premium` exists, permit updates only when both provider and broker support safe transitions.
- Record the retirement timestamp, reason, and catalog version for reconciliation when the platform sends requests based on older data.

Never completely delete the `standard` definition from the internal data store while old instances still reference it. The public catalog and historical lifecycle data serve two distinct scopes.

## 10. Testing consistency between the catalog and handlers

Catalog testing goes beyond verifying that the endpoint returns HTTP 200 or valid JSON. You must verify that catalog content matches broker behavior.

A contract test suite might cover:

| Verification | Condition to confirm |
|---|---|
| Service/plan IDs | Stable, unique, and recognized by handlers |
| Bindable | When true, bind and unbind have real execution flows |
| Plan updateable | When true, the update handler supports advertised transitions |
| Parameter schemas | Valid requests are accepted; out-of-schema requests are rejected |
| Provider profile | Every plan has a matching adapter and provider configuration |
| Retired plan | Rejects new provisions while still handling old instances |
| Retrieval capabilities | Advertised endpoints return consistent data |
| Catalog snapshot | Broker nodes return the same released catalog version |

You can add integration tests with the platform to confirm the platform reads the catalog, displays the right plans, sends accurate requests, and handles synchronous or asynchronous responses. When upgrading Spring Cloud Open Service Broker or the OSB API version, re-run all relevant contract tests.

## 11. Common mistakes

**Declaring bindable just because a service has a URL.** Having a connection endpoint does not mean the broker can create and revoke bindings per the contract. Real credential issuance and revocation flows must exist.

**Setting plan_updateable to true because the provider has an update API.** The broker also needs handlers, transition validation, operation tracking, retry handling, and consistent state guarantees. A provider API alone is insufficient.

**Letting catalog and provisioning use two different configurations.** Users might see a plan that handlers do not recognize, or schemas might allow values the provider rejects. Share a single definition source and validate at runtime.

**Deleting an old plan from all data when retiring it.** Existing instances may still reference that plan. Historical information must be preserved to handle remaining lifecycle operations.

**Treating the catalog as a capacity guarantee.** The catalog describes offered services, whereas quotas and capacity can fluctuate. Provisioning must validate current conditions.

**Advertising capabilities untested on the target platform.** The broker may return a valid catalog, yet the platform cannot understand or use the capability. Integration tests against the actual platform version are essential.

## 12. Implementation principles in Spring Cloud Service Broker

In a Spring Cloud Open Service Broker application, organize service, plan, schema, and capability definitions so that the catalog endpoint and handlers share one data source. Every catalog change should accompany corresponding updates to handlers, provider adapters, persistence, security, and contract tests.

The catalog needs stable IDs, schemas reflecting real limits, and capabilities published only once the broker completes the full workflow. For provider changes, distinguish technical capability, usage eligibility, and capacity at request time. For retired plans, retain historical data to serve existing instances. For multi-instance brokers, distribute consistent catalog snapshots so nodes do not advertise conflicting capabilities.

When the platform calls provision, update, bind, or deprovision, the broker always re-validates the request and resource state. The catalog helps the platform make accurate choices; handlers and adapters bear responsibility for executing those choices safely, observably, and consistently with the provider.
